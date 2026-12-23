const assert = require('node:assert/strict');
const vm = require('node:vm');
const header = require('node:fs').readFileSync('src/kart_pacing.h', 'utf8');
const script = header.split('R"PACE(')[1].split(')PACE"')[0];
const queue = new Map();
let clock = 0, id = 0;
const errors = [], calls = [];
const listeners = new Map();
let pagehide;
const window = {
  addEventListener(type, fn, capture) {
    assert.equal(capture, true);
    if (type === 'pagehide') {pagehide = fn; return;}
    assert.equal(listeners.has(type), false);
    listeners.set(type, fn);
  },
  removeEventListener(type, fn, capture) {
    assert.equal(capture, true);
    assert.equal(listeners.get(type), fn);
    listeners.delete(type);
  },
  requestAnimationFrame(fn) {queue.set(++id, fn); return id;},
  cancelAnimationFrame(token) {queue.delete(token);}
};
const native = {...window};
const context = vm.createContext({
  window, location: {protocol:'data:', origin:'null'},
  document: {createElement: () => ({style:{}}), documentElement:{appendChild(){}}},
  setTimeout() {}, performance: {now: () => clock}, reportError:e => errors.push(e)
});
function toggle(hz = 240) {vm.runInContext(script, context)(hz);}
function tick(t) {
  clock = t;
  const fns = [...queue.values()];
  queue.clear();
  fns.forEach(fn => fn(t));
}
toggle();
assert.equal(window.requestAnimationFrame, native.requestAnimationFrame);
context.location = {protocol:'https:', origin:'https://game.example'};
vm.runInContext(script, context)(240, true, 'https://other.example');
assert.equal(window.requestAnimationFrame, native.requestAnimationFrame);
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

assert.equal(listeners.size, 0);
toggle();
const sample = t => calls.push(t);
request(sample);
tick(100);
request(sample);
for (const event of [
  {isTrusted:false}, {isTrusted:true, repeat:true}, {isTrusted:true, isComposing:true},
  {isTrusted:true, target:{isContentEditable:true}},
  {isTrusted:true, target:{matches:() => true}}
]) listeners.get('keydown')(event);
tick(102);
assert.equal(calls.at(-1), 100);
listeners.get('keydown')({isTrusted:true});
tick(102.1);
assert.equal(calls.at(-1), 102.1);
request(sample);
listeners.get('keyup')({isTrusted:true});
listeners.get('keydown')({isTrusted:true});
tick(103);
assert.equal(calls.at(-1), 102.1);
tick(103.7);
assert.equal(calls.at(-1), 103.7);
request(sample);
tick(106);
assert.equal(calls.at(-1), 103.7);
tick(108);
assert.equal(calls.at(-1), 108);
toggle();
assert.equal(listeners.size, 0);
assert.equal(queue.size, 0);

// A visible scene repeatedly skips an early tick, then waits ~18 ms.
const timers = new Map();
let lastDelay;
context.setTimeout = (fn, ms) => {
  if (ms === 1500) return; // Ignore the notification lifetime.
  lastDelay = ms;
  timers.set(++id, fn);
  return id;
};
context.clearTimeout = token => timers.delete(token);
toggle();
request(sample);
tick(200);
// An isolated stall followed by an on-time frame must not count toward the pair.
request(sample);
tick(201);
tick(218);
request(sample);
tick(222.3);
for (const t of [222.3, 240.3]) {
  request(sample);
  assert.equal(queue.size, 1);
  tick(t + 1);
  assert.equal(calls.at(-1), t);
  tick(t + 18);
}
request(sample);
assert.equal(queue.size, 0);
assert.equal(timers.size, 1);
const [tokenId, wake] = timers.entries().next().value;
timers.delete(tokenId);
clock = 261;
wake();
tick(262);
assert.equal(calls.at(-1), 262);
request(sample);
clock = 264;
listeners.get('keydown')({isTrusted:true});
assert.equal(timers.size, 0);
tick(265);
assert.equal(calls.at(-1), 265);
request(sample);
assert.equal(timers.size, 1);
listeners.get('keydown')({isTrusted:true});
const priorityTimer = timers.keys().next().value;
assert.equal(timers.size, 1);
listeners.get('keyup')({isTrusted:true});
listeners.get('mousedown')({isTrusted:true});
assert.deepEqual([...timers.keys()], [priorityTimer]);
toggle();
assert.equal(timers.size, 0);
tick(266);
assert.equal(calls.at(-1), 266);
assert.equal(queue.size, 0);
assert.equal(window.cancelAnimationFrame, native.cancelAnimationFrame);

