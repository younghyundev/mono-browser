// bench/long-session.csv: seconds into the session, average callbacks per second, the slowest 1%
const runs = [[24,240.3,175.6],[49,239.6,145.0],[74,240.2,177.3],[98,240.0,159.2],[123,240.5,182.0],[148,239.8,161.6],[173,240.6,180.0],[198,240.2,163.6],[222,240.5,183.0],[247,240.0,165.2],[272,240.3,186.0],[297,240.4,182.9],[322,240.5,187.8],[347,239.9,160.4],[371,240.5,178.7],[396,240.0,163.2],[421,240.5,181.0],[446,239.4,139.3],[471,240.6,184.0],[495,239.5,141.0],[520,240.4,179.9],[545,239.4,143.5],[570,240.3,174.1],[595,239.8,162.2],[619,240.3,182.2],[644,240.6,185.6],[669,240.5,183.8],[694,240.5,187.3],[719,240.5,190.3],[743,239.5,150.3],[768,240.5,183.6],[793,239.8,160.3],[818,240.6,186.8],[843,239.8,160.5],[868,240.4,181.6],[892,239.3,140.1],[917,240.6,181.3],[942,239.3,142.0],[967,239.2,140.1],[992,240.5,185.6],[1016,240.0,161.6],[1041,240.3,180.9],[1066,239.4,143.3],[1091,240.5,179.9],[1116,239.9,159.1],[1140,240.2,181.7],[1165,239.3,139.0],[1190,240.4,184.1],[1215,239.9,159.4],[1240,240.4,180.1],[1264,239.8,155.6],[1289,240.4,181.8],[1314,239.8,159.1],[1339,240.4,179.1],[1364,239.3,137.9],[1389,240.4,179.1],[1413,239.0,137.8],[1438,240.6,183.6],[1463,239.9,157.4],[1488,240.3,181.4],[1513,238.9,132.8],[1537,240.4,182.9],[1562,239.7,156.0],[1587,240.5,180.2],[1612,240.6,183.8],[1637,240.5,187.3],[1661,239.9,158.0],[1686,240.6,182.9],[1711,239.3,140.3],[1736,240.4,186.8],[1761,239.2,137.5],[1785,240.4,183.6],[1810,239.5,145.8],[1835,240.4,182.9]]
const $ = (s) => document.querySelector(s)
document.documentElement.classList.add('js') // only now may the ticks and bars wait to be seen
const seen = new IntersectionObserver((list) => { for (const e of list) if (e.isIntersecting) { e.target.classList.add('go'); seen.unobserve(e.target) } }, { threshold: .5 })
document.querySelectorAll('[data-play]').forEach((el) => seen.observe(el))

const box = $('#runs'), tip = $('#tip'); let at = null, W = 0, x, H
function chart() {
  W = box.clientWidth; const small = W < 620, L = 40, R = small ? 8 : 104, r = small ? 2.5 : 4; H = small ? 240 : 340
  x = (s) => L + r + s / 1836 * (W - L - R - 2 * r); const y = (v) => H - 28 - v / 260 * (H - 40)
  box.innerHTML = `<svg viewBox="0 0 ${W} ${H}" aria-hidden="true">${[0, 60, 120, 180, 240].map((v) => `<line class="grid" x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}"/><text x="${L - 10}" y="${y(v) + 5}" text-anchor="end">${v}</text>`).join('')}${[0, 10, 20, 30].map((m) => `<text x="${x(m * 60)}" y="${H - 4}" text-anchor="${m ? 'end' : 'start'}">${m === 30 ? '30 min' : m}</text>`).join('')}<line class="at" y1="${y(260)}" y2="${y(0)}" visibility="hidden"/>${runs.map(([s, a, l]) => `<circle class="low" cx="${x(s)}" cy="${y(l)}" r="${r - .5}"/><circle class="avg" cx="${x(s)}" cy="${y(a)}" r="${r}"/>`).join('')}${small ? '' : `<text class="name" x="${W - R + 12}" y="${y(240) + 5}">Average</text><text class="name" x="${W - R + 12}" y="${y(181) + 5}">Slowest 1%</text>`}</svg>`
  show(at)
}
const say = (n) => { const [, a, l] = runs[n]; return `Run ${n + 1}: ${a.toFixed(1)} average, ${l.toFixed(1)} slowest 1%` }
function show(n) {
  at = n; const line = box.querySelector('.at'), on = n !== null; line.setAttribute('visibility', on ? 'visible' : 'hidden'); tip.textContent = on ? say(n) : ''
  if (on) { line.setAttribute('x1', x(runs[n][0])); line.setAttribute('x2', x(runs[n][0])) }
  box.setAttribute('aria-valuenow', (n ?? 0) + 1); box.setAttribute('aria-valuetext', say(n ?? 0))
}
for (const [k, v] of Object.entries({ role: 'slider', tabindex: 0, 'aria-label': 'Run', 'aria-valuemin': 1, 'aria-valuemax': runs.length })) box.setAttribute(k, v)
const pointed = (e) => { const p = e.clientX - box.getBoundingClientRect().left; let n = 0; runs.forEach((v, i) => { if (Math.abs(x(v[0]) - p) < Math.abs(x(runs[n][0]) - p)) n = i }); if (n !== at) show(n) }
box.onpointermove = (e) => { if (e.pointerType === 'mouse') pointed(e) }
box.onclick = pointed
box.onpointerleave = (e) => { if (e.pointerType === 'mouse' && document.activeElement !== box) show(null) }
box.onfocus = () => { if (at === null && box.matches(':focus-visible')) show(0) }
box.onkeydown = (e) => { const n = { ArrowRight: (at ?? -1) + 1, ArrowUp: (at ?? -1) + 1, ArrowLeft: (at ?? 1) - 1, ArrowDown: (at ?? 1) - 1, Home: 0, End: runs.length - 1 }[e.key]; if (n !== undefined) { e.preventDefault(); show(Math.min(runs.length - 1, Math.max(0, n))) } }
box.onblur = () => show(null)
new ResizeObserver(() => { if (box.clientWidth !== W) chart() }).observe(box)

// bench/mac-presets.csv, medians of two runs each
const sets = [['120.5', '1904 × 1071'], ['239.9', '1584 × 891'], ['240.5', '1264 × 711']], picks = [...document.querySelectorAll('.sets button')], frames = document.querySelectorAll('.frames i')
function choose(n) { picks.forEach((b, i) => { b.setAttribute('aria-checked', i === n); b.tabIndex = i === n ? 0 : -1; frames[i].classList.toggle('on', i === n) }); $('#rate').textContent = sets[n][0]; $('#px').textContent = sets[n][1] }
picks.forEach((b, i) => { b.disabled = false; b.onclick = () => choose(i); b.onkeydown = (e) => { const d = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key]; if (d) { e.preventDefault(); const n = (i + d + 3) % 3; choose(n); picks[n].focus() } } })
choose(1)
