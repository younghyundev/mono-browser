// Offline replay only. The decoder must take one Uint8Array and return plain RGBA data.
async function decodeReplay(decode, seed, batch, pairs = 6) {
  if (!Number.isInteger(pairs) || pairs < 1 || pairs > 50 ||
      !seed.length || seed.length !== batch.length) throw new Error('Invalid replay');
  const same = (a, b) => {
    if (a.length !== b.length) return false;
    for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return false;
    return true;
  };
  const copy = ({width, height, pixels}) => ({width, height, pixels: new Uint8Array(pixels)});
  function validate(value) {
    if (!value || Object.keys(value).length !== 3 ||
        !['width', 'height', 'pixels'].every(k => Object.hasOwn(value, k)) ||
        !(value.pixels instanceof Uint8Array) ||
        !Number.isSafeInteger(value.width) || !Number.isSafeInteger(value.height) ||
        value.width <= 0 || value.height <= 0 ||
        value.width * value.height * 4 !== value.pixels.length)
      throw new Error('Unsupported result');
  }
  const keys = [];
  const values = [];
  let retained = 0;
  for (const input of [...seed, ...batch]) {
    if (!(input instanceof Uint8Array) || !input.length) throw new Error('Invalid input');
  }
  const buildStart = performance.now();
  for (const input of seed) {
    const key = new Uint8Array(input);
    const value = await decode(input);
    if (!same(key, input)) throw new Error('Input mutated');
    validate(value);
    retained += key.length + value.pixels.length;
    if (retained > 64 * 1024 * 1024) throw new Error('Replay budget exceeded');
    keys.push(key);
    values.push(copy(value));
  }
  const buildMs = performance.now() - buildStart;
  const rows = [];
  const originals = batch.map(x => new Uint8Array(x));
  async function run(cached) {
    const outputs = [];
    let hits = 0;
    let ms = 0;
    for (let i = 0; i < batch.length; i++) {
      const x = batch[i];
      let value;
      const start = performance.now();
      if (cached && same(x, keys[i])) {
        value = await Promise.resolve(copy(values[i]));
        hits++;
      } else {
        value = await decode(x);
      }
      ms += performance.now() - start;
      validate(value);
      outputs.push(copy(value));
    }
    for (let i = 0; i < batch.length; i++) {
      if (!same(batch[i], originals[i])) throw new Error('Input mutated');
    }
    rows.push({cached, hits, ms});
    return outputs;
  }

  for (let n = 0; n < pairs; n++) {
    const first = await run(n % 2 === 1);
    const second = await run(n % 2 === 0);
    for (let i = 0; i < first.length; i++) {
      const a = first[i], b = second[i];
      if (a.width !== b.width || a.height !== b.height || !same(a.pixels, b.pixels))
        throw new Error('Output mismatch');
    }
  }
  return {retained, buildMs, rows};
}
