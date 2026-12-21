"""Summarize Pace 240 trials with CDP Performance threadTicks counters."""
import argparse
import csv
import json
import math
from pathlib import Path
import sys

from game_compare import CPU_COLUMNS, metrics

MODES = {"mrend": "Current", "mearly": "0.25 ms", "mwide": "0.50 ms", "monce": "One timer"}
DURATIONS = ("ThreadTime", "TaskDuration", "ScriptDuration", "TaskOtherDuration",
             "LayoutDuration", "RecalcStyleDuration")
COLUMNS = CPU_COLUMNS + ["early_ticks", "layouts"] + [name + "_s" for name in DURATIONS]


def counters(run):
    values = run.get("metrics")
    if not isinstance(values, dict):
        raise ValueError("Missing thread metrics")
    counts = [run.get("skips"), values.get("LayoutCount")]
    if any(type(v) is not int or v < 0 for v in counts):
        raise ValueError("Invalid tick or layout count")
    times = [values.get(name) for name in DURATIONS]
    if any(type(v) not in (int, float) or not math.isfinite(v) or v < 0 for v in times):
        raise ValueError("Invalid thread duration")
    if not times[0] or not times[1]:
        raise ValueError("No thread or task time recorded")
    return counts + [round(v, 6) for v in times]


def report(folder, stream):
    rows = []
    for prefix, name in MODES.items():
        for i in (1, 2):
            run = json.loads((folder / f"{prefix}{i}.json").read_text())
            summary = metrics(run, cpu_only=True)
            rows.append([name, i, *(round(v, 3) for v in summary), *counters(run)])
    csv.writer(stream, lineterminator="\n").writerows([COLUMNS, *rows])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    report(parser.parse_args().folder, sys.stdout)
