"""Muted, paired key and mouse timing on a local WebGL scene."""
import argparse
import csv
import random
import sys
import threading
import time
from pathlib import Path

import cpu_usage
from check_backend import Page
from check_render import orbit_session
from input_latency import summarize
from pacing import interval_stats
from run import APPS, LoopbackServer


SCENE = """
(() => {
  const frames = [], inputs = {keydown: [], keyup: [], mousedown: [], mouseup: []};
  let hidden = document.hidden;
  function drawFrame(t) {
    hidden ||= document.hidden;
    frames.push(performance.now());
    draw(t / 1000, 960);
    requestAnimationFrame(drawFrame);
  }
  function record(e) {
    if (!e.isTrusted || e.repeat) return;
    const arrival = performance.now(), stamp = e.timeStamp;
    const row = [arrival - stamp];
    inputs[e.type].push(row);
    requestAnimationFrame(() => {
      const now = performance.now();
      row.push(now - arrival, now - stamp);
    });
  }
  for (const type of Object.keys(inputs)) addEventListener(type, record, true);
  requestAnimationFrame(drawFrame);
  window.readTimings = () => ({inputs, frames, hidden, lost: gl.isContextLost()});
  const rect = canvas.getBoundingClientRect();
  return [rect.left + rect.width / 2, rect.top + rect.height / 2];
})()
"""


