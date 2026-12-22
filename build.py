"""Build Mono Browser against a pinned CEF binary distribution."""
from pathlib import Path
import hashlib
import os
import platform
import shutil
import subprocess
import tarfile
import urllib.request

from updates import dependencies

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
SDK = ROOT / "sdk"
VERSION = "156.0.35+gee5e2fa+chromium-156.0.8078.149"
TARGETS = {
    ("Darwin", "arm64"): ("macosarm64", "a528586c5d9649657eaa7c491b27a9aed9c5a3f9"),
    ("Windows", "amd64"): ("windows64", "4fd256dcc8124fb4b89824b721cb1251b67d5c51"),
}
target, checksum = TARGETS[platform.system(), platform.machine().lower()]
mac = target == "macosarm64"
name = f"cef_binary_{VERSION}_{target}"
if not SDK.exists():
    archive = Path(name + ".tar.xz")
    if not archive.exists():
        urllib.request.urlretrieve("https://cef-builds.spotifycdn.com/" +
                                   archive.name.replace("+", "%2B"), archive)
    with archive.open("rb") as stream:
        if hashlib.file_digest(stream, "sha1").hexdigest() != checksum:
            raise SystemExit("CEF archive checksum mismatch")
    with tarfile.open(archive) as bundle:
        bundle.extractall(filter="data")
    Path(name).rename(SDK)

sample = SDK / "tests/cefsimple"
def replace(path, before, after):
    content = path.read_text(encoding="utf8")
    # Accept SDK templates already configured by the original prototype.
    content = content.replace('set(CEF_TARGET "GameBrowser")', 'set(CEF_TARGET "cefsimple")')
    content = content.replace('"GameBrowser Helper"', '"cefsimple Helper"')
    content = content.replace("dev.younghyundev.gamebrowser", "org.cef.cefsimple")
    if before in content:
        path.write_text(content.replace(before, after), encoding="utf8")
    elif after not in content:
        raise RuntimeError(f"Unexpected CEF template in {path}")

replace(sample / "CMakeLists.txt", 'set(CEF_TARGET "cefsimple")',
        'set(CEF_TARGET "MonoBrowser")')
if mac:
    replace(sample / "CMakeLists.txt", '"cefsimple Helper"', '"Mono Browser Helper"')
    cmake = sample / "CMakeLists.txt"
    replace(cmake, '/${CEF_TARGET}.app"', '/Mono Browser.app"')
    for var in ("EXECUTABLE_NAME", "PRODUCT_NAME"):
        replace(cmake, 'set(' + var + ' "${CEF_TARGET}")', 'set(' + var + ' "Mono Browser")')
    replace(cmake, "    MACOSX_BUNDLE_INFO_PLIST ${CMAKE_CURRENT_SOURCE_DIR}/mac/Info.plist.in",
            '    OUTPUT_NAME "Mono Browser"\n    MACOSX_BUNDLE_INFO_PLIST "${CMAKE_CURRENT_SOURCE_DIR}/mac/Info.plist.in"')
    for plist in (sample / "mac").glob("*plist.in"):
        replace(plist, "org.cef.cefsimple", "dev.younghyundev.monobrowser")
    replace(sample / "CMakeLists.txt", "  mac/English.lproj/MainMenu.xib", "  # Native menu")
    replace(sample / "mac/Info.plist.in",
            "<key>NSMainNibFile</key>\n\t<string>MainMenu</string>", "<!-- Native menu -->")
    main = sample / "cefsimple_mac.mm"
    code = main.read_text()
    settings = code.index("    CefSettings settings")
    next_block = code.index("    // When generating projects", settings)
    code = code[:settings] + """    CefSettings settings{};
    NSURL* support = [[NSFileManager defaultManager]
        URLsForDirectory:NSApplicationSupportDirectory inDomains:NSUserDomainMask].firstObject;
    NSURL* cache = [support URLByAppendingPathComponent:@"Mono Browser/CEF"];
    NSString* testRoot = NSProcessInfo.processInfo.environment[@"MONO_TEST_PROFILE"];
    CefString(&settings.root_cache_path) = (testRoot.isAbsolutePath ? testRoot : cache.path).UTF8String;

""" + code[next_block:]
    header = '#include "tests/cefsimple/mono_commands.h"'
    if header not in code:
        code = code.replace("@interface SimpleAppDelegate", header + "\n\n@interface SimpleAppDelegate", 1)
    focus = '#include "tests/cefsimple/game_focus_mac.h"'
    if focus not in code:
        code = code.replace(header, header + "\n" + focus, 1)
    sparkle = '#import <Sparkle/Sparkle.h>'
    if sparkle not in code:
        code = code.replace(focus, focus + "\n" + sparkle, 1)
    start = code.index("// Create the application on the UI thread.")
    end = code.index("  // Set the delegate", start)
    main.write_text(code[:start] + "// Create the application on the UI thread.\n"
                    + Path("src/menu.inc").read_text() + code[end:])
