import unittest

from stalls import TASK, correlate, coverage, summarize


class StallTests(unittest.TestCase):
    def setUp(self):
        self.trace = dict(frames=[*range(-4, 617, 4), 654],
                          main=[[610, 50, TASK, 44], [613, 30, "FunctionCall", 28],
                                [615, 25, "v8.callFunction", 23], [635, 5, "MinorGC", 4],
                                [635, 3, "V8.GCScavenger", 2]],
                          events=[[654, 5, 1, "Proxy::WaitForGetOffset"]])

    def test_boundary_gap_and_full_task(self):
        row, = summarize(self.trace)
        self.assertEqual(row["gap_start_ms"], 616)
        self.assertEqual(row["gap_ms"], 38)
        self.assertEqual(row["task_ms"], 38)
        self.assertEqual(row["js_ms"], 27)
        self.assertEqual(row["gc_ms"], 5)
        self.assertEqual(row["wait_ms"], 0)
        self.assertEqual(row["full_task_wall_ms"], 50)
        self.assertEqual(row["full_task_cpu_ms"], 44)
        self.assertEqual(row["boost_longest_task_ms"], 10)
        self.assertEqual(row["boost_longest_js_ms"], 7)
        self.assertEqual(row["boost_longest_gc_ms"], 0)

    def test_clip_and_merge(self):
        self.assertEqual(coverage([(8, 11), (-1, 2), (1, 5), (12, 20)], 0, 10), 7)

    def test_idle_gap_and_missing_cpu_counter(self):
        row = correlate(self.trace, 100, 120)
        self.assertIsNone(row["full_task_wall_ms"])
        self.assertEqual(row["task_ms"], 0)
        self.trace["main"][0][3] = -0.001
        self.assertIsNone(summarize(self.trace)[0]["full_task_cpu_ms"])

    def test_all_slow_intervals_or_single_peak(self):
        self.trace["frames"] = [*range(0, 601, 4), 610, 620]
        self.assertEqual([r["gap_ms"] for r in summarize(self.trace)], [10, 10])
        self.trace["frames"] = list(range(0, 621, 4))
        self.assertEqual(len(summarize(self.trace)), 1)

    def test_missing_or_invalid_events(self):
        for change in (dict(main=[]), dict(events=[]), dict(main=[[0, -1, TASK, 0]]),
                       dict(frames=[1, 2, 625])):
            with self.assertRaises(ValueError):
                summarize(dict(self.trace, **change))
