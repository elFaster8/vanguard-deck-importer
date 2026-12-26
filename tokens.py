"""Add one stack holding a single copy of each token a deck's cards can make.

Token cards are numbered <set>/T01, T02, ... on Bushiroad's card lookup. A token is
included when a card in the deck names it ("put a Zorro token"). Markers and tickets
share that numbering and are included the same way ("put a Dragontree marker").
"""
import json
import re
import threading
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlencode

import grades
import homes
import newtokens

MAX_PER_SET = 60
_sets = {}
_errors = []
_markers = {}  # number -> card, kept once found
RETRY_PAUSES = (0, 5, 15)
_catalogue = []
_catalogue_lock = threading.Lock()

# Every set family that may contain tokens, with room for sets not yet released.
FAMILIES = (('DZ-BT', 30), ('DZ-TB', 10), ('DZ-TBP', 10), ('DZ-SS', 30), ('DZ-SD', 12), ('DZ-TD', 12),
            ('DZ-LBT', 8), ('D-BT', 13), ('D-TB', 8), ('D-LBT', 6), ('D-SS', 14), ('D-SD', 8),
            ('D-TD', 6), ('D-VS', 8), ('V-BT', 12), ('V-EB', 15), ('V-SS', 10), ('V-TD', 12),
            ('VL-BT', 30), ('VL-SS', 30))


def _plain(text):
    """Lower case without accents, so "Arsène" and "Arsene" match."""
    text = unicodedata.normalize('NFKD', str(text or ''))
    return ''.join(c for c in text if not unicodedata.combining(c)).casefold()


def _lookup(old, number):
    try:
        url = old.en_card_api_base(10) + '/card?' + urlencode({'cardno': number})
        raw = old.fetch(url, 2_500_000, accept='application/json', referer=old.EN_CARDLIST, timeout=10)
        card = json.loads(raw.decode('utf-8-sig')).get('card') or {}
    except Exception as exc:
        if getattr(exc, 'code', None) != 404:  # 404 just means "no such card"
            _errors.append(f'{number}: {type(exc).__name__}: {str(exc)[:100]}')
        return None
    return card if str(card.get('card_number') or '').upper() == number else None


def _load_saved():
    """Tokens already known, by set, so they need not be collected on every start."""
    try:
        cards = json.loads((Path(__file__).with_name('token_list.json')).read_text(encoding='utf-8'))['tokens']
    except Exception as exc:
        print(f'    Saved token list unavailable: {type(exc).__name__}: {str(exc)[:100]}', flush=True)
        return {}
    by_set = {}
    for card in cards:
        by_set.setdefault(card['card_number'].split('/')[0], []).append(card)
    return by_set


_saved = _load_saved()


def _set_tokens(old, set_code):
    """Saved tokens, then any numbered after them; stop at the first gap."""
    if set_code not in _sets:
        found = list(_saved.get(set_code, []))
        first = 1 + max((int(re.search(r'/T(\d+)', c['card_number']).group(1)) for c in found), default=0)
        missing, before, new = 0, len(_errors), 0
        for i in range(first, MAX_PER_SET + 1):
            card = _lookup(old, f'{set_code}/T{i:02d}EN')
            if card:
                found.append(card)
                new += 1
            missing = 0 if card else missing + 1
            if missing >= (3 if found else 2):
                break
        if len(_errors) > before:
            print(f'    Token lookup trouble, {set_code}: {_errors[-1]}', flush=True)
            return found  # incomplete: ask again next time
        _sets[set_code] = found
        if new:
            print(f'    New tokens beyond the saved list, {set_code}: {new}', flush=True)
    return _sets[set_code]


def _newer_sets(old, family, last):
    """Sets released after the list was saved: walk on until two have no tokens."""
    highest = max((int(code[len(family):]) for code in _saved
                   if code.startswith(family) and code[len(family):].isdigit()), default=0)
    found, empty = [], 0
    for i in range(highest + 1, last + 1):
        tokens = _set_tokens(old, f'{family}{i:02d}')
        found += tokens
        empty = 0 if tokens else empty + 1
        if empty >= 2:
            break
    return found


