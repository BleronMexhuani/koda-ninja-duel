// Koda's 3D battle renderer. The server decides every outcome and sends events;
// this file stages them with the Blender-made cast in art/.
import * as THREE from "./vendor/three.module.js";
import { GLTFLoader } from "./vendor/GLTFLoader.js";
import { clone as cloneSkinned } from "./vendor/SkeletonUtils.js";
import { EffectComposer } from "./vendor/EffectComposer.js";
import { RenderPass } from "./vendor/RenderPass.js";
import { UnrealBloomPass } from "./vendor/UnrealBloomPass.js";
import { OutputPass } from "./vendor/OutputPass.js";
import { Effects, NOISE, rnd, pick, clamp, smooth, easeOut, easeIn, v3, col, TAU } from "./fx.js";
import { MOVES } from "./moves.js";
import { sfx, isMuted, setMuted } from "./sfx.js";

const REDUCED = matchMedia("(prefers-reduced-motion: reduce)").matches;
const ABORT = Symbol("abort");
const LOOK = { // glow colours per character
  koda: ["#ffcf6b", "#ff8a3a"], bandit: ["#ff9a5c", "#b4392b"], kunoichi: ["#8fe3dc", "#3d9a96"],
  acolyte: ["#a8d8ff", "#4f7fc0"], varga: ["#c79bff", "#7a4fd1"], ikaru: ["#ffe08a", "#58b8ff"],
};
const SCALE = { koda: 1, bandit: 1.07, kunoichi: .96, acolyte: 1.02, varga: 1.09, ikaru: 1.12 };

/* ---------- global state ---------- */
const G = { time: 0, scale: 1, hold: 0, slow: 0, shake: 0, epoch: 0, timers: [], dim: 0, dimT: 0, active: null };
let renderer, scene, camera, composer, bloom, fx, sun, hemi, sky, clouds, stormLight, canvas, wrap, overlay, bars, titleEl, flashEl, bannerEl;
let assets = null, loading = null, running = false, last = 0, theme = null, myTeam = "p", mode = "none";
let fighters = [], selectable = null, hovered = null, target = null, targetRing = null, quality = 2, slowFrames = 0, frames = 0;
let hooks = { hud() {}, log() {}, moveName: x => x, acting() {}, target() {} };

/* ---------- loading ---------- */
const CAST = Object.keys(LOOK);
function load(onProgress = () => {}) {
  if (loading) return loading;
  const L = new GLTFLoader(), names = [...CAST, "anims", "arena", "props"]; let done = 0;
  loading = Promise.all(names.map(n => L.loadAsync(`models/${n}.glb`).then(g => { onProgress(++done / names.length); return [n, g]; }))).then(list => {
    const m = Object.fromEntries(list);
    assets = { cast: {}, clips: {}, props: {} };
    for (const n of CAST) assets.cast[n] = m[n].scene;
    for (const c of m.anims.animations) assets.clips[c.name] = c;
    m.props.scene.traverse(o => { if (o.isMesh) assets.props[o.name] = o; });
    buildWorld(m.arena.scene);
  });
  loading.catch(() => { loading = null; });
  return loading;
}

/* ---------- materials ---------- */
const ramp = (() => { const d = new Uint8Array([92, 92, 150, 226, 255, 255].flatMap(v => [v, v, v, 255])); const t = new THREE.DataTexture(d, 6, 1); t.minFilter = t.magFilter = THREE.NearestFilter; t.needsUpdate = true; return t; })();
function toon(rim = "#ffffff") {
  const m = new THREE.MeshToonMaterial({ vertexColors: true, gradientMap: ramp });
  m.userData.rim = { value: col(rim).clone() }; m.userData.rimK = { value: .55 }; m.userData.flash = { value: new THREE.Color(0, 0, 0) };
  m.onBeforeCompile = s => {
    s.uniforms.uRim = m.userData.rim; s.uniforms.uRimK = m.userData.rimK; s.uniforms.uFlash = m.userData.flash;
    s.fragmentShader = "uniform vec3 uRim; uniform float uRimK; uniform vec3 uFlash;\n" + s.fragmentShader.replace("#include <opaque_fragment>",
      `float rimF = 1.0 - max(dot(normalize(vViewPosition), normalize(normal)), 0.0);
       outgoingLight += uRim * smoothstep(.62, .78, rimF) * uRimK * (.35 + .65 * smoothstep(-.2, .8, normal.y));
       outgoingLight += uFlash; 
       #include <opaque_fragment>`);
  };
  return m;
}
function ink(width = .011) {
  const m = new THREE.MeshBasicMaterial({ color: "#120b14", side: THREE.BackSide });
  m.onBeforeCompile = s => { s.vertexShader = s.vertexShader.replace("#include <begin_vertex>", `vec3 transformed = position + normal * ${width.toFixed(4)};`); };
  return m;
}
const inkMat = ink();

/* ---------- world ---------- */
const THEMES = {
  dusk: { top: "#26345f", mid: "#d9785a", low: "#ffcf8f", fog: "#b98a86", sun: "#ffd0a0", sunI: 3.0, hemiA: "#a9b4e6", hemiB: "#6b4a4a", hemiI: 1.5, sunPos: [-9, 9, 9], disc: "#ffe0ae", discPos: [-.35, .13, -1], cloud: "#f3b79c", leaves: ["#e0632f", "#f7b34a", "#d3492f"] },
  day: { top: "#3f78c4", mid: "#9ccbef", low: "#e9f4fb", fog: "#b5cfe2", sun: "#fff3da", sunI: 3.3, hemiA: "#cfe4ff", hemiB: "#7a7466", hemiI: 1.6, sunPos: [-7, 13, 8], disc: "#fffbe8", discPos: [.4, .42, -1], cloud: "#ffffff", leaves: ["#e0632f", "#f7b34a", "#f4cf6a"] },
  night: { top: "#070b20", mid: "#1c2a58", low: "#4a5f96", fog: "#2a3863", sun: "#a9c4ff", sunI: 2.5, hemiA: "#6f86c8", hemiB: "#2a2640", hemiI: 1.45, sunPos: [8, 11, 7], disc: "#eef3ff", discPos: [.38, .30, -1], cloud: "#7f93c9", leaves: ["#c2532f", "#d99a4a"], stars: 1 },
  storm: { top: "#141624", mid: "#3a3c5a", low: "#77708f", fog: "#474861", sun: "#c4c6ff", sunI: 2.5, hemiA: "#8f93c4", hemiB: "#3a3448", hemiI: 1.6, sunPos: [6, 12, 8], disc: "#000000", discPos: [0, -1, 0], cloud: "#8b88a8", leaves: ["#a8452c"], rain: 1 },
};
const SKY_FRAG = NOISE + `uniform vec3 uTop, uMid, uLow, uDisc, uDir, uCloud; uniform float uT, uStars, uDim, uBolt; varying vec3 vD;
void main(){ vec3 d = normalize(vD); float h = d.y; vec3 c = mix(uLow, uMid, smoothstep(-.02, .16, h)); c = mix(c, uTop, smoothstep(.12, .62, h));
 float a = dot(d, normalize(uDir)); c += uDisc * (smoothstep(.9965, .9972, a) * 1.6 + pow(max(a, 0.), 60.) * .45 + pow(max(a, 0.), 8.) * .16);
 vec2 q = d.xz / max(.08, h + .10); float n = sn(vec3(q * .55 + vec2(uT * .012, 0.), 1.)) + .5 * sn(vec3(q * 1.4 + vec2(uT * .02, 3.), 2.)); 
 float cl = smoothstep(.02, .55, n) * smoothstep(.03, .22, h); c = mix(c, mix(uCloud, uMid, .25), cl * .55); c += uCloud * uBolt * cl;
 if (uStars > .5) { vec3 g = floor(d * 170.); float s = fract(sin(dot(g, vec3(12.9, 78.2, 37.7))) * 43758.5); c += vec3(.9, .95, 1.) * step(.994, s) * smoothstep(.30, .06, length(fract(d * 170.) - .5)) * smoothstep(.1, .4, h) * (1. - cl) * (.6 + .4 * sin(uT * 2. + s * 900.)); }
 gl_FragColor = vec4(c * (1. - uDim * .72), 1.); }`;
