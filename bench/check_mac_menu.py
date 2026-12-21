"""macOS menu integration check. Requires Accessibility access and a built app."""
import argparse
from pathlib import Path
import subprocess
import time

from check_render import orbit_session
from run import APPS


def applescript(pid, command):
    script = f'''tell application "System Events"
      set targets to every application process whose unix id is {pid}
      tell item 1 of targets
        set bar to menu bar 1
        {command}
      end tell
    end tell'''
    return subprocess.check_output(["osascript", "-e", script], text=True).strip()


def check(exe):
    with orbit_session("Mono", exe, one_x=True) as call:
        # Identify just the process started by this test.
        import os
        pid = int(subprocess.check_output(
            ["pgrep", "-P", str(os.getpid()), "-x", "Mono Browser"], text=True))

        def js(expr):
            return call("Runtime.evaluate", expression=expr,
                        returnByValue=True)["result"].get("value")

        def click(menu, item):
            applescript(pid, f'click menu item "{item}" of menu 1 of menu bar item "{menu}" of bar')
            time.sleep(.35)

        for item in ("편집", "이동", "보기", "게임"):
            assert applescript(pid, f'return exists menu bar item "{item}" of bar') == "true"
        click("이동", "주소창 선택")
        width = applescript(pid, '''set field to value of attribute "AXFocusedUIElement"
            if role of field is not "AXTextField" then error "Expected address focus"
            return (item 1 of (get size of window 1)) - (item 1 of (get size of field))''')
        assert 0 <= int(width) <= 32, width
        click("보기", "성능 표시 (HUD)")
        assert js("!!document.getElementById('__mono_frame_meter')")
        click("보기", "성능 표시 (HUD)")
        assert not js("!!document.getElementById('__mono_frame_meter')")
        click("게임", "저배율 (DPR 0.675)")
        assert abs(js("devicePixelRatio") - .675) < .0001, js("devicePixelRatio")
        click("게임", "저배율 (DPR 0.675)")
        assert js("devicePixelRatio") == 1
        click("보기", "작은 창 (864 × 486)")
        assert js("[innerWidth, innerHeight]") == [864, 486]
        click("이동", "라이브러리")
        assert js("document.title") == "Mono Browser"
        click("게임", "Orbit 벤치마크")
        assert js("document.title.startsWith('Orbit')")
        print("Verified menu groups, address width, HUD, DPR, compact view and navigation.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=APPS["Mono"])
    check(parser.parse_args().exe)
