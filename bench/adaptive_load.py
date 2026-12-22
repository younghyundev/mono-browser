"""Muted macOS Orbit load transitions and IOSurface scheduling waits."""
import argparse
import csv
import json
from pathlib import Path
import sys
import threading
import time

from latency_trace import WaitTrace, reduce_events
from pacing import interval_stats

SCENE = """
((bounded, passes) => {
  const scheduler = window[Symbol.for("mono.kart.pacing")];
  const frames = [], draws = [], rates = [], fences = [];
  let failed = false, done = false;
  document.addEventListener('visibilitychange', () => { hidden ||= document.hidden; });
  function available() {
    while (fences.length) {
      const status = gl.clientWaitSync(fences[0], 0, 0);
      if (status === gl.TIMEOUT_EXPIRED) break;
      if (status === gl.WAIT_FAILED) failed = true;
      gl.deleteSync(fences.shift());
    }
    return fences.length < 2;
  }
  let hidden = document.hidden;
  const start = performance.now();
  function frame() {
    const t = performance.now() - start;
    hidden ||= document.hidden;
    frames.push(t);
    const hz = scheduler.rate();
    if (rates.at(-1)?.[1] !== hz) rates.push([t, hz]);
    const heavy = t >= 4000 && t < 9000;
    if (!bounded || available()) {
      draws.push(t);
      for (let i = 0; i < (heavy ? passes : 1); ++i)
        draw(t / 1000, heavy ? 4800 : 960);
      if (bounded) {
        const fence = gl.fenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE, 0);
        if (!fence) failed = true;
        else fences.push(fence);
        gl.flush();
      }
    }
    if (t < 20000) requestAnimationFrame(frame);
    else {
      for (const fence of fences) gl.deleteSync(fence);
      done = true;
    }
  }
  requestAnimationFrame(frame);
  window.readLoad = () => ({frames, draws, rates, hidden,
    failed: failed || gl.isContextLost() || gl.getError() !== gl.NO_ERROR});
  window.loadDone = () => done;
  window.loadTime = () => performance.now() - start;
})
"""


def measure(url, mode, passes):
    from check_render import orbit_session
    from run import APPS

    adaptive = mode != 'fixed'
    trace = WaitTrace()
    with orbit_session("Mono", APPS["Mono"], pipeline=True, probe_url=url,
                       on_event=trace.receive) as call:
        def js(expr):
            result = call("Runtime.evaluate", expression=expr, returnByValue=True)
            if "exceptionDetails" in result:
                raise RuntimeError("Orbit evaluation failed")
            return result["result"].get("value")

        deadline = time.monotonic() + 30
        while not js("document.readyState === 'complete' && typeof draw === 'function'"):
            if time.monotonic() >= deadline:
                raise RuntimeError("Missing Orbit scene")
            time.sleep(.1)
        if js("[canvas.width,canvas.height,devicePixelRatio]") != [1280, 720, 1]:
            raise RuntimeError("Unexpected resolution")
        header = Path(__file__).resolve().parents[1] / "src/kart_pacing.h"
        script = header.read_text().split('R"PACE(')[1].split(')PACE"')[0]
        js(f"{script}(240,true,location.origin,true,{json.dumps(adaptive)})")
        js(f"{SCENE}({json.dumps(mode == 'bounded')},{passes})")

        deadline = time.monotonic() + 30

        def until(ms):
            while True:
                remaining = ms - js("loadTime()")
                if remaining <= 0:
                    break
                if time.monotonic() > deadline:
                    raise RuntimeError("Orbit timeout")
                time.sleep(min(remaining / 1000, max(0, deadline - time.monotonic())))

        until(4500)
        trace.start(call)
        until(8500)
        trace.finish(call)
        until(20000)
        while not js("loadDone()"):
            if time.monotonic() >= deadline:
                raise RuntimeError("Missing final callback")
            time.sleep(.02)
        data = js("readLoad()")
    if data["hidden"] or data["failed"]:
        raise RuntimeError("Interrupted run")
    return summarize(data, trace.events)


def summarize(data, events):
    frames = data["frames"]
    draws = data["draws"]
    if not frames or frames[-1] < 20000 or not draws or draws[-1] < 19500:
        raise ValueError("Incomplete load transition")
    submitted = interval_stats(draws, 4500, 8500)
    skipped = sum(4500 <= t < 8500 for t in frames) - sum(4500 <= t < 8500 for t in draws)
    stats = interval_stats(frames, 4500, 8500)
    recovery = interval_stats(draws, 17000, 19500)
    peak, share = reduce_events(events)
    rates = " ".join(str(rate) for _, rate in data["rates"])
    return [rates, *(round(x, 3) for x in (stats[0], *submitted[:4], skipped, peak, share, recovery[0]))]


if __name__ == "__main__":
    from check_backend import Page
    from run import LoopbackServer

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pairs", type=int, default=2)
    parser.add_argument("--passes", type=int, default=3)
    args = parser.parse_args()
    if args.passes < 1:
        parser.error("Need at least one draw pass")
    if args.pairs < 1:
        parser.error("Need at least one pair")
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow("pair passes mode targets raf_hz draw_hz draw_low_hz p99_ms peak_ms skipped wait_peak_ms wait_pct recovery_draw_hz".split())
    with LoopbackServer(("127.0.0.1", 0), Page) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}/orbit"
            for pair in range(1, args.pairs + 1):
                modes = ["fixed", "auto", "bounded"]
                for mode in modes if pair % 2 else reversed(modes):
                    writer.writerow([pair, args.passes, mode, *measure(url, mode, args.passes)])
                    sys.stdout.flush()
        finally:
            server.shutdown()
            thread.join()
