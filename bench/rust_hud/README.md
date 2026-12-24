# Rust/WASM HUD experiment

This is a developer benchmark. Neither Mono nor its installer loads the WebAssembly module. The HUD uses JavaScript embedded in [simple_app.cc](../../src/simple_app.cc). Rust Anything 6.4.0 did not find a JavaScript source unit in `src` and warned that its C adapter cannot analyze this C++ application reliably. We extracted the histogram scan with [probe.py](probe.py). The tool marked that function ready and proposed a wasm-bindgen bridge. It flagged JavaScript number semantics for review.

## What changed in the experiment

The HUD increments a bin for each positive callback interval and calculates its 1% low and P95 roughly once per second. All variants keep the clock, interval rounding, display, event handling and resets in JavaScript.

- **js** runs Mono's existing code.
- **copy** copies bins through the current peak into WASM memory at each scan.
- **shared** updates bins directly through a JavaScript typed array over the module's linear memory. This uses one thread, with a fresh histogram for each HUD activation.

The generated bridge used generic JSON values. We wrote a compact Rust function instead and used Rust Anything's `diff --module` option to compare that binary against the recordings. The Node adapter runs only in verification. Chromium calls the WASM export directly. Measurements exclude one-time compilation and initialization.

## Reproduce

From the repository root, use Rust with the wasm32-unknown-unknown target, Node, Rust Anything and Python with websocket-client. Use a fresh temporary directory for each run.

```sh
work=$(mktemp -d)
src=bench/rust_hud
rustc --edition 2024 --crate-type=cdylib --target wasm32-unknown-unknown \
  -C opt-level=3 -C panic=abort -C strip=symbols "$src/hud.rs" -o "$work/hud.wasm"
python "$src/probe.py" "$work/isolated"
node "$src/check.cjs" "$work/hud.wasm" "$work/cases.jsonl"
rust-anything analyze "$work/isolated"
rust-anything bridge "$work/isolated" scan.js --kind wasm -o "$work/bridge"
rust-anything record "$work/bridge" --count 0 --inputs "$work/cases.jsonl"
MONO_HUD_WASM="$work/hud.wasm" rust-anything diff "$work/bridge" --module "$PWD/$src/adapter.cjs"
python "$src/compare.py" "$work/hud.wasm" --exe "/Applications/Mono Browser.app/Contents/MacOS/Mono Browser"
```

The 100 Rust Anything recordings are a subset of the 10,000 deterministic checks. They exercise all 16 extracted lines and seven of eight condition outcomes. A valid nonempty histogram reaches its percentile before the scan runs past bin zero. The browser test also checks rendered text with a synthetic clock and deliberately dirty WASM memory.

## Results on Apple M4 Pro

Keep the JavaScript HUD. We used the locally installed Mono 0.5.0-source build, Rust 1.100.1, Node 20.18.1 and Rust Anything 6.4.0. The optimized standalone WASM file was 292 bytes. All 10,000 direct comparisons passed, Rust Anything reported 100/100 exact matches, and all variants produced identical text on the synthetic clock.

### Chromium microbenchmark

[Raw timings](micro.csv) are microseconds per iteration, medians of nine rounds after warmup. We rotated the order of three variants. The scan uses a prefilled histogram with 239 or 240 samples. The full window feeds 239 intervals of 4.17 ms and one peak into the HUD, including reset and string formatting. It uses a stub DOM and excludes painting, scheduling and actual elapsed game time.

| Work per iteration | Peak | JS (µs) | WASM copy (µs) | WASM shared (µs) |
| --- | ---: | ---: | ---: | ---: |
| Scan | 5.5 ms | 0.0178 | 0.0356 | 0.0096 |
| Scan | 50 ms | 0.264 | 0.364 | 0.316 |
| Full window | 5.5 ms | 2.73 | 2.83 | 2.83 |
| Full window | 50 ms | 3.10 | 3.16 | 3.15 |

Sharing the bins saved about 8 nanoseconds per short scan on this machine. That scan runs roughly once a second. The small difference disappeared in the full window. The absolute differences are too small to explain millisecond-scale stalls in a game.

### Single-player check

[Sixteen muted runs](game.csv) used one disposable profile, the same game session, a 1280 × 717 viewport, 1584 × 891 canvas, Uncapped 1x, 1.25× scale and 240 Low Latency. We injected the HUD variants into the test page, switching the HUD off after each trial. An exploratory block before the histogram initialization fix was discarded. Each measured run restarted the scene, enabled the HUD two seconds before replay, and used the same five synthetic key presses. [Callback statistics](../pacing.py) cover 10.32 seconds per run. Input timing ends at the next callback. CPU covers the browser process tree during replay and capture, with one core at 100%.

| Run medians | JS | WASM shared |
| --- | ---: | ---: |
| Block 1, 1% low (callbacks/s) | 153.8 | 184.4 |
| Block 2, reversed order, 1% low (callbacks/s) | 184.4 | 181.4 |
| Both blocks, callbacks/s | 240.18 | 240.43 |
| Both blocks, 1% low (callbacks/s) | 170.7 | 183.6 |
| Both blocks, key to callback (ms) | 2.0 | 2.1 |
| Both blocks, CPU (%) | 240.8 | 240.0 |

The first block used JS, WASM, WASM, JS, WASM, JS, JS, WASM. The second inverted that order. WASM had the higher 1% low in four of eight pairs. Across both blocks JS had 16 gaps over 1/120 s and WASM had one. Neither exceeded 1/60 s. The first WASM run in block 2 ended at a visibly different position despite identical inputs. We retained it. The pooled medians hide the reversal between blocks. This experiment does not establish a gain in display FPS or input latency.
