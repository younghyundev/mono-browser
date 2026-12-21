import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from shader_cache import cache_bytes, metrics, pair


class ShaderCache(unittest.TestCase):
    def setUp(self):
        self.result = {"renderer": "ANGLE Metal Renderer", "rows": [[1, 2]] * 32}

    def test_aggregate(self):
        self.assertEqual(metrics(self.result), [32, 64, 96, 3])
        for bad in ([], [[0, 0]] * 32, [[1, -1]] * 32, [[False, 1]] * 32, [[float("nan"), 1]] * 32):
            with self.assertRaises(ValueError):
                metrics(dict(self.result, rows=bad))
        with self.assertRaises(ValueError):
            metrics(dict(self.result, renderer="software"))

    def test_cache_size(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "unrelated").write_bytes(b"1234")
            self.assertEqual(cache_bytes(root), 0)
            folder = root / "Default" / "GPUCache"
            folder.mkdir(parents=True)
            (folder / "data").write_bytes(b"123")
            self.assertEqual(cache_bytes(root), 3)

    @patch("shader_cache.time.sleep")
    @patch("shader_cache.orbit_session")
    def test_only_reuse_profile_within_pair(self, session, sleep):
        session.return_value.__enter__.return_value.return_value = {"result": {"value": self.result}}
        for disabled in (True, False):
            pair("http://127.0.0.1:1234/", 1, disabled, 1000)
        expressions = [args.kwargs["expression"] for args in
                       session.return_value.__enter__.return_value.call_args_list]
        self.assertEqual(expressions[0], expressions[1])
        self.assertNotEqual(expressions[1], expressions[2])
        self.assertEqual(expressions[2], expressions[3])
        calls = session.call_args_list
        profiles = [args.kwargs["profile_factory"]().enter_result for args in calls]
        self.assertEqual(profiles[0], profiles[1])
        self.assertNotEqual(profiles[1], profiles[2])
        self.assertEqual(profiles[2], profiles[3])
        self.assertTrue(all(not Path(p).exists() for p in profiles))
        self.assertEqual([bool(args.kwargs["switches"]) for args in calls], [True, True, False, False])
