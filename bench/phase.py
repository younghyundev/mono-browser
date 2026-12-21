"""Compare command waits and DrawFrame timing during the Kartweb boost."""
import argparse
import csv
import json
import math
from pathlib import Path
from statistics import median, pstdev
import sys

from boost import WINDOWS, segment
from gpu_wait import wait_metrics


def metrics(trace):
    start, end = WINDOWS["boost"]
    draw = trace["draw"]
    hz, peak = segment(draw, start, end)
    gaps = [b - a for a, b in zip(draw, draw[1:]) if start <= a and b <= end]
    if len(gaps) < 2 or min(gaps) <= 0:
        raise ValueError("Expected distinct DrawFrame timestamps from one thread")
    errors = sorted(abs(g - 1000 / 240) for g in gaps)
    wait, union, _ = wait_metrics(trace["events"], start, end)
    straight, _ = segment(trace["frames"], *WINDOWS["straight"])
    keys = trace["latency"]
    if len(keys) != 5 or any(not math.isfinite(t) or not 0 <= arrival <= t
                             for arrival, t in keys):
        raise ValueError("Expected five valid key presses")
    return [straight, hz, pstdev(gaps), errors[math.ceil(.95 * len(gaps)) - 1],
            peak, wait, union, median(pair[1] for pair in keys)]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", nargs="+", type=Path)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["run", "straight_raf_hz", "boost_draw_hz", "draw_sd_ms",
                     "draw_p95_abs_error_ms", "draw_peak_ms", "wait_peak_ms",
                     "wait_union_ms", "key_to_raf_ms"])
    for path in parser.parse_args().runs:
        writer.writerow([path.stem, *(round(x, 3) for x in metrics(json.loads(path.read_text())))])
