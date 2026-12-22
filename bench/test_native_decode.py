import unittest

from native_decode import FONT_EVENT, IMAGE_EVENT, KINDS, summarize


class DecodeTest(unittest.TestCase):
    def setUp(self):
        self.rows = []
        self.events = []
        for k, kind in enumerate(KINDS):
            for i in range(7):
                start = 100 * k + 10 * i
                self.rows.append(dict(kind=kind, round=i, ms=100 if not i else i, sync=i))
                target = IMAGE_EVENT if kind in ("bitmap", "blob") else FONT_EVENT
                self.events.extend([
                    dict(name="begin-" + kind, ph="I", ts=start, pid=1, tid=1),
                    dict(name=target, ph="X", ts=start + 1, pid=1, tid=1 if i % 2 else 2),
                    dict(name=target, ph="X", ts=start + 1, pid=2, tid=1),
                    dict(name=target, ph="X", ts=start + 3, pid=1, tid=1),
                    dict(name="end-" + kind, ph="I", ts=start + 3, pid=1, tid=1),
                ])

    def test_cold_separate_and_thread_counts(self):
        for row in summarize(self.rows, self.events[::-1]).values():
            self.assertEqual(row, dict(first_ms=100, first_events=1, warm_ms=3.5,
                                       warm_sync_ms=3.5, warm_events=6, warm_main=3))

    def test_reject_missing_mark_or_sample(self):
        with self.assertRaises(ValueError):
            summarize(self.rows, self.events[:-1])
        with self.assertRaises(ValueError):
            summarize(self.rows[1:], self.events)
