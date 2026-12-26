"""Tokens and markers with no English card yet, found on VGTopDecks by set number.

Japanese cards often arrive with no text, so this goes by the deck's sets instead of by
wording: every token card (SET/T..) of a current set that has no official English tokens.
"""
import re
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode

import vgtop_text

IMAGE_SITE = 'https://img.vgtopdecks.com'
HEADING = 'ENGLISH ABILITIES (VGTopDecks community):'
KEEP = 3600  # seconds; a set that is still being revealed gains cards
_found = {}  # set code -> (when, records)


def _text(old, slug):
    """The card page's effect lines. Token cards have no [AUTO] marks, so take the box as it is."""
    _, stream, _ = vgtop_text._read(old, f'{vgtop_text.SITE}/cards/{slug}', 8)
    rows, boxes = vgtop_text._rows(stream), []
    for value in rows.values():
        vgtop_text._line_boxes(value, boxes)
    return vgtop_text._tidy(vgtop_text._render(boxes[0], rows, stream, [])) if boxes else ''


def _record(old, card, number, image):
    slug, text = str(card.get('id')), ''
    if re.fullmatch(r'[a-z0-9][a-z0-9-]*', slug):
        try:
            text = _text(old, slug)
        except Exception as exc:  # the picture alone is still worth having
            print(f'    New token text failed, {number}: {type(exc).__name__}: {str(exc)[:100]}', flush=True)
    low = text.lower()
    kind = 'marker' if 'marker' in low else 'ticket' if 'ticket' in low else 'token'
    return {'stand_in': kind, 'card_number': number, 'card_name': str(card['cardName']),
            'picture_url': IMAGE_SITE + image, 'text': text, 'heading': HEADING}


def _set_cards(old, set_code):
    when, records = _found.get(set_code, (0, []))
    if time.time() - when < KEEP:
        return records
    url = vgtop_text.SITE + '/cards?' + urlencode({'q': set_code + '/T'})
    wanted = re.compile(re.escape(set_code) + r'/T\d+')
    records, seen = [], set()
    for card in vgtop_text._parse(vgtop_text._search_data(url, 8)):
        if not card.get('cardName') or not card.get('id') or card['id'] in seen:
            continue
        prints = [p for p in card.get('prints') or [] if isinstance(p, dict)]
        if any(str(p.get('language')).upper() == 'EN' for p in prints):
            continue  # listed in English: the official token list has it
        match = next((p for p in prints if wanted.fullmatch(str(p.get('cardNo') or '').upper())
                      and str(p.get('imageUrl') or '').startswith('/')), None)
        if match:
            seen.add(card['id'])
            records.append(_record(old, card, str(match['cardNo']).upper(), match['imageUrl']))
    _found[set_code] = (time.time(), records)
    return records


def find(old, codes, official):
    """codes: the deck's card numbers. official: the English token list."""
    listed = {card['card_number'].split('/')[0] for card in official}
    sets = sorted({str(code).split('/')[0].upper() for code in codes if '/' in str(code)})
    sets = [s for s in sets
            if s.startswith(('DZ-', 'VL-')) and not s.endswith('PR') and s not in listed]

    def look(set_code):
        try:
            return _set_cards(old, set_code)
        except Exception as exc:  # the site being down must not cost the deck its tokens
            print(f'    New token search failed, {set_code}: {type(exc).__name__}: {str(exc)[:100]}', flush=True)
            return []

    with ThreadPoolExecutor(max_workers=4) as pool:
        return [card for cards in pool.map(look, sets) for card in cards]