// When the timer path runs early, keep the fractional phase debt bounded.
toggle(240);
request(sample);
tick(266.5);
for (const t of [266.5, 279.5]) {
  request(sample);
  tick(t + 1);
  tick(t + 13);
}
function fireEarly(t) {
  const [token, fn] = timers.entries().next().value;
  timers.delete(token);
  clock = t;
  fn();
  tick(t);
  request(sample);
}
request(sample);
fireEarly(294.7); // 292.5 + 3.125 + 4.167 - 294.7 = 5.092 ms
assert.equal(lastDelay, 1000 / 240);
fireEarly(298.6);
assert.ok(lastDelay > 5.3 && lastDelay < 5.4);
toggle(240);
tick(299);

// The two shortcuts share one queue. Switching targets preserves pending work
// and pressing the active shortcut again restores native callbacks.
toggle(120);
request(sample);
tick(300);
request(sample);
tick(304.2);
assert.equal(calls.at(-1), 300);
tick(308.4);
assert.equal(calls.at(-1), 308.4);
request(sample);
toggle(240);
assert.equal(listeners.size, 4);
tick(309);
request(sample);
tick(313.2);
assert.deepEqual(calls.slice(-2), [309, 313.2]);
toggle(120);
assert.equal(listeners.size, 4);
toggle(120);
assert.equal(listeners.size, 0);
assert.equal(window.requestAnimationFrame, native.requestAnimationFrame);

// Keep the same input spacing across mode switches.
toggle(240);
request(sample);
tick(400);
const spacing = 1.5;
for (const [hz, start] of [[120, 410], [240, 420]]) {
  toggle(hz);
  request(sample);
  tick(start);
  request(sample);
  listeners.get('keyup')({isTrusted:true});
  tick(start + spacing - 0.1);
  assert.equal(calls.at(-1), start);
  tick(start + spacing);
  assert.equal(calls.at(-1), start + spacing);
}
toggle(240);
assert.equal(queue.size, 0);
assert.equal(listeners.size, 0);

context.location = {protocol:'https:', origin:'https://game.example'};
const setPace = vm.runInContext(script, context);
setPace(288, true);
request(sample);
tick(500);
request(sample);
// First deadline uses the 75% recovery floor, then advances by 1000/288 ms.
tick(502.6);
assert.equal(calls.at(-1), 500);
tick(502.7);
request(sample);
tick(506);
assert.equal(calls.at(-1), 502.7);
tick(506.1);
assert.equal(calls.at(-1), 506.1);
request(sample);
listeners.get('keydown')({isTrusted:true});
tick(507);
assert.equal(calls.at(-1), 506.1);
tick(507.1);
assert.equal(calls.at(-1), 507.1);
setPace(120, true);
setPace(120, true);
assert.equal(listeners.size, 4);
pagehide();
assert.equal(window.requestAnimationFrame, native.requestAnimationFrame);
setPace(120, false);
assert.equal(listeners.size, 0);

// A large snapshot must not leak callbacks into the next, smaller one.
// Cancel inside the batch and queue a replacement for the following tick.
setPace(288, true);
const events = [];
const ids = [];
for (let i = 0; i < 128; i++) {
  ids.push(request(() => {
    events.push(i);
    if (i === 0) {
      window.cancelAnimationFrame(ids[127]);
      request(() => events.push('next'));
    }
  }));
}
tick(600);
assert.deepEqual(events, Array.from({length: 127}, (_, i) => i));
tick(604);
assert.equal(events.length, 128);
assert.equal(events.at(-1), 'next');
assert.equal(queue.size, 0);
pagehide();

// At 120 Hz an 18 ms skip used to fall below the three-period threshold.
context.location = {protocol:'http:', origin:'http://localhost:8000'};
setPace(120, true);
request(sample);
tick(700);
for (const t of [700, 718]) {
  request(sample);
  tick(t + 1);
  tick(t + 18);
}
request(sample);
assert.equal(timers.size, 1);
pagehide();
assert.equal(timers.size, 0);
tick(755);
assert.equal(queue.size, 0);

// Button transitions advance only trusted input outside editable controls.
setPace(120, true);
assert.equal(listeners.has('mousemove'), false);
request(sample);
tick(800);
request(sample);
listeners.get('mousedown')({isTrusted:false});
listeners.get('mouseup')({isTrusted:true, target:{matches:() => true}});
tick(802);
assert.equal(calls.at(-1), 800);
listeners.get('mousedown')({isTrusted:true});
tick(803);
assert.equal(calls.at(-1), 803);
request(sample);
listeners.get('mouseup')({isTrusted:true});
tick(804);
assert.equal(calls.at(-1), 803);
tick(804.5);
assert.equal(calls.at(-1), 804.5);
pagehide();
assert.equal(listeners.size, 0);

