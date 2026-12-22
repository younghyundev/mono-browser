import unittest

from input_feedback import key_spans, measure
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
