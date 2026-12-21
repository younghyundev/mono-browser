"""Compare fixed pixel ratios across repeated 288 Hz single-player drives."""
import argparse
import csv
import json
import math
from pathlib import Path
import sys

from endurance import heap_mib, validate_processes
from pacing import DRIVE, interval_stats, release_metrics
from submit import summarize as submission


def counter_rate(samples):
    # Samples bracket the drive, including the screenshot, not just the boost.
    if len(samples) != 2:
        raise ValueError("Expected a pair of Metal counters")
    (start, first), (end, last) = samples
    if (not all(type(t) in (int, float) and math.isfinite(t) for t in (start, end))
            or not 10.32 <= end - start <= 12
            or type(first) is not int or type(last) is not int or not 0 <= first < last):
        raise ValueError("Invalid Metal measurement")
    return (last - first) / (end - start) / 1e6


def summarize(trace):
    if trace["hidden"] is not False:
        raise ValueError("Hidden page")
    ratio, width, height = trace["size"]
    if (type(ratio) not in (float, int) or
            not any(math.isclose(ratio, expected, abs_tol=1e-6) and (width, height) == size
                    for expected, size in [(1, (1264, 711)), (.85, (1072, 603))])):
        raise ValueError("Unexpected canvas dimensions or pixel ratio")
    mem = trace["mem"]
    validate_processes([mem])
    hz, low, p99, peak, over8, over16 = interval_stats(trace["frames"], *DRIVE)
    boost = submission(trace)
    return dict(dpr=ratio, width=width, height=height,
                drive_hz=hz, drive_low_1pct_hz=low, drive_p99_ms=p99,
                drive_peak_ms=peak, over_8_33ms=over8, over_16_67ms=over16,
                keydown_ms=boost["key_to_raf_ms"], keyup_ms=release_metrics(trace)[0],
                boost_wait_peak_ms=boost["wait_peak_ms"], boost_wait_ms=boost["wait_union_ms"],
                boost_submit_peak_ms=boost["submit_peak_ms"], boost_swap_peak_ms=boost["swap_peak_ms"],
                metal_million_ticks_s=counter_rate(trace["metal"]),
                processes=mem["count"], rss_mib=mem["rss"] / 1024,
                renderer_mib=mem["renderer"] / 1024, gpu_mib=mem["gpu"] / 1024,
                js_heap_mib=heap_mib(mem))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", nargs="+", type=Path)
    args = parser.parse_args()
    writer = csv.writer(sys.stdout, lineterminator="\n")
    for i, path in enumerate(args.runs):
        row = summarize(json.loads(path.read_text()))
        if not i:
            writer.writerow(["run", *row])
        writer.writerow([path.stem, *(round(value, 3) for value in row.values())])
