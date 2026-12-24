# V8 memory and frame pacing

## Game measurements

We used one muted single-player WebGL game on an Apple M4 Pro and a 120 Hz display. Mono used Uncapped 1x with the Balanced preset, a 1280 × 717 viewport, a 1584 × 891 canvas and 240 Low Latency. The first process used V8 defaults. The second used `--max-semi-space-size=64`. Both used the same disposable profile and started with a warm-up. Each run restarted the same scene, replayed five key presses and captured a 10.32-second interval. No explicit garbage collection was requested during the game.

[Per-run results](v8-balanced.csv) use [renderer-main GC spans](v8_gc.py) and the [slowest 1% of callback intervals](pacing.py). All rows below use medians except GC counts, which sum four runs. Renderer RSS sums the two renderer processes after each run and can double-count shared pages. The JS heap limit is a ceiling, not an allocation.

| Setting | Minor GC | Major GC | GC time | 1% low (callbacks/s) | Renderer RSS | Used JS heap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Default | 174 | 1 | 36.43 ms | 179.8 | 2858 MiB | 300 MiB |
| 64 MiB | 86 | 4 | 32.07 ms | 164.2 | 2652 MiB | 287 MiB |

Fewer small collections did not guarantee smoother delivery. Unlike the [previous 1x experiment](kart-v8.md), the 64 MiB session had lower median renderer RSS. The fixed run order, resource cache and short sessions limit the comparison. Keep the default unless repeat measurements on your game support changing it. These samples do not establish a long-session memory trend.

## Reusable callback slots

Mono keeps up to eight pending callbacks in reusable slots and clears each reference on delivery or cancellation. Larger batches use a Map for overflow. Neither the pacing deadlines nor the V8 heap flags change. The last four game samples compare the two queue implementations in the same 64 MiB session, in baseline, slots, slots, baseline order. We loaded the scheduling scripts separately, enabling one at a time.

With two samples per queue, the median low changed from 186.8 to 179.7 callbacks/s, key-to-callback time from 1.85 to 1.55 ms and renderer RSS from 2762 to 2781 MiB. One major collection occurred with each queue. The game comparison used the initial slot implementation (`d5cb8e5`) before the packed-array initialization and empty-map shortcut. It does not establish a frame-rate or process-memory gain.

## Isolated queue test

[Mono heap samples](queue-heap.csv) compare the baseline and final slot implementation inside the same Chromium renderer. Both use the same synthetic 5 ms tick. The batch test registers callbacks before each tick. In the repeat test, each callback registers its successor during dispatch. Each case warms up for 5,000 ticks on a local page with no active scripts besides the probe. We force a garbage collection before each sample and measure the change in used JS heap over at most 2,000 ticks and 8,000 callback deliveries. We alternate the two scripts across five pairs and verify delivery counts. The probe rejects the entire run if the renderer trace lacks a control collection or shows a minor or major collection during a measurement.

| Callbacks per tick | Ticks | Batch baseline → slots (bytes) | Repeat baseline → slots (bytes) |
| ---: | ---: | ---: | ---: |
| 1 | 2,000 | 227,404 → 75,404 | 227,324 → 75,312 |
| 4 | 2,000 | 371,460 → 219,460 | 430,588 → 219,388 |
| 8 | 1,000 | 587,460 → 207,460 | 517,312 → 207,376 |
| 16 | 500 | 627,460 → 439,460 | 517,816 → 517,348 |
| 64 | 125 | 639,524 → 635,908 | 512,772 → 514,596 |

Compare medians within each row because tick counts vary. Used heap growth includes temporary objects. It does not measure retained memory, total allocated bytes or display FPS. Large self-registering queues spend most of their time on the overflow path.

Run from the repository root with a built app. Use `--exe` to select another local Mono executable.

```sh
git show ac71795:src/kart_pacing.h > /tmp/mono-queue-base.h
python bench/queue_heap.py /tmp/mono-queue-base.h src/kart_pacing.h
```

## WebGL check

[Four paired Orbit trials](queue-orbit.csv) used the final code in Uncapped 1x, with 60 synthetic key and mouse presses per run. Each condition recorded two gaps over 16.67 ms in total. Median 1% lows were 193.0 before and 192.1 with slots. Median key-to-callback times were 0.95 and 0.85 ms. Input can advance callbacks, so rates can exceed the nominal 240 target. Each run repeats the same frame metrics for all four input event types. Count them once.
