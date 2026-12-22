"""Alternate two or more Pace 240 LL implementations on muted Orbit."""
import argparse
import csv
from pathlib import Path
import sys
import threading

from pace_input import LoopbackServer, Page, measure


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("headers", type=Path, nargs="+")
    parser.add_argument("--pipeline", action="store_true")
    args = parser.parse_args()
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow("pair header target event count dispatch_ms wait_ms total_ms p95_ms raf_hz low_hz p99_ms peak_ms over8 over16 cpu_percent".split())
    with LoopbackServer(("127.0.0.1", 0), Page) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}/orbit"
            for pair in range(1, 5):
                for header in args.headers if pair % 2 else reversed(args.headers):
                    for row in measure(url, header, pair, 240, 60, pipeline=args.pipeline,
                                       cpu=True, low_latency=True):
                        row[1] = header.name
                        # Drop the pipeline probe's three first-mouse fields.
                        writer.writerow([*row[:-4], row[-1]])
                    sys.stdout.flush()
        finally:
            server.shutdown()
            thread.join()


if __name__ == "__main__":
    main()
