"""Report callback pacing from single-player boost traces."""
import argparse
import csv
import json
import math
from pathlib import Path
from statistics import median
import sys

from boost import WINDOWS, segment


def release_metrics(trace):
    # The final accelerator release follows the screenshot. Its callback
    # can land outside the trace. Compare only the four earlier releases.
    releases = trace["releases"]
    if len(releases) not in (4, 5):
        raise ValueError("Expected four in-run releases and an optional final release")
    up = releases[:4]
    down = trace["latency"]
    for row in down + up:
        if len(row) != 2 or not all(math.isfinite(x) for x in row) or not 0 <= row[0] <= row[1]:
            raise ValueError("Invalid input timing")
    return [median(total for _, total in up),
            median(total - dispatch for dispatch, total in down),
            median(total - dispatch for dispatch, total in up)]


def scheduler_metrics(trace):
    """Check the whole drive from acceleration through the boost window."""
    delayed = trace["fallback"]
    if delayed is not None and not isinstance(delayed, bool):
        raise ValueError("Expected a boolean scheduler state or null for baseline")
    start, end = -9700, WINDOWS["boost"][1]
    times = trace["frames"]
    _, peak = segment(times, start, end)
    gaps = [b - a for a, b in zip(times, times[1:]) if b > start and a < end]
    return [peak, sum(gap > 1000 / 120 for gap in gaps),
            sum(gap > 1000 / 60 for gap in gaps), None if delayed is None else int(delayed)]


def metrics(trace):
    times = trace["frames"]
    straight, _ = segment(times, *WINDOWS["straight"])
    start, end = WINDOWS["boost"]
    hz, peak = segment(times, start, end)
    # Include stalls that straddle the window, as in boost.segment's peak.
    gaps = sorted((b - a for a, b in zip(times, times[1:])
                   if b > start and a < end and b > a), reverse=True)
    slow = gaps[:math.ceil(len(gaps) * .01)]
    inputs = trace["latency"]
    if len(inputs) != 5 or any(len(row) != 2 or not all(
            math.isfinite(v) and v >= 0 for v in row) for row in inputs):
        raise ValueError("Expected five valid keydown samples")
    return [straight, hz, 1000 * len(slow) / sum(slow), peak,
            sum(gap > 1000 / 120 for gap in gaps),
            sum(gap > 1000 / 60 for gap in gaps),
            median(total for _, total in inputs)]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", nargs="+", type=Path)
    parser.add_argument("--releases", action="store_true",
                        help="Include release latency and listener-to-callback waits")
    parser.add_argument("--scheduler", action="store_true",
                        help="Include drive-wide stalls and the final timer fallback state")
    args = parser.parse_args()
    writer = csv.writer(sys.stdout, lineterminator="\n")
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
