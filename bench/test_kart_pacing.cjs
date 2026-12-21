const assert = require('node:assert/strict');
const vm = require('node:vm');
const header = require('node:fs').readFileSync('src/kart_pacing.h', 'utf8');
const script = header.split('R"PACE(')[1].split(')PACE"')[0];
const queue = new Map();
let clock = 0, id = 0;
const errors = [], calls = [];
const window = {
  requestAnimationFrame(fn) {queue.set(++id, fn); return id;},
  cancelAnimationFrame(token) {queue.delete(token);}
};
const native = {...window};
const context = vm.createContext({
  window, location: {origin:'https://kartweb.app.example'},
  document: {createElement: () => ({style:{}}), documentElement:{appendChild(){}}},
  setTimeout() {}, performance: {now: () => clock}, reportError:e => errors.push(e)
});
function toggle() {vm.runInContext(script, context);}
function tick(t) {
  clock = t;
  const fns = [...queue.values()];
  queue.clear();
  fns.forEach(fn => fn(t));
}
toggle();
assert.equal(window.requestAnimationFrame, native.requestAnimationFrame);
context.location.origin = 'https://kartweb.app';
const before = window.requestAnimationFrame(() => calls.push('cancelled'));
toggle();
window.cancelAnimationFrame(before);
const request = window.requestAnimationFrame;
assert.throws(() => request(null), /callback/);
request(t => {
  calls.push(t);
  window.cancelAnimationFrame(skip);
  request(t => calls.push(t));
});
const skip = request(() => calls.push('skipped'));
request(() => {throw Error('test')});
request(t => calls.push(t));
assert.equal(queue.size, 1);
tick(0);
tick(1);
assert.deepEqual(calls, [0, 0]);
assert.equal(errors.length, 1);
tick(4.2);
request(t => calls.push(t));
tick(80);
request(t => calls.push(t));
tick(81);
assert.deepEqual(calls, [0, 0, 4.2, 80]);
const token = request(() => calls.push('cancelled'));
toggle();
window.cancelAnimationFrame(token);
tick(82);
assert.deepEqual(calls, [0, 0, 4.2, 80, 82]);
assert.equal(window.requestAnimationFrame, native.requestAnimationFrame);
assert.equal(window.cancelAnimationFrame, native.cancelAnimationFrame);
assert.equal(queue.size, 0);
