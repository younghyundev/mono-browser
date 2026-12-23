"""Compare short-run V8 heap growth in Mono with a synthetic frame clock."""
import argparse
import csv
from pathlib import Path
import sys
import threading
import time

from check_backend import Page

from check_render import orbit_session
from run import APPS, LoopbackServer


PROBE = """
window.runQueue = (() => {
  const location = {protocol: 'https:', origin: 'https://example.test'};
  let next, now = 0;
  const window = {
    requestAnimationFrame(fn) { next = fn; return 1; },
    cancelAnimationFrame() {}, addEventListener() {}, removeEventListener() {}
  };
  const document = {createElement: () => ({style: {}}), documentElement: {appendChild() {}}};
  const performance = {now: () => now}, setTimeout = () => 0;
  SCRIPT(240, true, location.origin, true);
  let hits = 0;
  function callback() {
    hits++;
    if (REPEAT) window.requestAnimationFrame(callback);
  }
  if (REPEAT) {
    for (let j = 0; j < WIDTH; j++) window.requestAnimationFrame(callback);
  }
  return count => {
    hits = 0;
    const start = globalThis.performance.now();
    for (let i = 0; i < count; i++) {
      if (!REPEAT) {
        for (let j = 0; j < WIDTH; j++) window.requestAnimationFrame(callback);
      }
      now += 5;
      next(now);
    }
    if (hits !== count * WIDTH) throw Error('Unexpected callback count');
    return globalThis.performance.now() - start;
  };
})();
runQueue(5000)
"""


def validate(events, count):
    marks = {}
    collections = []
    for event in events:
        name = event["name"]
        if name.startswith("queue-") and event["ph"] == "I":
            marks[name] = event
        if name in ("MinorGC", "MajorGC") and event["ph"] == "X":
            collections.append(event)
    for i in range(count):
        control, start, end = (marks[f"queue-{i}-{tag}"] for tag in ("control", "start", "end"))

        def same_thread(e):
            return (e["pid"], e["tid"]) == (start["pid"], start["tid"])

        if not (same_thread(control) and same_thread(end) and control["ts"] < start["ts"] < end["ts"]):
            raise RuntimeError(f"Invalid trace markers for sample {i}")
        spans = [(e["ts"], e["ts"] + e["dur"]) for e in collections if same_thread(e)]
        if not any(control["ts"] <= a <= b < start["ts"] for a, b in spans):
            raise RuntimeError(f"Missing forced collection for sample {i}")
        if any(a <= end["ts"] and b >= start["ts"] for a, b in spans):
            raise RuntimeError(f"GC during sample {i}")


def measure(call, header, width, repeat, index):
    def evaluate(expression):
        response = call("Runtime.evaluate", expression=expression, returnByValue=True)
        if "exceptionDetails" in response:
            raise RuntimeError(response["exceptionDetails"]["text"])
        return response["result"]["value"]

    source = header.read_text().split('R"PACE(')[1].split(')PACE"')[0]
    probe = PROBE.replace("WIDTH", str(width)).replace("REPEAT", str(repeat).lower())
    evaluate(probe.replace("SCRIPT", source))
    evaluate(f"performance.mark('queue-{index}-control'); 0")
    call("HeapProfiler.collectGarbage")
    evaluate(f"performance.mark('queue-{index}-start'); 0")
    start = call("Runtime.getHeapUsage")["usedSize"]
    ticks = min(2000, 8000 // width)
    elapsed = evaluate(f"runQueue({ticks})")
    growth = call("Runtime.getHeapUsage")["usedSize"] - start
    evaluate(f"performance.mark('queue-{index}-end'); 0")
    return ticks, round(elapsed, 3), growth


def benchmark(args, url):
    events, rows = [], []
    complete = None

    def collect(event):
        nonlocal complete
        if event["method"] == "Tracing.dataCollected":
            events.extend(event["params"]["value"])
        elif event["method"] == "Tracing.tracingComplete":
            complete = event["params"]

    variants = [("baseline", args.baseline), ("slots", args.candidate)]
    with orbit_session("Mono", args.exe, one_x=True, probe_url=url, on_event=collect) as call:
        call("Tracing.start", categories="-*,devtools.timeline,blink.user_timing",
             transferMode="ReportEvents")
        for pair in range(1, 6):
            for width in (1, 4, 8, 16, 64):
                for repeat in (False, True):
                    pattern = "repeat" if repeat else "batch"
                    for version, path in variants if pair % 2 else reversed(variants):
                        rows.append([pair, version, pattern, width,
                                     *measure(call, path, width, repeat, len(rows))])
        call("Tracing.end")
        deadline = time.monotonic() + 15
        while complete is None and time.monotonic() < deadline:
            time.sleep(.02)
            call("Runtime.evaluate", expression="0")
        if complete is None or complete.get("dataLossOccurred"):
            raise RuntimeError("Incomplete GC trace")
    validate(events, len(rows))
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--exe", type=Path, default=APPS["Mono"])
    args = parser.parse_args()
    with LoopbackServer(("127.0.0.1", 0), Page) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            rows = benchmark(args, f"http://127.0.0.1:{server.server_port}/")
        finally:
            server.shutdown()
            thread.join()
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["pair", "version", "pattern", "callbacks", "ticks", "elapsed_ms", "heap_growth_bytes"])
    writer.writerows(rows)