const SEA_FRAG = NOISE + `uniform vec3 uCloud, uFog; uniform float uT, uDim; varying vec2 vP;
void main(){ float r = length(vP); float n = sn(vec3(vP * .06 + vec2(uT * .02, 0.), uT * .03)) + .55 * sn(vec3(vP * .15 - vec2(uT * .03, 0.), 4.)); float a = smoothstep(-.35, .45, n) * smoothstep(12., 24., r) * smoothstep(150., 80., r);
 vec3 c = mix(uFog, uCloud, smoothstep(-.2, .7, n)); gl_FragColor = vec4(c * (1. - uDim * .6), a * .92); }`;
const shared = { uT: { value: 0 }, uDim: { value: 0 }, uBolt: { value: 0 } };

function buildWorld(arena) {
  const C = () => ({ value: new THREE.Color() });
  sky = new THREE.Mesh(new THREE.SphereGeometry(320, 40, 24), new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false, fog: false, vertexShader: "varying vec3 vD; void main(){ vD = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }", fragmentShader: SKY_FRAG,
    uniforms: { ...shared, uTop: C(), uMid: C(), uLow: C(), uDisc: C(), uCloud: C(), uDir: { value: v3(0, 1, 0) }, uStars: { value: 0 } } }));
  sky.renderOrder = -10; scene.add(sky);
  clouds = [-7.5, -11].map((y, i) => { const m = new THREE.Mesh(new THREE.PlaneGeometry(320, 320), new THREE.ShaderMaterial({ transparent: true, depthWrite: false, vertexShader: "varying vec2 vP; void main(){ vP = position.xy; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }", fragmentShader: SEA_FRAG, uniforms: { ...shared, uCloud: C(), uFog: C() } }));
    m.rotation.x = -Math.PI / 2; m.rotation.z = i * 1.3; m.position.y = y; m.renderOrder = -5 + i; scene.add(m); return m; });
  arena.traverse(o => {
    if (!o.isMesh) return;
    if (o.name.startsWith("Glow")) o.material = new THREE.MeshBasicMaterial({ vertexColors: true, color: new THREE.Color(2.1, 1.7, 1.3) });
    else if (o.name.startsWith("Far")) o.material = new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.DoubleSide });
    else { o.material = new THREE.MeshLambertMaterial({ vertexColors: true, side: THREE.DoubleSide }); o.receiveShadow = true; o.castShadow = true; }
    if (o.name.startsWith("Far")) o.userData.far = true;
  });
  scene.add(arena); arena.name = "arena";
  for (const [x, z] of [[8.4, -4.5], [-8.4, -4.5], [4.5, -8.4], [-4.5, -8.4]]) { const l = new THREE.PointLight("#ffb45e", 9, 8, 1.7); l.position.set(x, 1.3, z); l.name = "lamp"; scene.add(l); }
  targetRing = new THREE.Mesh(new THREE.RingGeometry(.62, .74, 48), new THREE.MeshBasicMaterial({ color: "#ff6a4a", transparent: true, depthWrite: false, side: THREE.DoubleSide }));
  targetRing.rotation.x = -Math.PI / 2; targetRing.position.y = .04; targetRing.visible = false; scene.add(targetRing);
  setTheme("dusk");
}
function setTheme(name) {
  if (!sky) { theme = name; return; }
  const T = THEMES[name] || THEMES.dusk; theme = T; const u = sky.material.uniforms;
  u.uTop.value.set(T.top); u.uMid.value.set(T.mid); u.uLow.value.set(T.low); u.uDisc.value.set(T.disc); u.uCloud.value.set(T.cloud); u.uDir.value.set(...T.discPos).normalize(); u.uStars.value = T.stars || 0;
  for (const c of clouds) { c.material.uniforms.uCloud.value.set(T.cloud); c.material.uniforms.uFog.value.set(T.fog); }
  scene.fog = new THREE.Fog(T.fog, 16, 135);
  sun.color.set(T.sun); sun.userData.i = T.sunI; sun.position.set(...T.sunPos); hemi.color.set(T.hemiA); hemi.groundColor.set(T.hemiB); hemi.userData.i = T.hemiI;
  scene.traverse(o => { if (o.name === "lamp") o.userData.i = name === "day" ? 3 : 10; });
}

/* ---------- time ---------- */
const wait = s => new Promise((res, rej) => G.timers.push({ at: G.time + s, res, rej }));
const gate = async p => { const ep = G.epoch, r = await p; if (ep !== G.epoch) throw ABORT; return r; };
const shake = v => { if (!REDUCED) G.shake = Math.max(G.shake, v); };
const hitstop = s => { G.hold = Math.max(G.hold, REDUCED ? 0 : s); };
const slowmo = s => { G.slow = Math.max(G.slow, s); };
function flash(c, a = .5) { if (REDUCED) a *= .3; flashEl.style.transition = "none"; flashEl.style.background = c; flashEl.style.opacity = a; void flashEl.offsetWidth; flashEl.style.transition = "opacity .35s ease-out"; flashEl.style.opacity = 0; }

