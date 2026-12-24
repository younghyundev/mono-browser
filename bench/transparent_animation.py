"""Check invisible transform animations in a disposable, muted local Orbit scene."""
import argparse
import csv
from pathlib import Path
import sys
import threading
import time

from check_backend import Page
from check_render import orbit_session
import cpu_transition as probe
from pace_input import SCENE
from pacing import interval_stats
from run import APPS, HERE, LoopbackServer


SETUP = """
(() => {
  const box = document.createElement('div');
  box.style.cssText = 'position:fixed;left:0;top:0;overflow:hidden;width:720px;pointer-events:none';
  document.body.append(box);
  const bars = Array.from({length:2}, () => {
    const bar = document.createElement('div');
    bar.style.cssText = 'height:4px;width:720px;background:#226688';
    box.append(bar);
    return bar.animate([{transform:'translateX(-100%)'}, {transform:'translateX(100%)'}],
                       {duration:1600, iterations:Infinity});
  });
  window.testBars = action => bars.forEach(a => a[action]());
  window.fadeBars = () => { box.style.opacity = '0'; };
  window.validateBars = state => getComputedStyle(box).opacity === '0' &&
      bars.every(a => a.playState === state);
})()
"""


def measure(call):
    def js(script):
        response = call("Runtime.evaluate", expression=script, returnByValue=True)
        if "exceptionDetails" in response:
            raise RuntimeError("Scene evaluation failed")
        return response["result"].get("value")

    deadline = time.monotonic() + 10
    while not js("document.readyState === 'complete' && typeof draw === 'function'"):
        if time.monotonic() > deadline:
            raise TimeoutError("Orbit did not start")
        time.sleep(.1)
    call("Performance.enable")
    header = (HERE.parent / "src/kart_pacing.h").read_text()
    js(header.split('R"PACE(')[1].split(')PACE"')[0] + "(240,true,location.origin,true)")
    if not js("requestAnimationFrame.name === 'request'"):
        raise RuntimeError("Pacing inactive")
    js(SCENE)
    js(SETUP)
    time.sleep(1.5)
    js("fadeBars()")
    for state in ("running", "paused", "paused", "running"):
        js("testBars('pause')" if state == "paused" else "testBars('play')")
        time.sleep(1)
        before = probe.snapshot(call)
        first = probe.thread_snapshot(before[2])
        start = js("performance.now()")
        time.sleep(3)
        end = js("performance.now()")
        after = probe.snapshot(call)
        last = probe.thread_snapshot(after[2])
        time.sleep(.1)
        data = js("readTimings()")
        if data["lost"] or data["hidden"] or not js(f"validateBars('{state}')"):
            raise RuntimeError("Invalid scene or animation state")
        stats = probe.difference(before, after, call.pid)
        threads = probe.thread_rates(first, last, after[0][0] - before[0][0])
        hz, low, *_ = interval_stats(data["frames"], start, end)
        yield [state, *(round(x, 3) for x in (stats["cpu"], stats["groups"]["gpu-process"],
                                              threads["compositor"], hz, low))]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=APPS["Mono"])
    args = parser.parse_args()
    with LoopbackServer(("127.0.0.1", 0), Page) as server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}/orbit"
            with orbit_session("Mono", args.exe, one_x=True, probe_url=url) as call:
                rows = list(measure(call))
        finally:
            server.shutdown()
            worker.join()
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["animations", "cpu", "gpu_process", "compositor", "hz", "low_hz"])
    writer.writerows(rows)
