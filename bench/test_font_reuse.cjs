const test = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const path = require('node:path');

function trial() {
  class Native {
    constructor(family, data) {
      this.family = family;
      this.data = data;
      this.status = 'loaded';
    }
  }
  const window = { FontFace: Native };
  const fonts = new Set();
  const performance = { now: Date.now, getEntriesByName: () => [] };
  vm.runInNewContext(fs.readFileSync(path.join(__dirname, 'font_reuse.js'), 'utf8'),
    { window, ArrayBuffer, performance, document: { fonts } });
  return {window, Native, fonts, Face: window.FontFace, api: window.fontTrial};
}

test('buffer mode uses the saved copy with a fresh face', () => {
  const {Face, api} = trial();
  const bytes = new ArrayBuffer(8);
  const first = new Face('a', bytes);
  new Uint8Array(bytes)[7] = 1;
  api.begin('buffer');
  const next = new ArrayBuffer(8);
  const second = new Face('a', next);
  assert.notEqual(second, first);
  assert.notEqual(second.data, next);
  assert.deepEqual(second.data, next);
  assert.equal(api.report()[0].match, true);
  assert.equal(new Face('a', bytes).data, bytes);
});

test('face mode requires matching, loaded, detached faces and excludes descriptors', () => {
  const {Face, fonts, api} = trial();
  api.begin('face');
  const bytes = new ArrayBuffer(8);
  const create = () => new Face('a', bytes);
  const first = create();
  assert.equal(create(), first);
  assert.notEqual(new Face('a', bytes, {}), first);
  assert.notEqual(new Face('b', bytes), first);
  fonts.add(first);
  const second = create();
  assert.notEqual(second, first);
  second.status = 'error';
  const third = create();
  assert.notEqual(third, second);
  new Uint8Array(bytes)[7] = 1;
  assert.notEqual(create(), third);
});

test('eviction, subclass forwarding and teardown', () => {
  const {Face, api, Native, window} = trial();
  api.begin('face');
  const bytes = new ArrayBuffer(4);
  const first = new Face('a', bytes);
  class Custom extends Face {}
  assert.ok(new Custom('a', bytes) instanceof Custom);
  new Face('b', bytes);
  new Face('c', bytes);
  assert.notEqual(new Face('a', bytes), first);
  api.stop();
  assert.equal(window.FontFace, Native);
  assert.equal(window.fontTrial, undefined);
});

test('odd sizes, changed descriptors and missing marks', () => {
  const {Face, api} = trial();
  api.begin('face');
  const bytes = new ArrayBuffer(7);
  const make = () => new Face('a', bytes);
  const first = make();
  assert.equal(make(), first);
  first.weight = 'bold';
  const second = make();
  assert.notEqual(second, first);
  new Uint8Array(bytes)[6] = 1;
  assert.notEqual(make(), second);
  assert.ok(api.report()[0].start > 0);
});
