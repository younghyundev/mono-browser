import base64
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from updates import appcast


class UpdateTests(unittest.TestCase):
    def test_rejects_invalid_metadata(self):
        with tempfile.TemporaryDirectory() as root:
            asset = Path(root) / appcast.ASSETS["macos"]
            asset.write_bytes(b"zip")
            for tag in ["main", "v1", "v1.2.3-rc1", "v1.2.3/other"]:
                with self.assertRaises(ValueError):
                    appcast.make_feed(tag, asset, bytes(64))
            with self.assertRaises(ValueError):
                appcast.make_feed("v1.2.3", asset, b"")

    @unittest.skipUnless(sys.platform == "linux" and shutil.which("openssl"), "CI OpenSSL")
    def test_sign_and_verify_both_feeds(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            script = Path(shutil.copy(appcast.__file__, root))
            private = subprocess.check_output(["openssl", "genpkey", "-algorithm", "ED25519"])
            pub = subprocess.check_output(["openssl", "pkey", "-pubout", "-outform", "DER"], input=private)
            (root / "public.key").write_bytes(base64.b64encode(pub[-32:]))
            (root / "pub.der").write_bytes(pub)
            for name in appcast.ASSETS.values():
                (root / name).write_bytes(name.encode())
            import os
            env = dict(os.environ, MONO_UPDATE_KEY=private.decode(), GITHUB_REF_NAME="v1.2.3")
            subprocess.run([sys.executable, script], cwd=root, env=env, check=True)
            for platform, name in appcast.ASSETS.items():
                item = ET.parse(root / (platform + ".xml")).find("channel/item/enclosure")
                self.assertEqual(item.get("url"), appcast.DOWNLOAD + "v1.2.3/" + name)
                self.assertEqual(item.get("length"), str(len(name)))
                (root / "sig").write_bytes(base64.b64decode(item.get(f"{{{appcast.NS}}}edSignature")))
                subprocess.run(["openssl", "pkeyutl", "-verify", "-rawin", "-pubin",
                                "-inkey", "pub.der", "-keyform", "DER", "-sigfile", "sig",
                                "-in", name], cwd=root, check=True)
