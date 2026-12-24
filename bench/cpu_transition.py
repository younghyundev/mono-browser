"""Attribute changes in process-tree CPU during local game replays.

Enable the DevTools Performance domain before sampling. Take both snapshots
inside the same page and process tree. Only numeric counters leave the probe.
"""
import argparse
import csv
import json
import math
from pathlib import Path
import subprocess
import sys

import cpu_usage
from compositor_cpu import thread_times
from game_compare import metrics
from pacing import DRIVE, interval_stats

COUNTERS = ("Timestamp", "ThreadTime", "ProcessTime", "ScriptDuration", "TaskDuration",
            "JSHeapUsedSize", "Nodes", "JSEventListeners")


def snapshot(call):
    counters = {m["name"]: m["value"] for m in call("Performance.getMetrics")["metrics"]
                if m["name"] in COUNTERS}
    cpu = cpu_usage.snapshot(call.pid)
    rows = subprocess.check_output(["ps", "-p", ",".join(cpu[1]), "-o", "pid=,rss=,comm="],
                                   text=True).splitlines()
    renderer = {pid: int(rss) for pid, rss, name in (r.split(None, 2) for r in rows)
                if "(Renderer)" in name}
    if not renderer:
        raise ValueError("Missing renderer")
    return cpu, counters, renderer


def difference(before, after, pid):
    start, first, rss = before
    end, last, post = after
    if rss.keys() != post.keys():
        raise ValueError("Renderer set changed")
    groups = cpu_usage.breakdown(start, end, pid)
    elapsed = last["Timestamp"] - first["Timestamp"]
    if not math.isfinite(elapsed) or elapsed <= 0:
        raise ValueError("Invalid performance counter window")

    def rate(key):
        delta = last[key] - first[key]
        if not math.isfinite(delta) or delta < 0:
            raise ValueError("Invalid counter " + key)
        return delta * 100 / elapsed

    return dict(cpu=cpu_usage.percent(start, end), groups=groups,
                thread=rate("ThreadTime"), process=rate("ProcessTime"),
                script=rate("ScriptDuration"), task=rate("TaskDuration"),
                renderer_mib=sum(post.values()) / 1024, heap_mib=last["JSHeapUsedSize"] / 2**20,
                nodes=last["Nodes"], listeners=last["JSEventListeners"])


def summarize(data):
    key_ms = metrics(data, cpu_only=True)[5]
    if data["size"] != [1.25, 1584, 891] or type(data["traced"]) is not bool:
        raise ValueError("Invalid scale or tracing mode")
    hz, low, _, peak, over8, _ = interval_stats(data["frames"], *DRIVE)
    g = data["groups"]
    other = sum(v for k, v in g.items() if k not in ("main", "renderer", "gpu-process"))
    values = dict(cpu=data["cpu"], browser=g["main"], renderer=g["renderer"],
                  gpu=g["gpu-process"], other=other,
                  page_process=data["process"], page_thread=data["thread"],
                  page_script=data["script"], page_tasks=data["task"],
                  renderer_mib=data["renderer_mib"], heap_mib=data["heap_mib"],
                  nodes=data["nodes"], listeners=data["listeners"],
                  hz=hz, low_hz=low, peak_ms=peak, over8=over8, key_ms=key_ms)
    for key in ("main_thread", "compositor", "io_thread", "other_threads"):
        values[key] = data[key]
    if any(type(v) not in (float, int) or not math.isfinite(v) or v < 0 for v in values.values()):
        raise ValueError("Invalid replay counters")
    return dict(traced=int(data["traced"]), **{k: round(v, 3) for k, v in values.items()})


def thread_snapshot(pids):
    """Group renderer counters without storing thread names in the report."""
    groups = {"CrRendererMain": "main_thread", "Compositor": "compositor",
              "Chrome_ChildIOThread": "io_thread"}
    return {(pid, tid): (groups.get(name, "other_threads"), ns)
            for pid, tid, name, ns in thread_times(map(int, pids))}


def thread_rates(before, after, seconds):
    """Approximate CPU per surviving renderer thread group, one core at 100%."""
    if not math.isfinite(seconds) or seconds <= 0:
        raise ValueError("Invalid thread window")
    totals = dict(main_thread=0, compositor=0, io_thread=0, other_threads=0)
    for key in before.keys() & after.keys():
        group, start = before[key]
        current, end = after[key]
        if current == group and end >= start:
            totals[group] += (end - start) / (seconds * 1e7)
    if not totals["main_thread"]:
        raise ValueError("Missing renderer main thread CPU")
    return totals


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", nargs="+", type=Path)
    parser.add_argument("--animation-study", action="store_true",
                        help="label untraced captures named p1.json (paused), r2.json (running), etc.")
    args = parser.parse_args()
    rows = [dict(run=i, **summarize(json.loads(p.read_text()))) for i, p in enumerate(args.runs, 1)]
    if args.animation_study:
        for row, path in zip(rows, args.runs):
            states = {"p": "paused", "r": "running"}
            if row["traced"] or path.stem not in {k + str(row["run"]) for k in states}:
                parser.error("Expected ordered, untraced animation captures")
            row["animations"] = states[path.stem[0]]
    writer = csv.DictWriter(sys.stdout, fieldnames=rows[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
