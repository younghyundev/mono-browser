"""Summarize frame gaps from a reduced, renderer-main Chromium trace."""
import argparse
import csv
import json
import math
from pathlib import Path
import sys

from stalls import coverage

COLUMNS = ["gap_start_ms", "gap_ms", "promise_ms", "microtasks_ms", "gc_ms",
           "gpu_wait_ms", "layout_ms", "resource_ms", "draw_count"]


def number(x):
    return type(x) in (float, int) and math.isfinite(x)


def interval(start, duration):
    if not number(start) or not number(duration) or duration < 0 or not number(start + duration):
        raise ValueError("Invalid trace interval")
    return start, start + duration


def reduce_trace(observation, events):
    """Align one complete Chromium trace with one restart_watch.js observation."""
    def mark(name):
        event, = [e for e in events if e["name"] == name and e["ph"] in ("I", "i")]
        return event

    start = mark("mono-restart-start")
    end = mark("mono-restart-end")

    def main(event):
        return (event["pid"], event["tid"]) == (start["pid"], start["tid"])

    if not main(end) or not any(e["name"] == "thread_name" and main(e) and
                                e["args"].get("name") == "CrRendererMain" for e in events):
        raise ValueError("Missing renderer main thread or mismatched markers")

    def relative(e):
        return (e["ts"] - start["ts"]) / 1000

    intervals = [[relative(e), e["dur"] / 1000, e["name"], e.get("tdur", -1000) / 1000]
                 for e in events if e["ph"] == "X" and main(e) and e.get("dur", 0) > 0]
    draws = sorted(relative(e) for e in events if e["pid"] == start["pid"] and
                   e["name"] == "DrawFrame" and e["ph"] in ("I", "i"))
    return dict(observation, main=intervals, draw=draws, endmark=relative(end))


def summarize(run):
    """All times are ms relative to the same user timing mark. Categories overlap."""
    end = run["endmark"]
    if run["hidden"] is not False or not number(end) or end <= 0:
        raise ValueError("Invalid or hidden observation")
    # Page timestamps can be rounded relative to Chromium's trace clock.
    # Refuse truncated 100 ms stalls rather than count partial intervals.
    limit = end + 0.2
    first, final = run.get("first", 0), run.get("last", end)
    if (not number(first) or not number(final) or not 0 <= first <= final <= limit
            or first >= 100 or end - final >= 100):
        raise ValueError("Missing callbacks or incomplete observation at boundary")
    if not run["main"] or not run["draw"] or not all(map(number, run["draw"])):
        raise ValueError("Missing trace data")
    spans = {name: [] for name in COLUMNS[2:-1]}
    for t, duration, name, _ in run["main"]:
        span = interval(t, duration)
        if name == "RunMicrotasks":
            spans["microtasks_ms"].append(span)
        if name.startswith("V8.GC") or name in ("MajorGC", "MinorGC"):
            spans["gc_ms"].append(span)
        if name.endswith("::WaitForGetOffset"):
            spans["gpu_wait_ms"].append(span)
        if name in ("Layout", "UpdateLayoutTree"):
            spans["layout_ms"].append(span)
    for _, _, _, scripts in run["loaf"]:
        for t, duration, kind, _ in scripts:
            if kind == "resolve-promise":
                spans["promise_ms"].append(interval(t, duration))
    spans["resource_ms"] = [interval(t, length) for t, length in run["resources"]]
    rows = []
    last = first
    for a, b in run["gaps"]:
        if not number(a) or not number(b) or not last <= a < b <= (final if "last" in run else limit):
            raise ValueError("Invalid or unordered frame gap")
        last = b
        if b - a >= 100:
            times = [coverage(spans[k], a, b) for k in COLUMNS[2:-1]]
            rows.append([a, b - a, *times, sum(a <= t < b for t in run["draw"])])
    return rows


def report(paths, stream):
    rows = []
    for i, path in enumerate(paths, 1):
        run = json.loads(path.read_text())
        rows.extend([i, *(round(v, 3) for v in row)] for row in summarize(run))
    csv.writer(stream, lineterminator="\n").writerows([["run", *COLUMNS], *rows])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", type=Path, nargs="+")
    report(parser.parse_args().paths, sys.stdout)
