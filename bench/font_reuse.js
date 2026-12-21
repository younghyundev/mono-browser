// Disposable benchmark page only. Face mode deliberately changes object identity.
(() => {
  const Native = window.FontFace;
  const cache = new Map();
  const rows = [];
  let mode = 'native';
  const properties = ['family', 'style', 'weight', 'stretch', 'unicodeRange',
    'variant', 'featureSettings', 'variationSettings', 'display', 'ascentOverride',
    'descentOverride', 'lineGapOverride', 'sizeAdjust'];
  function equal(a, b) {
    if (a.byteLength !== b.byteLength) return false;
    const View = a.byteLength % 4 ? Uint8Array : Uint32Array;
    const x = new View(a), y = new View(b);
    for (let i = 0; i < x.length; i++) if (x[i] !== y[i]) return false;
    return true;
  }

  const proxy = new Proxy(Native, {
    construct(target, args, ctor) {
      const [name, data] = args;
      if (ctor !== proxy || args.length !== 2 || typeof name !== 'string' ||
          !(data instanceof ArrayBuffer) || !data.byteLength ||
          data.byteLength > 16 * 1024 * 1024) {
        return Reflect.construct(target, args, ctor);
      }
      const start = performance.now();
      const prior = cache.get(name);
      const match = !!prior && equal(prior.data, data);
      const detached = match && !document.fonts.has(prior.face);
      const reuse = mode === 'face' && detached && prior.face.status === 'loaded' &&
        prior.face.family === name &&
        properties.every((key, i) => prior.face[key] === prior.snapshot[i]);
      const buffer = match && mode === 'buffer' ? prior.data : data;
      const before = performance.now();
      const face = reuse ? prior.face : new Native(name, buffer);
      const end = performance.now();
      if (!prior && cache.size === 2) cache.delete(cache.keys().next().value);
      cache.set(name, {data: match ? prior.data : data.slice(0), face,
        snapshot: properties.map(key => face[key])});
      rows.push({start, ms: end - start, build: end - before, match, detached, reuse});
      return face;
    }
  });
  window.FontFace = proxy;
  window.fontTrial = {
    begin(next) {
      rows.length = 0;
      mode = next;
    },
    report() {
      const mark = performance.getEntriesByName('mono-restart-start').at(-1)?.startTime ?? 0;
      return rows.map(row => ({...row, start: row.start - mark}));
    },
    stop() {
      if (window.FontFace === proxy) window.FontFace = Native;
      cache.clear();
      delete window.fontTrial;
    }
  };
})();
