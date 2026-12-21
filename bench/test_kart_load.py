import unittest

from kart_load import metal_rate, summarize


class LoadTests(unittest.TestCase):
    def setUp(self):
        times = list(range(-10000, 730, 5))
        self.trace = dict(frames=times, fallback=False,
                          latency=[[1, 3]] * 5, releases=[[2, 4]] * 4)

    def test_compositor_uses_its_own_clock(self):
        self.trace["draw"] = list(range(-10000, 730, 10))
        row = summarize(self.trace)
        self.assertEqual(row[:3], [200, 200, 5])
        self.assertEqual(row[-5:], [100, 100, 10, None, None])

    def test_metal_counter_uses_observed_duration(self):
        self.trace["metal"] = [[.5, 1000000], [5, 4000000], [10, 20000000]]
        self.assertEqual(summarize(self.trace)[-5:], [None, None, None, 3, 2])

    def test_bad_counter_or_clock(self):
        for samples in ([], [[0, True], [9, 42]], [[0, 1], [9, 1]], [[0, 4], [5, 2], [10, 7]],
                        [[0, 1], [0, 2], [9, 3]], [[0, 1], [8, 2]],
                        [[0, 1], [float("nan"), 2]]):
            with self.assertRaises(ValueError):
                metal_rate(samples)

    def test_missing_or_mixed_pass(self):
        with self.assertRaises(ValueError):
            summarize(self.trace)
        with self.assertRaises(ValueError):
            summarize(dict(self.trace, draw=[], metal=[]))
