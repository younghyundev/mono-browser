// Run in the local Orbit page. Reuse its mesh and scene sizes, without
// interposing on WebGL calls or changing the game's rendering backend.
(async () => {
  if (!navigator.gpu) throw Error('WebGPU unavailable');
  const adapter = await navigator.gpu.requestAdapter();
  if (!adapter) throw Error('No adapter');
  const device = await adapter.requestDevice();
  try {
    device.pushErrorScope('validation');
    const module = device.createShaderModule({code: `
      struct Vertex {
        @builtin(position) clip: vec4f,
        @location(0) pos: vec3f,
        @location(1) @interpolate(flat) mineral: f32,
      }
      @group(0) @binding(0) var<uniform> t: f32;
      fn rot(a: f32, p: vec2f) -> vec2f {
        return mat2x2f(cos(a), sin(a), -sin(a), cos(a)) * p;
      }
      fn hash(n: f32) -> f32 { return fract(sin(n * 37.13) * 43758.54); }
      @vertex fn vertex(@location(0) point: vec3f,
                        @builtin(instance_index) index: u32) -> Vertex {
        let i = f32(index) + 1.;
        let seed = hash(i);
        let angle = i * 2.399963 + t * .09;
        let depth = hash(i + 87.) * 95. - t * 4.;
        let z = depth - floor(depth / 95.) * 95. + 3.;
        let radius = 3.5 + 21. * hash(i + 150.);
        let xy = rot(.38 + .16 * sin(t * .28), radius * vec2f(cos(angle), sin(angle) * .52));
        let p = point * (.18 + seed * seed * .92);
        let xz = rot(t * (.2 + seed) + i, p.xz);
        let pos = vec3f(xz.x, rot(angle, vec2f(p.y, xz.y))) + vec3f(xy, -z);
        // Convert OpenGL's [-w,w] depth range to WebGPU's [0,w].
        let clip = vec4f(pos.x * .92, pos.y * 1.635, -pos.z * 1.001 - .1, -pos.z);
        return Vertex(clip, pos, hash(i + 21.));
      }
      @fragment fn fragment(v: Vertex) -> @location(0) vec4f {
        let n = normalize(cross(dpdx(v.pos), -dpdy(v.pos)));
        let diffuse = max(dot(n, normalize(vec3f(.5,.8,-.2))), 0.);
        let rim = pow(1. - clamp(dot(n, normalize(-v.pos)), 0., 1.), 3.);
        var stone = mix(vec3f(.22,.44,.64), vec3f(.52,.89,.8), v.mineral);
        if (v.mineral > .94) { stone = vec3f(1.,.56,.26); }
        let light = stone * (.14 + diffuse) + rim * vec3f(.2,.48,.59);
        return vec4f(mix(light, vec3f(.035,.066,.09), smoothstep(12.,100.,-v.pos.z)), 1.);
      }`});
    const pipeline = await device.createRenderPipelineAsync({
      layout:'auto',
      vertex:{module, entryPoint:'vertex', buffers:[{arrayStride:12,
        attributes:[{shaderLocation:0, offset:0, format:'float32x3'}]}]},
      fragment:{module, entryPoint:'fragment', targets:[{format:'rgba8unorm'}]},
      primitive:{cullMode:'back'},
      depthStencil:{format:'depth24plus', depthWriteEnabled:true, depthCompare:'less'}
    });
    const vertices = new Float32Array(verts);
    const mesh = device.createBuffer({size:vertices.byteLength, usage:GPUBufferUsage.VERTEX | GPUBufferUsage.COPY_DST});
    device.queue.writeBuffer(mesh, 0, vertices);
    const clock = device.createBuffer({size:4, usage:GPUBufferUsage.UNIFORM | GPUBufferUsage.COPY_DST});
    const group = device.createBindGroup({layout:pipeline.getBindGroupLayout(0),
      entries:[{binding:0, resource:{buffer:clock}}]});
    const rows = [];
    for (const spec of tests) {
      const [w,h,count] = spec;
      const image = device.createTexture({size:[w,h], format:'rgba8unorm',
        usage:GPUTextureUsage.RENDER_ATTACHMENT | GPUTextureUsage.COPY_SRC});
      const depth = device.createTexture({size:[w,h], format:'depth24plus',
        usage:GPUTextureUsage.RENDER_ATTACHMENT});
      const target = {colorAttachments:[{view:image.createView(), loadOp:'clear',
        clearValue:[.035,.066,.09,1], storeOp:'store'}],
        depthStencilAttachment:{view:depth.createView(), depthClearValue:1,
          depthLoadOp:'clear', depthStoreOp:'discard'}};
      const stride = Math.ceil(w * 4 / 256) * 256;
      const output = device.createBuffer({size:stride*h, usage:GPUBufferUsage.COPY_DST | GPUBufferUsage.MAP_READ});
      function render(time, readWidth, readHeight) {
        device.queue.writeBuffer(clock, 0, new Float32Array([time]));
        const encoder = device.createCommandEncoder();
        const pass = encoder.beginRenderPass(target);
        pass.setPipeline(pipeline);
        pass.setBindGroup(0, group);
        pass.setVertexBuffer(0, mesh);
        pass.draw(vertices.length / 3, count);
        pass.end();
        if (readWidth) encoder.copyTextureToBuffer({texture:image},
          {buffer:output, bytesPerRow:stride}, [readWidth, readHeight]);
        device.queue.submit([encoder.finish()]);
      }
      render(0, w, h);
      await output.mapAsync(GPUMapMode.READ);
      const block = new Uint8Array(output.getMappedRange());
      // Compare the same pose with the original WebGL shader, outside timing.
      configure(spec);
      draw(0, count);
      const ref = new Uint8Array(w*h*4);
      gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, ref);
      if (gl.isContextLost() || gl.getError()) throw Error('WebGL reference failed');
      let lit = 0, errorSum = 0, different = 0;
      for (let y=0; y<h; ++y) for (let x=0; x<w; ++x) {
        const a = y*stride+x*4, b = ((h-1-y)*w+x)*4;
        if (block[a] > 40) ++lit;
        let maxDiff = 0;
        for (let k=0; k<3; ++k) {
          const diff = Math.abs(block[a+k] - ref[b+k]);
          maxDiff = Math.max(maxDiff, diff);
          errorSum += diff;
        }
        if (maxDiff > 3) ++different;
      }
      output.unmap();
      if (lit < 1000 || lit >= w*h) throw Error('Invalid WebGPU image');
      const batches = [];
      for (let i=0; i<9; ++i) {
        const begin = performance.now();
        for (let j=0; j<12; ++j) render((i*12+j)/12, j===11 ? 1 : 0, 1);
        await output.mapAsync(GPUMapMode.READ, 0, 4);
        output.unmap();
        if (i>1) batches.push((performance.now()-begin)/12);
      }
      rows.push({spec,lit,batches,different,meanError:errorSum/(w*h*3)});
      output.destroy();
      depth.destroy();
      image.destroy();
    }
    const error = await device.popErrorScope();
    if (error) throw Error(error.message);
    return {renderer:adapter.info.vendor+' '+adapter.info.architecture, rows};
  } finally {
    device.destroy();
  }
})()
