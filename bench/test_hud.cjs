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
function key(tag, delay=1) {
  listeners.get('keydown')({isTrusted:true,target:{tagName:tag},timeStamp:clock-delay});
}
const setHud = vm.runInNewContext(script,context);
setHud(true);
for(let t=0;t<=990;t+=10)tick(t);
key('INPUT');tick(1000);
assert.equal(hud.textContent,'100 rAF/s   1% Low 100   P95 10.0 ms   Max 10.0 ms');
key('CANVAS');
for(let t=1010;t<=2000;t+=10)tick(t);
assert.match(hud.textContent,/Key→rAF 11\.0 ms \(DOM 1\.0 \+ Wait 10\.0\)/);
for(let t=2010;t<=5000;t+=10)tick(t);
assert.doesNotMatch(hud.textContent,/Key→rAF/);
tick(5060);
for(let t=5070;t<=6000;t+=10)tick(t);
assert.match(hud.textContent,/1% Low 17 .*Max 60.0 ms/);
assert.equal(hud.style.color,'#ffd297');
// Exactly 95% of 100 intervals are 9.5 ms. The other five are 19.5 ms.
for(let i=1;i<=95;i++)tick(6000+i*9.5);
for(let i=1;i<=5;i++)tick(6902.5+i*19.5);
assert.equal(hud.textContent,'100 rAF/s   1% Low 51   P95 9.5 ms   Max 19.5 ms');
tick(7001);tick(8100); // reset a partial window after suspension
tick(9100); // inclusive upper bin
assert.equal(hud.textContent,'1 rAF/s   1% Low 1   P95 1000.0 ms   Max 1000.0 ms');
for(let i=1;i<=100;i++)tick(9100+i*10);
assert.equal(hud.textContent,'100 rAF/s   1% Low 100   P95 10.0 ms   Max 10.0 ms');
assert.equal(hud.style.color,'#e3ffbd');
key('CANVAS',2.5);
key('CANVAS',-1);
key('CANVAS',NaN);
key('TEXTAREA');
for(let i=1;i<=100;i++)tick(10100+i*10);
assert.match(hud.textContent,/Key→rAF 12\.5 ms \(DOM 2\.5 \+ Wait 10\.0\)/);
listeners.get('mousedown')({type:'mousedown',isTrusted:true,target:{tagName:'CANVAS'},timeStamp:clock-2});
listeners.get('mousedown')({type:'mousedown',isTrusted:true,target:{tagName:'INPUT'},timeStamp:clock-7});
listeners.get('keydown')({isTrusted:true,isComposing:true,target:{tagName:'CANVAS'},timeStamp:clock});
for(let i=1;i<=100;i++)tick(11100+i*10);
assert.match(hud.textContent,/Mouse→rAF 12\.0 ms \(DOM 2\.0 \+ Wait 10\.0\)/);
assert.doesNotMatch(hud.textContent,/Key→rAF/);
// 200 gaps. The slowest two are 24 and 12 ms, despite three tied at 12 ms.
for(let i=1;i<=196;i++)tick(12100+i*4.8);
tick(13052.8);tick(13064.8);tick(13076.8);tick(13100.8);
assert.match(hud.textContent,/200 rAF\/s   1% Low 56   P95 4\.8 ms   Max 24\.0 ms/);
setHud(true);
assert.equal(queue.length,1);
setHud(false);tick(13110);
setHud(true);
listeners.get('pagehide')();
assert.equal(hud.isConnected,false);
tick(13120);
assert.equal(queue.length,0);assert.equal(listeners.size,0);
console.log('HUD timing and cleanup passed');
