"""Sign Mono inside out with a local certificate or ad hoc signatures."""
from pathlib import Path
import plistlib
import re
import subprocess

IDENTITY = Path.home() / "Library/Application Support/Mono Browser/Signing/identity.sha1"
APP_ID = "dev.younghyundev.monobrowser"


def bundle_id(info):
    with info.open("rb") as stream:
        return plistlib.load(stream)["CFBundleIdentifier"]


def sign_app(app, identity):
    identity = identity.strip().upper()
    if not re.fullmatch("[A-F0-9]{40}", identity):
        raise ValueError("Expected a 40-digit code signing certificate fingerprint")
    _sign_bundle(app, identity)


def sign_adhoc(app):
    _sign_bundle(app, None)


def _sign_bundle(app, identity):
    contents = app / "Contents"
    if bundle_id(contents / "Info.plist") != APP_ID:
        raise ValueError("Expected the Mono Browser bundle")
    frameworks = contents / "Frameworks"
    cef = frameworks / "Chromium Embedded Framework.framework"
    version = cef / "Versions/A"
    # Repeated CEF CMake copies can nest the same relative links inside
    # their targets. The extra links are invalid under strict verification.
    for relative, target in (("A", "A"), ("Libraries/Libraries", "Versions/A/Libraries"),
                             ("Resources/Resources", "Versions/A/Resources")):
        link = version / relative
        if link.is_symlink() and str(link.readlink()) == target:
            link.unlink()

    def sign(path, identifier, child_changed=False):
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", identifier):
            raise ValueError(f"Invalid identifier for {path.name}")
        if identity is None:
            subprocess.run(["/usr/bin/codesign", "--force", "--sign", "-",
                            "--identifier", identifier, str(path)], check=True)
            return True
        requirement = f'designated => identifier "{identifier}" and certificate leaf = H"{identity}"'
        # Leave previously signed, unchanged components alone. Importantly,
        # a signature from a different certificate must not count as a hit.
        existing = subprocess.run(
            ["/usr/bin/codesign", "--verify", "--strict",
             "-R=" + requirement.removeprefix("designated => "), str(path)],
            capture_output=True)
        if not child_changed and existing.returncode == 0:
            return False
        subprocess.run(["/usr/bin/codesign", "--force", "--timestamp=none",
                        "--sign", identity, "--identifier", identifier,
                        "-r=" + requirement, str(path)], check=True)

        return True

    changed = False
    for library in sorted((version / "Libraries").glob("*.dylib")):
        changed |= sign(library, library.name)
    changed = sign(cef, bundle_id(version / "Resources/Info.plist"), changed)
    for helper in sorted(frameworks.glob("Mono Browser Helper*.app")):
        changed |= sign(helper, bundle_id(helper / "Contents/Info.plist"))
    sign(app, APP_ID, changed)
    verify = ["/usr/bin/codesign", "--verify", "--deep", "--strict"]
    if identity is not None:
        verify.append(f'-R=identifier "{APP_ID}" and certificate leaf = H"{identity}"')
    subprocess.run([*verify, str(app)], check=True)
