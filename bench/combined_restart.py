"""Summarize the eight warm restart measurements in combined-restart.csv."""
import csv
import math
from pathlib import Path
from statistics import median


def summarize(rows):
    groups = {"off": [], "on": []}
    order = ("off", "on", "on", "off", "on", "off", "off", "on")
    for index, (row, mode) in enumerate(zip(rows, order, strict=True), start=1):
        if int(row["run"]) != index or row["mode"] != mode:
            raise ValueError("Unexpected restart order")
        counts = tuple(int(row[k]) for k in ("images", "image_hits", "fonts", "font_hits"))
        expected = (232, 232, 2, 2) if mode == "on" else (232, 0, 2, 0)
        if counts != expected or row["glyph_match"] != "yes":
            raise ValueError("Check cache and glyph observations")
        peak = float(row["peak_ms"])
        if not math.isfinite(peak) or peak <= 0:
            raise ValueError("Invalid frame interval")
        groups[mode].append(peak)
    off, on = median(groups["off"]), median(groups["on"])
    return {"off_ms": off, "on_ms": on, "reduction_pct": 100 * (off - on) / off,
            "below_100": sum(x < 100 for x in groups["on"])}


if __name__ == "__main__":
    with Path(__file__).with_name("combined-restart.csv").open(newline="") as stream:
        print(summarize(csv.DictReader(stream)))