/* ---------- fighters ---------- */
const TAILS = [["tailA", 5], ["tailB", 4]];
const tmpQ = new THREE.Quaternion(), tmpQ2 = new THREE.Quaternion(), tmpV = v3(), tmpV2 = v3();
class Fighter {
  constructor(d, home, dir) {
    Object.assign(this, { side: d.side, team: d.team || d.side, name: d.name, title: d.title || "", palette: assets.cast[d.palette] ? d.palette : "koda" });
    this.sync(d); this.moves = d.moves || []; this.maxHp = d.maxHp;
    this.look = { glow: LOOK[this.palette][0], glow2: LOOK[this.palette][1] };
    this.home = home; this.dir = dir; this.scale = SCALE[this.palette];
    this.root = new THREE.Group(); this.root.position.copy(home); this.yaw = this.yawT = dir > 0 ? Math.PI / 2 : -Math.PI / 2;
    this.model = cloneSkinned(assets.cast[this.palette]); this.model.scale.setScalar(this.scale); this.root.add(this.model);
    this.mat = toon(this.look.glow); this.bones = {}; this.staff = null; this.outlines = [];
    const meshes = []; this.model.traverse(o => { if (o.isSkinnedMesh) meshes.push(o); if (o.isBone) this.bones[o.name] = o; });
    for (const m of meshes) {
      m.material = this.mat; m.castShadow = true; m.frustumCulled = false;
      const o = new THREE.SkinnedMesh(m.geometry, inkMat); o.bind(m.skeleton, m.bindMatrix); o.frustumCulled = false; m.parent.add(o); this.outlines.push(o);
      if (m.name.startsWith("Staff")) this.staff = [m, o];
    }
    this.rest = {}; for (const n in this.bones) this.rest[n] = this.bones[n].quaternion.clone();
    this.mixer = new THREE.AnimationMixer(this.model); this.acts = {}; this.cur = null; this.once = null; this.flash = 0; this.flashC = new THREE.Color("#ffffff"); this.alpha = 1; this.auraT = 0; this.air = 0;
    this.chains = TAILS.map(([n, k]) => ({ n, k, pts: null }));
    scene.add(this.root); this.idle(0);
  }
  sync(s) { this.hp = s.hp; this.energy = s.energy; this.status = { burn: 0, ...s.status }; this.cooldowns = { ...(s.cooldowns || {}) }; }
  get monk() { return !!this.staff; }
  get pos() { return this.root.position; }
  bone(n, out = v3()) { return this.bones[n].getWorldPosition(out); }
  chest() { return this.bone("chest").add(tmpV.set(0, .16 * this.scale, 0)); }
  head() { return this.bone("head").add(tmpV.set(0, .22 * this.scale, 0)); }
  hand(s = "R") { return this.bone("fing" + s); }
  staffTip() { const b = this.bones.staff; return b.localToWorld(v3(0, .95, 0)); }
  baseClip() {
    if (this.hp <= 0) return "ko";
    if (this.status.stun) return "stun";
    if (this.status.charging) return "m_raise";
    if (this.status.guard) return this.monk ? "m_guard" : "guard";
    return this.monk ? "m_idle" : "idle";
  }
  showStaff(v) { if (this.staff) for (const m of this.staff) m.visible = v; }
  play(name, { fade = .1, rate = 1, loop = false, from = 0, hold = false } = {}) {
    const clip = assets.clips[name]; if (!clip) return Promise.resolve();
    const a = this.acts[name] || (this.acts[name] = this.mixer.clipAction(clip));
    if (this.once) { const o = this.once; this.once = null; o.res(); }
    a.reset(); a.time = from; a.timeScale = rate; a.setLoop(loop ? THREE.LoopRepeat : THREE.LoopOnce, Infinity); a.clampWhenFinished = true; a.enabled = true; a.setEffectiveWeight(1); a.play();
    if (this.cur && this.cur !== a) this.cur.crossFadeTo(a, fade, false);
    this.cur = a; this.clip = name;
    this.showStaff(name.startsWith("m_") || ["ko", "hurt", "hurt2", "stagger", "stun", "victory"].includes(name));
    if (loop) return Promise.resolve();
    return new Promise((res, rej) => { this.once = { res, rej, end: G.time + (clip.duration - from) / rate, hold }; });
  }
  idle(fade = .18) { const n = this.baseClip(); if (n === "ko") { if (this.clip !== "ko") this.play("ko", { fade, hold: true }); return; } if (this.clip !== n || this.cur.loop !== THREE.LoopRepeat) this.play(n, { fade, loop: true, from: Math.random() * .5 }); }
  face(p) { const d = tmpV.subVectors(p, this.pos); if (d.x * d.x + d.z * d.z > .001) this.yawT = Math.atan2(d.x, d.z); }
  faceHome() { const foe = nearestFoe(this); this.yawT = foe ? Math.atan2(foe.home.x - this.home.x, foe.home.z - this.home.z) : this.dir > 0 ? Math.PI / 2 : -Math.PI / 2; }
  // Glide the root somewhere. arc lifts the path into a jump.
  move(to, d, ease = smooth, arc = 0) { const a = this.pos.clone(), b = to.clone(); const it = this.tween = { t: 0 }; return new Promise((res, rej) => { G.timers.push({ at: G.time + d, res, rej, tick: () => { if (this.tween !== it) return; const u = clamp(1 - (it.end - G.time) / d, 0, 1), e = ease(u); this.pos.lerpVectors(a, b, e); this.pos.y += arc * 4 * u * (1 - u); } }); it.end = G.time + d; }); }
  async dash(to, { speed = 13, trail = true } = {}) {
    this.face(to); const d = Math.max(.12, tmpV.subVectors(to, this.pos).length() / speed); sfx("dash");
    this.play(this.monk ? "m_glide" : "run", { loop: true, fade: .07, rate: 1.5 }); if (trail) this.streaks(d); fx.puff(v3(this.pos.x, .1, this.pos.z), 5, ["#c9c1b8"], .5);
    await this.move(to, d, u => u);
  }
  streaks(d, c = this.look.glow) { fx.item({ dur: d, step: () => { for (let i = 0; i < 2; i++) { const p = this.chest(); fx.emit({ x: p.x + rnd(-.2, .2), y: rnd(.2, 1.7), z: p.z + rnd(-.2, .2), vx: 0, vy: .01, vz: 0, life: .28, size: rnd(.12, .3), kind: 0, c, alpha: .5 }); } } }); }
  near(t, dist = 1.0) { const d = v3().subVectors(this.home, t.home).setY(0).normalize(); return t.pos.clone().setY(0).addScaledVector(d, dist * (t.scale + this.scale) / 2); }
  async goHome() { if (this.hp <= 0) return; this.play(this.monk ? "m_glide" : "backflip", { fade: .06, loop: this.monk }); if (this.monk) await this.move(this.home, .45); else { sfx("whoosh"); await this.move(this.home, .82, smooth, .25); } this.faceHome(); this.idle(); }
  hit(kind = "hurt", c = "#ffffff") { this.flash = 1; this.flashC.set(c); if (this.hp <= 0) return; this.play(this.status.guard && kind !== "stagger" ? (this.monk ? "m_guard" : "block") : kind, { fade: .04 }).then(() => this.idle()).catch(() => {}); }
  update(dt) {
    if (this.once && G.time >= this.once.end) { const o = this.once; this.once = null; o.res(); if (!this.once && !o.hold && this.cur && this.cur.loop === THREE.LoopOnce && !this.busy) this.idle(); }
    let d = this.yawT - this.yaw; d = ((d + Math.PI) % TAU + TAU) % TAU - Math.PI; this.yaw += d * (1 - Math.exp(-dt * 14)); this.root.rotation.y = this.yaw;
    this.mixer.update(dt); this.root.updateMatrixWorld(true); this.cloth(dt);
    this.flash *= Math.exp(-dt * 9); this.mat.userData.flash.value.copy(this.flashC).multiplyScalar(this.flash * .9);
    const act = G.active === this ? 1 : 0; this.mat.userData.rimK.value += ((act ? 1.0 : .5) - this.mat.userData.rimK.value) * Math.min(1, dt * 5);
    if (this.hp <= 0) return;
    if (this.status.burn > 0 && Math.random() < dt * 34) { const p = this.bone(pick(["chest", "spine", "foreL", "foreR", "shinL", "shinR", "head"])); fx.emit({ x: p.x + rnd(-.12, .12), y: p.y + rnd(-.1, .15), z: p.z + rnd(-.12, .12), vy: rnd(.8, 1.9), vx: rnd(-.2, .2), life: rnd(.3, .6), size: rnd(.18, .34), c: pick(["#ff9a3c", "#ff6a1f", "#ffd27a"]), c1: "#ff2a00", gain: 2 }); }
    if (this.status.smoke && Math.random() < dt * 12) { const p = this.chest(); fx.emit({ kind: 2, x: p.x + rnd(-.5, .5), y: rnd(.1, 1.7), z: p.z + rnd(-.4, .4), vy: rnd(.1, .4), life: 1.3, size: .5, size1: 1.1, alpha: .4, gain: 1, c: "#c4c9d2" }); }
    if (this.status.stun && Math.random() < dt * 12) { const p = this.head(), a = G.time * 6 + (Math.random() < .5 ? Math.PI : 0); fx.emit({ x: p.x + Math.cos(a) * .3, y: p.y + .28, z: p.z + Math.sin(a) * .3, life: .35, size: .2, c: "#fff0a8", gain: 2.4 }); }
    if (this.status.charging && (this.auraT -= dt) <= 0) { this.auraT = .09; const p = this.chest(), q = p.clone().add(v3(rnd(-.7, .7), rnd(-.9, .9), rnd(-.5, .5))); fx.bolt(p, q, { c: this.look.glow, w: .025, d: .12, amp: .15, branches: 0, seg: 3 }); fx.spray(p, 2, { kind: 0, c: this.look.glow, s0: .2, s1: 1, r: .5, size: .25, grav: -2 }); }
    this.ward && (this.ward.visible = !!this.status.guard);
    if (this.status.guard && !this.ward) this.raiseWard();
  }
  raiseWard() {
    const m = this.ward = new THREE.Mesh(new THREE.IcosahedronGeometry(1.12 * this.scale, 3), new THREE.ShaderMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, uniforms: { uC: { value: col(this.look.glow).clone() }, uT: shared.uT, uHit: this.wardHit = { value: 1 } },
      vertexShader: "varying vec3 vN, vV, vP; void main(){ vP = position; vec4 mv = modelViewMatrix * vec4(position,1.); vN = normalize(normalMatrix * normal); vV = normalize(-mv.xyz); gl_Position = projectionMatrix * mv; }",
      fragmentShader: `uniform vec3 uC; uniform float uT, uHit; varying vec3 vN, vV, vP; float hex(vec2 p){ p.x *= 1.1547; p.y += mod(floor(p.x), 2.) * .5; p = abs(mod(p, 1.) - .5); return abs(max(p.x * 1.5 + p.y, p.y * 2.) - 1.); }
        void main(){ float f = pow(1. - abs(dot(vN, vV)), 2.2); float h = smoothstep(.10, .02, hex(vec2(atan(vP.x, vP.z) * 3.2, vP.y * 4.2))); float s = .5 + .5 * sin(vP.y * 5. - uT * 5.); gl_FragColor = vec4(uC * (1.2 + uHit * 1.5), f * .60 + h * (.05 + .10 * s + uHit * .7)); }` }));
    m.position.y = .95 * this.scale; m.renderOrder = 8; this.root.add(m);
  }
  // Verlet cloth for the scarf or cape and the sash ends
  cloth(dt) {
    if (dt > 0) dt = Math.min(dt, 1 / 30);
    for (const ch of this.chains) {
      const b0 = this.bones[ch.n + 1]; if (!b0) continue;
      const len = (ch.n === "tailA" ? .138 : .12) * this.scale, back = tmpV2.set(-Math.sin(this.yaw), 0, -Math.cos(this.yaw)).clone();
      const root = b0.getWorldPosition(v3());
      if (!ch.pts || ch.pts[0].p.distanceToSquared(root) > 2.2) ch.pts = Array.from({ length: ch.k + 1 }, (_, i) => { const p = root.clone().add(v3(0, -i * len, 0)).addScaledVector(back, i * .02); return { p, q: p.clone() }; });
      const P = ch.pts; P[0].p.copy(root); P[0].q.copy(root);
      if (dt > 0) {
        const cape = ch.n === "tailA", w = Math.sin(G.time * 1.7 + this.home.x) * .5 + Math.sin(G.time * 4.1 + this.home.z * 3) * .3;
        for (let i = 1; i <= ch.k; i++) { const o = P[i], vx = (o.p.x - o.q.x) * .93, vy = (o.p.y - o.q.y) * .93, vz = (o.p.z - o.q.z) * .93; o.q.copy(o.p); const k = dt * dt; o.p.x += vx + (back.x * (cape ? 5 : 1.6) + 1.2 + w * 2.2) * k; o.p.y += vy - (cape ? 8.5 : 12) * k; o.p.z += vz + (back.z * (cape ? 5 : 1.6) - .6 + w * 1.4) * k; }
        const hip = this.bones.hips.getWorldPosition(v3()), chest = this.bones.neck.getWorldPosition(v3()), ax = chest.clone().sub(hip), L2 = ax.lengthSq();
        for (let it = 0; it < 5; it++) for (let i = 1; i <= ch.k; i++) {
          const a = P[i - 1].p, c = P[i].p, dl = v3().subVectors(c, a), l = dl.length() || 1e-4, k = (l - len) / l;
          if (i === 1) c.addScaledVector(dl, -k); else { a.addScaledVector(dl, k * .5); c.addScaledVector(dl, -k * .5); }
          const t = clamp(v3().subVectors(c, hip).dot(ax) / L2, -.7, 1), n = v3().copy(hip).addScaledVector(ax, t), off = v3().subVectors(c, n), r = (t < 0 ? .20 : .165) * this.scale, dd = off.length(); // stay outside the body
          if (dd < r) c.copy(n).addScaledVector(off.lengthSq() > 1e-6 ? off.normalize() : back, r);
          if (c.y < .03) c.y = .03;
        }
      }
      b0.parent.getWorldQuaternion(tmpQ);
      for (let i = 1; i <= ch.k; i++) { const b = this.bones[ch.n + i], w = tmpQ2.copy(tmpQ).multiply(this.rest[ch.n + i]), cur = tmpV.set(0, 1, 0).applyQuaternion(w), want = v3().subVectors(P[i].p, P[i - 1].p).normalize(), nw = new THREE.Quaternion().setFromUnitVectors(cur, want).multiply(w); b.quaternion.copy(tmpQ.clone().invert().multiply(nw)); tmpQ.copy(nw); }
    }
    this.root.updateMatrixWorld(true);
  }
  // A translucent double, for Mirage Rush
  ghost(c) {
    const m = cloneSkinned(this.model), mat = new THREE.MeshBasicMaterial({ color: col(c).clone().multiplyScalar(1.1), transparent: true, opacity: .55, blending: THREE.AdditiveBlending, depthWrite: false }); m.traverse(o => { if (o.isSkinnedMesh) { o.material = mat; o.castShadow = false; o.userData.shared = true; o.visible = o.material === mat && !o.name.startsWith("Staff"); o.frustumCulled = false; } });
    const g = new THREE.Group(); g.add(m); scene.add(g); const mixer = new THREE.AnimationMixer(m);
    return { g, mat, mixer, play(n, loop, rate = 1) { mixer.stopAllAction(); const a = mixer.clipAction(assets.clips[n]); a.setLoop(loop ? THREE.LoopRepeat : THREE.LoopOnce); a.clampWhenFinished = true; a.timeScale = rate; a.play(); mixer.update(0); } };
  }
  dispose() { this.root.removeFromParent(); this.mat.dispose(); if (this.ward) { this.ward.geometry.dispose(); this.ward.material.dispose(); } this.mixer.stopAllAction(); if (this.once) { this.once.rej(ABORT); this.once = null; } }
}
const bySide = s => fighters.find(f => f.side === s);
const foesOf = f => fighters.filter(x => x.team !== f.team);
const nearestFoe = f => foesOf(f).find(x => x.hp > 0) || foesOf(f)[0];

