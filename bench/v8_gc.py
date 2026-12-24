"""Compare renderer-main GC activity, rAF gaps and memory in racing sessions."""
import argparse
import csv
import json
import math
from pathlib import Path
import sys

from boost import WINDOWS, segment
from pacing import DRIVE, interval_stats, metrics, scheduler_metrics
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


def slow_gaps(frames, spans, start, end):
    for a, b in zip(frames, frames[1:]):
        if a < end and b > start and b - a > 1000 / 120:
            yield ((a - start) / 1000, b - a, coverage(spans["MinorGC"], a, b),
                   coverage(spans["MajorGC"], a, b))


def summarize(trace):
    start, end = -9700, WINDOWS["boost"][1]
    frames = trace["frames"]
    hz, _ = segment(frames, start, end)
    peak, over8, over16, _ = scheduler_metrics(trace)
    _, _, _, boost_peak, _, _, key = metrics(trace)
    spans = collections(trace["gc"], start, end)
    minor, major = spans["MinorGC"], spans["MajorGC"]
    slow = slow_gaps(frames, spans, start, end)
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
                slow_with_major=sum(overlap > 0 for _, _, _, overlap in slow),
                boost_peak_ms=boost_peak, key_to_raf_ms=key,
                renderer_mib=after["renderer"] / 1024, js_used_mib=after["heap"] / 2**20)


def pacing_report(trace):
    """Show GC overlap in the slowest 1% of callback intervals, including nested spans once."""
    cpu = trace["cpu"]
    if trace["hidden"] is not False or type(cpu) not in (float, int) or not math.isfinite(cpu) or cpu <= 0:
        raise ValueError("Hidden page or invalid CPU sample")
    if trace["size"] != [1.25, 1584, 891]:
        raise ValueError("Expected fixed 1.25x scale and 1584 x 891 canvas")
    row = summarize(trace)
    del row["boost_peak_ms"]
    start, end = DRIVE
    frames = trace["frames"]
    _, low, p99, *_ = interval_stats(frames, start, end)
    gaps = [(a, b) for a, b in zip(frames, frames[1:]) if b > a and a < end and b > start]
    tail = sorted(gaps, key=lambda gap: gap[0] - gap[1])[:math.ceil(len(gaps) / 100)]
    spans = collections(trace["gc"], start, end)
    combined = spans["MinorGC"] + spans["MajorGC"]
    overlaps = [coverage(combined, a, b) for a, b in tail]
    row.update(low_hz=low, p99_ms=p99, tail_count=len(tail),
               tail_with_gc=sum(ms > 0 for ms in overlaps), tail_gc_ms=sum(overlaps),
               longest_gap_gc_ms=overlaps[0], cpu_percent=cpu)
    return row


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", nargs="+", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--pacing", action="store_true", help="fixed-scale GC, slow-tail and CPU report")
    mode.add_argument("--gaps", action="store_true", help="Show each gap over 8.33 ms")
    args = parser.parse_args()
    writer = csv.writer(sys.stdout, lineterminator="\n")
    if args.gaps:
        writer.writerow(["run", "drive_time_s", "gap_ms", "minor_overlap_ms", "major_overlap_ms"])
    for i, path in enumerate(args.runs):
        trace = json.loads(path.read_text())
        row = pacing_report(trace) if args.pacing else summarize(trace)
        if args.gaps:
            start, end = -9700, WINDOWS["boost"][1]
            spans = collections(trace["gc"], start, end)
            for gap in slow_gaps(trace["frames"], spans, start, end):
                writer.writerow([path.stem, *(round(x, 4) for x in gap)])
            continue
        if not i:
            writer.writerow(["run", *row])
        writer.writerow([path.stem, *(round(x, 3) for x in row.values())])
