import unittest
from unittest.mock import patch

import gpu_queue


class QueueTrialsTest(unittest.TestCase):
    @patch("gpu_queue.measure")
    def test_alternate_with_same_seed_and_separate_traces(self, measure):
        measure.side_effect = lambda *args, **kw: [[args[2], "Pace-LL", args[4]]]
        rows = list(gpu_queue.trials("local", "app", 2, False))
        self.assertEqual(rows, [[1, "base", 60], [1, "double", 60],
                                [2, "double", 60], [2, "base", 60]])
        for call, (_, label, _) in zip(measure.call_args_list, rows):
            self.assertEqual(call.kwargs["switches"],
                             ("--double-buffer-compositing",) if label == "double" else ())
            self.assertEqual(call.args[3], 240)
            self.assertIsNone(call.kwargs["mode"])
            self.assertTrue(call.kwargs["low_latency"])
            self.assertFalse(call.kwargs["pipeline"])
            self.assertEqual(call.kwargs["exe"], "app")
            self.assertIsNone(call.kwargs["trace"])
            self.assertTrue(call.kwargs["cpu"])
        measure.reset_mock()
        with patch("gpu_queue.reduce_events", return_value=(.5, 3)):
            self.assertEqual(list(gpu_queue.trials("local", "app", 1, True)),
                             [[1, "base", .5, 3], [1, "double", .5, 3]])
        a, b = measure.call_args_list
        self.assertEqual(a.args[4], 24)
        self.assertFalse(a.kwargs["cpu"])
        self.assertIsNot(a.kwargs["trace"], b.kwargs["trace"])