/* ---------- camera ---------- */
const cam = { pos: v3(0, 2.4, 9), look: v3(0, 1.2, 0), fov: 34, posT: v3(0, 2.4, 9), lookT: v3(0, 1.2, 0), fovT: 34, k: 3.2, follow: null };
// On narrow screens the lens widens so fighters stay in frame
const lens = fov => { const w = clamp(1.25 / camera.aspect, 1, 1.7); return 2 * Math.atan(Math.tan(fov * Math.PI / 360) * w) * 180 / Math.PI; };
const spread = () => camera.aspect < 1 ? .62 : 1;
function wide(k = 3.2) {
  cam.follow = null; cam.k = k; cam.fovT = lens(34);
  const duo = fighters.length > 2, solo = mode === "show", span = solo ? 1.25 : (duo ? 5.0 : 3.95) * (spread() < 1 ? .66 : 1), a = camera.aspect, hf = Math.atan(Math.tan(cam.fovT * Math.PI / 360) * a), dist = clamp(span / Math.tan(hf), solo ? 4.4 : duo ? 9.4 : 8.0, 19);
  if (solo) { const f = fighters[0]; cam.posT.set(f.pos.x + .9 + cam.shift, 1.35, dist); cam.lookT.set(f.pos.x + cam.shift, .98, 0); return; }
  cam.posT.set(0, duo ? 3.1 : 2.25, dist); cam.lookT.set(0, duo ? 1.0 : 1.18, 0);
}
function shot(pos, look, { k = 6, fov = 34, cut = false } = {}) { cam.follow = null; cam.posT.copy(pos); cam.lookT.copy(look); cam.fovT = fov = lens(fov); cam.k = k; if (cut && !REDUCED) { cam.pos.copy(pos); cam.look.copy(look); cam.fov = fov; } }
// Low hero shot of a caster, from the front and slightly to the side
function closeup(f, { cut = true, side = 1, dist = 2.5, h = 1.05, fov = 36 } = {}) { const d = f.dir; shot(v3(f.pos.x + d * dist * .78, h, f.pos.z + dist * .74 * side), v3(f.pos.x - d * .05, 1.30 * f.scale, f.pos.z), { cut, fov, k: 2.2 }); }
function over(a, d, { cut = false, k = 5 } = {}) { shot(v3(a.pos.x - a.dir * 1.9, 1.65, a.pos.z + 2.5), v3(a.pos.x + (d.pos.x - a.pos.x) * .74, 1.08, d.pos.z), { cut, k, fov: 35 }); }
function on(d, { cut = false, k = 6, dist = 4.6, h = 1.7, fov = 36 } = {}) { shot(v3(d.pos.x - d.dir * -1 * dist * .45, h, d.pos.z + dist), v3(d.pos.x, 1.1, d.pos.z), { cut, k, fov }); }
function updateCamera(dt) {
  if (cam.follow) cam.follow();
  const k = 1 - Math.exp(-dt * cam.k); cam.pos.lerp(cam.posT, k); cam.look.lerp(cam.lookT, k); cam.fov += (cam.fovT - cam.fov) * k;
  const t = G.time, s = G.shake; G.shake *= Math.exp(-dt * 7);
  camera.position.copy(cam.pos); camera.position.x += Math.sin(t * .35) * .16 + rnd(-s, s); camera.position.y += Math.sin(t * .5) * .06 + rnd(-s, s); camera.position.z += rnd(-s, s) * .5;
  if (camera.position.y < .25) camera.position.y = .25;
  camera.lookAt(cam.look); if (Math.abs(camera.fov - cam.fov) > .01) { camera.fov = cam.fov; camera.updateProjectionMatrix(); }
}

