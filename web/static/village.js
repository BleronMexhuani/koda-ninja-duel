// The main screen: a village seen from the hill opposite. Every building is a door to one part of the game.
// The picture comes from art/village.py; a map beside it says which building a point belongs to and how far away it is.
import { $ } from "./ui.js";
import { fileAt } from "./at.js";
const PLACES = ["", "fight", "techniques", "training", "wardrobe", "rewards", "shop", "ranking", "workshop"];
// where the signs hang, and what the eye goes to when somebody walks in
const SIGN = { fight: [.5, .643], techniques: [.4275, .205], training: [.288, .497], wardrobe: [.826, .635], rewards: [.700, .512], shop: [.196, .637], ranking: [.609, .333], workshop: [.873, .490] };
const DOOR = { fight: [.5, .80], techniques: [.4275, .42], training: [.288, .60], wardrobe: [.82, .78], rewards: [.70, .60], shop: [.196, .78], ranking: [.609, .45], workshop: [.868, .60] };
const calm = matchMedia("(prefers-reduced-motion: reduce)");

/* ---------- the camera the picture was taken with, for everything that moves in it ---------- */
const EYE = [0, -80, 30], AIM = [0, 12, 15.5], TAN = Math.tan(Math.PI / 6), WIDE = 16 / 9;
const F = (d => { const l = Math.hypot(...d); return d.map(x => x / l); })(AIM.map((x, i) => x - EYE[i])), UP = [0, -F[2], F[1]];
function project(p) { const d = p.map((x, i) => x - EYE[i]), z = d[1] * F[1] + d[2] * F[2], y = d[1] * UP[1] + d[2] * UP[2]; return [.5 + d[0] / (z * TAN * 2), .5 - y / (z * TAN * 2) * WIDE, z]; }
const near = z => 1 - (z - 25) / 160;

const WALKS = [
  [[-46, -11.2, 0], [-14.5, -11.2, 0]], [[46, -12.6, 0], [14.6, -12.6, 0]], [[-34, 10.6, 5], [-6, 10.4, 5], [6, 10.8, 5], [34, 10.4, 5]], [[-12.6, -25, 0], [-12.6, -3.6, 0], [-3, -3.4, 0]], [[12.4, -3.6, 0], [12.6, -25, 0]],
  [[1.7, -3.2, 0], [1.7, -2.7, 0], [1.7, 6.3, 5], [1.7, 11, 5], [1.4, 16.5, 5], [1.4, 26.8, 11], [8, 28.6, 11]], [[-1.7, 28.4, 11], [-1.6, 26.8, 11], [-1.6, 16.5, 5], [-1.8, 9.4, 5], [-26, 9.6, 5]], [[-16, 28.6, 11], [22, 28.4, 11]],
];

