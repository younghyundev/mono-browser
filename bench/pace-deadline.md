# Checking early callbacks at 240 Hz

We tested whether accepting a native animation callback up to 0.35 ms before the target would reduce long waits in fixed 240 Low Latency. This changes the decision to skip a native tick. The original target time still anchors the next deadline. The 75% minimum interval for early acceptance stays in place. Input handling, timers and adaptive mode are unchanged. Adaptive mode sets input spacing to 0.75 ms, so it cannot trigger the new 0.4 ms spacing branch.

## Why try this

A separate instrumented warm-up logged skipped native ticks and delivered callbacks on the main thread. Of 2,625 consecutive delivery intervals, 2,022 had at least one skipped tick within 0.35 ms of the deadline and at least 3.125 ms after the previous delivery. This included 20 of the 27 longest intervals. The same opportunity appeared in most ordinary intervals too. Taking an earlier callback can move the delay into the next interval.

## Paired test

We used one muted single-player WebGL scene on an Apple M4 Pro in Uncapped 1x, with a 1280 × 717 viewport, 1.25× device scale and a 1584 × 891 canvas. We restarted the scene before every run and replayed the same five key presses. Each run used a fresh scheduler instance in the same browser session. We disabled the previous instance between runs. The warm-up and its tick logging were excluded.

[Run data](pace-deadline.csv) follows the order A B, B A, B A, A B. A uses the scheduler at `3066540`. B uses the same script with this substitution inside `step` in [kart_pacing.h](../src/kart_pacing.h).

```diff
-          !(auto && level >= 2 && deadline - now <= .5 && now - last >= .75 * period)) {
+          !(((auto && level >= 2 && deadline - now <= .5) ||
+             (inputSpacing === fastSpacing && deadline - now <= .35)) &&
+            now - last >= .75 * period)) {
```

[Interval statistics](pacing.py) cover 10.32 seconds per run. The 1% low is 1,000 divided by the mean duration in milliseconds of the slowest 1% of callback intervals, rounding the interval count up. Key timing ends at the next callback. CPU covers the browser process tree with one core at 100%. These measurements cannot establish display FPS or input-to-screen latency.

## Decision

Keep the existing scheduler. The candidate had a lower 1% low in three of four pairs. The two modes had similar callback rates and input timing. Long gaps were rare and clustered in a few runs, so the comparison does not establish their cause.

| Metric | A · current | B · early |
| --- | ---: | ---: |
| Callbacks/s | 240.45 | 240.13 |
| 1% low (callbacks/s) | 190.6 | 176.3 |
| P99 gap (ms) | 5.15 | 5.10 |
| Longest gap (ms) | 12.4 | 13.6 |
| Gaps over 1/120 s | 1 | 3 |
| Gaps over 1/60 s | 0 | 0 |
| Key down to callback (ms) | 1.95 | 1.95 |
| Key release to callback (ms) | 1.45 | 1.55 |
| CPU (%) | 145.6 | 145.9 |

The table uses medians of per-run results except for the longest gap (maximum) and gap counts (totals). CSV columns `over8` and `over16` use the exact 1/120 s and 1/60 s thresholds.
