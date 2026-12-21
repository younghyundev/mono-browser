// Isolate the scheduler from GPU work. Run with node --expose-gc --trace-gc.
// Pass a local kart_pacing.h to compare revisions on the same Node version.
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const header = readFileSync(process.argv[2] || 'src/kart_pacing.h', 'utf8');
const code = header.split('R"PACE(')[1].split(')PACE"')[0];
let next, time = 0, calls = 0;
const performance = {now: () => time};
const window = {
  requestAnimationFrame(fn) { next = fn; },
  cancelAnimationFrame() {}, addEventListener() {}, removeEventListener() {}
};
const location = {protocol: 'https:', origin: 'https://game.example'};
const document = {createElement: () => ({style: {}}), documentElement: {appendChild() {}}};
const setTimeout = () => {};
eval(code)(288, true);
function cb() {
  calls++;
  window.requestAnimationFrame(cb);
}

function run(n) {
  for (let i = 0; i < n; i++) {
    time += 4;
    next(time);
  }
}

for (let i = 0; i < 3; i++) window.requestAnimationFrame(cb);
run(20000);
global.gc();
console.log('START');
const start = process.hrtime.bigint();
run(200000);
const end = process.hrtime.bigint();
console.log('END', Number(end - start) / 200000, 'ns/batch');
assert.equal(calls, 660000);
