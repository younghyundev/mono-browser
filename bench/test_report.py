import math
import unittest
from report import metrics
from boost import segment, longest_slow_run

class FrameMetrics(unittest.TestCase):
    def test_constant(self):
        self.assertEqual(metrics([10]*1200), [100,100,10,10,0])

    def test_outlier(self):
        self.assertEqual(metrics([10]*99+[40])[1:], [25,10,10,1])

    def test_slowest_percent_is_averaged_before_inversion(self):
        self.assertEqual(metrics([10]*198+[30,50])[1], 25)

    def test_bad_samples(self):
        for samples in ([],[0,10],[-5],[float('nan')],[float('inf')]):
            with self.assertRaises(ValueError):
                metrics(samples)

class SegmentMetrics(unittest.TestCase):
    def test_boundary_stall_does_not_disappear(self):
        self.assertEqual(segment([-55, 5, 15, 25, 35], 0, 30), (100, 60))

    def test_duplicate_clock_samples(self):
        self.assertEqual(segment([0, 10, 10, 20], 0, 20), (100, 10))

    def test_adjacent_slow_frames(self):
        self.assertAlmostEqual(longest_slow_run([0, 18, 18, 32.8, 34], 0, 34, 8), 32.8)

    def test_budget_match_ends_run(self):
        self.assertEqual(longest_slow_run([-10, 5, 13, 35, 40], 0, 30, 8), 22)

    def test_invalid_budget(self):
        for budget in (0, -1, math.nan, math.inf):
            with self.assertRaises(ValueError):
                longest_slow_run([0, 10], 0, 10, budget)

    def test_reject_invalid_timing(self):
        for samples in ([], [5, 10], [0, 20, 10], [0, math.nan, 10]):
            with self.assertRaises(ValueError):
                segment(samples, 0, 10)


if __name__ == '__main__':
    unittest.main()
