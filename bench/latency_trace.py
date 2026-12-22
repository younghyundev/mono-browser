"""Trace macOS IOSurface scheduling waits separately from untraced Orbit input tests."""
import time

WAIT = "IOSurfaceImageBacking::WaitForCommandsToBeScheduled"


def reduce_events(events):
    start, = [e for e in events if e.get("name") == "mono-input-start" and e["ph"] == "I"]
    stop, = [e for e in events if e.get("name") == "mono-input-stop" and e["ph"] == "I"]
    thread = start["pid"], start["tid"]
    duration = (stop["ts"] - start["ts"]) / 1000
    if thread != (stop["pid"], stop["tid"]) or duration <= 0:
        raise ValueError("Invalid renderer markers")
    spans = []
    for e in events:
        if e["ph"] != "X" or e.get("name") != WAIT:
            continue
        a = max(start["ts"], e["ts"])
        b = min(stop["ts"], e["ts"] + e["dur"])
        if b > a:
            spans.append((a, b))
    if not spans:
        raise ValueError("Missing IOSurface waits")
    covered = start["ts"]
    total = peak = 0
    for a, b in sorted(spans):
        peak = max(peak, b - a)
        total += max(0, b - max(a, covered))
        covered = max(covered, b)
    return peak / 1000, 100 * total / (stop["ts"] - start["ts"])


class WaitTrace:
    def __init__(self):
        self.events = []
        self.complete = False

    def receive(self, message):
        if message["method"] == "Tracing.dataCollected":
            for e in message["params"]["value"]:
                name = e.get("name", "")
                if name in ("mono-input-start", "mono-input-stop") or name == WAIT:
                    self.events.append(e)
        elif message["method"] == "Tracing.tracingComplete":
            if message["params"].get("dataLossOccurred"):
                raise RuntimeError("Lost GPU trace data")
            self.complete = True

    def start(self, call):
        call("Tracing.start", categories="-*,blink.user_timing,gpu", transferMode="ReportEvents")
        call("Runtime.evaluate", expression="performance.mark('mono-input-start')")

    def finish(self, call):
        call("Runtime.evaluate", expression="performance.mark('mono-input-stop')")
        call("Tracing.end")
        for _ in range(100):
            if self.complete:
                return
            time.sleep(.05)
            call("Runtime.evaluate", expression="0")
        raise RuntimeError("GPU trace timed out")


if __name__ == "__main__":
    import argparse
    import csv
    from pathlib import Path
    import sys
    import threading

    from pace_input import LoopbackServer, Page, measure

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("header", type=Path)
    parser.add_argument("--pairs", type=int, default=3)
    args = parser.parse_args()
    if args.pairs < 1:
        parser.error("Need at least one pair")
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(["pair", "mode", "peak_wait_ms", "wait_percent"])
    with LoopbackServer(("127.0.0.1", 0), Page) as server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}/orbit"
            for pair in range(1, args.pairs + 1):
                for pipeline in (pair % 2 == 0, pair % 2 != 0):
                    trace = WaitTrace()
                    list(measure(url, args.header, pair, 240, 24, mode="Pace",
                                 pipeline=pipeline, trace=trace, low_latency=True))
                    peak, pct = reduce_events(trace.events)
                    out.writerow([pair, "full" if pipeline else "base", round(peak, 3), round(pct, 3)])
                    sys.stdout.flush()
        finally:
            server.shutdown()
            worker.join()
