"""Join Chromium key EventLatency spans to renderer presentation feedback."""
import argparse
import csv
import math
from statistics import median
import json
from pathlib import Path
import sys

from boost import segment
from presentation import feedback_groups, presented


def key_spans(events):
    active = {}
    spans = []
    for phase, tid, key, ts, kind, linked in events:
        token = tid, key
        if key is None or type(ts) is not int:
            raise ValueError("Invalid EventLatency identity or time")
        if phase == "b":
            if token in active:
                raise ValueError("Overlapping EventLatency IDs")
            active[token] = ts, kind, linked
        elif phase == "e" and token in active:
            start, event, display = active.pop(token)
            if ts < start:
                raise ValueError("Negative EventLatency span")
            if event == "KEY_PRESSED":
                spans.append((start, ts, display))
    return spans


def measure(trace):
    if trace["hidden"] is not False:
        raise ValueError("Hidden page")
    frames = presented(trace["events"])
    latest = {}
    for submit, _, end in frames:
        latest[end] = max(submit, latest.get(end, submit))
    marks = trace["marks"]
    spans = key_spans(trace["inputs"])
    ticks = [t / 1000 for t in feedback_groups(frames)]
    rate, peak = segment(ticks, 0, 700)
    raf, _ = segment(trace["frames"], 0, 700)
    samples = []
    downs = [marks[f"mono-down{i}"] for i in range(3)]
    if downs[0] != 0:
        raise ValueError("Unaligned markers")
    previous = -1
    for i in range(3):
        down, tick = marks[f"mono-down{i}"], marks[f"mono-tick{i}"]
        if not previous < down <= tick < 700000 or down < 0:
            raise ValueError("Key marker outside observation")
        # No nearest-frame substitution. The key must cover its DOM marker
        # and end at an exact renderer feedback timestamp.
        previous = tick
        matches = [(a, b, link) for a, b, link in spans if a <= down <= b]
        if len(matches) != 1:
            samples.append(("", ""))
            continue
        a, b, link = matches[0]
        if sum(a <= marker <= b for marker in downs) != 1:
            samples.append(("", ""))
            continue
        # Feedback can cover several submissions. Require at least one
        # submitted after the callback, without inferring pixel visibility.
        feedback = (b - a) / 1000 if link and b in latest and tick <= latest[b] else ""
        samples.append(((tick - a) / 1000, feedback))
    return raf, rate, peak, samples


def outstanding(frames, start, stop):
    """Mean concurrent presented submissions awaiting feedback, in trace microseconds."""
    if not start < stop or not frames:
        raise ValueError("Missing feedback or invalid window")
    # Each report contributes its own time, including overlap with other reports.
    # Exclude partial/dropped frames upstream, but keep both boundary crossings.
    if min(end for _, _, end in frames) > start or max(a for a, _, _ in frames) < stop:
        raise ValueError("Feedback trace does not bracket measurement")
    area = sum(max(0, min(stop, end) - max(start, submit)) for submit, _, end in frames)
    return area / (stop - start)


def queue_metrics(trace):
    raf, rate, peak, samples = measure(trace)
    frames = presented(trace["events"])
    pending = outstanding(frames, 0, 700000)
    rows = [row for row in frames if 0 <= row[2] < 700000]
    delays = sorted((end - start) / 1000 for start, _, end in rows)
    if not delays:
        raise ValueError("No presentations in window")
    groups = feedback_groups(rows)
    newest = median((end - submit) / 1000 for end, submit in groups.items())
    return [raf, rate, peak, len(rows), len(groups), pending, median(delays),
            delays[math.ceil(.95 * len(delays)) - 1], newest,
            *(v for pair in samples for v in pair)]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queue", action="store_true", help="Summarize overlapping presentation reports")
    parser.add_argument("runs", type=Path, nargs="+")
    args = parser.parse_args()
    writer = csv.writer(sys.stdout, lineterminator="\n")
    if args.queue:
        writer.writerow("run target raf_hz feedback_hz peak_ms reports groups mean_outstanding submit_median_ms "
                        "submit_p95_ms newest_ms key1_ms feedback1_ms key2_ms feedback2_ms key3_ms feedback3_ms".split())
    else:
        writer.writerow(["run", "target", "raf_hz", "feedback_hz", "peak_ms", "press",
                         "key_callback_ms", "key_feedback_ms"])
    for index, path in enumerate(args.runs, 1):
        data = json.loads(path.read_text())
        if args.queue:
            values = queue_metrics(data)
            writer.writerow([index, data["rate"], *(round(v, 3) if v != "" else "" for v in values)])
            continue
        raf, rate, gap, samples = measure(data)
        for i, sample in enumerate(samples, 1):
            writer.writerow([index, data["rate"], round(raf, 3), round(rate, 3),
                             round(gap, 3), i, *sample])
