"""Writes "Grade: N" under each card's number, where the table reads it.

The table otherwise asks Bushiroad's English card list, which doesn't know cards that
are only out in Japanese.
"""
import re
from concurrent.futures import ThreadPoolExecutor

import vgtop_text

NUMBER = re.compile(r'Card number: ([^\n]+)')
ENGLISH = re.compile(r'EN(?:-[A-Z0-9]+)?$')  # the English card list knows these
GENERATOR = ('Energy Generator', '\u30a8\u30cd\u30eb\u30ae\u30fc\u30b8\u30a7\u30cd\u30ec\u30fc\u30bf\u30fc')


def _cards(obj):
    pending = [obj]
    while pending:
        item = pending.pop()
        pending += item.get('ContainedObjects') or []
        if item.get('Name') == 'Card':
            yield item


def _number(card):
    found = NUMBER.search(str(card.get('Description') or ''))
    return found.group(1).strip() if found else ''


def add_to(old, obj):
    """Never fails the import."""
    try:
        piles = [s for s in obj.get('ObjectStates') or [] if str(s.get('Nickname') or '').endswith('- Ride deck')]
        missing = sorted({
            _number(c).upper() for pile in piles for c in _cards(pile)
            if _number(c) and not any(n in str(c.get('Nickname') or '') for n in GENERATOR)
            and not ENGLISH.search(_number(c).upper()) and _number(c).upper() not in vgtop_text.GRADES
            and _number(c).upper() not in vgtop_text.DECK_GRADES})
        if missing:
            with ThreadPoolExecutor(max_workers=4) as pool:
                list(pool.map(lambda code: vgtop_text.english_text(old, code), missing))
        for pile in obj.get('ObjectStates') or []:
            for card in _cards(pile):
                number, text = _number(card), str(card.get('Description') or '')
                grade = vgtop_text.DECK_GRADES.get(number.upper(), vgtop_text.GRADES.get(number.upper()))
                if grade is not None and '\nGrade: ' not in text:
                    line = f'Card number: {number}'
                    card['Description'] = text.replace(line, f'{line}\nGrade: {grade}', 1)
        ride = [c for pile in piles for c in _cards(pile)]
        known = sum('\nGrade: ' in str(c.get('Description') or '') for c in ride)
        print(f'    Grades written on {known} of {len(ride)} ride deck cards', flush=True)
    except Exception as exc:
        print(f'    Grades not added: {type(exc).__name__}: {str(exc)[:160]}', flush=True)
