// Isolate the Pace queue from rendering. Run each case in a fresh V8 process.
const fs = require('node:fs');
const {PerformanceObserver} = require('node:perf_hooks');
const vm = require('node:vm');

if (!global.gc || !process.argv[2]) {
  throw Error('Usage: node --expose-gc bench/queue_memory.cjs HEADER CALLBACKS');
}
const width = Number(process.argv[3]);
if (!Number.isInteger(width) || width < 1 || width > 64) throw Error('Expected 1 to 64 callbacks');
const script = fs.readFileSync(process.argv[2], 'utf8').split('R"PACE(')[1].split(')PACE"')[0];
let next, now = 0;
const window = {
  requestAnimationFrame(fn) { next = fn; return 1; },
  cancelAnimationFrame() {}, addEventListener() {}, removeEventListener() {}
};
const context = vm.createContext({
  window, location: {protocol: 'https:', origin: 'https://example.test'},
  document: {createElement: () => ({style: {}}), documentElement: {appendChild() {}}},
  setTimeout() {}, performance: {now: () => now}, reportError(e) { throw e; }
});
vm.runInContext(script, context)(240, true, context.location.origin, true);
let delivered = 0;
function callback() { ++delivered; }
function run(frames) {
  for (let i = 0; i < frames; ++i) {
    for (let j = 0; j < width; ++j) window.requestAnimationFrame(callback);
    now += 5;
    next(now);
  }
}
run(10000);
global.gc();
const events = [];
const observer = new PerformanceObserver(list => events.push(...list.getEntries()));
observer.observe({entryTypes: ['gc']});
const start = performance.now();
run(100000);
const end = performance.now();
if (delivered !== width * 110000) throw Error('Unexpected callback count');
// PerformanceObserver delivers GC entries asynchronously.
setImmediate(() => setImmediate(() => {
  events.push(...observer.takeRecords());
  observer.disconnect();
  const gc = events.filter(e => e.startTime >= start && e.startTime < end);
  const duration = gc.reduce((sum, e) => sum + e.duration, 0);
  console.log([width, (end - start).toFixed(3), gc.length, duration.toFixed(3)].join(','));
}));
