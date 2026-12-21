import csv
import io
import json
from pathlib import Path
import tempfile
import unittest

from game_compare import COLUMNS, MODES, metrics, report


class GameComparison(unittest.TestCase):
    def setUp(self):
        self.run_data = dict(hidden=False, cpu=151.5, frames=list(range(-9600, 701, 5)),
                             draw=list(range(-9600, 701, 10)), latency=[[1, t] for t in (5, 2, 4, 8, 7)])

    def test_distinct_clocks(self):
        self.assertEqual(metrics(self.run_data), [200, 200, 5, 5, 0, 100, 100, 10, 10, 0, 5, 151.5])

    def test_untraced_breakdown(self):
        run = dict(self.run_data, groups={"main": 3, "renderer": 110, "gpu-process": 36, "utility": 2.5})
        with self.assertRaises(ValueError):
            metrics(run, cpu_only=True)
        del run["draw"]
        self.assertEqual(metrics(run, cpu_only=True), [200, 200, 5, 5, 0, 5, 151.5, 3, 110, 36, 2.5])
        for groups in (None, [], {"other": 151.5}):
            with self.assertRaises(ValueError):
                metrics(dict(run, groups=groups), cpu_only=True)
        for value in (-1, float("nan"), 100):
            run["groups"]["main"] = value
            with self.assertRaises(ValueError):
                metrics(run, cpu_only=True)

    def test_invalid_runs(self):
        for bad in (dict(hidden=True), dict(cpu=float("nan")), dict(frames=[-1, 1]),
                    dict(draw=[-10000, 619]), dict(latency=[[1, 2]])):
            with self.assertRaises(ValueError):
                metrics(dict(self.run_data, **bad))

    def test_only_publish_complete_series(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            output = io.StringIO()
            for mode in MODES:
                for take in ("warm", 1, 2, 3):
                    (folder / f"{mode}{take}.json").write_text(json.dumps(self.run_data))
            report(folder, output)
            rows = list(csv.reader(output.getvalue().splitlines()))
            self.assertEqual(rows[0], COLUMNS)
            self.assertEqual(len(rows), 10)
            self.assertTrue(all(len(row) == len(COLUMNS) for row in rows))
            (folder / "p3.json").unlink()
            output = io.StringIO()
            with self.assertRaises(FileNotFoundError):
                report(folder, output)
            self.assertEqual(output.getvalue(), "")