def catalogue(old):
    """The saved tokens plus those of newer sets (checked once per server start)."""
    with _catalogue_lock:
        if not _catalogue:
            # Only the current series still releases sets.
            families = [(f, last) for f, last in FAMILIES
                        if f.startswith(('DZ-', 'VL-')) or not _saved]
            before = len(_errors)
            with ThreadPoolExecutor(max_workers=3) as pool:
                newer = [t for tokens in pool.map(lambda f: _newer_sets(old, *f), families) for t in tokens]
            found = [t for tokens in _saved.values() for t in tokens] + newer
            print(f'    Token list ready: {len(found)} tokens ({len(newer)} newer), '
                  f'{len(_errors) - before} failed requests', flush=True)
            if len(_errors) > before:
                return found
            _catalogue.extend(found)
        return _catalogue


def _name(card):
    return re.sub(r'\s+token$', '', str(card.get('card_name') or '').strip(), flags=re.I)


def _named_in(card, text):
    name = _plain(_name(card))
    if not name:
        return False
    # A name of several words ("Destined Timepiece") is distinctive on its own; cards
    # do not always write "token" after it. A single word must be followed by "token".
    ending = r'(?!\w)' if ' ' in name else r'["”]?\s+tokens?\b'
    return re.search(r'(?<!\w)' + re.escape(name) + ending, text) is not None


# Card text that can involve something from outside the deck.
HINTS = ('token', 'order zone', 'gauge')
# Markers and tickets are numbered like tokens, but card text says "put a Dragontree
# marker" or "put a Persona Shield ticket", never "token".
EXTRA_HINTS = ('marker', 'ticket', 'astral plane')


def _asked_for(card, text):
    """Whether card text puts this marker or ticket into play."""
    name = re.sub(r'\s+(?:marker|ticket)$', '', _plain(_name(card)))
    if not name:
        return False
    if name == 'astral plane':  # cards say a circle "becomes an Astral Plane"
        return re.search(r'\bastral planes?\b', text) is not None
    return re.search(r'(?<!\w)' + re.escape(name) + r'["”\]]?\s+(?:markers?|tickets?)(?!\w)',
                     text) is not None


# Arcana markers are numbered <set>/AR01EN ...; AR24-AR44 are second art of the same ones.
# Owner prefers the red art, expected to be that second set, so it is searched first.
MARKER_NUMBERS = [*range(24, 45), *range(45, 48), *range(1, 24)]


def _explain(old, number):
    """Log what the site actually says for one lookup that came back empty."""
    try:
        url = old.en_card_api_base(10) + '/card?' + urlencode({'cardno': number})
        raw = old.fetch(url, 2_500_000, accept='application/json', referer=old.EN_CARDLIST, timeout=10)
        print(f'    Lookup answer {number}: {raw[:200]!r}', flush=True)
    except Exception as exc:
        print(f'    Lookup answer {number}: {type(exc).__name__}: {str(exc)[:200]}', flush=True)


