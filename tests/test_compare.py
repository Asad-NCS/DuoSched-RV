import unittest
from compare import compare, summarize

STRICT = 'BEGIN strict mix 3 4 0 0 2\nT 1 3 0 1 1\nT 2 3 0 2 1\nEND\n'
BUDGET = 'BEGIN budget mix 3 4 0 0 2\nT 1 3 0 1 1\nT 2 4 1 1 1\nEND\n'


class CompareTests(unittest.TestCase):
    def test_gap_breaks_streak(self):
        stats = summarize([(4, 3, 0, 1, 1), (7, 3, 0, 1, 2), (8, 3, 0, 2, 2)])
        self.assertEqual((stats['longest'], stats['missing']), (2, 2))

    def test_medians(self):
        b = (BUDGET * 2 + STRICT.replace('strict', 'budget')).splitlines()
        stats = compare((STRICT * 3).splitlines(), b)['mix']
        self.assertEqual(stats['strict']['median'], 0)
        self.assertEqual(stats['budget']['median'], 50)
        self.assertEqual(stats['budget']['lo'], 0)

    def test_reject_mismatched_inputs(self):
        for a,b in [('', ''), (BUDGET, STRICT), (STRICT, BUDGET.replace('mix','sleep'))]:
            with self.assertRaises(ValueError):
                compare(a.splitlines(), b.splitlines())
