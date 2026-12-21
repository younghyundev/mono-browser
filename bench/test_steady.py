import unittest

from steady import counter_rate, summarize


class SteadyTest(unittest.TestCase):
    def setUp(self):
        ticks = list(range(-4, 625, 4))
        self.trace = dict(draw={"r": ticks}, submit={"r": ticks}, swap={"g": ticks},
                          frames=list(range(-9800, 625, 4)), count=0,
                          latency=[[1, 3]] * 5, releases=[[1, 2]] * 4,
                          events=[[0, 3, 1, "CommandBufferProxyImpl::WaitForGetOffset"],
                                  [2, 2, 2, "CommandBufferProxyImpl::WaitForGetOffset"]],
                          hidden=False, size=[0.8500000238, 1072, 603],
                          metal=[[0, 10], [11, 11000010]],
                          mem=dict(rss=4096, gpu=512, renderer=2048, count=7, heap=2**20))

    def test_units_and_overlapping_waits(self):
        row = summarize(self.trace)
        self.assertEqual(row["drive_hz"], 250)
        self.assertEqual(row["boost_wait_peak_ms"], 3)
        self.assertEqual(row["boost_wait_ms"], 4)
        self.assertEqual(row["metal_million_ticks_s"], 1)
        self.assertEqual(row["renderer_mib"], 2)
        self.assertEqual(row["js_heap_mib"], 1)
        self.assertEqual(row["keyup_ms"], 2)

    def test_counter_reset_and_bad_duration(self):
        for pair in ([], [[0, 2], [11, 1]], [[0, 1], [9, 2]], [[0, True], [11, 2]],
                     [[0, 1], [float("nan"), 2]], [[0, 1], [11, 1]]):
            with self.assertRaises(ValueError):
                counter_rate(pair)

    def test_mismatched_canvas_and_background(self):
        for change in [dict(size=[1, 1072, 603]), dict(hidden=True), dict(events=[])]:
            with self.assertRaises(ValueError):
                summarize(dict(self.trace, **change))
