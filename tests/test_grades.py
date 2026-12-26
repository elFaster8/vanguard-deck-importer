import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import grades
import name_fallback
import vgtop_text

# the card page's stat box as served: value, then label
PAGE = ('<html><body><script>var x="Grade 3 Grade"</script><p>[CONT]: a grade 3 or greater vanguard</p>'
        '<div><p>Grade<!-- --> <!-- -->1</p><p>Grade</p></div><div><p>8,000</p><p>Power</p></div></body></html>')


def card(number, name='Card'):
    return {'Name': 'Card', 'Nickname': name,
            'Description': f'[VG_TOP_CARD]\n{name}\nCard number: {number}\n\ntext\n\nImage: x'}


class GradeTests(unittest.TestCase):
    def setUp(self):
        vgtop_text.GRADES.clear()
        self.asked = []
        self.real = vgtop_text.english_text

        def fake(old, code, timeout=12):
            self.asked.append(code)
            vgtop_text.GRADES[code] = 2
            return 'text', 'url'
        vgtop_text.english_text = fake

    def tearDown(self):
        vgtop_text.english_text = self.real
        vgtop_text.GRADES.clear()

    def test_reads_the_stat_box_only(self):
        self.assertEqual(vgtop_text.card_grade(PAGE, ''), 1)
        self.assertIsNone(vgtop_text.card_grade('<p>a grade 3 vanguard</p>', ''))

    def test_writes_known_grades_and_looks_up_missing_ride_cards(self):
        vgtop_text.GRADES.update({'DZ-SS19/001': 3, 'D-BT01/001': 0})
        ride = [card('DZ-SS19/001'), card('DZ-SS19/002'), card('D-PR/886', '\u30a8\u30cd\u30eb\u30ae\u30fc\u30b8\u30a7\u30cd\u30ec\u30fc\u30bf\u30fc'),
                card('DZ-BT01/002EN')]
        main = [card('D-BT01/001'), card('D-BT01/099')]
        obj = {'ObjectStates': [{'Nickname': 'T - Main deck', 'ContainedObjects': main},
                                {'Nickname': 'T - Ride deck', 'ContainedObjects': ride}]}
        grades.add_to(None, obj)
        self.assertEqual(self.asked, ['DZ-SS19/002'])
        self.assertIn('Card number: DZ-SS19/001\nGrade: 3\n\ntext', ride[0]['Description'])
        self.assertIn('Grade: 2', ride[1]['Description'])
        self.assertNotIn('Grade:', ride[2]['Description'])
        self.assertIn('Grade: 0', main[0]['Description'])
        self.assertNotIn('Grade:', main[1]['Description'])
        grades.add_to(None, obj)
        self.assertEqual(ride[0]['Description'].count('Grade:'), 1)

    def test_a_reprint_passes_its_grade_on(self):
        vgtop_text.GRADES['D-BT01/001'] = 3
        name_fallback._same_grade(vgtop_text, 'd-bt01/001', 'D-PR/1')
        self.assertEqual(vgtop_text.GRADES['D-PR/1'], 3)


if __name__ == '__main__':
    unittest.main()
