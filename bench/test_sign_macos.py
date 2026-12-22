"""Check the Mac signing plan without accessing the actual login keychain."""
import plistlib
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sign_macos import APP_ID, sign_adhoc, sign_app


class SigningTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.app = Path(tmp.name) / "Mono Browser.app"
        contents = self.app / "Contents"
        self.cef = contents / "Frameworks/Chromium Embedded Framework.framework"
        self.helper = contents / "Frameworks/Mono Browser Helper.app"
        self.version = self.cef / "Versions/A"
        for directory, identifier in ((contents, APP_ID),
                                      (self.helper / "Contents", APP_ID + ".helper"),
                                      (self.version / "Resources", "org.cef.framework")):
            directory.mkdir(parents=True)
            (directory / "Info.plist").write_bytes(
                plistlib.dumps({"CFBundleIdentifier": identifier}))
        self.lib = self.version / "Libraries/example.dylib"
        self.lib.parent.mkdir()
        self.lib.touch()

    @patch("sign_macos.subprocess.run")
    def test_adhoc_release_signs_nested_components(self, run):
        sign_adhoc(self.app)
        commands = [call.args[0] for call in run.call_args_list]
        self.assertEqual([Path(cmd[-1]) for cmd in commands[:-1]],
                         [self.lib, self.cef, self.helper, self.app])
        for cmd in commands[:-1]:
            self.assertEqual(cmd[cmd.index("--sign") + 1], "-")
        self.assertEqual(commands[-1][1:], ["--verify", "--deep", "--strict", str(self.app)])
        for invocation in run.call_args_list:
            self.assertTrue(invocation.kwargs["check"])

    @patch("sign_macos.subprocess.run")
    def test_signed_inside_out_and_verified(self, run):
        run.return_value.returncode = 1
        sign_app(self.app, "ab" * 20)
        cmds = [call.args[0] for call in run.call_args_list]
        signs = [cmd for cmd in cmds if "--sign" in cmd]
        self.assertEqual([Path(cmd[-1]) for cmd in signs],
                         [self.lib, self.cef, self.helper, self.app])
        self.assertIn('identifier "' + APP_ID + '"', signs[-1][-2])
        self.assertIn("AB" * 20, signs[-1][-2])
        self.assertIn("--deep", cmds[-1])
        self.assertTrue(run.call_args.kwargs["check"])

    @patch("sign_macos.subprocess.run")
    def test_library_change_forces_parent_signatures(self, run):
        def verify(cmd, **kwargs):
            stale = "--verify" in cmd and Path(cmd[-1]) == self.lib
            return subprocess.CompletedProcess(cmd, int(stale))

        run.side_effect = verify
        sign_app(self.app, "ab" * 20)
        signs = [Path(c.args[0][-1]) for c in run.call_args_list if "--sign" in c.args[0]]
        self.assertEqual(signs, [self.lib, self.cef, self.app])

    @patch("sign_macos.subprocess.run")
    def test_existing_signatures_and_validation(self, run):
        run.return_value.returncode = 0
        sign_app(self.app, "ab" * 20)
        for call in run.call_args_list:
            self.assertIn("--verify", call.args[0])
            self.assertIn("AB" * 20, call.args[0][-2])
        with self.assertRaises(ValueError):
            sign_app(self.app, "-")
        run.side_effect = subprocess.CalledProcessError(1, "codesign")
        with self.assertRaises(subprocess.CalledProcessError):
            sign_app(self.app, "ab" * 20)
