import unittest

from input_feedback import key_spans, measure, outstanding, queue_metrics
from test_presentation import DRAW, report


class FeedbackTests(unittest.TestCase):
    def setUp(self):
        events = [DRAW]
        for t in range(-10000, 720000, 10000):
            events.extend(report(t - 1000, t))
        marks = {}
        inputs = []
        for i in range(3):
            start = 100000 * i
            marks[f"mono-down{i}"] = start
            marks[f"mono-tick{i}"] = start + 2000
            inputs.extend([["b", 1, "id", start - 500, "KEY_PRESSED", True],
                           ["e", 1, "id", start + 10000, None, False]])
        self.data = dict(hidden=False, events=events, inputs=inputs, marks=marks,
                         frames=list(range(-10, 720, 5)))

    def test_reused_id_and_exact_match(self):
        self.assertEqual(measure(self.data), (200, 100, 10, [(2.5, 10.5)] * 3))
        self.data["inputs"][0][-1] = False
        self.data["inputs"][3][3] += 1
        self.data["inputs"][4][4] = "KEY_RELEASED"
        self.assertEqual(measure(self.data)[3], [(2.5, ""), (2.5, ""), ("", "")])

    def test_ambiguity_and_incomplete_spans(self):
        first = self.data["inputs"][:2]
        self.data["inputs"] += first
        self.assertEqual(measure(self.data)[3][0], ("", ""))
        self.assertEqual(key_spans(first[:1]), [])
        with self.assertRaises(ValueError):
            key_spans([first[0], first[0]])

    def test_pre_callback_submission_and_shared_span(self):
        self.data["marks"]["mono-tick0"] = 9500
        self.assertEqual(measure(self.data)[3][0], (10, ""))
        self.data["inputs"][1][3] = 110000
        self.assertEqual(measure(self.data)[3][:2], [("", ""), ("", "")])

    def test_invalid_window(self):
        with self.assertRaises(ValueError):
            measure({**self.data, "hidden": True})
        with self.assertRaises(ValueError):
            measure({**self.data, "marks": {**self.data["marks"], "mono-tick0": 120000}})
        self.data["marks"]["mono-tick1"] = 100
        with self.assertRaises(ValueError):
            measure(self.data)

    def test_outstanding_counts_overlap_and_clips_edges(self):
        frames = [(-10, -5, 0), (-4, 0, 6), (3, 6, 14), (10, 11, 12)]
        self.assertEqual(outstanding(frames, 0, 10), 1.3)
        for partial in (frames[1:], frames[:-1], []):
            with self.assertRaises(ValueError):
                outstanding(partial, 0, 10)

    def test_queue_metrics_keep_missing_links(self):
        self.data["inputs"][0][-1] = False
        self.assertEqual(queue_metrics(self.data),
                         [200, 100, 10, 70, 70, .1, 1, 1, 1, 2.5, "", 2.5, 10.5, 2.5, 10.5])

    def test_coalesced_feedback_uses_latest_submission(self):
        for t in range(0, 710000, 10000):
            self.data["events"].extend(report(t - 3000, t, key="other"))
        self.assertEqual(queue_metrics(self.data)[3:9], [140, 70, .4, 2, 3, 1])
