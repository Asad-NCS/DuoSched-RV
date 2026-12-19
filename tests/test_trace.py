import unittest
from tools.trace import read_runs

SAMPLE = 'BEGIN budget mix 3 4 0 10 2\nT 11 3 0 2 1\nT 12 4 1 1 1\nEND\n'


class TraceTests(unittest.TestCase):
    def test_two_runs(self):
        self.assertEqual(len(list(read_runs((SAMPLE * 2).splitlines()))), 2)

    def test_invalid(self):
        for bad in [SAMPLE[:-5], SAMPLE.replace('10 2','10 3'),
                    SAMPLE.replace('3 0 2','3 0 3'), SAMPLE.replace('12 4','11 4'),
                    SAMPLE.replace('4 1 1','4 0 1')]:
            with self.assertRaises(ValueError):
                list(read_runs(bad.splitlines()))
