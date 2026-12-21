import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from endurance import memory_values, report, summarize


class EnduranceTest(unittest.TestCase):
    def setUp(self):
        sample = dict(rss=4096, renderer=2048, gpu=1024, count=4, heap=2**20)
        self.trace = dict(frames=list(range(-9800, 701, 4)), fallback=None,
                          latency=[[1, 2]] * 5, hidden=False, elapsed=24,
                          restart=[0, 100, *range(104, 13001, 4)],
                          mem=[sample, dict(sample, rss=5120), dict(sample, heap=2**21)])

    def test_separate_restart_stall_and_drive(self):
        row = summarize(self.trace)
        self.assertEqual(row["restart_peak_ms"], 100)
        self.assertEqual(row["restart_over_50ms"], 1)
        self.assertEqual(row["restart_last_stall_end_ms"], 100)
        self.assertEqual(row["drive_p99_ms"], 4)
        self.assertEqual(row["over_16_67ms"], 0)
        self.assertEqual(row["drive_raf_hz"], 250)

    def test_restart_elapsed_uses_relative_times_and_strict_threshold(self):
        self.trace["restart"] = list(range(4000, 17001, 50))
        self.assertIsNone(summarize(self.trace)["restart_last_stall_end_ms"])
        self.trace["restart"].pop(4)
        self.assertEqual(summarize(self.trace)["restart_last_stall_end_ms"], 250)

    def test_first_peak_after_acceleration(self):
        self.trace["frames"] = [t for t in self.trace["frames"]
                                if not (-8700 < t < -8680 or -500 < t < -480)]
        row = summarize(self.trace)
        self.assertEqual(row["peak_at_s"], 1)
        self.assertEqual(row["drive_peak_ms"], 20)
        self.assertEqual(row["over_16_67ms"], 2)
        self.assertEqual(row["boost_peak_ms"], 4)

    def test_units_and_invalid_memory(self):
        samples = self.trace["mem"]
        row = memory_values(samples)
        self.assertEqual([row[k] for k in ("pre_rss_mib", "drive_rss_mib",
                                          "post_gpu_mib", "post_heap_mib")], [4, 5, 1, 2])
        for change in (dict(gpu=0), dict(renderer=9000), dict(count=3), dict(heap=-1)):
            with self.assertRaises(ValueError):
                memory_values([*samples[:2], dict(samples[2], **change)])

    def test_incomplete_or_hidden(self):
        for change in (dict(hidden=True), dict(restart=[0, 1]), dict(frames=[0, 4])):
            with self.assertRaises(ValueError):
                summarize(dict(self.trace, **change))

    def test_order(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.json"
            path.write_text(json.dumps(self.trace))
            with self.assertRaises(ValueError):
                report([path, path], io.StringIO())
