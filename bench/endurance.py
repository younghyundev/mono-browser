"""Report repeated Kartweb drives, separating active and restart intervals."""
import argparse
import csv
import json
import math
from pathlib import Path
import sys

from boost import WINDOWS, segment
from pacing import metrics, scheduler_metrics


def memory_values(samples):
    """ps supplies KiB, Runtime.getHeapUsage supplies bytes. Return MiB."""
    before, _, after = samples
    result = {}
    for name, sample in zip(("pre", "drive", "post"), samples):
        rss, renderer, gpu = (sample[k] for k in ("rss", "renderer", "gpu"))
        if (not all(isinstance(x, int) and x > 0 for x in (rss, renderer, gpu))
                or renderer + gpu > rss):
            raise ValueError("Invalid or incomplete process sample")
        result[f"{name}_rss_mib"] = rss / 1024
    if len({s["count"] for s in samples}) != 1 or before["count"] < 3:
        raise ValueError("Process count changed during drive")
    result["processes"] = before["count"]
    result["post_renderer_mib"] = after["renderer"] / 1024
    result["post_gpu_mib"] = after["gpu"] / 1024
    for name, sample in (("pre", before), ("post", after)):
        if not isinstance(sample["heap"], int) or sample["heap"] <= 0:
            raise ValueError("Missing JS heap sample")
        result[f"{name}_heap_mib"] = sample["heap"] / 2**20
    return result


def summarize(trace):
    if trace["hidden"] is not False:
        raise ValueError("Document was hidden")
    restart = trace["restart"]
    if len(restart) < 2 or restart[-1] - restart[0] < 12000:
        raise ValueError("Incomplete restart interval")
    _, restart_peak = segment(restart, restart[0], restart[-1])
    long_restarts = [b - restart[0] for a, b in zip(restart, restart[1:]) if b - a > 50]
    start, end = -9700, WINDOWS["boost"][1]
    frames = trace["frames"]
    hz, _ = segment(frames, start, end)
    peak, over8, over16, _ = scheduler_metrics(trace)
    gaps = [(b - a, a - start) for a, b in zip(frames, frames[1:])
            if a < end and b > start and b > a]
    # Report the earliest occurrence when multiple intervals tie.
    peak_at = next(t for gap, t in gaps if gap == peak)
    p99 = sorted(g for g, _ in gaps)[math.ceil(.99 * len(gaps)) - 1]
    _, _, _, boost_peak, _, _, down = metrics(trace)
    return dict(elapsed_s=trace["elapsed"], drive_raf_hz=hz, drive_p99_ms=p99,
                drive_peak_ms=peak, peak_at_s=peak_at / 1000, over_8_33ms=over8,
                over_16_67ms=over16, boost_peak_ms=boost_peak, key_to_raf_ms=down,
                restart_peak_ms=restart_peak, restart_over_50ms=len(long_restarts),
                restart_last_stall_end_ms=long_restarts[-1] if long_restarts else None,
                **memory_values(trace["mem"]))


def report(paths, stream):
    writer = csv.writer(stream, lineterminator="\n")
    last = 0
    for path in paths:
        row = summarize(json.loads(path.read_text()))
        if not math.isfinite(row["elapsed_s"]) or row["elapsed_s"] <= last:
            raise ValueError("Expected chronological traces from one session")
        if not last:
            writer.writerow(["run", *row])
        writer.writerow([path.stem, *(round(x, 3) if x is not None else "" for x in row.values())])
        last = row["elapsed_s"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", nargs="+", type=Path)
    report(parser.parse_args().runs, sys.stdout)
