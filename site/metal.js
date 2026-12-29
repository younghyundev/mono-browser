import { M } from './logo.js'
const canvas = document.querySelector('#metal'), hero = canvas.parentElement, title = hero.querySelector('h1'), still = matchMedia('(prefers-reduced-motion: reduce)')
const gl = canvas.getContext('webgl2', { antialias: false, alpha: false, powerPreference: 'high-performance' })
// The outline of the M in units of its own height, centred.
const pts = M.map(([x, y]) => [(x - 818) / 562, (380 - y) / 562])
const frag = `#version 300 es
precision highp float; out vec4 o; uniform vec2 size; uniform vec4 place; uniform vec2 turn, lamp; uniform float time; uniform sampler2D a; uniform vec2 pt[${M.length}];
const vec3 paper=vec3(.890,.898,.910);
float outline(vec2 p){float d=dot(p-pt[0],p-pt[0]),s=1.;for(int i=0,j=${M.length - 1};i<${M.length};j=i,i++){vec2 e=pt[j]-pt[i],w=p-pt[i],q=w-e*clamp(dot(w,e)/dot(e,e),0.,1.);d=min(d,dot(q,q));bvec3 c=bvec3(p.y>=pt[i].y,p.y<pt[j].y,e.x*w.y>e.y*w.x);if(all(c)||all(not(c)))s=-s;}return s*sqrt(d);}
float solid(vec3 p){float d=outline(p.xy)+.02,k=1.-clamp(-d,0.,.2)/.2;float h=.035+.15*sqrt(1.-k*k*.985);vec2 w=vec2(d,abs(p.z)-h);return (min(max(w.x,w.y),0.)+length(max(w,0.))-.02)*.55;}
mat3 rot(vec2 t){float c=cos(t.x),s=sin(t.x),d=cos(t.y),e=sin(t.y);return mat3(c,0,-s,0,1,0,s,0,c)*mat3(1,0,0,0,d,e,0,-e,d);}
vec3 room(vec3 r,float soft){
  float u=atan(r.x,r.z)/6.2832+.5,v=.5-asin(clamp(r.y,-1.,1.))/3.1416;
  vec2 at=vec2(fract(u*1.35+.1),clamp(v*1.1-.05,0.,1.));vec3 art=textureLod(a,at,soft).rgb;
  float top=smoothstep(.12,.62,r.y),strip=(1.-smoothstep(.0,.05,abs(r.y-.2-.12*r.x)-.05)),floor_=(1.-smoothstep(-.6,-.05,r.y));
  vec3 c=mix(vec3(.10,.105,.115),vec3(.97,.98,1.),top);c=mix(c,vec3(1.),strip*.9);c=mix(c,vec3(.60,.615,.64),floor_);
  float win=(1.-smoothstep(.05,.7,abs(r.y+.06)))*smoothstep(-.55,.3,r.z);return mix(c,art*1.7+.015,win*.9);}
vec4 metal(vec2 q,mat3 m){
  vec3 ro=transpose(m)*vec3(0,0,4.2),rd=transpose(m)*normalize(vec3(q,-4.2));float t=3.3,d=1.;
  for(int i=0;i<90;i++){d=solid(ro+rd*t);if(d<.0007||t>5.2)break;t+=d;}
  if(d>.004)return vec4(0);
  vec3 p=ro+rd*t;vec2 e=vec2(.006,0);vec3 n=normalize(vec3(solid(p+e.xyy)-solid(p-e.xyy),solid(p+e.yxy)-solid(p-e.yxy),solid(p+e.yyx)-solid(p-e.yyx)));
  n=normalize(n+.05*vec3(sin(p.y*6.+time*.6+p.x*3.),cos(p.x*5.-time*.5+p.y*2.),0.));
  vec3 r=m*reflect(rd,n),to=normalize(vec3(lamp,1.15)-m*p);float f=pow(1.-max(dot(-rd,n),0.),4.);vec3 c=room(r,1.2);c=mix(c*vec3(.96,.975,1.),vec3(1.),f*.4);
  c*=.6+.4*smoothstep(-.02,.045,solid(p+n*.07)-.012);float near=max(dot(r,to),0.);c*=.86+.3*max(dot(m*n,to),0.);c+=vec3(1.,.99,.97)*(pow(near,90.)*1.5+pow(near,14.)*.3);return vec4(c/(1.+max(c-.8,0.)*.5),1.);}
void main(){
  vec2 uv=(gl_FragCoord.xy-.5*size)/size.y;vec3 col=paper;float fade=length(uv-vec2(0.,.12));float edge=smoothstep(-.5,-.3,uv.y);col+=edge*(.055*(1.-smoothstep(.0,.85,fade))-.03*smoothstep(.3,1.1,fade));
  vec2 q=(uv-place.xy)/place.z;mat3 m=rot(turn);col+=edge*.05*exp(-2.2*dot(q-lamp,q-lamp));vec2 shift=clamp(lamp*.11,-.2,.2);
  if(abs(q.x)<1.75&&abs(q.y)<1.25){
    float sh=outline(q+shift+vec2(.03,.05));col*=1.-.28*(1.-smoothstep(-.22,.26,sh));
    vec4 sum=vec4(0);float px=1./(size.y*place.z);int n=int(place.w);
    for(int k=0;k<n;k++){vec2 o_=n==1?vec2(0):n==2?(k==0?vec2(.25):vec2(-.25)):vec2(k==0||k==3?.125:-.125,k<2?.375:-.375)+vec2(k==1?-.25:k==0?0.:k==2?.0:.25,0.);sum+=metal(q+o_*px,m);}
    sum/=float(n);col=col*(1.-sum.a)+sum.rgb;}
  float g=fract(sin(dot(gl_FragCoord.xy,vec2(12.98,78.23)))*43758.5)-.5;o=vec4(col+g*.012*edge,1.);}`
