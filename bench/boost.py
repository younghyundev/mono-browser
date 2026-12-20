"""Summarize passive animation-frame timings relative to a boost input."""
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


def summarize(traces, stream):
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(["run", "segment", "raf_hz", "max_interval_ms",
                     "run_dispatch_ms", "run_key_to_raf_ms"])
    for path in traces:
        trace = json.loads(path.read_text())
        samples = trace["latency"]
        if len(samples) != 5 or any(len(x) != 2 or not all(
                math.isfinite(t) and t >= 0 for t in x) for x in samples):
            raise ValueError(f"invalid input timings in {path.name}")
        inputs = [median(column) for column in zip(*samples)]
        for name, window in WINDOWS.items():
            values = [*segment(trace["frames"], *window), *inputs]
            writer.writerow([path.stem, name, *(round(n, 2) for n in values)])


if __name__ == "__main__":
    summarize([Path(arg) for arg in sys.argv[1:]], sys.stdout)
