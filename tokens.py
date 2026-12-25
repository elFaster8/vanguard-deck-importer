"""Add one stack holding a single copy of each token a deck's cards can make.

Token cards are numbered <set>/T01, T02, ... on Bushiroad's card lookup. A token is
included when a card in the deck names it ("put a Zorro token").
"""
import json
import re
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode

MAX_PER_SET = 60
_sets = {}


def _plain(text):
    """Lower case without accents, so "Arsène" and "Arsene" match."""
    text = unicodedata.normalize('NFKD', str(text or ''))
    return ''.join(c for c in text if not unicodedata.combining(c)).casefold()


def _lookup(old, number):
    try:
        url = old.en_card_api_base(10) + '/card?' + urlencode({'cardno': number})
        raw = old.fetch(url, 2_500_000, accept='application/json', referer=old.EN_CARDLIST, timeout=10)
        card = json.loads(raw.decode('utf-8-sig')).get('card') or {}
    except Exception:
        return None
    return card if str(card.get('card_number') or '').upper() == number else None


def _set_tokens(old, set_code):
    if set_code not in _sets:
        numbers = [f'{set_code}/T{i:02d}EN' for i in range(1, MAX_PER_SET + 1)]
        with ThreadPoolExecutor(max_workers=8) as pool:
            found = [c for c in pool.map(lambda n: _lookup(old, n), numbers) if c]
        print(f'    Tokens listed for {set_code}: {len(found)}', flush=True)
        if not found:
            return []  # do not remember a failed or empty lookup
        _sets[set_code] = found
    return _sets[set_code]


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


def find(old, cards):
    """cards: (card number, English text) pairs. Returns the token records needed."""
    makers = [(code, _plain(text)) for code, text in cards
              if any(hint in _plain(text) for hint in HINTS)]
    if not makers:
        return []
    available = []
    for set_code in sorted({code.split('/')[0].upper() for code, _ in makers}):
        available += _set_tokens(old, set_code)
    wanted = [t for t in available if any(_named_in(t, text) for _, text in makers)]
    # A token may transform into another one, which the deck then needs too.
    for token in wanted:  # the list grows while it is walked
        for target in re.findall(r'Transform:\s*([^\n(]+)', str(token.get('text') or '')):
            for other in available:
                if _plain(_name(other)) == _plain(target).strip() and other not in wanted:
                    wanted.append(other)
    print(f'    Tokens for this deck: {[_name(t) for t in wanted]}', flush=True)
    return wanted


def _face(old, token):
    number, name = token['card_number'], token.get('card_name') or 'Token'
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


def add_to(old, obj, cards):
    """Append the token stack to a built deck. Never fails the import."""
    try:
        wanted = find(old, cards)
        if not wanted:
            return obj
        back = old.asset_url(old.verify_public_card_back())
        stack = []
        for i, token in enumerate(wanted):
            face, landscape = _face(old, token)
            deck_id = 900 + i
            name = token.get('card_name') or 'Token'
            description = (f'[VG_TOP_CARD]\n{name} (token)\nCard number: {token["card_number"]}\n\n'
                           f'ENGLISH ABILITIES (Bushiroad):\n{old.clean_card_text(token.get("text"))}')
            card = {
                'Name': 'Card', 'Transform': old.tform_landscape(landscape), 'Nickname': name,
                'Description': description, 'CardID': deck_id * 100, 'SidewaysCard': False,
                'GUID': old.guid(),
                'CustomDeck': {str(deck_id): {
                    'FaceURL': old.asset_url(face), 'BackURL': back, 'NumWidth': 1, 'NumHeight': 1,
                    'BackIsHidden': True, 'UniqueBack': False, 'Type': 0}},
            }
            stack.append(card)
        place = old.tform(-9)  # beside the main and ride decks
        if len(stack) == 1:
            # A single card must be a Card, not a one-card pile.
            stack[0]['Transform'] = place
            obj['ObjectStates'].append(stack[0])
        else:
            obj['ObjectStates'].append({
                'Name': 'DeckCustom', 'Transform': place, 'Nickname': 'Tokens',
                'Description': 'One of each token. Copy with Ctrl+C / Ctrl+V.',
                'DeckIDs': [c['CardID'] for c in stack],
                'CustomDeck': {k: v for c in stack for k, v in c['CustomDeck'].items()},
                'ContainedObjects': stack, 'GUID': old.guid(), 'SidewaysCard': False})
    except Exception as exc:
        print(f'    Tokens skipped: {type(exc).__name__}: {str(exc)[:200]}', flush=True)
    return obj
