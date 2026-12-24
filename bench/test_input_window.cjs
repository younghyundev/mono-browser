// Execute the same generated JS as the single-player probe with a controlled clock.
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const vm = require('node:vm');
const generate = `
from input_wake import HEADER, input_window
import json
print(json.dumps([input_window(HEADER.read_text(), enabled).split('R"PACE(')[1].split(')PACE"')[0]
                  for enabled in (False, True)]))
`;
const sources = JSON.parse(execFileSync(process.env.PYTHON || 'python3', ['-c', generate],
                                        {cwd: __dirname, encoding: 'utf8'}));
for (const [early, src] of sources.entries()) {
  const queue = [], calls = [], listeners = {};
  let time = 0;
  const window = {
    monoEarlyTicks: 0,
    requestAnimationFrame: fn => queue.push(fn),
    cancelAnimationFrame() {},
    addEventListener: (key, fn) => listeners[key] = fn,
  };
  const context = {
    window,
    document: {createElement: () => ({style: {}}), documentElement: {appendChild() {}}},
    location: {protocol: 'https:', origin: 'https://example.org'},
    performance: {now: () => time},
    setTimeout() {},
    reportError: err => { throw err; },
  };
  vm.runInNewContext(src, context)(240, true, context.location.origin, true);
  function tick(t) {
    time = t;
    assert.equal(queue.length, 1);
    queue.shift()(time);
  }
  function loop(t) {
    calls.push(t);
    window.requestAnimationFrame(loop);
  }
  window.requestAnimationFrame(loop);
  tick(0);
  tick(3.9);
  assert.deepEqual(calls, [0]);
  tick(4.2);
  time = 5;
  listeners.keydown({isTrusted: true});
  tick(5.1);
  tick(8.0); // Less than 75% of the period since the previous callback.
  assert.deepEqual(calls, [0, 4.2, 5.1]);
  tick(8.5);
  assert.equal(window.monoEarlyTicks, 1);
  assert.equal(calls.length, early ? 4 : 3);
  tick(112);
  tick(115.2);
  tick(119.1); // Outside the input window.
  assert.equal(calls.at(-1), 115.2);
  assert.equal(window.monoEarlyTicks, 1);
}
