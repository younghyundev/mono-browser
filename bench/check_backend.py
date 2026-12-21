"""Isolated GPU path smoke test. The experimental probe is explicitly opt-in."""
import argparse
import json
import math
import threading
from statistics import median
from http.server import BaseHTTPRequestHandler

import websocket
from check_render import CHECK, orbit_session
from run import APPS, HERE, LoopbackServer


class Page(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        if self.path == '/orbit':
            self.wfile.write((HERE / "orbit.html").read_bytes())
            return
        self.wfile.write(b"<!doctype html><title>GPU probe</title>")


WEBGL = """
(() => {
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 64;
  const gl = canvas.getContext('webgl2', {antialias:false, alpha:false});
  if (!gl) throw Error('WebGL 2 unavailable');
  const info = gl.getExtension('WEBGL_debug_renderer_info');
  const renderer = gl.getParameter(info ? info.UNMASKED_RENDERER_WEBGL : gl.RENDERER);
  gl.clearColor(.25,.5,1,1);
  gl.clear(gl.COLOR_BUFFER_BIT);
  const p = new Uint8Array(4);
  gl.readPixels(32,32,1,1,gl.RGBA,gl.UNSIGNED_BYTE,p);
  if (gl.isContextLost() || gl.getError()) throw Error('WebGL readback failed');
  return {renderer, pixel:Array.from(p)};
})()
"""

WEBGPU = """
(async () => {
  if (!navigator.gpu) throw Error('WebGPU unavailable');
  const adapter = await navigator.gpu.requestAdapter();
  if (!adapter) throw Error('No adapter');
  const device = await adapter.requestDevice();
  try {
    device.pushErrorScope('validation');
    const output = device.createTexture({size:[64,64], format:'rgba8unorm',
      usage:GPUTextureUsage.RENDER_ATTACHMENT | GPUTextureUsage.COPY_SRC});
    const buffer = device.createBuffer({size:256, usage:GPUBufferUsage.COPY_DST | GPUBufferUsage.MAP_READ});
    const encoder = device.createCommandEncoder();
    const pass = encoder.beginRenderPass({colorAttachments:[{view:output.createView(),
      loadOp:'clear', clearValue:[.25,.5,1,1], storeOp:'store'}]});
    pass.end();
    encoder.copyTextureToBuffer({texture:output, origin:[32,32]}, {buffer}, [1,1]);
    device.queue.submit([encoder.finish()]);
    const error = await device.popErrorScope();
    if (error) throw Error(error.message);
    await buffer.mapAsync(GPUMapMode.READ);
    const pixel = Array.from(new Uint8Array(buffer.getMappedRange(),0,4));
    buffer.unmap();
    return {renderer:adapter.info.vendor+' '+adapter.info.architecture, pixel};
  } finally {
    device.destroy();
  }
})()
"""


def validate(result):
    if (not isinstance(result, dict) or result.get("pixel") not in
            ([64, 127, 255, 255], [64, 128, 255, 255])):
        raise ValueError(f"Unexpected pixel readback {result}")
    return result


def validate_scene(result, compare):
    if not isinstance(result, dict) or not isinstance(result.get("rows"), list):
        raise ValueError("No scene data")
    if [row.get("spec") for row in result["rows"]] != [[1280, 720, 960], [1920, 1080, 4800]]:
        raise ValueError("Missing or unexpected scene sizes")
    for row in result["rows"]:
        w, h, _ = row["spec"]
        if not 1000 <= row.get("lit", 0) < w*h:
            raise ValueError("Blank or saturated scene")
        if compare and not (0 <= row.get("different", -1) <= w*h*.01 and
                            0 <= row.get("meanError", -1) <= 1):
            raise ValueError("Image differs from WebGL reference")
        batches = row.get("batches", [])
        if len(batches) != 7 or not all(math.isfinite(t) and t > 0 for t in batches):
            raise ValueError("Missing or invalid timings")
        row["median_ms"] = round(median(row.pop("batches")), 4)
    return result


def probe(url, path):
    if path.startswith("orbit-"):
        url += "orbit"
    switches = ("--enable-features=WebGLOnWebGPU",) if path == "bridge" else ()
    with orbit_session("Mono", APPS["Mono"], sync_one_x=True, switches=switches,
                       probe_url=url) as call:
        call("Inspector.enable")
        expression = WEBGPU if path == "webgpu" else WEBGL
        if path == "orbit-webgl2":
            expression = CHECK
        elif path == "orbit-webgpu":
            expression = (HERE / "orbit_webgpu.js").read_text()
        data = call("Runtime.evaluate", expression=expression,
                    awaitPromise=True, returnByValue=True)
        if "exceptionDetails" in data:
            raise RuntimeError(data["result"].get("description", "Evaluation failed")[:200])
        result = data["result"].get("value")
        if path.startswith("orbit-"):
            return validate_scene(result, path == "orbit-webgpu")
        result = validate(result)
        if path == "bridge":
            # Pixel output can also come from a silent fallback.
            result["backend_verified"] = False
            result["note"] = "Pixel passed. Confirm the active backend independently."
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--orbit", action="store_true",
                        help="Check instanced Orbit rendering with both direct APIs")
    parser.add_argument("--bridge", action="store_true",
                        help="Also try WebGLOnWebGPU. May crash the temporary renderer.")
    parser.add_argument("--repeat", type=int, default=1,
                        help="Pairs of fresh Orbit sessions, reversing order on alternate runs")
    args = parser.parse_args()
    if args.repeat < 1 or (args.repeat != 1 and not args.orbit):
        parser.error("--repeat needs --orbit and a positive count")
    failed = False
    with LoopbackServer(("127.0.0.1", 0), Page) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            paths = ["webgl2", "webgpu"]
            if args.orbit:
                pair = ["orbit-webgl2", "orbit-webgpu"]
                for i in range(args.repeat):
                    paths.extend(pair if i % 2 == 0 else reversed(pair))
            if args.bridge:
                paths.append("bridge")
            for path in paths:
                try:
                    result = probe(f"http://127.0.0.1:{server.server_port}/", path)
                    if result.get("backend_verified") is False:
                        failed = True
                except (OSError, RuntimeError, ValueError, websocket.WebSocketException) as exc:
                    result = {"error": str(exc)}
                    failed = True
                print(json.dumps({"path": path, **result}), flush=True)
        finally:
            server.shutdown()
            thread.join()
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
