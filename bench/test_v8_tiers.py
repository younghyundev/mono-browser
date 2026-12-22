import unittest

from v8_tiers import compiler_counts


class CompilerTests(unittest.TestCase):
    maglev = b"[completed compiling <JSFunction convert (...)> (target MAGLEV) OSR]"
    turbo = b"[completed compiling <JSFunction convert (...)> (target TURBOFAN_JS)]"

    def test_only_completed_workload(self):
        other = self.maglev.replace(b"convert", b"convertMore")
        queued = self.maglev.replace(b"completed compiling", b"marking")
        self.assertEqual(compiler_counts([other, queued, self.turbo], True), [0, 1])
        self.assertEqual(compiler_counts([self.maglev, self.turbo], False), [1, 1])

    def test_reject_unverified_flags(self):
        for log, off in [([], True), ([self.maglev], False), ([self.turbo], False),
                         ([self.maglev, self.turbo], True)]:
            with self.assertRaises(RuntimeError):
                compiler_counts(log, off)
