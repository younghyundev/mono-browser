import unittest

from batch import measure


class BatchTest(unittest.TestCase):
    def test_idle(self):
        trace = dict(hidden=False, frames=list(range(100, 30101, 5)), n=6001)
        self.assertEqual(measure(trace), ["idle", 200, 200, 5, 5, 0, 0, "", "", "", ""])
        for change in (dict(hidden=True), dict(n=6002), dict(frames=[0, 10], n=2)):
            with self.assertRaises(ValueError):
                measure(trace | change)

    def test_drive(self):
        trace = dict(hidden=False, frames=list(range(-9800, 700, 5)),
                     latency=[[1, 2]] * 5, releases=[[1, 2]] * 4)
        self.assertEqual(measure(trace), ["drive", 200, 200, 5, 5, 0, 0, 2, 2, 1, 1])
