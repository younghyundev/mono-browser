import unittest

from phase import metrics


class PhaseTest(unittest.TestCase):
    def setUp(self):
        self.trace = dict(draw=[-10, 0, 4, 10, 620, 621], frames=[-9001, -9000, -4700, -4699],
                          events=[[619, 4, 1, 'CommandBufferProxyImpl::WaitForGetOffset']],
                          latency=[[1, t] for t in (1, 2, 3, 4, 5)])

    def test_boundaries(self):
        self.trace["draw"] = [-8, *range(1, 622, 4)]
        _, hz, sd, p95, peak, wait, union, key = metrics(self.trace)
        self.assertEqual((hz, sd, peak, wait, union, key), (250, 0, 9, 1, 1, 3))
        self.assertAlmostEqual(p95, 1000 / 240 - 4)

    def test_reject_incomplete_or_duplicate_draw(self):
        for draw in ([1, 4, 621], [-1, 0, 4, 4, 620], [-1, 0, 620]):
            with self.assertRaises(ValueError):
                metrics(dict(self.trace, draw=draw))

    def test_missing_wait_or_key(self):
        for field in ('events', 'latency'):
            with self.assertRaises(ValueError):
                metrics(dict(self.trace, **{field: []}))
