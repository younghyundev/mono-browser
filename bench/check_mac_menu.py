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


KOREAN = ("-AppleLanguages", "(ko-KR,en)")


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
            with orbit_session("Mono", exe, probe_url=url, switches=KOREAN) as call:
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
    with orbit_session("Mono", exe, one_x=True, switches=KOREAN) as call:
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
        for label in ("업데이트 확인…", "자동으로 업데이트 확인"):
            assert applescript(pid, f'return exists menu item "{label}" of menu 1 of menu bar item 2 of bar') == "true"
        focus = 'menu item "게임 집중 모드" of menu 1 of menu bar item "게임" of bar'
        assert applescript(pid, f"return exists {focus}") == "true"
        render = 'menu 1 of menu item "렌더링 모드 (재시작 후 적용)" of menu 1 of menu bar item "게임" of bar'
        for label in ("수직 동기화", "수직 동기화 1배", "프레임 제한 해제", "프레임 제한 해제 1배",
                      "프레임 제한 해제 1배 + 전체 합성 (실험)"):
            assert applescript(pid, f'return exists menu item "{label}" of {render}') == "true", label
        pace = 'menu 1 of menu item "프레임 속도 조절" of menu 1 of menu bar item "게임" of bar'
        for label in ("자동 조절 (실험)", "초당 240회 저지연 (실험)",
                      "초당 120회 (⇧F7)", "초당 240회 (⇧F8)", "초당 288회 (실험 · ⇧F9)"):
            assert applescript(pid, f'return exists menu item "{label}" of {pace}') == "true"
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
        # OS window decoration height varies. Scaling must preserve the initial viewport.
        viewport = call("Runtime.evaluate", expression="[innerWidth, innerHeight]",
                        returnByValue=True)["result"]["value"]
        assert viewport[0] == 1280 and viewport[1] > 0, viewport
        click("게임", "저배율 (DPR 0.675)")
        expect("Math.abs(devicePixelRatio - .675) < .0001")
        click("게임", "저배율 (DPR 0.675)")
        expect("devicePixelRatio", 1)
        click("게임", "중간 배율 (DPR 0.85)")
        expect("Math.abs(devicePixelRatio - .85) < .0001")
        expect("[innerWidth, innerHeight]", viewport)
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


def check_english(exe):
    with orbit_session("Mono", exe, one_x=True, switches=("-AppleLanguages", "(en-US,ko)")) as call:
        for name in ("Edit", "Go", "View", "Game"):
            assert applescript(call.pid, f'return exists menu bar item "{name}" of bar') == "true"
        for label in ("Check for Updates…", "Automatically Check for Updates"):
            assert applescript(call.pid, f'return exists menu item "{label}" of menu 1 of menu bar item 2 of bar') == "true"
        view = 'menu 1 of menu bar item "View" of bar'
        game = 'menu 1 of menu bar item "Game" of bar'
        for label in ("Game Focus Mode", "Clean Up Memory After 1 Minute in Background",
                      "Auto Scale", "Auto Quality (Experimental)", "Rendering Mode (Restart Required)", "Save Performance Settings for This Site"):
            assert applescript(call.pid, f'return exists menu item "{label}" of {game}') == "true"
        render = f'menu 1 of menu item "Rendering Mode (Restart Required)" of {game}'
        for label in ("Sync", "Sync 1x", "Uncapped", "Uncapped 1x", "Uncapped 1x + Full Pipeline (Experimental)"):
            assert applescript(call.pid, f'return exists menu item "{label}" of {render}') == "true", label
        presets = f'menu 1 of menu item "Performance Presets" of {game}'
        for label in ("Best Quality", "Balanced", "Best Performance", "Custom"):
            assert applescript(call.pid, f'return exists menu item "{label}" of {presets}') == "true", label
        # Built-in Orbit is a data URL, so presets cannot install pacing.
        assert applescript(call.pid, f'return enabled of menu item "Balanced" of {presets}') == "false"
        custom = f'menu 1 of menu item "Custom" of {presets}'
        for label in ("Default Scale", "1x", "1.25x", "1.5x"):
            assert applescript(call.pid, f'return exists menu item "{label}" of {custom}') == "true", label
        pace = f'menu 1 of menu item "Pace (Uncapped)" of {game}'
        for label in ("Adaptive Pace (Experimental)", "Pace 240 Low Latency (Experimental)",
                      "Pace 120 (⇧F7)", "Pace 240 (⇧F8)", "Pace 288 (Experimental · ⇧F9)"):
            assert applescript(call.pid, f'return exists menu item "{label}" of {pace}') == "true", label
        applescript(call.pid, f'click menu item "Compact Window (864 × 486)" of {view}')
        deadline = time.monotonic() + 5
        while applescript(call.pid, f'return exists menu item "Restore Window Size" of {view}') != "true":
            if time.monotonic() > deadline:
                raise AssertionError("English restore label missing")
            time.sleep(.1)
        print("Verified English menus and dynamic compact window title.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=APPS["Mono"])
    parser.add_argument("--skip-focus", action="store_true",
                        help="Skip address focus and width when the screen is locked")
    args = parser.parse_args()
    check(args.exe, args.skip_focus)
    check_collection(args.exe)
    check_english(args.exe)
