"""Exercise actual macOS menus across loopback origins and restarts, muted."""
import argparse
from contextlib import ExitStack, nullcontext
from pathlib import Path
import threading
import time
from unittest.mock import patch

from check_backend import Page
from check_mac_menu import KOREAN, applescript
from check_render import orbit_session
from run import APPS, LoopbackServer, temporary_profile


GAME = 'menu 1 of menu bar item "게임" of bar'
SAVE = '이 사이트에 성능 설정 저장'
DELETE = '이 사이트의 성능 설정 삭제'


def wait(predicate):
    deadline = time.monotonic() + 6
    while not predicate():
        if time.monotonic() > deadline:
            raise AssertionError("Timed out waiting for site settings")
        time.sleep(.1)


def check(exe):
    with ExitStack() as stack:
        urls = []
        for _ in range(2):
            server = stack.enter_context(LoopbackServer(("127.0.0.1", 0), Page))
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            stack.callback(thread.join)
            stack.callback(server.shutdown)
            urls.append(f"http://127.0.0.1:{server.server_port}/")
        first, second = urls
        profile = stack.enter_context(temporary_profile())
        stack.enter_context(patch("check_render.temporary_profile", lambda: nullcontext(profile)))
        path = Path(profile) / "site-profiles.txt"

        def js(expr):
            return call("Runtime.evaluate", expression=expr, returnByValue=True)["result"].get("value")

        def click(title, menu=GAME):
            applescript(call.pid, f'click menu item "{title}" of {menu}')

        presets = f'menu 1 of menu item "성능 프리셋" of {GAME}'
        custom = f'menu 1 of menu item "사용자 설정" of {presets}'

        def marked(label, menu):
            value = applescript(call.pid, f"""
                if not (exists menu item "{label}" of {menu}) then return ""
                return value of attribute "AXMenuItemMarkChar" of menu item "{label}" of {menu}
            """)
            return value == "✓"

        def expect(scale, pace):
            def matches():
                values = js("[devicePixelRatio, requestAnimationFrame.name === 'request', document.readyState]")
                return (values and abs(values[0] - scale) < .0001 and
                        values[1:] == [pace, "complete"])
            wait(matches)

        def navigate(url):
            call("Page.navigate", url=url)
            wait(lambda: js("location.href") == url and js("document.readyState") == "complete")

        with orbit_session("Mono", exe, one_x=True, probe_url=first, switches=KOREAN) as call:
            expect(1, False)
            viewport = js("[innerWidth, innerHeight]")
            click("자동 배율")
            wait(lambda: applescript(call.pid, f'return exists menu item "자동 배율 (1x)" of {GAME}') == "true")
            for label, scale, mode, variant in (("최상 화질", 1.5, "6", "display"),
                                                ("최상 성능", 1, "4", "ll"),
                                                ("균형", 1.25, "5", "ll")):
                click(label, presets)
                expect(scale, True)
                click(label, presets)
                expect(scale, True)
                wait(lambda: js("[innerWidth, innerHeight]") == viewport)
                wait(lambda: marked(label, presets))
                click(SAVE)
                wait(lambda: path.exists() and path.read_text().split() ==
                     [first.rstrip("/"), mode, "240", variant])
                navigate(second)
                expect(1, False)
                navigate(first)
                expect(scale, True)

        with orbit_session("Mono", exe, sync_one_x=True, probe_url=first, switches=KOREAN) as call:
            expect(1.25, False)
            assert applescript(call.pid, f'return enabled of menu item "최상 화질" of {presets}') == "false"
            click("1.5배", custom)
            expect(1.5, False)
            click(SAVE)
            wait(lambda: path.read_text().split() == [first.rstrip("/"), "6", "240", "ll"])

        with orbit_session("Mono", exe, one_x=True, probe_url=first, switches=KOREAN) as call:
            expect(1.5, True)
            assert not marked("최상 화질", presets)
            click("최상 화질", presets)
            wait(lambda: marked("최상 화질", presets))
            for label, scale in (("1.5배", 1.5), ("1배", 1), ("1.25배", 1.25), ("기본 배율", 1)):
                click(label, custom)
                expect(scale, True)
                wait(lambda: marked(label, custom))
                if scale != 1.5:
                    assert not marked("최상 화질", presets)
            click(DELETE)
            expect(1, False)
            print("Verified presets, repeated selection, scale overrides and profile restore")
            click("균형", presets)
            click("자동 화질 (실험)")
            expect(1.25, True)
            wait(lambda: marked("자동 화질 (실험) · 1.25배", GAME))
            assert not marked("균형", presets)
            click(SAVE)
            wait(lambda: path.read_text().split() == [first.rstrip("/"), "7", "240", "ll"])

        with orbit_session("Mono", exe, one_x=True, probe_url=first, switches=KOREAN) as call:
            expect(1.25, True)
            wait(lambda: marked("자동 화질 (실험) · 1.25배", GAME))
            # A bounded synthetic load on the loopback page should step down
            # twice. Switch to a fixed preset with a sample still in flight.
            js("""document.body.appendChild(document.createElement("canvas"));
                window.stopAt = performance.now() + 5500;
                requestAnimationFrame(function work() {
                    if (performance.now() >= window.stopAt) return;
                    const end = performance.now() + 12;
                    while (performance.now() < end) {}
                    requestAnimationFrame(work);
                })""")
            expect(1, True)
            expect(.85, True)
            wait(lambda: marked("자동 화질 (실험) · 0.85배", GAME))
            click("균형", presets)
            expect(1.25, True)
            time.sleep(1.7)
            assert js("devicePixelRatio") == 1.25 and marked("균형", presets)
            click(DELETE)
            expect(1, False)
            print("Verified Auto Quality restart, load response and opt-out")
            navigate(first + "private?token=secret#section")
            click("중간 배율 (DPR 0.85)")
            pace_menu = f'menu 1 of menu item "프레임 속도 조절" of {GAME}'
            click("초당 240회 저지연 (실험)", pace_menu)
            expect(.85, True)
            click(SAVE)
            wait(lambda: path.exists() and path.read_text().split() == [first.rstrip("/"), "2", "240", "ll"])
            navigate(second)
            expect(1, False)
            navigate(first)
            expect(.85, True)
            click("초당 240회 저지연 (실험)", pace_menu)
            expect(.85, False)
            click("자동 조절 (실험)", pace_menu)
            expect(.85, True)
            click(SAVE)
            wait(lambda: path.read_text().split() == [first.rstrip("/"), "2", "240", "adaptive"])
            navigate(second)
            expect(1, False)
            navigate(first)
            expect(.85, True)
            click("자동 조절 (실험)", pace_menu)
            expect(.85, False)
            display = "화면 주사율에 맞춤 (실험)"
            click(display, pace_menu)
            expect(.85, True)
            rate = "window[Symbol.for('mono.kart.pacing')].rate()"
            target = js(rate)
            assert 60 <= target <= 288
            click(SAVE)
            wait(lambda: path.read_text().split() == [first.rstrip("/"), "2", "240", "display"])
            navigate(second)
            expect(1, False)
            navigate(first)
            expect(.85, True)
            assert js(rate) == target
            print(f"Verified Display Pace restore at {target} callbacks/s")
            click("초당 240회 (⇧F8)", pace_menu)
            expect(.85, True)
            time.sleep(1.2)
            assert js(rate) == 240
            click(SAVE)
            wait(lambda: path.read_text().split() == [first.rstrip("/"), "2", "240"])
            navigate(second)
            expect(1, False)
            click("저배율 (DPR 0.675)")
            click(SAVE)
            wait(lambda: len(path.read_text().splitlines()) == 2)
            navigate(first + "another")
            expect(.85, True)
            navigate(second + "another")
            expect(.675, False)
            history = call("Page.getNavigationHistory")
            index = history["currentIndex"]
            for pos, url, scale, enabled in [(index - 1, first, .85, True), (index, second, .675, False)]:
                call("Page.navigateToHistoryEntry", entryId=history["entries"][pos]["id"])
                wait(lambda: js("location.href") == url + "another")
                expect(scale, enabled)
                # Persist a different mode and restore it, proving Save was handled
                # for the intended origin after both back and forward navigation.
                label = "중간 배율 (DPR 0.85)" if enabled else "저배율 (DPR 0.675)"
                original = path.read_text()
                click(label)
                expect(1, enabled)
                click(SAVE)
                changed = url.rstrip("/") + ("\t0\t240" if enabled else "\t0\t0")
                wait(lambda: changed in path.read_text().splitlines())
                click(label)
                expect(scale, enabled)
                click(SAVE)
                wait(lambda: path.read_text() == original)
            print("Verified separate ports, shared paths, back/forward and URL privacy")

        with orbit_session("Mono", exe, sync_one_x=True, probe_url=first, switches=KOREAN) as call:
            expect(.85, False)
            click("저배율 (DPR 0.675)")
            expect(.675, False)
            click(SAVE)
            wait(lambda: first.rstrip("/") + "\t1\t240" in path.read_text())
            print("Verified persistence and preservation of Pace while in Sync")

        with orbit_session("Mono", exe, one_x=True, probe_url=first, switches=KOREAN) as call:
            expect(.675, True)
            click(DELETE)
            expect(1, False)
            navigate(second)
            expect(.675, False)
            navigate(first)
            expect(1, False)
            assert path.read_text().split() == [second.rstrip("/"), "1", "0"]
            print("Verified restart, deletion and fallback")
            click("자동 배율")
            click(SAVE)
            wait(lambda: first.rstrip("/") + "\t3\t0" in path.read_text())
            navigate(second)
            expect(.675, False)
            navigate(first + "auto")
            expect(1, False)
            wait(lambda: applescript(call.pid, f'return exists menu item "자동 배율 (1x)" of {GAME}') == "true")
            click(DELETE)
            click("초당 120회 (⇧F7)", f'menu 1 of menu item "프레임 속도 조절" of {GAME}')
            expect(1, True)
            click(SAVE)
            js("window.testReload = true")
            call("Page.reload")
            wait(lambda: js("window.testReload === undefined"))
            expect(1, True)
            click(DELETE)
            expect(1, False)
            print("Verified automatic scale and Pace reload")
            navigate(first + "orbit")
            # Benchmark page served over HTTP, separate from the built-in data URL.
            click("초당 120회 (⇧F7)", f'menu 1 of menu item "프레임 속도 조절" of {GAME}')
            expect(1, True)
            click(SAVE)
            navigate(second)
            expect(.675, False)
            navigate(first + "orbit")
            expect(1, True)
            js("""window.rate = 0;
                requestAnimationFrame(function start(t) {
                  let n = 0;
                  requestAnimationFrame(function step(now) {
                    draw(now / 1000, 960);
                    n++;
                    if (now - t < 2000) requestAnimationFrame(step);
                    else window.rate = n * 1000 / (now - t);
                  });
                }); true""")
            wait(lambda: js("window.rate > 0"))
            rate = js("window.rate")
            assert rate < 130, rate
            print(f"WebGL after profile restore, target 120, observed {rate:.1f} callbacks/s")
            render = f'menu 1 of menu item "렌더링 모드 (재시작 후 적용)" of {GAME}'
            pipeline = "프레임 제한 해제 1배 + 전체 합성 (실험)"
            mode = Path(profile) / "render-mode.txt"
            click(pipeline, render)
            wait(lambda: mode.read_text().strip() == "pipeline-1x")

        # Reuse the menu's file without forcing a test mode on launch.
        with orbit_session("Mono", exe, probe_url=first + "orbit", switches=KOREAN) as call:
            expect(1, True)
            click("프레임 제한 해제 1배", render)
            wait(lambda: mode.read_text().strip() == "uncapped-1x")
            wait(lambda: applescript(call.pid, f'return exists menu item "{pipeline} (현재)" of {render}') == "true")

        with orbit_session("Mono", exe, probe_url=first + "orbit", switches=KOREAN) as call:
            expect(1, True)
            click(pipeline, render)
            wait(lambda: applescript(call.pid, f'return exists menu item "프레임 제한 해제 1배 (현재)" of {render}') == "true")
            wait(lambda: mode.read_text().strip() == "pipeline-1x")
            print("Verified Full Pipeline selection, active mode, saved Pace and rollback")

        with orbit_session("Mono", exe, switches=(*KOREAN, "--enable-automation",
                                                  "--force-device-scale-factor=2")) as call:
            flags = call("Browser.getBrowserCommandLine")["arguments"]
            assert "--force-device-scale-factor=2" in flags
            assert "--run-all-compositor-stages-before-draw" not in flags
            print("Verified explicit scale override disables the saved 1x pipeline")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=APPS["Mono"])
    check(parser.parse_args().exe)
