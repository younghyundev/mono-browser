"""Trace repeated decoding in a silent disposable macOS Mono session."""
import base64
import json
from pathlib import Path
from statistics import median
import time

from check_render import orbit_session
from run import APPS, HERE

FONT = Path("/System/Library/Fonts/Supplemental/Arial.ttf")
JPEG = HERE.parent / "assets" / "apex.jpg"
KINDS = ("bytes", "fresh", "url", "blob", "bitmap")
FONT_EVENT = "DecodeFont"
IMAGE_EVENT = "ImageDecoder::DecodeFrameBufferAtIndex"


def summarize(rows, events):
    report = {}
    for kind in KINDS:
        samples = [r for r in rows if r["kind"] == kind]
        starts = sorted((e["ts"], e["pid"], e["tid"]) for e in events
                        if e["name"] == "begin-" + kind and e["ph"] == "I")
        ends = sorted(e["ts"] for e in events
                      if e["name"] == "end-" + kind and e["ph"] == "I")
        if len(starts) != 7 or len(ends) != 7 or [r["round"] for r in samples] != list(range(7)):
            raise ValueError("Incomplete trial")
        target = FONT_EVENT if kind in ("bytes", "fresh", "url") else IMAGE_EVENT
        counts = []
        main = []
        for i, (start, pid, tid) in enumerate(starts):
            if start > ends[i] or (i and start < ends[i-1]):
                raise ValueError("Invalid mark order")
            matches = [e for e in events if e["name"] == target and e["ph"] == "X"
                       and e["pid"] == pid and start <= e["ts"] < ends[i]]
            counts.append(len(matches))
            main.append(sum(e["tid"] == tid for e in matches))
        report[kind] = dict(first_ms=samples[0]["ms"], first_events=counts[0],
                            warm_ms=median(r["ms"] for r in samples[1:]),
                            warm_sync_ms=median(r["sync"] for r in samples[1:]),
                            warm_events=sum(counts[1:]), warm_main=sum(main[1:]))
    return report


def probe():
    events = []
    complete = False

    def receive(message):
        nonlocal complete
        if message["method"] == "Tracing.dataCollected":
            for event in message["params"]["value"]:
                name = event.get("name", "")
                if name in (FONT_EVENT, IMAGE_EVENT) or name.startswith(("begin-", "end-")):
                    events.append(event)
        elif message["method"] == "Tracing.tracingComplete":
            if message["params"].get("dataLossOccurred"):
                raise RuntimeError("Lost trace data")
            complete = True

    code = (HERE / "native_decode.js").read_text()
    args = ",".join(json.dumps(base64.b64encode(p.read_bytes()).decode("ascii"))
                    for p in (FONT, JPEG))
    with orbit_session("Mono", APPS["Mono"], on_event=receive) as call:
        blank = "about:blank#mono-native-decode"
        call("Page.navigate", url=blank)
        for _ in range(100):
            state = call("Runtime.evaluate", expression="[location.href, document.readyState]",
                         returnByValue=True)
            if state["result"].get("value") == [blank, "complete"]:
                break
            time.sleep(.05)
        else:
            raise RuntimeError("Expected a blank page")
        call("Tracing.start", categories="-*,blink,blink.user_timing", transferMode="ReportEvents")
        result = call("Runtime.evaluate", expression=f"({code})({args})",
                      awaitPromise=True, returnByValue=True)
        call("Tracing.end")
        for _ in range(100):
            if complete:
                break
            time.sleep(.05)
            call("Runtime.evaluate", expression="0")
        if not complete or "exceptionDetails" in result:
            raise RuntimeError("Trace or pixel validation failed")
        data = result["result"]["value"]
    print(data["width"], data["height"])
    print(json.dumps(summarize(data["rows"], events), indent=2))


if __name__ == "__main__":
    probe()
