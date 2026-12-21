"""Build the isolated macOS Pace experiment after a normal python build.py."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys

from native_variant import variant

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--early", action="store_true", help="wake 1 ms early and keep the JS deadline check")
args = parser.parse_args()
root = Path(__file__).resolve().parents[1]
out = root / "bench/runs/native"
out.mkdir(parents=True, exist_ok=True)
if not (out / "sdk").exists():
    subprocess.run(["cp", "-cR", root / "sdk", out / "sdk"], check=True)
for name in ("build.py", "sign_macos.py", "bench/orbit.html"):
    (out / name).parent.mkdir(exist_ok=True)
    shutil.copyfile(root / name, out / name)
for name in ("src", "assets"):
    shutil.copytree(root / name, out / name, dirs_exist_ok=True)
scheduler = out / "src/kart_pacing.h"
scheduler.write_text(variant(scheduler.read_text(), early=args.early))
helper = Path("sdk/tests/cefsimple/process_helper_mac.cc")
source = (root / helper).read_text()
entry = "CefExecuteProcess(main_args, nullptr, nullptr)"
if source.count(entry) != 1:
    raise RuntimeError("Unexpected CEF helper template")
shutil.copyfile(root / "bench/native_pace.h", (out / helper).with_name("native_pace.h"))
(out / helper).write_text('#include "native_pace.h"\n' + source.replace(
    entry, "CefExecuteProcess(main_args, new PaceApp(), nullptr)"))
subprocess.run([sys.executable, "build.py"], cwd=out, check=True)
