const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const replay = vm.runInNewContext(
  fs.readFileSync(path.join(__dirname, 'decode_replay.js'), 'utf8') + '\ndecodeReplay',
  {performance, Uint8Array});
const bytes = n => Uint8Array.of(0, n);
const decode = async x => ({width: 1, height: 1, pixels: Uint8Array.of(x[1], 0, 0, 255)});

test('alternate order, skip decoder only on identical bytes in the same slot', async () => {
  let calls = 0;
  const result = await replay(x => { calls++; return decode(x); },
    [bytes(1), bytes(2)], [bytes(1), bytes(3)], 2);
  assert.equal(result.retained, 12);
  assert.equal(calls, 8);
  assert.deepEqual(Array.from(result.rows, r => [r.cached, r.hits]),
    [[false, 0], [true, 1], [true, 1], [false, 0]]);
});

test('reject changes to the input and invalid pixel lengths', async () => {
  await assert.rejects(replay(x => { x[1]++; return decode(x); },
    [bytes(1)], [bytes(1)]), /Input mutated/);
  await assert.rejects(replay(async x => ({...await decode(x), width: 2}),
    [bytes(1)], [bytes(1)]), /Unsupported result/);
});

test('detect stale output even when decoder reuses mutable storage', async () => {
  const image = await decode(bytes(1));
  await assert.rejects(replay(() => {
    image.pixels[0]++;
    return image;
  }, [bytes(1)], [bytes(1)]), /Output mismatch/);
});

test('validate misses and snapshot shared buffers immediately', async () => {
  await assert.rejects(replay(x => x[1] === 1 ? decode(x) : null,
    [bytes(1)], [bytes(2)]), /Unsupported result/);
  const shared = Buffer.alloc(4);
  await assert.rejects(replay(() => {
    shared[0]++;
    return {width: 1, height: 1, pixels: shared};
  }, [bytes(1)], [bytes(2)]), /Output mismatch/);
  await assert.rejects(replay(x => { x[0]++; return decode(x); },
    [Buffer.from([1, 2])], [bytes(2)]), /Input mutated/);
});
