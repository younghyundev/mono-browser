# Find slow callbacks in Chromium traces

Use a Chromium JSON export with a top-level `traceEvents` array. In a controlled benchmark, call `performance.mark("mono.frame")` once at the beginning of each animation callback. Capture user timing and the relevant timeline, GC and graphics categories. Use a single visible scene per file. Ordinary HUD logs and unmarked traces do not contain these markers.

From the repository root, with Rust and Cargo installed, run

```sh
cargo build --release --locked --manifest-path bench/trace-analysis/Cargo.toml
bench/trace-analysis/target/release/mono-trace --jobs 2 --skip 10 first.json second.json > slow.csv
```

The reader streams JSON and keeps only marker times and selected spans. Workers process files in batches in argument order. The default uses up to four available cores. Use 1–32 workers and reduce the count to limit memory. Invalid inputs fail the batch before CSV output. The CSV identifies each input by its position, starting at 1. Keep raw traces private.

## Reading the CSV

- Marker times are sorted and deduplicated. Multiple marker threads are rejected. The optional skip count drops initial distinct markers (default 0). Times start at the first retained marker.
- Each row represents one of the slowest 1% of intervals, rounded up. The run's `low_hz` is the reciprocal of their mean duration in seconds. This measures callbacks, not displayed frames.
- The tool counts complete duration events (X) for MinorGC, MajorGC, FunctionCall and command-buffer WaitForGetOffset on the marker thread. IOSurface scheduling waits can occur on other threads and are counted across the trace.
- Nested spans count once per category. Categories can overlap. The uncovered time excludes the union of all four. Missing instrumentation can produce zeros. Overlap alone cannot establish the cause of a stall.

## Local measurement

Two existing local WebGL traces totaling 257,912,356 bytes, skipping ten markers each, produced [42 rows](results.csv). The gap times, low rates and span coverage matched an independent Python check using [coverage](../stalls.py). In the two longest gaps per file (19.131 and 19.776 ms respectively), 18.108 and 18.687 ms fell outside the selected categories. More instrumentation is needed to explain these gaps.

Release binary wall time in seconds, including process startup and CSV generation, with repeated reads and no cache flush. Worker counts ran in order 1, 2, 2, 1, 1, 2, 2, 1, 1, 2. All ten outputs were byte-identical.

| Workers | Five measurements (s) | Median (s) |
| --- | --- | ---: |
| 1 | 1.0295, 0.6575, 0.6589, 0.6641, 0.6635 | 0.6635 |
| 2 | 0.3496, 0.3475, 0.3458, 0.3490, 0.3482 | 0.3482 |

This compares offline analysis throughput on the same machine. The browser does not load the tool.
