"""Report repeated racing sessions, separating active and restart intervals."""
import argparse
import csv
import json
import math
from pathlib import Path
import sys

from boost import WINDOWS, segment
from pacing import DRIVE, interval_stats, metrics, scheduler_metrics


def validate_processes(samples):
    for sample in samples:
        rss, renderer, gpu = (sample[k] for k in ("rss", "renderer", "gpu"))
        if (not all(type(x) is int and x > 0 for x in (rss, renderer, gpu))
                or renderer + gpu > rss):
            raise ValueError("Invalid or incomplete process sample")
        if type(sample["count"]) is not int or sample["count"] < 3:
            raise ValueError("Invalid process count")
    if len({s["count"] for s in samples}) != 1:
        raise ValueError("Process count changed during drive")


def heap_mib(sample):
    if type(sample["heap"]) is not int or sample["heap"] <= 0:
        raise ValueError("Missing JS heap sample")
    return sample["heap"] / 2**20


def memory_values(samples):
    """ps supplies KiB, Runtime.getHeapUsage supplies bytes. Return MiB."""
    before, running, after = samples
    validate_processes(samples)
    return dict(pre_rss_mib=before["rss"] / 1024, drive_rss_mib=running["rss"] / 1024,
                post_rss_mib=after["rss"] / 1024, processes=before["count"],
                post_renderer_mib=after["renderer"] / 1024, post_gpu_mib=after["gpu"] / 1024,
                pre_heap_mib=heap_mib(before), post_heap_mib=heap_mib(after))


def collection_values(trace):
    """Optional paired memory samples at two and three seconds after restart."""
    fields = {"gc", "duration", "prior", "after"}
    if not fields.intersection(trace):
        return {}
    if not fields.issubset(trace):
        raise ValueError("Incomplete collection metadata")
    enabled, duration = trace["gc"], trace["duration"]
    if not isinstance(enabled, bool):
        raise ValueError("Expected a boolean collection flag")
    if enabled:
        if type(duration) not in (float, int) or not math.isfinite(duration) or duration <= 0:
            raise ValueError("Invalid collection duration")
    elif duration is not None:
        raise ValueError("Unexpected collection duration for control")
    prior, after = trace["prior"], trace["after"]
    # A helper can appear transiently during restart. Keep the timing and
    # page heap measurements, but omit incomparable process RSS samples.
    validate_processes([prior])
    validate_processes([after])
    stable = prior["count"] == after["count"] == trace["mem"][0]["count"]
    times = trace["restart"]
    _, peak = segment(times, times[0] + 2000, times[0] + 3000)
    return dict(gc_requested=int(enabled), gc_call_ms=duration,
                restart_2_3s_peak_ms=peak,
                processes_2s=prior["count"], processes_3s=after["count"],
                renderer_2s_mib=prior["renderer"] / 1024 if stable else None,
                renderer_3s_mib=after["renderer"] / 1024 if stable else None,
                renderer_change_mib=((after["renderer"] - prior["renderer"]) / 1024
                                     if stable else None),
                heap_change_mib=heap_mib(after) - heap_mib(prior))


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
                **memory_values(trace["mem"]), **collection_values(trace))


def stability_values(trace):
    """Keep slow callbacks in the active window separate from scene reloads."""
    thermal = trace["thermal"]
    if type(thermal) is not int or thermal not in range(4):
        raise ValueError("Invalid macOS thermal state")
    cpu = trace["cpu"]
    # A process can leave or join between snapshots. Do not substitute zero.
    if cpu is not None and (type(cpu) not in (float, int) or not math.isfinite(cpu) or cpu < 0):
        raise ValueError("Invalid CPU sample")
    low = interval_stats(trace["frames"], *DRIVE)[1]
    return dict(drive_low_hz=low, cpu_percent=cpu, thermal_state=thermal)


def report(paths, stream, *, stability=False):
    writer = csv.writer(stream, lineterminator="\n")
    last = 0
    for path in paths:
        trace = json.loads(path.read_text())
        row = summarize(trace)
        if stability:
            row.update(stability_values(trace))
        if not math.isfinite(row["elapsed_s"]) or row["elapsed_s"] <= last:
            raise ValueError("Expected chronological traces from one session")
        if not last:
            columns = list(row)
            writer.writerow(["run", *columns])
        elif list(row) != columns:
            raise ValueError("Cannot mix collection and ordinary traces")
        writer.writerow([path.stem, *(round(x, 3) if x is not None else "" for x in row.values())])
        last = row["elapsed_s"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", nargs="+", type=Path)
    parser.add_argument("--stability", action="store_true",
                        help="Include 1%% low, process CPU and macOS thermal state")
    args = parser.parse_args()
    report(args.runs, sys.stdout, stability=args.stability)
