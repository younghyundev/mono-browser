"""Test a one-task delay for urgent input in the 240 Hz fallback, without changing Mono."""
import csv
from pathlib import Path
import sys
import tempfile
import threading

from pace_input import LoopbackServer, Page, measure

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


def benchmark(stream):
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


if __name__ == "__main__":
    benchmark(sys.stdout)
