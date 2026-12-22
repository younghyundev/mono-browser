import unittest

from adaptive_load import summarize
from latency_trace import WAIT


class LoadTests(unittest.TestCase):
    def test_draw_rate_excludes_skips(self):
        frames = list(range(0, 20001, 4))
        data = dict(frames=frames, draws=frames[::2], rates=[[0, 240], [3100, 288]])
        events = [dict(name="mono-input-start", ph="I", ts=0, pid=1, tid=1),
                  dict(name=WAIT, ph="X", ts=100, dur=1000),
                  dict(name="mono-input-stop", ph="I", ts=4000000, pid=1, tid=1)]
        self.assertEqual(summarize(data, events),
                         ["240 288", 250, 125, 125, 8, 8, 500, 1, .025, 125])

    def test_truncated_recovery(self):
        with self.assertRaises(ValueError):
            summarize(dict(frames=[0, 20000], draws=[0, 16000]), [])
