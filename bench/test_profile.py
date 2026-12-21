import errno
from pathlib import Path
import shutil
import unittest
from unittest.mock import patch

from check_render import temporary_profile


class ProfileTests(unittest.TestCase):
    def test_late_write_does_not_hide_renderer_error(self):
        remove = shutil.rmtree
        attempts = []

        def late_write(path):
            attempts.append(path)
            if len(attempts) == 1:
                (Path(path) / "late").touch()
                raise OSError(errno.ENOTEMPTY, "helper still writing")
            remove(path)

        with patch("check_render.shutil.rmtree", side_effect=late_write):
            with self.assertRaisesRegex(RuntimeError, "Renderer crashed"):
                with temporary_profile() as profile:
                    raise RuntimeError("Renderer crashed")
        self.assertEqual(attempts, [profile, profile])
        self.assertFalse(Path(profile).exists())

    def test_other_cleanup_errors_propagate(self):
        with patch("check_render.shutil.rmtree", side_effect=PermissionError) as remove:
            with self.assertRaises(PermissionError):
                with temporary_profile() as profile:
                    self.addCleanup(Path(profile).rmdir)
        remove.assert_called_once_with(profile)
