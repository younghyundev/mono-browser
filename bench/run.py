"""Silent, headed macOS comparison. Only temporary profiles and a loopback origin."""
import json
import os
from pathlib import Path
import secrets
import subprocess
import tempfile
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = Path(__file__).resolve().parent
APPS = {
    "Mono": HERE.parent / "build-mac/tests/cefsimple/Release/Mono Browser.app/Contents/MacOS/Mono Browser",
    "Chrome": Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
}

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path != self.server.token:
            return self.send_error(404)
        print("Loaded scene", flush=True)
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write((HERE / "orbit.html").read_bytes())

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        if self.path != self.server.token or not 0 < length <= 500000:
            return self.send_error(400)
        payload = json.loads(self.rfile.read(length))
        self.send_response(204)
        self.end_headers()
        self.server.result = payload

def run(app):
    with tempfile.TemporaryDirectory() as temp, ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        server.timeout = 0.25
        server.token = "/run/" + secrets.token_urlsafe(24)
        server.result = None
        url = f"http://127.0.0.1:{server.server_port}{server.token}"
        args = [str(APPS[app]), "--mute-audio", "--no-first-run", "--no-default-browser-check"]
        if app == "Mono":
            args += ["--mono-test-url=" + url]
        else:
            args += ["--user-data-dir=" + temp, "--window-size=1280,800", "--app=" + url]
        proc = subprocess.Popen(args, env=dict(os.environ, MONO_TEST_PROFILE=temp),
                                stdout=subprocess.DEVNULL, stderr=None)
        try:
            end = time.monotonic() + 75
            while not server.result and time.monotonic() < end and proc.poll() is None:
                server.handle_request()
            if not server.result or "error" in server.result:
                raise RuntimeError((app, server.result, proc.poll()))
            return server.result
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
            time.sleep(1)

if __name__ == "__main__":
    folder = HERE / "runs" / time.strftime("%Y%m%d-%H%M%S")
    folder.mkdir(parents=True)
    print(folder, flush=True)
    for index, name in enumerate(["Mono", "Chrome", "Chrome", "Mono", "Mono", "Chrome"]):
        print("Starting", name, flush=True)
        result = run(name)
        (folder / f"{index+1}-{name}.json").write_text(json.dumps(result))
        print(result["renderer"], [(r["spec"],len(r["raw"])) for r in result["results"]], flush=True)
