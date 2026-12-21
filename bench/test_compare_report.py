import unittest

from compare_report import EVENTS, MODES, summarize


class Comparison(unittest.TestCase):
    def setUp(self):
        self.rows = [
            dict(pair=pair, mode=mode, target="240" if mode == "Pace" else "",
                 count="120", event=event, raf_hz=str(120 + i), low_hz="98",
                 p99_ms="10", peak_ms="20", over16="1", total_ms=str(i + 2 * j))
            for pair, i in enumerate((1, 2, 3, 20), 1)
            for mode in MODES for j, event in enumerate(EVENTS)
        ]

    def test_medians_use_press_events_only(self):
        result = summarize(reversed(self.rows))
        self.assertEqual(list(result), ["Chrome", "Sync", "Uncapped", "Pace 240"])
        self.assertEqual(result["Chrome"], (122.5, 98, 10, 2.5, 6.5, 4, 20))

    def test_reject_incomplete_or_duplicate_results(self):
        for rows in (self.rows[:-1], self.rows[4:], self.rows + self.rows[:1]):
            with self.assertRaises(ValueError):
                summarize(rows)

    def test_reject_inconsistent_runs(self):
        for change in (dict(count="60"), dict(raf_hz="99"), dict(total_ms="NaN"),
                       dict(target="120"), dict(pair=5)):
            with self.assertRaises(ValueError):
                summarize([*self.rows[:-1], dict(self.rows[-1], **change)])