/* ---------- text over the stage ---------- */
function floater(f, text, cls = "", sub = "") {
  const p = f.head(); p.y += .25; p.project(camera); if (p.z > 1) return;
  const e = document.createElement("div"); e.className = "dmg " + cls; e.textContent = text; if (sub) { const s = document.createElement("small"); s.textContent = sub; e.append(s); }
  const n = overlay.querySelectorAll(`[data-f="${f.side}"]`).length; e.dataset.f = f.side;
  e.style.left = clamp((p.x * .5 + .5) * 100 + rnd(-2, 2), 6, 94) + "%"; e.style.top = clamp((-p.y * .5 + .5) * 100 - (n % 4) * 7, 8, 88) + "%";
  overlay.append(e); setTimeout(() => e.remove(), 1300);
}
function title(text, c) { titleEl.textContent = text; titleEl.style.setProperty("--c", c); titleEl.classList.remove("show"); void titleEl.offsetWidth; titleEl.classList.add("show"); }
const letterbox = v => bars.classList.toggle("show", v);
function banner(text, foe) { bannerEl.textContent = text; bannerEl.className = "banner" + (foe ? " foe" : ""); void bannerEl.offsetWidth; bannerEl.classList.add("show"); }

/* ---------- applying results ---------- */
function applyHit(m, h, opt = {}) {
  if (!h || h.done) return; h.done = true;
  const a = m.a, d = bySide(h.target); if (!d) return;
  if (h.miss) { if (d.hp > 0) { floater(d, "Miss", "miss"); fx.puff(d.chest().setY(.5), 14); sfx("whoosh"); d.play("dodge", { fade: .04 }).then(() => d.idle()).catch(() => {}); } return h; }
  d.hp = Math.max(0, d.hp - h.amount);
  floater(d, h.amount, h.crit ? "crit" : h.guarded ? "guarded" : "", h.crit ? "Critical" : h.guarded ? "Guarded" : "");
  if (h.shieldBreak) { d.status.guard = false; sfx("ice"); fx.spray(d.chest(), 30, { kind: 4, solid: true, c: d.look.glow, s0: 2, s1: 6, size: .22, life: .9, grav: 10, spin: 8, gain: 1.6 }); floater(d, "Guard shattered", "note"); hooks.log(`${d.name}'s guard shatters.`, "w"); }
  if (h.guarded) { sfx("block"); if (d.wardHit) { d.wardHit.value = 1.6; } } else sfx("hit", clamp(h.amount / 22, .45, 1.3));
  const kind = h.broke ? "stagger" : opt.kind || (h.amount > 17 ? "stagger" : pick(["hurt", "hurt2"]));
  if (h.broke) { d.status.charging = false; G.dimT = 0; floater(d, "Storm broken", "note"); hooks.log(`${a.name} breaks the storm.`, "w"); fx.ring(d.chest(), "#a9cbff", 2.6); }
  d.hit(kind, opt.flash || "#ffffff");
  if (h.burn) { d.status.burn = Math.max(d.status.burn, h.burn); floater(d, "Burning", "note fire"); }
  if (h.stun) { d.status.stun = true; floater(d, m.ev.move === "frostlance" ? "Frozen" : "Stunned", "note"); hooks.log(`${d.name} ${m.ev.move === "frostlance" ? "is frozen" : "is stunned"}.`, "w"); }
  if (h.drain) { d.energy = Math.max(0, d.energy - h.drain); floater(d, `−${h.drain} energy`, "note blue"); }
  const back = (n, label) => { a.hp = Math.max(0, a.hp - n); a.flash = .9; floater(a, n, "", label); fx.burst(a.chest(), "impact", .5); };
  if (h.counter) back(h.counter, "Counter"); if (h.shock) back(h.shock, "Shocked");
  shake(clamp(h.amount * .0042, .02, .2)); if (!opt.soft) hitstop(h.crit ? .13 : h.amount >= 14 ? .08 : .045);
  hooks.hud(); return h;
}
function applyHeal(h) { if (!h || h.done) return; h.done = true; const f = bySide(h.target); if (!f) return; f.hp = Math.min(f.maxHp, f.hp + h.amount); floater(f, "+" + h.amount, "heal"); hooks.hud(); }
function applySnap(ev) {
  const s = ev.snaps || (ev.snap && { p: ev.snap.p, e: ev.snap.e }); if (!s) return;
  for (const side in s) { const f = bySide(side); if (!f) continue; f.sync(s[side]); if (!f.once && !f.busy) f.idle(); } hooks.hud();
}