def markers(old, tokens, cards):
    """Arcana markers for the deck, when one of its tokens places them.

    A card only states its Arcana ("Arcana: VIII Justice"); the order-zone token
    is what puts the matching marker into play.
    """
    sets = sorted({t['card_number'].split('/')[0] for t in tokens
                   if 'arcana marker' in _plain(t.get('text'))})
    names = []
    for _, text in cards:
        for line in re.findall(r'(?m)^arcana\s*:\s*([^\n]+)', _plain(text)):
            # One card can carry two Arcana, written "0 Fool/XX Judgement".
            for part in line.split('/'):
                name = re.sub(r'^\s*(?:(?:[ivxl]+|\d+)\b)?[ .:-]*(?:the\s+)?', '', part).strip()
                if name and name not in names:
                    names.append(name)
    if not sets or not names:
        return []
    numbers = [f'{set_code}/AR{i:02d}EN' for set_code in sets for i in MARKER_NUMBERS]
    # Right after collecting the token list the site can return nothing for a
    # moment, so wait and ask again for whatever is still missing.
    for pause in RETRY_PAUSES:
        time.sleep(pause)
        before = len(_errors)
        missing = [n for n in numbers if n not in _markers]
        with ThreadPoolExecutor(max_workers=3) as pool:
            for number, card in zip(missing, pool.map(lambda n: _lookup(old, n), missing)):
                if card:
                    _markers[number] = card
        if len(_errors) > before:
            print(f'    Marker lookup trouble: {_errors[-1]}', flush=True)
        available = [_markers[n] for n in numbers if n in _markers]
        found = []
        for name in names:
            pattern = r'(?<!\w)' + re.escape(name) + r'(?!\w)'
            match = next((c for c in available if re.search(pattern, _plain(c.get('card_name')))), None)
            if match:
                found.append(match)
        if len(found) == len(names):
            break
        print(f'    Markers found {len(found)} of {len(names)}; {len(available)} of {len(numbers)} answered', flush=True)
        if not available:
            _explain(old, numbers[0])
    print(f'    Arcana in deck: {names}; markers: {[c["card_number"] for c in found]}', flush=True)
    if len(found) < len(names):
        print(f'    Marker names listed: {[c.get("card_name") for c in available][:30]}', flush=True)
    return found


def find(old, cards):
    """cards: (card number, English text) pairs. Returns the token records needed."""
    makers = [(code, _plain(text)) for code, text in cards
              if any(hint in _plain(text) for hint in HINTS)]
    extras = [(code, _plain(text)) for code, text in cards
              if any(hint in _plain(text) for hint in EXTRA_HINTS)]
    if not makers and not extras:
        return []
    # The deck's own sets first, so their printing of a token wins; then everything else.
    own = []
    token_sets = sorted({code.split('/')[0].upper() for code, _ in makers})
    extra_sets = sorted({code.split('/')[0].upper() for code, _ in extras} - set(token_sets))
    for set_code in token_sets + extra_sets:
        own += _set_tokens(old, set_code)
    # Markers first: straight after the full token list the site stops answering for a while.
    arcana = markers(old, own, cards)
    available, seen = [], set()
    for token in own + catalogue(old):
        if _plain(_name(token)) not in seen:
            seen.add(_plain(_name(token)))
            available.append(token)
    wanted = [t for t in available if any(_named_in(t, text) for _, text in makers)]
    wanted += [t for t in available
               if t not in wanted and any(_asked_for(t, text) for _, text in extras)]
    # Regress gauges come from a set order (Destined Timepiece) that a card may not name.
    # Only Liael decks use them: other decks were given one, so both are required.
    gauge_cards = [(code, text) for code, text in makers if 'regress gauge' in text]
    liael_deck = any('liael' in _plain(text) for _, text in cards)
    for code, text in gauge_cards[:3]:
        at = text.index('regress gauge')
        print(f'    Regress gauge wording {code} (Liael deck: {liael_deck}): {text[max(0, at - 90):at + 60]!r}', flush=True)
    if gauge_cards and liael_deck:
        for token in available:
            rules = _plain(token.get('text'))
            if 'regress gauge' in rules and 'order zone' in rules and token not in wanted:
                wanted.append(token)
    # A token may transform into another one, which the deck then needs too.
    for token in wanted:  # the list grows while it is walked
        for target in re.findall(r'Transform:\s*([^\n(]+)', str(token.get('text') or '')):
            for other in available:
                if _plain(_name(other)) == _plain(target).strip() and other not in wanted:
                    wanted.append(other)
    print(f'    Tokens for this deck: {[_name(t) for t in wanted]}', flush=True)
    # So a missed token can be diagnosed: what the cards actually say.
    for code, text in makers:
        for hit in list(re.finditer(r'tokens?\b', text))[:2]:
            print(f'    Token wording {code}: {text[max(0, hit.start() - 90):hit.end() + 30]!r}', flush=True)
    return wanted + arcana


