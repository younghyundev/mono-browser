import unittest

from v8_gc import collections, pacing_report, slow_gaps, summarize


class GCReport(unittest.TestCase):
    def setUp(self):
        sample = dict(renderer=2048, processes=2, heap=2**20)
        self.trace = dict(frames=[t for t in range(-9800, 701, 4) if not 100 < t < 120],
                          latency=[[1, 2]] * 5, fallback=None, pre=sample, post=sample,
                          limit=4192 * 2**20, gc=[[100, 13, "MajorGC"], [105, 2, "MinorGC"],
                                                [113, 2, "MajorGC"], [619, 4, "MinorGC"]])

    def test_nested_spans_and_one_slow_gap(self):
        row = summarize(self.trace)
        self.assertEqual(row["gc_ms"], 16)
        self.assertEqual(row["major_count"], 2)
        self.assertEqual(row["major_peak_ms"], 13)
        self.assertEqual(row["minor_peak_ms"], 2)
        self.assertEqual(row["slow_with_major"], 1)
        self.assertEqual(row["over_16_67ms"], 1)
        self.assertEqual(row["renderer_mib"], 2)
        self.assertEqual(row["js_used_mib"], 1)

    def test_gap_overlap_clips_to_drive(self):
        spans = collections([[615, 20, "MajorGC"]], -9700, 620)
        rows = list(slow_gaps([600, 610, 625, 640], spans, -9700, 620))
        self.assertEqual(rows, [(10.3, 10, 0, 0), (10.31, 15, 0, 5)])

    def test_boundaries_and_no_major(self):
        row = summarize(dict(self.trace, gc=[[-9701, 2, "MinorGC"], [620, 2, "MajorGC"]]))
        self.assertEqual(row["gc_ms"], 1)
        self.assertEqual(row["major_count"], 0)
        self.assertEqual(row["major_peak_ms"], 0)

    def test_invalid_trace(self):
        for events in ([], [[0, -1, "MinorGC"]], [[0, 2, "unknown"]],
                       [[float("nan"), 1, "MajorGC"]]):
            with self.assertRaises(ValueError):
                collections(events, 0, 620)
        for change in (dict(limit=-1), dict(post=dict(self.trace["post"], processes=3))):
            with self.assertRaises(ValueError):
                summarize(dict(self.trace, **change))

    def test_tail_counts_nested_gc_once(self):
        data = dict(self.trace, hidden=False, cpu=152, size=[1.25, 1584, 891])
        row = pacing_report(data)
        self.assertEqual(row["tail_count"], 26)
        self.assertEqual(row["tail_with_gc"], 1)
        self.assertEqual(row["tail_gc_ms"], 15)
        self.assertEqual(row["longest_gap_gc_ms"], 15)
        self.assertAlmostEqual(row["low_hz"], 26000 / (20 + 25 * 4))
        for change in (dict(hidden=True), dict(cpu=float("nan")), dict(cpu=0),
                       dict(size=[1, 1264, 711])):
            with self.assertRaises(ValueError):
                pacing_report(dict(data, **change))
