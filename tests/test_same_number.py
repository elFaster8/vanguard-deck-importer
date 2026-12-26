import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import phase165_importer as old


class SameNumberTests(unittest.TestCase):
    def test_shared_numbers(self):
        for code in ('DZ-BT17/105', 'D-BT05/034', 'DZ-TB01/001'):
            self.assertTrue(old.same_number_in_english(code), code)

    def test_numbers_that_can_be_another_card_in_english(self):
        for code in ('DZ-BT09/SR26', 'DZ-BT17/FR26', 'D-BT12/FFR12', 'DZ-BT11/EX21', 'DZ-BT11/EX20', 'DZ-BT11/EXS01', 'D-BT11/EX04', 'D-BT05/SP22',
                     'DZ-SS11/005', 'D-PR/856'):
            self.assertFalse(old.same_number_in_english(code), code)

    def test_the_official_list_is_not_asked_about_them(self):
        real = old.fetch

        def refuse(*args, **kwargs):
            raise AssertionError('asked the official list')
        old.fetch = refuse
        try:
            self.assertEqual(old.official_english_translation('DZ-BT11/EX21'), (None, None))
            self.assertEqual(old.official_english_translation('D-PR/856'), (None, None))
        finally:
            old.fetch = real

    def test_an_english_card_with_another_grade_is_refused(self):
        real_fetch, real_base = old.fetch, old.en_card_api_base
        old.en_card_api_base = lambda timeout=25: 'https://en.cf-vanguard.com/x'
        old.fetch = lambda url, *a, **k: (b'{"card": {"card_number": "DZ-BT11/021EN", "grade": "1", '
                                          b'"text": "Some other card."}}')
        try:
            old.parse_section([{'card_number': 'DZ-BT11/021', 'num': 1, 'grade': '0'},
                               {'card_number': 'D-PR/856', 'num': 1, 'grade': '-'}])
            self.assertEqual(old.vgtop_text.DECK_GRADES, {'DZ-BT11/021': 0})
            self.assertEqual(old.official_english_translation('DZ-BT11/021'), (None, None))
            self.assertNotIn('DZ-BT11/021', old.vgtop_text.GRADES)
            old.vgtop_text.DECK_GRADES['DZ-BT11/021'] = 1
            self.assertEqual(old.official_english_translation('DZ-BT11/021')[0], 'Some other card.')
        finally:
            old.fetch, old.en_card_api_base = real_fetch, real_base
            old.vgtop_text.DECK_GRADES.clear()
            old.vgtop_text.GRADES.clear()

    def test_a_lettered_number_uses_the_plain_number_of_its_set(self):
        import name_fallback
        real_page, real_text = name_fallback._page, old.official_english_translation
        name_fallback._page = lambda name, page: [
            {'name': name, 'card_number': n} for n in ('D-PR/1', 'DZ-BT09/FR26', 'DZ-BT09/041', 'DZ-BT09/SR26')]
        asked = []
        old.official_english_translation = lambda code, timeout=25: (asked.append(code) or 'text', 'url')
        try:
            text, heading = name_fallback.base_printing_text(old, old.vgtop_text, 'Name', 'DZ-BT09/SR26')
            self.assertEqual((text, asked), ('text', ['DZ-BT09/041']))
            self.assertIn('same card as DZ-BT09/041', heading)
            self.assertEqual(name_fallback.base_printing_text(old, old.vgtop_text, 'Name', 'DZ-SS11/SR01'),
                             (None, ''))
        finally:
            name_fallback._page, old.official_english_translation = real_page, real_text


if __name__ == '__main__':
    unittest.main()
