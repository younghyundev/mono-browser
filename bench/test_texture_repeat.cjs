const assert = require('node:assert/strict');
const test = require('node:test');
const vm = require('node:vm');
const fs = require('node:fs');
const path = require('node:path');

function setup(limit, site = 'at site (test:10:20)') {
  let calls = 0;
  class GL {
    texSubImage2D() { return ++calls; }
  }
  const window = {DataView, WebGL2RenderingContext: GL};
  const source = fs.readFileSync(path.join(__dirname, 'texture_repeat.js'), 'utf8');
  const Error = class { stack = 'Error\nprobe\n at site (test:10:20)'; };
  const factory = vm.runInNewContext(source + '\ntextureProbe',
    {window, Uint8Array, performance, Error});
  return {probe: factory(site, limit), window, gl: new GL()};
}

test('snapshot respects offsets and compares every byte, including the tail', () => {
  const {probe, window} = setup();
  const bytes = new Uint8Array([5, 2, 3, 4, 0]);
  const input = () => new window.DataView(bytes.buffer, 1, 3);
  probe.begin();
  assert.equal(input().byteLength, 3);
  assert.equal(probe.end().retained, 3);
  assert.equal(window.DataView, DataView);
  bytes[0]++;
  probe.begin();
  input();
  assert.equal(probe.end().rows.input.hitBytes, 3);
  bytes[3]++;
  probe.begin();
  input();
  assert.equal(probe.end().rows.input.hits, 0);
});

test('matching uploads are forwarded and numeric parameters must match', () => {
  const {probe, gl} = setup();
  const original = gl.texSubImage2D;
  const upload = x => gl.texSubImage2D(1, 0, x, 0, 1, 1, 2, 3, new Uint8Array(4));
  for (const n of [1, 2, 3]) {
    probe.begin();
    assert.equal(upload(n === 3 ? 1 : 0), n);
    assert.equal(probe.end().rows.texSubImage2D.hits, n === 2 ? 1 : 0);
    assert.equal(gl.texSubImage2D, original);
  }
});

test('budget and cleanup', () => {
  const {probe, window} = setup(2);
  probe.begin();
  assert.throws(() => probe.begin());
  new window.DataView(new ArrayBuffer(3));
  const report = probe.end();
  assert.equal(report.retained, 0);
  assert.equal(report.rows.input.skipped, 1);
  probe.begin();
  probe.clear();
  assert.equal(window.DataView, DataView);
});

test('out-of-order uploads match once each and partial matches do not count', () => {
  const {probe, gl} = setup();
  const upload = n => gl.texSubImage2D(1, 0, 0, 0, 1, 1, 2, 3,
    new Uint8Array([0, n, 0, 0]));
  probe.begin();
  [1, 2].forEach(upload);
  probe.end();
  probe.begin();
  [3, 2, 2, 1].forEach(upload);
  assert.equal(probe.end().rows.texSubImage2D.hits, 2);
});

test('failed measurements and unsupported overloads still reach WebGL', () => {
  const {probe, gl} = setup();
  const pixels = new Uint8Array(4);
  structuredClone(pixels.buffer, {transfer: [pixels.buffer]});
  probe.begin();
  assert.equal(gl.texSubImage2D(1, 0, 0, 0, 1, 1, 2, 3, pixels), 1);
  assert.equal(gl.texSubImage2D(1, 0, 0, 0, 1, 1, 2, 3, pixels, 0), 2);
  const result = probe.end();
  assert.equal(result.errors, 1);
  assert.equal(result.unsupported, 1);
});

test('requires a full V8 frame and rejects other scripts at the same position', () => {
  assert.throws(() => setup(4, '10:20'));
  const {probe, window} = setup(4, ' at site (other:10:20)');
  probe.begin();
  new window.DataView(new ArrayBuffer(4));
  const report = probe.end();
  assert.equal(report.collisions, 1);
  assert.equal(report.retained, 0);
});
