"""Measure renderer submission and GPU swap cadence without pairing unrelated frames."""
import argparse
import csv
import json
from pathlib import Path
import sys

from boost import WINDOWS, segment
from phase import metrics


def single_thread(series):
    if len(series) != 1:
        raise ValueError("Expected a single trace thread")
    return next(iter(series))


def summarize(trace):
    thread = single_thread(trace["draw"])
    draw = trace["draw"][thread]
    if thread not in trace["submit"]:
        raise ValueError("Missing submission markers on the drawing thread")
    # Chromium may emit two stage starts with the same timestamp. Count
    # distinct instants, preserving order so segment can detect clock errors.
    raw = trace["submit"][thread]
    submit = [t for i, t in enumerate(raw) if i == 0 or t != raw[i - 1]]
    swap = trace["swap"][single_thread(trace["swap"])]
    start, end = WINDOWS["boost"]
    _, raf_peak = segment(trace["frames"], start, end)
    submit_hz, submit_peak = segment(submit, start, end)
    peak_start = next(a for a, b in zip(submit, submit[1:])
                      if a < end and b > start and b - a == submit_peak)
    swap_hz, swap_peak = segment(swap, start, end)
    straight, draw_hz, _, _, draw_peak, wait, total, key = metrics(dict(trace, draw=draw))
    return dict(flush_calls=trace["count"], straight_hz=straight, raf_peak_ms=raf_peak,
                draw_hz=draw_hz,
                draw_peak_ms=draw_peak, submit_hz=submit_hz, submit_peak_ms=submit_peak,
                submit_peak_start_ms=peak_start, swap_hz=swap_hz, swap_peak_ms=swap_peak, wait_peak_ms=wait,
                wait_union_ms=total, key_to_raf_ms=key)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", nargs="+", type=Path)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    for i, path in enumerate(parser.parse_args().runs):
        row = summarize(json.loads(path.read_text()))
        if not i:
            writer.writerow(["run", *row])
        writer.writerow([path.stem, *(round(x, 3) for x in row.values())])