const QUAD = "attribute vec2 p; varying vec2 q; void main(){ q = vec2(p.x * .5 + .5, .5 - p.y * .5); gl_Position = vec4(p, 0., 1.); }";
const BACK = `precision highp float; varying vec2 q; uniform sampler2D pic, map, far; uniform vec4 view; uniform vec2 par, px; uniform float t, pick, lit, dusk, haze;
float h(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float n(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(h(i), h(i + vec2(1., 0.)), f.x), mix(h(i + vec2(0., 1.)), h(i + vec2(1., 1.)), f.x), f.y); }
float fbm(vec2 p){ return n(p) * .5 + n(p * 2.1 + 7.) * .27 + n(p * 4.3 + 3.) * .15 + n(p * 8.7) * .08; }
float is(vec2 u){ return step(abs(texture2D(map, u).r * 255. - pick * 15.94), 5.); }
void main(){
  vec2 u = view.xy + q * view.zw; u += par * (texture2D(far, u).g - .45); u += par * (texture2D(far, view.xy + q * view.zw + par * .3).g - .45) * .15;
  vec3 c = texture2D(pic, u).rgb; if (u.y < .02) c = mix(c, (texture2D(pic, vec2(.15, .004)).rgb + texture2D(pic, vec2(.5, .004)).rgb + texture2D(pic, vec2(.85, .004)).rgb) / 3., smoothstep(.02, -.03, u.y)); float d = 1. - texture2D(far, u).g, l = dot(c, vec3(.3, .59, .11));
  float warm = smoothstep(.10, .34, c.r - c.b) * smoothstep(.50, .80, l); c *= 1. + warm * (.05 + dusk * .07) * (n(vec2(t * 2.6, floor(u.x * 60.) * 7. + floor(u.y * 40.))) * 2. - 1.);
  c *= 1. - (1. - dusk) * .20 * smoothstep(.50, .72, fbm(vec2(u.x * 2.4 - t * .012, u.y * 3.8 + t * .004))) * step(d, .98);
  vec3 air = mix(vec3(.86, .92, 1.), vec3(.86, .62, .64), dusk); float m = fbm(vec2(u.x * 5. - t * .022, u.y * 13. + sin(t * .05))); c = mix(c, air, haze * smoothstep(.45, .80, m) * smoothstep(.52, .88, d) * smoothstep(.985, .93, d) * .55);
  if (pick > .5) { float in_ = is(u), e = 0.; for (int i = 0; i < 12; i++) { float a = float(i) * .5236; e += is(u + vec2(cos(a), sin(a)) * px * (i / 2 * 2 == i ? 3. : 1.8)); } e /= 12.;
    c = mix(c, c * 1.22 + vec3(.05, .032, .008), in_ * lit); c = mix(c, vec3(1., .84, .42), smoothstep(.05, .45, e) * (1. - in_) * lit); }
  vec2 v = q - .5; c *= 1. - dot(v, v) * .34; gl_FragColor = vec4(c, 1.); }`;
const BITS_V = `attribute vec4 a; attribute vec4 b; uniform vec4 view; uniform vec2 par, res; varying vec4 vb; varying vec2 at; varying float dep; varying float size_;
void main(){ vec2 u = a.xy - par * (a.z - .45); vec2 s = (u - view.xy) / view.zw; gl_Position = vec4(s.x * 2. - 1., 1. - s.y * 2., 0., 1.); float size = a.w / view.w * res.y; gl_PointSize = size; vb = b; at = a.xy; dep = a.z; size_ = size; }`;
// b: kind (0 a person, 1 a petal, 2 a bird), then which one, how it is turned, and how much of it shows
const BITS_F = `precision highp float; uniform sampler2D folk, far; uniform float dusk; uniform vec4 view; uniform vec2 res; varying vec4 vb; varying vec2 at; varying float dep; varying float size_;
void main(){ vec2 g = gl_PointCoord; vec4 c;
  if (vb.x < .5) { vec2 m = vec2((g.x - .5) / .6 + .5, g.y); if (m.x < 0. || m.x > 1.) discard; float row = floor(abs(vb.z) + .5) - 1.; if (vb.z < 0.) m.x = 1. - m.x; c = texture2D(folk, vec2((vb.y + m.x) / 8., (row + m.y) / 3.));
    vec2 w = at + (g - vec2(.5, .95)) * size_ / res * view.zw; if (texture2D(far, w).g > dep + .016) discard; c.rgb = mix(c.rgb, c.rgb * vec3(.80, .56, .54), dusk); }
  else if (vb.x < 1.5) { vec2 r = g - .5; float s = sin(vb.z), k = cos(vb.z); r = vec2(r.x * k - r.y * s, r.x * s + r.y * k); r.y /= .35 + .65 * abs(sin(vb.z * .7 + vb.y)); float e = length(r * vec2(1., 1.6)); c = vec4(vb.y < .5 ? vec3(1., .74, .82) : vec3(.93, .38, .14), 1.) * smoothstep(.42, .32, e); }
  else { vec2 r = (g - .5) * 2.; float w = abs(r.x), y = r.y + (1. - w) * vb.z * w * 1.3 - w * vb.z * .5; c = vec4(vec3(.10, .11, .15), 1.) * smoothstep(.11 * (1.15 - w), .02, abs(y)) * step(w, .95); }
  c *= vb.w; if (c.a < .02) discard; gl_FragColor = c; }`;

