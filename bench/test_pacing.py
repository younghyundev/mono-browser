import unittest

from pacing import metrics


class PacingTests(unittest.TestCase):
    def setUp(self):
        self.trace = dict(frames=[-9500, -9000, -8900, -4700, -10, 10, 15, 20, 620, 630],
                          latency=[[1, n] for n in range(1, 6)])

    def test_boundaries_and_slowest(self):
        _, _, low, peak, over8, over16, key = metrics(self.trace)
        self.assertEqual((peak, over8, over16, key), (600, 2, 2, 3))
        self.assertAlmostEqual(low, 1000 / 600)

    def test_ceil_one_percent(self):
        self.trace["frames"] = [-9500, -9000, -8900, -4700, *range(0, 610, 5), 620]
        self.assertAlmostEqual(metrics(self.trace)[2], 2000 / (15 + 5))

    def test_incomplete(self):
        self.trace["latency"].pop()
        with self.assertRaises(ValueError):
            metrics(self.trace)