/* ---------- event playback ---------- */
const ctx = { get fx() { return fx; }, G, wait, shake, hitstop, slowmo, flash, title, letterbox, floater, applyHit, applyHeal, wide, shot, closeup, over, on, cam, sfx, foesOf, get scene() { return scene; }, get camera() { return camera; }, prop: n => { const m = assets.props[n].clone(); m.userData.shared = true; m.scale.setScalar(1); m.position.set(0, 0, 0); m.rotation.set(0, 0, 0); m.castShadow = true; m.material = n === "IceLance" ? iceMat : propMat; m.material.userData.shared = true; return m; } };
const propMat = new THREE.MeshLambertMaterial({ vertexColors: true, side: THREE.DoubleSide }), iceMat = new THREE.MeshLambertMaterial({ vertexColors: true, transparent: true, opacity: .88, emissive: "#2a7fb8", emissiveIntensity: .55 });
propMat.userData.shared = iceMat.userData.shared = true; ctx.propMat = propMat;

async function playEvent(ev) {
  if (ev.kind === "turnStart") {
    const f = bySide(ev.actor); if (!f) return; G.active = f; f.status.guard = false;
    if (ev.burnTick) { on(f, { k: 4 }); fx.burst(f.chest(), "fire", .6); sfx("fire"); f.hp = Math.max(0, f.hp - ev.burnTick); floater(f, ev.burnTick, "fire", "Burn"); f.hit("hurt", "#ff9a4a"); hooks.log(`${f.name} takes ${ev.burnTick} from Burn.`, f.team === myTeam ? "p" : "e"); hooks.hud(); await wait(.7); wide(); }
  } else if (ev.kind === "skip") { const f = bySide(ev.actor); floater(f, "Can't move", "note"); hooks.log(`${f.name} can't move and loses the turn.`, "w"); await wait(1.0);
  } else if (ev.kind === "ko") { const f = bySide(ev.actor); f.hp = 0; f.status = { burn: 0 }; f.play("ko", { fade: .06, hold: true }).catch(() => {}); hooks.log(`${f.name} is down.`, "w"); hooks.hud(); sfx("boom", .6); slowmo(.5); await wait(.8);
  } else if (ev.kind === "move") {
    const a = bySide(ev.actor), hits = (ev.hits || []).map(h => ({ ...h })), heals = (ev.heals || []).map(h => ({ ...h })), mine = a.team === myTeam;
    const d = bySide(ev.target || (hits[0] && hits[0].target)) || nearestFoe(a), ds = [...new Set(hits.map(h => h.target))].map(bySide); if (!ds.length) ds.push(d);
    G.active = a; a.busy = true; hooks.log(`${a.name} uses ${hooks.moveName(ev.move)}.`, mine ? "p" : "e"); hooks.acting(a, ev.move);
    if (ev.evaded) hooks.log(`${d.name} vanishes into smoke. The attack misses.`, "w");
    const rank = (a.moves.find(x => x.id === ev.move) || {}).rank || 1, m = { ev, a, d, ds, hits, heals, rank, k: 1 + (rank - 1) * .22, hit: o => applyHit(m, hits.find(h => !h.done), o), hitOn: (f, o) => applyHit(m, hits.find(h => !h.done && h.target === f.side), o), name: () => hooks.moveName(ev.move) };
    a.face(d.pos);
    try { await (MOVES[ev.move] || MOVES.focus)(ctx, m); }
    catch (e) { if (e === ABORT) throw e; console.error("move", ev.move, e); }
    a.busy = false; for (const h of hits) applyHit(m, h, { soft: true }); for (const h of heals) applyHeal(h);
    letterbox(false); G.dimT = 0; if (a.pos.distanceTo(a.home) > .05 && a.hp > 0) a.pos.copy(a.home); a.faceHome(); wide();
  } else if (ev.kind === "end") {
    applySnap(ev); const team = ev.winner, win = fighters.filter(f => f.team === team), lose = fighters.filter(f => f.team !== team);
    for (const f of lose) { f.hp = 0; f.status = { burn: 0 }; f.idle(.06); } G.dimT = 0; G.active = null; hooks.hud();
    for (const f of win) if (f.hp > 0) { f.status = { burn: 0 }; f.play("victory", { fade: .25, hold: true }).catch(() => {}); }
    const w = win.find(f => f.hp > 0) || win[0]; const mine = team === myTeam; sfx(mine ? "win" : "lose"); hooks.log(`${win.map(f => f.name).join(" and ")} win${win.length > 1 ? "" : "s"} the duel.`, "w");
    await wait(.5); if (w) closeup(w, { cut: false, dist: 3.1, h: 1.0 }); await wait(1.0); return;
  }
  applySnap(ev);
}
let chain = Promise.resolve(), pending = 0;
function playEvents(events) {
  const ep = G.epoch; pending++;
  chain = chain.catch(() => {}).then(async () => {
    pending--;
    for (const ev of events) {
      if (ep !== G.epoch) return;
      if (document.hidden || !running || pending > 2) { settle(ev); continue; } // nobody is watching, or we fell behind: jump to the result
      try { await gate(playEvent(ev)); } catch (e) { if (e === ABORT) return; console.error(e); settle(ev); }
    }
  });
  return chain;
}
function settle(ev) { applySnap(ev); if (ev.kind === "ko") { const f = bySide(ev.actor); if (f) { f.hp = 0; f.idle(0); } } if (ev.kind === "end") for (const f of fighters) if (f.team !== ev.winner) { f.hp = 0; f.idle(0); } hooks.hud(); }

