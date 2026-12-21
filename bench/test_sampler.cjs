// Run the exact frame sampler embedded in the browser with a synthetic clock.
const assert = require('node:assert/strict');
const vm = require('node:vm');
const header = require('node:fs').readFileSync('src/adaptive_density.h', 'utf8');
const source = header.split('R"RAF(')[1].split(')RAF"')[0];

async function sample(interval, canvas = true, hidden = false) {
  let next, t = 0;
  const result = vm.runInNewContext(source, {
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
  console.log('Frame sampler passed');
})().catch(e => { console.error(e); process.exitCode = 1; });