function shader(type, src) { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); return s }
// The Blue Chrome start screen with its own white M taken out, so that the metal reflects only the scene. Without it, a dark blue.
let scene = null
async function loadScene() {
  const img = new Image(); img.src = 'orbit.jpg'; await img.decode()
  const c = document.createElement('canvas'), x = c.getContext('2d'), side = img.width * .31; c.width = 1024; c.height = 512
  x.drawImage(img, 0, 0, side, img.height, 0, 0, 512, 512); x.drawImage(img, img.width - side, 0, side, img.height, 512, 0, 512, 512); scene = c
}
let where = null, dpr = 1, stale = true, seen = true, frame = 0, place = [0, .145, .43]
/** Everything that lives on the graphics card: made at the start, and again when the browser gives a lost card back. */
function build() {
  const program = gl.createProgram(); gl.attachShader(program, shader(gl.VERTEX_SHADER, '#version 300 es\nvoid main(){vec2 p=vec2(gl_VertexID%2,gl_VertexID/2)*4.-1.;gl_Position=vec4(p,0,1);}')); gl.attachShader(program, shader(gl.FRAGMENT_SHADER, frag)); gl.linkProgram(program)
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) return
  gl.useProgram(program); const at = {}; where = (n) => at[n] ??= gl.getUniformLocation(program, n); gl.uniform2fv(where('pt'), pts.flat()); gl.uniform1i(where('a'), 0)
  gl.bindTexture(gl.TEXTURE_2D, gl.createTexture()); if (scene) gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, scene); else gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array([8, 14, 52, 255]))
  gl.generateMipmap(gl.TEXTURE_2D); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.MIRRORED_REPEAT); stale = true; wake()
}

