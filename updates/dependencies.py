"""Pin updater SDKs, link the native libraries and stage their licenses."""
import base64
import hashlib
import os
from pathlib import Path
import plistlib
import re
import shutil
import tarfile
import urllib.request
import zipfile

FEED = "https://github.com/younghyundev/mono-browser/releases/latest/download/"
MAC = ("https://github.com/sparkle-project/Sparkle/releases/download/2.11.0/Sparkle-2.11.0.tar.xz",
       "34940e60a4f8a0b1c3bcbb8a6ecc15a0708b55d0b667e9a3bfc732df354bb89e")
WIN = ("https://github.com/vslavik/winsparkle/releases/download/v0.9.4/WinSparkle-0.9.4.zip",
       "6037df37fc263bd1650a1c4949681a9d40ffe991d01f35892a406cb5d103c976")


def prepare(sample, mac):
    version = os.environ.get("MONO_VERSION", "0.4.0")
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        raise ValueError("Invalid Mono version")
    key = Path("updates/public.key").read_text().strip()
    if len(base64.b64decode(key, validate=True)) != 32:
        raise ValueError("Invalid update public key")
    url, digest = MAC if mac else WIN
    archive = sample / url.split("/")[-1]
    if not archive.exists() or hashlib.sha256(archive.read_bytes()).hexdigest() != digest:
        urllib.request.urlretrieve(url, archive)
    if hashlib.sha256(archive.read_bytes()).hexdigest() != digest:
        archive.unlink()
        raise ValueError("Unexpected updater SDK digest")
    dest = sample / "updater"
    if dest.exists():
        shutil.rmtree(dest)
    if mac:
        with tarfile.open(archive) as bundle:
            bundle.extractall(dest, members=[m for m in bundle if m.name.removeprefix("./").split("/")[0] in
                              ("Sparkle.framework", "LICENSE")], filter="data")
        link = '''target_link_libraries(${CEF_TARGET} "${CMAKE_CURRENT_SOURCE_DIR}/updater/Sparkle.framework")
  target_link_options(${CEF_TARGET} PRIVATE "-Wl,-rpath,@executable_path/../Frameworks")'''
    else:
        with zipfile.ZipFile(archive) as bundle:
            bundle.extractall(dest)
        link = '''set(WIN_SPARKLE "${CMAKE_CURRENT_SOURCE_DIR}/updater/WinSparkle-0.9.4")
  target_link_libraries(${CEF_TARGET} "${WIN_SPARKLE}/x64/Release/WinSparkle.lib")
  target_include_directories(${CEF_TARGET} PRIVATE "${WIN_SPARKLE}/include")'''
        (sample / "update_config.h").write_text(
            f'#define MONO_VERSION L"{version}"\n#define MONO_UPDATE_KEY "{key}"\n'
            f'#define MONO_FEED "{FEED}windows.xml"\n')
    cmake = sample / "CMakeLists.txt"
    text = cmake.read_text().split("\n# Mono updater\n")[0]
    cmake.write_text(text + "\n# Mono updater\n" + link + "\n")
    return version, key


def stage(sample, release, mac, version, key):
    sdk = sample / "updater"
    if not mac:
        win = sdk / "WinSparkle-0.9.4"
        shutil.copyfile(win / "x64/Release/WinSparkle.dll", release / "WinSparkle.dll")
        for name in ("COPYING", "COPYING.expat"):
            shutil.copyfile(win / name, release / ("WinSparkle-" + name))
        return
    contents = release / "Mono Browser.app/Contents"
    framework = contents / "Frameworks/Sparkle.framework"
    if framework.exists():
        shutil.rmtree(framework)
    shutil.copytree(sdk / "Sparkle.framework", framework, symlinks=True)
    shutil.copyfile(sdk / "LICENSE", contents / "Resources/Sparkle-LICENSE")
    plist = contents / "Info.plist"
    info = plistlib.loads(plist.read_bytes())
    info.update(CFBundleShortVersionString=version, CFBundleVersion=version,
                SUFeedURL=FEED + "macos.xml", SUPublicEDKey=key, SUEnableAutomaticChecks=False)
    plist.write_bytes(plistlib.dumps(info))
