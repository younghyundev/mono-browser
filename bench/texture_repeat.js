// Evaluate once in a disposable page. Never skip a constructor or a GL call.
function textureProbe(inputSite, limit = 64 * 1024 * 1024) {
  if (typeof inputSite !== 'string' || !/^\s*at .+:\d+:\d+\)?$/.test(inputSite))
    throw new TypeError('Expected a complete V8 caller frame');
  inputSite = inputSite.trim();
  const position = inputSite.match(/:(\d+:\d+)\)?$/)[1];
  const reference = new Map();
  let retained = 0;
  let seed = true;
  let active = false;
  let rows, undo, available;
  let entries = 0;
  let errors, unsupported, collisions;

  function record(group, view, metadata) {
    const row = rows[group] ??= {calls: 0, bytes: 0, hits: 0, hitBytes: 0,
      skipped: 0, compareMs: 0};
    const size = view.byteLength;
    const bytes = new Uint8Array(view.buffer, view.byteOffset, size);
    const key = JSON.stringify([group, group === 'input' ? row.calls : null,
      metadata, size, bytes[0], bytes[size >>> 1], bytes[size - 1]]);
    row.calls++;
    row.bytes += size;
    if (seed) {
      if (!size || retained + size > limit || entries >= 8192) {
        row.skipped++;
        return;
      }
      if (!reference.has(key)) reference.set(key, []);
      reference.get(key).push(bytes.slice());
      entries++;
      retained += size;
      return;
    }
    const start = performance.now();
    const bucket = available.get(key) || [];
    for (let j = 0; j < bucket.length; j++) {
      const saved = bucket[j];
      let i = 0;
      while (i < size && saved[i] === bytes[i]) i++;
      if (i === size) {
        row.hits++;
        row.hitBytes += size;
        bucket.splice(j, 1);
        break;
      }
    }
    row.compareMs += performance.now() - start;
  }

  function replace(object, key, wrapper) {
    const original = object[key];
    object[key] = wrapper;
    undo.push(() => {
      if (object[key] === wrapper) object[key] = original;
    });
  }

  function begin() {
    if (active) throw new Error('Already observing');
    active = true;
    rows = {};
    errors = unsupported = collisions = 0;
    available = new Map(Array.from(reference, ([k, v]) => [k, v.slice()]));
    undo = [];
    replace(window, 'DataView', new Proxy(window.DataView, {
      construct(target, args, ctor) {
        const view = Reflect.construct(target, args, ctor);
        try {
          const caller = new Error().stack?.split('\n')[2] || '';
          if (caller.match(/:(\d+:\d+)\)?$/)?.[1] === position) {
            if (caller.trim() === inputSite) record('input', view, []);
            else collisions++;
          }
        } catch {
          errors++;
        }
        return view;
      }
    }));
    for (const gl of [window.WebGLRenderingContext, window.WebGL2RenderingContext]) {
      if (!gl) continue;
      for (const [key, count] of [['texSubImage2D', 9], ['compressedTexSubImage2D', 8]]) {
        const proto = gl.prototype;
        if (!Object.hasOwn(proto, key)) continue;
        const original = proto[key];
        replace(proto, key, function (...args) {
          try {
            const pixels = args.at(-1);
            if (args.length === count && pixels instanceof Uint8Array &&
                args.slice(0, -1).every(Number.isFinite)) {
              record(key, pixels, args.slice(0, -1));
            } else unsupported++;
          } catch {
            errors++;
          }
          return Reflect.apply(original, this, args);
        });
      }
    }
  }

  function end() {
    if (!active) throw new Error('No observation');
    active = false;
    for (const restore of undo.reverse()) restore();
    available.clear();
    seed = false;
    return {retained, rows, errors, unsupported, collisions};
  }

  return {begin, end, clear() {
    if (active) end();
    reference.clear();
    entries = 0;
    retained = 0;
    seed = true;
  }};
}