/* ---------- set-up ---------- */
function reset() {
  G.epoch++; for (const t of G.timers.splice(0)) t.rej(ABORT); fx.clear(); for (const f of fighters) f.dispose(); fighters = [];
  G.dim = G.dimT = G.shake = G.hold = G.slow = 0; G.active = null; selectable = null; hovered = null; target = null; if (targetRing) targetRing.visible = false; letterbox(false); overlay.replaceChildren(); titleEl.classList.remove("show"); bannerEl.className = "banner";
}
// list: fighter states. The viewer's team always stands on the left.
function setup(list, { team = "p", theme: th = "dusk" } = {}) {
  reset(); mode = "fight"; myTeam = team; setTheme(th);
  const teams = { l: list.filter(f => (f.team || f.side) === team), r: list.filter(f => (f.team || f.side) !== team) };
  for (const [k, dir] of [["l", 1], ["r", -1]]) teams[k].forEach((d, i, all) => { const pos = all.length > 1 ? (i ? v3(-dir * 3.55, 0, -1.2) : v3(-dir * 2.5, 0, 1.05)) : v3(-dir * 2.55, 0, 0); pos.x *= spread(); fighters.push(new Fighter(d, pos, dir)); });
  for (const f of fighters) { f.faceHome(); f.yaw = f.yawT; }
  wide(); cam.pos.copy(cam.posT).add(v3(0, 1.6, 3)); cam.look.copy(cam.lookT); hooks.hud();
}
// One fighter on stage, for the hub
function showcase(palette, th = "dusk", shift = 0) {
  reset(); mode = "show"; cam.shift = shift; myTeam = "p"; setTheme(th); const f = new Fighter({ side: "p", name: "", palette, maxHp: 1, hp: 1, energy: 0 }, v3(0, 0, 0), 1); f.yaw = f.yawT = .35; f.faceHome = () => { f.yawT = .35; }; fighters.push(f); wide(); cam.pos.copy(cam.posT); cam.look.copy(cam.lookT); return f;
}

