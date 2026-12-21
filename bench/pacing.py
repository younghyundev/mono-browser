"""Report callback pacing from single-player boost traces."""
import argparse
import csv
import json
import math
from pathlib import Path
from statistics import median
import sys

from boost import WINDOWS, segment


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
    args = parser.parse_args()
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["run", "straight_raf_hz", "boost_raf_hz", "boost_low_1pct_hz",
                     "boost_peak_ms", "over_8_33ms", "over_16_67ms", "key_to_raf_ms"])
    for run in args.runs:
        values = metrics(json.loads(run.read_text()))
        writer.writerow([run.stem, *(round(value, 2) for value in values)])
