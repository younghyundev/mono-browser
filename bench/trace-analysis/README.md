# Find slow callbacks in Chromium traces

Use a Chromium JSON export with a top-level `traceEvents` array. In a controlled benchmark, call `performance.mark("mono.frame")` once at the beginning of each animation callback. Capture user timing and the relevant timeline, GC and graphics categories. Use a single visible scene per file. Ordinary HUD logs and unmarked traces do not contain these markers.

From the repository root, with Rust and Cargo installed, run

```sh
cargo build --release --locked --manifest-path bench/trace-analysis/Cargo.toml
bench/trace-analysis/target/release/mono-trace --jobs 2 --skip 10 first.json second.json > slow.csv
```

The reader streams JSON and keeps only marker times, selected spans and scheduling events. Workers process files in batches in argument order. The default uses up to four available cores. Use 1–32 workers and reduce the count to limit memory. Invalid inputs fail the batch before CSV output. The CSV identifies each input by its position, starting at 1. Keep raw traces private.

## Reading the CSV

- Marker times are sorted and deduplicated. Multiple marker threads are rejected. The optional skip count drops initial distinct markers (default 0). Times start at the first retained marker.
- Each row represents one of the slowest 1% of intervals, rounded up. The run's `low_hz` is the reciprocal of their mean duration in seconds. This measures callbacks, not displayed frames.
- The tool counts complete duration events (X) for MinorGC, MajorGC, FunctionCall and command-buffer WaitForGetOffset on the marker thread. IOSurface scheduling waits can occur on other threads and are counted across the trace.
- Nested spans count once per category. Categories can overlap. The uncovered time excludes the union of all four. Missing instrumentation can produce zeros. Overlap alone cannot establish the cause of a stall.

## Where the callback waited

Capture Chromium timeline and compositor scheduler events alongside the markers. For each gap the analyzer pairs a native RequestAnimationFrame with a FireAnimationFrame enclosing the ending marker. It requires matching process, thread, frame token and callback ID within the gap. Missing or ambiguous matches leave cells blank. The three time slices (before request, request to callback start, callback start to marker) sum to the gap before rounding. They overlap the coverage columns.

The optional deadline columns look for a single matching scheduler sequence in the renderer process. A LATE deadline must already be scheduled when the request arrives, remain in effect until OnBeginImplFrameDeadline, and be followed by BeginFrame on that scheduler thread before the callback fires. The last flag records whether the same cycle logged kFinishedNoUpdates before the request. A zero means no such event was observed. The scheduler and callback have no shared frame ID here, so this is timing evidence only.

## Local measurement

Two existing local WebGL traces totaling 257,912,356 bytes, skipping ten markers each, produced [42 rows](results.csv). The gap times, low rates and span coverage matched an independent Python check using [coverage](../stalls.py).

| Longest gap (ms) | Before request | Request to callback | Callback to marker | Request to scheduled deadline | Deadline handler lateness |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 19.131 | 3.154 | 15.907 | 0.070 | 14.019 | 1.623 |
| 19.776 | 2.722 | 16.972 | 0.082 | 14.509 | 2.069 |

Both gaps coincided with the first mouse press in the [input probe](../full-pipeline.md). In each, the renderer compositor recorded kNoDamage, scheduled a late deadline on a 16.666 ms interval and reported kFinishedNoUpdates before the request. The next BeginFrame followed the deadline handler. The last two columns are parts of the request-to-callback interval. The handler began 0.265 and 0.394 ms before callback execution respectively.

In the other 40 slow intervals the request took 0.051–0.189 ms to reach callback execution. Most time passed before the request (5.621–6.149 ms). None matched the deadline sequence. This sample cannot isolate the effect of a first click or establish that changing pacing will prevent the wait.

Release binary wall time in seconds, including process startup and CSV generation, with repeated reads and no cache flush. Worker counts ran in order 1, 2, 2, 1, 1, 2, 2, 1, 1, 2. All ten outputs were byte-identical.

| Workers | Five measurements (s) | Median (s) |
| --- | --- | ---: |
| 1 | 1.3087, 0.9578, 0.9539, 0.9543, 0.9584 | 0.9578 |
| 2 | 0.5030, 0.5038, 0.5038, 0.5019, 0.5087 | 0.5038 |

This compares offline analysis throughput on the same machine. The browser does not load the tool.
