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
