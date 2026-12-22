"""Sign the exact release assets and publish platform-specific Sparkle feeds."""
import base64
import os
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET

NS = "http://www.andymatuschak.org/xml-namespaces/sparkle"
ET.register_namespace("sparkle", NS)
DOWNLOAD = "https://github.com/younghyundev/mono-browser/releases/download/"
ASSETS = {"macos": "Mono-macOS-arm64.zip", "windows": "Mono-Windows-x64-Setup.exe"}


def make_feed(tag, asset, signature):
    if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", tag):
        raise ValueError("Invalid release tag")
    if len(signature) != 64 or asset.name not in ASSETS.values() or not asset.stat().st_size:
        raise ValueError("Invalid update asset or signature")
    rss = ET.Element("rss", version="2.0")
    channel = ET.SubElement(rss, "channel")
    ET.SubElement(channel, "title").text = "Mono Browser"
    item = ET.SubElement(channel, "item")
    ET.SubElement(item, "title").text = f"Mono Browser {tag}"
    ET.SubElement(item, f"{{{NS}}}version").text = tag[1:]
    ET.SubElement(item, "enclosure", {
        "url": DOWNLOAD + tag + "/" + asset.name,
        "length": str(asset.stat().st_size),
        "type": "application/octet-stream",
        f"{{{NS}}}version": tag[1:],
        f"{{{NS}}}edSignature": base64.b64encode(signature).decode("ascii"),
    })
    return ET.tostring(rss, encoding="utf-8", xml_declaration=True)


def main():
    key = os.environ.pop("MONO_UPDATE_KEY").encode()
    pub = subprocess.check_output(["openssl", "pkey", "-pubout", "-outform", "DER"], input=key)
    expected = Path(__file__).with_name("public.key").read_text().strip()
    if base64.b64encode(pub[-32:]).decode() != expected:
        raise ValueError("Update key does not match the embedded public key")
    for platform, filename in ASSETS.items():
        signature = subprocess.check_output(
            ["openssl", "pkeyutl", "-sign", "-rawin", "-inkey", "/dev/stdin", "-in", filename],
            input=key)
        Path(platform + ".xml").write_bytes(make_feed(os.environ["GITHUB_REF_NAME"],
                                                      Path(filename), signature))


if __name__ == "__main__":
    main()
