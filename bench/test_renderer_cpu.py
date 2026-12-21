import csv
import io
import json
from pathlib import Path
import tempfile
import unittest

from renderer_cpu import COLUMNS, DURATIONS, MODES, counters, report


class RendererCPU(unittest.TestCase):
    def setUp(self):
        self.run_data = dict(hidden=False, cpu=150, groups={"main": 5, "renderer": 110, "gpu-process": 35},
                             frames=list(range(-9600, 701, 5)), latency=[[1, 2]] * 5,
                             skips=900, metrics=dict(zip(DURATIONS, [9, 8, 6, 2, 0, 0]), LayoutCount=1))

    def test_invalid_counters(self):
        for value in (True, -1, None, 0.5):
            with self.assertRaises(ValueError):
                counters(dict(self.run_data, skips=value))
        for value in (False, -1, None, float("nan"), float("inf")):
            self.run_data["metrics"]["ScriptDuration"] = value
            with self.assertRaises(ValueError):
                counters(self.run_data)

    def test_missing_or_inactive_thread(self):
        with self.assertRaises(ValueError):
            counters({})
        for name in ("ThreadTime", "TaskDuration"):
            values = dict(self.run_data["metrics"], **{name: 0})
            with self.assertRaises(ValueError):
                counters(dict(self.run_data, metrics=values))

    def test_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for prefix in MODES:
                for i in (1, 2):
                    (folder / f"{prefix}{i}.json").write_text(json.dumps(self.run_data))
            out = io.StringIO()
            report(folder, out)
            rows = list(csv.reader(out.getvalue().splitlines()))
            self.assertEqual(rows[0], COLUMNS)
            self.assertEqual(len(rows), 9)
            self.assertTrue(all(len(row) == len(COLUMNS) for row in rows))
            first = dict(zip(COLUMNS, rows[1], strict=True))
            self.assertEqual(float(first["renderer_cpu"]), 110)
            self.assertEqual(float(first["gpu_process_cpu"]), 35)
            self.assertEqual(rows[1][-8:], ["900", "1", "9", "8", "6", "2", "0", "0"])
            (folder / "monce2.json").unlink()
            out = io.StringIO()
            with self.assertRaises(FileNotFoundError):
                report(folder, out)
            self.assertEqual(out.getvalue(), "")
