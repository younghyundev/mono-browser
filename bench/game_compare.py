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


CPU_MODES = {"mbase": "Current", "mnap": "Early timer", "mref": "Refinement",
             "msleep": "Timer only", "mskip": "After early tick"}
CPU_COLUMNS = COLUMNS[:7] + COLUMNS[-2:] + ["main_cpu", "renderer_cpu", "gpu_process_cpu", "other_cpu"]


def metrics(trace, *, cpu_only=False):
    cpu = trace["cpu"]
    if trace["hidden"] is not False or type(cpu) not in (float, int) or not math.isfinite(cpu) or cpu <= 0:
        raise ValueError("Hidden page or invalid CPU measurement")
    result = []
    for name in (("frames",) if cpu_only else ("frames", "draw")):
        rate, low, p99, peak, _, slow = interval_stats(trace[name], *WINDOW)
        result.extend([rate, low, p99, peak, slow])
    result.extend([median(total for _, total in keydowns(trace)), cpu])
    if cpu_only:
        groups = trace.get("groups")
        roles = ("main", "renderer", "gpu-process")
        if not isinstance(groups, dict) or not groups.keys() >= set(roles):
            raise ValueError("Missing CPU process groups")
        if ("draw" in trace or any(type(v) not in (float, int) or not math.isfinite(v) or v < 0
                                   for v in groups.values())
                or not math.isclose(sum(groups.values()), cpu, abs_tol=0.1)):
            raise ValueError("Expected untraced CPU breakdown matching total")
        parts = [groups[key] for key in roles]
        result.extend([*parts, sum(v for k, v in groups.items() if k not in roles)])
    return result


def report(folder, stream, *, cpu_only=False):
    rows = []
    for code, name in (CPU_MODES if cpu_only else MODES).items():
        takes = 2 if cpu_only and code != "mbase" else 3
        for i in range(1, takes + 1):
            trace = json.loads((folder / f"{code}{i}.json").read_text())
            rows.append([name, i, *(round(v, 3) for v in metrics(trace, cpu_only=cpu_only))])
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(CPU_COLUMNS if cpu_only else COLUMNS)
    writer.writerows(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--cpu-only", action="store_true", help="compare untraced pacing trials")
    args = parser.parse_args()
    report(args.folder, sys.stdout, cpu_only=args.cpu_only)
