import unittest

from restart_stalls import reduce_trace, summarize


class RestartStalls(unittest.TestCase):
    def setUp(self):
        self.run = dict(hidden=False, endmark=300, gaps=[[0, 90], [100, 250]],
                        draw=[80, 100, 110, 250], resources=[[-10, 125], [99, 11]],
                        loaf=[[110, 150, 100, [[110, 150, "resolve-promise", 0]]]],
                        main=[[90, 180, "RunMicrotasks", -1], [105, 10, "MajorGC", -1],
                              [106, 6, "V8.GC", -1], [110, 4, "GPU::WaitForGetOffset", -1],
                              [248, 5, "Layout", -1]])

    def test_clip_and_merge_within_category(self):
        self.assertEqual(summarize(self.run), [[100, 150, 140, 150, 10, 4, 2, 15, 2]])

    def test_trace_alignment(self):
        events = [dict(name=n, pid=1, tid=2, ts=t, ph="I") for n, t in
                  [("mono-restart-start", 1000), ("mono-restart-end", 301000), ("DrawFrame", 101000)]]
        events.append(dict(name="thread_name", pid=1, tid=2, ph="M", args={"name": "CrRendererMain"}))
        events.extend(dict(name="RunMicrotasks", pid=1, tid=i, ph="X", ts=101000, dur=101000)
                      for i in (2, 3))
        result = reduce_trace(self.run, events)
        self.assertEqual(result["main"], [[100, 101, "RunMicrotasks", -1]])
        self.assertEqual(result["draw"], [100])
        self.assertEqual(result["endmark"], 300)
        for event in events[:3]:
            event["ph"] = "i"
        self.assertEqual(result, reduce_trace(self.run, events))
        events[1]["tid"] = 3
        with self.assertRaises(ValueError):
            reduce_trace(self.run, events)

    def test_boundaries(self):
        for times in (dict(first=120, last=280), dict(last=150), dict(last=None)):
            with self.assertRaises(ValueError):
                summarize(dict(self.run, **times))
        self.assertEqual(len(summarize(dict(self.run, endmark=249.95, last=250))), 1)

    def test_invalid(self):
        for bad in [dict(hidden=True), dict(endmark=200), dict(draw=[]), dict(main=[]),
                    dict(gaps=[[0, 120], [100, 205]]), dict(resources=[[0, float("nan")]])]:
            with self.assertRaises(ValueError):
                summarize(dict(self.run, **bad))
