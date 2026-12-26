import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import homes


def card(text='x'):
    return {'Name': 'Card', 'Description': text}


class HomeTests(unittest.TestCase):
    def test_every_pile_notes_itself_on_its_cards(self):
        main = {'Name': 'DeckCustom', 'Nickname': 'T - Main deck', 'ContainedObjects': [card(), card()]}
        solo = {'Name': 'Card', 'Nickname': 'Unit - G zone', 'Description': 'x'}
        token = {'Name': 'Card', 'Nickname': 'Over Shield',
                 'Description': '[VG_TOP_CARD]\nOver Shield (over ticket)\nCard number: T/2'}
        helper = {'Name': 'Block', 'Nickname': 'VG Stack Tooltip Reader - KEEP ON TABLE'}
        homes.mark({'ObjectStates': [main, solo, token, helper]})
        self.assertEqual({c['GMNotes'] for c in main['ContainedObjects']}, {'vg-pile:T - Main deck'})
        self.assertEqual(solo['GMNotes'], 'vg-pile:Unit - G zone')
        self.assertEqual(token['GMNotes'], 'vg-pile:Tokens')
        self.assertNotIn('GMNotes', helper)

    def test_the_token_stack(self):
        stack = {'Name': 'DeckCustom', 'Nickname': 'Tokens', 'ContainedObjects': [card()]}
        homes.mark({'ObjectStates': [stack]})
        self.assertEqual(stack['ContainedObjects'][0]['GMNotes'], 'vg-pile:Tokens')


if __name__ == '__main__':
    unittest.main()
