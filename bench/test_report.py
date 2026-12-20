import math
import unittest
from report import metrics
from boost import segment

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

    def test_reject_invalid_timing(self):
        for samples in ([], [5, 10], [0, 20, 10], [0, math.nan, 10]):
            with self.assertRaises(ValueError):
                segment(samples, 0, 10)


if __name__ == '__main__':
    unittest.main()
