"""Summarize separate compositor and Metal passes of the Kartweb drive."""
import argparse
import csv
import json
import math
from pathlib import Path
import sys

from boost import WINDOWS, segment
from pacing import metrics, release_metrics, scheduler_metrics


def metal_rate(samples):
    """Sum of Metal queue counter deltas per second, in million ticks/s."""
    if len(samples) < 2:
        raise ValueError("Too few Metal samples")
    start, first = samples[0]
    end, last = samples[-1]
    for t, counter in samples:
        if not math.isfinite(t) or not 0 <= t <= 10.3 or not isinstance(counter, int) or counter < 0:
            raise ValueError("Invalid Metal sample")
    for (t, x), (u, y) in zip(samples, samples[1:]):
        if u <= t or y < x:
            raise ValueError("Non-monotonic Metal sample")
    if end - start < 9 or last == first:
        raise ValueError("Incomplete or inactive Metal counter")
    return (last - first) / (end - start) / 1e6


def summarize(trace):
    straight, boost, _, peak, _, _, down = metrics(trace)
    up = release_metrics(trace)[0]
    _, _, over, timer = scheduler_metrics(trace)
    if ("draw" in trace) == ("metal" in trace):
        raise ValueError("Expected one measurement pass")
    if "draw" in trace:
        draw, _ = segment(trace["draw"], *WINDOWS["straight"])
        draw_boost, draw_peak = segment(trace["draw"], *WINDOWS["boost"])
        extra = [draw, draw_boost, draw_peak, None, None]
    else:
        samples = trace["metal"]
        extra = [None, None, None, len(samples), metal_rate(samples)]
    return [straight, boost, peak, down, up, over, timer, *extra]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", nargs="+", type=Path)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["run", "straight_raf_hz", "boost_raf_hz", "boost_peak_ms",
                     "keydown_ms", "keyup_ms", "drive_over_16_67ms", "timer_active",
                     "straight_draw_hz", "boost_draw_hz", "boost_draw_peak_ms",
                     "metal_samples", "metal_million_ticks_per_s"])
    for path in parser.parse_args().runs:
        row = summarize(json.loads(path.read_text()))
        writer.writerow([path.stem, *("" if v is None else round(v, 3) for v in row)])
