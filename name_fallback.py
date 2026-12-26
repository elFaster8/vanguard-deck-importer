"""Third text fallback: another printing of a card with exactly the same Japanese name.

Promos and new art versions often have no English under their own number. Deck Log's
own card search lists every printing of a name; the older number usually has text.
"""
import json
import urllib.request

SEARCH = 'https://decklog-en.bushiroad.com/system/app-ja/api/search/101'
REFERER = 'https://decklog-en.bushiroad.com/ja/'
PAGE_SIZE = 30
# Cards whose every printing is one and the same card, but whose new promo numbers
# VGTopDecks may not list yet. Japanese name -> its VGTopDecks page.
KNOWN_PAGES = {'\u30a8\u30cd\u30eb\u30ae\u30fc\u30b8\u30a7\u30cd\u30ec\u30fc\u30bf\u30fc': 'energy-generator'}


def _page(name, page):
    body = json.dumps({'param': {'keyword': name, 'keyword_type': ['name']}, 'page': page}).encode()
    request = urllib.request.Request(SEARCH, data=body, headers={
        'User-Agent': 'Mozilla/5.0', 'Referer': REFERER, 'Content-Type': 'application/json'})
    with urllib.request.urlopen(request, timeout=15) as response:
        rows = json.loads(response.read().decode('utf-8-sig'))
    return rows if isinstance(rows, list) else []


def other_printings(name, own_code, max_pages=4):
    """One card number per other set, for cards whose name is exactly `name`."""
    name, own_code = str(name or '').strip(), str(own_code).upper()
    if not name:
        return []
    found = {}
    for page in range(1, max_pages + 1):
        rows = _page(name, page)
        for row in rows:
            if not isinstance(row, dict) or str(row.get('name') or '').strip() != name:
                continue
            number = str(row.get('card_number') or '').upper()
            if '/' in number and number != own_code:
                # Promo numbers are unrelated to each other, so keep each one.
                key = number if 'PR/' in number else number.split('/')[0]
                found.setdefault(key, number)
        if len(rows) < PAGE_SIZE:
            break
    return list(found.values())


def _same_grade(vgtop, number, own_code):
    grade = vgtop.GRADES.get(number.upper())
    if grade is not None:
        vgtop.GRADES.setdefault(own_code.upper(), grade)


def english_text(old, vgtop, name, own_code):
    """Return (text, heading) from another printing, or (None, '')."""
    try:
        numbers = other_printings(name, own_code)
    except Exception as exc:
        print(f'    Name search failed for {own_code}: {type(exc).__name__}: {str(exc)[:100]}', flush=True)
        return None, ''
    print(f'    Name search {own_code}: other printings {numbers[:12]}', flush=True)
    numbers.reverse()  # the search lists newest first; older printings likelier have English
    known = vgtop.DECK_GRADES.get(own_code.upper())
    if known is not None:  # same name, so the same grade: a wrong card gets refused
        for number in numbers:
            vgtop.DECK_GRADES.setdefault(number.upper(), known)
    # Official text first, only from sets numbered alike in both languages.
    for number in [n for n in numbers if old.same_number_in_english(n)][:8]:
        text, _ = old.official_english_translation(number, timeout=8)
        if text:
            _same_grade(vgtop, number, own_code)
            return text, f'ENGLISH ABILITIES (Bushiroad, same card as {number}):'
    for number in numbers[:4]:
        text, _ = vgtop.english_text(old, number)
        if text:
            _same_grade(vgtop, number, own_code)
            return text, f'ENGLISH ABILITIES (VGTopDecks, unofficial, same card as {number}):'
    slug = KNOWN_PAGES.get(str(name or '').strip())
    if slug:
        text, _ = vgtop.page_text(old, slug)
        if text:
            return text, 'ENGLISH ABILITIES (VGTopDecks, unofficial, matched by name):'
    return None, ''