/* ---------- frame ---------- */
let leafT = 0, boltT = 4;
function ambient(dt) {
  if (!theme || !theme.leaves) return;
  if ((leafT -= dt) <= 0) { leafT = .16; fx.emit({ kind: 3, x: rnd(-10, 6), y: rnd(3, 6), z: rnd(-8, 5), vx: rnd(.5, 1.5), vy: -.55, vz: rnd(-.2, .5), life: rnd(4, 7), size: rnd(.08, .15), size1: .1, spin: rnd(-3, 3), gain: 1, fade: .3, fadeIn: .1, c: pick(theme.leaves) }); }
  if (theme.rain) {
    for (let i = 0; i < 5; i++) fx.emit({ kind: 1, x: rnd(-9, 9), y: rnd(6, 9), z: rnd(-7, 5), vx: -1.5, vy: -17, life: .5, size: .055, size1: .05, c: "#9fb4e6", alpha: .35, gain: 1, fade: .1 });
    if ((boltT -= dt) <= 0) { boltT = rnd(5, 11); shared.uBolt.value = 1.3; if (G.dim < .1) sfx("thunder", .3); }
  }
  shared.uBolt.value *= Math.exp(-dt * 6);
}
function frame(now) {
  if (!running) return; requestAnimationFrame(frame);
  const raw = Math.min(.05, (now - last) / 1000); last = now; if (G.manual) return;
  let k = 1; if (G.hold > 0) { G.hold -= raw; k = .04; } else if (G.slow > 0) { G.slow -= raw; k = .35; }
  step(raw * k, raw);
  // Drop effects on slow machines rather than frames
  if (++frames > 90) { slowFrames += (raw > .030 ? 1 : -.4); slowFrames = Math.max(0, slowFrames); if (slowFrames > 70 && quality > 0) { quality--; slowFrames = 0; applyQuality(); } }
}
function step(dt, raw = dt) {
  G.time += dt; shared.uT.value = G.time; G.dim += (G.dimT - G.dim) * Math.min(1, raw * 6); shared.uDim.value = G.dim;
  for (let i = 0; i < G.timers.length; i++) { const t = G.timers[i]; t.tick?.(); if (G.time >= t.at) { G.timers.splice(i--, 1); t.res(); } }
  sun.intensity = sun.userData.i * (1 - G.dim * .72); hemi.intensity = hemi.userData.i * (1 - G.dim * .55);
  scene.getObjectByName("arena")?.children.forEach(o => { if (o.userData.far) o.material.color.setScalar(1 - G.dim * .7); });
  for (const f of fighters) { f.update(dt); if (f.wardHit) f.wardHit.value *= Math.exp(-dt * 5); }
  ambient(dt); fx.update(dt); updateCamera(raw);
  const t = selectable ? (hovered && selectable.includes(hovered.side) ? hovered : target && bySide(target)) : null;
  if (targetRing) { targetRing.visible = !!t && t.hp > 0; if (t) { targetRing.position.set(t.pos.x, .045, t.pos.z); targetRing.scale.setScalar(1 + .06 * Math.sin(G.time * 6)); } }
  if (composer) composer.render(); else renderer.render(scene, camera);
}
function applyQuality() { fx.low = quality < 2; bloom.enabled = quality > 0; renderer.shadowMap.autoUpdate = true; resize(); }
function resize() {
  if (!wrap || !renderer) return; const w = wrap.clientWidth, h = wrap.clientHeight; if (!w || !h) return;
  const pr = Math.min(window.devicePixelRatio || 1, [1, 1.25, 1.75][quality]); renderer.setPixelRatio(pr); renderer.setSize(w, h, false); composer.setPixelRatio(pr); composer.setSize(w, h);
  camera.aspect = w / h; camera.updateProjectionMatrix(); if (mode !== "none" && !G.active?.busy) wide();
}
const ray = new THREE.Raycaster(), ndc = new THREE.Vector2();
function pickAt(e) {
  const r = canvas.getBoundingClientRect(); ndc.set((e.clientX - r.left) / r.width * 2 - 1, -((e.clientY - r.top) / r.height * 2 - 1)); ray.setFromCamera(ndc, camera);
  let best = null, bd = .75; for (const f of fighters) { if (f.hp <= 0) continue; const d = ray.ray.distanceSqToSegment(f.pos, f.pos.clone().setY(1.8 * f.scale)); if (Math.sqrt(d) < bd) { bd = Math.sqrt(d); best = f; } } return best;
}

window.KodaEngine = {
  load, sfx, isMuted, setMuted, setup, showcase, playEvents,
  mount(el) {
    wrap = el; canvas = document.createElement("canvas"); canvas.setAttribute("aria-label", "Battle stage"); const mk = c => { const d = document.createElement("div"); d.className = c; return d; };
    overlay = mk("overlay"); bars = mk("bars"); titleEl = mk("techtitle"); flashEl = mk("flash"); bannerEl = mk("banner"); el.prepend(canvas, bars, flashEl, overlay, titleEl, bannerEl);
    renderer = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: "high-performance" }); renderer.toneMapping = THREE.NeutralToneMapping; renderer.toneMappingExposure = 1.06; renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFShadowMap;
    scene = new THREE.Scene(); camera = new THREE.PerspectiveCamera(34, 2, .1, 700);
    hemi = new THREE.HemisphereLight("#ffffff", "#666666", 1.5); hemi.userData.i = 1.5; scene.add(hemi);
    sun = new THREE.DirectionalLight("#ffffff", 3); sun.userData.i = 3; sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); Object.assign(sun.shadow.camera, { left: -11, right: 11, top: 11, bottom: -11, near: 1, far: 45 }); sun.shadow.bias = -.0006; sun.shadow.normalBias = .03; scene.add(sun, sun.target);
    fx = new Effects(scene, camera, G);
    const rt = new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, samples: 4 }); composer = new EffectComposer(renderer, rt); composer.addPass(new RenderPass(scene, camera)); bloom = new UnrealBloomPass(new THREE.Vector2(256, 256), .34, .5, 1.05); composer.addPass(bloom); composer.addPass(new OutputPass());
    new ResizeObserver(resize).observe(el); resize();
    canvas.addEventListener("pointermove", e => { hovered = selectable ? pickAt(e) : null; canvas.style.cursor = hovered && selectable.includes(hovered.side) ? "pointer" : ""; });
    canvas.addEventListener("click", e => { if (!selectable) return; const f = pickAt(e); if (f && selectable.includes(f.side)) hooks.target(f.side); });
  },
  setHooks(h) { hooks = { ...hooks, ...h }; },
  setSelectable(s) { selectable = s; if (!s) { hovered = null; canvas.style.cursor = ""; } },
  setTarget(s) { target = s; },
  banner,
  flushed: () => chain,
  start() { if (!running) { running = true; last = performance.now(); requestAnimationFrame(frame); } resize(); },
  stop() { running = false; },
  get fighters() { return fighters; }, bySide,
  // for screenshots and tests: advance time by hand
  _debug: { step, G, cam, get fx() { return fx; }, render: () => composer.render(), info: () => renderer.info.render },
};
