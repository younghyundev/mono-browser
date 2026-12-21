"""Muted Orbit probe for repeated scale changes at a resolution boundary."""
import argparse
from pathlib import Path
import time

from check_render import orbit_session
from run import APPS


def probe(exe):
    with orbit_session("Mono", exe, sync_one_x=True, auto_dpr=True) as call:
        def js(expression):
            result = call("Runtime.evaluate", expression=expression, returnByValue=True)
            if "exceptionDetails" in result:
                raise RuntimeError(result["exceptionDetails"]["text"])
            return result["result"].get("value")

        js("""(() => {
          const start = performance.now(), size = [innerWidth, innerHeight];
          const state = window.probe = {changes: [], slow: 0, peak: 0, done: false, invalid: false};
          let last;
          function tick() {
            const now = performance.now(), ms = now - start;
            const dpr = +devicePixelRatio.toFixed(3);
            if (document.hidden || innerWidth !== size[0] || innerHeight !== size[1])
              state.invalid = true;
            if (dpr !== state.changes.at(-1)?.[1]) {
              canvas.width = Math.round(1280 * dpr);
              canvas.height = Math.round(720 * dpr);
              gl.viewport(0, 0, canvas.width, canvas.height);
              state.changes.push([Math.round(ms), dpr]);
            }
            if (last !== undefined) {
              if (ms < 32000 && now - last > 20) state.slow++;
              state.peak = Math.max(state.peak, Math.round(now - last));
            }
            last = now;
            draw(ms / 1000, 960);
            // Simulate a scene where the highest scale exceeds the frame budget.
            if (ms < 32000 && dpr === 1) {
              const end = performance.now() + 26;
              while (performance.now() < end) {}
            }
            if (ms > 57000 || (ms > 34000 && dpr === 1)) state.done = true;
            else requestAnimationFrame(tick);
          }
          requestAnimationFrame(tick);
        })()""")
        deadline = time.monotonic() + 62
        while time.monotonic() < deadline:
            time.sleep(1)
            data = js("window.probe")
            if data["done"]:
                return data
        raise TimeoutError("Orbit probe did not finish")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=APPS["Mono"])
    parser.add_argument("--baseline", action="store_true")
    args = parser.parse_args()
    data = probe(args.exe)
    print(data)
    scales = [scale for _, scale in data["changes"]]
    if data["invalid"] or scales[:2] != [1, .85] or scales[-1] != 1:
        raise RuntimeError("Expected a visible scene, fixed window and full recovery")
    if len(scales) < 5 or set(scales) != {1, .85}:
        raise RuntimeError("The scene did not exercise repeated 1x recovery")
    if not args.baseline and len(scales) > 7:
        raise RuntimeError("Repeatedly returning to an overloaded scale")
