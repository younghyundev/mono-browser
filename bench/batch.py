"""Compare fixed-scene pacing samples and boost drives from a single session."""
import csv
import json
from pathlib import Path
import sys

from pacing import interval_stats, segment_rows


def measure(trace):
    if trace["hidden"] is not False:
        raise ValueError("Page was hidden")
    frames = trace["frames"]
    if "n" not in trace:
        return next(row for row in segment_rows(trace) if row[0] == "drive")
    if trace["n"] != len(frames) or len(frames) < 2:
        raise ValueError("Incomplete frame buffer")
    if not 29900 <= frames[-1] - frames[0] <= 30100:
        raise ValueError("Expected a 30 second sample")
    return ["idle", *interval_stats(frames, frames[0], frames[-1]), *[""] * 4]


if __name__ == "__main__":
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["run", "segment", "raf_hz", "low_1pct_hz", "p99_ms", "peak_ms",
                     "over_8_33ms", "over_16_67ms", "keydown_ms", "keyup_ms",
                     "down_wait_ms", "up_wait_ms"])
    for path in map(Path, sys.argv[1:]):
        values = measure(json.loads(path.read_text()))
        writer.writerow([path.stem, *(round(v, 3) if isinstance(v, float) else v for v in values)])
