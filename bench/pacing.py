"""Report callback pacing from single-player boost traces."""
import argparse
import csv
import json
import math
from pathlib import Path
from statistics import median
import sys

from boost import WINDOWS, keydowns, segment, validate_timings

DRIVE = (-9700, WINDOWS["boost"][1])


def release_metrics(trace):
    # The final accelerator release follows the screenshot. Its callback
    # can land outside the trace. Compare only the four earlier releases.
    releases = trace.get("releases")
    if not isinstance(releases, list) or len(releases) not in (4, 5):
        raise ValueError("Expected four in-run releases and an optional final release")
    up = validate_timings(releases[:4])
    down = keydowns(trace)
    return [median(total for _, total in up),
            median(total - dispatch for dispatch, total in down),
            median(total - dispatch for dispatch, total in up)]


def scheduler_metrics(trace):
    """Check the whole drive from acceleration through the boost window."""
    delayed = trace["fallback"]
    if delayed is not None and not isinstance(delayed, bool):
        raise ValueError("Expected a boolean scheduler state or null for baseline")
    start, end = DRIVE
    times = trace["frames"]
    _, peak = segment(times, start, end)
    gaps = [b - a for a, b in zip(times, times[1:]) if b > start and a < end]
    return [peak, sum(gap > 1000 / 120 for gap in gaps),
            sum(gap > 1000 / 60 for gap in gaps), None if delayed is None else int(delayed)]


def interval_stats(times, start, end):
    """Use complete intervals for rate, all overlapping positive gaps for tails."""
    hz, peak = segment(times, start, end)
    gaps = sorted(b - a for a, b in zip(times, times[1:])
                  if b > start and a < end and b > a)
    slow = gaps[-math.ceil(len(gaps) / 100):]
    return [hz, 1000 * len(slow) / sum(slow), gaps[math.ceil(.99 * len(gaps)) - 1],
            peak, sum(gap > 1000 / 120 for gap in gaps),
            sum(gap > 1000 / 60 for gap in gaps)]


def segment_rows(trace):
    down = keydowns(trace)
    up, down_wait, up_wait = release_metrics(trace)
    inputs = [median(total for _, total in down), up, down_wait, up_wait]
    windows = (("drive", DRIVE), ("drift", WINDOWS["drift"]), ("boost", WINDOWS["boost"]))
    return [[name, *interval_stats(trace["frames"], *bounds), *inputs]
            for name, bounds in windows]


def metrics(trace):
    times = trace["frames"]
    straight, _ = segment(times, *WINDOWS["straight"])
    hz, low, _, peak, over8, over16 = interval_stats(times, *WINDOWS["boost"])
    return [straight, hz, low, peak, over8, over16,
            median(total for _, total in keydowns(trace))]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", nargs="+", type=Path)
    parser.add_argument("--releases", action="store_true",
                        help="Include release latency and listener-to-callback waits")
    parser.add_argument("--scheduler", action="store_true",
                        help="Include drive-wide stalls and the final timer fallback state")
    parser.add_argument("--segments", action="store_true",
                        help="Compare drive, drift and boost tails with run-wide input medians")
    args = parser.parse_args()
    writer = csv.writer(sys.stdout, lineterminator="\n")
    if args.segments:
        if args.scheduler or args.releases:
            parser.error("--segments is a separate report format")
        writer.writerow(["run", "segment", "raf_hz", "low_1pct_hz", "p99_ms", "peak_ms",
                         "over_8_33ms", "over_16_67ms", "run_keydown_ms", "run_keyup_ms",
                         "run_down_wait_ms", "run_up_wait_ms"])
        for run in args.runs:
            for name, *values in segment_rows(json.loads(run.read_text())):
                writer.writerow([run.stem, name, *(round(v, 3) for v in values)])
        sys.exit(0)
    extra = ["keyup_to_raf_ms", "keydown_wait_ms", "keyup_wait_ms"] if args.releases else []
    if args.scheduler:
        extra += ["drive_peak_ms", "drive_over_8_33ms", "drive_over_16_67ms", "timer_active"]
    writer.writerow(["run", "straight_raf_hz", "boost_raf_hz", "boost_low_1pct_hz",
                     "boost_peak_ms", "over_8_33ms", "over_16_67ms", "key_to_raf_ms", *extra])
    for run in args.runs:
        trace = json.loads(run.read_text())
        values = metrics(trace)
        if args.releases:
            values.extend(release_metrics(trace))
        if args.scheduler:
            values.extend(scheduler_metrics(trace))
        writer.writerow([run.stem, *(round(v, 2) if v is not None else "" for v in values)])
