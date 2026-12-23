"""Compare short-run V8 heap growth in Mono with a synthetic frame clock."""
import argparse
import csv
from pathlib import Path
import sys

from check_render import orbit_session
from run import APPS


PROBE = """
window.runQueue = (() => {
  const location = {protocol: 'https:', origin: 'https://example.test'};
  let next, now = 0;
  const window = {
    requestAnimationFrame(fn) { next = fn; return 1; },
    cancelAnimationFrame() {}, addEventListener() {}, removeEventListener() {}
  };
  const document = {createElement: () => ({style: {}}), documentElement: {appendChild() {}}};
  const performance = {now: () => now}, setTimeout = () => 0;
  SCRIPT(240, true, location.origin, true);
  let hits = 0;
  function callback() {
    hits++;
    if (REPEAT) window.requestAnimationFrame(callback);
  }
  if (REPEAT) {
    for (let j = 0; j < WIDTH; j++) window.requestAnimationFrame(callback);
  }
  return count => {
    hits = 0;
    const start = globalThis.performance.now();
    for (let i = 0; i < count; i++) {
      if (!REPEAT) {
        for (let j = 0; j < WIDTH; j++) window.requestAnimationFrame(callback);
      }
      now += 5;
      next(now);
    }
    if (hits !== count * WIDTH) throw Error('Unexpected callback count');
    return globalThis.performance.now() - start;
  };
})();
runQueue(5000)
"""


def measure(call, header, width, repeat):
    def evaluate(expression):
        response = call("Runtime.evaluate", expression=expression, returnByValue=True)
        if "exceptionDetails" in response:
            raise RuntimeError(response["exceptionDetails"]["text"])
        return response["result"]["value"]

    source = header.read_text().split('R"PACE(')[1].split(')PACE"')[0]
    probe = PROBE.replace("WIDTH", str(width)).replace("REPEAT", str(repeat).lower())
    evaluate(probe.replace("SCRIPT", source))
    call("HeapProfiler.collectGarbage")
    start = call("Runtime.getHeapUsage")["usedSize"]
    elapsed = evaluate("runQueue(2000)")
    growth = call("Runtime.getHeapUsage")["usedSize"] - start
    return round(elapsed, 3), growth


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--exe", type=Path, default=APPS["Mono"])
    args = parser.parse_args()
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["pair", "version", "pattern", "callbacks", "elapsed_ms", "heap_growth_bytes"])
    variants = [("baseline", args.baseline), ("slots", args.candidate)]
    with orbit_session("Mono", args.exe, one_x=True) as call:
        for pair in range(1, 6):
            for width in (1, 4, 8, 16, 64):
                for repeat in (False, True):
                    pattern = "repeat" if repeat else "batch"
                    for version, path in variants if pair % 2 else reversed(variants):
                        writer.writerow([pair, version, pattern, width,
                                         *measure(call, path, width, repeat)])
