"""When a card's own picture can't be found, borrow it from another printing of the same card.

Special versions (frame rares and the like) sometimes have no picture on the official
site while the regular version does. Another printing is used only when it is clearly
the same card: same name, same era, and for English cards the same text and grade.
"""
import json
import re
from urllib.parse import urlencode

import name_fallback

MAX_TRIES = 4


def _era(code):
    head = str(code or '').upper().split('/')[0]
    if head.startswith('V-'):
        return 'v'
    if head.startswith('G-'):
        return 'g'
    if re.match(r'(?:D|DZ|VL)-|BCS', head):
        return 'current'
    return 'original'


def _plain(value):
    return re.sub(r'\W+', '', str(value or '')).casefold()


def _regular_first(number):
    """Plain numbers (041EN) before special ones (FR14EN, SR05EN, promos)."""
    tail = number.upper().split('/')[-1]
    return ('PR/' in number.upper(), not re.match(r'\d', tail), number)


def _ask(old, path, query):
    url = old.en_card_api_base(10) + path + '?' + urlencode(query)
    raw = old.fetch(url, 2_500_000, accept='application/json', referer=old.EN_CARDLIST, timeout=10)
    return json.loads(raw.decode('utf-8-sig'))


def _same_card(old, card):
    return (_plain(old.clean_card_text(card.get('text'))), str(card.get('grade') or ''))


def english_candidates(old, code, name):
    """[(number, picture path)] of other English printings of this exact card."""
    wanted = str(code or '').strip().upper()
    try:
        own = _ask(old, '/card', {'cardno': wanted}).get('card') or {}
        if str(own.get('card_number') or '').upper() != wanted:
            own = {}
    except Exception:
        own = {}
    name = str(own.get('card_name') or name or '').strip()
    if not _plain(name):
        return []
    found = []
    for card in _ask(old, '/cards', {'keyword': name, 'page': 1, 'per_page': 48}).get('items') or []:
        number = str(card.get('card_number') or '').upper()
        picture = str(card.get('picture') or '').split('cardlist/')[-1].lstrip('/')
        if (number and number != wanted and picture and _era(number) == _era(wanted)
                and _plain(card.get('card_name')) == _plain(name)):
            found.append((number, picture, card))
    if own:
        found = [f for f in found if _same_card(old, f[2]) == _same_card(old, own)]
    elif len({_same_card(old, f[2]) for f in found}) > 1:
        return []  # one name, different cards: can't tell which was meant
    found.sort(key=lambda f: _regular_first(f[0]))
    return [(number, picture) for number, picture, _ in found[:MAX_TRIES]]


def japanese_candidates(code, name):
    """[(number, picture path)] of other Japanese printings with exactly this name."""
    wanted, name = str(code or '').strip().upper(), str(name or '').strip()
    if not name:
        return []
    found = {}
    for row in name_fallback._page(name, 1):
        if not isinstance(row, dict) or str(row.get('name') or '').strip() != name:
            continue
        number = str(row.get('card_number') or '').upper()
        if number and number != wanted and row.get('img') and _era(number) == _era(wanted):
            found.setdefault(number, str(row['img']))
    return sorted(found.items(), key=lambda f: _regular_first(f[0]))[:MAX_TRIES]


def find(old, code, name, lang='en'):
    """(picture address, quality note, was sideways) from another printing, or None."""
    try:
        candidates = (japanese_candidates(code, name) if lang == 'jp'
                      else english_candidates(old, code, name))
    except Exception as exc:
        print(f'    Other-printing search failed for {code}: {type(exc).__name__}: {str(exc)[:100]}', flush=True)
        return None
    print(f'    Other printings to try for {code}: {[n for n, _ in candidates]}', flush=True)
    for number, picture in candidates:
        try:
            row = {'code': number, 'name': name, 'img': picture}
            if lang == 'jp':
                face, quality, landscape = old.resolve_ja_decklog_art(row)
            else:
                face, quality, landscape = old.resolve_official_en_art(row)
                face = old.normalized_landscape_face(face, landscape)
            print(f'    Using the picture of {number} for {code} (same card).', flush=True)
            return face, f'{quality} | picture of {number}, same card', landscape
        except Exception as exc:
            print(f'    Picture of {number} unavailable too: {type(exc).__name__}', flush=True)
    return None
