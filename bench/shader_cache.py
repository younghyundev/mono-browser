"""Run a paired WebGL shader startup benchmark with disposable profiles."""
from contextlib import nullcontext
import argparse
import csv
import secrets
import math
from pathlib import Path
import sys
import threading
import time

from check_backend import Page
from check_render import orbit_session
from run import APPS, HERE, LoopbackServer, temporary_profile

SCRIPT = (HERE / "shader_cache.js").read_text()
COLUMNS = ["pair", "seed", "cache", "launch", "link_ms", "first_draw_ms", "total_ms", "peak_ms", "gpu_cache_bytes"]


def metrics(result):
    if not isinstance(result, dict) or "ANGLE Metal" not in str(result.get("renderer", "")):
        raise ValueError("Expected ANGLE Metal")
    rows = result.get("rows")
    if not isinstance(rows, list) or len(rows) != 32:
        raise ValueError("Expected 32 shader timings")
    for row in rows:
        if (not isinstance(row, list) or len(row) != 2 or
                any(type(v) not in (float, int) or not math.isfinite(v) or v < 0 for v in row)):
            raise ValueError("Invalid shader timing")
    link, draw = map(sum, zip(*rows))
    if link + draw <= 0:
        raise ValueError("Empty timing interval")
    return [round(v, 3) for v in (link, draw, link + draw, max(map(sum, rows)))]


def cache_bytes(profile):
    return sum(f.stat().st_size for directory in Path(profile).rglob("GPUCache")
               if directory.is_dir() for f in directory.rglob("*") if f.is_file())


def pair(url, index, disabled, base):
    # Keep both launches identical. Other profiles need distinct shader
    # sources because a platform cache may survive profile deletion.
    seed = base + index * 100 + 40 * int(disabled)
    flags = ("--disable-gpu-shader-disk-cache",) if disabled else ()
    rows = []
    with temporary_profile() as profile:
        for launch in ("first", "reopen"):
            with orbit_session("Mono", APPS["Mono"], one_x=True, probe_url=url,
                               switches=flags, profile_factory=lambda: nullcontext(profile)) as call:
                reply = call("Runtime.evaluate", expression=f"{SCRIPT}({seed})",
                             returnByValue=True)
                if "exceptionDetails" in reply:
                    raise RuntimeError("WebGL shader probe failed")
                values = metrics(reply["result"].get("value"))
                rows.append([index, seed, "disable-requested" if disabled else "default", launch, *values])
                time.sleep(2)  # Give Chromium time to flush asynchronous writes.
            rows[-1].append(cache_bytes(profile))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=int, help="reuse a shader set, possibly already cached")
    base = parser.parse_args().base
    if base is None:
        base = secrets.randbelow(9000000) + 100000
    if not 0 <= base <= 10000000:
        parser.error("base must be between 0 and 10000000")
    rows = []
    with LoopbackServer(("127.0.0.1", 0), Page) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}/"
            for index in range(1, 5):
                for disabled in (index % 2 == 0, index % 2 != 0):
                    rows.extend(pair(url, index, disabled, base))
        finally:
            server.shutdown()
            thread.join()
    csv.writer(sys.stdout, lineterminator="\n").writerows([COLUMNS, *rows])


if __name__ == "__main__":
    main()
