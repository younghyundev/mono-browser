"""Summarize the median of per-run results; keep raw traces available locally."""
from pathlib import Path
import json
import math
import statistics
import sys

def metrics(times):
    if not times or min(times) <= 0 or not all(map(math.isfinite, times)):
        raise ValueError('invalid frame intervals')
    a = sorted(times)
    n = len(a)
    return [1000/statistics.mean(a),
            1000/statistics.mean(a[-math.ceil(n*.01):]),
            a[math.ceil(n*.95)-1], a[math.ceil(n*.99)-1],
            100*sum(t > 1000/30+.05 for t in a)/n]

def summarize(folder):
    rows = {}
    devices = set()
    for path in sorted(folder.glob('*.json')):
        engine = path.stem.split('-')[-1]
        trace = json.loads(path.read_text())
        devices.add(trace['renderer'])
        if [r['spec'] for r in trace['results']] != [[1280,720,960],[1920,1080,4800]]:
            raise ValueError(f'unexpected workload in {path}')
        for stage in trace['results']:
            samples = stage['raw']
            if not (11999 <= sum(samples) <= 12500):
                raise ValueError(f'interrupted measurement in {path}')
            key = (stage['spec'][1],engine)
            rows.setdefault(key,[]).append(metrics(samples))
    if len(rows)!=4 or any(len(vals)!=3 for vals in rows.values()) or len(devices)!=1:
        raise ValueError('expected three matched runs per browser on one GPU')
    print(next(iter(devices)))
    print('| 해상도 | 앱 | 평균 rAF/s | 1% Low | P95 ms | P99 ms | 33.38ms 초과 |')
    print('|---|---|---:|---:|---:|---:|---:|')
    for (h,app),vals in sorted(rows.items()):
        fields = [f'{statistics.median(series):.2f}' for series in zip(*vals)]
        print(f'| {h}p | {app} | ' + ' | '.join(fields) + '% |')
        print(h,app,'unrounded runs',vals,file=sys.stderr)

if __name__ == '__main__':
    summarize(Path(sys.argv[1]))
