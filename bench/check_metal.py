"""Verify ANGLE and Skia Metal paths before comparing rasterization modes on macOS."""
import json
from urllib.parse import urlsplit
from urllib.request import urlopen

import websocket

from check_backend import WEBGL, validate, validate_scene
from check_render import CHECK, orbit_session
from run import APPS


def gpu_info(port):
    with urlopen(f"http://127.0.0.1:{port}/json/version", timeout=5) as response:
        url = json.load(response)["webSocketDebuggerUrl"]
    target = urlsplit(url)
    if (target.scheme != "ws" or target.netloc != f"127.0.0.1:{port}"
            or not target.path.startswith("/devtools/browser/")):
        raise ValueError("Unexpected browser endpoint")
    ws = websocket.create_connection(url, timeout=10, suppress_origin=True)
    try:
        ws.send(json.dumps({"id": 1, "method": "SystemInfo.getInfo"}))
        for _ in range(100):
            message = json.loads(ws.recv())
            if message.get("id") == 1:
                if "error" in message:
                    raise RuntimeError("Cannot read GPU information")
                return message["result"]["gpu"]
        raise RuntimeError("No browser response")
    finally:
        ws.close()


def verify(gpu, pixel, software):
    validate(pixel)
    if not isinstance(gpu, dict):
        raise ValueError("Missing GPU information")
    attrs = gpu.get("auxAttributes")
    status = gpu.get("featureStatus")
    if not isinstance(attrs, dict) or not isinstance(status, dict):
        raise ValueError("Missing GPU attributes or feature status")
    raster = "disabled_software" if software else "enabled"
    if (attrs.get("displayType") != "ANGLE_METAL"
            or attrs.get("skiaBackendType") != "GraphiteDawnMetal"
            or not isinstance(pixel.get("renderer"), str)
            or "ANGLE Metal" not in pixel["renderer"]
            or status.get("gpu_compositing") != "enabled"
            or status.get("webgl") != "enabled"
            or status.get("rasterization") != raster):
        raise ValueError("Unexpected GPU fallback or rasterization mode")
    return {"angle": attrs["displayType"], "skia": attrs["skiaBackendType"],
            "rasterization": raster, "pixel": pixel["pixel"]}


def probe(software):
    switches = ("--disable-gpu-rasterization",) if software else ()
    with orbit_session("Mono", APPS["Mono"], one_x=True, switches=switches) as call:
        def evaluate(expression):
            data = call("Runtime.evaluate", expression=expression, returnByValue=True)
            result = data.get("result")
            if "exceptionDetails" in data or not isinstance(result, dict) or "value" not in result:
                raise RuntimeError("Metal render check failed")
            return result["value"]

        pixel = evaluate(WEBGL)
        verify(gpu_info(call.port), pixel, software)
        scene = validate_scene(evaluate(CHECK), False)
        path = verify(gpu_info(call.port), pixel, software)
        return {**path, "scene": scene["rows"]}


if __name__ == "__main__":
    for software in (False, True):
        print(json.dumps(probe(software)))