let cv, gl, back, bits, quad, buf, tex = {}, when = "", on = false, onPick = () => {}, last = 0, t = 0, raf = 0, hover = 0, lit = 0, shown = 0;
let moved = false, hint = 1, pan = .5, panV = 0, panT = null, zoom = 1, aim = [.5, .5], mouse = [0, 0], par = [0, 0], fly = null, view = [0, 0, 1, 1];

function program(v, f) { const p = gl.createProgram(); for (const [k, s] of [[gl.VERTEX_SHADER, v], [gl.FRAGMENT_SHADER, f]]) { const o = gl.createShader(k); gl.shaderSource(o, s); gl.compileShader(o); if (!gl.getShaderParameter(o, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(o)); gl.attachShader(p, o); }
  gl.linkProgram(p); const u = {}; for (let i = 0; i < gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS); i++) { const n = gl.getActiveUniform(p, i).name; u[n] = gl.getUniformLocation(p, n); } return { p, u }; }
const image = src => new Promise((ok, no) => { const i = new Image(); i.onload = () => i.decode().then(() => ok(i), () => ok(i)); i.onerror = () => no(new Error(src)); i.src = fileAt(src); });
function texture(img, sharp, alpha) { const x = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, x); gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, !!alpha); gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img);
  for (const [k, v] of [[gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE], [gl.TEXTURE_MIN_FILTER, sharp ? gl.NEAREST : gl.LINEAR], [gl.TEXTURE_MAG_FILTER, sharp ? gl.NEAREST : gl.LINEAR]]) gl.texParameteri(gl.TEXTURE_2D, k, v); return x; }

/* ---------- getting ready ---------- */
const hour = () => { const q = new URLSearchParams(location.search).get("hour"); return q === null ? new Date().getHours() : +q; };
export function init(pick) {
  onPick = pick; cv = $("village"); gl = cv.getContext("webgl", { antialias: false, alpha: false, powerPreference: "high-performance" }); if (!gl) return;
  build(); cv.addEventListener("webglcontextlost", e => { e.preventDefault(); cancelAnimationFrame(raf); tex = {}; when = ""; }); cv.addEventListener("webglcontextrestored", () => { build(); if (on) load().catch(console.error); });
  const id = e => { const r = cv.getBoundingClientRect(), u = [view[0] + (e.clientX - r.left) / r.width * view[2], view[1] + (e.clientY - r.top) / r.height * view[3]]; return near_(u); };
  let grab = null; // dragging works everywhere, on the signs too
  const down = e => { if (fly?.go) return; grab = { x: e.clientX, y: e.clientY, pan, far: 0, last: e.clientX, at: performance.now() }; panT = null; panV = 0; hint = 0; };
  for (const n of [cv, ...document.querySelectorAll(".signs button")]) n.addEventListener("pointerdown", down);
  addEventListener("pointermove", e => { if (!on) return; if (e.pointerType === "mouse") mouse = [e.clientX / innerWidth - .5, e.clientY / innerHeight - .5]; if (!grab) { if (e.target === cv && e.pointerType === "mouse") point(id(e)); return; }
    grab.far = Math.max(grab.far, Math.abs(e.clientX - grab.x)); if (roam() <= 0) return; const now = performance.now(), dx = e.clientX - grab.last; pan = grab.pan - (e.clientX - grab.x) / cv.clientWidth * view[2]; panV = panV * .6 - dx / cv.clientWidth * view[2] / Math.max(.004, (now - grab.at) / 1000) * .4; grab.last = e.clientX; grab.at = now; });
  addEventListener("pointerup", e => { const g = grab; grab = null; if (!on || !g) return; moved = g.far >= 9; if (performance.now() - g.at > 90) panV = 0; if (!moved && e.target === cv) { const i = id(e); if (i) enter(PLACES[i]); } }); addEventListener("pointercancel", () => { grab = null; }); cv.addEventListener("pointerleave", () => point(0));
  for (const [n, d] of [["goLeft", -1], ["goRight", 1]]) $(n).addEventListener("click", () => { hint = 0; panT = (panT ?? pan) + d * view[2] * .72; });
  for (const b of document.querySelectorAll(".signs button")) { const i = PLACES.indexOf(b.dataset.tab); b.addEventListener("click", e => { if (moved && e.detail) return; enter(b.dataset.tab); }); b.addEventListener("pointerenter", () => point(i)); b.addEventListener("pointerleave", () => point(0)); b.addEventListener("focus", () => { if (!b.matches(":focus-visible")) return; point(i); if (roam() > 0) panT = SIGN[b.dataset.tab][0]; }); b.addEventListener("blur", () => point(0)); }
}
function build() { back = program(QUAD, BACK); bits = program(BITS_V, BITS_F); quad = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, quad); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW); buf = gl.createBuffer(); }
let grid = null; // the map once more, for asking what is under the pointer
const near_ = u => { if (!grid) return 0; const x = Math.floor(u[0] * grid.width), y = Math.floor(u[1] * grid.height); if (x < 0 || y < 0 || x >= grid.width || y >= grid.height) return 0; const v = Math.round(grid.data[(y * grid.width + x) * 4] / 15.94); return v < PLACES.length ? v : 0; };
function point(i) { if (i) hover = i; want = i ? 1 : 0; cv.style.cursor = i ? "pointer" : roam() > 0 ? "grab" : ""; for (const b of document.querySelectorAll(".signs button")) b.classList.toggle("lit", i > 0 && b.dataset.tab === PLACES[i]); } let want = 0;

