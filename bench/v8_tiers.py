"""Compare V8 compilation modes on a local pixel workload in muted Mono."""
import argparse
import csv
import subprocess
import sys
import tempfile
import threading
import time

from restart_probe import SCENE


def compiler_counts(log, disable):
    records = [line.upper() for line in log if b"JSFunction convert " in line
               and b"completed compiling" in line]
    maglev, turbo = [sum(tier in line for line in records)
                     for tier in (b"(TARGET MAGLEV)", b"(TARGET TURBOFAN_JS)")]
    if not turbo or bool(maglev) == disable:
        raise RuntimeError("Missing or unexpected V8 compiler evidence")
    return [maglev, turbo]


def measure(url, disable, trace):
    from check_render import orbit_session
    from run import APPS

    flags = ["--no-maglev"] if disable else []
    if trace:
        flags.append("--trace-opt")
    switches = ["--js-flags=" + " ".join(flags)] if flags else []
    with tempfile.TemporaryFile() as log:
        with orbit_session("Mono", APPS["Mono"], pipeline=True, probe_url=url,
                           switches=switches, process_log=log if trace else subprocess.DEVNULL) as call:
            def js(expr):
                result = call("Runtime.evaluate", expression=expr, returnByValue=True,
                              awaitPromise=True)
                if "exceptionDetails" in result:
                    raise RuntimeError("Local V8 workload failed")
                return result["result"].get("value")

            deadline = time.monotonic() + 15
            while not js("document.readyState === 'complete' && typeof draw === 'function'"):
                if time.monotonic() >= deadline:
                    raise RuntimeError("Missing Orbit scene")
                time.sleep(.1)
            js(SCENE)
            rows = []
            for _ in range(4 if trace else 10):
                rows.append(js("runLoad('single')"))
                time.sleep(.2)
            if trace:
                # Generate trailing trace output to flush buffered renderer logs.
                js("""(() => {
                  let sum = 0;
                  for (let n = 0; n < 48; n++) {
                    const f = new Function('x', 'return x + ' + n);
                    for (let i = 0; i < 60000; i++) sum += f(i);
                  }
                  return sum;
                })()""")
                time.sleep(.3)
        if not trace:
            return rows
        log.seek(0)
        return compiler_counts(log, disable)


def main():
    from check_backend import Page
    from run import LoopbackServer

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trace", action="store_true", help="Verify compiler activity separately")
    args = parser.parse_args()
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["session", "mode", "maglev_lines", "turbofan_lines"] if args.trace else
                    ["session", "mode", "run", "elapsed_ms", "peak_ms"])
    with LoopbackServer(("127.0.0.1", 0), Page) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}/orbit"
            order = (False, True) if args.trace else (False, True, True, False)
            for session, disable in enumerate(order, 1):
                label = "off" if disable else "default"
                data = measure(url, disable, args.trace)
                if args.trace:
                    writer.writerow([session, label, *data])
                else:
                    for n, row in enumerate(data, 1):
                        writer.writerow([session, label, n, *(round(x, 2) for x in row)])
        finally:
            server.shutdown()
            thread.join()


if __name__ == "__main__":
    main()