// Exercise the delayed 240 Hz path with a private, controllable task queue.
const messages = [];
let closed = 0;
context.MessageChannel = class {
  port1 = {close() { closed++; }};
  port2 = {
    postMessage: () => messages.push(this.port1.onmessage),
    close() { closed++; }
  };
};
function startRefinement(t, fast = false) {
  setPace(240, true, context.location.origin, fast);
  request(sample);
  tick(t);
  for (const start of [t,t+18]) {
    request(sample);
    tick(start+1);
    tick(start+18);
  }
  request(sample);
  const [token, fn] = timers.entries().next().value;
  assert.ok(Math.abs(lastDelay - (.75 * 1000 / 240 - (fast ? .8 : 1.2))) < .001);
  timers.delete(token);
  clock = t+38;
  fn();
  assert.equal(queue.size, 0);
  assert.equal(messages.length, 1);
}
startRefinement(900, true);
listeners.get('mousedown')({isTrusted:true});
messages.shift()();
assert.equal(queue.size, 1);
tick(938.1);
assert.equal(calls.at(-1), 938.1);
pagehide();
assert.equal(closed, 2);

startRefinement(1000);
toggle(120);
assert.equal(closed, 4);
messages.shift()(); // stale message from the old target
assert.equal(queue.size, 1);
tick(1039);
assert.equal(calls.at(-1), 1039);
pagehide();

startRefinement(1100);
context.document.hidden = true;
messages.shift()();
assert.equal(messages.length, 0);
tick(1140);
pagehide();
context.document.hidden = false;

startRefinement(1200);
for(let i=0;i<255;i++)messages.shift()();
assert.equal(messages.length, 0);
assert.equal(queue.size, 1);
tick(1240);
pagehide();
assert.equal(closed, 8);

// Changing input spacing must keep queued callbacks and the existing listeners.
setPace(240, true);
request(sample);
tick(1300);
request(sample);
setPace(240, true, context.location.origin, true);
listeners.get('keydown')({isTrusted: true});
tick(1300.3);
assert.equal(calls.at(-1), 1300);
tick(1300.4);
assert.equal(calls.at(-1), 1300.4);
setPace(240, true);
request(sample);
listeners.get('mouseup')({isTrusted: true});
tick(1301.8);
assert.equal(calls.at(-1), 1300.4);
tick(1302.25);
assert.equal(calls.at(-1), 1302.25);
pagehide();
assert.equal(listeners.size, 0);

setPace(240, true);
setPace(240, undefined, context.location.origin, true);
assert.equal(listeners.size, 4);
setPace(240);
assert.equal(listeners.size, 4);
setPace(240);
assert.equal(listeners.size, 0);

// Adaptive mode prioritizes input, sheds sustained work, and waits before recovery.
const scheduler = window[Symbol.for('mono.kart.pacing')];
const adapt = () => setPace(240, true, context.location.origin, true, true);
adapt();
assert.equal(scheduler.rate(), 240);
request(sample);
tick(2000);
request(sample);
listeners.get('keydown')({isTrusted:true});
tick(2000.75);
assert.equal(calls.at(-1), 2000.75);
function runFor(ms, gap) {
  const end = clock + ms;
  let next = clock;
  while (next < end) {
    request(() => {});
    tick(next += gap);
  }
}
runFor(3100, 4.2);
assert.equal(scheduler.rate(), 288);
adapt();
assert.equal(scheduler.rate(), 288);
// Stop the workload when the first lower target is reached.
const pressureStart = clock;
for (let i = 1; i <= 320 && scheduler.rate() === 288; i++) {
  request(() => { clock += 3.3; });
  tick(pressureStart + 3.5 * i);
}
assert.equal(scheduler.rate(), 240);
runFor(3200, 4.2);
assert.equal(scheduler.rate(), 240);
runFor(5200, 4.2);
assert.equal(scheduler.rate(), 288);
runFor(4000, 12);
assert.equal(scheduler.rate(), 120);
runFor(3000, 12);
assert.equal(scheduler.rate(), 120);
setPace(240, true, context.location.origin, true);
runFor(3100, 4.2);
assert.equal(scheduler.rate(), 240);
adapt();
runFor(2200, 4.2);
clock += 1000;
runFor(1100, 4.2);
assert.equal(scheduler.rate(), 240);
pagehide();
assert.equal(scheduler.rate(), 0);
assert.equal(listeners.size, 0);

// Accept a nearby tick without accumulating an earlier phase. The first
// deadline after a reset is already at the 75% floor and cannot move up.
adapt();
const start = clock + 500;
request(sample);
tick(start);
request(sample);
tick(start + 3);
assert.equal(calls.at(-1), start);
tick(start + 3.2);
assert.equal(calls.at(-1), start + 3.2);
request(sample);
tick(start + 6.7);
assert.equal(calls.at(-1), start + 3.2);
tick(start + 6.9);
assert.equal(calls.at(-1), start + 6.9);
request(sample);
tick(start + 10.8);
assert.equal(calls.at(-1), start + 6.9);
tick(start + 11.1);
assert.equal(calls.at(-1), start + 11.1);
runFor(3200, 4.2);
assert.equal(scheduler.rate(), 288);