let loading = null;
async function load() {
  const w = time(); if (w === when && tex.pic) return; if (loading) return loading;
  const need = Math.max(innerWidth, innerHeight * WIDE) * Math.min(2, devicePixelRatio || 1), small = matchMedia("(pointer: coarse)").matches || (window.KodaEngine?.quality ?? 3) < 2, size = small ? "-m" : need > 2700 ? "" : "-m";
  loading = (async () => { const get = [image(`img/village-${w}${size}.webp`)]; if (!tex.map) get.push(image("img/village-map.webp"), image("img/villagers.webp")); const [pic, map, folk] = await Promise.all(get); if (gl.isContextLost()) return;
    if (map) { tex.map = texture(map, true); tex.far = texture(map); tex.folk = texture(folk, false, true); const c = document.createElement("canvas"); c.width = 640; c.height = 360; const x = c.getContext("2d", { willReadFrequently: true }); x.imageSmoothingEnabled = false; x.drawImage(map, 0, 0, 640, 360); grid = x.getImageData(0, 0, 640, 360); }
    if (tex.pic) gl.deleteTexture(tex.pic); tex.pic = texture(pic); when = w; })();
  try { await loading; } finally { loading = null; }
}

/* ---------- coming and going ---------- */
export const time = () => hour() >= 7 && hour() < 17 ? "day" : "dusk";
export const ready = () => gl ? load() : Promise.resolve();
export async function open(from) {
  if (on) return; on = true; cv.hidden = false; await ready().catch(e => console.error("village", e)); if (!on) return;
  if (from && DOOR[from] && !calm.matches) { aim = DOOR[from]; if (roam() > 0) pan = aim[0]; fly = { a: 2.3, b: 1, t: 0, d: .7 }; zoom = 2.3; } else { zoom = 1; fly = null; }
  shown = 0; last = performance.now(); cancelAnimationFrame(raf); raf = requestAnimationFrame(frame);
}
export function close() { on = false; cancelAnimationFrame(raf); if (cv) cv.hidden = true; point(0); lit = 0; fly = null; }
function enter(tab) {
  if (fly?.go) return; if (calm.matches) { onPick(tab); return; } aim = DOOR[tab]; if (roam() > 0) panT = aim[0]; point(PLACES.indexOf(tab)); fly = { a: zoom, b: 2.3, t: 0, d: .46, go: () => onPick(tab) }; document.querySelector(".hub").classList.add("going");
}

