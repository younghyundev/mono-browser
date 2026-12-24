# Testing a smaller V8 young generation

The [64 MiB experiment](v8-balanced.md) reduced the number of minor collections but did not consistently improve the slowest callbacks. We tested the opposite direction to see whether shorter collections would compensate for collecting more often.

## Method

We started the installed macOS Mono Browser with a disposable profile and muted audio. The first process received `--js-flags=--max-semi-space-size=16`. We then restarted the browser with default V8 settings using the same temporary profile. Both processes used precise memory reporting and the same renderer tracing categories. The page's reported JS heap limit checked the configuration. It does not measure the actual size of either semi-space.

Each session ran one warm-up followed by four restarts of the same single-player scene. The viewport was 1280 × 717 with a 1584 × 891 canvas, fixed 1.25x scale, Uncapped 1x and Pace 240 Low Latency. We replayed the same five key presses and sampled process-tree CPU around the replay. One core is 100%. The memory samples are taken immediately after each replay, before the screenshot. Renderer RSS adds both renderer processes and can double-count shared memory.

The [report](v8-small.csv) measures callback gaps overlapping a 10.32-second window. The slowest 1% of positive gaps, rounded up, determine the low rate. We used the input marker to align page timestamps with MinorGC and MajorGC spans on the renderer main thread. Overlapping GC spans count once. The longest gap and the longest GC event need not coincide. Trace overlap alone cannot establish the cause of a pause.

Recalculate the CSV from local traces with `python bench/v8_gc.py --pacing small[1-4].json base[1-4].json`. The input extends the existing GC trace format with visibility, CPU percentage and a size array containing the device scale and canvas dimensions. Raw traces and screenshots remain private.

## Results

Counts and slow-tail overlap totals cover all four measured runs per setting. Other values are medians of the four run summaries.

| Metric | Default | 16 MiB |
| --- | ---: | ---: |
| Reported heap limit (MiB) | 4192 | 4144 |
| Minor collections | 189 | 347 |
| Major collections | 0 | 0 |
| Longest minor collection per run (ms) | 0.89 | 0.80 |
| GC time per run (ms) | 33.65 | 49.82 |
| Callbacks/s | 240.54 | 240.35 |
| 1% low (callbacks/s) | 187.41 | 185.39 |
| Slow-tail intervals with GC | 19/100 | 24/100 |
| Total GC overlap in slow-tail intervals (ms) | 13.47 | 13.70 |
| Key to callback (ms) | 2.2 | 1.9 |
| Renderer RSS (MiB) | 2492 | 3024 |
| Used JS heap (MiB) | 313 | 299 |
| Process tree CPU (%) | 163.2 | 273.3 |

The smaller limit shortened the median peak minor collection slightly but increased cumulative GC time. Neither setting produced a gap over 8.33 ms or a major collection. No run's longest gap overlapped GC. These runs cannot establish that the smaller setting would mitigate the [previous 12.6 ms gap](steady-240.md).

CPU rose above 270% in the last three 16 MiB runs and the last default run. Renderer RSS rose at the same time. Fixed order, different cache states, changes within each session and small variations in game position prevent attributing these differences to the V8 flag. The input timing difference also needs replication. We retained the default and did not add a 16 MiB menu option.
