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

    def test_the_spare_picture_is_used_when_the_first_is_gone(self):
        face, _ = tokens._face(Relay(works=False), tokens.VEIL_STAND_IN)
        self.assertEqual(face, tokens.VEIL_STAND_IN['spare_picture_url'])

    def test_both_pictures_are_allowed_links(self):
        spare = tokens.VEIL_STAND_IN['spare_picture_url']
        self.assertEqual(phase165_importer.ensure_deliverable_url(spare), spare)
        source = tokens.VEIL_STAND_IN['picture_url']
        self.assertEqual(phase165_importer.ensure_public_https(source), source)


if __name__ == '__main__':
    unittest.main()
