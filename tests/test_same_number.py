import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import phase165_importer as old


class SameNumberTests(unittest.TestCase):
    def test_shared_numbers(self):
        for code in ('DZ-BT17/105', 'DZ-BT17/SR23', 'DZ-BT17/FR26', 'D-BT12/FFR12', 'DZ-TB01/001'):
            self.assertTrue(old.same_number_in_english(code), code)

    def test_numbers_that_can_be_another_card_in_english(self):
        for code in ('DZ-BT11/EX21', 'DZ-BT11/EX20', 'DZ-BT11/EXS01', 'D-BT11/EX04', 'D-BT05/SP22',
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


if __name__ == '__main__':
    unittest.main()
