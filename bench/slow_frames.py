"""Measure trace overlap in the slowest 1% of callback intervals.

Use a local JSON array of [start_ms, duration_ms, event_name, renderer_main].
Times and trace["frames"] must share the same input marker as their origin.
"""
import argparse
import csv
import json
import math
from pathlib import Path
import sys

from game_compare import WINDOW
from pacing import interval_stats
from stalls import coverage

EVENTS = {
    "MinorGC": "gc", "MajorGC": "gc", "FunctionCall": "js",
    "CommandBufferProxyImpl::WaitForGetOffset": "command_wait",
    "IOSurfaceImageBacking::WaitForCommandsToBeScheduled": "surface_wait",
}


def slow_frames(trace, events):
    if trace["hidden"] is not False:
        raise ValueError("Page must remain visible")
    times = trace["frames"]
    interval_stats(times, *WINDOW)  # Reject incomplete or unordered samples.
    gaps = [(a, b) for a, b in zip(times, times[1:])
            if b > a and a < WINDOW[1] and b > WINDOW[0]]
    spans = {key: [] for key in dict.fromkeys(EVENTS.values())}
    for start, duration, name, main in events:
        if not math.isfinite(start) or not math.isfinite(duration) or duration < 0:
            raise ValueError("Invalid event timing")
        kind = EVENTS.get(name)
        if kind and (main or kind == "surface_wait"):
            spans[kind].append((start, start + duration))
    rows = []
    for a, b in sorted(gaps, key=lambda pair: pair[0] - pair[1])[:math.ceil(len(gaps) / 100)]:
        row = dict(start_ms=a, gap_ms=b - a)
        for kind, intervals in spans.items():
            # Deduplicate nested events within each category. Categories may overlap.
            row[kind + "_ms"] = coverage(((x, y) for x, y in intervals if x < b and y > a), a, b)
        rows.append({key: round(value, 3) for key, value in row.items()})
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path)
    parser.add_argument("events", type=Path)
    args = parser.parse_args()
    rows = slow_frames(json.loads(args.trace.read_text()), json.loads(args.events.read_text()))
    writer = csv.DictWriter(sys.stdout, fieldnames=rows[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
