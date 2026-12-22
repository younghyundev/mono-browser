"""Measure retained JS heap after scheduler reuse and a single callback burst."""
import argparse
import csv
from pathlib import Path
import sys
import threading
import time

from check_backend import Page
from check_render import orbit_session
from run import APPS, LoopbackServer


def measure(url, source, distinct):
    with orbit_session("Mono", APPS["Mono"], pipeline=True, probe_url=url) as call:
        def js(expr):
            result = call("Runtime.evaluate", expression=expr, returnByValue=True,
                          awaitPromise=True)
            if "exceptionDetails" in result:
                raise RuntimeError("Scheduler probe failed")
            return result["result"].get("value")

        def snapshot():
            call("HeapProfiler.collectGarbage")
            return call("Runtime.getHeapUsage")["usedSize"]

        deadline = time.monotonic() + 15
        while not js("document.readyState === 'complete' && typeof draw === 'function'"):
            if time.monotonic() > deadline:
                raise RuntimeError("Missing scene")
            time.sleep(.1)
        # Warm up the scheduler and wait for the transient notices to disappear.
        def toggle(script):
            js(script + "(240,true,location.origin,true,true);" + script + "(240,false)")

        toggle(source)
        time.sleep(1.7)
        before = snapshot()
        for i in range(24):
            script = source.replace("mono.kart.pacing", f"mono.probe.{i}") if distinct else source
            toggle(script)
        time.sleep(1.7)
        keys = js("Object.getOwnPropertySymbols(window).filter(k => Symbol.keyFor(k)?.startsWith('mono.')).length")
        if keys != (25 if distinct else 1):
            raise ValueError("Unexpected scheduler count")
        toggled = snapshot()
        js(source + "(240,true,location.origin,true,true)")
        js("new Promise(resolve => requestAnimationFrame(() => resolve(1)))")
        time.sleep(1.7)
        active = snapshot()
        delivered = js("""new Promise(resolve => {
          let count = 0;
          function onFrame() { count++; }
          for (let i = 0; i < 250000; i++) requestAnimationFrame(onFrame);
          requestAnimationFrame(() => requestAnimationFrame(() => resolve(count)));
        })""")
        if delivered != 250000:
            raise ValueError("Missing callbacks")
        time.sleep(1.7)
        burst = snapshot()
        return [keys, toggled - before, burst - active]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("header", type=Path)
    args = parser.parse_args()
    source = args.header.read_text().split('R"PACE(')[1].split(')PACE"')[0]
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["keys", "toggle_delta_bytes", "burst_delta_bytes"])
    with LoopbackServer(("127.0.0.1", 0), Page) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            for distinct in (False, True):
                writer.writerow(measure(f"http://127.0.0.1:{server.server_port}/orbit",
                                        source, distinct))
        finally:
            server.shutdown()
            thread.join()
