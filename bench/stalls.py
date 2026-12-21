"""Correlate long in-game rAF gaps with renderer-main trace intervals."""
import argparse
import csv
import json
import math
from pathlib import Path
import sys

from boost import WINDOWS, segment

TASK = "ThreadControllerImpl::RunTask"
JS = {"FunctionCall", "v8.callFunction", "RunMicrotasks", "EvaluateScript"}


def coverage(spans, start, end):
    """Union length after clipping. Nested trace events count only once."""
    total = 0
    cursor = start
    for left, right in sorted(spans):
        total += max(0, min(right, end) - max(left, cursor))
        cursor = max(cursor, right)
    return total


def correlate(trace, start, end):
    tasks, js, gc, waits = [], [], [], []
    for t, duration, name, cpu in trace["main"]:
        if not all(math.isfinite(v) for v in (t, duration, cpu)) or duration < 0:
            raise ValueError("Invalid renderer timing")
        span = t, t + duration
        if name == TASK:
            tasks.append((*span, cpu))
        elif name in JS:
            js.append(span)
        elif name.startswith("V8.GC") or name in ("MajorGC", "MinorGC"):
            gc.append(span)
    if not tasks or not js:
        raise ValueError("Renderer task or JavaScript trace missing")
    for t, duration, _, name in trace["events"]:
        if name.endswith("::WaitForGetOffset"):
            if not math.isfinite(t) or not math.isfinite(duration) or duration < 0:
                raise ValueError("Invalid wait timing")
            waits.append((t, t + duration))
    if not waits:
        raise ValueError("GPU wait trace missing")
    overlapping = [(a, b, cpu) for a, b, cpu in tasks if a < end and b > start]
    task = max(overlapping, key=lambda r: min(end, r[1]) - max(start, r[0]), default=None)
    # Also check the entire boost window for long work outside the peak gap.
    first, last = WINDOWS["boost"]
    def longest(spans):
        return max((max(0, min(b, last) - max(a, first)) for a, b in spans), default=0)

    return dict(gap_start_ms=start, gap_ms=end - start,
                task_ms=coverage([(a, b) for a, b, _ in overlapping], start, end),
                js_ms=coverage(js, start, end), gc_ms=coverage(gc, start, end),
                wait_ms=coverage(waits, start, end),
                full_task_wall_ms=task[1] - task[0] if task else None,
                full_task_cpu_ms=task[2] if task and task[2] >= 0 else None,
                boost_longest_task_ms=longest((a, b) for a, b, _ in tasks),
                boost_longest_js_ms=longest(js), boost_longest_gc_ms=longest(gc))


def summarize(trace):
    start, end = WINDOWS["boost"]
    frames = trace["frames"]
    segment(frames, start, end)
    gaps = [(a, b) for a, b in zip(frames, frames[1:]) if a < end and b > start and b > a]
    peak = max(gaps, key=lambda pair: pair[1] - pair[0])
    return [correlate(trace, a, b) for a, b in gaps
            if b - a > 1000 / 120 or (a, b) == peak]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", nargs="+", type=Path)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    for i, path in enumerate(parser.parse_args().runs):
        for j, row in enumerate(summarize(json.loads(path.read_text()))):
            if i == j == 0:
                writer.writerow(["run", *row])
            writer.writerow([path.stem, *("" if x is None else round(x, 3) for x in row.values())])
