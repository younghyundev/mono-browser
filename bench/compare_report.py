"""Summarize a complete pace_input.py --compare CSV as Markdown."""
import csv
from decimal import Decimal
from pathlib import Path
from statistics import median
import sys


MODES = ("Chrome", "Sync", "Uncapped", "Pace")
EVENTS = ("keydown", "keyup", "mousedown", "mouseup")
TIMING = ("raf_hz", "low_hz", "p99_ms", "over16", "peak_ms")


def summarize(rows):
    runs = {}
    counts, targets = set(), set()
    for row in rows:
        mode, event = row["mode"], row["event"]
        run = runs.setdefault((mode, int(row["pair"])), {})
        if event not in EVENTS or event in run:
            raise ValueError("Unexpected or duplicate event")
        counts.add(int(row["count"]))
        if mode == "Pace":
            targets.add(int(row["target"]))
        elif row["target"]:
            raise ValueError("Unexpected Pace target")
        values = tuple(Decimal(row[k]) for k in (*TIMING, "total_ms"))
        if not all(x.is_finite() and x >= 0 for x in values) or min(values[:3]) == 0:
            raise ValueError("Invalid timing")
        if values[3] != int(values[3]) or values[4] < values[2]:
            raise ValueError("Invalid stall count or peak")
        run[event] = values

    if set(runs) != {(mode, i) for mode in MODES for i in range(1, 5)}:
        raise ValueError("Expected four rounds of all four modes")
    if len(counts) != 1 or min(counts) < 1 or len(targets) != 1 or not targets <= {120, 240, 288}:
        raise ValueError("Inconsistent workload")
    for run in runs.values():
        if len(run) != 4 or len({v[:-1] for v in run.values()}) != 1:
            raise ValueError("Missing events or inconsistent frame metrics")

    result = {}
    for mode in MODES:
        samples = [runs[mode, i] for i in range(1, 5)]
        frames = [r["keydown"] for r in samples]
        metrics = [(*r["keydown"][:3], r["keydown"][-1], r["mousedown"][-1]) for r in samples]
        label = f"Pace {next(iter(targets))}" if mode == "Pace" else mode
        result[label] = (*map(median, zip(*metrics)), sum(f[3] for f in frames), max(f[4] for f in frames))
    return result


if __name__ == "__main__":
    with Path(sys.argv[1]).open(newline="") as file:
        result = summarize(csv.DictReader(file))
    print("| Mode | rAF/s | 1% Low | P99 ms | Key down ms | Mouse down ms | >16.67 ms (total) | Max ms |")
    print("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for label, values in result.items():
        *metrics, count, peak = values
        print("|", label, "|", " | ".join(f"{x:.2f}" for x in metrics), "|", count, "|", peak, "|")
