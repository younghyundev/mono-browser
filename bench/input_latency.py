"""Time key delivery and frame callbacks during the local Orbit WebGL scene."""
import argparse
import csv
import json
from pathlib import Path
import math
import random
from statistics import median
import sys
import time

from boost import segment, WINDOWS

CONFIGS = {
    "sync": (),
    "urgent": ("--enable-features=UrgentMainFrameForInput",),
    "defer": ("--enable-features=DeferRendererTasksAfterInput",),
    "both": ("--enable-features=UrgentMainFrameForInput,DeferRendererTasksAfterInput",),
}
SCENE = """
(() => {
  const rows = [], frames = [];
  let hidden = document.hidden;
  function frame(t) {
    hidden ||= document.hidden;
    frames.push(performance.now());
    draw(t / 1000, tests[0][2]);
    requestAnimationFrame(frame);
  }
  function key(e) {
    if (e.repeat) return;
    const arrival = performance.now();
    const row = [arrival - e.timeStamp];
    rows.push(row);
    requestAnimationFrame(() => {
      const now = performance.now();
      row.push(now - arrival, now - e.timeStamp);
    });
  }
  addEventListener('keydown', key, true);
  requestAnimationFrame(frame);
  window.readTimings = () => ({rows, frames, hidden, lost: gl.isContextLost()});
})()
"""


def summarize(rows):
    """Rows are dispatch, listener-to-callback, total, all in ms."""
    if not rows or any(len(row) != 3 or any(not math.isfinite(x) or x < 0 for x in row)
                       for row in rows):
        raise ValueError("Missing or invalid input latency sample")
    totals = sorted(row[2] for row in rows)
    return [*(median(col) for col in zip(*rows)), totals[math.ceil(.95 * len(rows)) - 1]]


def measure(config, count=120, seed=42, *, pacing=None):
    from check_render import orbit_session
    from run import APPS
    rng = random.Random(seed)
    with orbit_session("Mono", APPS["Mono"], one_x=pacing is not None,
                       sync_one_x=pacing is None, switches=CONFIGS[config]) as call:
        def js(expression):
            res = call("Runtime.evaluate", expression=expression, returnByValue=True)
            if "exceptionDetails" in res:
                raise RuntimeError(res["exceptionDetails"]["text"])
            return res["result"].get("value")

        if pacing is not None:
            # Exercise the exact scheduler in the local Orbit document only.
            script = pacing.read_text().split('R"PACE(')[1].split(')PACE"')[0]
            script = script.replace("location.origin !== 'https://kartweb.app'",
                                    "location.protocol !== 'data:'")
            script = script.replace("!/^https?:$/.test(location.protocol)", "location.protocol !== 'data:'")
            # Older headers invoke the scheduler immediately.
            js("((toggle) => { if (typeof toggle === 'function') toggle(240) })(" +
               script + ")")
            if not js("requestAnimationFrame.name === 'request'"):
                raise RuntimeError("Orbit pacing was not installed")
        js(SCENE)
        time.sleep(1)
        for _ in range(count):
            # Vary the send phase independently of the browser's refresh clock.
            time.sleep(rng.uniform(.020, .045))
            for kind in ("rawKeyDown", "keyUp"):
                call("Input.dispatchKeyEvent", type=kind, code="ArrowUp", key="ArrowUp",
                     windowsVirtualKeyCode=38, timestamp=time.time())
        time.sleep(.15)
        data = js("readTimings()")
    if data["hidden"] or data["lost"] or len(data["rows"]) != count or len(data["frames"]) < 2:
        raise RuntimeError("Incomplete or interrupted Orbit run")
    times = data["frames"]
    return [1000 * (len(times) - 1) / (times[-1] - times[0]), *summarize(data["rows"])]


def split_timings(pairs):
    return [[dispatch, total - dispatch, total] for dispatch, total in pairs]


def kart_report(paths, writer):
    writer.writerow(["run", "event", "samples", "dispatch_ms", "listener_to_raf_ms",
                     "key_to_raf_ms", "p95_key_to_raf_ms", "boost_raf_hz", "boost_peak_ms"])
    for path in paths:
        data = json.loads(path.read_text())
        boost = segment(data["frames"], *WINDOWS["boost"])
        for event, field in (("down", "latency"), ("up", "releases")):
            rows = split_timings(data[field])
            if len(rows) != 5:
                raise ValueError(f"Expected five {event} events in {path.name}")
            values = [*summarize(rows), *boost]
            writer.writerow([path.stem, event, len(rows), *(round(x, 3) for x in values)])


def orbit_report(writer):
    writer.writerow(["run", "config", "raf_hz", "dispatch_ms", "listener_to_raf_ms",
                     "key_to_raf_ms", "p95_key_to_raf_ms"])
    for index, config in enumerate([*CONFIGS, *reversed(CONFIGS)], 1):
        writer.writerow([index, config, *(round(x, 3) for x in measure(config))])
        sys.stdout.flush()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--pace", type=Path, nargs="+", metavar="HEADER",
                      help="Compare local Pace headers on Orbit in Uncapped 1x")
    mode.add_argument("--kart", type=Path, nargs="+", help="Summarize local racing records")
    args = parser.parse_args()
    writer = csv.writer(sys.stdout, lineterminator="\n")
    if args.pace:
        writer.writerow(["pair", "header", "raf_hz", "dispatch_ms", "listener_to_raf_ms",
                         "key_to_raf_ms", "p95_key_to_raf_ms"])
        for pair in range(1, 4):
            for header in args.pace if pair % 2 else reversed(args.pace):
                row = measure("sync", 100, 42 + pair, pacing=header)
                writer.writerow([pair, header.name, *(round(x, 3) for x in row)])
                sys.stdout.flush()
    elif args.kart:
        kart_report(args.kart, writer)
    else:
        orbit_report(writer)
