import csv
import io
import json
from pathlib import Path
import tempfile
import unittest

from v8_cpu import COLUMNS, MODES, report, sample_counts, summary


class V8CPU(unittest.TestCase):
    def setUp(self):
        self.run_data = dict(hidden=False, cpu=150, groups={"main": 5, "renderer": 110, "gpu-process": 35},
                             frames=list(range(-9600, 701, 5)), latency=[[1, 2]] * 5, limit=4192 << 20,
                             metrics={"ThreadTime": 9, "ScriptDuration": 6})

    def test_no_function_names_in_counts(self):
        profile = {"nodes": [{"id": i, "callFrame": {"functionName": name}}
                             for i, name in enumerate(["(garbage collector)", "private", "(idle)"])],
                   "samples": [1, 1, 2, 0]}
        self.assertEqual(sample_counts(profile), {"gc": 1, "other": 2, "idle": 1})

    def test_empty_profile(self):
        for profile in ({"nodes": []}, {"nodes": [], "samples": []}):
            with self.assertRaises(ValueError):
                sample_counts(profile)

    def test_invalid_measurements(self):
        for value in (0, -1, True, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                summary(dict(self.run_data, limit=value), False)
            for key in ("ScriptDuration", "ThreadTime"):
                values = dict(self.run_data["metrics"], **{key: value})
                with self.assertRaises(ValueError):
                    summary(dict(self.run_data, metrics=values), False)

    def test_separate_profiles(self):
        for counts in (None, {}, {"other": 0}, {"gc": -1}, {"name": 1}, {"other": True}):
            with self.assertRaises(ValueError):
                summary(dict(self.run_data, samples=counts), True)
        with self.assertRaises(ValueError):
            summary(dict(self.run_data, samples={"gc": 2}), False)

    def test_compare(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for prefix, limit in zip(MODES, (4192, 4288)):
                run = dict(self.run_data, limit=limit << 20)
                for suffix in ("1", "2", "Prof"):
                    if suffix == "Prof":
                        run["samples"] = {"gc": 2, "other": 500}
                    (folder / f"{prefix}{suffix}.json").write_text(json.dumps(run))
            out = io.StringIO()
            report(folder, out)
            rows = list(csv.DictReader(out.getvalue().splitlines()))
            self.assertEqual(len(rows), 6)
            self.assertEqual(list(rows[0]), COLUMNS)
            self.assertEqual([r["gc"] for r in rows], ["", "", "2"] * 2)
            self.assertEqual(float(rows[-1]["heap_limit_mib"]), 4288)
            (folder / "mvlarge1.json").write_text(json.dumps(self.run_data))
            out = io.StringIO()
            with self.assertRaises(ValueError):
                report(folder, out)
            self.assertEqual(out.getvalue(), "")
            for suffix in ("1", "2", "Prof"):
                (folder / f"mvlarge{suffix}.json").write_bytes((folder / f"mvdef{suffix}.json").read_bytes())
            with self.assertRaisesRegex(ValueError, "larger heap"):
                report(folder, out)
            self.assertEqual(out.getvalue(), "")
