import unittest

from input_latency import split_timings, summarize


class InputLatency(unittest.TestCase):
    def test_medians_use_paired_samples(self):
        rows = split_timings([[1, 10], [2, 3], [4, 6]])
        self.assertEqual(summarize(rows), [2, 2, 6, 10])

    def test_p95_nearest_rank(self):
        self.assertEqual(summarize([[1, i, i + 1] for i in range(20)])[-1], 19)

    def test_invalid_timing(self):
        for rows in ([], [[1]], [[1, -1, 0]], [[1, 1, float('nan')]]):
            with self.assertRaises(ValueError):
                summarize(rows)


if __name__ == "__main__":
    unittest.main()
