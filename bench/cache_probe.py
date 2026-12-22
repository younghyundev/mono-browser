"""Silent macOS HTTP cache probe. Uses only disposable profiles and loopback."""
from contextlib import nullcontext
from pathlib import Path
from http.server import BaseHTTPRequestHandler
import secrets
from threading import Thread
import time
from unittest.mock import patch

import check_render
from run import APPS, LoopbackServer, temporary_profile


def probe(use_path=False):
    prefix = "/" + secrets.token_hex(16) + "/"
    payload = bytes(range(256)) * 4096
    hits = {"asset": 0, "control": 0}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            policy = "no-store"
            if self.path == prefix:
                body = b"<!doctype html><title>Cache probe</title>"
                mime = "text/html"
            elif self.path in (prefix + "asset", prefix + "control"):
                name = self.path[len(prefix):]
                hits[name] += 1
                if name == "asset":
                    policy = "private, max-age=3600"
                body = payload
                mime = "application/octet-stream"
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", policy)
            self.end_headers()
            self.wfile.write(body)

    rows = []
    processes = set()
    with temporary_profile() as profile, LoopbackServer(("127.0.0.1", 0), Handler) as server:
        url = f"http://127.0.0.1:{server.server_port}{prefix}"
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            # Same origin throughout. A third launch uses an empty directory.
            with temporary_profile() as fresh:
                for launch, folder in enumerate((profile, profile, fresh)):
                    switches = (f"--cache-path={folder}",) if use_path else ()
                    with patch.object(check_render, "temporary_profile", lambda: nullcontext(folder)), \
                            check_render.orbit_session("Mono", APPS["Mono"], switches=switches,
                                                       probe_url=url) as call:
                        if call.pid in processes:
                            raise RuntimeError("Expected a new process")
                        processes.add(call.pid)
                        if not any(Path(folder).iterdir()):
                            raise RuntimeError("Temporary profile not initialized")
                        for _ in range(100):
                            state = call("Runtime.evaluate", returnByValue=True,
                                         expression="[location.href, document.readyState]")
                            if state["result"].get("value") == [url, "complete"]:
                                break
                            time.sleep(.05)
                        else:
                            raise RuntimeError("Loopback document not ready")
                        for request in range(3 if launch == 2 else 2):
                            if request == 2:
                                call("Network.enable")
                                call("Network.setCacheDisabled", cacheDisabled=True)
                            before = hits.copy()
                            result = call("Runtime.evaluate", awaitPromise=True, returnByValue=True,
                                          expression="""(async () => {
                              for (const key of ['asset', 'control']) {
                                const response = await fetch(key);
                                const data = new Uint8Array(await response.arrayBuffer());
                                if (!response.ok || data.length !== 1048576 ||
                                    !data.every((x, i) => x === (i & 255))) return false;
                              }
                              return true;
                            })()""")
                            if result["result"].get("value") is not True:
                                reason = "evaluation failed" if "exceptionDetails" in result else "invalid body"
                                raise RuntimeError(f"Launch {launch + 1}, request {request + 1}: {reason}")
                            delta = {k: hits[k] - before[k] for k in hits}
                            if delta["control"] != 1 or delta["asset"] not in (0, 1):
                                raise RuntimeError("Unexpected request counts")
                            if launch != 1 and request == 0 and delta["asset"] != 1:
                                raise RuntimeError("Unexpected hit in empty profile")
                            if request == 2 and delta["asset"] != 1:
                                raise RuntimeError("Cache bypass control failed")
                            rows.append((launch + 1, request + 1, delta))
                            if request == 2:
                                call("Network.setCacheDisabled", cacheDisabled=False)
                                call("Network.disable")
                        time.sleep(1)
        finally:
            server.shutdown()
            worker.join()
    return rows


if __name__ == "__main__":
    for use_path in (False, True):
        print("cache-path" if use_path else "default", probe(use_path))
