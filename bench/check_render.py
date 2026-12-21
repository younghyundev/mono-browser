"""Verify pixels and measure synchronous WebGL batches at a fixed viewport.

Optional macOS diagnostic. Install websocket-client into the build venv first.
The driver uses only its own temporary profiles and loopback DevTools targets.
"""
import argparse
import errno
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
import socket
import statistics
import subprocess
import tempfile
import time
import urllib.request
from urllib.parse import urlsplit

import websocket
from run import APPS, HERE

CHECK = """
(() => {
  const pixel = new Uint8Array(4), rows=[];
  for(const spec of tests){
    configure(spec);
    draw(0,spec[2]);
    const block = new Uint8Array(spec[0]*spec[1]*4);
    gl.readPixels(0,0,spec[0],spec[1],gl.RGBA,gl.UNSIGNED_BYTE,block);
    let lit=0;
    for(let i=0;i<block.length;i+=4) if(block[i]>40)lit++;
    if(lit<1000 || gl.getError()!==gl.NO_ERROR)throw Error('Blank or invalid WebGL frame');
    const batches=[];
    for(let i=0;i<9;i++){
      const begin=performance.now();
      for(let j=0;j<12;j++)draw((i*12+j)/12,spec[2]);
      gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,pixel);
      if(gl.isContextLost()||gl.getError()!==gl.NO_ERROR)throw Error('Invalid batch');
      if(i>1)batches.push((performance.now()-begin)/12);
    }
    rows.push({spec,lit,batches});
  }
  return {size:[innerWidth,innerHeight],renderer,rows};
})()
"""

def check_density(call):
    def evaluate(expression):
        result = call("Runtime.evaluate", expression=expression, returnByValue=True)
        if "exceptionDetails" in result:
            raise RuntimeError(result["exceptionDetails"]["text"])
        return result["result"].get("value")

    scale = evaluate("devicePixelRatio")
    if abs(scale - 0.675) > 1e-5:
        raise RuntimeError(f"Unexpected device pixel ratio {scale}")
    # Exercise the embedded HUD on Orbit, including pointer pass-through.
    source = (HERE.parent / "src/simple_app.cc").read_text()
    evaluate(source.split('R"JS(', 1)[1].split(')JS"', 1)[0])
    for kind in ("rawKeyDown", "keyUp"):
        call("Input.dispatchKeyEvent", type=kind, code="ArrowUp", key="ArrowUp",
             windowsVirtualKeyCode=38, timestamp=time.time())
    time.sleep(1.2)
    ready = evaluate("""(() => {
        const hud = document.getElementById('__mono_frame_meter');
        const rect = hud.getBoundingClientRect();
        if (!['rAF/s', 'Key→rAF', 'DOM', 'Wait'].every(s => hud.textContent.includes(s)) ||
            rect.left < 0 || rect.right > innerWidth ||
            Math.abs(rect.left + rect.width / 2 - document.documentElement.clientWidth / 2) > 1) return false;
        window.addEventListener('click', e => {
            window.testClick = [e.clientX, e.clientY, e.target === hud];
            e.preventDefault();
            e.stopImmediatePropagation();
        }, {capture:true, once:true});
        return true;
    })()""")
    if not ready:
        details = evaluate("""(() => {
            const hud = document.getElementById('__mono_frame_meter');
            return [innerWidth, innerHeight, hud?.textContent, hud?.getBoundingClientRect().toJSON()];
        })()""")
        raise RuntimeError(f"HUD missing or misaligned {details}")
    for kind in ("mousePressed", "mouseReleased"):
        call("Input.dispatchMouseEvent", type=kind, x=530, y=24, button="left", clickCount=1)
    if evaluate("window.testClick") != [530, 24, False]:
        raise RuntimeError("Click coordinates changed or HUD blocked input")


def check_auto(call):
    # A moving canvas keeps Chromium from throttling an idle document.
    call("Page.navigate", url="data:text/html,<title>Density</title><canvas></canvas>")
    for _ in range(50):
        time.sleep(.1)
        if call("Runtime.evaluate", expression="document.title")["result"].get("value") == "Density":
            break
    else:
        raise RuntimeError("Test scene failed to load")
    result = call("Runtime.evaluate", awaitPromise=True, returnByValue=True, expression="""
      new Promise(resolve => {
        const canvas = document.querySelector('canvas');
        const ctx = canvas.getContext('2d'), history = [];
        const start = performance.now(), size = [innerWidth, innerHeight];
        function resize() {
          canvas.width = Math.round(640 * devicePixelRatio);
          canvas.height = Math.round(480 * devicePixelRatio);
        }
        addEventListener('resize', resize);
        resize();
        function draw(t) {
          if (innerWidth !== size[0] || innerHeight !== size[1]) return resolve('layout changed');
          if (canvas.width !== history.at(-1)) history.push(canvas.width);
          ctx.fillStyle = 'rgb(0,0,' + Math.floor(t % 255) + ')';
          ctx.fillRect(0, 0, canvas.width, canvas.height);
          if (t - start < 4000) {
            const end = performance.now() + 26;
            while (performance.now() < end) {}
          }
          if (t - start > 20000 || history.length >= 5) return resolve(history);
          requestAnimationFrame(draw);
        }
        requestAnimationFrame(draw);
      })""")
    sizes = result["result"].get("value")
    if sizes != [640, 544, 432, 544, 640]:
        raise RuntimeError(f"Unexpected canvas widths {sizes}")
    print("Automatic density and canvas resize passed", sizes)


