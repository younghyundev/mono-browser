import unittest

from queue_heap import validate


class TraceTest(unittest.TestCase):
    def setUp(self):
        self.events = [
            dict(name="queue-0-" + tag, ph="I", pid=1, tid=2, ts=ts)
            for tag, ts in (("control", 1), ("start", 10), ("end", 20))
        ]
        self.gc = dict(name="MajorGC", ph="X", pid=1, tid=2, ts=2, dur=5)

    def test_ignore_other_renderer(self):
        validate([*self.events, self.gc, dict(self.gc, pid=3, ts=12)], 1)

    def test_require_control(self):
        with self.assertRaisesRegex(RuntimeError, "Missing forced"):
            validate(self.events, 1)

    def test_overlapping_collection(self):
        for ts in (8, 12, 19):
            with self.assertRaisesRegex(RuntimeError, "GC during"):
                validate([*self.events, self.gc, dict(self.gc, name="MinorGC", ts=ts)], 1)
