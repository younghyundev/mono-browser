"""Compare renderer command-buffer waits in local boost traces.

Each event is [start_ms_relative_to_input, duration_ms, thread_id, name].
Only aggregate timings are written. Nested parent spans are not added to waits.
"""
import argparse
import csv
import json
import math
from pathlib import Path
from statistics import median
import sys

from boost import WINDOWS, keydowns, longest_slow_run, segment


def wait_metrics(events, start, end):
    """Return longest wait, time covered by waits, and longest program query wait."""
    if not events or end <= start:
        raise ValueError("missing events or invalid window")
    queries = {}
    waits = set()
    for t, duration, thread, name in events:
        if not math.isfinite(t) or not math.isfinite(duration) or duration < 0:
            raise ValueError("invalid trace timing")
        left, right = max(t, start), min(t + duration, end)
        if right <= left:
            continue
        if name.endswith("::GetProgramiv"):
            queries.setdefault(thread, []).append((left, right))
        elif name.endswith("::WaitForGetOffset"):
            waits.add((left, right, thread))
    if not waits:
        raise ValueError("no command-buffer waits in window, check tracing and clock alignment")
    peak = total = 0
    query_peak = None
    covered = start
    for left, right, thread in sorted(waits):
        peak = max(peak, right - left)
        total += max(0, right - max(covered, left))
        covered = max(covered, right)
        # Trace times were rounded to the nearest microsecond.
        if any(a <= left + .001 and right <= b + .001 for a, b in queries.get(thread, [])):
            query_peak = max(query_peak or 0, right - left)
    return peak, total, query_peak


def webgl_overlap(events, start, end):
    """Count WebGL starts and the union of service spans within the peak wait."""
    waits = [(max(start, t), min(t + duration, end))
             for t, duration, _, name in events
             if name.endswith("::WaitForGetOffset") and t < end and t + duration > start]
    left, right = max(waits, key=lambda span: span[1] - span[0])
    starts = 0
    covered = left
    overlap = 0
    for t, duration, _, name in sorted(events):
        if name != "WebGL" or t >= right or t + duration <= left:
            continue
        starts += t >= left
        stop = min(right, t + duration)
        overlap += max(0, stop - max(covered, t))
        covered = max(covered, stop)
    return starts, overlap


def report(paths, stream):
    window = WINDOWS["boost"]
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(["run", "wait_peak_ms", "wait_union_ms", "program_wait_peak_ms",
                     "raf_peak_ms", "slow_run_ms", "key_to_raf_ms", "webgl_starts_during_peak",
                     "webgl_overlap_ms"])
    for path in paths:
        data = json.loads(path.read_text())
        frames = data["frames"]
        _, peak = segment(frames, *window)
        values = [*wait_metrics(data["events"], *window), peak,
                  longest_slow_run(frames, *window, 8.33),
                  median(pair[1] for pair in keydowns(data)),
                  *webgl_overlap(data["events"], *window)]
        writer.writerow([path.stem, *(round(v, 3) if v is not None else "" for v in values)])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("traces", type=Path, nargs="+")
    report(parser.parse_args().traces, sys.stdout)
