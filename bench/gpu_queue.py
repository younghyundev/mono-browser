"""Compare double-buffer compositing on muted Orbit in Uncapped 1x with Pace 240 Low Latency."""
import argparse
import csv
from pathlib import Path
import sys
import threading

from latency_trace import WaitTrace, reduce_events
from pace_input import LoopbackServer, Page, measure


def trials(url, exe, pairs, trace):
    header = Path(__file__).resolve().parents[1] / "src/kart_pacing.h"
    for pair in range(1, pairs + 1):
        for double in (pair % 2 == 0, pair % 2 != 0):
            label = "double" if double else "base"
            switches = ("--double-buffer-compositing",) if double else ()
            capture = WaitTrace() if trace else None
            rows = list(measure(url, header, pair, 240, 24 if trace else 60,
                                mode=None, pipeline=False, cpu=not trace, trace=capture,
                                low_latency=True, exe=exe, switches=switches))
            if trace:
                peak, pct = reduce_events(capture.events)
                yield [pair, label, round(peak, 3), round(pct, 3)]
            else:
                for row in rows:
                    row[1] = label
                    yield row


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path)
    parser.add_argument("--pairs", type=int, default=4)
    parser.add_argument("--trace", action="store_true")
    args = parser.parse_args()
    if args.pairs < 1:
        parser.error("Need at least one pair")
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["pair", "mode", "peak_wait_ms", "wait_percent"] if args.trace else
                    "pair mode target event count dispatch_ms wait_ms total_ms p95_ms raf_hz low_hz "
                    "p99_ms peak_ms over8 over16 first_mouse_dom_ms first_mouse_wait_ms "
                    "first_mouse_total_ms cpu_percent".split())
    with LoopbackServer(("127.0.0.1", 0), Page) as server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}/orbit"
            for row in trials(url, args.exe, args.pairs, args.trace):
                writer.writerow(row)
                sys.stdout.flush()
        finally:
            server.shutdown()
            worker.join()
