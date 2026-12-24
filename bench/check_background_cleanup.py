"""Check macOS hide/return, navigation and one real 60-second cleanup. Requires Accessibility."""
import argparse
from contextlib import ExitStack, nullcontext
import os
from pathlib import Path
import tempfile
import threading
import time
from unittest.mock import patch

from check_backend import Page
from check_mac_menu import KOREAN, applescript
from check_render import orbit_session
from check_site_profiles import GAME, wait
from run import APPS, LoopbackServer, temporary_profile


def check(exe):
    with ExitStack() as stack:
        server = stack.enter_context(LoopbackServer(("127.0.0.1", 0), Page))
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        stack.callback(thread.join)
        stack.callback(server.shutdown)
        url = f"http://127.0.0.1:{server.server_port}/"
        profile = stack.enter_context(temporary_profile())
        stack.enter_context(patch("check_render.temporary_profile", lambda: nullcontext(profile)))
        path = Path(profile) / "background-cleanup.txt"
        log = stack.enter_context(tempfile.TemporaryFile())

        def count(event):
            return os.pread(log.fileno(), os.fstat(log.fileno()).st_size, 0).count(
                f"Mono background cleanup: {event}\n".encode())

        def toggle():
            applescript(call.pid, f'click menu item "앱 전환 1분 후 메모리 회수" of {GAME}')

        def visible(value):
            state = "true" if value else "false"
            applescript(call.pid, "set visible to " + state)
            wait(lambda: applescript(call.pid, "return visible") == state)

        def js(expr):
            return call("Runtime.evaluate", expression=expr, returnByValue=True)["result"].get("value")

        def backing():
            return call("Runtime.getHeapUsage")["backingStorageSize"]

        with orbit_session("Mono", exe, probe_url=url, switches=KOREAN, process_log=log) as call:
            wait(lambda: js("document.readyState") == "complete")
            visible(False)
            visible(True)
            assert not path.exists() and count("scheduled") == 0
            toggle()
            wait(lambda: path.exists() and path.read_text().strip() == "on")

        with orbit_session("Mono", exe, probe_url=url, switches=KOREAN, process_log=log) as call:
            wait(lambda: js("document.readyState") == "complete")
            visible(False)
            wait(lambda: count("scheduled") == 1)
            visible(True)
            wait(lambda: count("cancelled") == 1)
            visible(False)
            wait(lambda: count("scheduled") == 2)
            call("Page.navigate", url=url + "second")
            wait(lambda: count("cancelled") == 2)
            visible(True)
            wait(lambda: js("location.href") == url + "second" and js("document.readyState") == "complete")
            start = time.monotonic()
            visible(False)
            wait(lambda: count("scheduled") == 3)
            print("Return and navigation cancelled cleanup. Waiting for the full delay.", flush=True)
            time.sleep(max(0, start + 55 - time.monotonic()))
            assert count("requested") == 0
            js("window.live = new ArrayBuffer(64 * 1024 * 1024); window.marker = 42")
            before = backing()
            js("window.live = null")
            deadline = start + 75
            while count("requested") == 0 or backing() > before - (62 << 20):
                if time.monotonic() > deadline:
                    raise AssertionError("Missing background cleanup or buffer still allocated")
                time.sleep(.05)
            elapsed = time.monotonic() - start
            assert elapsed >= 60 and count("requested") == 1
            print(f"Released {(before - backing()) / 2**20:.1f} MiB after {elapsed:.2f}s")
            visible(True)
            assert js("window.marker") == 42
            js("""window.gaps = [];
                let last = performance.now();
                requestAnimationFrame(function sample() {
                  const now = performance.now();
                  gaps.push(now - last);
                  last = now;
                  if (gaps.length < 60) requestAnimationFrame(sample);
                })""")
            wait(lambda: js("window.gaps.length") == 60)
            # On a locked desktop the app can be visible without being frontmost.
            # Separate the initial wait from subsequent frame-to-frame intervals.
            first, *gaps = js("window.gaps")
            frontmost = applescript(call.pid, "return frontmost")
            print(f"Frontmost: {frontmost}, first callback: {first:.2f} ms, "
                  f"longest subsequent gap: {max(gaps):.2f} ms")
            toggle()
            wait(lambda: path.read_text().strip() == "off")
            visible(False)
            visible(True)
            assert count("scheduled") == 3 and count("requested") == 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=APPS["Mono"])
    check(parser.parse_args().exe)
