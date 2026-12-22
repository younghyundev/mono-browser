"""Muted local comparison of fixed 240 low latency and immediate button callbacks."""
import csv
from pathlib import Path
import sys
import threading
import time

from check_backend import Page
from check_render import orbit_session
from input_feedback import measure
from presentation import REPORT, SUBMIT, SWAP
from run import APPS, LoopbackServer

SCENE = """
(() => {
  const times = [];
  let active = true, hidden = document.hidden, count = 0;
  function frame() {
    if (!active) return;
    hidden ||= document.hidden;
    times.push(performance.now());
    draw(performance.now() / 1000 + count, 960);
    requestAnimationFrame(frame);
  }
  function down() {
    const i = count++;
    performance.mark('mono-down' + i);
    requestAnimationFrame(() => performance.mark('mono-tick' + i));
  }
  addEventListener('keydown', down, true);
  requestAnimationFrame(frame);
  window.finishProbe = () => {
    active = false;
    removeEventListener('keydown', down, true);
    return {times, hidden, count, lost:gl.isContextLost() || gl.getError() !== gl.NO_ERROR};
  };
})()
"""


class FeedbackTrace:
    def __init__(self):
        self.events = []
        self.complete = False

    def receive(self, message):
        if message["method"] == "Tracing.dataCollected":
            for e in message["params"]["value"]:
                name = e.get("name", "")
                if name in (REPORT, SUBMIT, SWAP, "DrawFrame", "EventLatency") or name.startswith(("mono-down", "mono-tick")):
                    self.events.append(e)
        elif message["method"] == "Tracing.tracingComplete":
            if message["params"].get("dataLossOccurred"):
                raise RuntimeError("Lost trace events")
            self.complete = True

    def extract(self, data):
        marks = [e for e in self.events if e["ph"] == "I" and e["name"].startswith(("mono-down", "mono-tick"))]
        ref, = [e for e in marks if e["name"] == "mono-down0"]
        if len(marks) != 6 or any(e["pid"] != ref["pid"] for e in marks):
            raise ValueError("Missing or mixed input markers")
        trace = dict(hidden=data["hidden"], events=[], inputs=[],
                     frames=[t - ref["args"]["data"]["startTime"] for t in data["times"]],
                     marks={e["name"]: e["ts"] - ref["ts"] for e in marks})
        for e in self.events:
            if e["pid"] != ref["pid"]:
                continue
            row = [e["ph"], e["tid"], e.get("id2", {}).get("local"), e["ts"] - ref["ts"]]
            if e["name"] == "EventLatency":
                args = e["args"].get("event_latency", {})
                trace["inputs"].append([*row, args.get("event_type"), "display_trace_id" in args])
            elif e["name"] in (REPORT, SUBMIT, SWAP, "DrawFrame"):
                trace["events"].append([e["name"], *row, e["args"].get("frame_reporter", {}).get("state")])
        return trace


def run(url, immediate, *, display_hz=None, cpu=False):
    trace = FeedbackTrace()
    with orbit_session("Mono", APPS["Mono"], one_x=True, probe_url=url, on_event=trace.receive) as call:
        def js(expr):
            r = call("Runtime.evaluate", expression=expr, returnByValue=True)
            if "exceptionDetails" in r:
                raise RuntimeError("Orbit evaluation failed")
            return r["result"].get("value")

        deadline = time.monotonic() + 10
        while not js("document.readyState === 'complete' && typeof draw === 'function'"):
            if time.monotonic() > deadline:
                raise RuntimeError("Missing Orbit")
            time.sleep(.1)
        source = (Path(__file__).resolve().parents[1] / "src/kart_pacing.h").read_text()
        pace = source.split('R"PACE(')[1].split(')PACE"')[0]
        if immediate:
            if pace.count("(fast || nextAuto) ? .75 :") != 1:
                raise ValueError("Unexpected pacing source")
            pace = pace.replace("(fast || nextAuto) ? .75 :", "(fast || nextAuto) ? 0 :")
        if display_hz is not None:
            if immediate or not 60 <= display_hz <= 288:
                raise ValueError("Invalid display configuration")
            js(pace + f"({display_hz},true,location.origin,false,false,true)")
        else:
            js(pace + "(240,true,location.origin,true)")
        js(SCENE)
        time.sleep(1.7)
        if cpu:
            import cpu_usage
            before = cpu_usage.snapshot(call.pid)
            time.sleep(2)
            usage = cpu_usage.percent(before, cpu_usage.snapshot(call.pid))
        call("Tracing.start", categories="-*,cc,benchmark,latencyInfo,blink.user_timing,disabled-by-default-devtools.timeline.frame",
             transferMode="ReportEvents")
        time.sleep(.15)
        for delay in (.1, .15, .25):
            for kind in ("rawKeyDown", "keyUp"):
                call("Input.dispatchKeyEvent", type=kind, key="a", code="KeyA",
                     windowsVirtualKeyCode=65, timestamp=time.time())
                time.sleep(.05)
            time.sleep(delay)
        time.sleep(.1)
        data = js("finishProbe()")
        if data["lost"] or data["count"] != 3:
            raise ValueError("Invalid Orbit scene")
        call("Tracing.end")
        deadline = time.monotonic() + 30
        while not trace.complete:
            if time.monotonic() > deadline:
                raise RuntimeError("Trace timeout")
            time.sleep(.05)
            js("0")
        sample = trace.extract(data)
        if not sample["inputs"]:
            raise RuntimeError("Missing EventLatency records")
        result = measure(sample)
        return (*result, usage) if cpu else result


if __name__ == "__main__":
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["run", "mode", "raf_hz", "feedback_hz", "peak_ms", "press",
                     "key_callback_ms", "key_feedback_ms"])
    with LoopbackServer(("127.0.0.1", 0), Page) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}/orbit"
            for i, mode in enumerate("abbabaab", 1):
                raf, rate, gap, samples = run(url, mode == "b")
                for j, sample in enumerate(samples, 1):
                    writer.writerow([i, mode, round(raf, 3), round(rate, 3), round(gap, 3), j, *sample])
                sys.stdout.flush()
        finally:
            server.shutdown()
            thread.join()
