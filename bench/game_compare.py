"""Aggregate local, muted single-player runs without publishing page or session data."""
import argparse
import csv
import json
import math
from pathlib import Path
from statistics import median
import sys

from boost import keydowns
from pacing import interval_stats

MODES = {"c": "Chrome", "m": "Uncapped 1x", "p": "Full Pipeline"}
# Times in ms relative to the final key press. Stop before the verification screenshot.
WINDOW = (-9500, 620)
COLUMNS = ["mode", "run", "raf_hz", "raf_low", "raf_p99_ms", "raf_max_ms", "raf_over16",
           "draw_hz", "draw_low", "draw_p99_ms", "draw_max_ms", "draw_over16",
           "key_ms", "cpu_percent"]


def metrics(trace):
    cpu = trace["cpu"]
    if trace["hidden"] is not False or type(cpu) not in (float, int) or not math.isfinite(cpu) or cpu <= 0:
        raise ValueError("Hidden page or invalid CPU measurement")
    result = []
    for name in ("frames", "draw"):
        rate, low, p99, peak, _, slow = interval_stats(trace[name], *WINDOW)
        result.extend([rate, low, p99, peak, slow])
    result.extend([median(total for _, total in keydowns(trace)), cpu])
    return result


def report(folder, stream):
    rows = []
    for code, name in MODES.items():
        for i in range(1, 4):
            trace = json.loads((folder / f"{code}{i}.json").read_text())
            rows.append([name, i, *(round(v, 3) for v in metrics(trace))])
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(COLUMNS)
    writer.writerows(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    report(parser.parse_args().folder, sys.stdout)
