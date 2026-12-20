"""Verify pixels and measure synchronous WebGL batches at a fixed viewport.

Optional macOS diagnostic. Install websocket-client into the build venv first.
The driver uses only its own temporary profiles and loopback DevTools targets.
"""
import json
import os
from pathlib import Path
import socket
import statistics
import subprocess
import tempfile
import time
import urllib.request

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

def check(name, exe):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    with tempfile.TemporaryDirectory() as profile:
        args = [str(exe), "--mute-audio", "--no-first-run", "--no-default-browser-check",
                "--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding",
                "--disable-background-timer-throttling", f"--remote-debugging-port={port}"]
        if name == "Mono":
            args.append("--orbit")
        else:
            args.extend(["--user-data-dir=" + profile, "--app=" + (HERE / "orbit.html").as_uri()])
        proc = subprocess.Popen(args, env=dict(os.environ, MONO_TEST_PROFILE=profile),
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            for _ in range(80):
                time.sleep(.25)
                try:
                    with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list",timeout=2) as r:
                        page = next(t for t in json.load(r) if t["type"]=="page" and t["title"].startswith("Orbit"))
                    break
                except (OSError, StopIteration):
                    continue
            else:
                raise RuntimeError("Orbit did not load")
            ws = websocket.create_connection(page["webSocketDebuggerUrl"], timeout=30, suppress_origin=True)
            def call(method, **params):
                ws.send(json.dumps(dict(id=1, method=method, params=params)))
                while True:
                    response = json.loads(ws.recv())
                    if response.get("id")==1:
                        if "error" in response:
                            raise RuntimeError(response["error"])
                        return response["result"]
            call("Emulation.setDeviceMetricsOverride",width=960,height=640,deviceScaleFactor=1,mobile=False)
            time.sleep(1)
            result = call("Runtime.evaluate", expression=CHECK, returnByValue=True)
            ws.close()
            if "exceptionDetails" in result:
                raise RuntimeError(result["exceptionDetails"]["text"])
            data = result["result"]["value"]
            if data["size"] != [960,640]:
                raise RuntimeError("Viewport did not match")
            return data
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()

if __name__ == "__main__":
    folder = HERE / "runs" / ("pixels-" + time.strftime("%Y%m%d-%H%M%S"))
    folder.mkdir(parents=True)
    print(folder, flush=True)
    for i, name in enumerate(("Chrome","Mono","Mono","Chrome")):
        data = check(name,APPS[name])
        (folder/f"{i}-{name}.json").write_text(json.dumps(data))
        print(name, data["size"], [(r["lit"],statistics.median(r["batches"])) for r in data["rows"]],flush=True)
