import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import newtokens
import tokens
import vgtop_text


def listing(slug, name, *prints):
    return {'id': slug, 'cardName': name,
            'prints': [{'cardNo': no, 'imageUrl': f'/cards/{slug}.webp', 'language': lang} for no, lang in prints]}


class NewTokenTests(unittest.TestCase):
    def setUp(self):
        self.saved = vgtop_text._search_data, vgtop_text._parse, newtokens._text, tokens.catalogue
        self.asked = []
        site = {'VL-SS01': [listing('veil', 'Veil', ('VL-SS01/T01', 'JP')),
                            listing('over-shield', 'Over Shield', ('VL-BT01/T02', 'JP'), ('VL-SS01/T02', 'JP')),
                            listing('brand-new', 'Brand New', ('VL-SS01/T03', 'JP')),
                            listing('old-one', 'Old One', ('VL-SS01/T04', 'EN')),
                            listing('a-unit', 'A Unit', ('VL-SS01/001', 'JP'))]}

        def search(url, timeout):
            code = url.split('q=')[1].split('%2F')[0]
            self.asked.append(code)
            return code

        vgtop_text._search_data = search
        vgtop_text._parse = lambda stream: site.get(stream, [])
        newtokens._text = lambda old, slug: 'This card represents a marker.'
        newtokens._found.clear()

    def tearDown(self):
        vgtop_text._search_data, vgtop_text._parse, newtokens._text, tokens.catalogue = self.saved

    def test_only_unlisted_current_sets_are_searched_and_only_once(self):
        codes = ['VL-SS01/001', 'D-BT01/001', 'DZ-PR/002', 'DZ-BT01/003']
        official = [{'card_number': 'DZ-BT01/T01EN', 'card_name': 'Plant'}]
        found = newtokens.find(None, codes, official)
        newtokens.find(None, codes, official)
        self.assertEqual(self.asked, ['VL-SS01'])
        self.assertEqual([c['card_name'] for c in found], ['Veil', 'Over Shield', 'Brand New'])
        self.assertEqual(found[0]['picture_url'], 'https://img.vgtopdecks.com/cards/veil.webp')
        self.assertEqual(found[0]['stand_in'], 'marker')

    def test_hand_made_stand_ins_are_not_doubled(self):
        tokens.catalogue = lambda old: []
        wanted = [tokens.OVER_SHIELD_STAND_IN, tokens.VEIL_STAND_IN]
        result = tokens._with_new_tokens(None, wanted, [('VL-SS01/001', '')])
        self.assertEqual([t['card_name'] for t in result], ['Over Shield', 'Veil Marker', 'Brand New'])


if __name__ == '__main__':
    unittest.main()
