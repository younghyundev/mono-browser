// Compile unique programs, check link status and force the first draw to finish.
// Only used in a local, isolated WebGL 2 context.
(seed => {
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 32;
  const gl = canvas.getContext('webgl2', {antialias: false, alpha: false});
  if (!gl || document.hidden) throw Error('Expected visible WebGL 2 context');
  const info = gl.getExtension('WEBGL_debug_renderer_info');
  const renderer = gl.getParameter(info ? info.UNMASKED_RENDERER_WEBGL : gl.RENDERER);
  const pixels = new Uint8Array(4);
  const vertex = `#version 300 es
    void main() {
      vec2 p = vec2(float((gl_VertexID << 1) & 2), float(gl_VertexID & 2));
      gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0);
    }`;
  function draw(index) {
    const color = 32 + ((seed + 7 * index) % 192);
    const fragment = `#version 300 es
      precision highp float;
      out vec4 outColor;
      void main() {
        float wave = sin(gl_FragCoord.x * ${seed + index}.0);
        outColor = vec4(${color}.0 / 255.0, wave * .25 + .5, .75, 1.0);
      }`;
    const start = performance.now();
    const program = gl.createProgram();
    for (const [kind, text] of [[gl.VERTEX_SHADER, vertex], [gl.FRAGMENT_SHADER, fragment]]) {
      const shader = gl.createShader(kind);
      gl.shaderSource(shader, text);
      gl.compileShader(shader);
      gl.attachShader(program, shader);
      gl.deleteShader(shader);
    }
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw Error('Program link failed');
    const linked = performance.now();
    gl.useProgram(program);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    gl.readPixels(16, 16, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, pixels);
    const end = performance.now();
    if (gl.getError() || gl.isContextLost() || Math.abs(pixels[0] - color) > 1 ||
        Math.abs(pixels[2] - 191) > 1 || pixels[3] !== 255)
      throw Error('Invalid draw');
    gl.deleteProgram(program);
    return [linked - start, end - linked];
  }
  draw(0);
  const rows = Array.from({length: 32}, (_, i) => draw(i + 1));
  if (document.hidden) throw Error('Page hidden');
  return {renderer, rows};
})
