// Run in a disposable blank page. Only counts and elapsed times leave the page.
async (font64, jpeg64) => {
  const bytes = text => Uint8Array.from(atob(text), ch => ch.charCodeAt(0));
  const font = bytes(font64);
  const blob = new Blob([bytes(jpeg64)], {type: 'image/jpeg'});
  const fontBlob = new Blob([font], {type: 'font/ttf'});
  const url = URL.createObjectURL(fontBlob);
  const rows = [];
  const canvas = document.createElement('canvas');
  const ctx = canvas.getContext('2d', {willReadFrequently: true});
  let reference, glyphs, source;
  function pixels(previous) {
    const data = ctx.getImageData(0, 0, canvas.width, canvas.height).data;
    if (!data.some(Boolean) || (previous && (previous.length !== data.length ||
        !data.every((x, i) => x === previous[i])))) throw Error('Pixel mismatch');
    return data;
  }
  try {
    for (let round = 0; round < 7; round++) {
      for (const kind of (round % 2 ? ['url', 'fresh', 'bytes'] : ['bytes', 'fresh', 'url'])) {
        const link = kind === 'fresh' ? URL.createObjectURL(fontBlob) : url;
        const input = kind === 'bytes' ? font.buffer : 'url(' + link + ')';
        performance.mark('begin-' + kind);
        const start = performance.now();
        const face = new FontFace('ProbeFont', input);
        const sync = performance.now() - start;
        await face.load();
        const ms = performance.now() - start;
        performance.mark('end-' + kind);
        rows.push({kind, round, sync, ms});
        document.fonts.add(face);
        canvas.width = 512;
        canvas.height = 64;
        ctx.font = '32px ProbeFont';
        ctx.fillText('Mono ABC 0123456789', 4, 42);
        glyphs = pixels(glyphs);
        document.fonts.delete(face);
        if (kind === 'fresh') URL.revokeObjectURL(link);
      }
    }
    source = await createImageBitmap(blob);
    for (let round = 0; round < 7; round++) {
      for (const kind of (round % 2 ? ['bitmap', 'blob'] : ['blob', 'bitmap'])) {
        performance.mark('begin-' + kind);
        const start = performance.now();
        const pending = createImageBitmap(kind === 'blob' ? blob : source);
        const sync = performance.now() - start;
        const image = await pending;
        const ms = performance.now() - start;
        performance.mark('end-' + kind);
        rows.push({kind, round, sync, ms});
        canvas.width = image.width;
        canvas.height = image.height;
        ctx.drawImage(image, 0, 0);
        image.close();
        reference = pixels(reference);
      }
    }
    return {rows, width: source.width, height: source.height};
  } finally {
    source?.close();
    URL.revokeObjectURL(url);
  }
}
