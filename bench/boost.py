"""Summarize passive animation-frame timings relative to a boost input."""
import argparse
import csv
import json
import math
from pathlib import Path
from statistics import median, mean
import sys

# Milliseconds relative to the boost key. Exclude screen capture boundaries.
WINDOWS = {"straight": (-9000, -4700), "drift": (-4220, -3810), "boost": (0, 620)}


def segment(times, start, end):
    if len(times) < 2 or times[0] > start or times[-1] < end:
        raise ValueError("incomplete measurement window")
    # Keep boundary-spanning stalls in the peak measurement, but compute
    # cadence only from intervals wholly within the selected window.
    deltas = []
    peak = 0
    for left, right in zip(times, times[1:]):
        if not math.isfinite(left) or not math.isfinite(right) or right < left:
            raise ValueError("invalid timestamp")
        if left >= end or right <= start or left == right:
            continue
        peak = max(peak, right - left)
        if start <= left and right <= end:
            deltas.append(right - left)
    if not deltas:
        raise ValueError("no complete frame intervals")
    return 1000 / mean(deltas), peak


def longest_slow_run(times, start, end, budget):
    """Sum consecutive over-budget intervals in a validated segment."""
    if not math.isfinite(budget) or budget <= 0:
        raise ValueError("invalid frame budget")
    longest = current = 0
    for left, right in zip(times, times[1:]):
        if left >= end or right <= start or right == left:
            continue
        delta = right - left
        current = current + delta if delta > budget else 0
        longest = max(current, longest)
    return longest


def keydowns(trace):
    rows = trace.get("latency")
    if not isinstance(rows, list) or len(rows) != 5:
        raise ValueError("Expected five keydown samples")
    return validate_timings(rows)


def validate_timings(rows):
    for pair in rows:
        if (not isinstance(pair, (list, tuple)) or len(pair) != 2 or
                not all(type(t) in (float, int) and math.isfinite(t) for t in pair)
                or not 0 <= pair[0] <= pair[1]):
            raise ValueError("Invalid input timing")
    return rows


def summarize(traces, stream, budget=None):
    writer = csv.writer(stream, lineterminator="\n")
    extra = [] if budget is None else ["budget_ms", "longest_slow_run_ms"]
    writer.writerow(["run", "segment", "raf_hz", "max_interval_ms",
                     "run_dispatch_ms", "run_key_to_raf_ms", *extra])
    for path in traces:
        trace = json.loads(path.read_text())
        samples = keydowns(trace)
        inputs = [median(column) for column in zip(*samples)]
        for name, window in WINDOWS.items():
            values = [*segment(trace["frames"], *window), *inputs]
            if budget is not None:
                values.extend([budget, longest_slow_run(trace["frames"], *window, budget)])
            writer.writerow([path.stem, name, *(round(n, 2) for n in values)])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--budget-ms", type=float, help="Report consecutive gaps above this duration")
    parser.add_argument("traces", type=Path, nargs="+")
    args = parser.parse_args()
    summarize(args.traces, sys.stdout, args.budget_ms)
