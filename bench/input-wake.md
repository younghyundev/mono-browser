# Frame scheduling after discrete input

The [trace analysis](trace-analysis/README.md) found two long waits between a native frame request and its callback. We tested two changes in disposable, muted Mono sessions with Uncapped 1x and Pace 240 Low Latency. Neither change is enabled in the browser.

## Deferring a request during fallback

After repeated stalls, Mono can switch to a timer. When a button event interrupts that timer and less than 1 ms remains, the experimental scheduler uses a zero-delay timeout to request the frame in a later task. This gives the current input task time to finish. A zero-delay timeout can still incur a scheduling delay.

Run `python bench/input_wake.py` on macOS with a local Mono build. Each [Orbit run](input-wake-orbit.csv) has 60 samples for each of four event types. Four pairs used matching input seeds, reversing order on alternate pairs. The table shows medians across four sessions per variant. Frame and CPU columns repeat for each event type within a session.

| Orbit | Current | Deferred |
| --- | ---: | ---: |
| Callbacks/s | 263.74 | 262.93 |
| 1% low (callbacks/s) | 193.03 | 156.61 |
| Key down to callback (ms) | 0.95 | 0.90 |
| First mouse down to callback (ms) | 9.15 | 17.70 |
| First mouse down over 16 ms (runs) | 2/4 | 3/4 |
| Process tree CPU (%) | 71.46 | 67.14 |

The deferred variant had a lower 1% low in every pair. The first click measurement is sensitive to individual outliers. In two subsequent single-player checks neither run entered fallback during input. Those checks cannot measure the effect of changing the fallback and are excluded below.

## Accepting nearby ticks after input

In the next test, for 100 ms after each eligible key or mouse button event, the experimental scheduler accepted a native tick up to 0.5 ms early if at least 75% of the target period had elapsed. Both paths counted eligible ticks. The current scheduler skips them, so it can count multiple opportunities for a single callback.

We used a single visible session, 1280 × 717 viewport, 1584 × 891 canvas and fixed 1.25x scale. Each restart replayed the same five synthetic key presses. We switched the scheduler before each replay and captured the scene after CPU sampling. The runs used current, early, early, current, early, current, current, early order. The [game report](input-wake-game.csv) uses the existing [10.12-second analysis window](game_compare.py). Input timing runs from the synthetic key timestamp to the next callback. CPU covers the process tree during the replay, with one core at 100%. Neither measure describes display latency.

| Single-player run medians | Current | Early |
| --- | ---: | ---: |
| Callbacks/s | 240.24 | 239.97 |
| 1% low (callbacks/s) | 176.51 | 169.72 |
| Longest interval (ms) | 9.0 | 9.3 |
| Key down to callback (ms) | 1.75 | 2.00 |
| Process tree CPU (%) | 155.53 | 157.20 |

The experimental path accepted 159–173 early ticks per run. It had a higher 1% low in two of four pairs, both when it ran first. Neither mode had a gap above 16.67 ms, so this replay cannot establish whether the earlier 19 ms stalls would be prevented. Game state and positions varied slightly. With no consistent gain in either study we kept the current scheduler.

For local reanalysis, run `python bench/input_wake.py --game-report PATH` with private traces named c1.json, d2.json, d3.json, c4.json, d5.json, c6.json, c7.json and d8.json. These use the CPU-only game comparison format plus `size` (device scale, canvas width and height) and `hits` (eligible tick count). Use `input_window(HEADER.read_text(), enabled)` for the instrumented source and reset `window.monoEarlyTicks` to zero before each replay. Only aggregates are published.
