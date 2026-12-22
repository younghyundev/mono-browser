"""Summarize restart gaps and test cooperative pixel processing on local Orbit."""
import csv
from pathlib import Path
import sys
import threading
import time


def summarize(data):
    if data["hidden"] or data["last"] < 4000:
        raise ValueError("Interrupted restart")
    clipped = ((max(0, a), min(4000, b)) for a, b in data["gaps"])
    gaps = [(a, b) for a, b in clipped if b - a >= 50]
    if not gaps:
        raise ValueError("No long gap")
    a, b = max(gaps, key=lambda pair: pair[1] - pair[0])
    spans = sorted((max(a, t), min(b, t + duration))
                   for _, _, _, scripts in data["loaf"]
                   for t, duration, kind, _ in scripts
                   if kind == "resolve-promise" and a < t + duration and t < b)
    cursor = a
    covered = 0
    for left, right in spans:
        covered += max(0, right - max(cursor, left))
        cursor = max(cursor, right)
    if not covered:
        raise ValueError("No matching promise timing")
    return [len(gaps), round(b - a, 2), round(covered, 2),
            round(sum(y - x for x, y in gaps), 2), data["bypass"],
            data["rate"], round(data["cpu"], 2)]


# A page-owned workload. Process identical rows of RGBA data in either mode.
SCENE = """
(() => {
  const size = 1024 * 1024 * 4;
  const input = new Uint8Array(size);
  const output = new Uint8Array(size);
  for (let i = 0; i < size; i++) input[i] = (i * 13 + (i >> 9)) & 255;
  function convert(start, end) {
    for (let i = start; i < end; i += 4) {
      const alpha = input[i + 3];
      output[i] = input[i + 2] * alpha / 255;
      output[i + 1] = input[i + 1] * alpha / 255;
      output[i + 2] = input[i] * alpha / 255;
      output[i + 3] = alpha;
    }
  }
  const next = () => new Promise(resolve => requestAnimationFrame(resolve));
  window.runLoad = async mode => {
    let active = true, hidden = document.hidden, failed = false;
    const frames = [];
    function frame() {
      if (!active) return;
      hidden ||= document.hidden;
      frames.push(performance.now());
      try { draw(performance.now() / 1000, 960); } catch { failed = true; return; }
      requestAnimationFrame(frame);
    }
    try {
      requestAnimationFrame(frame);
      await next();
      await next();
      frames.splice(0, frames.length - 1);
      const start = performance.now();
      let slice = start;
      for (let image = 0; image < 160; image++) {
        input[3] = image * 7;
        for (let row = 0; row < 1024; row += 32) {
          convert(row * 4096, (row + 32) * 4096);
          if (mode !== "single" && (image !== 159 || row !== 992) && performance.now() - slice >= 4) {
            if (mode === "frame") await next();
            else await scheduler.yield();
            slice = performance.now();
          }
        }
      }
      const elapsed = performance.now() - start;
      await next();
      if (failed || frames.length < 2 || hidden || gl.isContextLost() || gl.getError() !== gl.NO_ERROR)
        throw Error("Interrupted scene");
      if (!window.reference) window.reference = output.slice();
      if (!output.every((v, i) => v === window.reference[i])) throw Error("Pixel mismatch");
      return [elapsed, Math.max(...frames.slice(1).map((t,i) => t - frames[i]))];
    } finally { active = false; }
  };
})()
"""


def run():
    from check_backend import Page
    from check_render import orbit_session
    from run import APPS, LoopbackServer

    source = (Path(__file__).resolve().parents[1] / "src/kart_pacing.h").read_text()
    pace = source.split('R"PACE(')[1].split(')PACE"')[0]
    with LoopbackServer(("127.0.0.1", 0), Page) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}/orbit"
            with orbit_session("Mono", APPS["Mono"], pipeline=True, probe_url=url) as call:
                def js(expr):
                    result = call("Runtime.evaluate", expression=expr, returnByValue=True,
                                  awaitPromise=True)
                    if "exceptionDetails" in result:
                        raise RuntimeError("Orbit evaluation failed")
                    return result["result"].get("value")

                deadline = time.monotonic() + 10
                while not js("document.readyState === 'complete' && typeof draw === 'function'"):
                    if time.monotonic() > deadline:
                        raise RuntimeError("Scene timeout")
                    time.sleep(.1)
                js(pace + "(240,true,location.origin,true)")
                js(SCENE)
                writer = csv.writer(sys.stdout, lineterminator="\n")
                writer.writerow(["mode", "elapsed_ms", "peak_ms"])
                time.sleep(1.6)
                modes = ("single", "yield", "frame")
                for run in range(5):
                    for mode in modes if not run or run % 2 else reversed(modes):
                        row = js(f"runLoad('{mode}')")
                        if run:
                            writer.writerow([mode, *(round(x, 2) for x in row)])
                        time.sleep(.25)
        finally:
            server.shutdown()
            thread.join()


if __name__ == "__main__":
    run()