def measure(url, header, pair, hz, count, mode=None, startup=False, pipeline=None, cpu=False,
            trace=None, low_latency=False, *, exe=None, switches=()):
    rng = random.Random(42 + pair)
    name = "Chrome" if mode == "Chrome" else "Mono"
    paced = mode in (None, "Pace")
    with orbit_session(name, exe or APPS[name], switches=switches,
                       one_x=(paced or mode == "Uncapped") and not pipeline,
                       probe_url=url, pipeline=bool(pipeline),
                       on_event=trace.receive if trace else None) as call:
        def js(expression):
            r = call("Runtime.evaluate", expression=expression, returnByValue=True)
            if "exceptionDetails" in r:
                raise RuntimeError(r["exceptionDetails"]["text"])
            return r["result"].get("value")

        # DevTools can expose the target before Orbit has created its canvas.
        deadline = time.monotonic() + 5
        while not js("document.readyState === 'complete' && typeof draw === 'function'"):
            if time.monotonic() >= deadline:
                raise RuntimeError("Orbit scene did not initialize")
            time.sleep(.05)
        if pipeline is not None and js("devicePixelRatio") != 1:
            raise RuntimeError("Expected 1x for the compositor comparison")
        if mode:
            call("Emulation.setDeviceMetricsOverride", width=960, height=640,
                 deviceScaleFactor=1, mobile=False)
            time.sleep(.5)
            if js("[innerWidth,innerHeight,devicePixelRatio,canvas.width,canvas.height]") != [960,640,1,1280,720]:
                raise RuntimeError("Unexpected viewport or canvas")
        if paced:
            script = header.read_text().split('R"PACE(')[1].split(')PACE"')[0]
            if low_latency and "lowLatency = false" not in script:
                raise ValueError("Header does not support low latency")
            js(f"{script}({hz},true,location.origin,{str(low_latency).lower()})")
            if not js("requestAnimationFrame.name === 'request'"):
                raise RuntimeError("Pace not active")
        x, y = js(SCENE)
        time.sleep(1)
        if cpu:
            before = cpu_usage.snapshot(call.pid)
        if trace:
            trace.start(call)
        start = js("performance.now()")
        for i in range(count):
            for mouse in ([False, True] if i % 2 else [True, False]):
                for down in (True, False):
                    time.sleep(rng.uniform(.012, .027))
                    if mouse:
                        call("Input.dispatchMouseEvent", x=x, y=y, button="left",
                             type="mousePressed" if down else "mouseReleased",
                             buttons=int(down), clickCount=1, timestamp=time.time())
                    else:
                        call("Input.dispatchKeyEvent", type="rawKeyDown" if down else "keyUp",
                             key="a", code="KeyA", windowsVirtualKeyCode=65, timestamp=time.time())
        time.sleep(.1)
        data = js("readTimings()")
        if trace:
            trace.finish(call)
        if cpu:
            usage = cpu_usage.percent(before, cpu_usage.snapshot(call.pid))
    if data["hidden"] or data["lost"] or any(len(v) != count for v in data["inputs"].values()):
        raise RuntimeError("Incomplete scene or input stream")
    frames = data["frames"]
    stats = interval_stats(frames, start, frames[-1])
    if startup:
        if len(frames) < 4 or frames[3] >= start:
            raise RuntimeError("Insufficient warmup frames")
        stats.extend(frames[i+1] - frames[i] for i in range(3))
        stats.append(sum(b - a > 1000 / 60 for a, b in zip(frames, frames[1:]) if b <= start))
    if pipeline is not None:
        mode = "pipeline" if pipeline else "base"
        stats.extend(data["inputs"]["mousedown"][0])
    if cpu:
        stats.append(usage)
    label = mode or header.name
    if low_latency and paced:
        label += "-LL"
    for event, rows in data["inputs"].items():
        values = [*summarize(rows), *stats]
        yield [pair, label, hz if paced else "", event, count, *(round(v, 3) for v in values)]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("headers", type=Path, nargs="*")
    parser.add_argument("--hz", type=int, choices=(120, 240, 288), default=240)
    parser.add_argument("--count", type=int, default=60)
    parser.add_argument("--compare", action="store_true", help="Compare Chrome and three Mono modes")
    parser.add_argument("--startup", action="store_true", help="Also record the first three gaps and warmup stalls")
    parser.add_argument("--pipeline", action="store_true", help="Compare saved Uncapped 1x and Full Pipeline modes")
    parser.add_argument("--cpu", action="store_true", help="Sample macOS process-tree CPU over the input window")
    parser.add_argument("--low-latency", action="store_true", help="Use the Pace 240 low latency mode")
    args = parser.parse_args()
    if args.low_latency and args.hz != 240:
        parser.error("--low-latency requires --hz 240")
    if sum((args.compare, args.pipeline, bool(args.headers))) != 1 or args.count < 1:
        parser.error("Provide --compare, --pipeline or one or more headers, and a positive count")
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["pair", "mode" if args.compare or args.pipeline else "header", "target", "event", "count", "dispatch_ms", "wait_ms",
                     "total_ms", "p95_ms", "raf_hz", "low_hz", "p99_ms", "peak_ms", "over8", "over16"] +
                    (["gap1_ms", "gap2_ms", "gap3_ms", "warmup_over16"] if args.startup else []) +
                    (["first_mouse_dom_ms", "first_mouse_wait_ms", "first_mouse_total_ms"] if args.pipeline else []) +
                    (["cpu_percent"] if args.cpu else []))
    with LoopbackServer(("127.0.0.1", 0), Page) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}/orbit"
            header = Path(__file__).resolve().parents[1] / "src/kart_pacing.h"
            if args.pipeline:
                for pair in range(1, 4):
                    for enabled in (pair % 2 == 0, pair % 2 != 0):
                        writer.writerows(measure(url, header, pair, args.hz, args.count,
                                                 startup=args.startup, pipeline=enabled,
                                                 cpu=args.cpu, low_latency=args.low_latency))
                        sys.stdout.flush()
            elif args.compare:
                modes = ["Chrome", "Sync", "Uncapped", "Pace"]
                # Balance each mode's position and immediate predecessor.
                for pair in range(1, 5):
                    for offset in (0, 1, 3, 2):
                        mode = modes[(pair - 1 + offset) % 4]
                        writer.writerows(measure(url, header, pair, args.hz, args.count, mode, args.startup,
                                                 cpu=args.cpu, low_latency=args.low_latency))
                        sys.stdout.flush()
            else:
                for pair in range(1, 4):
                    for header in args.headers if pair % 2 else reversed(args.headers):
                        writer.writerows(measure(url, header, pair, args.hz, args.count, startup=args.startup,
                                                 cpu=args.cpu, low_latency=args.low_latency))
                        sys.stdout.flush()
        finally:
            server.shutdown()
            thread.join()
