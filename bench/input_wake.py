"""Compare input scheduling strategies without modifying the Mono binary."""
import argparse
import csv
import json
from pathlib import Path
import sys
import tempfile
import threading

from game_compare import metrics

HEADER = Path(__file__).resolve().parents[1] / "src/kart_pacing.h"


def variant(source):
    old = """        clearTimeout(timer);
        schedule();"""
    new = """        clearTimeout(timer);
        if (delayed && inputSpacing === fastSpacing && deadline - performance.now() < 1)
          timer = setTimeout(wake, 0);
        else schedule();"""
    if source.count(old) != 1:
        raise ValueError("Unexpected input scheduler")
    return source.replace(old, new)


def input_window(source, enabled):
    """Count eligible early ticks on both paths. Only the candidate accepts them."""
    edits = [
        ("    function prioritize(event) {",
         "    let urgentUntil = -Infinity;\n    function prioritize(event) {"),
        ("      const earliest = last + inputSpacing;",
         """      if (inputSpacing === fastSpacing) urgentUntil = performance.now() + 100;
      const earliest = last + inputSpacing;"""),
        ("        skipped = true;\n        raf.call(window, step);\n        return;",
         """        const near = now < urgentUntil && deadline - now <= .5 && now - last >= .75 * period;
        if (near) window.monoEarlyTicks++;
        if (!near || %s) {
          skipped = true;
          raf.call(window, step);
          return;
        }""" % ("false" if enabled else "true")),
    ]
    for old, new in edits:
        if source.count(old) != 1:
            raise ValueError("Unexpected scheduler")
        source = source.replace(old, new)
    return source


def benchmark(stream):
    from pace_input import LoopbackServer, Page, measure

    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(["pair", "variant", "event", "total_ms", "p95_ms", "hz", "low_hz",
                     "p99_ms", "peak_ms", "over8", "over16", "first_mouse_ms", "cpu_percent"])
    with tempfile.TemporaryDirectory() as tmp, LoopbackServer(("127.0.0.1", 0), Page) as server:
        candidate = Path(tmp) / "deferred.h"
        candidate.write_text(variant(HEADER.read_text()))
        url = f"http://127.0.0.1:{server.server_port}/orbit"
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            for pair in range(1, 5):
                for header in ([HEADER, candidate] if pair % 2 else [candidate, HEADER]):
                    rows = measure(url, header, pair, 240, 60, pipeline=False,
                                   cpu=True, low_latency=True)
                    for row in rows:
                        writer.writerow([pair, "current" if header == HEADER else "deferred",
                                         row[3], *row[7:15], *row[-2:]])
                    stream.flush()
        finally:
            server.shutdown()
            worker.join()


def game_report(folder, stream):
    """Publish only aggregates from a counterbalanced, fixed-scale run."""
    rows = []
    for order, code in enumerate("cddcdccd", 1):
        data = json.loads((folder / f"{code}{order}.json").read_text())
        if data["size"] != [1.25, 1584, 891]:
            raise ValueError("Unexpected game scale")
        hits = data["hits"]
        if type(hits) is not int or hits < 0:
            raise ValueError("Invalid eligible tick count")
        values = metrics(data, cpu_only=True)[:7]
        rows.append([order, "current" if code == "c" else "early", hits,
                     *(round(value, 3) for value in values)])
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(["order", "variant", "eligible", "hz", "low_hz", "p99_ms", "peak_ms",
                     "over16", "key_ms", "cpu_percent"])
    writer.writerows(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-report", type=Path, help="aggregate eight local game traces")
    args = parser.parse_args()
    if args.game_report:
        game_report(args.game_report, sys.stdout)
    else:
        benchmark(sys.stdout)