/* ---------- every picture ---------- */
const tall = () => cv.clientHeight > cv.clientWidth * 1.2 ? 1.16 : 1, roam = () => { const s = cv.clientWidth / cv.clientHeight / WIDE * tall(); return s < 1 ? 1 - s : 0; }; // how much of the picture lies outside the screen
const petals = Array.from({ length: 46 }, (_, i) => ({ x: Math.random() * 1.2, y: Math.random(), s: .5 + Math.random(), a: Math.random() * 6, k: i % 2, z: Math.random() }));
const folk = WALKS.flatMap((w, i) => Array.from({ length: i === 2 || i === 0 || i === 1 ? 3 : 2 }, (_, j) => { const seg = w.slice(1).map((p, k) => Math.hypot(...p.map((x, m) => x - w[k][m]))); return { w, seg, len: seg.reduce((a, b) => a + b, 0), at: Math.random() * 200, v: (.95 + Math.random() * .5) * (j % 2 ? -1 : 1), who: (i * 3 + j * 5) % 8 }; }));
const birds = Array.from({ length: 7 }, (_, i) => ({ dx: Math.abs(i - 3) * -.011 + Math.random() * .004, dy: (i - 3) * .010, f: Math.random() * 6 }));
function walkers(out) {
  for (const m of folk) { let s = ((m.at + t * m.v) % (m.len * 2) + m.len * 2) % (m.len * 2), dir = Math.sign(m.v); const edge = Math.min(1, Math.min(s % m.len, m.len - s % m.len) / 1.2); if (s > m.len) { s = m.len * 2 - s; dir = -dir; } let k = 0; while (k < m.seg.length - 1 && s > m.seg[k]) s -= m.seg[k++];
    const a = m.w[k], b = m.w[k + 1], f = s / m.seg[k], p = a.map((x, i) => x + (b[i] - x) * f), [u, v, z] = project(p), dx = (b[0] - a[0]) * dir, dy = (b[1] - a[1]) * dir, face = Math.abs(dx) > Math.abs(dy) * .8 ? (dx > 0 ? 2 : -2) : dy > 0 ? 3 : 1, tall = 2.25 / (z * TAN * 2) * WIDE;
    out.push(u, v - tall * (.45 + .012 * Math.abs(Math.sin(t * 5.2 + m.at))), near(z), tall, 0, m.who, face, edge); }
}
function frame(now) {
  if (!on) return; raf = requestAnimationFrame(frame); if (document.hidden) { last = now; return; }
  const dt = Math.min(.05, (now - last) / 1000), w = cv.clientWidth, h = cv.clientHeight; last = now; t += dt; if (!w || !tex.pic) return;
  const q = window.KodaEngine?.quality ?? 3, r = Math.min(devicePixelRatio || 1, q > 3 ? 2 : q > 1 ? 1.6 : 1.25), W = Math.round(w * r), H = Math.round(h * r); if (cv.width !== W || cv.height !== H) { cv.width = W; cv.height = H; }
  if (fly) { fly.t = Math.min(1, fly.t + dt / fly.d); const e = fly.go ? fly.t * fly.t * (3 - 2 * fly.t) : 1 - (1 - fly.t) ** 3; zoom = fly.a + (fly.b - fly.a) * e; if (fly.t >= 1) { const go = fly.go; fly = null; if (go) { go(); return; } } }
  const up = tall(), s = w / h / WIDE * up, free = roam(); if (free > 0) { if (panT !== null) { pan += (panT - pan) * Math.min(1, dt * 6); } else { pan += panV * dt; panV *= Math.exp(-dt * 3); if (hint && !calm.matches) pan = .5 + Math.sin(Math.max(0, t - .9) * 1.1) * .05 * Math.exp(-t * .35); } pan = Math.min(1 - s / 2, Math.max(s / 2, pan)); } else pan = .5;
  const vw = Math.min(1, s) / zoom * .985, vh = (s < 1 ? up : 1 / s) / zoom * .985, k = 1 - 1 / zoom, cx = pan + (aim[0] - pan) * k / (1 - 1 / 2.3) * .92, low = s > 1 ? .5 + (1 - 1 / s) * .28 : 1 - up / 2, cy = low + (aim[1] - low) * k / (1 - 1 / 2.3) * .92;
  const still = calm.matches ? 0 : 1; par[0] += (mouse[0] * -.020 * still + Math.sin(t * .22) * .0016 * still - par[0]) * Math.min(1, dt * 4); par[1] += (mouse[1] * -.012 * still - par[1]) * Math.min(1, dt * 4);
  view = [Math.min(1 - vw, Math.max(0, cx - vw / 2)), Math.min(1 - vh, Math.max(1 - up, cy - vh / 2)), vw, vh]; lit += (want - lit) * Math.min(1, dt * 12); shown = Math.min(1, shown + dt * 2.2);
  const evening = when === "dusk" ? 1 : 0; gl.viewport(0, 0, W, H); gl.disable(gl.BLEND); gl.useProgram(back.p); const u = back.u; [["pic", 0, tex.pic], ["map", 1, tex.map], ["far", 2, tex.far]].forEach(([n, i, x]) => { gl.activeTexture(gl.TEXTURE0 + i); gl.bindTexture(gl.TEXTURE_2D, x); gl.uniform1i(u[n], i); });
  gl.uniform4fv(u.view, view); gl.uniform2f(u.par, par[0], par[1]); gl.uniform2f(u.px, view[2] / w, view[3] / h); gl.uniform1f(u.t, t); gl.uniform1f(u.pick, lit > .01 ? hover : 0); gl.uniform1f(u.lit, lit); gl.uniform1f(u.dusk, evening); gl.uniform1f(u.haze, .8);
  gl.bindBuffer(gl.ARRAY_BUFFER, quad); gl.enableVertexAttribArray(0); gl.bindAttribLocation(back.p, 0, "p"); const p = gl.getAttribLocation(back.p, "p"); gl.enableVertexAttribArray(p); gl.vertexAttribPointer(p, 2, gl.FLOAT, false, 0, 0); gl.drawArrays(gl.TRIANGLES, 0, 3);
  const out = []; walkers(out);
  if (still) { for (const b of birds) { const x = (t * .012 + .1) % 1.7 - .3 + b.dx; out.push(x, .085 + b.dy + Math.sin(t * .3) * .006, .02, .013, 2, 0, Math.sin(t * 7 + b.f) * .9, .8); }
    for (const m of petals) { m.y += dt * (.022 + .020 * m.s); m.x -= dt * (.018 + .012 * Math.sin(t * .8 + m.a)); m.a += dt * (1 + m.s); if (m.y > 1.04 || m.x < -.05) { m.y = -.04; m.x = Math.random() * 1.25; } out.push(m.x, m.y, .45 + m.z * .6, .007 + m.s * .0065, 1, m.k, m.a, .92); } }
  gl.useProgram(bits.p); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, tex.folk); gl.uniform1i(bits.u.folk, 0); gl.uniform1i(bits.u.far, 2); gl.uniform4fv(bits.u.view, view); gl.uniform2f(bits.u.par, par[0], par[1]); gl.uniform2f(bits.u.res, W, H); gl.uniform1f(bits.u.dusk, evening);
  gl.bindBuffer(gl.ARRAY_BUFFER, buf); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(out), gl.DYNAMIC_DRAW); for (const [n, o] of [["a", 0], ["b", 16]]) { const l = gl.getAttribLocation(bits.p, n); gl.enableVertexAttribArray(l); gl.vertexAttribPointer(l, 4, gl.FLOAT, false, 32, o); } gl.drawArrays(gl.POINTS, 0, out.length / 8);
  $("goLeft").hidden = !(free > 0) || view[0] < .03; $("goRight").hidden = !(free > 0) || view[0] + view[2] > .97;
  const fade = fly?.go ? 1 - Math.min(1, fly.t * 2.5) : fly ? Math.max(0, fly.t * 2 - 1) : shown;
  for (const b of document.querySelectorAll(".signs button")) { const [x, y] = SIGN[b.dataset.tab], d = .45, X = (x - par[0] * (d - .45) - view[0]) / view[2] * w, Y = (y - view[1]) / view[3] * h; b.style.transform = `translate(${X.toFixed(1)}px,${Y.toFixed(1)}px) translate(-50%,-100%)`; b.style.opacity = fade; }
}