// After a long pause, the first two deadlines at 288 use the new period.
const high = clock + 500;
request(sample);
tick(high);
request(sample);
tick(high + 2.5);
assert.equal(calls.at(-1), high);
tick(high + 2.7);
assert.equal(calls.at(-1), high + 2.7);
request(sample);
tick(high + 5.7);
assert.equal(calls.at(-1), high + 5.7);
pagehide();

// Fixed 240 LL still waits for the full deadline.
setPace(240, true, context.location.origin, true);
request(sample);
tick(high + 100);
request(sample);
tick(high + 103.2);
request(sample);
tick(high + 107);
assert.equal(calls.at(-1), high + 103.2);
tick(high + 107.3);
assert.equal(calls.at(-1), high + 107.3);
pagehide();

// A one-off spike must not leave a peak-sized scratch array behind.
// Inspect the private array in the VM only, without adding a page API.
const inspect = vm.runInContext(script.replace('function remember',
  'window.snapshotSize = () => batch.length; function remember'), context);
delete window[Symbol.for('mono.kart.pacing')];
inspect(240, true);
let delivered = 0;
function burst() { delivered++; }
for (let i = 0; i < 4096; ++i) window.requestAnimationFrame(burst);
window.requestAnimationFrame(() => window.requestAnimationFrame(burst));
tick(clock + 10);
assert.equal(delivered, 4096);
assert.equal(window.snapshotSize(), 0);
tick(clock + 10);
assert.equal(delivered, 4097);
assert.equal(window.snapshotSize(), 1);
pagehide();

// Exercise both sides of the small queue boundary, including cancellation
// in a running batch and requests issued while overflow is still nonempty.
inspect(240, true);
const order = [], handles = [];
for (let i = 0; i < 12; ++i) {
  handles.push(window.requestAnimationFrame(() => {
    order.push(i);
    if (i === 0) {
      window.cancelAnimationFrame(handles[3]);
      window.cancelAnimationFrame(handles[9]);
      window.requestAnimationFrame(() => order.push(13));
    }
    if (i === 11) window.requestAnimationFrame(() => order.push(14));
  }));
}
window.cancelAnimationFrame(handles[5]);
window.requestAnimationFrame(() => order.push(12));
tick(clock + 10);
assert.deepEqual(order, [0, 1, 2, 4, 6, 7, 8, 10, 11, 12]);
tick(clock + 10);
assert.deepEqual(order.slice(-2), [13, 14]);
pagehide();

// Display mode follows monitor changes without losing queued callbacks.
const display = hz => setPace(hz, true, context.location.origin, false, false, true);
const current = window[Symbol.for('mono.kart.pacing')];
display(120);
window.requestAnimationFrame(sample);
tick(clock + 50);
assert.equal(current.rate(), 120);
for (const hz of [144, 240, 60, 288, 120]) {
  window.requestAnimationFrame(sample);
  assert.equal(timers.size, 1);
  const before = calls.length;
  display(hz);
  assert.equal(timers.size, 0);
  assert.equal(current.rate(), hz);
  tick(clock + 10);
  assert.equal(calls.length, before + 1);
}
window.requestAnimationFrame(sample);
assert.equal(timers.size, 1);
clock += 1;
listeners.get('keydown')({isTrusted:true});
assert.equal(timers.size, 0);
tick(clock);
assert.equal(calls.at(-1), clock);
setPace(120, true);
window.requestAnimationFrame(sample);
assert.equal(timers.size, 0);
tick(clock + 10);
pagehide();
assert.equal(current.rate(), 0);

// Simulate native callbacks arriving every 0.5 ms after the wake timer.
for (const hz of [60, 120, 144, 240, 288]) {
  display(hz);
  const begin = clock + 100;
  let rendered = 0;
  function drawDisplay() {
    rendered++;
    if (rendered <= hz) window.requestAnimationFrame(drawDisplay);
  }
  window.requestAnimationFrame(drawDisplay);
  tick(begin);
  for (let step = 1; step <= 2010 && rendered <= hz; step++) {
    const now = begin + step / 2;
    if (timers.size && now - clock >= lastDelay) {
      const [token, fn] = timers.entries().next().value;
      timers.delete(token);
      fn();
    }
    if (queue.size) tick(now);
  }
  assert.equal(rendered, hz + 1);
  assert.ok(Math.abs(clock - begin - 1000) < 5);
  pagehide();
}
