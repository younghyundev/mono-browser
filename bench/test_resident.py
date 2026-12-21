import json
from pathlib import Path
import tempfile
import unittest

from resident import row


class ResidentTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "idle.mem"
        self.path.write_text(json.dumps(dict(
            time=12, rss=2**21, private=2**20, usedSize=0, backingStorageSize=0,
            nodes=23, **{"blink_gc/main/heap": dict(allocated_objects_size=0, pooled_size=2**19)})))

    def test_idle_has_no_callback_stats(self):
        self.assertEqual(row(self.path), ["idle", 12, 2, 1, 0, .5, 0, 0, 23] + [""] * 6)

    def test_drive(self):
        self.path.with_suffix(".json").write_text(json.dumps(dict(
            hidden=False, fallback=None, frames=list(range(-9800, 700, 5)),
            latency=[[1, 2]] * 5, releases=[[1, 2]] * 4)))
        self.assertEqual(row(self.path)[9:], [200, 200, 5, 5, 0, 0])

    def test_invalid_drive(self):
        for hidden, fallback in [(True, None), (False, True)]:
            self.path.with_suffix(".json").write_text(json.dumps(
                dict(hidden=hidden, fallback=fallback)))
            with self.assertRaisesRegex(ValueError, "visibility or scheduler"):
                row(self.path)
