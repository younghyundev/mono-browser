import unittest
from report import metrics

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

if __name__ == '__main__':
    unittest.main()
