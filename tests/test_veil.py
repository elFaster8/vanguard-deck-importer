import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import phase165_importer
import tokens


class Relay:
    def __init__(self, works=True):
        self.works = works

    def source_to_public_delivery(self, url):
        if not self.works:
            raise ValueError('gone')
        return phase165_importer.source_to_public_delivery.__name__ + ':' + url


class VeilTests(unittest.TestCase):
    def test_decks_that_need_the_marker(self):
        self.assertTrue(tokens._uses_veil([('VL-SS01/001', '')]))
        self.assertTrue(tokens._uses_veil([('D-BT01/001', 'Put a Veil marker on this circle.')]))
        self.assertTrue(tokens._uses_veil([('D-BT01/001', 'このサークルにベールマーカーを置く。')]))
        self.assertFalse(tokens._uses_veil([('D-BT01/001', 'Draw 1.'), ('VL-SS02/001', '')]))

    def test_the_webp_picture_goes_through_the_relay(self):
        face, sideways = tokens._face(Relay(), tokens.VEIL_STAND_IN)
        self.assertTrue(face.endswith(tokens.VEIL_STAND_IN['picture_url']))
        self.assertFalse(sideways)

    def test_a_missing_picture_still_gives_a_card(self):
        face, _ = tokens._face(Relay(works=False), tokens.VEIL_STAND_IN)
        self.assertIn('/placeholder?', face)

    def test_the_picture_is_an_allowed_link(self):
        source = tokens.VEIL_STAND_IN['picture_url']
        self.assertEqual(phase165_importer.ensure_public_https(source), source)


if __name__ == '__main__':
    unittest.main()
