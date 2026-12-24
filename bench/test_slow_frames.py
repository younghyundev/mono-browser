import unittest

from slow_frames import slow_frames


class SlowFrameTests(unittest.TestCase):
    def setUp(self):
        self.trace = {"hidden": False, "frames": [-9500, -9490, *range(-9486, 623, 4)]}

    def test_clips_merges_and_filters_threads(self):
        rows = slow_frames(self.trace, [
            [-9502, 5, "MinorGC", True], [-9499, 5, "MajorGC", True],
            [-9496, 3, "MinorGC", False], [-9492, 4, "FunctionCall", True],
            [-9492, 1, "IOSurfaceImageBacking::WaitForCommandsToBeScheduled", False],
            [-9494, 2, "CommandBufferProxyImpl::WaitForGetOffset", True],
        ])
        self.assertEqual(len(rows), 26)
        self.assertEqual(rows[0], dict(start_ms=-9500, gap_ms=10, gc_ms=6,
                                       js_ms=2, surface_wait_ms=1, command_wait_ms=2))

    def test_invalid_trace(self):
        for trace in (dict(self.trace, hidden=True), dict(self.trace, frames=[0, 1])):
            with self.assertRaises(ValueError):
                slow_frames(trace, [])
        with self.assertRaises(ValueError):
            slow_frames(self.trace, [[0, -1, "MinorGC", True]])
