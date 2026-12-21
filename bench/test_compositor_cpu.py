import unittest
from compositor_cpu import breakdown


class CompositorCPU(unittest.TestCase):
    def test_per_role(self):
        keys = [(1, 1, "CrGpuMain"), (1, 2, "VizCompositorThread"), (2, 1, "CrRendererMain"),
                (2, 2, "Compositor"), (3, 1, "Compositor")]
        first = (1, dict.fromkeys(keys, 1))
        last = dict.fromkeys(keys, 1.5)
        self.assertEqual(breakdown(first, (3, last)), {
            "CrGpuMain": 25, "VizCompositorThread": 25, "CrRendererMain": 25, "Compositor": 50})
        for value in (0, 4, float("nan")):
            last[keys[0]] = value
            with self.assertRaises(ValueError):
                breakdown(first, (3, last))
        del last[keys[0]]
        with self.assertRaises(ValueError):
            breakdown(first, (3, last))
        with self.assertRaises(ValueError):
            breakdown((1, last), (3, last))
