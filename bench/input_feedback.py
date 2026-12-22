"""Join Chromium key EventLatency spans to renderer presentation feedback."""
import csv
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


if __name__ == "__main__":
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["run", "target", "raf_hz", "feedback_hz", "peak_ms", "press",
                     "key_callback_ms", "key_feedback_ms"])
    for index, arg in enumerate(sys.argv[1:], 1):
        data = json.loads(Path(arg).read_text())
        raf, rate, gap, samples = measure(data)
        for i, sample in enumerate(samples, 1):
            writer.writerow([index, data["rate"], round(raf, 3), round(rate, 3),
                             round(gap, 3), i, *sample])
