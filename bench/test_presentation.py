import unittest

from presentation import REPORT, SUBMIT, SWAP, feedback_groups, presented, summarize


DRAW = ("DrawFrame", "I", 1, None, 0, None)


def report(start, end, state="STATE_PRESENTED_ALL", key="0x1"):
    return [(name, phase, 1, key, ts, status) for name, phase, ts, status in (
        (REPORT, "b", start - 1, state), (SUBMIT, "b", start, None),
        (SWAP, "b", start + 100, None), (SWAP, "e", end, None),
        (SUBMIT, "e", end, None), (REPORT, "e", end, None))]


class PresentationTest(unittest.TestCase):
    def test_reused_ids_duplicates_and_partial(self):
        first = report(0, 200)
        second = report(300, 500)
        self.assertEqual(presented([DRAW] + first + report(0, 200, key="0x2") +
                                   second + report(700, 900, "STATE_PRESENTED_PARTIAL")),
                         [(0, 100, 200), (300, 400, 500)])

    def test_mismatched_stages(self):
        for records in [report(0, 50), report(0, 200)[:2] + report(0, 200),
                        report(0, 200)[:3] + report(0, 200)[4:]]:
            with self.assertRaises(ValueError):
                presented([DRAW] + records)

    def test_fixed_anchor_and_latest_submission(self):
        self.assertEqual(feedback_groups([(20, 30, 111), (10, 20, 110), (40, 60, 112)]),
                         {110: 20, 112: 40})

    def test_missing_time(self):
        with self.assertRaises(ValueError):
            presented([DRAW, (REPORT, "b", 1, "x", None, None)])

    def test_window_edges_do_not_share_latency_groups(self):
        events = [DRAW]
        for t in (-10000, -1, 0, 300000, 619999, 620000, 630000):
            events += report(t - (500 if t in (0, 619999) else 200), t, key=str(t))
        values = summarize(dict(events=events, frames=list(range(-5, 630, 5)), hidden=False))
        self.assertEqual(values[2:5], [3, 3, 3])
        self.assertEqual(values[-1], .5)

    def test_boost_window(self):
        events = [DRAW]
        for t in range(-10000, 640000, 10000):
            events += report(t - 500, t)
        trace = dict(events=events, frames=list(range(-5, 630, 5)), hidden=False)
        self.assertEqual(summarize(trace), [200, 5, 62, 62, 62, 100, 10, .1, .4, .4, .5, .5])
        with self.assertRaises(ValueError):
            summarize(dict(trace, hidden=True))
