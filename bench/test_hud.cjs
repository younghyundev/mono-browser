// Exercise the exact embedded script with a deterministic animation clock.
const assert = require('node:assert/strict');
const vm = require('node:vm');
const source = require('node:fs').readFileSync('src/simple_app.cc','utf8');
const script = source.split('R"JS(')[1].split(')JS"')[0];
let clock = 0, queue = [], hud;
const listeners = new Map();
const addEventListener = (name, fn) => listeners.set(name, fn);
const removeEventListener = (name, fn) => {
  if (listeners.get(name) === fn) listeners.delete(name);
};
const document = {
  addEventListener, removeEventListener,
  documentElement: { append(el) { el.isConnected = true; hud = el; } },
  querySelector() { return hud?.isConnected ? hud : null; },
  createElement() { return { style: {}, dataset: {}, remove() { this.isConnected = false; } }; }
};
const context = {document, addEventListener, removeEventListener,
  requestAnimationFrame(fn) {queue.push(fn);}, performance: {now:()=>clock}};
function tick(t) {clock=t; const work=queue; queue=[]; work.forEach(fn=>fn(t));}
function key(tag) {
  listeners.get('keydown')({isTrusted:true,target:{tagName:tag},timeStamp:clock+1});
}
vm.runInNewContext(script,context);
for(let t=0;t<=990;t+=10)tick(t);
key('INPUT');tick(1000);
assert.equal(hud.textContent,'100 rAF/s   P95 10.0 ms   Max 10.0 ms');
key('CANVAS');
for(let t=1010;t<=2000;t+=10)tick(t);
assert.match(hud.textContent,/Key→rAF 9.0 ms/);
for(let t=2010;t<=5000;t+=10)tick(t);
assert.doesNotMatch(hud.textContent,/Key→rAF/);
tick(5060);
for(let t=5070;t<=6000;t+=10)tick(t);
assert.match(hud.textContent,/Max 60.0 ms/);
assert.equal(hud.style.color,'#ffd297');
vm.runInNewContext(script,context);tick(6010);
assert.equal(queue.length,0);assert.equal(listeners.size,0);
console.log('HUD timing and cleanup passed');
