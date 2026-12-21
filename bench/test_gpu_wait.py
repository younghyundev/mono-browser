import math
import unittest
from gpu_wait import wait_metrics, webgl_overlap

WAIT = "CommandBufferProxyImpl::WaitForGetOffset"
QUERY = "GLES2Implementation::GetProgramiv"


class WaitMetrics(unittest.TestCase):
    def test_nested_events_and_duplicate_wait(self):
        events = [[10, 20, 2, WAIT], [8, 24, 2, QUERY], [10, 20, 2, WAIT],
                  [9, 22, 2, "ImplementationBase::WaitForCmd"]]
        self.assertEqual(wait_metrics(events, 0, 620), (20, 20, 20))

    def test_overlapping_threads_and_window_edges(self):
        events = [[-10, 25, 1, WAIT], [10, 20, 2, WAIT], [28, 16, 3, WAIT],
                  [-10, 50, 4, QUERY]]
        self.assertEqual(wait_metrics(events, 0, 35), (20, 35, None))

    def test_webgl_starts_exclude_nested_flushes(self):
        events = [[10, 20, 2, WAIT], [1, 3, 1, WAIT], [10, 1, 3, "WebGL"],
                  [13, 1, 3, "CommandBuffer::Flush"], [30, 1, 3, "WebGL"]]
        self.assertEqual(webgl_overlap(events, 0, 620), (1, 1))

    def test_webgl_clips_edges_without_double_counting(self):
        events = [[10, 20, 2, WAIT], [8, 6, 3, "WebGL"], [12, 7, 4, "WebGL"],
                  [27, 8, 3, "WebGL"]]
        self.assertEqual(webgl_overlap(events, 0, 620), (2, 12))

    def test_missing_or_corrupt_trace(self):
        for events in ([], [[0, -1, 1, WAIT]], [[math.nan, 10, 1, WAIT]],
                       [[0, 1, 1, QUERY]], [[-20, 10, 1, WAIT]]):
            with self.assertRaises(ValueError):
                wait_metrics(events, 0, 620)


if __name__ == "__main__":
    unittest.main()
