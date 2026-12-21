"""Compare unprofiled V8 trials and separate sampler runs without exporting stacks."""
import argparse
from collections import Counter
import csv
import json
import math
from pathlib import Path
import sys

from game_compare import CPU_COLUMNS, metrics

MODES = {"mvdef": "Default", "mvlarge": "64 MiB"}
BUCKETS = ("idle", "program", "gc", "root", "other")
COLUMNS = CPU_COLUMNS + ["heap_limit_mib", "thread_s", "script_s", *BUCKETS]


def sample_counts(profile):
    if not profile.get("samples"):
        raise ValueError("Profile has no samples")
    labels = {"(idle)": "idle", "(program)": "program", "(garbage collector)": "gc", "(root)": "root"}
    categories = {node["id"]: labels.get(node["callFrame"]["functionName"], "other")
                  for node in profile["nodes"]}
    return dict(Counter(categories[i] for i in profile["samples"]))


def summary(run, profiled):
    values = metrics(run, cpu_only=True)
    thread = run["metrics"]["ThreadTime"]
    script = run["metrics"]["ScriptDuration"]
    limit = run["limit"]
    if any(type(x) not in (int, float) or not math.isfinite(x) or x <= 0 for x in (thread, script, limit)):
        raise ValueError("Invalid time or heap limit")
    if profiled:
        counts = run.get("samples")
        if (not isinstance(counts, dict) or not counts.keys() <= set(BUCKETS)
                or any(type(v) is not int or v < 0 for v in counts.values()) or not sum(counts.values())):
            raise ValueError("Missing or invalid sample counts")
        samples = [counts.get(name, 0) for name in BUCKETS]
    else:
        if "samples" in run:
            raise ValueError("Unexpected profiler data in timing run")
        samples = [""] * len(BUCKETS)
    return [*(round(v, 3) for v in values), limit / 2**20, round(thread, 6), round(script, 6), *samples]


def report(folder, stream):
    rows = []
    limits = []
    for prefix, name in MODES.items():
        for suffix in ("1", "2", "Prof"):
            run = json.loads((folder / f"{prefix}{suffix}.json").read_text())
            rows.append([name, suffix, *summary(run, suffix == "Prof")])
            if suffix == "1":
                limits.append(run["limit"])
            elif run["limit"] != limits[-1]:
                raise ValueError("Heap limit changed during a series")
    if limits[0] >= limits[1]:
        raise ValueError("Could not confirm larger heap limit")
    csv.writer(stream, lineterminator="\n").writerows([COLUMNS, *rows])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    report(parser.parse_args().folder, sys.stdout)
