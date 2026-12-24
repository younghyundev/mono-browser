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

    def test_restart_collection_cost_and_recovery(self):
        prior = self.trace["mem"][0]
        after = dict(prior, rss=3072, renderer=1024, heap=2**19)
        # The restart clock may have a nonzero origin.
        times = [5000 + t for t in self.trace["restart"] if not 2000 < t < 2140]
        row = summarize(dict(self.trace, restart=times, gc=True, duration=138,
                             prior=prior, after=after))
        self.assertEqual(row["gc_call_ms"], 138)
        self.assertEqual(row["restart_2_3s_peak_ms"], 140)
        self.assertEqual(row["renderer_change_mib"], -1)
        self.assertEqual(row["heap_change_mib"], -0.5)
        self.assertEqual(row["restart_peak_ms"], 140)

    def test_control_and_invalid_collection_metadata(self):
        sample = self.trace["mem"][0]
        control = dict(self.trace, gc=False, duration=None, prior=sample, after=sample)
        self.assertIsNone(summarize(control)["gc_call_ms"])
        self.assertNotIn("gc_call_ms", summarize(self.trace))
        changed = summarize(dict(control, after=dict(sample, count=5)))
        self.assertEqual(changed["processes_3s"], 5)
        self.assertIsNone(changed["renderer_change_mib"])
        self.assertEqual(changed["heap_change_mib"], 0)
        for change in (dict(gc=True), dict(duration=1), dict(gc=1),
                       dict(gc=True, duration=float("nan")), dict(after=dict(sample, count=0))):
            with self.assertRaises(ValueError):
                summarize(dict(control, **change))

    def test_mixed_reports_are_rejected(self):
        sample = self.trace["mem"][0]
        control = dict(self.trace, gc=False, duration=None, prior=sample, after=sample, elapsed=50)
        with TemporaryDirectory() as tmp:
            paths = [Path(tmp) / name for name in ("one.json", "two.json")]
            for path, data in zip(paths, (self.trace, control)):
                path.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "Cannot mix"):
                report(paths, io.StringIO())

    def test_order(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.json"
            path.write_text(json.dumps(self.trace))
            with self.assertRaises(ValueError):
                report([path, path], io.StringIO())

    def test_stability_columns_are_opt_in(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.json"
            path.write_text(json.dumps(dict(self.trace, cpu=None, thermal=0)))
            default, expanded = io.StringIO(), io.StringIO()
            report([path], default)
            report([path], expanded, stability=True)
            self.assertNotIn("drive_low_hz", default.getvalue())
            header, row = expanded.getvalue().splitlines()
            self.assertTrue(header.endswith("drive_low_hz,cpu_percent,thermal_state"))
            # The 100 ms scene reload must not affect these 4 ms active frames.
            self.assertTrue(row.endswith(",250.0,,0"))

    def test_stability_samples(self):
        from endurance import stability_values
        trace = dict(self.trace, cpu=152.5, thermal=2)
        self.assertEqual(stability_values(trace),
                         dict(drive_low_hz=250, cpu_percent=152.5, thermal_state=2))
        for invalid in (dict(cpu=True), dict(cpu=-1), dict(cpu=float("inf")),
                        dict(thermal=-1), dict(thermal=4), dict(thermal=False)):
            with self.assertRaises(ValueError):
                stability_values(dict(trace, **invalid))
