import unittest

if __package__:
    from .combined_restart import summarize
else:
    from combined_restart import summarize


class RestartTest(unittest.TestCase):
    def setUp(self):
        self.rows = [
            dict(run=i, mode="on" if on else "off", images=232, image_hits=232 * on,
                 fonts=2, font_hits=2 * on, glyph_match="yes", peak_ms=peak)
            for i, (on, peak) in enumerate(zip(
                [0, 1, 1, 0, 1, 0, 0, 1], [150, 80, 100, 140, 70, 160, 150, 90]), 1)
        ]

    def test_strict_threshold_and_medians(self):
        result = summarize(self.rows)
        self.assertEqual(result["below_100"], 3)
        self.assertEqual(result["on_ms"], 85)
        self.assertAlmostEqual(result["reduction_pct"], 100 * 65 / 150)

    def test_reject_incomplete_or_invalid_runs(self):
        for rows in (self.rows[:-1], self.rows[::-1], self.rows * 2):
            with self.assertRaises(ValueError):
                summarize(rows)
        for change in [dict(image_hits=231), dict(font_hits=0), dict(peak_ms="nan"),
                       dict(glyph_match="no")]:
            with self.assertRaises(ValueError):
                summarize([self.rows[0], {**self.rows[1], **change}, *self.rows[2:]])
