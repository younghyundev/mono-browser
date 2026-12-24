import io
import unittest
from unittest.mock import patch

import input_wake


class InputWakeTests(unittest.TestCase):
    def test_only_changes_input_path(self):
        source = input_wake.HEADER.read_text()
        result = input_wake.variant(source)
        before, after = source.split("    function prioritize(event)")
        self.assertTrue(result.startswith(before))
        self.assertTrue(result.endswith(after[after.index("    function step(t)"):]))
        self.assertEqual(result.count("timer = setTimeout(wake, 0);"), 1)
        with self.assertRaises(ValueError):
            input_wake.variant(result)

    def test_pair_order_and_selected_columns(self):
        stream = io.StringIO()
        with patch("pace_input.measure", return_value=[list(range(19))]):
            input_wake.benchmark(stream)
        rows = [line.split(",") for line in stream.getvalue().splitlines()[1:]]
        self.assertEqual([r[1] for r in rows], ["current", "deferred", "deferred", "current"] * 2)
        self.assertEqual(rows[0][2:], "3 7 8 9 10 11 12 13 14 17 18".split())

    def test_window_variant_counts_on_both_paths(self):
        source = input_wake.HEADER.read_text()
        current = input_wake.input_window(source, False)
        candidate = input_wake.input_window(source, True)
        self.assertIn("if (near) window.monoEarlyTicks++;", current)
        self.assertEqual(current.replace("!near || true", "!near || false"), candidate)
        with self.assertRaises(ValueError):
            input_wake.input_window(candidate, True)

    def test_game_report_rejects_mismatched_scale_before_writing(self):
        import json
        import tempfile
        from pathlib import Path
        stream = io.StringIO()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            (path / "c1.json").write_text(json.dumps({"size": [1, 1264, 711]}))
            with self.assertRaises(ValueError):
                input_wake.game_report(path, stream)
        self.assertEqual(stream.getvalue(), "")
