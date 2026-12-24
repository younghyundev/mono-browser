// node check.cjs hud.wasm [cases.jsonl]
const fs = require('node:fs');
const assert = require('node:assert/strict');
const code = fs.readFileSync('src/simple_app.cc', 'utf8');
const original = code.slice(code.indexOf('const slowCount=Math.ceil(count/100);'),
                            code.indexOf('const rate=Math.round(count*1000/(t-start));'));
const js = new Function('bins', 'count', 'peak', original + '\nreturn [low,p95];');
const {memory,BINS,scan} = new WebAssembly.Instance(
  new WebAssembly.Module(fs.readFileSync(process.argv[2]))).exports;
const data = new Uint32Array(memory.buffer,BINS.value,10002);
const bins = new Uint32Array(10001);
let seed=123;
function random(n) {
  seed = (Math.imul(seed,1664525)+1013904223)>>>0;
  return Math.floor(seed / 2**32 * n);
}
const cases=[];
for(let i=0;i<10000;i++){
  const count=[1,19,20,21,99,100,101,120,240,288][i] ?? (random(2000)+1);
  bins.fill(0);
  let peak=0;
  for(let j=0;j<count;j++){
    const gap=i===0 ? .01 : i===1 ? 1000 : i===2 ? 4.15 :
      (j===0 && i%4===0 ? random(10001)/10 : random(2000)/100);
    bins[Math.round(gap*10)]++;
    peak=Math.max(peak,gap);
  }
  const expected=js(bins,count,peak);
  const top=Math.round(peak*10);
  data.set(bins.subarray(0,top+1));
  assert.deepEqual([scan(count,top)||'–',data[10001]/10],expected);
  if (i<100 && process.argv[3])
    cases.push(JSON.stringify({fn:'scan',args:[Array.from(bins.subarray(0,top+1)),count,peak]}));
}
if(process.argv[3]) fs.writeFileSync(process.argv[3],cases.join('\n')+'\n');
console.log('10,000 histogram comparisons passed');
