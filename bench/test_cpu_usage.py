import subprocess
import unittest
from unittest.mock import patch

from cpu_usage import breakdown, percent, seconds, snapshot


class CpuUsage(unittest.TestCase):
    def test_time(self):
        self.assertAlmostEqual(seconds("1:03:02.59"), 3782.59)
        self.assertAlmostEqual(seconds("0:01.90"), 1.9)

    def test_process_tree(self):
        table = "3 2 0:02.00\n1 0 0:07.00\n2 1 0:03.00\n4 1 4:00.00\n"
        with patch("cpu_usage.subprocess.check_output", return_value=table):
            _, times = snapshot(2)
            self.assertEqual(times, {"2": 3, "3": 2})
            self.assertEqual(percent((1, times), (3, {"2": 5, "3": 3})), 150)
            with self.assertRaises(RuntimeError):
                snapshot(5)

    def test_reject_invalid_measurements(self):
        for end in [(1, {"2": 2}), (2, {"3": 2}), (2, {"2": 0})]:
            with self.assertRaises(ValueError):
                percent((1, {"2": 1}), end)

    def test_breakdown(self):
        start = (1, dict.fromkeys("1234", 1))
        end = (3, dict(zip("1234", (2, 3, 1.5, 1.25))))
        table = "1 S Browser\n2 R Helper --type=renderer\n3 S Helper --type=gpu-process\n4 S Helper --type=utility"
        with patch("cpu_usage.subprocess.check_output", return_value=table):
            self.assertEqual(breakdown(start, end, 1),
                             {"main": 50, "renderer": 100, "gpu-process": 25, "other": 12.5})
        with patch("cpu_usage.subprocess.check_output", return_value="1 S Browser"):
            with self.assertRaises(RuntimeError):
                breakdown(start, end, 1)
        with patch("cpu_usage.subprocess.check_output", return_value=table.replace("2 R", "2 Z")):
            with self.assertRaises(RuntimeError):
                breakdown(start, end, 1)
        with patch("cpu_usage.subprocess.check_output", side_effect=subprocess.CalledProcessError(1, "ps")):
            with self.assertRaises(RuntimeError):
                breakdown(start, end, 1)
