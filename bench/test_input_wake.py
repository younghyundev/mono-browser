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
        with patch.object(input_wake, "measure", return_value=[list(range(19))]):
            input_wake.benchmark(stream)
        rows = [line.split(",") for line in stream.getvalue().splitlines()[1:]]
        self.assertEqual([r[1] for r in rows], ["current", "deferred", "deferred", "current"] * 2)
        self.assertEqual(rows[0][2:], "3 7 8 9 10 11 12 13 14 17 18".split())
