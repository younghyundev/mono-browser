"""Compare renderer-main GC activity, rAF gaps and memory in Kartweb drives."""
import argparse
import csv
import json
import math
from pathlib import Path
import sys

from boost import WINDOWS, segment
from pacing import metrics, scheduler_metrics
from stalls import coverage


def collections(events, start, end):
    spans = {"MinorGC": [], "MajorGC": []}
    if not events:
        raise ValueError("Missing GC trace")
    for t, duration, name in events:
        if name not in spans or not math.isfinite(t) or not math.isfinite(duration) or duration < 0:
            raise ValueError("Invalid GC event")
        left, right = max(start, t), min(end, t + duration)
        if right > left:
            spans[name].append((left, right))
    return spans


def summarize(trace):
    start, end = -9700, WINDOWS["boost"][1]
    frames = trace["frames"]
    hz, _ = segment(frames, start, end)
    peak, over8, over16, _ = scheduler_metrics(trace)
    _, _, _, boost_peak, _, _, key = metrics(trace)
    spans = collections(trace["gc"], start, end)
    minor, major = spans["MinorGC"], spans["MajorGC"]
    slow = [(a, b) for a, b in zip(frames, frames[1:])
            if a < end and b > start and b - a > 1000 / 120]
    before, after = trace["pre"], trace["post"]
    if before["processes"] <= 0 or before["processes"] != after["processes"]:
        raise ValueError("Renderer count changed")
    sizes = [trace["limit"], before["renderer"], after["renderer"], before["heap"], after["heap"]]
    if any(type(x) is not int or x <= 0 for x in sizes):
        raise ValueError("Invalid memory sample")
    return dict(heap_limit_mib=trace["limit"] / 2**20, minor_count=len(minor),
                major_count=len(major), gc_ms=coverage(minor + major, start, end),
                minor_peak_ms=max((b - a for a, b in minor), default=0),
                major_peak_ms=max((b - a for a, b in major), default=0),
                drive_hz=hz, drive_peak_ms=peak, over_8_33ms=over8, over_16_67ms=over16,
                slow_with_major=sum(coverage(major, a, b) > 0 for a, b in slow),
                boost_peak_ms=boost_peak, key_to_raf_ms=key,
                renderer_mib=after["renderer"] / 1024, js_used_mib=after["heap"] / 2**20)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", nargs="+", type=Path)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    for i, path in enumerate(parser.parse_args().runs):
        row = summarize(json.loads(path.read_text()))
        if not i:
            writer.writerow(["run", *row])
        writer.writerow([path.stem, *(round(x, 3) for x in row.values())])
