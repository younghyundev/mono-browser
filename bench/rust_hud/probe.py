"""Generate the three HUD variants from Mono's embedded JS. For benchmarks only."""
import base64
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
source = (ROOT / 'src/simple_app.cc').read_text()
hud = source.split('case Meter:\n        client_->hud =', 1)[1].split('R"JS(', 1)[1].split(')JS"', 1)[0]
scan = hud[hud.index('const slowCount='):hud.index('const rate=')]
bins = 'const bins=new Uint32Array(10001);'
assert hud.count(bins) == 1 and 'const p95=bin/10;' in scan


def variant(name):
    if name == 'js':
        return hud
    if name not in ('copy', 'shared'):
        raise ValueError(name)
    init = 'const {memory,BINS,scan}=window.monoProbe;const data=new Uint32Array(memory.buffer,BINS.value,10002);'
    if name == 'shared':
        init += 'const bins=data;bins.fill(0);'
        transfer = ''
    else:
        init += bins
        transfer = 'data.set(bins.subarray(0,Math.round(peak*10)+1));'
    return hud.replace(bins, init).replace(scan, transfer + """
              const low=scan(count,Math.round(peak*10)) || '–';
              const p95=data[10001]/10;
    """)


def instantiate(path):
    code = base64.b64encode(Path(path).read_bytes()).decode('ascii')
    return f"""window.monoProbe=new WebAssembly.Instance(new WebAssembly.Module(
        Uint8Array.from(atob('{code}'), c=>c.charCodeAt(0)))).exports;"""


if __name__ == '__main__':
    import sys
    import textwrap
    folder = Path(sys.argv[1])
    folder.mkdir(exist_ok=True)
    (folder / "package.json").write_text('{"type":"module"}')
    (folder / 'scan.js').write_text('export function scan(bins,count,peak){\n' +
        textwrap.dedent('              ' + scan) + '\nreturn [low,p95];\n}\n')
