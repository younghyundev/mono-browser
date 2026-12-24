// Run the exact frame sampler embedded in the browser with a synthetic clock.
const assert = require('node:assert/strict');
const vm = require('node:vm');
const header = require('node:fs').readFileSync('src/adaptive_density.h', 'utf8');
const source = header.split('R"RAF(')[1].split(')RAF"')[0];

async function sample(interval, canvas = true, hidden = false, rate = null) {
  let next, t = 0;
  const result = vm.runInNewContext(source + '(' + (rate !== null) + ')', {
    window: {[Symbol.for('mono.kart.pacing')]: {rate: typeof rate === "function" ? rate : () => rate}},
    document: {hidden, querySelector: () => canvas},
    requestAnimationFrame(fn) { next = fn; }
  });
  for (let i = 0; next && i < 2000; ++i) {
    const fn = next;
    next = null;
    fn(t);
    t += interval(i);
  }
  assert.equal(next, null);
  return result;
}

(async () => {
  assert.equal(await sample(() => 26), 1);
  assert.equal(await sample(() => 16.67), 2);
  assert.equal(await sample(i => i === 4 ? 55 : 2), 2);
  assert.equal(await sample(() => 19), 3);
  assert.equal(await sample(() => 1100), 0);
  assert.equal(await sample(() => 26, false), 0);
  assert.equal(await sample(() => 26, true, true), 0);
  const quality = (interval, rate = 240) => sample(interval, true, false, rate);
  assert.equal(await quality(() => 4.17), 2);
  assert.equal(await quality(() => 4.7), 3);
  assert.equal(await quality(() => 5.8), 1);
  assert.equal(await quality(() => 260), 1);
  assert.equal(await quality(() => 600), 1);
  assert.equal(await quality(i => i === 0 ? 600 : 5.3), 3);
  assert.equal(await quality(i => i === 0 ? 600 : 4.17), 3);
  let target = 240;
  assert.equal(await quality(i => {
    if (i === 10) target = 120;
    return 1000 / target;
  }, () => target), 0);
  assert.equal(await quality(() => 16.67, NaN), 2);
  assert.equal(await quality(() => 8.34, 120), 2);
  assert.equal(await quality(() => 16.67, 0), 2);
  assert.equal(await quality(i => i === 7 ? 180 : 4.17), 3);
  assert.equal(await quality(i => i % 8 ? 4 : 7), 1);
  assert.equal(await sample(() => 4, true, true, 240), 0);
  assert.equal(await sample(() => 4, false, false, 240), 0);
  console.log('Frame sampler passed');
})().catch(e => { console.error(e); process.exitCode = 1; });