let look = [0, 0], aim = [0, 0], lamp = [-.55, .5], spin = 0, push = 0, grip = null, met = false, last = 0, slow = 0, cap = innerWidth < 760 ? 1.5 : 1.75
const clamp = (v, most) => Math.min(most, Math.max(-most, v))
/** Fits the picture to the hero. The M stands above the title, however little room a low window leaves: x, y and size in heights of the picture. */
function fit() {
  const w = canvas.clientWidth, h = canvas.clientHeight, wide = w / h, free = title.offsetTop / h, size = Math.max(.08, Math.min(.43, wide / 2.5 * .86, (free - 70 / h) * .86))
  dpr = Math.min(devicePixelRatio, cap); canvas.width = w * dpr; canvas.height = h * dpr; place = [0, Math.max(wide < .9 ? .17 : .145, .5 - free + size * .6), size]; stale = false
}
/** Draws only while the hero is on the screen: once when motion is reduced, else on every frame. */
function wake() { if (!frame && where && seen && !document.hidden) frame = requestAnimationFrame(draw) }
function draw(now) {
  frame = 0; if (!where || !seen) return
  if (stale) fit()
  const calm = still.matches, dt = Math.min(.05, (now - last) / 1000), wide = canvas.width / canvas.height; last = now
  if (calm) { look = [0, 0]; lamp = [-.55, .5]; spin = push = 0 } else {
    for (const i of [0, 1]) look[i] += (aim[i] - look[i]) * Math.min(1, dt * 5)
    if (grip === null) { spin += push * dt; push *= Math.exp(-dt * 2.4); spin *= Math.exp(-dt * 1.1) } spin = clamp(spin, 1.25)
    const goal = met ? [(aim[0] * wide / 2 - place[0]) / place[2], (-aim[1] / 2 - place[1]) / place[2]] : [-.55 + Math.sin(now / 1900) * .5, .5 + Math.cos(now / 2500) * .2]; for (const i of [0, 1]) lamp[i] += (goal[i] - lamp[i]) * Math.min(1, dt * 7)
  }
  gl.viewport(0, 0, canvas.width, canvas.height); gl.uniform2f(where('size'), canvas.width, canvas.height); gl.uniform4f(where('place'), ...place, dpr < 1.4 ? 4 : 2); gl.uniform2f(where('turn'), -.26 + look[0] * .62 + spin + (calm ? 0 : Math.sin(now / 2600) * .07), .1 + look[1] * .36); gl.uniform2f(where('lamp'), ...lamp); gl.uniform1f(where('time'), calm ? 0 : now / 1000); gl.drawArrays(gl.TRIANGLES, 0, 3); hero.classList.add('live')
  if (calm) return
  if (dt > .03) { if (++slow > 40 && cap > .8) { cap -= .35; slow = 0; stale = true } } else slow = Math.max(0, slow - 1)
  wake()
}
addEventListener('pointermove', (e) => {
  if (still.matches || !where || !seen) return
  if (e.pointerType === 'mouse') { met = true; aim = [clamp((e.clientX / canvas.clientWidth - .5) * 2, 1), clamp(((e.clientY + scrollY) / canvas.clientHeight - .5) * 2, 1)] }
  else if (grip?.id === e.pointerId) { const d = (e.clientX - grip.x) / innerWidth * 3.4, gone = Math.max(1, e.timeStamp - grip.at) / 1000; spin += d; push = push * .6 + d / gone * .4; grip = { id: grip.id, x: e.clientX, at: e.timeStamp } }
})
addEventListener('pointerdown', (e) => { if (e.isPrimary && e.pointerType !== 'mouse' && e.target.closest('.hero') && !e.target.closest('a, button')) { grip = { id: e.pointerId, x: e.clientX, at: e.timeStamp }; push = 0 } })
for (const t of ['pointerup', 'pointercancel']) addEventListener(t, (e) => { if (grip?.id === e.pointerId) { if (e.timeStamp - grip.at > 90) push = 0; grip = null } })
if (gl) {
  canvas.addEventListener('webglcontextlost', (e) => { e.preventDefault(); where = null; hero.classList.remove('live') })
  canvas.addEventListener('webglcontextrestored', build)
  const moved = new ResizeObserver(() => { stale = true; wake() }); moved.observe(hero); moved.observe(title) // the title moves when its typeface arrives
  new IntersectionObserver(([e]) => { seen = e.isIntersecting; wake() }).observe(hero)
  document.addEventListener('visibilitychange', wake); still.addEventListener('change', wake)
  loadScene().catch(() => {}).then(() => { if (!gl.isContextLost()) build() })
}
