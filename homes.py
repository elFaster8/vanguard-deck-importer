"""Notes on every card which pile it came from, so the table's "new game" can rebuild the piles.

The note goes in GMNotes, which players don't see and which stays with a card inside any pile.
"""
import re

PREFIX = 'vg-pile:'
PILES = (' - Main deck', ' - Ride deck', ' - G deck', ' - G zone', ' - Crest')
EXTRA = re.compile(r'\((?:token|ticket|over ticket|marker)\)\nCard number')


def mark(obj):
    """Never fails the import."""
    try:
        for state in obj.get('ObjectStates') or []:
            name = str(state.get('Nickname') or '')
            if name.endswith(PILES):
                home = name
            elif name == 'Tokens' or EXTRA.search(str(state.get('Description') or '')):
                home = 'Tokens'
            else:
                continue
            cards = state.get('ContainedObjects') or ([state] if state.get('Name') == 'Card' else [])
            for card in cards:
                card['GMNotes'] = PREFIX + home
    except Exception as exc:
        print(f'    Piles not noted on the cards: {type(exc).__name__}: {str(exc)[:160]}', flush=True)
