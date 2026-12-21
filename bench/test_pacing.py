import unittest

from pacing import interval_stats, segment_rows, metrics, release_metrics, scheduler_metrics


class PacingTests(unittest.TestCase):
    def setUp(self):
        self.trace = dict(frames=[-9500, -9000, -8900, -4700, -10, 10, 15, 20, 620, 630],
                          latency=[[1, n] for n in range(1, 6)])

    def test_invalid_keydown_timing(self):
        for pair in ([3, 2], [True, 2], [1, float("nan")], None, [-1, 2]):
            self.trace["latency"][0] = pair
            with self.assertRaises(ValueError):
                metrics(self.trace)

    def test_boundaries_and_slowest(self):
        _, _, low, peak, over8, over16, key = metrics(self.trace)
        self.assertEqual((peak, over8, over16, key), (600, 2, 2, 3))
        self.assertAlmostEqual(low, 1000 / 600)

    def test_ceil_one_percent(self):
        self.trace["frames"] = [-9500, -9000, -8900, -4700, *range(0, 610, 5), 620]
        self.assertAlmostEqual(metrics(self.trace)[2], 2000 / (15 + 5))

    def test_percentile_and_low_use_boundary_gaps(self):
        # 98 complete 4 ms intervals and two longer intervals crossing the edges.
        times = [-9, *range(1, 394, 4), 413]
        self.assertEqual(interval_stats(times, 0, 395), [250, 50, 10, 20, 2, 1])

    def test_segment_report_keeps_input_medians_run_wide(self):
        self.trace.update(frames=list(range(-9800, 700, 5)), releases=[[1, 2]] * 4)
        rows = segment_rows(self.trace)
        self.assertEqual([r[0] for r in rows], ["drive", "drift", "boost"])
        for row in rows:
            self.assertEqual(row[1:], [200, 200, 5, 5, 0, 0, 3, 2, 2, 1])

    def test_incomplete(self):
        self.trace["latency"].pop()
        with self.assertRaises(ValueError):
            metrics(self.trace)

    def test_final_accelerator_release_is_optional(self):
        self.trace["releases"] = [[1, 3], [1, 4], [1, 5], [1, 6]]
        self.assertEqual(release_metrics(self.trace), [4.5, 2, 3.5])
        self.trace["releases"].append([2, 50])
        self.assertEqual(release_metrics(self.trace), [4.5, 2, 3.5])

    def test_invalid_release_trace(self):
        for data in (None, [None] * 4, [[True, 2]] * 4, [[1, 3]] * 3, [[2, 1]] * 4, [[1, float("nan")]] * 4):
            self.trace["releases"] = data
            with self.assertRaises(ValueError):
                release_metrics(self.trace)

    def test_scheduler_counts_boundary_stalls_and_distinguishes_baseline(self):
        self.trace["frames"] = [-9800, *range(-9690, 621, 5), 750]
        for flag, expected in [(None, None), (False, 0), (True, 1)]:
            self.trace["fallback"] = flag
            self.assertEqual(scheduler_metrics(self.trace), [110, 1, 1, expected])

    def test_drive_requires_full_coverage(self):
        self.trace["fallback"] = False
        with self.assertRaisesRegex(ValueError, "incomplete measurement window"):
            scheduler_metrics(self.trace)

    def test_invalid_scheduler_state(self):
        self.trace["fallback"] = "false"
        with self.assertRaises(ValueError):
            scheduler_metrics(self.trace)
