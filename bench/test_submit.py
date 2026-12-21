import unittest

from submit import summarize


class SubmissionTest(unittest.TestCase):
    def setUp(self):
        ticks = list(range(-4, 625, 4))
        self.trace = dict(draw={"renderer": ticks},
                          submit={"ui": [0, 300, 620], "renderer": [*ticks[:2], *ticks[1:]]},
                          swap={"gpu": list(range(-5, 626, 5))},
                          frames=[-9700, -9000, -4700, -8, *ticks],
                          latency=[[1, 2]] * 5, count=0,
                          events=[[5, 2, 10, "CommandBufferProxyImpl::WaitForGetOffset"]])

    def test_distinct_submission_instants_and_separate_swap_rate(self):
        row = summarize(self.trace)
        self.assertEqual(row["submit_hz"], 250)
        self.assertEqual(row["submit_peak_ms"], 4)
        self.assertEqual(row["swap_hz"], 200)
        self.assertEqual(row["swap_peak_ms"], 5)
        self.assertEqual(row["wait_peak_ms"], 2)

    def test_peak_spans_window_end(self):
        self.trace["submit"]["renderer"] = [*range(0, 617, 4), 654]
        row = summarize(self.trace)
        self.assertEqual(row["submit_peak_ms"], 38)
        self.assertEqual(row["submit_peak_start_ms"], 616)
        self.assertEqual(row["submit_hz"], 250)
        self.assertEqual(row["raf_peak_ms"], 4)

    def test_ambiguous_and_missing_threads(self):
        for change in (dict(draw={}), dict(submit={"ui": [0, 300, 620]}),
                       dict(swap={"a": [], "b": []})):
            with self.assertRaises(ValueError):
                summarize(dict(self.trace, **change))

    def test_invalid_submission_window(self):
        for times in ([0, 400, 300, 620], [1, 10, 620], [0, 10, 615]):
            with self.assertRaises(ValueError):
                summarize(dict(self.trace, submit={"renderer": times}))
