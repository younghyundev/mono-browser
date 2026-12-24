import unittest

from cpu_transition import difference, summarize, thread_rates


class CPUTransitionTests(unittest.TestCase):
    def test_surviving_threads_and_clock_units(self):
        start = {1: ("main_thread", 0), 2: ("compositor", 1000), 3: ("other_threads", 2000)}
        end = {1: ("main_thread", 1000000000), 2: ("compositor", 500001000),
               4: ("other_threads", 1000000000)}
        self.assertEqual(thread_rates(start, end, 2), dict(main_thread=50, compositor=25,
                                                            io_thread=0, other_threads=0))
        for seconds in (0, -1, float("nan")):
            with self.assertRaises(ValueError):
                thread_rates(start, end, seconds)
        with self.assertRaises(ValueError):
            thread_rates(start, {}, 2)

    def test_reject_changed_renderer(self):
        with self.assertRaises(ValueError):
            difference((None, {}, {1: 23}), (None, {}, {2: 45}), 1)

    def test_report_excludes_identifiers(self):
        data = dict(cpu=165, hidden=False, latency=[[1, 2]] * 5,
                    groups={"main": 10, "renderer": 120, "gpu-process": 33, "utility": 2},
                    frames=list(range(-9800, 700, 4)), traced=False, size=[1.25, 1584, 891],
                    thread=60, process=120, script=30, task=70, renderer_mib=2810, heap_mib=300,
                    nodes=100, listeners=21, main_thread=60, compositor=40, io_thread=5,
                    other_threads=15, private="excluded")
        row = summarize(data)
        self.assertNotIn("private", row)
        self.assertEqual(row["low_hz"], 250)
        self.assertEqual(row["other"], 2)
        for change in (dict(hidden=True), dict(traced=1), dict(thread=float("nan")),
                       dict(cpu=203), dict(size=[1, 1264, 711])):
            with self.assertRaises(ValueError):
                summarize(dict(data, **change))
