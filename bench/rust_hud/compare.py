"""Time the existing HUD under a synthetic clock in a muted Mono renderer."""
import argparse
import csv
from pathlib import Path
import sys
import threading

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from check_backend import Page
from check_render import orbit_session
from run import APPS, LoopbackServer
from probe import instantiate, variant


def sample_text(name):
    """Check actual text, including resets and reuse of a dirty WASM instance."""
    return f"""(()=>{{
      const probe=window.monoProbe;
      new Uint32Array(probe.memory.buffer,probe.BINS.value,10002).fill(999);
      let tick, now=0;
      const texts=[];
      const element={{dataset:{{}},style:{{}},isConnected:true,
        set textContent(text){{texts.push(text);}}}};
      const document={{querySelector:()=>null,createElement:()=>element,
        addEventListener(){{}},documentElement:{{append(){{}}}}}};
      const addEventListener=()=>{{}},requestAnimationFrame=fn=>{{tick=fn;}};
      {variant(name)}(true);
      tick(now);
      for(const step of [4.17, 16.67, 1001, 3.47, 1000, 5.05]) {{
        const length=step>900 ? 1 : 640;
        for(let i=0;i<length;i++)tick(now+=step);
      }}
      return texts;
    }})()"""


def runner(name, only_scan):
    script = variant(name)
    if only_scan:
        # Keep the original bin allocation, transfer, scan and output rounding.
        init = script.split('document.addEventListener(\'fullscreenchange\',move);')[1].split('let previous')[0]
        body = script.split('if(t-start>=1000 && count){')[1].split('const rate=')[0]
        return f"""(()=>{{
          {init}
          return (iterations, spike)=>{{
            bins.fill(0);
            bins[41]=99; bins[42]=140; bins[spike]++;
            let checksum=0;
            const start=performance.now();
            for(let i=0;i<iterations;i++){{
              const shift=i&1;
              bins[41]=99-shift;
              const count=240-shift, peak=spike/10;
              {body}
              checksum+=low+p95;
            }}
            return [performance.now()-start,checksum];
          }};
        }})()"""
    # Give all variants the same lightweight DOM stub. No rendering or real timers.
    return f"""(()=>{{
      let tick, checksum=0, now=0;
      const element={{dataset:{{}},style:{{}},isConnected:true,
        set textContent(text){{checksum+=text.length;}}}};
      const document={{querySelector:()=>null, createElement:()=>element,
        addEventListener(){{}},documentElement:{{append(){{}}}}}};
      const addEventListener=()=>{{}}, requestAnimationFrame=fn=>{{tick=fn;}};
      {script}(true);
      tick(now);
      return (iterations, spike)=>{{
        checksum=0;
        const start=performance.now();
        for(let i=0;i<iterations;i++){{
          for(let j=0;j<239;j++)tick(now+=4.17);
          tick(now+=spike/10);
        }}
        return [performance.now()-start,checksum];
      }};
    }})()"""


def compare(call, wasm):
    def js(expr):
        result = call("Runtime.evaluate", expression=expr, returnByValue=True)
        if "exceptionDetails" in result:
            raise RuntimeError(result["exceptionDetails"]["exception"]["description"])
        return result["result"].get("value")

    js(instantiate(wasm) + 'true')
    names = ['js', 'copy', 'shared']
    reference = js(sample_text('js'))
    if not reference or any(js(sample_text(name)) != reference for name in names[1:]):
        raise ValueError('Different HUD text on synthetic clock')
    for scope, spike, count in [('scan', 55, 500000), ('scan', 500, 50000),
                                ('window', 55, 12000), ('window', 500, 12000)]:
        for name in names:
            js(f'window.{name}Runner={runner(name, scope == "scan")};true')
            js(f'{name}Runner({count // 5},{spike})')
        for round_no in range(9):
            offset = round_no % 3
            checksums = []
            for name in names[offset:] + names[:offset]:
                elapsed, checksum = js(f'{name}Runner({count},{spike})')
                checksums.append(checksum)
                yield [scope, spike / 10, round_no+1, name, count, round(elapsed*1000/count, 6)]
            if len(set(checksums)) != 1 or not checksums[0]:
                raise ValueError(f'Output mismatch: {checksums}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('wasm', type=Path)
    parser.add_argument('--exe', type=Path, default=APPS['Mono'])
    args = parser.parse_args()
    with LoopbackServer(('127.0.0.1', 0), Page) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = f'http://127.0.0.1:{server.server_port}/'
            with orbit_session('Mono', args.exe, probe_url=url) as call:
                rows = list(compare(call, args.wasm))
        finally:
            server.shutdown()
            thread.join()
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(['scope','peak_ms','round','variant','iterations','us_per_iteration'])
    writer.writerows(rows)