@contextmanager
def temporary_profile():
    profile = tempfile.mkdtemp()
    try:
        yield profile
    finally:
        # A CEF helper can still flush files briefly after the parent exits.
        for attempt in range(6):
            try:
                shutil.rmtree(profile)
                break
            except OSError as exc:
                if exc.errno != errno.ENOTEMPTY or attempt == 5:
                    raise
                time.sleep(.05 * (2 ** attempt))


@contextmanager
def orbit_session(name, exe, *, one_x=False, sync_one_x=False, compact=False,
                  low_dpr=False, auto_dpr=False, switches=(), probe_url=None):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    with temporary_profile() as profile:
        args = [str(exe), "--mute-audio", "--disable-audio-output", "--no-first-run", "--no-default-browser-check",
                "--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding",
                "--disable-background-timer-throttling", f"--remote-debugging-port={port}"]
        if name == "Mono":
            # Only the disposable benchmark profile should use a test keychain.
            if "--use-mock-keychain" not in switches:
                args.append("--use-mock-keychain")
            if probe_url:
                probe = urlsplit(probe_url)
                if (probe.scheme != "http" or not probe.port or
                        probe.netloc != f"127.0.0.1:{probe.port}"):
                    raise ValueError("Expected a local probe")
                args.append("--url=" + probe_url)
            else:
                args.append("--orbit")
            if auto_dpr:
                args.append("--auto-dpr")
            if low_dpr:
                args.append("--low-dpr")
            if compact:
                args.append("--compact")
            if one_x or sync_one_x:
                mode = "sync-1x" if sync_one_x else "uncapped-1x"
                (Path(profile) / "render-mode.txt").write_text(mode + "\n")
        else:
            args.extend(["--user-data-dir=" + profile, "--app=" + (HERE / "orbit.html").as_uri()])
        args.extend(switches)
        proc = subprocess.Popen(args, env=dict(os.environ, MONO_TEST_PROFILE=profile),
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            for _ in range(80):
                time.sleep(.25)
                try:
                    with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list",timeout=2) as r:
                        page = next(t for t in json.load(r) if t["type"] == "page" and
                                    (t["url"] == probe_url if probe_url else t["title"].startswith("Orbit")))
                    break
                except (OSError, StopIteration):
                    continue
            else:
                raise RuntimeError("Benchmark page did not load")
            ws = websocket.create_connection(page["webSocketDebuggerUrl"], timeout=30, suppress_origin=True)
            def call(method, **params):
                ws.send(json.dumps(dict(id=1, method=method, params=params)))
                while True:
                    response = json.loads(ws.recv())
                    if response.get("method") == "Inspector.targetCrashed":
                        raise RuntimeError("Renderer crashed")
                    if response.get("id")==1:
                        if "error" in response:
                            raise RuntimeError(response["error"])
                        return response["result"]
            try:
                yield call
            finally:
                ws.close()
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


def check(name, exe, *, one_x=False, sync_one_x=False, compact=False, low_dpr=False, auto_dpr=False):
    with orbit_session(name, exe, one_x=one_x, sync_one_x=sync_one_x, compact=compact,
                       low_dpr=low_dpr, auto_dpr=auto_dpr) as call:
        if low_dpr:
            check_density(call)
        elif (one_x or sync_one_x) and not auto_dpr:
            scale = call("Runtime.evaluate", expression="devicePixelRatio")["result"]["value"]
            if scale != 1:
                raise RuntimeError(f"Expected 1x before emulation, got {scale}")
        if not compact and not low_dpr and not auto_dpr:
            call("Emulation.setDeviceMetricsOverride",width=960,height=640,deviceScaleFactor=1,mobile=False)
        time.sleep(1)
        result = call("Runtime.evaluate", expression=CHECK, returnByValue=True)
        if auto_dpr:
            check_auto(call)
        if "exceptionDetails" in result:
            raise RuntimeError(result["exceptionDetails"]["text"])
        data = result["result"]["value"]
        expected = [864, 486] if compact else [1280, 717] if low_dpr or auto_dpr else [960, 640]
        if data["size"] != expected:
            raise RuntimeError(f"Unexpected viewport {data['size']}")
        return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--sync-one-x", action="store_true",
                      help="Check saved Sync 1x and Orbit WebGL output on macOS")
    mode.add_argument("--one-x", action="store_true",
                        help="Check saved Uncapped 1x and Orbit WebGL output on macOS")
    parser.add_argument("--compact", action="store_true",
                        help="Check native compact viewport without DevTools emulation")
    density = parser.add_mutually_exclusive_group()
    density.add_argument("--auto-dpr", action="store_true",
                         help="Verify adaptive canvas resizing under load and recovery")
    density.add_argument("--low-dpr", action="store_true",
                        help="Verify reduced pixel density, pointer coordinates and HUD on macOS")
    options = parser.parse_args()
    if any(vars(options).values()):
        data = check("Mono", APPS["Mono"], **vars(options))
        print("Viewport and WebGL passed", data["size"], [r["lit"] for r in data["rows"]])
        raise SystemExit
    folder = HERE / "runs" / ("pixels-" + time.strftime("%Y%m%d-%H%M%S"))
    folder.mkdir(parents=True)
    print(folder, flush=True)
    for i, name in enumerate(("Chrome","Mono","Mono","Chrome")):
        data = check(name,APPS[name])
        (folder/f"{i}-{name}.json").write_text(json.dumps(data))
        print(name, data["size"], [(r["lit"],statistics.median(r["batches"])) for r in data["rows"]],flush=True)
