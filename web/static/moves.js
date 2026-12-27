// Choreography for every technique. Each function receives the stage tools (S)
// and the move (m): caster a, main target d, all targets ds, hits and heals.
import * as THREE from "./vendor/three.module.js";
import { liquid, clearIce, dreadGate, lerp, petal, frost } from "./forms.js";
import { NOISE, rnd, pick, clamp, smooth, easeOut, easeIn, v3, col, TAU } from "./fx.js";
import { surfaceMaterial, kindOf } from "./look.js";
import { GREAT, stroke } from "./greats.js";
import { LEGEND } from "./legends.js";
import { RARE } from "./rares.js";
import { GENJUTSU } from "./genjutsu.js";

const FIRE = ["#ff6a1f", "#ffb347", "#ff3d1a", "#ffe1a0"];
const up = (v, y) => v.clone().setY(y);
const ground = f => v3(f.pos.x, .04, f.pos.z);
const mid = fs => fs.reduce((s, f) => s.add(f.pos), v3()).multiplyScalar(1 / fs.length);

// A projectile that carries a mesh or just particles from one point to another
function fly(S, from, to, d, { obj, arc = 0, side = 0, trail, ease = u => u, spin }) {
  const a = from.clone(), dir = v3().subVectors(to, from), perp = v3(-dir.z, 0, dir.x).normalize(), p = a.clone(), prev = a.clone();
  if (obj) { obj.position.copy(a); S.scene.add(obj); }
  S.fx.item({ m: obj, dur: d, step: (it, dt, u) => { const e = ease(clamp(u, 0, 1)); prev.copy(p); p.copy(a).addScaledVector(dir, e); p.y += arc * 4 * e * (1 - e); p.addScaledVector(perp, side * 4 * e * (1 - e)); if (obj) { obj.position.copy(p); spin?.(obj, dt); } trail?.(p, v3().subVectors(p, prev), dt); } });
  return S.wait(d);
}
const gather = (S, at, c, d, r = 1.1, n = 3) => S.fx.item({ dur: d, step: () => { const p = at(); for (let i = 0; i < n; i++) { const o = v3(rnd(-1, 1), rnd(-1, 1), rnd(-1, 1)).normalize().multiplyScalar(r * rnd(.6, 1)); S.fx.emit({ kind: 1, x: p.x + o.x, y: p.y + o.y, z: p.z + o.z, vx: -o.x * 3.6, vy: -o.y * 3.6, vz: -o.z * 3.6, life: .26, size: .10, c: pick(c), gain: 1.7 }); } S.fx.emit({ x: p.x, y: p.y, z: p.z, life: .1, size: .34, size1: .1, c: c[0], alpha: .28 }); } });
const aura = (S, f, c, d, n = 3) => S.fx.item({ dur: d, step: () => { for (let i = 0; i < n; i++) { const a = rnd(0, TAU), r = rnd(.55, .95); S.fx.emit({ x: f.pos.x + Math.cos(a) * r, y: rnd(0, .3), z: f.pos.z + Math.sin(a) * r - .15, vy: rnd(1.6, 4), life: rnd(.3, .6), size: rnd(.10, .26), c: pick(c), gain: 1.2, alpha: .7 }); } } });
// What a nature looks like while somebody draws strength from it
const BREATH = { fire: "#ff9a3c", wind: "#9ff5e0", storm: "#9fc0ff", water: "#6fd4ff", earth: "#e8b46a" }, DEEP = { fire: "#ff3a08", wind: "#1fae9a", storm: "#5a4bff", water: "#1a6bff", earth: "#a05a1c" };
function stir(S, a, el, k) {
  const q = rnd(0, TAU), r = rnd(.55, 1.0), p = v3(a.pos.x + Math.cos(q) * r, .06, a.pos.z + Math.sin(q) * r), fx = S.fx;
  if (el === "fire") { p.z = a.pos.z - .15 - .55 * Math.abs(Math.sin(q)); fx.fire(p, 1 + Math.round(3 * k), { r: .25, s: .35 + .35 * k, up: 2 + 2 * k, life: .5 }); }
  else if (el === "storm") { const h = p.clone().setY(rnd(.6, 1.9) * k + .2); fx.bolt(p, h.lerp(a.chest(), .35), { c: "#9fc0ff", w: .02 + .02 * k, d: .12, amp: .14, branches: 1, seg: 4 }); }
  else if (el === "water") for (let i = 0; i < 4; i++) fx.emit({ x: p.x + rnd(-.2, .2), y: .05, z: p.z + rnd(-.2, .2), vy: rnd(1.2, 2.8) * (.5 + k), swirl: 3, cx: a.pos.x, cz: a.pos.z, life: rnd(.5, .9), size: rnd(.05, .11), size1: .04, c: pick(["#6fd4ff", "#e4fbff"]), gain: 1.4 });
  else if (el === "wind") for (let i = 0; i < 2; i++) fx.emit({ kind: 3, x: p.x, y: rnd(.1, .8), z: p.z, vy: rnd(1, 2.4), swirl: 6, cx: a.pos.x, cz: a.pos.z, life: rnd(.7, 1.1), size: rnd(.07, .13), size1: .06, spin: 7, gain: 1, c: pick(["#8fd8a8", "#d8f5e8", "#e0a04a"]) });
  else { const n = el === "earth" ? 4 : 1; for (let i = 0; i < n; i++) fx.emit({ kind: 4, solid: el === "earth", x: p.x + rnd(-.2, .2), y: .05, z: p.z + rnd(-.2, .2), vy: rnd(.7, 2) * (.6 + .6 * k), life: rnd(.7, 1), size: el === "earth" ? rnd(.12, .30) : rnd(.05, .10), size1: el === "earth" ? .12 : .05, spin: rnd(-6, 6), gain: 1, c: pick(el === "earth" ? ["#8c6a48", "#6b4e34", "#c29a68"] : ["#8c8592", "#6b6673"]) }); }
}

// Seal, sigil and title card shared by every cast technique
// Openings differ from technique to technique: which side the camera takes, how low and how near
const OPENING = [{ side: 1, dist: 2.35, h: .72 }, { side: .55, dist: 2.0, h: 1.42 }, { side: 1.25, dist: 2.6, h: .45 }, { side: .8, dist: 1.8, h: 1.05 }];
// These are announced with the caster's face
const GRAND = new Set(["warlord", "ashcolossus", "dawnguardian", "starfall", "tidewyrm", "mountainfist", "voidlotus", "thunderhawk", "crowstorm", "nightmaregate", "dawnbow", "lastbell", "skydrums", "sunspear", "wheel"]);
async function cast(S, m, c, { d = .62, big = false, clip = "seal", hands = big } = {}) {
  if (big && GRAND.has(m.ev.move)) { const { a } = m; S.letterbox(true); S.G.dimT = .5; a.play(a.monk && clip === "seal" ? "m_raise" : clip, { loop: true, fade: .08 }); aura(S, a, c, 1.1, 2); await S.cutin(a, c[0], m.name()); S.closeup(a, OPENING[m.ev.move.length % OPENING.length]); S.fx.sigil(a.pos, c[0], 2.2, 1); S.fx.light(a.chest().add(v3(a.dir * .9, .3, 1.1)), c[0], 6, .5); gather(S, () => a.hand(), c, .4, 1.5); S.lines(a.chest(), .7); S.sfx("charge"); await S.wait(.42); return; }
  const { a } = m, signs = !a.monk && clip === "seal", angle = OPENING[[...m.ev.move].reduce((n, x) => n + x.charCodeAt(0), 0) % OPENING.length]; hands = hands && signs; if (signs) d = Math.max(d, .81); a.play(a.monk && clip === "seal" ? "m_raise" : clip, { loop: true, fade: .08 }); S.sfx("charge"); if (hands && !big) S.handshot(a); S.fx.sigil(a.pos, c[0], big ? 2.2 : 1.35, d + (big ? .9 : .5));
  if (big) { S.letterbox(true); if (hands) S.handshot(a, { side: angle.side > 1 ? -1 : 1 }); else S.closeup(a, angle); S.title(m.name(), c[0]); S.G.dimT = .6; aura(S, a, c, d, 2); S.fx.light(a.chest().add(v3(a.dir * .9, .3, 1.1)), c[0], 6, d); }
  gather(S, () => a.hand(), c, d, big ? 1.5 : 1);
  for (let i = 0; i < 3; i++) { if (!a.monk && clip === "seal") { S.sfx("seal"); const p = a.hand(); S.fx.ring(p, c[0], .26, .20, { w: .04, gain: 1.1 }); S.fx.flare(p, c[0], .34, .12); } if (i === 2 && hands) S.closeup(a, { cut: true, ...angle }); if (i === 2 && big) S.lines(a.chest(), .7); await S.wait(i === 2 && hands ? d / 3 + .16 : d / 3); }
}

// How each weapon fights: reach, its combination, the two moments that count, when the blade cuts air, and what else happens
const gust = (S, a, d, c) => { const dir = v3(d.pos.x - a.pos.x, 0, d.pos.z - a.pos.z).normalize(); for (const [r, w, k] of [[1.5, .7, .3], [1.15, .5, -.35]]) S.fx.arc(d.chest().addScaledVector(dir, -.5), dir, c, { r, w, spin: k, d: .34, gain: .9 }); S.fx.spray(d.chest(), 14, { kind: 3, c: ["#c2452a", "#d98a34"], s0: 1.5, s1: 5, size: .1, life: 1.1, grav: 1, spin: 8, gain: 1 }); };
const STYLE = {
  katana:    { far: 1.35, rate: 1.12, clip: "k_hit", at: [.29, .76], cut: [[.20, .47], [.62, .90]] },
  odachi:    { far: 1.60, rate: 1.08, clip: "o_hit", at: [.43, 1.09], cut: [[.32, .64], [.86, 1.16]], also: (S, a, d, last) => { if (last) { const g = up(d.pos, .04).lerp(up(a.pos, .04), .35); S.fx.shock(g, "#d8c8b0", 2.2); S.fx.puff(g.clone().setY(.15), 10, ["#a59c92", "#c8bfae"], .8); S.fx.spray(g.clone().setY(.1), 14, { kind: 4, solid: true, c: ["#7d766c", "#a59c92"], s0: 2, s1: 6, up: 2, size: .12, life: .9, grav: 13, floor: true, spin: 9, gain: 1 }); S.sfx("rock"); S.shake(.14); } } },
  daggers:   { far: 1.05, rate: 1.10, clip: "d_hit", at: [.18, .71], also: () => {}, nick: [.32, .42], cut: [[.09, .48], [.60, .80]] },
  fan:       { far: 1.30, rate: 1.12, clip: "f_hit", at: [.34, 1.01], cut: [[.22, .46], [.50, .84], [.86, 1.08]], burst: "wind", c: "#c9fff6", also: (S, a, d, last) => { if (last) gust(S, a, d, "#c9fff6"); } },
  scythe:    { far: 1.60, rate: 1.10, clip: "s_hit", at: [.44, 1.20], cut: [[.32, .98], [1.02, 1.40]], also: (S, a, d, last) => { if (last) S.fx.cut(d.chest().add(v3(-.25, .95, .1)), d.chest().add(v3(.15, -.95, .1)), "#e9ddff", { w: .12, d: .3 }); } },
  staff:     { far: 1.45, rate: 1.10, clip: "m_hit", at: [.51, .84], cut: [[.05, .58], [.76, .92]], burst: "bolt", c: "#8fc8ff" },
  ringstaff: { far: 1.45, rate: 1.10, clip: "m_hit", at: [.51, .84], cut: [[.05, .58], [.76, .92]], c: "#ffe0a0" },
};
// A long scaly body, laid along a path ring by ring (0 tail, N neck), with an optional fin on its back; and the wet skin of the sculpted heads
const SUN = "vA = normalize((viewMatrix * vec4(-.35, .80, .48, 0.)).xyz)";
function scaly(N, M, L, { fin = false, rows = 74, round = 16 } = {}) {
  const R = M + 1, K = R + (fin ? 2 : 0), n = (N + 1) * K, geo = new THREE.BufferGeometry(), pos = new Float32Array(n * 3), nor = new Float32Array(n * 3), uv = new Float32Array(n * 2), idx = [], C = k => ({ value: new THREE.Vector3(...L[k]) });
  for (let i = 0; i <= N; i++) for (let j = 0; j < K; j++) { const k = i * K + j; uv.set([i / N, j <= M ? j / M : 2 + (j - R)], k * 2); if (i < N && j !== M && j !== R + 1) idx.push(k, k + K, k + 1, k + 1, k + K, k + K + 1); }
  geo.setAttribute("position", new THREE.BufferAttribute(pos, 3)); geo.setAttribute("normal", new THREE.BufferAttribute(nor, 3)); geo.setAttribute("uv", new THREE.BufferAttribute(uv, 2)); geo.setIndex(idx);
  const mat = new THREE.ShaderMaterial({ transparent: true, side: THREE.DoubleSide, uniforms: { uT: { value: 0 }, uDeep: C("deep"), uMid: C("mid"), uEdge: C("edge"), uBelly: C("belly"), uRun: C("run"), uRim: C("rim"), uFin: C("fin") }, vertexShader: `varying vec2 vU; varying vec3 vN, vV, vA; void main(){ vU = uv; vec4 mv = modelViewMatrix * vec4(position,1.); vN = normalize(normalMatrix * normal); ${SUN}; vV = normalize(-mv.xyz); gl_Position = projectionMatrix * mv; }`,
    fragmentShader: `varying vec2 vU; varying vec3 vN, vV, vA; uniform float uT; uniform vec3 uDeep, uMid, uEdge, uBelly, uRun, uRim, uFin; void main(){
      if (vU.y > 1.5) { float v = vU.y - 2., x = vU.x * 30., q = fract(x), top = mix(1., .38, pow(q, .7)) * smoothstep(0., .06, vU.x); if (v > top) discard; float ray = smoothstep(.16, .0, abs(q - .06 - v * .10)), rim = smoothstep(top - .16, top, v); gl_FragColor = vec4(mix(uDeep * 2.2, uFin, v) + ray * uFin * .45 + rim * (uFin + .24), .62 + .35 * max(ray, rim)); return; }
      vec3 V = normalize(vV), W = normalize(vN); if (dot(W, V) < 0.) W = -W; float belly = smoothstep(.115, .085, abs(vU.y - .75)), row = vU.x * ${rows.toFixed(1)}; vec2 s = vec2(row, vU.y * ${round.toFixed(1)}); s.x += mod(floor(s.y), 2.) * .5; vec2 q = fract(s) - .5; float r = length(vec2(q.x * .9 + .22, q.y)), sc = smoothstep(.62, .30, r), edge = smoothstep(.10, .0, abs(r - .52));
      W = normalize(W + (dFdx(r) * vec3(1., 0., 0.) + dFdy(r) * vec3(0., 1., 0.)) * -2.2 * (1. - belly)); float f = 1. - max(dot(W, V), 0.), lit = max(dot(W, vA), 0.), spec = pow(max(dot(W, normalize(V + vA)), 0.), 70.), run = pow(.5 + .5 * sin(vU.x * 46. - uT * 13. + sin(vU.y * 12.56 + uT * 2.) * 1.8), 7.);
      vec3 c = mix(uDeep, uMid, sc * (.22 + .95 * lit)); c += edge * uEdge * (.20 + lit); c = mix(c, uBelly * (.30 + .75 * lit) * (.62 + .38 * smoothstep(.05, .30, abs(fract(row * .5) - .5))), belly);
      c += run * uRun * (1. - belly) + spec * vec3(1.1, 1.25, 1.3) + pow(f, 3.4) * uRim; gl_FragColor = vec4(c, .97); }` });
  const mesh = new THREE.Mesh(geo, mat); mesh.frustumCulled = false;
  return { mesh, ring(i, P, X, Y, T, r, up = 0) {
    const o0 = i * K; for (let j = 0; j <= M; j++) { const q = j / M * TAU, ca = Math.cos(q), sa = Math.sin(q), o = (o0 + j) * 3, x = X.x * ca + Y.x * sa, y = X.y * ca + Y.y * sa, z = X.z * ca + Y.z * sa; nor[o] = x; nor[o + 1] = y; nor[o + 2] = z; pos[o] = P.x + x * r; pos[o + 1] = P.y + y * r; pos[o + 2] = P.z + z * r; }
    if (fin) for (let j = 0; j < 2; j++) { const o = (o0 + R + j) * 3, e = r * .90 + j * up, l = j * -.16; nor[o] = X.x; nor[o + 1] = X.y; nor[o + 2] = X.z; pos[o] = P.x + Y.x * e + T.x * l; pos[o + 1] = P.y + Y.y * e + T.y * l; pos[o + 2] = P.z + Y.z * e + T.z * l; }
  }, show(t) { mat.uniforms.uT.value = t; geo.attributes.position.needsUpdate = geo.attributes.normal.needsUpdate = true; } };
}
const wetSkin = (rim = "vec3(.10, .36, .56)") => new THREE.ShaderMaterial({ vertexShader: `attribute vec4 color; varying vec4 vC; varying vec3 vN, vV, vA; void main(){ vC = vec4(color.rgb * color.rgb, color.a * 255.); vec4 mv = modelViewMatrix * vec4(position,1.); vN = normalize(normalMatrix * normal); ${SUN}; vV = normalize(-mv.xyz); gl_Position = projectionMatrix * mv; }`,
  fragmentShader: `varying vec4 vC; varying vec3 vN, vV, vA; void main(){ if (abs(vC.a - 8.) < .5) { gl_FragColor = vec4(vC.rgb * 3.2, 1.); return; } vec3 V = normalize(vV), W = normalize(vN); if (dot(W, V) < 0.) W = -W; float f = 1. - max(dot(W, V), 0.), lit = max(dot(W, vA), 0.); vec3 c = vC.rgb * (.30 + 1.05 * lit); c += pow(max(dot(W, normalize(V + vA)), 0.), 60.) * vec3(1., 1.15, 1.2) * .8 + pow(f, 3.4) * ${rim}; gl_FragColor = vec4(c, 1.); }` });
const headOf = (parts, mat) => { const g = new THREE.Group(); for (const p of parts) { p.material = mat; p.castShadow = false; g.add(p); } return g; };
// The camera on the eyes, and the eyes lighting up: a glow around each one and a thin streak across it
function eyeShot(S, a) { const f = v3(Math.sin(a.yaw), 0, Math.cos(a.yaw)), h = a.bone("head"), p = h.clone().add(v3(0, .085, 0)); S.shot(p.clone().addScaledVector(f, 1.25).add(v3(f.z * -.18, .0, f.x * .18)), p, { cut: true, fov: 13, k: 1.4 }); S.cam.posT.addScaledVector(f, -.30); }
function eyes(S, a, c, d) { const g = new THREE.Group(), E = [0, 1, 0, 1].map(() => { const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: S.fx.glow_, color: new THREE.Color(c).multiplyScalar(2.2), blending: THREE.AdditiveBlending, depthWrite: false, depthTest: false, transparent: true })); s.userData.shared = true; g.add(s); return s; }), q = new THREE.Quaternion(); S.fx.mesh(g, d, (it, dt, u) => { a.bones.head.getWorldQuaternion(q); E.forEach((s, i) => { const at = a.doll?.eyes?.[i % 2]; (at ? s.position.copy(at) : s.position.set((i % 2 ? 1 : -1) * .031, .106, .108)).multiplyScalar(a.scale).applyQuaternion(q).add(a.bone("head")); const k = easeOut(it.t * 4) * Math.min(1, (1 - u) * 4); const f = 1 + .15 * Math.sin(it.t * 20); if (i < 2) s.scale.set(.046 * k * f, .026 * k, 1); else s.scale.set(.105 * k * f, .009 * k, 1); }); }); }
let moonTex; // pale seas and craters
function moonMap() {
  if (moonTex) return moonTex; const n = 512, c = document.createElement("canvas"); c.width = c.height = n; const g = c.getContext("2d"); g.fillStyle = "#e9eef6"; g.fillRect(0, 0, n, n); let s = 7; const R = () => (s = s * 16807 % 2147483647) / 2147483647;
  const blob = (x, y, r, col) => { const q = g.createRadialGradient(x, y, 0, x, y, r); q.addColorStop(0, col); q.addColorStop(.7, col); q.addColorStop(1, "rgba(150,162,186,0)"); g.fillStyle = q; g.beginPath(); g.arc(x, y, r, 0, 7); g.fill(); };
  for (let i = 0; i < 26; i++) blob(110 + R() * 230, 90 + R() * 250, 26 + R() * 62, "rgba(150,162,186,.16)"); for (let i = 0; i < 90; i++) { const x = R() * n, y = R() * n, r = 2 + R() * R() * 17; blob(x, y, r, "rgba(158,168,190,.32)"); g.strokeStyle = "rgba(255,255,255,.5)"; g.lineWidth = 1.2; g.beginPath(); g.arc(x, y, r * .8, 2.4, 5.2); g.stroke(); }
  moonTex = new THREE.CanvasTexture(c); moonTex.colorSpace = THREE.SRGBColorSpace; return moonTex;
}
const crackle = (S, at, c, d) => S.fx.item({ dur: d, step: it => { if (it.t > (it.n || 0)) { it.n = it.t + .045; const p = at(); S.fx.bolt(p, p.clone().add(v3(rnd(-.8, .8), rnd(-1.1, .8), rnd(-.6, .6))), { c, w: .03, d: .09, amp: .16, branches: 1, seg: 3 }); S.fx.light(p, c, 6, .1); } } });
const glowMat = (c, i) => { const m = surfaceMaterial({ scale: 3 }); m.emissive.set(c); m.emissiveIntensity = i; m.userData.shared = true; return m; };

