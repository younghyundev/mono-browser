# Double buffering at 240 Low Latency

We compared Uncapped 1x with the same mode launched with `--double-buffer-compositing`. Both ran Pace 240 Low Latency in the same local Mono build on an Apple M4 Pro with a 120 Hz display. Each launch used a muted temporary profile. The comparison tests the effect of requesting the switch. It cannot verify how many buffers Chromium or the driver actually used.

## Orbit WebGL 2

We ran two separate sets of four pairs on a 1280 × 720 canvas with 960 instances. Each set alternated the launch order by pair and reused the same input seed within each pair. In each run we warmed up for one second and alternated key and mouse presses with releases, waiting 12–27 ms between events.

| Metric | Base | Double |
| --- | ---: | ---: |
| Peak IOSurface scheduling wait (ms) | 1.246 | 1.010 |
| Time covered by scheduling waits (%) | 6.42 | 6.10 |
| Key press to callback (ms) | 0.85 | 0.90 |
| Mouse press to callback (ms) | 0.80 | 0.88 |
| 1% low (callbacks/s) | 206.4 | 206.3 |
| Longest callback gap (ms) | 18.9 | 18.9 |
| Gaps over 1/60 s | 1 | 2 |
| Process tree CPU (%) | 64.1 | 64.9 |

The first two rows come from [GPU traces](gpu-queue-waits.csv) with 24 presses per device. We measured Chromium's `IOSurfaceImageBacking::WaitForCommandsToBeScheduled` spans across threads, clipping to the input window and counting overlapping time only once. Peak wait was lower with the switch in all four pairs. This measures command scheduling, not GPU execution time.

The remaining rows use [untraced trials](gpu-queue-input.csv) with 60 presses per device. Values are medians of four run statistics, except the longest gap (maximum) and gap counts (total). The CSV repeats each run's frame and CPU metrics for four event types. Count them once. CPU uses 100% per core.

Run from the repository root on macOS. Omit `--exe` to use the local build output.

```sh
app="/Applications/Mono Browser.app/Contents/MacOS/Mono Browser"
python bench/gpu_queue.py --exe "$app"
python bench/gpu_queue.py --exe "$app" --trace
```

## Single-player WebGL scene

We also measured the installed build with a 1280 × 717 viewport at 1.25× device scale, a 1584 × 891 canvas and default V8 settings. Both sessions used the same 240 Low Latency scheduler. Each session had a separate loading pass before the measured restarts. We verified the scene in each measured run and kept only aggregate timings. Unlike the paired Orbit runs, the game sessions used a fixed order, so cache and load differences may affect the comparison.

[Game results](gpu-queue-game.csv) use a 700 ms window starting at the first of three synthetic key presses. [The analyzer](input_feedback.py) uses the same matching rules as the [earlier input study](input-feedback.md). Use `python bench/input_feedback.py --queue run1.json run2.json` with compatible local traces. The default output still lists individual key presses.

- `reports` counts complete, fully presented Chromium reports with feedback in the window. `groups` combines feedback timestamps within 1 µs of a group's first timestamp.
- `mean_outstanding` counts overlapping intervals between submission and feedback. Each report contributes the time it overlaps the window divided by 700 ms, including both boundary crossings. Only reports with complete presentation data contribute. This does not reveal the hardware queue depth or which frames reached the screen.
- `submit_median_ms` and `submit_p95_ms` use all in-window reports. `newest_ms` uses the latest submission per feedback group and measures to the group's first timestamp.
- `keyN_ms` ends at the next callback. `feedbackN_ms` requires an unambiguous key event linked to an exact feedback timestamp and a submission at or after the callback. Missing matches stay blank.

| Metric | Base (runs 1–3) | Double (runs 4–6) |
| --- | ---: | ---: |
| Page callbacks/s | 242.677 | 242.991 |
| Feedback groups/s | 120 | 120 |
| Longest feedback gap (ms) | 8.334 | 8.334 |
| Mean outstanding reports | 3.619 | 3.546 |
| Submission to feedback (ms) | 14.703 | 14.550 |
| Submission to feedback P95 (ms) | 17.908 | 17.874 |
| Latest submission to feedback (ms) | 12.927 | 12.133 |
| Key to callback, 9 presses per mode (ms) | 1.865 | 2.908 |
| Key to feedback, matched only (ms) | 16.874 | 16.879 |
| Matched presses | 5/9 | 4/9 |

The table gives medians of three run statistics per mode, except the longest gap (maximum), key timings (pooled medians) and match counts (totals). Both initial captures showed loading screens and were excluded. All six measured captures showed the same gameplay scene.

## Decision

Keep the existing launch settings. The shorter peak scheduling waits on Orbit did not translate into a consistent advantage in input timing or callback stability. In the game, the latest submission was closer to feedback with the switch, but key-to-callback time was higher. Half the key presses lacked matching feedback, so we cannot establish a change in end-to-end latency.
