// Rust Anything's diff --module adapter. The timed browser probe skips Node.
const fs = require('node:fs');
const {memory, BINS, scan} = new WebAssembly.Instance(
  new WebAssembly.Module(fs.readFileSync(process.env.MONO_HUD_WASM))).exports;
const data = new Uint32Array(memory.buffer, BINS.value, 10002);
exports.scan = (bins, count, peak) => {
  const top = Math.round(peak * 10);
  if (top < 0 || top > 10000 || bins.length <= top) throw RangeError('Invalid histogram');
  data.set(bins.slice(0, top + 1));
  return [scan(count, top) || '–', data[10001] / 10];
};