export { scaly, wetSkin, headOf, up, ground, mid, fly, gather, aura, cast, eyeShot, eyes, crackle, glowMat, gust, moonMap };
const POTIONS = { riceball: ["#fff3d6", "#9ff0b8"], embertea: ["#ff9a3c", "#ffd98a"], willowsalve: ["#8ff0c4", "#d8fff0"], stonebun: ["#d9a766", "#f3d9ae"], swifttonic: ["#8ff0d0", "#ffffff"], wardcharm: ["#c9a6ff", "#ffe08a"] };
export const MOVES = {
  ...GREAT, ...LEGEND, ...RARE, ...GENJUTSU,
  /* ---------- steel ---------- */
  // Two hits with whatever the fighter carries, inside one flowing combination
  async strike(S, m) {
    const { a, d } = m, W = STYLE[kindOf(a.wears.weapon)] || STYLE.katana, c = W.c && !a.stance ? W.c : a.edgeColour(), r = W.rate; S.over(a, d, { k: 4 }); await a.dash(a.near(d, W.far)); S.on(d, { dist: 4.1, k: 7 });
    const done = a.play(W.clip, { fade: .07, rate: r, hold: true }), T = [];
    W.cut.forEach(([from, to], i) => T.push([from - .01, () => { a.swing((to - from) / r, W.c ? c : null, i === W.cut.length - 1 ? 1.4 : 1.05); S.sfx("whoosh"); }]));
    for (const t of W.nick || []) T.push([t, () => { if (m.hits.some(h => !h.done && !h.miss)) { S.fx.spray(d.chest(), 7, { kind: 1, c: ["#ffffff", "#ffd48a"], s0: 3, s1: 8, size: .07, life: .22, gain: 2.2 }); S.sfx("star", .4); d.jolt = .07; } }]);
    W.at.forEach((t, i) => T.push([t, () => {
      const last = i === 1; if (m.hits.some(h => !h.done && !h.miss)) { S.fx.burst(d.chest(), W.burst || "impact", last ? .95 : .55); S.fx.spray(d.chest(), last ? 18 : 9, { kind: 1, c: ["#ffffff", c], s0: 3, s1: 11, size: .08, life: .3, gain: 2 }); if (W.burst !== "wind") S.sfx("star"); if (last) S.hitstop(.05); }
      W.also?.(S, a, d, last); m.hit({ kind: last ? "stagger" : "hurt", soft: !last });
    }]));
    T.sort((x, y) => x[0] - y[0]); let at = 0; for (const [t, go] of T) { if (t > at) { await S.wait((t - at) / r); at = t; } go(); }
    await done.catch(() => {}); a.idle(.12); S.wide(); await a.goHome();
  },
  async staff(S, m) {
    const { a, d } = m; S.over(a, d, { k: 4 }); await a.dash(a.near(d, 1.35)); S.on(d, { dist: 4.2, k: 7 });
    const an = a.play("m_swing", { fade: .06 }); await S.wait(.36); S.fx.burst(d.chest(), "void", .8); S.sfx("whoosh"); m.hit(); await an; S.wide(); await a.goHome();
  },
  // Three throws; the camera rides behind the hand, then waits beside the target
  async shuriken(S, m) {
    const { a, d } = m, fl = [], far = a.pos.distanceTo(d.pos); S.shot(v3(a.pos.x - a.dir * 1.7, 1.55, a.pos.z + 3.5), v3(a.pos.x + a.dir * far * .40, 1.12, d.pos.z), { cut: true, fov: 40, k: 4 });
    for (let i = 0; i < 3; i++) {
      a.play("throw", { fade: .05, rate: 1.75, from: i ? .06 : 0 }); await S.wait((i ? .20 : .26) * .72); if (i === 2) { S.shot(v3(d.pos.x + d.dir * 2.6, 1.05, d.pos.z + 2.7), v3(d.pos.x + d.dir * .3, 1.25, d.pos.z), { cut: true, fov: 38 }); S.lines(d.chest(), .6); }
      for (let j = 0; j < 3; j++) {
        const o = S.prop("Shuriken"), t = d.chest().add(v3(0, (j - 1) * .26 + rnd(-.06, .06), (j - 1) * .16)), lead = j === 1; o.scale.setScalar((lead ? 1.75 : 1.35) * m.k); if (lead) S.sfx("star");
        const p = fly(S, a.hand(), t, .30 + (lead ? 0 : .03), { obj: o, arc: .05, side: (i - 1) * .16 + (j - 1) * .13, spin: (x, dt) => { x.rotation.z -= dt * 46; x.rotation.x = .45; }, trail: (q, v, dt) => { const k = dt > 0 ? 1 / dt : 0; S.fx.emit({ kind: 1, x: q.x, y: q.y, z: q.z, vx: v.x * k * .55, vy: v.y * k * .55, vz: v.z * k * .55, life: .15, size: lead ? .15 : .09, c: "#dfeaff", gain: 1.6, alpha: .8 }); } });
        if (lead) fl.push(p.then(() => { S.fx.burst(d.chest(), "impact", .40); S.fx.spray(d.chest(), 9, { kind: 1, c: ["#ffffff", "#ffd48a"], s0: 4, s1: 10, size: .08, life: .25, gain: 2.4 }); m.hit({ soft: true }); }));
      }
      await S.wait(.17);
    }
    await Promise.all(fl); await S.wait(.4);
  },
  async mirage(S, m) {
    const { a, d } = m, n = m.hits.length || 5, c = a.look.glow; await cast(S, m, [c, "#ffffff"], { big: true, d: .7 });
    S.fx.puff(a.chest().setY(.6), 24); S.sfx("smoke"); a.root.visible = false; S.shot(v3(d.pos.x - d.dir * 1.2, 1.5, d.pos.z + 5.2), v3(d.pos.x, 1.0, d.pos.z), { k: 9, fov: 38 });
    S.fx.item({ dur: 4, step: () => m.over !== true, done: () => { a.root.visible = true; } });
    await S.wait(.18);
    for (let i = 0; i < n; i++) {
      const last = i === n - 1, ang = -.4 + i * 2.35, g = a.ghost(pick([c, a.look.glow2])), R = 3.0, from = v3(d.pos.x + Math.cos(ang) * R, 0, d.pos.z + Math.sin(ang) * R), to = v3(d.pos.x - Math.cos(ang) * R * .8, 0, d.pos.z - Math.sin(ang) * R * .8);
      g.g.position.copy(from); g.g.rotation.y = Math.atan2(to.x - from.x, to.z - from.z); g.play(last ? "kick" : pick(["slash", "run", "punch"]), false, 1.7);
      S.fx.item({ m: g.g, dur: .42, keep: true, step: (it, dt, u) => { g.mixer.update(dt); g.g.position.lerpVectors(from, to, smooth(u)); g.mat.opacity = .75 * Math.sin(Math.PI * clamp(u, .05, 1)); S.fx.emit({ x: g.g.position.x, y: rnd(.3, 1.6), z: g.g.position.z, life: .22, size: .4, c, alpha: .5 }); }, done: () => g.mat.dispose() });
      S.sfx("dash"); await S.wait(.17);
      const at = d.chest(), sl = v3(rnd(-1, 1), rnd(-.7, .7), 0).normalize().multiplyScalar(1.5); S.fx.cut(at.clone().sub(sl), at.clone().add(sl), c, { w: .16 * m.k, d: .26 }); S.fx.burst(at, "impact", last ? 1.2 : .55); m.hit({ soft: !last });
      if (last) S.flash("#fff", .35); await S.wait(last ? .3 : .10);
    }
    m.over = true; a.pos.copy(a.home); a.root.visible = true; S.fx.puff(a.chest().setY(.6), 18); a.idle(0); S.G.dimT = 0; S.letterbox(false); S.wide(); await S.wait(.35);
  },

  async blades(S, m) {
    const { a, d } = m, c = [a.look.glow, "#dfe9ff"], n = m.hits.length || 6, B = [], x = v3(), Y = v3(0, 1, 0); await cast(S, m, c, { big: true, d: .55 });
    a.play("summon", { fade: .08, hold: true }); S.shot(v3(a.pos.x + a.dir * 3.3, 1.0, a.pos.z + 3.2), v3(a.pos.x, 1.65, a.pos.z), { cut: true, fov: 46 }); S.cam.posT.z += .9; S.cam.k = 1.2; S.sfx("star");
    for (let i = 0; i < 24; i++) {
      const outer = i >= 11, u = outer ? (i - 11) / 12 : i / 10, q = (u - .5) * 3.7, r = (outer ? 2.15 : 1.45) * m.k, o = S.prop("Blade"), rad = v3(0, Math.cos(q), Math.sin(q)), at = v3(a.pos.x - a.dir * (outer ? .75 : .45), 1.15 + rad.y * r, a.pos.z + rad.z * r);
      const b = { o, at, rest: new THREE.Quaternion().setFromUnitVectors(Y, rad).multiply(new THREE.Quaternion().setFromAxisAngle(Y, Math.PI / 2)), aim: 0, t0: S.G.time + i * .014, fly: null }; B.push(b);
      S.fx.mesh(o, 6, () => { const k = easeOut((S.G.time - b.t0) * 3.2); if (b.fly) return; o.position.copy(b.at).addScaledVector(rad, (1 - k) * -1.0); o.scale.setScalar(Math.max(.01, k * 1.05)); x.subVectors(d.chest(), b.at).normalize(); o.quaternion.copy(b.rest).slerp(new THREE.Quaternion().setFromUnitVectors(Y, x), smooth(b.aim)); });
      if (i % 3 === 0) S.fx.spray(at, 5, { kind: 0, c, s0: .3, s1: 1.4, size: .14, life: .5, grav: 0 });
    }
    await S.wait(.85); S.fx.item({ dur: .28, step: (it, dt, u) => B.forEach(b => { b.aim = u; }) }); S.sfx("whoosh"); await S.wait(.30); a.play("cast", { from: .1, fade: .05 }); S.G.dimT = .25; S.shot(v3(d.pos.x + d.dir * 2.4, 1.2, d.pos.z + 4.6), v3(d.pos.x + d.dir * .8, 1.25, d.pos.z), { cut: true, fov: 42 });
    const order = B.map((_, i) => i).sort(() => Math.random() - .5), per = Math.ceil(B.length / n);
    for (let k = 0; k < B.length; k++) {
      const b = B[order[k]], hitNow = (k + 1) % per === 0 || k === B.length - 1, t = d.chest().add(v3(0, rnd(-.55, .55), rnd(-.3, .3))), from = b.at.clone(), dir = v3().subVectors(t, from).normalize(); b.fly = 1; b.o.quaternion.setFromUnitVectors(Y, dir);
      S.fx.item({ dur: .16, step: (it, dt, u) => { b.o.position.lerpVectors(from, t, u); S.fx.emit({ x: b.o.position.x, y: b.o.position.y, z: b.o.position.z, life: .18, size: .2, c: "#dfe9ff", alpha: .5 }); }, done: () => { b.o.visible = false; S.fx.spray(t, 6, { c: ["#ffffff", "#ffd48a"], s0: 2, s1: 6, size: .12, life: .3 }); if (hitNow) { S.fx.burst(t, "impact", .6); S.sfx("star"); m.hit({ soft: k < B.length - 1 }); } } });
      await S.wait(.05);
    }
    await S.wait(.7);
  },
  async moonslash(S, m) {
    const { a, d } = m, c = "#dbe8ff"; S.letterbox(true); S.title(m.name(), "#9fc0ff"); S.G.dimT = .93; S.sfx("void"); S.skyOrb(0); a.play("stagger", { fade: .15, rate: .5 });
    const moon = new THREE.Group(), disc = new THREE.Mesh(new THREE.CircleGeometry(8.6, 96), new THREE.MeshBasicMaterial({ map: moonMap(), color: new THREE.Color(.95, 1.0, 1.12), fog: false, transparent: true })), halo = new THREE.Sprite(new THREE.SpriteMaterial({ map: S.fx.glow_, color: new THREE.Color(.10, .16, .34), blending: THREE.AdditiveBlending, depthWrite: false, transparent: true, fog: false })); halo.userData.shared = true; halo.scale.setScalar(36); moon.add(halo, disc); disc.position.z = .1;
    let out = 1; S.fx.mesh(moon, 5, (it, dt, u) => { const k = easeOut(it.t * 1.1); moon.position.set(0, -5 + 9.8 * k, -21); disc.material.opacity = halo.material.opacity = Math.min(1, it.t * 3) * out; });
    S.shot(v3(0, .62, 7.2), v3(0, 1.55, 0), { cut: true, fov: 47 }); S.cam.posT.z = 6.3; S.cam.k = .8; S.fx.item({ dur: 1.2, step: () => { for (let i = 0; i < 2; i++) S.fx.emit({ x: rnd(-6, 6), y: rnd(.1, 4), z: rnd(-3, 2), vy: rnd(.1, .4), life: 1.2, size: rnd(.04, .1), c, gain: 2 }); } });
    await S.wait(1.15); const from = a.chest(), to = v3(d.pos.x - d.dir * 1.5, 0, d.pos.z); S.sfx("dash"); a.play("slash", { fade: .02, rate: 2.2 }); await a.move(to, .09, u => u, 0, .75);
    S.fx.cut(from.setY(1.1), v3(to.x + a.dir * 1.2, 1.1, to.z), c, { w: .10, d: 1.0 }); S.hitstop(.10); a.play("guard", { loop: true, fade: .1 }); await S.wait(.62);
    for (const [r, w, g, k] of [[2.9, 1.5, "#5f8dff", .8], [2.8, .9, c, 1.4]]) S.fx.arc(d.chest().add(v3(-a.dir * 1.2, -.1, .5)), v3(a.dir, 0, 0), g, { r: r * m.k, w, spin: .55, d: .55, gain: k, sweep: 2.9 }); S.impact(d.chest());
    S.G.dimT = .2; S.flash("#eaf1ff", .3); S.slowmo(.3); S.sfx("boom", 1.1); S.sfx("star"); S.shake(.3); S.fx.burst(d.chest(), "ice", 1.7 * m.k); S.fx.shock(ground(d), c, 4.2); S.fx.spray(d.chest(), 40, { c: ["#ffffff", c], s0: 4, s1: 13, size: .13, life: .5, drag: 4 }); m.hit({ kind: "stagger", flash: c }); out = 1; S.fx.item({ dur: .5, step: (it, dt, u) => { out = 1 - u; }, done: () => { out = 0; S.skyOrb(1); } });
    await S.wait(.65); if (m.heals.length) { m.heals.forEach(S.applyHeal); S.fx.burst(a.chest(), "spirit", .7); S.sfx("heal"); } await S.wait(.35); S.letterbox(false); S.wide(); a.face(a.home); await a.goHome();
  },

  /* ---------- wards and breath ---------- */
  // The feet find their place first, then the ward climbs out of the ground around the body
  async guard(S, m) {
    const { a } = m, c = a.look.glow; a.play(a.monk ? "m_guard" : "guard", { loop: true, fade: .16 }); S.sfx("whoosh", .35); await S.wait(.16); for (const n of ["footL", "footR"]) { const p = a.bone(n); S.fx.puff(v3(p.x, .06, p.z), 5, ["#a59c92", "#cfc6ba"], .5); }
    S.fx.sigil(a.pos, c, 1.15, 1.0); S.fx.ring(ground(a), c, 1.35, .4, { flat: true, w: .08 }); m.fill(.6); m.buff(); a.status.guard ||= 1;
    S.fx.item({ dur: .42, step: (it, dt, u) => { for (let i = 0; i < 5; i++) { const q = rnd(0, TAU), y = u * 2.05 * a.scale, r = 1.12 * a.scale * Math.sqrt(Math.max(.04, 1 - Math.pow(u * 2 - 1, 2))); S.fx.emit({ kind: i % 2, x: a.pos.x + Math.cos(q) * r, y, z: a.pos.z + Math.sin(q) * r, vy: rnd(.4, 1.6), life: rnd(.18, .4), size: rnd(.04, .10), c: i % 2 ? "#ffffff" : c, gain: 1.8 }); } } });
    await S.wait(.42); S.sfx("block"); if (a.wardHit) { a.wardAt.value.set(0, 1, 0); a.wardHit.value = 1.1; } S.fx.light(a.chest().add(v3(0, .2, .9)), c, 12, .4); await S.wait(.38);
  },
  async barrier(S, m) { return MOVES.guard(S, m); },
  // Energy is drawn in from all around, faster and faster, until it breaks out. It looks like the nature the fighter is in.
  async focus(S, m) {
    const { a } = m, el = a.stance, c = BREATH[el] || a.look.glow, tint = "#" + col(c).clone().multiplyScalar(.42).lerp(new THREE.Color(BREATH[el] ? DEEP[el] : "#2f7bff"), .35).getHexString(), low = S.fx.low ? .5 : 1;
    S.closeup(a, { cut: false, dist: 2.9, h: .7 }); a.play(a.monk ? "m_raise" : "seal", { loop: true, fade: .18 }); S.sfx("charge"); S.G.dimT = .30; S.fx.sigil(a.pos, c, 1.25, 1.7); m.fill(1.15, .15);
    S.fx.item({ dur: .72, step: (it, dt, u) => { const p = a.chest(); for (let i = 0; i < (2 + 9 * u) * low; i++) { const q = rnd(0, TAU), r = rnd(1.0, 1.9), y = rnd(-.9, 1.1), life = .42 - .20 * u; S.fx.emit({ kind: i % 3 ? 1 : 0, x: p.x + Math.cos(q) * r, y: Math.max(.05, p.y + y), z: p.z + Math.sin(q) * r, vx: -Math.cos(q) * r / life * .9, vy: -y / life * .9, vz: -Math.sin(q) * r / life * .9, life, size: rnd(.05, .12), c: i % 2 ? c : "#ffffff", gain: 1.3 + .8 * u }); } S.fx.emit({ x: p.x, y: p.y, z: p.z, life: .10, size: .15 + .55 * u, size1: .1, c, alpha: .14 + .22 * u }); S.fx.light(p.add(v3(0, .1, .9)), c, 2 + 12 * u * u, .09); if (it.t > (it.n || 0)) { it.n = it.t + .16; stir(S, a, el, .35 + .65 * u); } } });
    await S.wait(.70); a.shout = .7; S.sfx("boom", .5); S.shake(.07); S.G.dimT = .55; S.lines(a.chest(), .5); S.fx.shock(ground(a), c, 2.6); S.fx.light(a.chest().add(v3(0, 0, .9)), c, 18, .7); S.fx.backlight(v3(a.pos.x, 1.2, a.pos.z), c, { size: 5, d: 1.0, gain: .5 });
    for (let i = 0; i < (S.fx.low ? 4 : 8); i++) { const q0 = i / 8 * TAU, H = 2.0 + .5 * (i % 3), cv = new THREE.CatmullRomCurve3(Array.from({ length: 14 }, (_, k) => { const t = k / 13, q = q0 + t * (3.2 + i % 2), r = .92 - .46 * smooth(t) + .05 * Math.sin(t * 8 + i); return v3(a.pos.x + Math.cos(q) * r, .03 + H * Math.pow(t, 1.25), a.pos.z + Math.sin(q) * r); })); stroke(S, cv, { w: .040 + .030 * (i % 3), d: .95, len: .60, c: tint, hi: i % 2 ? c : "#ffffff", water: 1, add: true, taper: 1, delay: i * .025, ease: u => smooth(u) }); }
    S.fx.item({ dur: .85, step: (it, dt, u) => { for (let i = 0; i < 4; i++) { const q = rnd(0, TAU), r = rnd(.36, .66); S.fx.emit({ kind: 1, x: a.pos.x + Math.cos(q) * r, y: rnd(0, 1), z: a.pos.z + Math.sin(q) * r, vy: rnd(3, 7), life: rnd(.2, .4), size: rnd(.06, .12), alpha: .6 * (1 - u * u), gain: 1.5, c: i % 2 ? c : tint }); } if (it.t > (it.n || 0)) { it.n = it.t + .09; stir(S, a, el, 1 - .6 * u); } } });
    await S.wait(.72); S.G.dimT = 0; await S.wait(.18); a.shout = 0; a.idle(.25);
  },
  // Waiting: light on the feet, a breath, a small step
  async wait(S, m) { const { a } = m; a.play("step", { fade: .15 }); S.sfx("whoosh", .4); for (const n of ["footL", "footR"]) { const p = a.bone(n); S.fx.puff(v3(p.x, .06, p.z), 5, ["#a59c92", "#cfc6ba"], .5); } S.floater(a, "Waits", "note blue"); await S.wait(.6); a.idle(.25); },
  // Something from the pouch: a hand goes to it, it glows on the way up, then it works through the body
  async potion(S, m) {
    const { a } = m, c = POTIONS[m.id] || ["#ffe7a8", "#ffffff"]; S.closeup(a, { cut: false, dist: 3.1, h: .74 }); a.play("draw", { fade: .18 }); S.sfx("whoosh", .35); await S.wait(.22);
    const from = a.bone("hips").clone().add(v3(a.dir * .12, .02, .18)); S.sfx("star", .4);
    S.fx.item({ dur: .62, step: (it, dt, u) => { const h = a.head().add(v3(a.dir * .16, -.06, .10)), k = smooth(u), p = from.clone().lerp(h, k); p.y += Math.sin(k * Math.PI) * .10; S.fx.emit({ x: p.x, y: p.y, z: p.z, life: .16, size: .20 * (1 - .4 * k), size1: .05, c: c[0], gain: 2.4 }); S.fx.emit({ x: p.x + rnd(-.03, .03), y: p.y, z: p.z, vy: rnd(-.5, .2), life: .5, size: .05, size1: .01, c: c[1], gain: 1.8 }); } });
    await S.wait(.62); a.shout = .25; S.sfx("heal"); S.fx.flare(a.chest(), c[0], 1.5, .4); m.heal(); m.buff();
    S.fx.item({ dur: .9, step: (it, dt, u) => { for (let k = 0; k < 3; k++) { const q = it.t * 7 + k * TAU / 3, r = .56 - .16 * u; S.fx.emit({ x: a.pos.x + Math.cos(q) * r, y: 1.55 - 1.45 * u + .1 * k, z: a.pos.z + Math.sin(q) * r, life: .34, size: .13, size1: .02, c: c[k % 2], gain: 1.7 }); } } });
    await S.wait(.45); S.fx.ring(ground(a), c[0], 1.9, .5, { flat: true, w: .08 }); a.shout = 0; await S.wait(.45); a.idle(.3);
  },
  async meditate(S, m) {
    const { a } = m, c = ["#9ff0b8", "#ffe7a8"], T = 2.1; S.closeup(a, { cut: false, dist: 3.7, h: .72 }); S.cam.lookT.y = .92; S.cam.k = 1.3; a.play("meditate", { loop: true, fade: .35 }); S.sfx("heal", .5); S.G.dimT = .38; S.fx.sigil(a.pos, c[0], 1.6, T + .5); S.fx.shade(a.pos, 1.5, T + .4, { c: "#12331f", a: .55, wob: .16 }); m.fill(T - .5, .35);
    // it starts with a few motes that drift in, and ends as a quiet column of light
    S.fx.item({ dur: T, step: (it, dt, u) => {
      const k = smooth(u); for (let s = 0; s < 4; s++) { const t = it.t - dt * s / 4; for (let n = 0; n < 2; n++) { const q = t * (3.2 + 1.5 * u) + n * Math.PI, r = 1.05 - .45 * k; S.fx.emit({ x: a.pos.x + Math.cos(q) * r, y: .10 + t * .66, z: a.pos.z + Math.sin(q) * r, life: .42, size: .06 + .12 * k, size1: .02, c: c[n], gain: .7 + .9 * k }); } }
      if (Math.random() < (.25 + .75 * k) * (S.fx.low ? .5 : 1)) for (let i = 0; i < 2; i++) { const q = rnd(0, TAU), r = rnd(1.2, 2.1), y = rnd(.2, 1.9), life = rnd(.8, 1.1); S.fx.emit({ x: a.pos.x + Math.cos(q) * r, y, z: a.pos.z + Math.sin(q) * r, vx: -Math.cos(q) * r / life, vy: (.75 - y) / life, vz: -Math.sin(q) * r / life, life, size: rnd(.04, .08), size1: .03, c: pick(c), gain: 1.5 }); }
      if (Math.random() < k * .9) { const q = rnd(0, TAU), r = rnd(.35, .75); S.fx.emit({ kind: 1, x: a.pos.x + Math.cos(q) * r, y: rnd(0, .3), z: a.pos.z + Math.sin(q) * r, vy: rnd(1.2, 2.6), life: rnd(.4, .7), size: rnd(.05, .09), alpha: .7, c: c[0], gain: 1.4 }); }
      S.fx.emit({ x: a.pos.x, y: .78, z: a.pos.z - .15, life: .12, size: .5 + .9 * k, size1: .5, alpha: .05 + .13 * k, c: c[0] }); S.fx.light(a.chest().add(v3(0, .2, .9)), pick(c), 1 + 7 * k, .09);
    } });
    await S.wait(T - .55); S.sfx("heal"); m.heal(); m.buff(); S.fx.burst(a.chest(), "spirit", .7); S.fx.ring(ground(a), c[0], 2.4, .8, { flat: true, w: .08 }); await S.wait(.55); S.G.dimT = 0; await S.wait(.25); a.idle(.4); await S.wait(.15);
  },
  async mend(S, m) { const { a } = m, c = [a.look.glow, "#9ff0d0"]; await cast(S, m, c, { clip: "m_cast" }); aura(S, a, c, .8, 4); m.heals.forEach(S.applyHeal); S.sfx("heal"); S.fx.burst(a.chest(), "spirit", .9); await S.wait(.6); },
  async springrain(S, m) {
    const { a } = m, team = S.teamOf(a).filter(f => f.hp > 0), c = ["#b8f5d8", "#8fe0ff"]; await cast(S, m, c, { big: true }); a.play("summon", { from: .2 }); S.sfx("water");
    const o = mid(team); S.G.dimT = .3; S.shot(v3(o.x + a.dir * 1.6, 1.9, o.z + 6.2), v3(o.x, 1.1, o.z), { k: 5 });
    S.fx.item({ dur: 1.7, step: () => { for (const f of team) for (let i = 0; i < 3; i++) { const x = f.pos.x + rnd(-.9, .9), z = f.pos.z + rnd(-.8, .8); S.fx.emit({ kind: 1, x, y: 4.4, z, vy: -9.5, life: .45, size: .09, c: pick(c), gain: 2, fade: .2 }); if (Math.random() < .25) S.fx.ring(v3(x, .05, z), c[1], .3, .4, { flat: true, w: .12, r0: .02 }); if (Math.random() < .4) S.fx.emit({ x, y: .1, z, vy: rnd(.6, 1.6), life: .9, size: .2, c: "#d6ffe0", gain: 2 }); } } });
    await S.wait(.85); S.sfx("heal"); for (const f of team) { S.fx.sigil(f.pos, "#9ff0b8", 1.2, 1); S.fx.burst(f.chest(), "spirit", .8); } m.heal(); m.buff(); await S.wait(.95);
  },
  async smoke(S, m) {
    const { a } = m; S.closeup(a, { cut: false, dist: 3.1, h: .9 }); const an = a.play("throw", { rate: 1.5 }); await S.wait(.24); const g = v3(a.pos.x + a.dir * .35, .08, a.pos.z + .15), o = S.prop("Meteor"); o.scale.setScalar(.13); fly(S, a.hand(), g, .12, { obj: o }); await S.wait(.12);
    S.sfx("smoke"); S.sfx("boom", .4); S.fx.burst(g, "impact", .7); S.fx.shock(g, "#d8dbe0", 2.4, false); S.flash("#cfd3da", .22); S.shake(.06);
    for (const [y, n, z, c] of [[.15, 24, 1.15, ["#6d727b", "#878d97"]], [.7, 26, 1.1, ["#9aa1ab", "#7d838d"]], [1.35, 20, 1.0, ["#c5cad1", "#aab0b9"]]]) S.fx.puff(v3(a.pos.x, y, a.pos.z), n, c, z);
    S.fx.item({ dur: .75, step: () => { const q = rnd(0, TAU), r = rnd(.2, .8); S.fx.emit({ kind: 2, x: a.pos.x + Math.cos(q) * r, y: rnd(.1, 1.2), z: a.pos.z + Math.sin(q) * r + .2, vx: -Math.sin(q) * .9, vz: Math.cos(q) * .9, vy: rnd(.5, 1.3), life: rnd(.9, 1.5), size: .5, size1: 1.5, alpha: .55, gain: 1, spin: rnd(-1, 1), c: pick(["#7d838d", "#9aa1ab", "#b9bfc8"]) }); if (Math.random() < .3) S.fx.emit({ x: a.pos.x + rnd(-.6, .6), y: rnd(.1, 1.4), z: a.pos.z + .5, vy: rnd(.6, 1.6), life: .5, size: .05, c: "#ffd48a", gain: 2 }); } });
    m.buff(); await an; await S.wait(.45);
  },

  /* ---------- fire ---------- */
  // Seals, a deep breath, then a stream of fire that swells into a ball and rolls over the target
  async fireball(S, m) {
    const { a, d } = m, F = ["#ff6a14", "#ff8a1f", "#ff4a10"], HOT = ["#ffd27a", "#ff9a3c", "#ff7a1f"]; S.title(m.name(), "#ff8a2a"); await cast(S, m, ["#ffb347", "#ff7a2f", "#fff1c2"], { d: .66, hands: true });
    // the deepest breath anybody ever took: the air itself runs into the mouth
    const mouth = () => a.bone("head").add(v3(Math.sin(a.yaw) * .13, .02, Math.cos(a.yaw) * .13)); S.sfx("breath"); gather(S, mouth, ["#ffb347", "#ff7a2f"], .50, 1.3, 9); a.shout = .35; a.play("brace", { loop: true, fade: .15 }); S.closeup(a, { cut: false, dist: 2.0, h: 1.35 }); S.G.dimT = .40; S.fx.item({ dur: .52, step: (it, dt, u) => { S.fx.light(mouth().add(v3(a.dir * .3, 0, .35)), "#ff8a2a", 2 + 12 * u * u, .08); } }); await S.wait(.50);
    const R = 1.22 * m.k, dir = v3(d.pos.x - a.pos.x, 0, d.pos.z - a.pos.z), L = dir.length(); dir.normalize(); const start = mouth().addScaledVector(dir, 1.45 * m.k).setY(R * .98), end = v3(d.pos.x - dir.x * .15, R * .98, d.pos.z), orb = S.fx.sun(R, "#d02c04", "#ff7a12", "#ffd070"), at = start.clone(), st = { k: .05, blow: 1, a: 1, wind: .35, puff: 1 };
    a.shout = 1; S.sfx("roar"); S.sfx("fire"); S.G.dimT = .46; S.shot(v3(a.pos.x + a.dir * .9, .55, 4.9), v3(a.pos.x + a.dir * 1.9, 1.25, 0), { cut: true, fov: 47 }); S.cam.posT.x += a.dir * 1.0; S.cam.posT.y = .8; S.cam.k = 1.5; S.shake(.07);
    S.fx.item({ dur: 1.7, step: () => { if (!st.blow) return; const p = mouth(), v = at.clone().sub(p), l = Math.max(.6, v.length() - R * st.k * .55); v.normalize(); for (let i = 0; i < 6; i++) { const q = v.clone().multiplyScalar(l / .24 * rnd(.7, 1.05)); S.fx.emit({ kind: 7, x: p.x, y: p.y, z: p.z, vx: q.x, vy: q.y + rnd(-.6, .6), vz: q.z + rnd(-.6, .6), life: rnd(.18, .28), size: .09, size1: rnd(.45, .8), fade: .5, gain: 1.1, c: pick(F) }); } for (let i = 0; i < 2; i++) { const q = v.clone().multiplyScalar(l / .22); S.fx.emit({ kind: 1, x: p.x, y: p.y, z: p.z, vx: q.x, vy: q.y + rnd(-.8, .8), vz: q.z + rnd(-.8, .8), life: .24, size: .10, gain: 2.4, c: "#ffe9b0" }); } S.fx.light(p.addScaledVector(v, .5), "#ff8a2a", 14, .08); } });
    // what the ball touches keeps burning: a track of embers in the stone
    const mid_ = start.clone().lerp(end, .5), path = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.ShaderMaterial({ transparent: true, depthWrite: false, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor, uniforms: { uT: { value: 0 }, uK: { value: 0 }, uA: { value: 1 }, uB: { value: new THREE.Color("#ff5a10") }, uC: { value: new THREE.Color("#ffc860") }, uL: { value: L } }, vertexShader: "varying vec2 vU; void main(){ vU = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }", fragmentShader: NOISE + "varying vec2 vU; uniform float uT, uK, uA, uL; uniform vec3 uB, uC; void main(){ float x = vU.x * uL, y = (vU.y - .5) * 2.; float n = sn(vec3(x * 1.3, y * 1.6, 1.)) * .5 + sn(vec3(x * 3.1, y * 3.4, 4.)) * .3; float w = smoothstep(.95, .45, abs(y) + n * .35) * smoothstep(uK, uK - .06, vU.x) * smoothstep(0., .06, vU.x); float cr = pow(1. - abs(n), 9.), pulse = .7 + .3 * sn(vec3(x * .8, y, uT * 1.6)); vec3 e = mix(uB, uC, cr) * (cr * 2.4 * pulse + .10); gl_FragColor = vec4(e * uA, .72 * uA) * w; }" }));
    path.rotation.set(-Math.PI / 2, 0, Math.atan2(-dir.z, dir.x)); path.position.set(mid_.x, .035, mid_.z); path.scale.set(L, R * 1.5, 1); path.renderOrder = 6; S.fx.mesh(path, 4.2, it => { const u = path.material.uniforms, f = v3(at.x - a.pos.x, 0, at.z - a.pos.z).length() / L; u.uT.value = S.G.time; u.uK.value = Math.max(u.uK.value, st.k > .5 ? f * .98 : 0); u.uA.value = Math.min(1, (4.2 - it.t) * .8); });
    const swirl = n => { for (let i = 0; i < n; i++) { const q = rnd(0, TAU), r = R * st.k; S.fx.emit({ kind: 7, x: at.x + Math.cos(q) * r * .8, y: Math.max(.1, at.y + Math.sin(q) * r * .8), z: at.z + rnd(-.6, .2) * r, vx: Math.cos(q) * 1.2 - dir.x * 2.8, vy: Math.sin(q) * 1.2 + 1.6, vz: 0, life: rnd(.22, .42), size: rnd(.25, .5) * st.k, size1: rnd(.4, .75) * st.k, fade: .7, gain: 1.1, c: pick(F), c1: "#a81c04" }); } for (let i = 0; i < 4; i++) { const q = rnd(0, TAU); S.fx.emit({ kind: 1, x: at.x + Math.cos(q) * R * st.k, y: Math.max(.05, at.y + Math.sin(q) * R * st.k), z: at.z + rnd(-.5, .9) * R * st.k, vx: -dir.x * rnd(2, 6), vy: rnd(-.5, 3), vz: rnd(-1, 1), life: rnd(.3, .7), size: rnd(.04, .09), gain: 2.6, c: pick(HOT) }); } if (Math.random() < .5) S.fx.emit({ kind: 2, x: at.x - dir.x * R * .8, y: at.y + R * .7, z: at.z - .4, vx: -dir.x, vy: 1.2, life: .9, size: .4, size1: 1.5, alpha: .30, gain: 1, c: "#2a211d" }); S.fx.light(at.clone().add(v3(0, .2, 1.3)), "#ff7a22", 20 * st.k, .1); };
    S.fx.mesh(orb, 2.4, (it, dt) => { const u = orb.material.uniforms, scr = S.cam.pos ? Math.sign(d.pos.x - a.pos.x) || 1 : 1; orb.position.copy(at); orb.scale.setScalar(Math.max(.01, st.k)); u.uRoll.value += dt * scr * (3 + 5 * st.wind); u.uWind.value.set(-scr * st.wind, .42); u.uAlpha.value = st.a; if (st.puff) swirl(5); return st.a > 0; });
    S.fx.item({ dur: .62, step: (it, dt, u) => { st.k = .05 + .95 * (1 - Math.pow(1 - u, 2.4)) + .05 * Math.sin(u * 28) * (1 - u); }, done: () => { st.k = 1; } }); await S.wait(.62); a.play("cast", { hold: true, rate: 1.3 }).catch(() => {}); S.sfx("whoosh"); S.shot(v3(d.pos.x - a.dir * 1.9, .7, d.pos.z + 5.1), v3(d.pos.x - a.dir * .5, 1.2, d.pos.z), { k: 5, fov: 44 }); S.lines(end, .8);
    S.fx.item({ dur: .46, step: (it, dt, u) => { st.wind = .35 + .95 * u; at.lerpVectors(start, end, Math.pow(clamp(u, 0, 1), 1.6)); for (let i = 0; i < 2; i++) S.fx.fire(v3(at.x - dir.x * rnd(0, .9), .05, at.z + rnd(-.7, .8)), 1, { s: .9, life: 1.1 }); }, done: () => { at.copy(end); } }); await S.wait(.46); st.blow = 0; a.shout = 0; st.puff = 0;
    // it swallows them, holds its breath for a moment, and lets go
    S.sfx("boom", 1.3); S.sfx("fire"); S.flash("#ffb060", .30); S.shake(.30); S.slowmo(.14); S.hitstop(.05); S.impact(d.chest(), .7); S.fx.item({ dur: .42, step: (it, dt, u) => { st.wind = 1.3 * (1 - u); st.k = 1 + .75 * easeOut(u); st.a = Math.pow(1 - u, 1.1); }, done: () => { st.a = 0; } }); m.hit({ kind: "stagger", flash: "#ffae6b" });
    S.fx.shock(ground(d), "#ff9a4a", 4.2); S.fx.ring(ground(d), "#ffd9a0", 4.6 * m.k, .55, { flat: true, w: .16 }); S.fx.fire(d.chest(), 40, { r: 1.0, s: 1.6 * m.k, out: 6, up: 3, life: .75 }); S.fx.spray(d.chest(), 70, { kind: 1, c: HOT, s0: 4, s1: 13, size: .09, life: .8, grav: 4, drag: 1.4, gain: 2.6 }); S.fx.spray(d.chest(), 40, { c: ["#ffd27a", "#ff7a1f"], s0: 2, s1: 8, size: .08, life: 1.3, grav: 7, drag: 1, floor: true, gain: 2 }); S.fx.spray(ground(d), 14, { kind: 4, solid: true, c: ["#4a4038", "#2e2723"], s0: 3, s1: 7, up: 3, size: .12, life: 1.1, grav: 13, floor: true, spin: 9, gain: 1 });
    for (let i = 0; i < 16; i++) { const q = i / 16 * TAU; S.fx.fire(v3(d.pos.x + Math.cos(q) * 1.5 * m.k, .05, d.pos.z + Math.sin(q) * 1.1 * m.k), 1, { s: 1.0, life: 1.1 }); }
    S.fx.item({ dur: 1.0, step: (it, dt, u) => { for (let i = 0; i < 4 * (1 - u); i++) S.fx.fire(v3(d.pos.x, .1, d.pos.z), 1, { r: 1.3, s: 1.2, up: 2.4, life: .7 }); if (Math.random() < .7) S.fx.emit({ kind: 2, x: d.pos.x + rnd(-.8, .8), y: rnd(.6, 2.2), z: d.pos.z - .3, vy: 1.8, vx: rnd(-.3, .3), life: 1.4, size: .6, size1: 2.2, c: pick(["#2c2522", "#1e1a19"]), alpha: .5, gain: 1 }); S.fx.light(up(d.pos, .8).add(v3(0, 0, .8)), "#ff7a22", 26 * (1 - u), .1); } }); await S.wait(1.1);
  },
  async phoenix(S, m) {
    const { a, d } = m; await cast(S, m, ["#ffb347", "#ff5a1f", "#fff1c2"], { big: true, d: .85 });
    a.play("leap", { fade: .05, hold: true }); await S.wait(.24); S.sfx("whoosh"); S.fx.shock(ground(a), "#ff9a3c", 2.4); S.fx.burst(ground(a), "fire", 1.1);
    S.shot(v3(a.pos.x + a.dir * 2.6, 2.2, 6.6), v3(a.pos.x + a.dir * .6, 2.2, 0), { cut: true, fov: 46 }); S.cam.follow = () => { S.cam.k = 7; S.cam.lookT.set(a.pos.x + a.dir * .3, a.pos.y + 1.0, a.pos.z); };
    const peak = v3((a.home.x * .55 + d.pos.x * .45), 4.6, d.pos.z * .5); await a.move(peak, .52, easeOut);
    a.play("dive", { loop: true, fade: .05 }); a.face(d.pos); S.sfx("fire");
    const wings = new THREE.Group(), wm = S.fx.wingMaterial(); for (const sd of [-1, 1]) { const pv = new THREE.Group(), w = new THREE.Mesh(new THREE.PlaneGeometry(1, 1, 1, 1), wm); w.position.set(.5, 0, 0); pv.scale.set(sd * 3.1 * m.k, 2.7 * m.k, 1); pv.add(w); wings.add(pv); }
    const flap = S.fx.mesh(wings, 9, (it, dt, u) => {
      wm.uniforms.uT.value = S.G.time; const c = a.chest(), beat = Math.sin(it.t * 10), open = easeOut(it.t * 3.2); wings.position.set(c.x - a.dir * .12, c.y + .25, c.z - .28); wings.scale.setScalar(Math.max(.01, open)); wings.children.forEach((p, i) => { p.rotation.z = (i ? 1 : -1) * (.10 + .34 * beat); });
      for (const sd of [-1, 1]) for (let i = 0; i < 3; i++) { const t = rnd(.2, 1) * 2.9 * m.k * open; S.fx.emit({ x: c.x + sd * t * .95, y: c.y + .5 + beat * t * .28 + rnd(-.7, .2), z: c.z - .3, vx: -a.dir * rnd(.5, 2), vy: rnd(-1.6, .6), life: rnd(.35, .8), size: rnd(.08, .22), c: pick(FIRE), c1: "#c01800", gain: 1.7 }); if (open > .3) for (let i = 0; i < 3; i++) { const t = Math.sqrt(rnd(.02, 1)) * 2.7 * m.k * open; S.fx.emit({ kind: 7, x: c.x + sd * t * .92, y: c.y + .55 + beat * t * .30 + rnd(-.15, .2), z: c.z - .24, vx: sd * rnd(.4, 1.6) - a.dir * .5, vy: rnd(-2.4, -.8), life: rnd(.22, .42), size: rnd(.4, .7), size1: .3, fade: .6, gain: 1, c: pick(["#ff7a18", "#ff9a2a", "#ff4a10"]) }); } }
      S.fx.light(c.add(v3(0, 0, 1.4)), "#ff8a2a", 5, .15);
    });
    await S.wait(.62); S.shot(v3(d.pos.x + d.dir * 3.4, 1.0, d.pos.z + 4.6), v3(d.pos.x, 1.5, d.pos.z), { cut: true, fov: 42 }); S.cam.follow = () => S.cam.lookT.lerpVectors(d.pos, a.pos, .5).setY(Math.max(1, a.pos.y * .6));
    await a.move(a.near(d, .7), .30, easeIn); flap.dead = true; S.cam.follow = null;
    S.G.dimT = 0; S.flash("#ffd08a", .3); S.impact(d.chest()); S.sfx("boom", 1.2); S.shake(.3); S.fx.burst(d.chest(), "fire", 3 * m.k); S.fx.shock(ground(d), "#ffb347", 5); S.fx.shock(ground(d), "#ff5a1f", 3.2);
    S.fx.item({ dur: .8, step: (it, dt, u) => { S.fx.fire(v3(d.pos.x, .3, d.pos.z), u > .7 ? 2 : 8, { r: .8, s: 1.6 * m.k, up: 5.5, life: .55 }); S.fx.light(d.chest().add(v3(0, 0, 1.4)), "#ff7a22", 16, .1); } });
    a.play("slam", { from: .4, fade: .03 }); m.hit({ kind: "stagger", flash: "#ffae6b" }); await S.wait(.8); S.letterbox(false); S.wide(); await a.goHome();
  },

  async starfall(S, m) {
    const { a, ds } = m, c0 = mid(ds), n = Math.max(1, Math.round(m.hits.length / ds.length)); await cast(S, m, ["#ffb347", "#ff5a1f", "#fff1c2"], { big: true, d: .7 }); a.play("summon", { fade: .08, hold: true }); S.sfx("charge");
    S.shot(v3(a.pos.x - a.dir * 1.2, .8, 6.8), v3(c0.x * .45, 2.7, 0), { cut: true, fov: 52 }); S.G.dimT = .75; S.fx.sigil(v3(c0.x, 0, c0.z), "#ff8a3c", ds.length > 1 ? 3 : 2.3, 3); await S.wait(.35);
    const stoneMat = glowMat("#ff4a10", .75); stoneMat.userData.shared = true;
    const drop = (to, size, T, land) => {
      const o = S.prop("Meteor"), from = v3(to.x - a.dir * rnd(4, 6.5), 11.5, to.z - rnd(1.5, 4.5)), glow = S.fx.orb(.62, "#a81800", "#ff7a1f", "#ffe9a8", .30), g = new THREE.Group(); o.material = stoneMat; g.add(o, glow); g.scale.setScalar(size); o.rotation.set(rnd(0, 6), rnd(0, 6), 0); const v = v3().subVectors(to, from).normalize();
      S.fx.mesh(g, T, (it, dt, u) => { const was = g.position.lengthSq() ? g.position.clone() : from.clone(); g.position.lerpVectors(from, to, u * u * .6 + u * .4); o.rotation.x += dt * 7; const p = g.position; for (let i = 0; i < 12; i++) { const h = Math.random(), e = was.clone().lerp(p, h); S.fx.emit({ x: e.x + rnd(-.3, .3) * size, y: e.y + rnd(-.3, .3) * size, z: e.z + rnd(-.3, .3) * size, vx: -v.x * rnd(0, 3), vy: -v.y * rnd(0, 3), vz: -v.z * rnd(0, 3), life: rnd(.2, .55), size: rnd(.35, .95) * size, c: pick(FIRE), c1: "#b01500", gain: .5 }); if (i < 4) S.fx.emit({ kind: 7, x: e.x + rnd(-.3, .3) * size, y: e.y + rnd(-.3, .3) * size, z: e.z, vx: -v.x * 6, vy: -v.y * 6, vz: -v.z * 6, life: rnd(.25, .5), size: rnd(.7, 1.1) * size, size1: .5 * size, fade: .6, gain: 1, c: pick(["#ff6a14", "#ff8a1f", "#ff4a10"]) }); } if (Math.random() < .5) S.fx.emit({ kind: 2, x: p.x, y: p.y, z: p.z, life: 1.2, size: .5 * size, size1: 1.5 * size, alpha: .35, gain: 1, c: "#3b302b" }); }, land);
    };
    for (let i = 0; i < n; i++) {
      const last = i === n - 1;
      for (let j = 0; j < 2; j++) { const q = rnd(0, TAU), r = rnd(1.5, 2.8), p = v3(c0.x + Math.cos(q) * r, .1, c0.z + Math.sin(q) * r); drop(p, rnd(.35, .6), .5, () => { S.fx.burst(p, "fire", .7); S.fx.shock(p, "#ff9a4a", 1.4); S.sfx("boom", .4); S.shake(.05); }); }
      for (const f of ds) drop(up(f.pos, .6), (last ? 1.55 : .8) * m.k, .5, () => { S.sfx("boom", last ? 1.4 : .7); S.shake(last ? .34 : .13); S.fx.burst(f.chest(), "fire", last ? 2.6 : 1.2); S.fx.shock(ground(f), "#ffb347", last ? 5 : 2.4); if (last) { S.flash("#ffd08a", .3); S.impact(f.chest()); S.G.dimT = .1; S.fx.spray(ground(f), 26, { kind: 4, c: ["#5a3a30", "#8c5a40", "#ff8a3c"], s0: 3, s1: 8, up: 3, size: .2, life: 1.2, grav: 13, floor: true, spin: 9, gain: 1.1 }); } m.hitOn(f, { soft: !last, kind: last ? "stagger" : "hurt2", flash: "#ffae6b" }); });
      await S.wait(last ? .55 : .30);
    }
    S.fx.item({ dur: .9, step: () => { for (const f of ds) S.fx.fire(v3(f.pos.x, .1, f.pos.z), 4, { r: 1.3, s: 1.1, up: 2.6, life: .6 }); } }); await S.wait(1.05); stoneMat.dispose();
  },

  /* ---------- wind ---------- */
  // Low, gone, and already cutting: a rush that leaves pale copies behind, and a blade of air that goes on where the feet stop
  async windblade(S, m) {
    const { a, d } = m, c = ["#c9fff6", "#8fe3dc", "#ffffff"], way = v3(d.pos.x - a.pos.x, 0, d.pos.z - a.pos.z), L = way.length(); way.normalize(); S.over(a, d, { k: 4 }); if (!a.monk) a.play("brace", { loop: true, fade: .12 }); gather(S, () => a.hand(), c, .34, 1.2, 5); S.sfx("breath", .5);
    S.fx.item({ dur: .34, step: () => { const q = rnd(0, TAU); S.fx.emit({ kind: 2, x: a.pos.x + Math.cos(q), y: .1, z: a.pos.z + Math.sin(q), swirl: 7, cx: a.pos.x, cz: a.pos.z, vy: .5, life: .5, size: .22, size1: .7, alpha: .3, gain: 1, c: "#b8b2aa" }); } }); await S.wait(.32);
    // the rush
    const from = a.pos.clone(), stop = from.clone().addScaledVector(way, Math.max(.6, L * .46)), T = .20; S.sfx("dash"); S.shake(.05); S.fx.puff(v3(from.x, .1, from.z), 9, ["#a59c92", "#d8d2c8"], .8); S.fx.ring(a.chest(), c[0], 1.5, .3, { w: .06 });
    if (!S.fx.low) for (let i = 0; i < 3; i++) { const g = a.ghost(c[1]), o = g.mat.opacity; g.g.position.lerpVectors(from, stop, i * .27); g.g.rotation.y = Math.atan2(way.x, way.z); g.play("run", true); g.mixer.update(.12 * i + .1); g.g.visible = false; S.fx.item({ m: g.g, dur: .50 + i * .07, keep: true, step: it => { const t = it.t - i * T * .27; g.g.visible = t > 0; g.mat.opacity = o * .8 * clamp(1 - t / .42, 0, 1); }, done: () => g.mat.dispose() }); }
    for (const y of [.35, .8, 1.25, 1.6]) S.fx.cut(from.clone().setY(y).add(v3(0, 0, rnd(-.3, .3))), stop.clone().setY(y + rnd(-.1, .1)), pick(c), { w: rnd(.02, .05), d: rnd(.3, .5) });
    a.play("run", { loop: true, fade: .13, rate: 1.5 }); await a.move(stop, T, u => u * u * (3 - 2 * u)); const an = a.play("slash", { from: .10, fade: .11, rate: 1.25 }); S.on(d, { k: 6, dist: 4.4 }); await S.wait(.18); S.sfx("whoosh"); S.fx.arc(a.chest().addScaledVector(way, .35), way, c[0], { r: 1.35, w: .30, spin: .5, d: .26, gain: 1.7 });
    // the blade
    const g = new THREE.Group(); for (const [r, w, k, q] of [[.95, .30, "#5fd8cc", .8], [.95, .12, "#d8fff8", 2.4], [.80, .04, "#ffffff", 2.6]]) { const x = new THREE.Mesh(new THREE.RingGeometry(r - w, r, 40, 1, -1.15, 2.3), S.fx.basic(k, { gain: q })); g.add(x); } g.scale.setScalar(m.k * 1.1); g.rotation.set(.25, a.dir > 0 ? 0 : Math.PI, .5);
    await fly(S, a.chest().addScaledVector(way, .4), d.chest(), .20, { obj: g, spin: (o, dt) => { o.rotation.z -= dt * 3.2; }, trail: p => { for (let i = 0; i < 7; i++) S.fx.emit({ kind: 1, x: p.x - way.x * rnd(0, .5), y: p.y + rnd(-.9, .9), z: p.z + rnd(-.3, .3), vx: -way.x * rnd(2, 7), vz: -way.z * 3, life: .34, size: .12, c: "#d8fff8", gain: 2 }); S.fx.emit({ kind: 2, x: p.x, y: .15, z: p.z, vx: way.x, vy: .5, life: .7, size: .3, size1: 1.0, alpha: .32, gain: 1, c: "#b8b2aa" }); } });
    // it goes through, and only then does the body notice: it is spun around, not thrown back
    S.fx.cut(d.chest().add(v3(-way.x * 1.5, .75, .15)), d.chest().add(v3(way.x * 1.5, -.55, .15)), "#ffffff", { w: .10 * m.k, d: .32 }); S.fx.cut(v3(stop.x + way.x, .04, stop.z + .1), v3(d.pos.x + way.x * 1.4, .04, d.pos.z + way.z * 1.4), c[0], { w: .07, d: .7 }); m.hit({ kind: "hurt2", flash: c[0] }); if (d.hp > 0 && !d.status.guard && !d.status.freeze) { d.yawT = d.yaw - a.dir * 1.5; S.wait(.30).then(() => d.faceHome()).catch(() => {}); }
    S.fx.spray(d.chest(), 16, { kind: 3, c: ["#c2452a", "#d98a34", "#e9f6ee"], s0: 2, s1: 6, size: .1, life: 1.1, grav: 1, spin: 8, gain: 1 }); S.fx.spray(d.chest(), 18, { kind: 1, c, s0: 4, s1: 10, size: .07, life: .35, gain: 2 }); S.fx.burst(d.chest(), "wind", .9 * m.k); await an; S.wide(); await a.goHome();
  },

  async cyclone(S, m) {
    const { a, ds } = m, c = ["#d8fff8", "#8fe3dc", "#ffffff"], c0 = mid(ds); await cast(S, m, c, { big: true, d: .55 }); a.play("summon", { fade: .08, hold: true }); S.sfx("whoosh"); S.shot(v3(c0.x - a.dir * 3.4, .9, 6.6), v3(c0.x - a.dir * .7, 1.95, c0.z), { cut: true, fov: 50 }); S.cam.posT.x += a.dir * 1.4; S.cam.k = 1.2; S.G.dimT = .35;
    const T = 1.75; let gone = 0;
    for (const f of ds) {
      const g = new THREE.Group(), s = (ds.length > 1 ? .78 : 1) * m.k, mats = []; g.position.copy(ground(f));
      for (const [k, sp, al] of [[1, 1, .85], [.72, -1.5, .7], [1.25, .7, .38]]) { const mt = S.fx.windMaterial(sp, al), t = new THREE.Mesh(new THREE.CylinderGeometry(1.75 * k, .38 * k, 4.8, 40, 24, true), mt); t.position.y = 2.4; t.renderOrder = 10; mats.push(mt); g.add(t); }
      S.fx.mesh(g, T + .45, (it, dt) => { const k = easeOut(it.t * 1.7); g.scale.set(s * k * (1 + gone), s * (.25 + .75 * k), s * k * (1 + gone)); g.rotation.z = Math.sin(it.t * 5) * .05; for (const mt of mats) { mt.uniforms.uT.value = S.G.time; mt.uniforms.uK.value = k * (1 - gone); } if (gone) return; f.yawT = f.yaw + 2.0;
        for (let i = 0; i < 3; i++) { const q = rnd(0, TAU), h = rnd(.05, 3.6), r = (.45 + h * .36) * s; S.fx.emit({ kind: pick([0, 0, 1]), x: f.home.x + Math.cos(q) * r, y: h, z: f.home.z + Math.sin(q) * r, vy: rnd(.6, 2), swirl: 7, cx: f.home.x, cz: f.home.z, life: rnd(.5, .9), size: rnd(.08, .2), c: pick(c), gain: 1.6 }); }
        if (Math.random() < .5) { const q = rnd(0, TAU); S.fx.emit({ kind: 3, x: f.home.x + Math.cos(q), y: rnd(0, 1), z: f.home.z + Math.sin(q), vy: rnd(1.5, 3), swirl: 6, cx: f.home.x, cz: f.home.z, life: 1.4, size: .16, size1: .14, spin: 8, gain: 1, c: pick(["#e0632f", "#f7b34a", "#d3492f"]) }); } if (Math.random() < .5) { const q = rnd(0, TAU); S.fx.emit({ kind: 2, x: f.home.x + Math.cos(q) * .8, y: .15, z: f.home.z + Math.sin(q) * .8, vy: .7, swirl: 5, cx: f.home.x, cz: f.home.z, life: 1, size: .5, size1: 1.4, alpha: .3, gain: 1, c: "#b8b2aa" }); } });
      f.play("stun", { loop: true, fade: .15 }); f.move(v3(f.home.x, 1.35, f.home.z), T * .8, smooth).catch(() => {});
    }
    for (let i = 0; i < 4; i++) { S.sfx(i % 2 ? "dash" : "whoosh"); S.shake(.05); await S.wait(T / 4); }
    gone = .01; S.fx.item({ dur: .4, step: (it, dt, u) => { gone = Math.max(.01, u); }, done: () => { gone = 1; } }); S.flash("#e8fffb", .4); S.sfx("boom", .8); S.shake(.2);
    for (const f of ds) { f.yaw = ((f.yaw % TAU) + TAU) % TAU; f.faceHome(); S.fx.burst(f.chest(), "wind", 1.7 * m.k); S.fx.shock(ground(f), "#c9fff6", 3.6); f.status.smoke = false; f.move(f.home, .30, easeIn).then(() => { S.shake(.08); S.fx.puff(v3(f.home.x, .15, f.home.z), 8, ["#c9c1b8"], .7); }).catch(() => {}); m.hitOn(f, { kind: "stagger", flash: "#c9fff6" }); }
    await S.wait(.9);
  },

  /* ---------- storm ---------- */
  async thunderpalm(S, m) {
    const { a, d } = m, c = "#9fc4ff"; let on = true, near = 1; const arcs = S.fx.item({ step: it => { if (!on) return false; if (it.t > (it.n || 0)) { it.n = it.t + .05; const h = a.hand(), k = near ? .34 : 1; S.fx.bolt(h, h.clone().add(v3(rnd(-.6, .6), rnd(-.6, .6), rnd(-.6, .6)).multiplyScalar(near ? .55 : 1)), { c, w: .03 * m.k * k, d: .09, amp: .15 * (near ? .6 : 1), branches: 1, seg: 3 }); S.fx.light(h, c, near ? 1.6 : 5, .12); S.fx.emit({ x: h.x, y: h.y, z: h.z, life: .1, size: .34 * (near ? .5 : 1), c: "#cfe0ff", alpha: near ? .3 : .6 }); } } });
    await cast(S, m, [c, "#ffffff"], { big: true, d: .7 }); near = 0; S.sfx("zap"); S.over(a, d, { cut: true, k: 7 }); const start = a.chest();
    await a.dash(a.near(d, .95), { speed: 24 }); S.fx.bolt(start, a.chest(), { c, w: .10, d: .35, amp: .25 }); S.on(d, { k: 9, dist: 3.8 });
    a.play("punch", { from: .13, rate: 1.2, fade: .03 }); await S.wait(.13); on = false; arcs.dead = true; const h = a.hand();
    for (let i = 0; i < 7; i++) S.fx.bolt(h, d.chest().add(v3(-d.dir * rnd(.3, 2.2), rnd(-1, 1.6), rnd(-1.4, 1.4))), { c, w: .055 * m.k, d: rnd(.25, .5), amp: .3 }); S.fx.burst(d.chest(), "bolt", 1.8 * m.k); S.flash("#e8f0ff", .55); S.sfx("thunder"); S.shake(.2); m.hit({ kind: "stagger", flash: "#cfe0ff" });
    await S.wait(.5); S.G.dimT = 0; S.letterbox(false); S.wide(); await a.goHome();
  },
  async bolt(S, m) {
    const { a, d } = m, c = "#9fc4ff"; await cast(S, m, [c, a.look.glow], { big: true, clip: a.monk ? "m_raise" : "summon", d: .75 });
    const top = v3(d.pos.x + rnd(-1, 1), 9, d.pos.z - 1); S.on(d, { cut: true, dist: 6, h: .9, fov: 46 }); S.fx.sigil(v3(d.pos.x, 0, d.pos.z), c, 1.5, .8); await S.wait(.32);
    for (let i = 0; i < 3; i++) S.fx.bolt(top.clone().add(v3(rnd(-1, 1), 0, rnd(-1, 1))), v3(d.pos.x + rnd(-.1, .1), .05, d.pos.z), { c, w: (i ? .07 : .17) * m.k, d: .5, amp: .8, branches: 4, seg: 6 });
    S.flash("#fff", .8); S.sfx("thunder"); S.shake(.24); S.fx.burst(d.chest(), "bolt", 1.8 * m.k); S.fx.shock(ground(d), "#cfe0ff", 3.4); m.hit({ kind: "stagger", flash: "#cfe0ff" }); await S.wait(.8);
  },
  async storm(S, m) { const { a } = m; S.closeup(a, { cut: false, dist: 3.4 }); a.play("m_raise", { loop: true }); S.G.dimT = .5; S.sfx("charge"); S.fx.sigil(a.pos, a.look.glow, 2.4, 1.8); gather(S, () => a.staffTip(), [a.look.glow, "#8fb8ff", "#fff"], 1.1, 2.4, 6); await S.wait(1.1); m.buff(); S.sfx("thunder", .5); S.fx.ring(a.chest(), a.look.glow, 3.2, .6); S.shake(.1);  await S.wait(.4); },
  async thunderfall(S, m) {
    const { a, d } = m, c = "#9fc4ff"; a.status.charging = false; S.letterbox(true); S.title(m.name(), a.look.glow); S.closeup(a); a.play("m_raise", { loop: true }); S.G.dimT = .8; await S.wait(.6); S.on(d, { cut: true, dist: 6.4, h: .8, fov: 48 });
    const n = m.hits.length; for (let i = 0; i < n; i++) { const big = i === n - 1, o = big ? v3() : v3(rnd(-.7, .7), 0, rnd(-.7, .7)), g = ground(d).add(o);
      for (let k = 0; k < (big ? 5 : 1); k++) S.fx.bolt(v3(g.x + rnd(-2, 2), 9, g.z - rnd(0, 2)), g, { c: big ? a.look.glow : c, w: big ? .2 : .09, d: big ? .6 : .28, amp: .8, branches: 3, seg: 6 }); S.flash("#e8f0ff", big ? .85 : .3); S.sfx("thunder", big ? 1 : .5); S.shake(big ? .34 : .1); S.fx.burst(d.chest(), big ? "void" : "bolt", big ? 2.4 : .8); if (big) S.fx.shock(ground(d), a.look.glow, 5); m.hit({ soft: !big, kind: big ? "stagger" : "hurt2", flash: "#cfe0ff" }); await S.wait(big ? .9 : .2); }
  },

  async thunderhawk(S, m) {
    const { a, d } = m, c = "#8fb4ff", dir = a.dir, bird = Promise.all(["HawkSkin", "HawkHard", "HawkWing", "HawkWing"].map(n => S.relic(n, "hawk"))); bird.catch(() => {}); await cast(S, m, [c, "#ffffff"], { big: true, d: .7 }); const [skin, hard, wr, wl] = await bird; a.play("summon", { fade: .08, hold: true }); S.G.dimT = .82;
    const storm = () => new THREE.ShaderMaterial({ side: THREE.DoubleSide, uniforms: { uT: { value: 0 }, uB: { value: 0 }, uE: { value: 1 } }, vertexShader: "attribute vec4 color; uniform float uB; varying vec4 vC; varying vec3 vN, vV, vA, vP; void main(){ vC = vec4(color.rgb * color.rgb, color.a * 255.); vec3 p = position; vP = p; float o = max(0., abs(p.x) - .25); p.y += uB * o * o * .17; p.z -= abs(uB) * o * o * .03; vec4 mv = modelViewMatrix * vec4(p,1.); vN = normalize(normalMatrix * normal); vA = normalize((viewMatrix * vec4(-.35, .80, .48, 0.)).xyz); vV = normalize(-mv.xyz); gl_Position = projectionMatrix * mv; }",
      fragmentShader: `${NOISE} uniform float uT, uE; varying vec4 vC; varying vec3 vN, vV, vA, vP; void main(){ if (abs(vC.a - 8.) < .5) { gl_FragColor = vec4(vC.rgb * 3.4, 1.); return; } vec3 V = normalize(vV), W = normalize(vN); if (dot(W, V) < 0.) W = -W; float f = 1. - max(dot(W, V), 0.), lit = max(dot(W, vA), 0.);
        vec3 q = vP * vec3(2.6, 3.2, 3.4) + vec3(0., 0., uT * 2.2); q += .35 * vec3(sn(q * 2.6), sn(q * 2.6 + 7.), 0.); float r = 1. - abs(sn(q)) * 2.4, s = 1. - abs(sn(q * 2.1 + 11.)) * 2.6, vein = pow(clamp(r, 0., 1.), 18.) + .55 * pow(clamp(s, 0., 1.), 16.), beat = .55 + .45 * sin(uT * 31.) * sin(uT * 17.3 + vP.x * 3.);
        vec3 c = vC.rgb * (.24 + .95 * lit); c += pow(max(dot(W, normalize(V + vA)), 0.), 40.) * vec3(.5, .65, 1.) * .35 + pow(f, 3.) * vec3(.10, .20, .75) + vein * beat * uE * vec3(.55, .85, 2.1) * 1.5; gl_FragColor = vec4(c, 1.); }` });
    const mat = storm(), fly = storm(), hawk = new THREE.Group(), W = [1, -1].map((s, i) => { const p = new THREE.Group(), w = i ? wl : wr; w.material = fly; w.castShadow = false; p.scale.x = s; p.add(w); hawk.add(p); return p; }); for (const p of [skin, hard]) { p.material = mat; p.castShadow = false; hawk.add(p); } hawk.scale.setScalar(1.22 * m.k);
    const C = new THREE.CatmullRomCurve3([v3(a.pos.x - dir * 7, 9, -9), v3(a.pos.x - dir * 3.2, 5.0, -3.6), v3(a.pos.x - dir * .4, 3.5, -.6), v3(0, 4.1, .8), v3(d.pos.x - dir * 1.8, 3.0, d.pos.z + .2), v3(d.pos.x, 1.2, d.pos.z), v3(d.pos.x + dir * 3, 3.2, d.pos.z - 1.5), v3(d.pos.x + dir * 9, 9, -6)]);
    const D = 2.2, hitAt = .70, P = v3(), Q = v3(); let bt = 0; S.sfx("thunder", .5); S.flash("#cfe0ff", .3);
    S.shot(v3(a.pos.x + dir * 3.6, .8, 6.8), v3(a.pos.x - dir * .4, 3.0, -1), { cut: true, fov: 52 }); S.cam.follow = () => { S.cam.k = 5; S.cam.lookT.set(P.x * .8, clamp(P.y * .72, 1.1, 3.6), 0); S.cam.posT.x = P.x * .45; };
    S.fx.mesh(hawk, D, (it, dt, u) => { const w = u < hitAt ? .72 * Math.pow(u / hitAt, 1.45) : .72 + .28 * (u - hitAt) / (1 - hitAt); C.getPoint(w, P); C.getPoint(Math.min(1, w + .02), Q); hawk.position.copy(P); hawk.lookAt(Q); const dive = smooth(clamp((w - .5) * 6, 0, 1)) * (w < .73 ? 1 : 0), f = Math.sin(it.t * 11) * .55 * (1 - dive) + .15; W[0].rotation.z = f + dive * .55; W[1].rotation.z = -f - dive * .55; W[0].rotation.y = -dive * .5; W[1].rotation.y = dive * .5; mat.uniforms.uT.value = fly.uniforms.uT.value = S.G.time; fly.uniforms.uB.value = -Math.cos(it.t * 11) * .85 * (1 - dive) - .25 + dive * .75; mat.uniforms.uE.value = fly.uniforms.uE.value = 1 + dive * 1.2;
      if (it.t > bt) { bt = it.t + .07; const s = pick([-1, 1]), t = v3(s * rnd(.8, 2), .1, rnd(-.3, .8)).applyMatrix4(hawk.matrixWorld); S.fx.bolt(P.clone(), t, { c, w: .035, d: .14, amp: .25, branches: 1, seg: 3 }); S.fx.light(P, c, 14, .16); }
      for (let i = 0; i < 4; i++) { const t = v3(rnd(-2.2, 2.2), .05, rnd(-.9, .2)).applyMatrix4(hawk.matrixWorld); S.fx.emit({ x: t.x, y: t.y, z: t.z, life: rnd(.25, .5), size: rnd(.1, .26), c: pick([c, "#ffffff", "#5f8dff"]), gain: 1.7 }); } });
    await S.wait(D * hitAt); S.cam.follow = null; S.on(d, { dist: 5.4, h: 1.2, fov: 44, k: 8 }); for (let i = 0; i < 8; i++) S.fx.bolt(d.chest(), d.chest().add(v3(rnd(-2.6, 2.6), rnd(-1, 2.6), rnd(-1.5, 1.5))), { c, w: .055 * m.k, d: rnd(.25, .55), amp: .35 });
    S.flash("#e8f0ff", .7); S.sfx("thunder"); S.sfx("boom", 1); S.shake(.28); S.fx.burst(d.chest(), "bolt", 2.1 * m.k); S.fx.shock(ground(d), "#cfe0ff", 4.2); m.hit({ kind: "stagger", flash: "#cfe0ff" }); S.G.dimT = .2; await S.wait(1.0); mat.dispose(); fly.dispose();
  },

  /* ---------- water and ice ---------- */
  async tidewyrm(S, m) {
    const { a, d, ds } = m, c = ["#5cc3ee", "#e9fbff", "#1f86c9"], skull = Promise.all([S.relic("WyrmSkin", "wyrm"), S.relic("WyrmHard", "wyrm")]); skull.catch(() => {}); await cast(S, m, c, { big: true, d: .9 }); const parts = await skull; a.play("summon", { fade: .08, hold: true }); S.sfx("water"); S.shake(.1);
    const c0 = mid(ds), dir = a.dir, L = Math.abs(c0.x - a.pos.x), at = (x, y, z) => v3(a.pos.x + dir * x, y, (x < L * .5 ? a.pos.z : c0.z) + z);
    const curve = new THREE.CatmullRomCurve3([at(-1.7, -2.4, -1.5), at(-2.1, .8, -1.6), at(-1.6, 3.3, -1.1), at(.2, 4.45, .1), at(L * .52, 3.75, .9), at(L * .80, 2.35, .5), at(L, 1.10, 0), at(L + 1.15, .20, -.30), at(L + 2.1, -1.5, -.45), at(L + 2.3, -4.2, -.45)]); curve.arcLengthDivisions = 400;
    const D = 2.0, hitAt = .56, len = .52, N = 120, P = v3(), T = v3(), X = v3(), Y = v3(), Z = v3(0, 0, 1), hx = v3(); let aim = 0, near = 9; for (let i = 0; i <= 200; i++) { const q = curve.getPointAt(i / 200, P).distanceTo(X.set(c0.x, 1.1, c0.z)); if (q < near) { near = q; aim = i / 200; } }
    const hide = scaly(N, 16, { deep: [.002, .018, .070], mid: [.010, .120, .300], edge: [.020, .130, .220], belly: [.20, .46, .58], run: [.02, .13, .20], rim: [.10, .36, .56], fin: [.030, .26, .48] }, { fin: true }), slick = wetSkin(), head = headOf(parts, slick), g = new THREE.Group(); g.add(hide.mesh, head); const rise = at(-2.0, .1, -1.6), fall = at(L + 1.35, .1, -.35); let wet = 0;
    S.fx.spray(rise, 34, { kind: 0, c, s0: 1, s1: 4, up: 6, size: .24, life: 1.1, grav: 10, floor: true }); S.fx.shock(rise, "#8fe0ff", 2.4, false);
    S.fx.mesh(g, D, (it, dt, u) => {
      const w = u / hitAt, h = w < 1 ? aim * (.60 * easeOut(w * .7) / easeOut(.7) + .40 * w * w) : aim + (u - hitAt) * 1.75, time = S.G.time;
      for (let i = 0; i <= N; i++) {
        const k = i / N, t = clamp(h - len * (1 - k), 0, 1); curve.getPointAt(t, P); curve.getTangentAt(t, T); X.copy(Z).addScaledVector(T, -T.z).normalize().multiplyScalar(dir); Y.crossVectors(T, X).multiplyScalar(dir > 0 ? -1 : 1); if (Y.x * -dir * T.y + Y.y * dir * T.x < 0) Y.negate();
        const sway = Math.sqrt(1 - k) * .22; P.addScaledVector(X, Math.sin(k * 11 - time * 7) * sway).addScaledVector(Y, Math.cos(k * 8 - time * 6) * sway * .5); const r = (.015 + .40 * Math.pow(Math.sin(Math.PI * Math.min(1, k * .60 + .005)), .75)) * m.k * (1 - .12 * smooth((k - .86) / .14));
        hide.ring(i, P, X, Y, T, r, r * (.55 + .35 * Math.sin(Math.PI * k)) + .10);
      }
      hide.show(S.G.time);
      const h1 = Math.min(1, h); curve.getPointAt(h1, P); curve.getTangentAt(Math.min(.999, h1), T); hx.copy(P); head.position.copy(P).addScaledVector(T, .40 * m.k); head.up.copy(Y); head.lookAt(P.x + T.x * 5, P.y + T.y * 5, P.z + T.z * 5); head.scale.setScalar(1.28 * m.k); head.visible = P.y > -1.2;
      if (!wet && P.y < .25 && u > .5) { wet = 1; S.fx.spray(fall, 46, { kind: 0, c, s0: 1, s1: 5, up: 6, size: .24, life: 1.2, grav: 10, floor: true }); S.fx.shock(fall, "#8fe0ff", 2.8, false); S.sfx("water"); }
      for (let i = 0; i < 6; i++) { const t = clamp(h1 - Math.random() * len, 0, 1); curve.getPointAt(t, X); if (X.y > 0) S.fx.emit({ x: X.x + rnd(-.4, .4), y: X.y + rnd(-.4, .4), z: X.z + rnd(-.4, .4), vx: rnd(-1, 1), vy: rnd(-.5, 1.2), vz: rnd(-1, 1), grav: 8, life: .6, size: .16, c: pick(c), gain: 1.6, floor: true }); }
    });
    S.shot(v3(a.pos.x - dir * 1.2, .55, 7.6), v3(a.pos.x + dir * .6, 2.3, 0), { cut: true, fov: 50 }); S.cam.follow = () => { S.cam.k = 4; S.cam.lookT.set(hx.x * .75, clamp(hx.y * .7, 1, 2.6), 0); S.cam.posT.x = hx.x * .55; };
    await S.wait(D * hitAt); S.cam.follow = null; S.sfx("boom", 1); S.sfx("water"); S.shake(.28); S.flash("#bfeaff", .45);
    for (const f of ds) { S.fx.burst(f.chest(), "water", 2 * m.k); S.fx.shock(ground(f), "#8fe0ff", 3.6, false); S.fx.spray(ground(f), 40, { kind: 0, c, s0: 1, s1: 4, up: 5, size: .22, life: 1.1, grav: 11, floor: true }); m.hitOn(f, { kind: "stagger", flash: "#8fe0ff" }); }
    S.G.dimT = .2; await S.wait(1.1); slick.dispose();
  },

  /* ---------- earth ---------- */
  async stonefang(S, m) {
    const { a, ds } = m, c0 = mid(ds); await cast(S, m, ["#ffcf8a", "#c9a067"], { big: true, d: .6 }); S.shot(v3(a.pos.x - a.dir * 1.8, 1.5, a.pos.z + 4.4), v3(a.pos.x + a.dir * 2.2, .9, 0), { cut: true, fov: 46 });
    a.play("slam", { fade: .06 }); await S.wait(.40); S.sfx("boom", .8); S.shake(.2); S.fx.shock(ground(a), "#ffcf8a", 2.6);
    const fang = (p, s, tilt, d = 1.4) => { const o = S.prop("StoneFang"); o.position.set(p.x, 0, p.z); o.rotation.set(rnd(-.15, .15), rnd(0, TAU), -a.dir * tilt); S.fx.mesh(o, d, (it, dt, u) => { const k = easeOut(clamp(u * 9, 0, 1)), q = easeIn(clamp(u * 4 - 3, 0, 1)); o.scale.setScalar(s); o.position.y = -2.1 * s * (1 - k) - 2.3 * s * q; }); S.fx.puff(v3(p.x, .15, p.z), 5, ["#a79480", "#8f7d6b"], .7); S.fx.spray(v3(p.x, .2, p.z), 7, { kind: 4, c: ["#8c725c", "#5d4a3c", "#c0a585"], s0: 1.5, s1: 4, up: 3, size: .16, life: 1, grav: 13, floor: true, spin: 9, gain: 1 }); };
    S.sfx("rock"); const start = a.pos.clone().add(v3(a.dir * 1.1, 0, 0)); S.cam.k = 5;
    for (let i = 0; i < 7; i++) { const u = i / 6; for (const f of ds) { const p = start.clone().lerp(f.pos, u * .9); fang(p.add(v3(0, 0, rnd(-.18, .18))), (.32 + u * .42) * m.k, .35); } S.cam.lookT.x = start.x + (c0.x - start.x) * u; S.shake(.06); await S.wait(.055); }
    for (const f of ds) { for (let i = 0; i < 5; i++) { const q = i / 5 * TAU; fang(f.pos.clone().add(v3(Math.cos(q) * .62, 0, Math.sin(q) * .5)), rnd(.75, 1.05) * m.k, Math.cos(q) * .35 * -a.dir); } S.fx.burst(f.chest(), "earth", 1.6 * m.k); S.fx.shock(ground(f), "#e8c890", 3); m.hitOn(f, { kind: "stagger", flash: "#ffe2b0" }); f.move(v3(f.home.x, .55, f.home.z), .16, easeOut).then(() => f.move(f.home, .34, easeIn)).catch(() => {}); }
    S.sfx("boom", 1); S.shake(.26); S.G.dimT = 0; await S.wait(1.1);
  },

  async mountainfist(S, m) {
    const { a, d } = m, dir = a.dir, c = ["#ffcf8a", "#c9a067"], base = v3(d.pos.x - dir * 4.1, 0, d.pos.z - .35); await cast(S, m, c, { big: true, d: .6 }); a.play("slam", { fade: .06 });
    S.shot(v3(d.pos.x + dir * 1.2, .55, 5.4), v3(base.x + dir * 1.5, 2.25, 0), { cut: true, fov: 58 }); await S.wait(.38); S.sfx("rock"); S.shake(.16);
    const o = S.stoneFist(a), g = new THREE.Group(); g.add(o); o.rotation.y = -Math.PI / 2 + dir * .5; g.position.copy(base); g.scale.setScalar(1.15); let ph = 0, u0 = 0;
    const debris = (p, n, s = 1) => { S.fx.spray(p, n, { kind: 4, c: ["#8c8592", "#5b5665", "#a39ba6"], s0: 2 * s, s1: 6 * s, up: 3 * s, size: .2, life: 1.1, grav: 13, floor: true, spin: 9, gain: 1, r: .4 }); for (let i = 0; i < n / 3; i++) S.fx.emit({ kind: 2, x: p.x + rnd(-.8, .8), y: .2, z: p.z + rnd(-.6, .6), vx: rnd(-1.4, 1.4), vy: rnd(.3, 1.4), life: 1.2, size: .5, size1: 1.7, alpha: .4, gain: 1, c: "#a79f98" }); };
    S.fx.mesh(g, 3.3, (it, dt) => { if (ph === 0) { const k = easeOut(it.t * 1.9); g.position.y = -5.6 * (1 - k); g.rotation.z = dir * .22 * k + Math.sin(it.t * 34) * .008; if (k < .97 && Math.random() < .6) debris(base, 4, .6); } else if (ph === 1) { u0 += dt; g.rotation.z = dir * (.22 - 1.80 * Math.pow(clamp(u0 / .22, 0, 1), 2.2)); } else { u0 += dt; g.position.y = -3.4 * easeIn(clamp((u0 - .75) / .7, 0, 1)); } });
    S.fx.shock(base, c[0], 3); debris(base, 26); await S.wait(.30); S.sfx("boom", .7); await S.wait(.55); S.sfx("whoosh"); ph = 1; u0 = 0; await S.wait(.21); ph = 2; u0 = 0;
    S.on(d, { dist: 6.4, h: 1.3, fov: 46, k: 9 }); S.sfx("boom", 1.5); S.sfx("rock"); S.shake(.42); S.flash("#ffe2b0", .5); S.slowmo(.18); S.fx.burst(d.chest(), "earth", 2.2 * m.k); S.fx.shock(ground(d), "#ffcf8a", 5.4); S.fx.shock(ground(d), "#ffffff", 3); debris(ground(d), 46, 1.15); m.hit({ kind: "stagger", flash: "#ffe2b0" }); d.move(v3(d.home.x + dir * .9, 0, d.home.z + .5), .16, easeOut).catch(() => {}); S.G.dimT = .1;
    await S.wait(1.05); if (d.hp > 0) d.stepTo(d.home, .4).catch(() => {}); await S.wait(.45);
  },

  /* ---------- void ---------- */
  async orbs(S, m) {
    const { a, d } = m, g1 = a.monk ? a.look.glow : "#c79bff", c = [g1, "#7a4fd1"]; await cast(S, m, c, { clip: a.monk ? "m_cast" : "seal", d: .5 }); if (!a.monk) a.play("cast"); S.over(a, d, { k: 4 });
    const at = () => (a.monk ? a.staffTip() : a.hand()).add(v3(0, .1, 0)), O = [0, 1, 2].map(() => S.fx.orb(.19 * m.k, "#2a0a4a", "#8a4be0", "#f1e0ff", .25)); let hold = true; O.forEach(o => S.scene.add(o));
    S.fx.item({ step: it => { if (!hold) return false; const p = at(); O.forEach((o, i) => { const q = it.t * 7 + i * TAU / 3, r = Math.min(.55, it.t * 1.6); o.position.set(p.x + Math.cos(q) * r * .4, p.y + Math.sin(q) * r, p.z + Math.cos(q) * r); }); } }); await S.wait(.45); hold = false;
    await Promise.all(O.map(async (o, i) => { await S.wait(i * .13); const p = o.position.clone(); S.scene.remove(o); S.sfx("whoosh"); const f = fly(S, p, d.chest(), .5, { obj: o, arc: [.9, .1, .5][i], side: [.5, -.9, .9][i] * .6, ease: u => u * u * (1.6 - .6 * u), trail: q => { S.fx.emit({ x: q.x, y: q.y, z: q.z, life: .4, size: .5, c: pick(c), gain: 1.8 }); } }); S.scene.add(o); await f; S.fx.burst(d.chest(), "void", .85); m.hit({ soft: i < 2, flash: "#d9bfff" }); }));
    if (m.heals.length) { S.fx.item({ dur: .5, step: () => { const s = d.chest(), e = a.chest(); for (let i = 0; i < 2; i++) S.fx.emit({ x: s.x, y: s.y + rnd(-.3, .3), z: s.z + rnd(-.3, .3), vx: (e.x - s.x) * 1.9, vy: rnd(.2, 1.2), vz: (e.z - s.z) * 1.9, life: .52, size: .28, c: g1, gain: 2 }); } }); await S.wait(.6); m.heals.forEach(S.applyHeal); S.fx.burst(a.chest(), "spirit", .6); } await S.wait(.35);
  },
  async voidlotus(S, m) {
    const { a, d } = m, c = ["#d08cff", "#ff6ad5", "#7a2fd1"]; await cast(S, m, c, { big: true, d: 1.05 }); S.G.dimT = .80; a.play("crush", { fade: .08, hold: true }); S.sfx("void");
    S.shot(v3(d.pos.x - d.dir * -2.4, 1.0, d.pos.z + 6.2), v3(d.pos.x, 1.35, d.pos.z), { cut: true, fov: 44 }); S.cam.posT.z -= 1.2; S.cam.k = .9; S.fx.sigil(d.pos, c[0], 2.6, 2.6, 2);
    const lot = new THREE.Group(), pet = []; lot.position.copy(ground(d));
    for (const [n, s, off, tilt] of [[8, 1.2, 0, .86], [6, 1.0, .4, .58], [5, .78, .1, .34]]) for (let i = 0; i < n; i++) { const p = new THREE.Group(), o = new THREE.Mesh(petal(), n === 8 ? frost([.022, .004, .055], [.17, .035, .34], [.55, .16, .80], .40) : frost([.045, .005, .085], [.36, .07, .52], [1.0, .40, 1.15], .40)); p.rotation.y = i / n * TAU + off; p.add(o); o.scale.setScalar(.01); lot.add(p); pet.push([o, s * m.k, tilt, i * .025]); }
    let close = 0, gone = 0; S.fx.mesh(lot, 3.2, (it, dt) => { for (const [o, s, tilt, dl] of pet) { const k = easeOut((it.t - dl) * 1.9); const z = Math.max(.01, s * 1.55 * k * (1 - gone)); o.scale.set(z * 1.25, z, z); o.rotation.x = 1.30 * tilt * k * (1 - close) - .16 * close; o.material.uniforms.uK.value = Math.min(1, .15 + k); } lot.rotation.y += dt * (.35 + close * 3); });
    d.move(v3(d.home.x, .5, d.home.z), .8, smooth).catch(() => {}); d.play("stun", { loop: true, fade: .3 });
    S.fx.item({ dur: 1.75, step: it => { const p = d.chest(); for (let i = 0; i < 7; i++) { const q = rnd(0, TAU), r = rnd(1.4, 3.4); S.fx.emit({ kind: 1, x: p.x + Math.cos(q) * r, y: rnd(.1, 3.2), z: p.z + Math.sin(q) * r, vx: -Math.cos(q) * r * 2.6 - Math.sin(q) * 3, vy: rnd(-.6, .6), vz: -Math.sin(q) * r * 2.6 + Math.cos(q) * 3, life: .38, size: .14, c: pick(c), gain: 2.6 }); } } });
    const core = S.fx.orb(.72, "#000000", "#1a0630", "#e06aff", .12); core.position.copy(d.chest()).setY(2.05); S.fx.mesh(core, 1.95, (it, dt, u) => { core.scale.setScalar(Math.max(.01, smooth(clamp(u * 3 - 1.1, 0, 1)) * (1 - easeIn(clamp(u * 5 - 4, 0, 1))))); });
    await S.wait(1.05); S.fx.item({ dur: .5, step: (it, dt, u) => { close = easeIn(u); } }); await S.wait(.52); close = 1; S.sfx("void"); await S.wait(.36);
    gone = 1; S.G.dimT = 0; S.slowmo(.25); S.flash("#f3d8ff", .9); S.sfx("boom", 1.4); S.shake(.4); const p = d.chest(); S.fx.burst(p, "void", 3.4 * m.k); S.fx.ring(p, "#ff9ae8", 6, .8, { w: .08 }); S.fx.ring(p, "#d08cff", 4.4, .6); S.fx.shock(ground(d), "#d08cff", 6);
    S.fx.spray(p, 60, { kind: 3, c: ["#c24fd6", "#ff9ae8", "#5a1c78"], s0: 1, s1: 6, size: .22, size1: .16, life: 2, drag: 1.6, grav: 1.2, spin: 6, gain: 1.3, fade: .5 });
    m.hit({ kind: "stagger", flash: "#e8b8ff" }); d.move(d.home, .35, easeIn).catch(() => {}); await S.wait(1.25);
  },
  /* ---------- fire, storm, ice, earth: the later techniques ---------- */
  async emberheart(S, m) {
    const { a } = m; await cast(S, m, ["#ffb347", "#ff5a1f", "#fff1c2"], { d: .5 }); S.closeup(a, { cut: false, dist: 2.7, h: 1.0 }); a.play("summon", { rate: 1.1, hold: true }).catch(() => {}); await S.wait(.38); a.shout = 1; S.sfx("fire"); S.sfx("boom", .6); S.shake(.12); S.flash("#ff8a3c", .35);
    S.fx.shock(ground(a), "#ff7a2a", 3.4); S.fx.burst(a.chest(), "fire", .8); S.fx.item({ dur: 1.1, step: (it, dt, u) => { const c = a.chest(); S.fx.light(c.clone().add(v3(0, 0, .8)), "#ff7a2a", 14, .1); S.fx.fire(v3(a.pos.x, rnd(.05, 1.2), a.pos.z - .22), u > .8 ? 1 : 8, { r: .55, s: .46, up: 2.8, life: .42 }); if (Math.random() < .5) S.fx.emit({ x: a.pos.x + rnd(-.7, .7), y: rnd(0, 1.6), z: a.pos.z + rnd(-.4, .5), vy: rnd(1.5, 4), vx: rnd(-.6, .6), life: .8, size: .06, c: "#ffb35a", gain: 2.2 }); } });
    m.buff(); await S.wait(1.1); a.shout = 0; await S.wait(.15);
  },
  async blacksun(S, m) {
    const { a, d } = m; S.letterbox(true); S.title(m.name(), "#c01830"); S.sfx("void"); a.play("seal", { loop: true }); S.G.dimT = .55; eyeShot(S, a); await S.wait(.45); eyes(S, a, "#ff1a24", 1.2); S.sfx("charge"); await S.wait(.75);
    S.world.setTheme("crimson"); S.G.warp = .25; S.G.dimT = .35; a.play("cast", { hold: true }).catch(() => {}); S.shot(v3(d.pos.x + a.dir * -2.6, .55, d.pos.z + 4.6), v3(d.pos.x, 1.75, d.pos.z - .4), { cut: true, fov: 46 }); S.cam.posT.z += .7; S.cam.k = .9;
    const sun = new THREE.Group(), disc = new THREE.Mesh(new THREE.CircleGeometry(2.6, 80), new THREE.MeshBasicMaterial({ color: "#020003", fog: false })), halo = new THREE.Mesh(new THREE.PlaneGeometry(13, 13), new THREE.ShaderMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, uniforms: { uT: S.world.state.uT, uA: { value: 0 } }, vertexShader: "varying vec2 vP; void main(){ vP = position.xy; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }", fragmentShader: NOISE + "uniform float uT, uA; varying vec2 vP; void main(){ float r = length(vP) / 2.6, a = atan(vP.y, vP.x), n = sn(vec3(cos(a) * 2.4, sin(a) * 2.4, r * 1.5 - uT * .9)); float k = smoothstep(2.3 + n * .7, 1., r) * step(.96, r); gl_FragColor = vec4(mix(vec3(.7, .02, .03), vec3(2.2, .55, .35), pow(k, 5.)), k * k * uA); }" }));
    halo.position.z = -.05; sun.add(halo, disc); S.fx.mesh(sun, 3.1, (it, dt, u) => { const k = easeOut(it.t * 1.5); sun.position.set(d.pos.x + a.dir * .4, 3.5, -9); sun.scale.setScalar(Math.max(.01, k * Math.min(1, (1 - u) * 5))); halo.material.uniforms.uA.value = k; });
    await S.wait(.65); S.sfx("fire"); S.sfx("boom", 1); S.shake(.16); m.hit({ kind: "stagger", flash: "#7a0a18" }); S.impact(d.chest()); S.fx.blackfire(d.chest(), 14, .5, 1.6);
    S.fx.shade(d.pos, 1.7 * m.k, 2.2, { c: "#050006", a: .9 }); S.fx.item({ dur: 1.9, step: (it, dt, u) => { const h = 2.3 * m.k * Math.min(1, it.t * 3), n = u > .75 ? 3 : 9; for (let i = 0; i < n; i++) { const y = Math.random() ** 1.5 * h; S.fx.blackfire(v3(d.pos.x, y, d.pos.z), 1, .66 - y * .16, 1.45); } if (u < .8) for (let i = 0; i < 2; i++) { const q = rnd(0, TAU), r = rnd(.6, 1.7) * Math.min(1, it.t * 1.5); S.fx.blackfire(v3(d.pos.x + Math.cos(q) * r, .05, d.pos.z + Math.sin(q) * r), 1, .1, .85); } S.fx.light(d.chest().add(v3(0, 0, 1.3)), "#ff1a2a", 9, .12); } });
    await S.wait(1.9); S.letterbox(false); S.G.warp = 0; await S.wait(.2);
  },
  async thunderstep(S, m) {
    const { a, d } = m, c = "#9fc4ff"; S.over(a, d, { k: 5 }); a.play("seal", { loop: true, fade: .05 }); S.sfx("zap"); const it = crackle(S, () => a.chest(), c, .45); await S.wait(.42); S.fx.kill(it);
    const from = a.chest(), to = v3(d.pos.x - d.dir * 1.15, 0, d.pos.z), end = to.clone().setY(1.2); a.gone = 1; S.sfx("thunder"); S.flash("#dfe9ff", .5); S.fx.shock(ground(a), c, 1.8); for (let i = 0; i < 3; i++) S.fx.bolt(from, end, { c, w: .10 * m.k - i * .02, d: .34, amp: .55, branches: 3 }); S.on(d, { cut: true, dist: 4.4, h: 1.3 });
    a.pos.copy(to); a.face(d.pos); a.yaw = a.yawT; a.rearm(); await S.wait(.09); a.gone = 0; a.play("slash", { fade: .02, from: .16, rate: 1.5 }).catch(() => {}); S.fx.arc(d.chest(), v3(-a.dir, 0, 0), c, { r: 1.6 * m.k, spin: .5, gain: 2.2 }); S.fx.burst(d.chest(), "bolt", 1.4 * m.k); S.fx.shock(ground(d), c, 2.6); S.shake(.16); m.hit({ kind: "stagger", flash: "#cfe0ff" }); await S.wait(.42);
    a.rearm(); a.gone = 1; S.fx.bolt(a.chest(), a.home.clone().setY(1.2), { c, w: .06, d: .26, amp: .45 }); S.sfx("zap"); a.pos.copy(a.home); a.faceHome(); a.yaw = a.yawT; S.wide(6); await S.wait(.1); a.gone = 0; m.buff(); a.idle(.05); await S.wait(.35);
  },
  async glaciertomb(S, m) {
    const { a, d } = m, c = ["#e6faff", "#9bd8f7"]; await cast(S, m, c, { big: true, d: .6 }); a.play("crush", { hold: true }).catch(() => {}); S.shot(v3(d.pos.x - a.dir * 1.5, .7, d.pos.z + 4.7), v3(d.pos.x, 1.15, d.pos.z), { cut: true, fov: 40 }); S.cam.posT.z -= .7; S.cam.k = .9; S.G.dimT = .4;
    S.fx.shade(d.pos, 2.0 * m.k, 2.4, { c: "#cfeeff", a: .7 }); S.sfx("ice"); d.rime = true; const n = 15, L = [], ice = clearIce();
    for (let i = 0; i < n; i++) { const o = S.prop("IceLance", ice), q = i / n * TAU + rnd(-.2, .2), in_ = i % 3 === 0, r = in_ ? .34 : rnd(.55, .85), h = (in_ ? rnd(2.1, 2.6) : rnd(1.15, 1.8)) * m.k; o.position.set(d.pos.x + Math.cos(q) * r, -.4, d.pos.z + Math.sin(q) * r); o.rotation.set(Math.sin(q) * -.32 * (in_ ? -.5 : 1), q, Math.cos(q) * -.32 * (in_ ? -.5 : 1)); L.push(o); const t0 = .05 + i * .035; S.fx.mesh(o, 2.05, it => { const k = easeOut((it.t - t0) * 4), out = clamp((it.t - 1.85) * 5, 0, 1); o.scale.set(2.5 * k * (1 - out), h * k * 1.05, 2.5 * k * (1 - out)); o.position.y = -.4 + h * .40 * k; }); if (i % 4 === 0) S.sfx("star"); }
    S.fx.item({ dur: 1.5, step: () => { const q = rnd(0, TAU), r = rnd(.3, 1.4); S.fx.emit({ kind: 2, x: d.pos.x + Math.cos(q) * r, y: rnd(0, .5), z: d.pos.z + Math.sin(q) * r, vy: rnd(.1, .5), life: 1.2, size: .3, size1: 1, alpha: .28, gain: 1, c: "#e6f6ff" }); S.fx.emit({ x: d.pos.x + rnd(-1, 1), y: rnd(.3, 2.4), z: d.pos.z + rnd(-.6, .9), vy: -.3, life: .9, size: .05, c: "#ffffff", gain: 2 }); } });
    await S.wait(.95); a.play("crush", { from: .78, hold: true }).catch(() => {}); await S.wait(.1); S.sfx("ice"); S.sfx("boom", .8); S.flash("#e6faff", .45); S.shake(.2); S.fx.burst(d.chest(), "ice", 2.0 * m.k); S.fx.shock(ground(d), "#bfefff", 3.4); d.rime = false; m.hit({ flash: "#cfeeff" }); await S.wait(1.0);
    for (const o of L) S.fx.spray(o.position, 4, { kind: 4, c, s0: 1, s1: 4, size: .15, life: .9, grav: 11, floor: true, spin: 8, gain: 1.1 }); S.sfx("star"); await S.wait(.35);
  },
  async quagmire(S, m) {
    const { a, ds } = m, c0 = mid(ds); a.play("slam", { fade: .07, hold: true }).catch(() => {}); S.over(a, m.d, { k: 4 }); await S.wait(.42); S.sfx("rock"); S.shake(.1); S.fx.shock(ground(a), "#8c725c", 1.8); S.fx.shade(a.pos, .8, 2.4, { c: "#4b3a28", a: .96, to: v3(c0.x, 0, c0.z), w: .95, wob: .2, mud: 1 }); S.fx.item({ dur: .5, step: (it, dt, u) => { for (let i = 0; i < 3; i++) S.fx.emit({ kind: 0, solid: true, x: a.pos.x + (c0.x - a.pos.x) * u + rnd(-.3, .3), y: .05, z: a.pos.z + rnd(-.3, .3), vx: rnd(-1, 1), vy: rnd(1, 3.4), vz: rnd(-1, 1), grav: 11, life: .7, size: rnd(.05, .13), size1: .04, floor: true, gain: 1, c: pick(["#3a2c1d", "#5b4834"]) }); } }); await S.wait(.3);
    S.shot(v3(c0.x - a.dir * 1.8, 1.5, 5.2), v3(c0.x, .75, c0.z), { cut: true, fov: 40 }); S.sfx("water");
    for (const f of ds) { S.fx.shade(f.pos, 1.95 * m.k, 2.5, { c: "#5b4834", a: .97, wob: .13, mud: 1 });
      // bubbles rise in the mud, swell and burst; thick strands hold on to the legs
      const mud = new THREE.MeshPhysicalMaterial({ color: "#4a3824", roughness: .55, clearcoat: .25, clearcoatRoughness: .45, envMapIntensity: .45 }); for (let i = 0; i < (S.fx.low ? 7 : 15); i++) { const q = i * 2.4, r = rnd(.35, 1.35) * m.k, o = new THREE.Mesh(new THREE.SphereGeometry(1, 20, 12), mud), z = rnd(.09, .21), t0 = i * .10 + rnd(0, .15), at = v3(f.home.x + Math.cos(q) * r, 0, f.home.z + Math.sin(q) * r * .85); o.castShadow = o.receiveShadow = true; S.fx.mesh(o, t0 + .62, it => { const k = clamp((it.t - t0) / .55, 0, 1); o.visible = k > 0 && k < 1; o.scale.set(z * easeOut(k), z * (.35 + .75 * k) * easeOut(k), z * easeOut(k)); o.position.set(at.x, .015, at.z); if (k >= 1 && !o.done) { o.done = 1; S.fx.spray(at.clone().setY(.1), 7, { kind: 0, solid: true, c: ["#5b4834", "#3a2c1d"], s0: .5, s1: 1.8, up: 1.6, size: .055, size1: .03, life: .6, grav: 9, floor: true, gain: 1 }); S.fx.ring(at.clone().setY(.04), "#8c725c", z * 2.2, .4, { flat: true, w: .10, gain: .5 }); } }); }
      for (let i = 0; i < 5; i++) { const joint = ["shinL", "shinR", "thighL", "thighR", "shinL"][i], q = i * 1.3 + .4, cv = new THREE.CatmullRomCurve3([v3(f.home.x + Math.cos(q) * .62, -.10, f.home.z + Math.sin(q) * .5 + .05), v3(f.home.x + Math.cos(q) * .40, .20, f.home.z + Math.sin(q) * .36 + .08), v3(f.home.x + Math.cos(q + .7) * .20, .42 + .10 * (i % 3), f.home.z + Math.sin(q + .7) * .18 + .06), v3(f.home.x + Math.cos(q + 1.6) * .12, .60 + .12 * (i % 3), f.home.z + .02)]); liquid(S, cv, .055 + .012 * (i % 2), { d: 1.9, len: 1.0, over: 1.0, c: i % 2 ? "#3f2f1f" : "#55422d", glow: 0, dull: 1, delay: i * .06, ease: u => easeOut(u * 2.2), still: true }); }
      f.move(v3(f.home.x, -.42, f.home.z), 1.0, smooth).catch(() => {}); f.play("stagger", { rate: .55, hold: true }).catch(() => {}); }
    S.fx.item({ dur: 1.7, step: () => { for (const f of ds) { const q = rnd(0, TAU), r = rnd(.2, 1.5); if (Math.random() < .6) S.fx.emit({ solid: true, x: f.home.x + Math.cos(q) * r, y: .04, z: f.home.z + Math.sin(q) * r, vy: rnd(.6, 2.4), grav: 8, life: .7, size: rnd(.06, .16), size1: .05, c: pick(["#2c1f13", "#46331f"]), gain: 1, floor: true }); if (Math.random() < .25) S.fx.ring(v3(f.home.x + Math.cos(q) * r, .05, f.home.z + Math.sin(q) * r), "#6b523a", .28, .5, { flat: true, w: .14, r0: .02, gain: .9 }); } } });
    await S.wait(1.0); S.sfx("rock"); S.shake(.1); for (const f of ds) { S.fx.burst(ground(f), "earth", 1.1 * m.k); m.hitOn(f, { kind: "hurt2", flash: "#8c725c" }); } await S.wait(.6); for (const f of ds) f.move(f.home, .4, easeOut).catch(() => {}); await S.wait(.5);
  },

  /* ---------- spirit and void ---------- */
  // A bell, a column of light, and everything foul leaves the body as black smoke
  async purify(S, m) {
    const { a } = m, all = S.teamOf(a).filter(f => f.hp > 0), o = mid(all); a.play(a.monk ? "m_raise" : "seal", { loop: true }); S.closeup(a, { cut: false, dist: 3.0, h: .7 }); S.sfx("gong"); S.G.dimT = .45; for (const f of all) S.fx.sigil(f.pos, "#ffe7a8", 1.35, 1.9);
    await S.wait(.42); if (all.length > 1) S.shot(v3(o.x + a.dir * 1.4, 1.5, o.z + 6), v3(o.x, 1.1, o.z), { k: 5 }); S.sfx("heal");
    for (const f of all) { S.fx.pillar(f.pos, "#ffdf9a", { r: .80, h: 6.5, d: 1.35, gain: .62 }); S.fx.pillar(f.pos, "#fff6de", { r: .46, h: 6.5, d: 1.15, gain: .40 }); S.fx.light(f.chest().add(v3(0, .4, .9)), "#ffe7a8", 14, 1.1); S.fx.shock(ground(f), "#ffe7a8", 2.4, false); }
    S.fx.item({ dur: 1.05, step: (it, dt, u) => { for (const f of all) { for (let i = 0; i < 3; i++) { const q = rnd(0, TAU), r = rnd(.15, .8); S.fx.emit({ x: f.pos.x + Math.cos(q) * r, y: rnd(0, 1.2), z: f.pos.z + Math.sin(q) * r, vy: rnd(1, 3.2), life: .8, size: rnd(.04, .11), c: pick(["#fff0c0", "#ffffff", "#ffe7a8"]), gain: 2 }); }
      if (u < .55) { const p = f.chest(), q = rnd(0, TAU); S.fx.emit({ kind: 2, x: p.x + Math.cos(q) * .2, y: p.y + rnd(-.6, .4), z: p.z + .1, vx: Math.cos(q) * rnd(1, 2), vy: rnd(.6, 1.6), vz: Math.sin(q) * .8, drag: 1.4, life: .7, size: .18, size1: .02, alpha: .75, gain: 1, c: "#1a1220" }); } if (Math.random() < .10) S.fx.emit({ kind: 3, x: f.pos.x + rnd(-.8, .8), y: rnd(1.6, 2.8), z: f.pos.z + rnd(-.3, .5), vy: -.6, vx: rnd(-.4, .4), spin: 4, life: 1.2, size: .09, size1: .08, gain: 1.2, c: "#ffe7c8" }); } } });
    await S.wait(.45); m.buff(); m.heal(); await S.wait(.85); a.idle();
  },
  async viperkiss(S, m) {
    const { a, d } = m, n = m.hits.length || 3, parts = await Promise.all([S.relic("ViperSkin", "viper"), S.relic("ViperHard", "viper")]); a.play("throw", { rate: 1.1, hold: true }).catch(() => {}); S.over(a, d, { k: 3.6 }); await S.wait(.28); S.sfx("smoke"); const L = 26, from = a.pos.clone(), to = d.pos.clone(), dir = v3().subVectors(to, from), side = v3(-dir.z, 0, dir.x).normalize(); let head = 0, lift = 0, strike = 0;
    const P = Array.from({ length: L }, () => v3()), foot = u => { const e = clamp(u, 0, 1); return from.clone().addScaledVector(dir, e * .74).addScaledVector(side, Math.sin(e * 15 - S.G.time * 6) * .30 * Math.min(1, e * 6)).setY(.11); }, n1 = dir.clone().normalize(), bite = v3();
    // the front of the body stands up in an S and darts at the target
    const path = () => { const neck = head - .10 * lift; bite.copy(foot(head)).addScaledVector(n1, .20 * lift).setY(.11 + 1.15 * lift).lerp(d.chest().addScaledVector(n1, -.28), strike); const f0 = foot(neck), c1 = f0.clone().addScaledVector(n1, .55 * lift + .1), c2 = bite.clone().addScaledVector(n1, -.55 * lift - .08); c2.y += .10 * lift;
      for (let i = 0; i < L; i++) { const u = i / (L - 1); if (u < .42) { const t = 1 - u / .42, q = 1 - t; P[i].set(0, 0, 0).addScaledVector(f0, q * q * q).addScaledVector(c1, 3 * q * q * t).addScaledVector(c2, 3 * q * t * t).addScaledVector(bite, t * t * t); } else P[i].copy(foot(neck - (u - .42) * .85)); } return P; };
    const T = .55 + n * .34 + .25, N = 90, slick = wetSkin("vec3(.26, .10, .52)"), skull = headOf(parts, slick), hide = scaly(N, 12, { deep: [.006, .002, .014], mid: [.038, .010, .085], edge: [.075, .030, .15], belly: [.36, .24, .50], run: [.03, .005, .07], rim: [.26, .10, .52], fin: [0, 0, 0] }, { rows: 120, round: 12 }), line = new THREE.CatmullRomCurve3(P), g = new THREE.Group(), look = v3(), C = v3(), A = v3(), U = v3(0, 0, 1), X = v3(), Y = v3(); g.add(hide.mesh, skull);
    S.fx.mesh(g, T, (it, dt, u) => {
      path(); const big = m.k * Math.min(1, it.t * 8) * Math.min(1, (1 - u) * 6); for (let i = 0; i <= N; i++) { const k = i / N; line.getPoint(1 - k, C); line.getPoint(Math.max(0, .985 - k), A).sub(C); if (k > .985) A.copy(U); if (A.lengthSq() > 1e-6) U.copy(A).normalize(); Y.set(0, 1, 0).addScaledVector(n1, -U.y); Y.addScaledVector(U, -Y.dot(U)).normalize(); X.crossVectors(Y, U); hide.ring(i, C, X, Y, U, (.008 + .112 * Math.pow(Math.sin(Math.PI * Math.min(1, k * .62 + .004)), .7) * (1 - .30 * smooth((k - .82) / .14))) * big); }
      hide.show(S.G.time * .25); look.copy(P[0]).add(v3().subVectors(P[0], P[2])); look.lerp(d.chest(), .6 * lift); A.subVectors(look, P[0]).normalize(); skull.scale.setScalar(.46 * big); skull.position.copy(P[0]).addScaledVector(A, .15 * m.k); skull.up.copy(Y); skull.lookAt(look);
    }, () => slick.dispose());
    S.fx.item({ dur: T, step: () => { const p = P[0]; if (Math.random() < .5) S.fx.emit({ kind: 2, x: p.x, y: p.y, z: p.z, life: .7, size: .18, size1: .45, alpha: .4, gain: 1, c: "#1a0a22" }); if (Math.random() < .3) S.fx.emit({ x: p.x, y: p.y - .05, z: p.z + .05, vy: -.6, life: .5, size: .05, c: "#b4ff4a", gain: 2 }); } });
    S.fx.item({ dur: .5, step: (it, dt, u) => { head = smooth(u); }, done: () => { head = 1; } }); await S.wait(.42); S.fx.item({ dur: .18, step: (it, dt, u) => { lift = u; }, done: () => { lift = 1; } }); S.on(d, { dist: 3.6 }); await S.wait(.2);
    for (let i = 0; i < n; i++) { S.fx.item({ dur: .22, step: (it, dt, u) => { strike = Math.sin(Math.PI * Math.min(1, u)); }, done: () => { strike = 0; } }); await S.wait(.11); S.sfx("star"); S.fx.spray(d.chest(), 14, { c: ["#b4ff4a", "#8a3ad0"], s0: 1, s1: 5, size: .12, life: .4 }); m.hit({ soft: true, flash: "#8fe03a" }); await S.wait(.21); } await S.wait(.4);
  },
  async bloodoath(S, m) {
    const { a, ev } = m, c = ["#ff2a3a", "#8f0d12", "#ff7a4a"], low = S.fx.low; S.closeup(a, { cut: true, dist: 3.9, h: .72 }); S.cam.lookT.y = 1.30; S.cam.k = 1.2; S.G.dimT = .62; a.play("seal", { loop: true }); S.sfx("charge"); S.title(m.name(), "#e02a3a"); S.fx.sigil(a.pos, "#ff1a2a", 1.9, 2.9, 1.7); S.fx.shade(a.pos, 1.35, 2.9, { c: "#5a0409", a: .94, wob: .20 }); S.fx.light(a.pos.clone().add(v3(a.dir * .5, .4, 1)), "#ff2030", 16, 2.2); await S.wait(.42);
    S.sfx("star"); if (ev.blood) S.floater(a, ev.blood, "blood", "Blood"); a.flash = .8; a.flashC.set("#c01020"); S.sfx("water", .7);
    // the blood leaves the pool, winds around the body and gathers above it
    const top = v3(a.pos.x + a.dir * .05, 2.34, a.pos.z), n = low ? 3 : 5; for (let i = 0; i < n; i++) { const q0 = i / n * TAU + .5, pts = Array.from({ length: 15 }, (_, k) => { const u = k / 14, q = q0 + u * 6.2, r = u < .8 ? 1.02 - .42 * smooth(u * 1.4) + .06 * Math.sin(u * 17 + i) : lerp(.60, .04, (u - .8) / .2); return v3(a.pos.x + Math.cos(q) * r, u * 2.30 + .05 * Math.sin(u * 14 + i * 2), a.pos.z + Math.sin(q) * r); }); liquid(S, new THREE.CatmullRomCurve3(pts), .046 + .012 * (i % 2), { d: 1.5, len: .55, over: 1.55, delay: i * .07, c: i % 2 ? "#a00818" : "#7a0410", glow: .45, ease: u => u * (1.35 - .35 * u) }); }
    const orb = new THREE.Mesh(new THREE.IcosahedronGeometry(1, 24), new THREE.MeshPhysicalMaterial({ color: "#8a0512", roughness: .08, clearcoat: 1, clearcoatRoughness: .04, emissive: "#a00414", emissiveIntensity: .5, envMapIntensity: 1.6 })), uO = { uT: S.world.state.uT }; orb.material.onBeforeCompile = s => { Object.assign(s.uniforms, uO); s.vertexShader = s.vertexShader.replace("#include <common>", "#include <common>\nuniform float uT;\n" + NOISE).replace("#include <begin_vertex>", "vec3 transformed = position * (1. + .20 * sn(position * 1.6 + uT * 1.9) + .06 * sn(position * 4.5 - uT * 3.));"); }; orb.castShadow = true; let sink = 0; S.fx.mesh(orb, 2.4, (it, dt) => { const k = smooth((it.t - .45) / .85); if (it.fall) sink = Math.min(1, sink + dt * 5.5); it.fall = orb.fall; orb.scale.setScalar(Math.max(.001, .27 * k * (1 - sink * .92))); orb.position.copy(top).lerp(a.chest(), sink * sink); if (!sink && k > .2 && Math.random() < .35) S.fx.emit({ kind: 0, solid: true, x: top.x + rnd(-.15, .15), y: top.y - .2, z: top.z + rnd(-.1, .15), grav: 8, life: .8, size: rnd(.03, .06), size1: .03, c: "#8a0512", gain: 1.2, floor: true }); return sink < 1; });
    await S.wait(1.42); S.sfx("void", .7); a.shout = 1; a.play("summon", { from: .2, hold: true }).catch(() => {}); orb.fall = true; await S.wait(.18); S.flash("#c01020", .4); S.sfx("boom", .9); S.shake(.18); S.lines(a.chest(), .7); S.fx.ring(a.chest(), "#ff2a3a", 2.8, .5); S.fx.shock(ground(a), "#c01020", 3); S.fx.spray(a.chest(), low ? 18 : 40, { kind: 0, solid: true, c: ["#8a0512", "#5a0308", "#c01020"], s0: 2, s1: 6, up: 2, size: .09, size1: .04, life: .9, grav: 10, floor: true, gain: 1.2 });
    for (let i = 0; i < (low ? 6 : 11); i++) { const q = i / 11 * TAU + rnd(-.1, .1), h = rnd(.9, 1.6), r = rnd(.55, .75), cv = new THREE.CatmullRomCurve3([v3(a.pos.x + Math.cos(q) * r, -.06, a.pos.z + Math.sin(q) * r), v3(a.pos.x + Math.cos(q) * (r + .22), h * .45, a.pos.z + Math.sin(q) * (r + .22)), v3(a.pos.x + Math.cos(q) * (r + .62), h, a.pos.z + Math.sin(q) * (r + .62)), v3(a.pos.x + Math.cos(q) * (r + 1.0), h * .72, a.pos.z + Math.sin(q) * (r + 1.0))]); liquid(S, cv, rnd(.045, .08), { d: .75, len: .8, over: 1.8, c: "#8a0512", glow: .5, ease: easeOut, n: 40 }); }
    a.flash = 1; aura(S, a, c, .8, 6); eyes(S, a, "#ff1a1a", .9); m.buff(); if (ev.gain) S.floater(a, `+${ev.gain} energy`, "note blue"); await S.wait(.95); a.shout = 0;
  },
  async shadowbind(S, m) {
    const { a, d } = m; S.G.dimT = .62; a.play("seal", { loop: true }); S.shot(v3((a.pos.x + d.pos.x) / 2, 3.1, 6.4), v3((a.pos.x + d.pos.x) / 2, .4, 0), { k: 5, fov: 40 }); S.title(m.name(), "#a86ad8"); S.sfx("void"); await S.wait(.3); S.fx.shade(a.pos, .85, 2.9, { c: "#05020a", a: .92, to: d.pos.clone(), w: .95, wob: .42 }); await S.wait(.45); S.fx.shade(d.pos, 1.35 * m.k, 2.2, { c: "#05020a", a: .90, wob: .34 }); S.fx.light(d.pos.clone().add(v3(-a.dir * .6, .5, 1.1)), "#8a3cff", 14, 1.9);
    S.shot(v3(d.pos.x - a.dir * 1.7, .8, d.pos.z + 4.2), v3(d.pos.x, 1.0, d.pos.z), { k: 6, fov: 38 }); d.play("stun", { loop: true }).catch(() => {});
    // arms of shadow climb out of the ground and close around the body
    for (let i = 0; i < 7; i++) { const q0 = i / 7 * TAU, end = ["head", "chest", "spine", "foreL", "foreR", "thighL", "thighR"][i], e = d.bone(end), sg = i % 2 ? 1 : -1, pts = Array.from({ length: 16 }, (_, j) => { const u = j / 15, q = q0 + sg * u * 6.4, r = u < .25 ? 1.02 - 1.6 * u : .62 * (1 - u) + .20; return v3(d.pos.x + Math.cos(q) * r + (e.x - d.pos.x) * u, -.05 + Math.pow(u, .9) * (e.y + .06) + .05 * Math.sin(u * 13 + i), d.pos.z + Math.sin(q) * r + (e.z - d.pos.z) * u); }); liquid(S, new THREE.CatmullRomCurve3(pts), (.060 - .004 * i) * m.k, { d: 1.6, len: 1.0, over: 1.0, delay: i * .035, c: "#0a0612", em: "#5a1fa8", glow: .16, ease: u => easeOut(u * 2.4), still: true }); }
    S.fx.item({ dur: 1.5, step: () => { const q = rnd(0, TAU); S.fx.emit({ kind: 2, x: d.pos.x + Math.cos(q) * .8, y: .05, z: d.pos.z + Math.sin(q) * .8, vy: rnd(.3, 1), life: 1, size: .25, size1: .8, alpha: .55, gain: 1, c: "#07040b" }); } }); await S.wait(.85); S.sfx("hit"); S.sfx("void"); S.fx.burst(d.chest(), "void", 1.2 * m.k); S.shake(.1); m.hit({ flash: "#5a1f8a" }); await S.wait(.8);
  },

  /* ---------- illusion ---------- */
  async crowveil(S, m) {
    const { a } = m; S.handshot(a); S.G.dimT = .30; a.play("seal", { loop: true }); S.sfx("charge"); await S.wait(.42); S.closeup(a, { cut: true, dist: 3.0, h: .8 }); S.fx.backlight(v3(a.pos.x, 1.5, a.pos.z), "#b8324a", { size: 8, d: 2.5, gain: .55 }); S.fx.backlight(v3(a.pos.x, 1.5, a.pos.z), "#ffd9c8", { size: 3.6, d: 2.3, gain: .45 }); S.title(m.name(), "#c01830"); S.sfx("crow"); const c = a.chest(); a.fade(1, .7).catch(() => {}); S.fx.item({ dur: .7, step: () => S.fx.feathers(v3(c.x, rnd(.2, 1.7), c.z), 1, .7) });
    S.fx.crows(110, 2.1, (i, t, p, v) => { const T = t - i * .012; if (T < 0) { p.set(0, -5, 0); return false; } const out = Math.sin(Math.min(1, T / 1.85) * Math.PI), q = i * 2.4 + T * (4.2 + (i % 5) * .35), r = .12 + out * (1.0 + (i % 6) * .26), y = .25 + (i % 11) * .15 + out * Math.sin(T * 3 + i) * .4 + out * .3; const ox = p.x, oy = p.y, oz = p.z; p.set(a.pos.x + Math.cos(q) * r, y, a.pos.z + Math.sin(q) * r); v.set(-Math.sin(q), .25 * Math.cos(T * 3 + i), Math.cos(q)); return T < 1.85; }, { size: .21 });
    await S.wait(1.35); a.fade(0, .55).catch(() => {}); S.sfx("crow"); S.fx.feathers(c, 16); m.buff(); await S.wait(.7); a.idle();
  },
  async puppetstrings(S, m) {
    const { a, d } = m, B = ["head", "handL", "handR", "shinL", "shinR", "chest"], F = ["i3", "m3", "r3", "p3", "i3", "m3"]; a.play("summon", { hold: true, rate: 1.1 }).catch(() => {}); S.over(a, d, { k: 3.2 }); S.G.dimT = .55; S.title(m.name(), "#ff7ad0"); S.sfx("star"); await S.wait(.2); let slack = 1;
    B.forEach((b, i) => { const P = Array.from({ length: 14 }, () => v3()); S.fx.cord(t => { const p = a.bone(F[i] + (i < 4 ? "R" : "L")), e = d.bone(b); P.forEach((x, j) => { const u = j / 13; x.lerpVectors(p, e, u); x.y -= Math.sin(Math.PI * u) * .55 * slack; x.z += Math.sin(u * 9 + t * 9 + i) * .03 * slack; }); return P; }, 2.0, { c: "#ff8ad8", w: .008, add: true, gain: 2.2, taper: false, grow: 3.4 }); });
    await S.wait(.45); S.fx.item({ dur: .15, step: (it, dt, u) => { slack = 1 - u; }, done: () => { slack = 0; } }); S.sfx("zap"); S.on(d, { dist: 4.4, k: 6 }); d.jolt = .3; d.play("m_raise", { loop: true, rate: 2 }).catch(() => {}); await S.wait(.4); d.play("punch", { rate: 1.2 }).catch(() => {}); d.yawT += 2.4; await S.wait(.38); S.fx.burst(d.chest(), "void", 1.1 * m.k); S.sfx("hit"); m.hit({ kind: "stagger", flash: "#ff7ad0" }); await S.wait(.7); d.faceHome();
  },
  async crowstorm(S, m) {
    const { a, d } = m, n = m.hits.length || 5; a.play("summon", { hold: true }).catch(() => {}); S.shot(v3(a.pos.x - a.dir * .8, 1.0, 5.6), v3(a.pos.x + a.dir * 1.2, 1.9, 0), { cut: true, fov: 48 }); S.G.dimT = .40; S.title(m.name(), "#c01830"); S.sfx("crow"); S.fx.backlight(v3(a.pos.x + a.dir * .8, 2.4, -1), "#b8324a", { size: 12, d: 1.1, gain: .5 }); const o = v3(a.pos.x - a.dir * 5, 4.8, -5), N = 150;
    S.fx.crows(N, 3.1, (i, t, p, v) => { const T = clamp((t - (i % 30) * .018) / .95, 0, 1), e = smooth(T), q = i * 2.4 + t * 6.5, r = (.45 + (i % 7) * .17) * (1 + clamp((t - 2.2) * 3, 0, 5)), y = .3 + (i % 13) * .16 + clamp((t - 2.2) * 4, 0, 9) * (i % 3) * .6, ox = p.x, oy = p.y, oz = p.z, k = 1 - e, sp = Math.sin(i * 7.1) * 2.4; p.set((o.x + sp) * k + (d.pos.x + Math.cos(q) * r) * e, (o.y + Math.cos(i * 3.3) * 1.3) * k + y * e + Math.sin(Math.PI * e) * .5, (o.z + Math.sin(i * 5.3) * 2) * k + (d.pos.z + Math.sin(q) * r) * e); v.set(p.x - ox, p.y - oy, p.z - oz); if (v.lengthSq() < 1e-7) v.set(a.dir, 0, 0); }, { size: .23 * m.k });
    await S.wait(.75); S.shot(v3(d.pos.x - a.dir * 1.3, .85, d.pos.z + 4.2), v3(d.pos.x, 1.2, d.pos.z), { cut: true, fov: 38 }); S.fx.backlight(v3(d.pos.x, 1.5, d.pos.z), "#b8324a", { size: 9, d: 2.5, gain: .6 }); S.fx.backlight(v3(d.pos.x, 1.5, d.pos.z), "#ffd9c8", { size: 3.6, d: 2.3, gain: .4 }); await S.wait(.3); for (let i = 0; i < n; i++) { S.sfx(i % 2 ? "star" : "crow"); const s = v3(rnd(-1, 1), rnd(-.6, .6), 0).normalize(); S.fx.arc(d.chest(), s, "#ff4a4a", { r: .9, w: .2, d: .18, spin: rnd(-1, 1), gain: 1 }); S.fx.feathers(d.chest(), 4); m.hit({ soft: i < n - 1, flash: "#5a0a10", kind: i === n - 1 ? "stagger" : "hurt" }); S.shake(.05); await S.wait(.24); } S.sfx("crow"); await S.wait(.8);
  },
  // Bronze rises out of the ground, opens like an eye and has already seen them
  async mirroreye(S, m) {
    const { a, d } = m, dir = a.dir, foe = d && d !== a ? d : null, R0 = "#ff2a1c", g = S.mirror({ size: 1.02, live: true }), at = v3(a.pos.x + dir * 1.55, 1.36, a.pos.z), yaw = dir * 1.12, from = v3(), fr = new THREE.Euler();
    a.play("seal", { loop: true }); S.G.dimT = .6; S.title(m.name(), "#ff5a4a"); S.sfx("charge"); eyeShot(S, a); await S.wait(.32); eyes(S, a, R0, 1.0); S.sfx("star"); await S.wait(.62);
    let open = 0, iris = 0, home = 0, t0 = 0; const D = 9, it = S.fx.mesh(g, D, (x, dt) => {
      const t = x.t, k = easeOut(clamp(t * 1.7, 0, 1)); if (!home) { g.position.set(at.x, at.y - 2.9 * (1 - k) + .03 * Math.sin(t * 1.9), at.z); g.rotation.set(0, yaw + (1 - k) * dir * 1.5, .02 * Math.sin(t * 1.4)); from.copy(g.position); fr.copy(g.rotation); }
      else { const u = smooth(clamp((t - t0) / .55, 0, 1)); a.mirrorSeat(g); g.position.lerpVectors(from, g.position.clone(), u); g.position.y += Math.sin(Math.PI * u) * .35; g.rotation.y = fr.y + (g.rotation.y - fr.y) * u; g.scale.setScalar(1 + (.30 / 1.02 - 1) * u); }
      if (open > 1) x.o = Math.min(1, (x.o || 0) + dt * 2.6); if (iris) x.i = Math.min(1, (x.i || 0) + dt * 2.2); g.userData.eye(easeOut(x.o || 0), smooth(x.i || 0)); if (!home) S.fx.light(g.position.clone().add(v3(dir * .7, .2, .8)), x.i ? R0 : "#dfe9ff", 5 + 5 * (x.i || 0), .1);
    });
    a.play("cast", { hold: true }).catch(() => {}); S.shot(v3(a.pos.x + dir * 4.7, 1.28, a.pos.z + 3.5), v3(a.pos.x + dir * 1.15, 1.24, a.pos.z), { cut: true, fov: 40 }); S.cam.k = 1.0; S.cam.posT.add(v3(-dir * .75, .02, -.55)); S.sfx("rock", .5); S.shake(.08); const o = ground(a).setX(at.x);
    S.fx.shock(o, "#dfe9ff", 3); S.fx.sigil(o, R0, 1.5, 2.6); for (let i = 0; i < 3; i++) S.fx.ring(o, i ? "#dfe9ff" : "#ff8a7a", 1.3 + i * .6, .6 + i * .15, { flat: true, w: .05 }); for (let i = 0; i < 26; i++) { const q = rnd(0, TAU); S.fx.emit({ kind: i % 2 ? 2 : 0, x: o.x + Math.cos(q) * .8, y: .1, z: o.z + Math.sin(q) * .5, vx: Math.cos(q) * .8, vy: rnd(.4, 2.4), vz: Math.sin(q) * .6, life: rnd(.6, 1.2), size: i % 2 ? .4 : .05, size1: i % 2 ? 1.1 : .02, alpha: .3, gain: i % 2 ? 1 : 2, c: i % 2 ? "#9a94a4" : pick(["#ffd98a", "#ff8a6a", "#fff3cf"]) }); }
    await S.wait(.70); S.sfx("bell"); open = 2; S.fx.flare(at.clone().add(v3(dir * .2, 0, .1)), "#ffd9c8", 1.6, .4); await S.wait(.85);
    // the iris closes around whoever stands in the pupil
    iris = 1; S.sfx("void", .6); S.sfx("star"); S.cam.k = 2.2; S.cam.lookT.copy(at); S.cam.posT.lerp(at, .34); S.lines(at, .4); await S.wait(.80);
    if (foe) { S.on(foe, { cut: true, dist: 3.4, h: 1.2 }); S.sfx("bell", .7); foe.play("hurt", { rate: .9 }).catch(() => {}); foe.jolt = .22; S.fx.ring(foe.chest(), R0, 1.3, .45, { w: .04 }); S.fx.ring(foe.chest(), "#dfe9ff", .8, .55, { w: .03 }); eyes(S, foe, R0, .55); S.fx.item({ dur: .6, step: () => S.fx.light(foe.chest().add(v3(-foe.dir * -.6, .3, 1)), R0, 7, .1) }); await S.wait(.62); }
    S.closeup(a, { cut: true, dist: 4.5, h: 1.15 }); S.cam.lookT.y = S.cam.look.y = 1.55; S.cam.k = 1.4; a.play("seal", { loop: true, fade: .15 }); home = 1; t0 = it.t; S.sfx("whoosh", .7); await S.wait(.56); a.seated = true; m.buff(); it.dead = true; S.fx.flare(g.position.clone(), "#ff9a7a", .8, .35); S.fx.ring(g.position.clone(), "#ffd98a", .9, .45, { w: .04 }); S.sfx("bell", .8); a.idle(.3); await S.wait(.75);
  },
  async nightmaregate(S, m) {
    const { a, ds } = m, c0 = mid(ds); S.letterbox(true); S.title(m.name(), "#e02a3a"); S.sfx("gong"); a.play("summon", { hold: true }).catch(() => {}); S.world.setTheme("crimson"); S.G.warp = .4; S.G.dimT = .35; const dread = dreadGate(S), gate = dread.group; S.fx.light(v3(a.pos.x + a.dir * 1.6, 2.6, 2.4), "#ff4a34", 46, 3.4);
    const hole = new THREE.Mesh(new THREE.PlaneGeometry(3.2, 3.6), new THREE.ShaderMaterial({ uniforms: { uT: S.world.state.uT }, vertexShader: "varying vec2 vP; void main(){ vP = position.xy; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }", fragmentShader: NOISE + `uniform float uT; varying vec2 vP; float eye(vec2 p, float s, float t){ p /= s; float o = clamp(sin(uT * 1.3 + t) * 3. + 1.8, 0., 1.); float lid = abs(p.y) - (1. - p.x * p.x) * .45 * o; float in_ = smoothstep(.03, -.03, lid) * step(abs(p.x), 1.); float r = length(p); return in_ * (smoothstep(.45, .40, r) * (1. - smoothstep(.13, .10, r)) * 2. + .16); }
      void main(){ float n = sn(vec3(vP * .9, uT * .5)) + .5 * sn(vec3(vP * 2.4 + uT * .2, uT)); vec3 c = mix(vec3(.02, 0., .005), vec3(.42, .01, .02), smoothstep(-.1, .8, n)); float e = eye(vP - vec2(0., .55), .62, 0.); e += eye(vP - vec2(-.95, 1.2), .3, 1.); e += eye(vP - vec2(.9, 1.25), .34, 2.2); e += eye(vP - vec2(-.85, -.35), .36, 3.1); e += eye(vP - vec2(.95, -.2), .28, 4.); e += eye(vP - vec2(.1, -.9), .32, 5.2); gl_FragColor = vec4(c + vec3(2.4, .22, .12) * e, 1.); }` })); hole.position.set(0, 1.8, -.16); gate.add(hole); gate.position.set(a.pos.x - a.dir * 1.9, -5, a.pos.z - 1.1); gate.rotation.y = a.dir * 1.0;
    S.fx.mesh(gate, 3.5, (it, dt, u) => { gate.position.y = -5 * (1 - easeOut(it.t * 1.6)) - 5 * easeIn(clamp((it.t - 3.0) * 2, 0, 1)); dread.open(smooth((it.t - .95) * 1.7), dt, it.t > .95); }); S.shot(v3(a.pos.x + a.dir * 3.9, .62, 4.3), v3(a.pos.x - a.dir * .75, 2.25, -.8), { cut: true, fov: 56 }); S.cam.k = 1.1; S.cam.posT.x -= a.dir * .55; S.shake(.1); S.sfx("rock"); S.fx.item({ dur: .6, step: () => { const p = gate.position; S.fx.emit({ kind: 2, x: p.x + rnd(-1.6, 1.6), y: .1, z: p.z + rnd(-.8, 1.2), vy: rnd(.3, 1), life: 1.2, size: .5, size1: 1.5, alpha: .5, gain: 1, c: pick(["#3a1418", "#1e0a0e"]) }); S.fx.spray(v3(p.x + rnd(-1.8, 1.8), .1, p.z + rnd(-.6, .8)), 1, { kind: 4, solid: true, c: ["#4a3030", "#2c1c20"], s0: 1, s1: 3, up: 3, size: .13, life: .9, grav: 12, floor: true, spin: 8, gain: 1 }); } }); await S.wait(.92); S.sfx("star"); S.sfx("void"); S.sfx("boom", .8); a.shout = .6; await S.wait(.45);
    S.G.warp = .9; for (const f of ds) for (let i = 0; i < 7; i++) { const P = Array.from({ length: 22 }, () => v3()), y0 = rnd(.6, 2.8), h = rnd(-.7, .7), ph = rnd(0, 6), g0 = gate.position.clone().setY(0); S.fx.cord(t => { P.forEach((p, j) => { const u = j / 21; p.set(g0.x + (f.pos.x - g0.x) * u, y0 + (1.1 + h * .6 - y0) * u + Math.sin(u * 7 + t * 5 + ph) * .28 * Math.sin(Math.PI * u), g0.z + (f.pos.z - g0.z) * u + Math.cos(u * 6 + t * 4 + ph) * .35 * Math.sin(Math.PI * u) + h * .5 * u); }); return P; }, 1.6, { c: "#070103", w: .10, grow: 2.4 }); }
    await S.wait(.3); S.shot(v3(c0.x - a.dir * 1.9, 1.1, 5.2), v3(c0.x, 1.1, c0.z), { cut: true, fov: 42 }); await S.wait(.25); S.flash("#5a0008", .55); S.sfx("boom", 1.1); S.shake(.22); for (const f of ds) { S.fx.burst(f.chest(), "void", 1.5 * m.k); S.fx.shade(f.pos, 1.7, 1.4, { c: "#0a0002", a: .9 }); m.hitOn(f, { kind: "stagger", flash: "#a00818" }); } await S.wait(1.1); a.shout = 0; S.G.warp = 0; S.letterbox(false); await S.wait(.3);
  },
  async redmoon(S, m) {
    const { a, d } = m, n = m.hits.length || 4; S.letterbox(true); S.title(m.name(), "#ff2a2a"); a.play("seal", { loop: true }); S.sfx("void"); S.G.dimT = .5; eyeShot(S, a); await S.wait(.4); eyes(S, a, "#ff1a1a", 1.1); S.sfx("charge"); await S.wait(.8); S.flash("#000000", 1); S.sfx("gong"); S.world.setTheme("crimson"); S.G.dimT = .1; S.G.warp = 1;
    const moon = new THREE.Mesh(new THREE.CircleGeometry(5.4, 96), new THREE.ShaderMaterial({ transparent: true, fog: false, uniforms: { uT: S.world.state.uT, uA: { value: 0 } }, vertexShader: "varying vec2 vP; void main(){ vP = position.xy / 5.4; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }", fragmentShader: NOISE + `uniform float uT, uA; varying vec2 vP; void main(){ float r = length(vP), a = atan(vP.y, vP.x) + uT * .35; // the arena's own whirl, turning in the moon
      float w = sin(a * 3. + r * 6.5), dark = smoothstep(.45, .62, w - abs(r - .55) * 1.1) * smoothstep(.10, .2, r); dark = max(dark, smoothstep(.02, 0., abs(r - .93)));
      float n = sn(vec3(vP * 2.5, 1.)) * .5 + sn(vec3(vP * 6., 4.)) * .3; vec3 c = vec3(.92, .018, .012) * (.75 + n * .4) * (1.15 - r * .5); gl_FragColor = vec4(mix(c, vec3(.05, 0., .005), dark), uA * smoothstep(1., .985, r)); }` })); S.fx.mesh(moon, n * .62 + 2.3, (it, dt, u) => { moon.position.set(d.pos.x * .4, 4.0, -13); moon.material.uniforms.uA.value = Math.min(1, it.t * 2) * Math.min(1, (1 - u) * 7); });
    d.play("m_raise", { loop: true, rate: .3 }).catch(() => {}); d.move(v3(d.pos.x, .55, d.pos.z), .8, easeOut).catch(() => {}); S.shot(v3(d.pos.x - a.dir * .9, .55, d.pos.z + 5.4), v3(d.pos.x * .8, 1.85, d.pos.z), { cut: true, fov: 46 }); S.cam.posT.z -= 1.1; S.cam.k = .5; a.gone = 1; const chain = []; for (let i = 0; i < 6; i++) { const q = i / 6 * TAU + .5, P = [v3(), v3(), v3(), v3()], far = v3(d.pos.x + Math.cos(q) * 3.6, 1.6 + Math.sin(q) * 2.6, d.pos.z - 1.2), b = ["handL", "head", "handR", "footR", "hips", "footL"][i]; S.fx.cord(() => { const e = d.bone(b); P.forEach((p, j) => p.lerpVectors(far, e, j / 3)); return P; }, n * .62 + 1.4, { c: "#050103", w: .012, taper: false, grow: 5 }); }
    await S.wait(.9); const ink = new THREE.MeshBasicMaterial({ color: "#060103", transparent: true });
    for (let i = 0; i < n; i++) { const last = i === n - 1, q = [2.6, .5, 3.6, -.4][i % 4], g = a.ghost("#000", ink), R = 1.15, p = v3(d.pos.x + Math.cos(q) * R, .55, d.pos.z + Math.sin(q) * R * .7); g.g.position.copy(p); g.g.rotation.y = Math.atan2(d.pos.x - p.x, d.pos.z - p.z); g.play("slash", false, 1.5); S.fx.item({ m: g.g, dur: .62, keep: true, step: (it, dt) => { g.mixer.update(dt); if (Math.random() < .5) S.fx.emit({ kind: 2, x: p.x + rnd(-.2, .2), y: rnd(.4, 2), z: p.z, vy: .4, life: .8, size: .3, size1: .8, alpha: .5, gain: 1, c: "#080204" }); } }); await S.wait(.22); S.sfx("star"); S.sfx("hit"); S.fx.arc(d.chest(), v3(-Math.cos(q), 0, -Math.sin(q)), "#ff3a30", { r: 1.7 * m.k, w: .45, d: .3, spin: rnd(-1.2, 1.2), gain: 1.8 }); S.flash("#ff1a1a", .18); d.jolt = .2; m.hit({ soft: !last, flash: "#ff2a1a" }); d.play("m_raise", { loop: true, rate: .3 }).catch(() => {}); S.shake(.06); await S.wait(.40); }
    S.sfx("gong"); S.flash("#000000", 1); S.G.warp = 0; moon.visible = false; S.world.setTheme(m.was || "dusk"); d.pos.copy(d.home); d.idle(0); a.gone = 0; a.idle(0); S.fx.feathers(d.chest(), 20, 1.2); S.on(d, { cut: true, dist: 4.4 }); d.play("stagger", { rate: .7 }).catch(() => {}); await S.wait(.9); ink.dispose();
  },
};
for (const id of ["riceball", "embertea", "willowsalve", "stonebun", "swifttonic", "wardcharm"]) MOVES[id] = MOVES.potion;
