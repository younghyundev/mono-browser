"""macOS menu integration check. Requires Accessibility access and a built app."""
import argparse
import base64
from pathlib import Path
import subprocess
import threading
import time

from check_render import orbit_session
from check_backend import Page
from run import APPS, LoopbackServer


def applescript(pid, command):
    script = f'''tell application "System Events"
      tell (first application process whose unix id is {pid})
        if unix id is not {pid} then error "Unexpected process"
        set bar to a reference to menu bar 1
        {command}
      end tell
    end tell'''
    return subprocess.check_output(["osascript", "-e", script], text=True).strip()


COLLECT = 'menu item "메모리 회수 요청 (일시정지 권장)" of menu 1 of menu bar item "게임" of bar'


def check_collection(exe):
    with LoopbackServer(("127.0.0.1", 0), Page) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}/"
            with orbit_session("Mono", exe, probe_url=url) as call:
                def evaluate(expr):
                    return call("Runtime.evaluate", expression=expr, returnByValue=True)["result"]["value"]

                def backing():
                    return call("Runtime.getHeapUsage")["backingStorageSize"]

                deadline = time.monotonic() + 5
                while applescript(call.pid, f"return enabled of {COLLECT}") != "true":
                    if time.monotonic() > deadline:
                        raise AssertionError("Collection menu did not become available")
                    time.sleep(.05)
                assert evaluate("window.live = new ArrayBuffer(32 * 1024 * 1024); live.byteLength") == 32 << 20
                before = backing()
                assert evaluate("window.live = null; window.marker = 42") == 42
                applescript(call.pid, f"click {COLLECT}")
                deadline = time.monotonic() + 5
                while backing() > before - (30 << 20):
                    if time.monotonic() > deadline:
                        raise AssertionError("Buffer still allocated after collection request")
                    time.sleep(.05)
                assert evaluate("window.marker") == 42
                print("Verified memory recovery without navigation")
        finally:
            server.shutdown()
            thread.join()


def check(exe, skip_focus=False):
    with orbit_session("Mono", exe, one_x=True) as call:
        pid = call.pid
        if not skip_focus:
            applescript(pid, "set frontmost to true")

        def click(menu, item):
            applescript(pid, f'click menu item "{item}" of menu 1 of menu bar item "{menu}" of bar')

        def expect(expr, expected=True):
            deadline = time.monotonic() + 5
            while True:
                try:
                    value = call("Runtime.evaluate", expression=expr,
                                 returnByValue=True)["result"].get("value")
                except RuntimeError as exc:
                    if "context" not in str(exc).lower():
                        raise
                    value = None
                if value == expected:
                    return
                if time.monotonic() >= deadline:
                    raise AssertionError((expr, expected, value))
                time.sleep(.05)

        for item in ("편집", "이동", "보기", "게임"):
            assert applescript(pid, f'return exists menu bar item "{item}" of bar') == "true"
        racing = 'menu 1 of menu item "레이싱 게임 (Uncapped 1x)" of menu 1 of menu bar item "게임" of bar'
        for label in ("Pace 120 (⇧F7)", "Pace 240 (⇧F8)", "Pace 288 (실험 · ⇧F9)"):
            assert applescript(pid, f'return exists menu item "{label}" of {racing}') == "true"
        if not skip_focus:
            click("이동", "주소창 선택")
            width = applescript(pid, """repeat 50 times
                try
                    set field to value of attribute "AXFocusedUIElement"
                    if role of field is "AXTextField" then
                        return (item 1 of (get size of window 1)) - (item 1 of (get size of field))
                    end if
                end try
                delay 0.05
            end repeat
            error "Expected address focus" """)
            assert 0 <= int(width) <= 32, width
        else:
            print("Skipped address focus and width checks.")
        click("보기", "성능 표시 (HUD)")
        expect("!!document.getElementById('__mono_frame_meter')")
        click("보기", "성능 표시 (HUD)")
        expect("!!document.getElementById('__mono_frame_meter')", False)
        click("게임", "저배율 (DPR 0.675)")
        expect("Math.abs(devicePixelRatio - .675) < .0001")
        click("게임", "저배율 (DPR 0.675)")
        expect("devicePixelRatio", 1)
        click("게임", "중간 배율 (DPR 0.85)")
        expect("Math.abs(devicePixelRatio - .85) < .0001")
        expect("[innerWidth, innerHeight]", [1280, 717])
        click("게임", "저배율 (DPR 0.675)")
        expect("Math.abs(devicePixelRatio - .675) < .0001")
        click("게임", "중간 배율 (DPR 0.85)")
        expect("Math.abs(devicePixelRatio - .85) < .0001")
        click("게임", "중간 배율 (DPR 0.85)")
        expect("devicePixelRatio", 1)
        click("보기", "작은 창 (864 × 486)")
        expect("[innerWidth, innerHeight]", [864, 486])
        click("이동", "라이브러리")
        expect("document.title", "Mono Browser")
        def choose_hero(label):
            applescript(pid, f'click menu item "{label}" of menu 1 of menu item "시작 화면" '
                             'of menu 1 of menu bar item "보기" of bar')

        def check_hero(name):
            image = Path(__file__).resolve().parents[1] / "assets" / (name + ".jpg")
            length = len("data:image/jpeg;base64,") + len(base64.b64encode(image.read_bytes()))
            expect(f"document.images[0]?.naturalWidth > 0 && document.images[0].src.length === {length}")
            expect("document.body.innerText.trim()", "")

        check_hero("velocity")
        assert applescript(pid, f"return enabled of {COLLECT}") == "false"
        choose_hero("붉은 서킷")
        check_hero("apex")
        choose_hero("푸른 크롬")
        check_hero("orbit")
        click("게임", "Orbit 벤치마크")
        expect("document.title.startsWith('Orbit')")
        choose_hero("흑백 광선")
        expect("document.title.startsWith('Orbit')")
        click("이동", "라이브러리")
        check_hero("velocity")
        print("Verified menu groups, HUD, DPR, compact view, navigation and all start images.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=APPS["Mono"])
    parser.add_argument("--skip-focus", action="store_true",
                        help="Skip address focus and width when the screen is locked")
    args = parser.parse_args()
    check(args.exe, args.skip_focus)
    check_collection(args.exe)
