import unittest

from restart_probe import summarize


class RestartTests(unittest.TestCase):
    def setUp(self):
        self.data = dict(hidden=False, last=4050, gaps=[[10, 70], [100, 300], [3990, 4050]],
                         loaf=[[90, 250, 100, [[90, 80, "resolve-promise", 0],
                                                [140, 170, "resolve-promise", 0],
                                                [130, 200, "event-listener", 0]]]],
                         bypass=0, rate=288, cpu=200)

    def test_clip_and_merge(self):
        self.assertEqual(summarize(self.data), [2, 200, 200, 260, 0, 288, 200])

    def test_boundary(self):
        self.data["gaps"].extend([[-25, 50], [3940, 4200]])
        self.assertEqual(summarize(self.data)[0:4], [4, 200, 200, 370])

    def test_invalid_samples(self):
        for field, value in (("hidden", True), ("last", 3900), ("gaps", []), ("loaf", [])):
            with self.assertRaises(ValueError):
                summarize({**self.data, field: value})
