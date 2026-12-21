"""Pair Chromium presentation feedback with renderer submissions in a boost trace."""
import csv
import json
import math
from pathlib import Path
from statistics import median
import sys

from boost import WINDOWS, segment

REPORT = "PipelineReporter"
SUBMIT = "SubmitCompositorFrameToPresentationCompositorFrame"
SWAP = "SwapEndToPresentationCompositorFrame"


def presented(events):
    """Events are from the boost marker's renderer, in trace order, times in us."""
    threads = {tid for name, phase, tid, *_ in events if name == "DrawFrame" and phase == "I"}
    if len(threads) != 1:
        raise ValueError("Expected one renderer drawing thread")
    active = {}
    frames = set()
    for name, phase, tid, key, ts, state in events:
        if tid not in threads or name not in (REPORT, SUBMIT, SWAP):
            continue
        if key is None or type(ts) not in (int, float) or not math.isfinite(ts):
            raise ValueError("Missing local ID or invalid timestamp")
        # A local ID can be recycled once its previous reporter has ended.
        if name == REPORT and phase == "b":
            if key in active:
                raise ValueError("Overlapping reporter lifetimes")
            active[key] = (state, {})
        elif key in active:
            status, stages = active[key]
            if name == REPORT and phase == "e":
                del active[key]
                if status != "STATE_PRESENTED_ALL":
                    continue
                if stages.keys() != {(SUBMIT, "b"), (SUBMIT, "e"), (SWAP, "b"), (SWAP, "e")}:
                    raise ValueError("Incomplete presentation stages")
                start = stages[SUBMIT, "b"]
                swap = stages[SWAP, "b"]
                end = stages[SWAP, "e"]
                if not start <= swap <= end or end != stages[SUBMIT, "e"]:
                    raise ValueError("Inconsistent presentation timing")
                frames.add((start, swap, end))
            elif name in (SUBMIT, SWAP):
                if (name, phase) in stages:
                    raise ValueError("Duplicate stage")
                stages[name, phase] = ts
    return sorted(frames)


def feedback_groups(frames):
    # Use a fixed anchor so a series of 1 us differences cannot chain.
    groups = {}
    anchor = None
    for start, _, end in sorted(frames, key=lambda row: row[2]):
        if anchor is None or end - anchor > 1:
            anchor = end
        groups[anchor] = max(start, groups.get(anchor, start))
    return groups


def summarize(trace):
    if trace["hidden"] is not False:
        raise ValueError("Hidden page")
    lo, hi = WINDOWS["boost"]
    hz, raf_peak = segment(trace["frames"], lo, hi)
    frames = presented(trace["events"])
    groups = feedback_groups(frames)
    times = [end / 1000 for end in groups]
    feedback, peak = segment(times, lo, hi)
    rows = [f for f in frames if lo <= f[2] / 1000 < hi]
    if not rows:
        raise ValueError("No complete presentation records")
    waits = sorted(end - swap for _, swap, end in rows)
    # Group only in-window reports for the latency sample. Cadence above needs both edges.
    newest = feedback_groups(rows)
    return [hz, raf_peak, len(rows), len({r[2] for r in rows}), len(newest), feedback, peak,
            median(swap - start for start, swap, _ in rows) / 1000,
            median(waits) / 1000, waits[math.ceil(.95 * len(waits)) - 1] / 1000,
            median(end - start for start, _, end in rows) / 1000,
            median(end - start for end, start in newest.items()) / 1000]


if __name__ == "__main__":
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["run", "raf_hz", "raf_peak_ms", "reports", "timestamps", "groups", "feedback_hz", "peak_gap_ms",
                     "submit_to_swap_end_ms", "post_swap_ms", "post_swap_p95_ms",
                     "submit_to_feedback_ms", "newest_submit_to_feedback_ms"])
    for path in map(Path, sys.argv[1:]):
        values = summarize(json.loads(path.read_text()))
        writer.writerow([path.stem, *(round(v, 3) for v in values)])
