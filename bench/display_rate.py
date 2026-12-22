"""Muted Orbit CPU and presentation feedback at a selected display target."""
import argparse
import csv
import sys
import threading

from check_backend import Page
from orbit_feedback import run
from run import LoopbackServer


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hz", required=True, type=int)
    args = parser.parse_args()
    if not 60 <= args.hz <= 288:
        parser.error("Expected 60 to 288 Hz")
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["run", "mode", "target", "cpu_pct", "raf_hz", "feedback_hz", "peak_ms",
                     "press", "key_callback_ms", "key_feedback_ms"])
    with LoopbackServer(("127.0.0.1", 0), Page) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}/orbit"
            for i, mode in enumerate("abbabaab", 1):
                hz = args.hz if mode == "b" else None
                raf, rate, peak, samples, cpu = run(url, False, display_hz=hz, cpu=True)
                for j, sample in enumerate(samples, 1):
                    writer.writerow([i, "display" if hz else "low_latency", hz or 240,
                                     *(round(x, 3) for x in (cpu, raf, rate, peak)), j, *sample])
                sys.stdout.flush()
        finally:
            server.shutdown()
            thread.join()
