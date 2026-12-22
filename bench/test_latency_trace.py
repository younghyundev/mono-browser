import unittest

from latency_trace import WAIT, WaitTrace, reduce_events


class TraceTests(unittest.TestCase):
    def setUp(self):
        self.rows = [dict(name="mono-input-" + name, ph="I", ts=ts, pid=1, tid=2)
                     for name, ts in (("start", 1000), ("stop", 11000))]

    def test_union_across_threads_and_clipping(self):
        for ts, dur in [(500, 1000), (1100, 700), (10500, 800)]:
            self.rows.append(dict(name=WAIT, ph="X", ts=ts, dur=dur, pid=3, tid=ts))
        self.rows.append(dict(name=WAIT + "::ANGLE", ph="X", ts=1000, dur=9000))
        self.assertEqual(reduce_events(self.rows), (.7, 13))

    def test_missing_data(self):
        with self.assertRaises(ValueError):
            reduce_events(self.rows)
        with self.assertRaises(ValueError):
            reduce_events(self.rows[:1])
        with self.assertRaises(RuntimeError):
            WaitTrace().receive(dict(method="Tracing.tracingComplete",
                                     params=dict(dataLossOccurred=True)))