else:
    for icon in ("cefsimple.ico", "small.ico"):
        shutil.copyfile("assets/Speed.ico", sample / "win" / icon)
    main = sample / "cefsimple_win.cc"
    if "bool ConfigureMonoProfile(CefSettings&);" not in main.read_text():
        replace(main, "namespace {", "bool ConfigureMonoProfile(CefSettings&);\n\nnamespace {")
    replace(main, "  CefSettings settings;", """  CefSettings settings{};
  if (!ConfigureMonoProfile(settings)) return 1;""")

import base64
scene = base64.b64encode(Path("bench/orbit.html").read_bytes()).decode("ascii")
(sample / "orbit.h").write_text('constexpr char kOrbit[] = "data:text/html;charset=utf-8;base64,' + scene + '";\n')
# Split data into short literals to stay within MSVC's string literal limit.
with (sample / "heroes.h").open("w", encoding="ascii") as header:
    for name in ("velocity", "apex", "orbit"):
        data = base64.b64encode(Path(f"assets/{name}.jpg").read_bytes()).decode("ascii")
        header.write(f"constexpr const char* kHero{name.title()}[] = {{\n")
        for i in range(0, len(data), 12000):
            header.write(f'    "{data[i:i+12000]}",\n')
        header.write("    nullptr};\n")

for source in Path("src").iterdir():
    if source.suffix in [".cc", ".h"]:
        shutil.copyfile(source, sample / source.name)

build = "build-mac" if mac else "build-win"
update_config = dependencies.prepare(sample, mac)
args = ["-G", "Ninja", "-DPROJECT_ARCH=arm64"] if mac else ["-A", "x64"]
subprocess.run(["cmake", "-S", "sdk", "-B", build, *args,
                "-DCMAKE_BUILD_TYPE=Release", "-DUSE_SANDBOX=ON"], check=True)
subprocess.run(["cmake", "--build", build, "--config", "Release",
                "--target", "MonoBrowser", "-j", "6"], check=True)

dependencies.stage(sample, ROOT / build / "tests/cefsimple/Release", mac, *update_config)
if mac:
    from sign_macos import IDENTITY, sign_adhoc, sign_app

    app = ROOT / build / "tests/cefsimple/Release/Mono Browser.app"
    shutil.copyfile("assets/Speed.icns", app / "Contents/Resources/cefsimple.icns")
    if IDENTITY.exists():
        sign_app(app, IDENTITY.read_text(encoding="ascii"))
    else:
        sign_adhoc(app)
else:
    from windows_icon import set_launcher_icon

    # With USE_SANDBOX, the .rc file belongs to MonoBrowser.dll.
    launcher = ROOT / build / "tests/cefsimple/Release/MonoBrowser.exe"
    set_launcher_icon(launcher, ROOT / "assets/Speed.ico")