# Spots over trigger cards, to show the new rule on them (rules from Jan 22, 2027).
OVER_TRIGGER = re.compile(r'only (?:have|include) (?:one|1)\W{0,3}over\W{0,3}trigger'
                          r'|\b100,?000,?000\b|\b100 million\b')

# Stand-in until Bushiroad lists the real ticket in English: the owner's picture of the
# Japanese card and an unofficial translation of it. A listed card replaces it by itself.
OVER_SHIELD_STAND_IN = {
    'stand_in': 'over ticket',
    'card_number': 'VL-SS01/T02',
    'card_name': 'Over Shield',
    'picture_url': ('https://raw.githubusercontent.com/elFaster8/vanguard-deck-importer/'
                    '699dc95f240b4bb48e41c7b68f5f7b87f6f6f35d/assets/over_shield_standin.png'),
    'text': ("(This card is an over ticket card. It can't be put into a deck or the damage zone, and is "
             "removed from the game if it is anywhere other than your hand or (GC).)\n"
             "[CONT]: During your opponent's turn's guard step, you may put this card on (GC). When you do, "
             "choose one of your units being attacked; it gets [Shield] +25000 until end of that battle, and "
             "remove this card from the game. If an over trigger came up in your damage check this turn, "
             "it gets +50000 instead of +25000."),
}


# The Veil marker (VL-SS01) has no English card yet either. Picture: the owner's chosen
# VGTopDecks page; the spare is a drawn card in this project in case that picture goes away.
VEIL_STAND_IN = {
    'stand_in': 'marker',
    'card_number': 'VL-SS01/T01',
    'card_name': 'Veil Marker',
    'picture_url': 'https://img.vgtopdecks.com/uploads/cards/leak-76188ea4fbf38a8de52c3cdc26f8ad22.webp',
    'spare_picture_url': ('https://raw.githubusercontent.com/elFaster8/vanguard-deck-importer/'
                          '20035de79e222533e904fd6a61ba856fe3ebbb5b/assets/veil_marker_standin.png'),
    'text': ("(This card represents the Veil marker. It can't be put into a deck.)\n"
             "- This circle has a Veil Zone. (Cards there are Veil cards and are placed face up.)\n"
             "- When this marker is placed, choose up to one card from your hand or drop, and put it into "
             "this circle's Veil Zone. If it came from your hand, draw 1.\n"
             "- If this circle's Veil Zone has a Veil card and your vanguard is grade 3 or greater, the unit "
             "on this circle gets [Power] +5000 during battles in which it attacks. (Lost if the Veil card "
             "leaves during that battle.)"),
}
# Searched in the text as written: _plain() would strip the dots off the Japanese letters.
VEIL_WORDING = re.compile(r'veil\W?(?:marker|zone|card)|ベール(?:マーカー|ゾーン|カード)', re.I)


def _uses_veil(cards):
    """By set as well as wording: Japanese-only cards often arrive with no text at all."""
    return any(str(code).upper().startswith('VL-SS01/') or VEIL_WORDING.search(str(text or ''))
               for code, text in cards)


def _is_veil_marker(card):
    return re.fullmatch(r'veil(?:\s+marker)?', _plain(card.get('card_name')).strip()) is not None


def _stem(name):
    """'Veil Marker' and 'Veil' are the same thing."""
    return re.sub(r'\s+(?:marker|ticket|token)$', '', _plain(name).strip())


