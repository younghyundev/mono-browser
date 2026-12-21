"""Export renderer snapshots and optional single-player callback measurements."""
import csv
import json
from pathlib import Path
import sys

from pacing import DRIVE, interval_stats, release_metrics


def row(path):
    data = json.loads(path.read_text())
    blink = data["blink_gc/main/heap"]
    sizes = (data["rss"], data["private"], blink["allocated_objects_size"],
             blink["pooled_size"], data["usedSize"], data["backingStorageSize"])
    trace_path = path.with_suffix(".json")
    stats = [""] * 6
    if trace_path.exists():
        trace = json.loads(trace_path.read_text())
        if trace["hidden"] is not False or trace["fallback"] is not None:
            raise ValueError(f"Invalid visibility or scheduler in {path.stem}")
        release_metrics(trace)
        stats = [round(n, 2) for n in interval_stats(trace["frames"], *DRIVE)]
    return [path.stem, round(data["time"], 1), *(round(n / 2**20, 1) for n in sizes),
            data["nodes"], *stats]


if __name__ == "__main__":
    rows = sorted((row(Path(p)) for p in sys.argv[1:]), key=lambda r: r[1])
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["sample", "seconds", "rss_mib", "private_mib", "blink_objects_mib",
                     "blink_pool_mib", "js_used_mib", "backing_mib", "nodes", "callbacks_hz",
                     "low_1pct_hz", "p99_ms", "peak_ms", "over_8_33", "over_16_67"])
    writer.writerows(rows)
