# Pace 240 LL · v0.4.0

Fixed Low Latency now lets trusted key and mouse button changes advance the next callback to 0.4 ms after the previous callback (formerly 0.75 ms). When repeated missed ticks trigger the timer fallback, it starts the final deadline checks 0.8 ms early (formerly 1.2 ms). Standard, Adaptive and Display targets are unchanged.

## Muted Orbit WebGL 2

Four runs per condition on the same Apple Silicon Mac with the same Mono executable. Each run had one second of warmup and 60 presses and releases per device, 12–27 ms apart. Each round used a shared random seed and reversed order in even rounds. The renderer drew 960 instances. The table gives medians of per-run metrics. CPU is process-tree usage with one core at 100%. The last column sums gaps longer than 1/60 second.

| Mode | Header | Key P95 ms | Mouse P95 ms | 1% Low callbacks/s | Gap P99 ms | CPU % | Long gaps |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Uncapped 1x | v0.3.1 | 0.50 | 0.50 | 170.92 | 5.00 | 36.49 | 3 |
| Uncapped 1x | v0.4.0 | 0.50 | 0.50 | 219.89 | 4.45 | 29.82 | 1 |
| Full Pipeline 1x | v0.3.1 | 0.90 | 0.75 | 232.72 | 4.20 | 287.42 | 0 |
| Full Pipeline 1x | v0.4.0 | 0.45 | 0.60 | 235.13 | 4.20 | 286.34 | 0 |

[Uncapped 1x CSV](pace-040-normal.csv) uses base.h for v0.3.1 and steady.h for the selected timing values. The third candidate first.h entered fallback after a single missed interval and kept the old timer lead. Its 1% Low was 159.43. [Full Pipeline CSV](pace-040-pipeline.csv) compares base.h with the final kart_pacing.h. Each run repeats frame metrics across four event rows. Count them once.

Input timing covers the synthetic event timestamp through the next page animation callback. These short runs exclude physical input and monitor latency, and callback rate can exceed displayed FPS. One 18.8 ms gap remained with the new timer. Results may vary with system load, content and platform.

## 재측정

무음 임시 프로필에서 기존 스케줄러와 새 스케줄러를 비교합니다. 키와 마우스 측정값은 합성 입력 시각부터 다음 페이지 콜백까지 걸린 시간입니다. 각 조건을 4회씩 실행해 회차별 지표의 중앙값을 구했습니다. 일반 모드에서는 긴 콜백 간격이 줄었고 전체 합성 모드에서는 입력 P95가 줄었습니다. 실제 화면 표시 지연이나 게임 전체의 FPS 개선을 의미하지 않습니다.

```sh
mkdir -p bench/runs
git show v0.3.1:src/kart_pacing.h > bench/runs/base.h
python bench/compare_pace.py bench/runs/base.h src/kart_pacing.h
python bench/compare_pace.py --pipeline bench/runs/base.h src/kart_pacing.h
```

These commands repeat the two selected configurations. The original Uncapped run also included the rejected candidate between them.