def _with_new_tokens(old, wanted, cards):
    """Add what VGTopDecks has for the deck's sets and Bushiroad has not listed yet."""
    official = catalogue(old)
    for card in newtokens.find(old, [code for code, _ in cards], official):
        stem = _stem(card['card_name'])
        if any(_stem(t.get('card_name')) == stem for t in wanted):
            continue
        wanted = wanted + [next((t for t in official if _stem(t.get('card_name')) == stem), card)]
        print(f'    New token found: {card["card_number"]} {card["card_name"]}', flush=True)
    return wanted


def _is_over_shield(card):
    return re.search(r'over\W?shield', _plain(card.get('card_name'))) is not None


_checked_pictures = set()  # stand-in pictures already seen to load since the server started


def _face(old, token):
    number, name = token['card_number'], token.get('card_name') or 'Token'
    if token.get('picture_url'):
        url = token['picture_url']
        if url.lower().endswith('.webp'):  # TTS cannot show WebP; the relay turns it into PNG
            try:
                return old.source_to_public_delivery(url), False
            except Exception as exc:
                print(f'    Stand-in picture NOT reachable: {number}: {type(exc).__name__}: {str(exc)[:160]}',
                      flush=True)
                if token.get('spare_picture_url'):
                    return token['spare_picture_url'], False
                import vgtop_missing_art
                return vgtop_missing_art.make_url(number, name, 'Token'), False
        if url not in _checked_pictures:
            try:
                old.fetch_tts_like_image(url, limit=15_000_000)
                _checked_pictures.add(url)
                print(f'    Stand-in picture reachable: {number}', flush=True)
            except Exception as exc:
                print(f'    Stand-in picture NOT reachable: {type(exc).__name__}: {str(exc)[:160]}', flush=True)
        return url, False
    picture = str(token.get('picture') or '')
    print(f'    Token picture {number}: {picture!r}', flush=True)
    try:
        face, _, landscape = old.resolve_official_en_art(
            {'code': number, 'name': name, 'img': picture.split('cardlist/')[-1].lstrip('/')})
        return old.normalized_landscape_face(face, landscape), landscape
    except Exception as exc:
        print(f'    Token art unavailable {number}: {type(exc).__name__}: {str(exc)[:160]}', flush=True)
        import vgtop_missing_art
        return vgtop_missing_art.make_url(number, name, 'Token'), False


NEW_OVER_RULE = ('(New Over Trigger rule from Jan 22, 2027: on a damage check, one of your units gets '
                 '[Power] +10000 instead of +100 million, turn one card in your damage zone face up, and add '
                 'an Over Shield ticket to your hand. It is removed from the game if it leaves (GC).)')


def add_new_rules(old, obj):
    """Owner's choice: show the new Sentinel and Over Trigger rules on every import path."""
    pending = list(obj.get('ObjectStates') or [])
    while pending:
        item = pending.pop()
        pending += item.get('ContainedObjects') or []
        if item.get('Name') != 'Card':
            continue
        head, mark, tail = str(item.get('Description') or '').partition('\n\nImage:')
        head = old.with_new_sentinel_rule(head)
        if OVER_TRIGGER.search(_plain(head)) and NEW_OVER_RULE not in head:
            head = f'{head}\n{NEW_OVER_RULE}'
        item['Description'] = head + mark + tail


