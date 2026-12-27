import json
import unittest

import vgtop_importer

LONG = '[AUTO]: When you play a normal order, call this card. ' * 30


def page(effect, rows=''):
    card = {'deckId': '12345', 'quantity': 4, 'currentZone': 'MAIN', 'cardNo': 'DZ-SS23/038',
            'cardPrint': {'cardNo': 'DZ-SS23/038', 'imageUrl': '',
                          'cardInfo': {'id': 'research-prison-dragon', 'cardName': 'Research Prison Dragon',
                                       'cardType': 'Normal Unit', 'effectText': effect}}}
    data = rows + 'a:' + json.dumps({'deckCards': [card]}) + '\n'
    return '<script>self.__next_f.push(' + json.dumps([1, data]) + ')</script>'


def effect_of(html):
    deck = vgtop_importer.parse_deck_html(html, 'https://vgtopdecks.com/decks/some-deck-12345')
    return deck['cards']['DZ-SS23/038']['effect']


class LongTextTest(unittest.TestCase):
    def row(self, ref, text):
        return f'{ref}:T{len(text.encode()):x},{text}'

    def test_pointer_is_followed(self):
        self.assertEqual(effect_of(page('$33', self.row('33', LONG))), LONG)

    def test_pointer_after_a_text_ending_in_a_letter(self):
        # text rows have no line break after them, so "...card" is followed directly by "33:T..."
        rows = self.row('32', 'draw 1 card') + self.row('33', LONG)
        self.assertEqual(effect_of(page('$33', rows)), LONG)

    def test_short_text_is_kept(self):
        self.assertEqual(effect_of(page('[CONT]: Boost.')), '[CONT]: Boost.')

    def test_missing_text_is_not_shown_as_a_pointer(self):
        self.assertEqual(effect_of(page('$99')), '')


if __name__ == '__main__':
    unittest.main()
