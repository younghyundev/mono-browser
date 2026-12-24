# Slow callback intervals at 240 Low Latency

## Setup

One muted single-player WebGL game on an Apple M4 Pro, 120 Hz display, 1280 × 717 viewport, 1584 × 891 game canvas. Mono ran Uncapped 1x in a disposable profile with default V8 settings. The fixed 1.25x scale matches Balanced. Auto Quality was off to keep the pixel count constant. The harness activated each scheduler in the same page with a separate script key before replaying five synthetic key presses. It disabled each scheduler before the next restart. Results describe this session and game.

Each run uses the same 10.12-second window as [the comparison script](game_compare.py). The slowest 1% of positive callback intervals, rounded up, determine the low rate by dividing 1000 by their mean duration in milliseconds. These callbacks can outnumber displayed frames. Key timing ends at the next callback. CPU covers the process tree during about 10.36 seconds of input, with one core at 100%. GPU-process CPU measures host work and cannot establish GPU utilization.

## Two diagnostic runs

The [first trace](slow-frames.csv) logged internal scheduler timestamps and included V8 tracing. The [repeat](slow-frames-repeat.csv) omitted both extras. Each run contributed 25 intervals. Tracing adds overhead, so the timing comparison below excludes both.

| Longest interval in each run | Callback gap | Main-thread GC overlap | Command buffer wait | IOSurface scheduling wait |
| --- | ---: | ---: | ---: | ---: |
| First | 6.2 ms | 0 ms | 1.132 ms | 0.173 ms |
| Repeat | 12.6 ms | 8.432 ms | 0 ms | 0.118 ms |

A major V8 collection coincided with most of the longest interval in the repeat. Only five of the 50 intervals had more than 0.5 ms of main-thread garbage collection. Two had more than 0.5 ms of command buffer waits. No measured IOSurface scheduling wait overlap exceeded 0.5 ms. These observations do not explain every slow interval.

[The analyzer](slow_frames.py) clips and merges event spans within each category. It counts FunctionCall, MajorGC, MinorGC and CommandBufferProxyImpl::WaitForGetOffset on the renderer main thread, and IOSurfaceImageBacking::WaitForCommandsToBeScheduled across threads. FunctionCall wall time can include waits and GC. Do not sum columns or infer causality from overlap.

To regenerate the interval table, use a local file with a visible page flag (`"hidden": false`) and a `frames` array of millisecond timestamps. Align both inputs to the final key-press marker. See the analyzer docstring for the filtered event format. Missing trace categories will appear as zero overlap, so check trace coverage first.

```sh
python bench/slow_frames.py frames.json events.json
```

## Pacing trials

The [ordered runs](steady-240.csv) used the 240 Low Latency implementation from commit `01cf101` as baseline. The early variant accepted a native tick up to 0.5 ms early after at least 75% of one period. The guarded variant required at least 4 ms since the previous callback. The timer variant waited 1 ms before requesting a native tick when at least 3 ms remained on the visible, non-fallback path.

| Mode | Runs | Callbacks/s | 1% low | Key to callback (ms) | CPU | Worst gap (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Baseline | 5 | 240.35 | 189.97 | 1.90 | 147.7% | 13.1 |
| Early | 2 | 240.17 | 168.74 | 1.85 | 148.6% | 12.6 |
| Guarded | 4 | 240.44 | 189.25 | 2.05 | 144.6% | 13.3 |
| Timer | 2 | 240.15 | 177.86 | 1.80 | 186.9% | 12.8 |

The table reports medians of run metrics except the worst gap. The timer produced one low of 193.8 and one of 161.9. Its GPU process used a median 66.5% of one CPU core compared with 33.7% at baseline. The guarded variant had a slightly lower CPU median, but its low rate and input timing did not improve. No variant justified replacing the scheduler. Baseline lows ranged from 150.9 to 192.0. This small, uneven sample cannot establish stable performance above 190 or a difference from earlier measurements.

## Memory cleanup before restarting

In a [separate four-run check](steady-cleanup.csv), we kept the baseline scheduler and waited one second in the pause menu before restarting. In the middle two runs we requested V8 collection at the start of the pause. The request took 169 and 103 ms round trip. The measured segments began after restarting and exclude those calls.

The two control runs had 1% lows of 187.1 and 193.1 callbacks/s. The two cleanup runs reached 170.3 and 176.1 and still had gaps of 9.4 and 10.0 ms respectively. The input sequence was repeated, but game state and exact positions varied. Two runs per condition cannot isolate a causal effect. These results do not support automatically requesting collection before play.