def add_to(old, obj, cards):
    """Append the token stack to a built deck. Never fails the import."""
    grades.add_to(old, obj)  # every import path passes through here
    try:
        add_new_rules(old, obj)
        wanted = find(old, cards)
        # Owner's rule: every deck gets the Over Shield ticket, no need to look for the over trigger.
        shield = next((t for t in wanted + catalogue(old) if _is_over_shield(t)), OVER_SHIELD_STAND_IN)
        if shield not in wanted:
            wanted = wanted + [shield]
        print(f'    Over Shield added: {shield["card_number"]}', flush=True)
        if _uses_veil(cards):
            veil = next((t for t in wanted + catalogue(old) if _is_veil_marker(t)), VEIL_STAND_IN)
            if veil not in wanted:
                wanted = wanted + [veil]
            print(f'    Veil marker added: {veil["card_number"]}', flush=True)
        wanted = _with_new_tokens(old, wanted, cards)
        back = old.asset_url(old.verify_public_card_back())
        stack = []
        with ThreadPoolExecutor(max_workers=5) as pool:
            faces = list(pool.map(lambda t: _face(old, t), wanted))
        for i, (token, (face, landscape)) in enumerate(zip(wanted, faces)):
            try:
                deck_id = 900 + i
                name = token.get('card_name') or 'Token'
                rules = _plain(token.get('text'))
                kind = ('marker' if 'marker, and cannot' in rules
                        else 'ticket' if 'ticket card' in rules else 'token')
                number = token['card_number']
                heading = 'ENGLISH ABILITIES (Bushiroad):'
                if token.get('stand_in'):
                    kind = token['stand_in']
                    number += ' (Japanese card, stand-in until the English one is listed)'
                    heading = (token.get('heading')
                               or 'ENGLISH ABILITIES (unofficial translation of the Japanese card):')
                description = (f'[VG_TOP_CARD]\n{name} ({kind})\nCard number: {number}\n\n'
                               f'{heading}\n{old.clean_card_text(token.get("text"))}')
                card = {
                    'Name': 'Card', 'Transform': old.tform_landscape(landscape), 'Nickname': name,
                    'Description': description, 'CardID': deck_id * 100, 'SidewaysCard': landscape,
                    'GUID': old.guid(),
                    'CustomDeck': {str(deck_id): {
                        'FaceURL': old.asset_url(face), 'BackURL': back, 'NumWidth': 1, 'NumHeight': 1,
                        'BackIsHidden': True, 'UniqueBack': False, 'Type': 0}},
                }
                stack.append(card)
            except Exception as exc:  # one bad picture must not cost the whole stack
                print(f'    Token left out: {token.get("card_number")}: '
                      f'{type(exc).__name__}: {str(exc)[:160]}', flush=True)
        if not stack:
            return obj
        place = old.tform(-9)  # beside the main and ride decks
        if len(stack) == 1:
            # A single card must be a Card, not a one-card pile.
            stack[0]['Transform'] = place
            obj['ObjectStates'].append(stack[0])
        else:
            obj['ObjectStates'].append({
                'Name': 'DeckCustom', 'Transform': place, 'Nickname': 'Tokens',
                'Description': 'One of each token or marker. Copy with Ctrl+C / Ctrl+V.',
                'DeckIDs': [c['CardID'] for c in stack],
                'CustomDeck': {k: v for c in stack for k, v in c['CustomDeck'].items()},
                'ContainedObjects': stack, 'GUID': old.guid(), 'SidewaysCard': False})
    except Exception as exc:
        print(f'    Tokens skipped: {type(exc).__name__}: {str(exc)[:200]}', flush=True)
    finally:
        homes.mark(obj)  # last, so the token stack is noted too
    return obj


# TEMPORARY, test server only: run the new token finder against the real site.
def _probe():
    import phase165_importer as old
    official = catalogue(old)
    for code in ('VL-SS01/001', 'VL-SS02/001', 'VL-BT01/001', 'DZ-SS19/001', 'DZ-BT18/001'):
        newtokens._found.clear()
        for card in newtokens.find(old, [code], official):
            print(f'    PROBE2 {code}: {card["card_number"]} {card["card_name"]!r} {card["stand_in"]} '
                  f'{card["picture_url"]} TEXT={card["text"][:600]!r}', flush=True)
            face, _ = _face(old, card)
            print(f'    PROBE2 face {face[:120]}', flush=True)
    print('    PROBE2 done', flush=True)


import os
if os.environ.get('RENDER_SERVICE_ID') == 'srv-dcm8v4rl550s73frdd20':
    threading.Timer(5, _probe).start()
