// Koda's 3D battle renderer. The server decides every outcome and sends events;
// this file stages them with the people, clothes and places made in Blender (art/).
import * as THREE from "./vendor/three.module.js";
import { GLTFLoader } from "./vendor/GLTFLoader.js";
import { clone as cloneSkinned } from "./vendor/SkeletonUtils.js";
import { EffectComposer } from "./vendor/EffectComposer.js";
import { RenderPass } from "./vendor/RenderPass.js";
import { ShaderPass } from "./vendor/ShaderPass.js";
import { UnrealBloomPass } from "./vendor/UnrealBloomPass.js";
import { Lens } from "./lens.js";
import { Lines } from "./drawn.js";
import { OutputPass } from "./vendor/OutputPass.js";
import { Effects, NOISE, rnd, pick, clamp, smooth, easeOut, easeIn, v3, col, TAU } from "./fx.js";
import { SLOT, fullLook, FEMALE, STAVES, stowed, dress, loadLook, part, quality as parts, surfaceMaterial, kindOf } from "./look.js";
import { Pet, ACTS } from "./pets.js";
import { ARTS } from "./petarts.js";
import { Spirit, SPIRITS } from "./spirits.js";
import { Blend, MOVED } from "./blend.js";
import { makeMirror } from "./mirror.js";
import * as World from "./world.js";
import { MOVES as OLD } from "./moves.js";
import { ARTS as HUNDRED, NEEDS } from "./arts.js";
import { AWAKE, awakened } from "./awake.js";
import { sealed, dreaming, butterflies } from "./legends.js";
import { sfx, isMuted, setMuted } from "./sfx.js";
import { fileAt } from "./at.js";

const REDUCED = matchMedia("(prefers-reduced-motion: reduce)").matches;
const ABORT = Symbol("abort");
const SCALE = { onimaru: 1.1, varga: 1.04, ikaru: 1.05, bandit: 1.05, kuro: 1.03 };
// The colour of a fighter's chakra follows the eyes
const glowOf = eyes => { const h = {}, c = new THREE.Color(eyes); c.getHSL(h); const s = clamp(h.s * 1.5, .35, .95); return ["#" + new THREE.Color().setHSL(h.h, s, .70).getHexString(), "#" + new THREE.Color().setHSL((h.h + .97) % 1, s, .50).getHexString()]; };

/* ---------- global state ---------- */
const G = { time: 0, scale: 1, hold: 0, slow: 0, shake: 0, epoch: 0, timers: [], dim: 0, dimT: 0, active: null };
let renderer, scene, camera, composer, bloom, warp, ink, fx, canvas, wrap, overlay, bars, titleEl, flashEl, bannerEl;
let assets = null, loading = null, running = false, last = 0, myTeam = "p", mode = "none";
let giants = [], fighters = [], selectable = null, hovered = null, target = null, targetRing = null, quality = 3, sharp = 1, edges, crisp = null, glass = null, pen = null, inset = { top: 0, bottom: 0, left: 0, right: 0, now: 0, side: 0 }, home = "dusk";
let hooks = { hud() {}, log() {}, moveName: x => x, condition: x => ({ name: x, good: false }), acting() {}, target() {}, petLine: (id, name) => `${name}'s ${id} helps.`, petting() {}, petMove: id => id };
const TINT = { hare: "#ff8a6a", lion: "#ffd27a", cat: "#ff9a4a", fox: "#bfe8ff", wolf: "#a8cdff", crow: "#aab6ff", toad: "#b8e06a", turtle: "#8fe2ff", owl: "#ffe2a0", dragon: "#ff8a3a" }; // the colour of a companion's big moment

/* ---------- loading ---------- */
function load(onProgress = () => {}) {
  if (loading) return loading;
  let done = 0; const step = p => p.then(x => { onProgress(++done / 4); return x; });
  loading = Promise.all([step(new GLTFLoader().loadAsync(fileAt("models/anims.glb"))), step(part("props")), step(World.build()), step(World.setTheme(home))]).then(([anims, props]) => {
    assets = { rig: anims.scene, clips: {}, props: {} };
    for (const c of anims.animations) { c.tracks = c.tracks.filter(t => !t.name.endsWith(".position") || t.name.startsWith("hips")); for (const t of c.tracks) { finer(t); finer(t); } assets.clips[c.name] = c; }
    for (const g of props.userData.all) assets.props[g.name] = g;
    targetRing = new THREE.Mesh(new THREE.RingGeometry(.60, .68, 64), new THREE.MeshBasicMaterial({ color: "#ff5a4a", transparent: true, depthWrite: false, side: THREE.DoubleSide }));
    targetRing.rotation.x = -Math.PI / 2; targetRing.position.y = .04; targetRing.visible = false; scene.add(targetRing); World.detail(quality);
  });
  loading.catch(() => { loading = null; });
  return loading;
}

/* ---------- time ---------- */
const wait = s => new Promise((res, rej) => G.timers.push({ at: G.time + s, res, rej }));
const gate = async p => { const ep = G.epoch, r = await p; if (ep !== G.epoch) throw ABORT; return r; };
const shake = v => { if (!REDUCED) G.shake = Math.max(G.shake, v); };
const hitstop = s => { G.hold = Math.max(G.hold, REDUCED ? 0 : s); };
let pacing = 1; // how fast fights are shown, chosen by the player
const slowmo = s => { G.slow = Math.max(G.slow, s); };
// Speed lines around a point, and at most one stark drawn frame a second on the hardest hits
function lines(at, k = 1) { if (REDUCED) k *= .35; G.aim = at.clone(); G.lines = Math.max(G.lines || 0, k); }
function impact(at, k = 1) { lines(at, k); if (!REDUCED && G.time - (G.inkAt ?? -9) > 1.1) { G.inkAt = G.time; G.ink = .085; } }
function flash(c, a = .5) { a *= REDUCED ? .3 : .58; flashEl.style.transition = "none"; flashEl.style.background = c; flashEl.style.opacity = a; void flashEl.offsetWidth; flashEl.style.transition = "opacity .35s ease-out"; flashEl.style.opacity = 0; }

/* ---------- fighters ---------- */
const tmpC = new THREE.Color(), TAINT = [["poison", "#7f9c4a", .34], ["wound", "#a8242c", .36], ["bleed", "#98222a", .28], ["wither", "#75688c", .50], ["static", "#e8c86a", .24], ["weak", "#7a5c9c", .30], ["kindled", "#f08a3c", .26], ["keen", "#f2cf7c", .20], ["regen", "#7fd0a0", .20]];
const TAILS = [["tailA", 5], ["tailB", 4]];
const STAFF = { idle: "m_idle", run: "m_glide", seal: "m_raise", cast: "m_cast", summon: "m_raise", crush: "m_cast", throw: "m_cast", slash: "m_swing", slam: "m_swing", punch: "m_swing", guard: "m_guard", block: "m_guard", backflip: "m_glide", step: "m_glide", stepb: "m_glide", draw: "m_cast", beat: "m_raise", brace: "m_guard" };
const LOOPS = new Set(["beat", "brace", "seal", "m_raise", "m_cast", "m_glide", "run", "guard", "m_guard", "idle", "m_idle", "proud", "k_idle", "o_idle", "d_idle", "f_idle", "s_idle", "w_guard", "swagger", "folded", "drawn", "perch", "beckon"]);
// In a fight the weapon stays in the hand, with a stance of its own; it is put away only while the hands are needed for something else
const STANCE = { katana: "k_idle", odachi: "o_idle", daggers: "d_idle", fan: "f_idle", scythe: "s_idle" }, FREE = new Set(["draw", "beat", "brace", "seal", "cast", "throw", "punch", "uppercut", "summon", "crush", "leap", "dive", "meditate", "kick", "stun"]);
const NATURE = { fire: "#ff7a2a", wind: "#9ff5e0", storm: "#8fb4ff", water: "#5cc8ff", earth: "#e0a860" };
// Clips are stored at 30 poses a second; in between runs a curve instead of straight lines, so quick strokes stay round on fast screens
function finer(t) {
  const n = t.times.length, k = t.getValueSize(), v = t.values; if (n < 4) return; const T = new Float32Array(n * 2 - 1), W = new Float32Array((n * 2 - 1) * k), quat = k === 4;
  for (let i = 0; i < n; i++) { T[i * 2] = t.times[i]; for (let j = 0; j < k; j++) W[i * 2 * k + j] = v[i * k + j]; }
  for (let i = 0; i < n - 1; i++) {
    const a = Math.max(0, i - 1), d = Math.min(n - 1, i + 2), o = (i * 2 + 1) * k; T[i * 2 + 1] = (t.times[i] + t.times[i + 1]) / 2; let L = 0;
    const sg = q => { if (!quat) return 1; let s = 0; for (let j = 0; j < 4; j++) s += v[q * 4 + j] * v[i * 4 + j]; return s < 0 ? -1 : 1; }, sa = sg(a), sc = sg(i + 1), sd = sg(d);
    for (let j = 0; j < k; j++) { const x = (9 * (v[i * k + j] + sc * v[(i + 1) * k + j]) - sa * v[a * k + j] - sd * v[d * k + j]) / 16; W[o + j] = x; L += x * x; } if (quat) { L = Math.sqrt(L); for (let j = 0; j < 4; j++) W[o + j] /= L; }
  }
  t.times = T; t.values = W;
}
const tmpQ = new THREE.Quaternion(), tmpQ2 = new THREE.Quaternion(), tmpV = v3(), tmpV2 = v3();
const SP = { low: v3(), up: v3(), side: v3(), front: v3(), a: v3(), b: v3(), p: v3() };
class Fighter {
  constructor(d, home, dir) {
    Object.assign(this, { side: d.side, team: d.team || d.side, kind: d.kind, name: d.name, title: d.title || "", member: !!d.member, wears: fullLook(d.look) });
    this.sync(d); this.moves = d.moves || []; this.maxHp = d.maxHp; this.maxEnergy = d.maxEnergy || 100; this.paths = d.paths || {}; this.boons = d.boons || {}; this.power = d.power || 1; this.speed ||= 1;
    const g = glowOf(this.wears.eyes); this.look = { glow: g[0], glow2: g[1] };
    this.home = home; this.dir = dir; this.scale = (SCALE[d.kind] || 1) * (FEMALE.has(this.wears.face) ? .965 : 1);
    this.root = new THREE.Group(); this.root.position.copy(home); this.yaw = this.yawT = dir > 0 ? Math.PI / 2 : -Math.PI / 2; this.root.visible = false;
    this.flash = 0; this.flashC = new THREE.Color("#ffffff"); this.auraT = 0; this.once = null; this.cur = null; this.fear = 0; this.gone = 0; this.frost = 0; this.stone = 0; this.burnt = 0; this.wet = 0;
    this.chains = TAILS.map(([n, k]) => ({ n, k, pts: null })); this.acts = {}; scene.add(this.root);
    const ep = G.epoch; this.ready = this.build().then(() => { if (ep !== G.epoch) this.dispose(); });
  }
  async build() {
    this.mat = surfaceMaterial({ scale: 13 }); const d = this.doll = await dress(assets.rig, this.wears, cloneSkinned, this.mat);
    this.model = d.root; this.model.scale.setScalar(this.scale); this.root.add(this.model); this.bones = d.bones; this.u = this.mat.userData.u; this.u.uRim.value.set(this.look.glow); this.rearm();
    this.rest = {}; for (const [n, k] of TAILS) for (let i = 1; i <= k; i++) if (this.bones[n + i]) this.rest[n + i] = this.bones[n + i].quaternion.clone();
    this.mixer = new THREE.AnimationMixer(this.model); this.flow = new Blend(MOVED.map(n => this.bones[n]).filter(Boolean)); this.idle(0); this.root.visible = true; if (this.status.guard) this.raiseWard();
    if (this.wears.pet) await this.call(this.wears.pet).catch(e => console.warn("pet", e));
  }
  // The companion keeps its own place beside its owner
  async call(id) { const p = await Pet.make(id, { scene, fx, sfx, wait }); if (this.left) return p.dispose(); this.pet?.dispose(); this.pet = p; p.others = () => fighters; p.place(this.den(), this.dir > 0 ? 1.1 : -1.1); }
  den() { const s = spread(), back = this.home.z < -.5, big = clamp(this.pet?.size || .5, .3, 1.1); if (mode !== "show" && !this.home.z) { const long = { fox: .20, wolf: .12, dragon: .10 }[this.pet?.id] || 0; return s < 1 ? v3(this.home.x + this.dir * (.62 + long * .5), 0, -1.05 - .30 * big) : v3(this.home.x - this.dir * (.80 + .34 * big + long), 0, -.38 - .42 * big); } return mode === "show" ? v3(this.home.x + .74, 0, this.home.z + .34) : v3(this.home.x - this.dir * (back ? .66 : .80) * s, 0, this.home.z + (back ? .42 : .52)); }
  sync(s) { this.hp = s.hp; this.energy = s.energy; this.stance = s.stance || ""; this.status = { ...s.status }; this.cooldowns = { ...(s.cooldowns || {}) }; this.petIn = s.petIn || 0; this.petBig = !!s.petBig; this.last = s.last || ""; this.streak = s.streak || 0; this.healed = s.healed || 0; this.pouch = { ...(s.pouch || {}) }; this.gauge = s.gauge || 0; if (s.speed) this.speed = s.speed; }
  get monk() { return STAVES.has(kindOf(this.wears.weapon)); }
  get pos() { return this.root.position; }
  rearm() { this.arm(this.monk || mode === "fight" || !stowed(this.wears.pose || "swagger", this.wears.weapon)); }
  arm(v) { if (this.armed === v && this.drawn) return; if (this.drawn && mode === "fight" && !this.monk && v !== this.armed) { const p = this.hand(); fx.flare(p, this.edgeColour(), .42, .16); if (v) sfx("star", .25); } this.drawn = !!this.doll; this.armed = v; if (!this.doll) return; const on = v || this.monk; for (const m of this.doll.held) m.visible = on; for (const m of this.doll.worn) m.visible = !on; }
  bone(n, out = v3()) { return this.doll ? this.bones[n].getWorldPosition(out) : out.copy(this.pos).setY(1.1); }
  chest() { return this.bone("chest").add(tmpV.set(0, .16 * this.scale, 0)); }
  head() { return this.bone("head").add(tmpV.set(0, .20 * this.scale, 0)); }
  hand(s = "R") { return this.bone("fing" + s); }
  staffTip() { return this.monk && this.doll ? this.bones.staff.localToWorld(v3(0, .92, 0)) : this.hand(); }
  still() { return this.status.freeze || this.status.stun || this.status.sleep; }
  baseClip() {
    if (this.hp <= 0) return "ko";
    if (this.still()) return "stun";
    if (this.status.charging) return "m_raise";
    if (this.status.guard) return this.monk ? "m_guard" : "guard";
    const p = this.wears.pose || "swagger"; return mode === "show" && this.doll && assets.clips[p] ? p : this.monk ? "m_idle" : "idle";
  }
  play(name, { fade = .1, rate = 1, loop = false, from = 0, hold = false } = {}) {
    if (this.monk) name = STAFF[name] || name; else if (mode === "fight" && this.doll) { const free = FREE.has(name); if (!free) name = name === "idle" ? STANCE[kindOf(this.wears.weapon)] || name : name === "guard" ? "w_guard" : name === "block" ? "w_block" : name; this.arm(!free); }
    const clip = assets.clips[name]; if (!clip || !this.mixer) return Promise.resolve();
    if (LOOPS.has(name) && !loop) { loop = true; }
    const a = this.acts[name] || (this.acts[name] = this.mixer.clipAction(clip));
    if (this.once) { const o = this.once; this.once = null; o.res(false); } // cut short: whoever waited must not start anything on top of the new movement
    a.reset(); a.time = Math.min(from, clip.duration * .9); a.timeScale = rate; a.setLoop(loop ? THREE.LoopRepeat : THREE.LoopOnce, Infinity); a.clampWhenFinished = true; a.enabled = true; a.setEffectiveWeight(1); a.play();
    if (this.cur && this.cur !== a) this.cur.stop(); this.flow.start(fade ? clamp(fade * 1.7, .10, .42) : 0);
    this.cur = a; this.clip = name;
    if (loop) return Promise.resolve();
    return new Promise((res, rej) => { this.once = { res, rej, end: G.time + (clip.duration - from) / rate, hold }; });
  }
  idle(fade = .18) { if (!this.mixer) return; const n = this.baseClip(); if (n === "ko") { if (this.clip !== "ko") this.play("ko", { fade, hold: true }); return; } if (this.clip !== (mode === "fight" && !this.monk ? n === "idle" ? STANCE[kindOf(this.wears.weapon)] || n : n === "guard" ? "w_guard" : n : n) || this.cur.loop !== THREE.LoopRepeat) this.play(n, { fade, loop: true, from: Math.random() * 3, rate: rnd(.92, 1.08) }); } // no two fighters breathe in step
  face(p) { const d = tmpV.subVectors(p, this.pos); if (d.x * d.x + d.z * d.z > .001) this.yawT = Math.atan2(d.x, d.z); }
  // What the eyes are on: the acting enemy, else the nearest one, else the viewer
  gaze() { if (mode === "show") return camera.position; const foe = G.active && G.active.team !== this.team && G.active.hp > 0 && G.active.root.visible ? G.active : nearestFoe(this); return foe?.doll ? foe.bones.head.getWorldPosition(this.eyeAt ||= v3()) : null; }
  // Loose hair lags behind the body
  trail(dt) {
    const W = this.sway ||= { p: this.pos.clone(), y: this.yaw, v: v3(), s: v3(), a: v3() }; if (dt <= 0) return; const u = this.u.uSway.value, c = Math.cos(this.yaw), n = Math.sin(this.yaw);
    W.a.subVectors(this.pos, W.p).divideScalar(dt); W.p.copy(this.pos); if (W.a.lengthSq() > 900) W.a.set(0, 0, 0); let dy = this.yaw - W.y; W.y = this.yaw; if (Math.abs(dy) > 1) dy = 0;
    W.s.set(-(W.a.x * c - W.a.z * n) - dy / dt * .5, -W.a.y * .6, -(W.a.x * n + W.a.z * c)).multiplyScalar(.030); W.s.clampLength(0, .30); if (this.jolt > 0 || this.pain > .8) W.s.z += .10;
    W.v.addScaledVector(W.s.sub(u), dt * 90).multiplyScalar(Math.exp(-dt * 9)); u.addScaledVector(W.v, dt); u.clampLength(0, .34);
  }
  // Ready stance: toward the opponent, opened a little toward the audience
  faceHome() { const foe = nearestFoe(this), y = foe ? Math.atan2(foe.home.x - this.home.x, foe.home.z - this.home.z) : this.dir * Math.PI / 2; this.yawT = y - Math.sign(Math.sin(y)) * (this.dir > 0 ? .22 : .70); }
  // Glide the root somewhere. arc lifts the path into a jump.
  move(to, d, ease = smooth, arc = 0, bow = 0) { const a = this.pos.clone(), b = to.clone(); const it = this.tween = { t: 0 }; return new Promise((res, rej) => { G.timers.push({ at: G.time + d, res, rej, tick: () => { if (this.tween !== it) return; const u = clamp(1 - (it.end - G.time) / d, 0, 1), e = ease(u); this.pos.lerpVectors(a, b, e); this.pos.y += arc * 4 * u * (1 - u); this.pos.z += bow * 4 * e * (1 - e); } }); it.end = G.time + d; }); }
  // A short way on foot: the feet really take the step
  stepTo(to, d = .36) {
    const fx_ = Math.sin(this.yawT) * (to.x - this.pos.x) + Math.cos(this.yawT) * (to.z - this.pos.z), n = fx_ >= 0 ? "step" : "stepb";
    if (this.mixer && this.hp > 0 && !this.status.freeze && this.pos.distanceTo(to) > .1) this.play(n, { fade: .08, rate: assets.clips[n].duration / d }).then(over => over && this.idle(.12)).catch(() => {});
    return this.move(to, d);
  }
  async dash(to, { speed = 13, trail = true } = {}) {
    this.face(to); const d = Math.max(.12, tmpV.subVectors(to, this.pos).length() / speed); sfx("dash");
    this.play("run", { loop: true, fade: .07, rate: 1.5 }); if (trail) this.streaks(d); fx.puff(v3(this.pos.x, .1, this.pos.z), 5, ["#a59c92"], .5);
    await this.move(to, d, u => u); fx.puff(v3(to.x, .08, to.z), 4, ["#a59c92"], .45); // skids to a halt
  }
  streaks(d, c = this.look.glow) { fx.item({ dur: d, step: () => { for (let i = 0; i < 2; i++) { const p = this.chest(); fx.emit({ x: p.x + rnd(-.2, .2), y: rnd(.2, 1.7), z: p.z + rnd(-.2, .2), vx: 0, vy: .01, vz: 0, life: .28, size: rnd(.08, .22), kind: 0, c, alpha: .35 }); } } }); }
  near(t, dist = 1.0) { const d = v3().subVectors(this.home, t.home).setY(0).normalize(); return t.pos.clone().setY(0).addScaledVector(d, dist * (t.scale + this.scale) / 2); }
  async goHome() { if (this.hp <= 0) return; if (this.pos.distanceTo(this.home) < .1) { this.faceHome(); return; } this.play("backflip", { fade: .15, rate: this.monk ? 1 : .86 }); const d = this.monk ? .45 : .94, bow = this.around(this.home); if (!this.monk) sfx("whoosh"); wait(d * .42).then(() => { if (this.hp > 0) this.faceHome(); }).catch(() => {}); await this.move(this.home, d, smooth, this.monk ? 0 : .25, bow); this.faceHome(); this.idle(); }
  // How far to the side a straight way has to bend so it does not lead through somebody
  around(to) { const dx = to.x - this.pos.x, dz = to.z - this.pos.z, L = Math.hypot(dx, dz); let far = 0; if (L < 1) return 0; for (const f of fighters) { if (f === this || !f.root.visible || f.gone > .5) continue; const x = f.pos.x - this.pos.x, z = f.pos.z - this.pos.z, u = (x * dx + z * dz) / (L * L); if (u < .12 || u > .88) continue; const s = (x * dz - z * dx) / L; if (Math.abs(s) < .75) far = Math.max(far, (.95 + s * Math.sign(dx || 1)) / Math.max(.3, 4 * u * (1 - u))); } return -Math.min(far, 2); }
  hit(kind = "hurt", c = "#ffffff") { this.flash = 1; this.flashC.set(c); this.pain = 1; if (this.hp <= 0) return; if (this.status.freeze) { this.jolt = .12; return; } this.play(this.status.guard && kind !== "stagger" ? "block" : kind, { fade: .04 }).then(over => over && this.idle()).catch(() => {}); }
  /* Take the body apart (1) or put it back together (0), edges burning in colour c. */
  // To another place at once; loose cloth comes along instead of being torn across the stage
  jump(p) { this.pos.copy(p); for (const c of this.chains || []) c.pts = null; }
  fade(to, d = .4, c = "#0a0810") { if (this.u) this.u.uGoneC.value.set(c); const from = this.gone; return new Promise((res, rej) => { const end = G.time + d; G.timers.push({ at: end, res: () => { this.gone = to; res(); }, rej, tick: () => { this.gone = from + (to - from) * smooth(1 - (end - G.time) / d); } }); }); }
  scatter(n = 26) { // the body was only crows
    const c = this.chest(), vs = Array.from({ length: n }, () => v3(rnd(-1, 1), rnd(-.1, 1.1), rnd(-1, .8)).normalize().multiplyScalar(rnd(3, 6.5))); sfx("crow"); fx.feathers(c, 18, 1.2);
    fx.crows(n, 1.5, (i, t, p, v, dt) => { if (!t || t <= dt) p.set(c.x + rnd(-.3, .3), rnd(.3, 1.7), c.z + rnd(-.2, .2)); v.copy(vs[i]); v.x += Math.sin(t * 5 + i) * 1.4; v.y += Math.cos(t * 6 + i * 2) * .9; p.addScaledVector(v, dt); });
  }
  update(dt) {
    if (!this.doll) return;
    if (this.once && G.time >= this.once.end) { const o = this.once; this.once = null; o.res(true); if (!this.once && !o.hold && this.cur && this.cur.loop === THREE.LoopOnce && !this.busy) this.idle(); }
    let d = this.yawT - this.yaw; d = ((d + Math.PI) % TAU + TAU) % TAU - Math.PI; this.yaw += d * (1 - Math.exp(-dt * 14)); this.root.rotation.y = this.yaw;
    // rime: ice around somebody, before it is known whether it holds
    const S = this.rime ? { ...this.status, freeze: 1 } : this.status, alive = this.hp > 0; this.doll.undo(); this.flow.undo(); this.mixer.update(S.freeze && alive ? 0 : S.sleep && alive ? dt * .35 : dt); if (this.flow.apply(S.freeze && alive ? 0 : dt)) this.spare();
    this.model.position.x = this.jolt > 0 ? Math.sin(G.time * 90) * .02 : S.fear && alive ? Math.sin(G.time * 47) * .0045 : 0; this.jolt = Math.max(0, (this.jolt || 0) - dt);
    this.doll.live(G.time, { clip: this.clip, grip: this.armed || this.monk, dt: S.freeze ? 0 : dt, shout: this.shout || 0, asleep: !alive || !!S.sleep, pain: this.pain = Math.max(0, (this.pain || 0) - dt * 1.7), gaze: S.stun || S.freeze ? null : this.gaze() }); this.trail(dt); this.model.position.y = 0; this.root.updateMatrixWorld(true); if (alive) { const y = this.pos.y, low = Math.min(this.bones.footL.matrixWorld.elements[13], this.bones.footR.matrixWorld.elements[13]) - y - .074 * this.scale; if (low < -.004) { this.model.position.y = -low; this.root.updateMatrixWorld(true); } } this.cloth(dt);
    const u = this.u, ease = (k, v) => { this[k] += (v - this[k]) * Math.min(1, dt * 5); return this[k]; };
    this.flash *= Math.exp(-dt * 9); u.uFlash.value.copy(this.flashC).multiplyScalar(this.flash * .55); u.uFrost.value = ease("frost", !alive ? 0 : S.freeze ? .92 : S.chill ? .24 : 0); u.uWet.value = ease("wet", alive && S.wet ? 1 : 0); this.taint(u, alive ? S : {}, dt); u.uStone.value = this.stone; u.uBurnt.value = ease("burnt", S.blackfire ? .8 : 0); u.uGone.value = this.gone > .001 ? .12 + this.gone * .95 : 0;
    u.uRimK.value += ((G.active === this ? .55 : .12) + (S.fury ? .5 : 0) - u.uRimK.value) * Math.min(1, dt * 5);
    if (S.guard && alive && !this.ward) this.raiseWard(); if (this.ward) { const k = this.wardK, on = S.guard && alive; k.value = clamp(k.value + dt * (on ? 2.4 : -3.6), 0, 1); this.ward.visible = k.value > .001; }
    if (alive && this.gone < .5 && dt > 0) this.aura(dt); if (dt > 0) this.charge(dt);
    for (const k in this.halos || {}) { const h = this.halos[k]; if (!h) continue; if (!alive) { this.halo(k, false); continue; } const see = this.root.visible && this.gone < .5 && !(k === "root" && this.pos.distanceTo(this.home) > .7); for (const x of h.all || [h]) if (x.m) x.m.visible = see; }
    if (this.pet) this.pet.update(dt, { see: mode === "show" ? camera.position : this.pet.busy ? null : this.gaze(), down: !alive, joy: this.won || this.pet.glad > G.time });
  }
  spare() {
    const B = this.bones; this.model.updateMatrixWorld(true); const low = B.spine.getWorldPosition(SP.low), up = B.neck.getWorldPosition(SP.up).sub(low), n = up.length(), s = this.scale; up.divideScalar(n); const side = SP.side.subVectors(B.armR.getWorldPosition(SP.a), B.armL.getWorldPosition(SP.b)).addScaledVector(up, -SP.side.dot(up)).normalize(), front = SP.front.crossVectors(side, up);
    for (const q of ["L", "R"]) {
      const p = B["fing" + q].getWorldPosition(SP.p), d = SP.b.subVectors(p, low), z = d.dot(up); if (z < -.08 * s || z > n) continue; const x = d.dot(side) / (.20 * s), y = d.dot(front) / (.158 * s), r = Math.hypot(x, y); if (r >= 1) continue;
      const k = smooth(clamp((z / s + .08) / .08, 0, 1)) * smooth(clamp((n - z) / (.08 * s), 0, 1)), Y = y + (y > -.35 ? .55 : -.35) * (1 - r), g = 1 / Math.max(1e-3, Math.hypot(x, Y)), arm = B["arm" + q], o = arm.getWorldPosition(SP.a); d.subVectors(p, o).normalize(); p.addScaledVector(side, (x * g - x) * .20 * s * k).addScaledVector(front, (Y * g - y) * .158 * s * k).sub(o).normalize();
      tmpQ.setFromUnitVectors(d, p); arm.parent.getWorldQuaternion(tmpQ2); arm.quaternion.premultiply(tmpQ2).premultiply(tmpQ).premultiply(tmpQ2.invert());
    }
  }
  edgeColour() { return NATURE[this.stance] || this.look.glow; }
  // Base and tip of blade i in the world
  edge(i, b, t) { const e = this.doll.edges[i]; b.copy(e.ends[0]).applyMatrix4(e.bone.matrixWorld); t.copy(e.ends[1]).applyMatrix4(e.bone.matrixWorld); }
  // Leaves a trail behind the weapon for d seconds
  swing(d, c = null, gain = 1.1) { if (!this.doll) return; const end = G.time + d; this.doll.edges.forEach((_, i) => fx.blade((b, t) => { if (G.time > end || !this.doll) return false; this.edge(i, b, t); }, c || this.edgeColour(), { gain, d: d + .3, life: .17 })); this.hot = 1; }
  // The blade carries the nature its owner used last
  charge(dt) {
    const on = mode === "fight" && this.armed && this.hp > 0 && this.root.visible && this.gone < .3; if (!this.sheen && on) this.sheen = this.doll.edges.map((_, i) => this.sleeve(i)); this.hot = Math.max(0, (this.hot || 0) - dt * 2.2);
    this.lit = (this.lit || 0) + ((on ? (NATURE[this.stance] ? 1 : .42) : 0) - (this.lit || 0)) * Math.min(1, dt * 7); if (!on || !NATURE[this.stance]) return;
    const r = Math.random(), b = tmpV, t = tmpV2, S = this.stance; if (r > dt * (S === "storm" ? 9 : 26)) return; this.edge(Math.random() * this.doll.edges.length | 0, b, t); const p = b.clone().lerp(t, rnd(.1, 1)), c = NATURE[S];
    if (S === "fire") fx.fire(p, 1, { r: .03, s: .16, up: .9, life: .38 }); else if (S === "storm") fx.bolt(p, p.clone().add(v3(rnd(-.16, .16), rnd(-.16, .16), rnd(-.1, .1))), { c, w: .012, d: .09, amp: .05, branches: 0, seg: 3 });
    else if (S === "water") fx.emit({ x: p.x, y: p.y, z: p.z, grav: 6, life: .5, size: .045, size1: .03, c, gain: 1.4, floor: true }); else if (S === "wind") fx.emit({ kind: 1, x: p.x, y: p.y, z: p.z, vx: rnd(-.8, .8), vy: rnd(.4, 1.1), vz: rnd(-.3, .3), life: .35, size: .07, c, gain: 1.1, alpha: .6 }); else fx.emit({ x: p.x, y: p.y, z: p.z, vy: rnd(-.4, .2), grav: 1.5, life: .6, size: .05, c, gain: 1.2 });
  }
  sleeve(i) {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, uniforms: { uC: { value: new THREE.Color() }, uK: { value: 0 }, uT: World.state.uT }, vertexShader: "varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }",
      fragmentShader: "varying vec2 vUv; uniform vec3 uC; uniform float uK, uT; void main(){ float y = abs(vUv.y * 2. - 1.), x = vUv.x; float w = smoothstep(0., .10, x) * smoothstep(1., .93, x), run = .8 + .2 * sin(x * 22. - uT * 9.); float k = exp(-y * y * 9.) * (1. - y) * w * run; gl_FragColor = vec4(uC * k * uK, 1.); }" }));
    m.frustumCulled = false; m.renderOrder = 11; const b = v3(), t = v3(), x = v3(), y = v3(), z = v3(), c = new THREE.Color();
    return fx.mesh(m, 0, () => { if (!this.doll || !this.root.parent) return false; const K = this.lit * (.55 + this.hot * 1.1 + .08 * Math.sin(G.time * 5 + i)); m.visible = K > .02 && this.root.visible; if (!m.visible) return; this.edge(i, b, t); x.subVectors(t, b); const len = x.length(); x.normalize(); m.position.copy(b).lerp(t, .5); z.subVectors(camera.position, m.position).normalize(); y.crossVectors(z, x).normalize(); z.crossVectors(x, y); m.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(x, y, z)); m.scale.set(len * 1.06, .26 + this.hot * .12, 1); m.material.uniforms.uC.value.lerp(c.set(this.edgeColour()), .12); m.material.uniforms.uK.value = K; });
  }
  // A colour on skin and cloth; with several conditions they take turns
  taint(u, S, dt) { const L = TAINT.filter(t => S[t[0]]), t = L.length ? L[Math.floor(G.time / 1.5) % L.length] : null; if (t) u.uTaint.value.lerp(tmpC.set(t[1]), Math.min(1, dt * 5)); u.uTaintK.value += ((t ? t[2] * (.86 + .14 * Math.sin(G.time * 3.1)) : 0) - u.uTaintK.value) * Math.min(1, dt * 5); }
  // What each condition looks like while it lasts
  aura(dt) {
    const S = this.status, on = r => Math.random() < dt * r, at = (...n) => this.bone(pick(n)), limbs = ["chest", "spine", "foreL", "foreR", "shinL", "shinR", "head"];
    if (S.burn && on(20)) { const p = at(...limbs); fx.fire(p, 1, { r: .12, s: .42, up: 1.3, life: .5 }); if (Math.random() < .3) fx.emit({ x: p.x, y: p.y, z: p.z, vy: rnd(1, 2.2), vx: rnd(-.4, .4), life: .7, size: .05, c: "#ffb35a", gain: 2 }); }
    if (S.blackfire && on(46)) fx.blackfire(at(...limbs, "thighL", "thighR"), 1, .14, .85);
    if (S.poison && on(17)) { const p = at("chest", "spine", "head", "foreL"); fx.emit({ x: p.x + rnd(-.2, .2), y: p.y, z: p.z + rnd(-.1, .2), vy: rnd(.3, .8), life: rnd(.7, 1.2), size: rnd(.05, .12), size1: .09, c: pick(["#8fe03a", "#5a9a1f"]), gain: 1.3 }); if (on(20)) fx.emit({ kind: 2, x: p.x, y: p.y, z: p.z, vy: .25, life: 1.2, size: .2, size1: .6, alpha: .22, gain: 1, c: "#6d8f2a" }); }
    if (S.bleed && on(11)) { const p = at("foreL", "foreR", "spine", "shinL"); fx.emit({ x: p.x, y: p.y, z: p.z + .08, vy: -.2, grav: 7, solid: true, life: .7, size: .075, size1: .05, c: "#a00f16", gain: 1, floor: true }); }
    if (S.stun && on(14)) { const p = this.head(), a = G.time * 6 + (Math.random() < .5 ? Math.PI : 0); fx.emit({ x: p.x + Math.cos(a) * .26, y: p.y + .20, z: p.z + Math.sin(a) * .26, life: .35, size: .14, c: "#ffe9a8", gain: 2.2 }); }
    if (S.freeze && on(10)) { const p = at(...limbs); fx.emit({ kind: 2, x: p.x, y: p.y - .1, z: p.z + .15, vy: -.25, life: 1.2, size: .2, size1: .7, alpha: .25, gain: 1, c: "#dff4ff" }); }
    if (S.chill && !S.freeze && on(11)) { const p = at("shinL", "shinR", "head"); fx.emit({ kind: 2, x: p.x, y: p.y, z: p.z + .1, vy: .1, life: 1.1, size: .15, size1: .5, alpha: .2, gain: 1, c: "#dff4ff" }); }
    if (S.sleep && on(5)) { const p = this.head(); fx.emit({ x: p.x + rnd(-.3, .3), y: p.y + rnd(0, .2), z: p.z + rnd(-.1, .3), vy: rnd(.15, .4), vx: .12, life: 1.6, size: rnd(.06, .13), c: "#7fb8ff", gain: 1.8 }); }
    if (S.fear && on(13)) { const a = rnd(0, TAU); fx.emit({ kind: 2, x: this.pos.x + Math.cos(a) * .5, y: rnd(0, 1.6), z: this.pos.z + Math.sin(a) * .4, vy: rnd(.3, .8), life: rnd(.8, 1.3), size: .22, size1: .75, alpha: .5, gain: 1, c: pick(["#1c0508", "#0d0608", "#3a080c"]) }); }
    if (S.confuse && on(16)) { const p = this.head(), a = G.time * 4 + rnd(0, .5); fx.emit({ x: p.x + Math.cos(a) * .34, y: p.y + .05 + Math.sin(G.time * 2) * .1, z: p.z + Math.sin(a) * .34, life: .5, size: .07, c: pick(["#ff7ad0", "#b07aff"]), gain: 2 }); }
    if (S.blind && on(20)) { const p = this.head(); fx.emit({ kind: 2, x: p.x + rnd(-.13, .13), y: p.y - .08 + rnd(-.03, .03), z: p.z + rnd(-.06, .16), life: .5, size: .13, size1: .2, alpha: .6, gain: 1, c: "#08070b" }); }
    if (S.weak && on(6)) { const p = at("chest", "spine", "armL", "armR"); fx.emit({ x: p.x + rnd(-.25, .25), y: p.y, z: p.z + rnd(-.1, .2), vy: rnd(-1, -.5), life: .8, size: .08, c: "#a86ad8", gain: 1.4 }); }
    if (S.wet && on(10)) { const p = at("foreL", "foreR", "chest", "head"); fx.emit({ x: p.x + rnd(-.1, .1), y: p.y, z: p.z + .08, grav: 8, life: .5, size: .05, size1: .03, c: "#8fd8ff", gain: 1.2, floor: true }); }
    if (S.regen && on(7)) { const a = rnd(0, TAU); fx.emit({ x: this.pos.x + Math.cos(a) * .45, y: rnd(0, .5), z: this.pos.z + Math.sin(a) * .4, vy: rnd(.5, 1), life: 1.1, size: .09, c: "#9ff0b8", gain: 1.6 }); }
    if (S.haste && (this.auraT -= dt) <= 0) { this.auraT = rnd(.12, .4); const p = at("shinL", "shinR", "footL", "footR"); fx.bolt(p, p.clone().add(v3(rnd(-.35, .35), rnd(-.2, .4), rnd(-.3, .3))), { c: "#9fc4ff", w: .012, d: .1, amp: .09, branches: 0, seg: 3 }); }
    if (S.fury && on(22)) { const a = rnd(0, TAU); fx.emit({ x: this.pos.x + Math.cos(a) * .4, y: rnd(0, 1.1), z: this.pos.z + Math.sin(a) * .35, vy: rnd(1.5, 3), life: rnd(.25, .5), size: rnd(.07, .17), c: pick(["#ff5a2a", "#ffb04a"]), c1: "#c01000", gain: 1.2, alpha: .7 }); }
    if (S.steady && on(5)) { const a = rnd(0, TAU); fx.emit({ x: this.pos.x + Math.cos(a) * .6, y: .06, z: this.pos.z + Math.sin(a) * .6, vy: .2, life: .8, size: .08, c: "#ffe7a8", gain: 1.5 }); }
    if (S.smoke && on(12)) { const p = this.chest(); fx.emit({ kind: 2, x: p.x + rnd(-.5, .5), y: rnd(.1, 1.7), z: p.z + rnd(-.4, .4), vy: rnd(.1, .4), life: 1.3, size: .5, size1: 1.1, alpha: .4, gain: 1, c: "#a9aeb8" }); }
    if (S.charging && (this.auraT -= dt) <= 0) { this.auraT = .09; const p = this.staffTip(), q = p.clone().add(v3(rnd(-.7, .7), rnd(-.9, .9), rnd(-.5, .5))); fx.bolt(p, q, { c: "#a9c4ff", w: .025, d: .12, amp: .15, branches: 0, seg: 3 }); }
    if (S.wound && on(9)) { const p = at("chest", "spine", "foreL", "armR"); fx.emit({ kind: 1, x: p.x + rnd(-.1, .1), y: p.y, z: p.z + .12, vx: rnd(-.3, .3), vy: rnd(.3, .7), life: .5, size: .12, c: "#ff3b4a", gain: 1.5 }); fx.emit({ x: p.x, y: p.y, z: p.z + .1, grav: 6, solid: true, life: .75, size: .07, size1: .045, c: "#b3141d", gain: 1, floor: true }); }
    if (S.wither && on(22)) { const p = at(...limbs); fx.emit({ kind: 4, x: p.x + rnd(-.15, .15), y: p.y, z: p.z + rnd(-.05, .15), vx: rnd(-.25, .25), vy: rnd(-.5, .1), grav: .5, life: rnd(.8, 1.4), size: rnd(.05, .11), size1: .02, spin: 4, c: pick(["#8f7fa6", "#6b5a86", "#b3a3c9"]), gain: 1 }); if (on(20)) fx.emit({ kind: 2, x: p.x, y: p.y, z: p.z, vy: -.2, life: 1.1, size: .2, size1: .55, alpha: .25, gain: 1, c: "#3a2f48" }); }
    if (S.static && (this.zapT = (this.zapT || 0) - dt) <= 0) { this.zapT = rnd(.10, .34); const p = at("chest", "foreL", "foreR", "head", "spine", "shinR"), q = p.clone().add(v3(rnd(-.4, .4), rnd(-.35, .35), rnd(-.1, .35))); fx.bolt(p, q, { c: "#ffe27a", w: .024, d: .13, amp: .12, branches: 1, seg: 4 }); }
    if (S.keen && on(10)) { const p = this.armed && this.doll.edges.length ? (this.edge(0, tmpV, tmpV2), tmpV.clone().lerp(tmpV2, rnd(.3, 1))) : this.head(); fx.flare(p, "#ffe9b0", rnd(.26, .46), .24); }
    if (S.evasion && on(17)) { const a = rnd(0, TAU), k = rnd(.45, .75); fx.emit({ kind: 3, x: this.pos.x + Math.cos(a) * k, y: rnd(.05, .5), z: this.pos.z + Math.sin(a) * k, vy: rnd(.5, 1.4), swirl: 4.5, cx: this.pos.x, cz: this.pos.z, life: rnd(.9, 1.4), size: rnd(.06, .11), size1: .06, spin: rnd(4, 9), gain: 1, c: pick(["#7fb04a", "#a8c95a", "#d9a441"]) }); }
    if (this.member && !fx.low && on(3.2)) { const a = rnd(0, TAU), k = rnd(.25, .5); fx.emit({ x: this.pos.x + Math.cos(a) * k, y: .04, z: this.pos.z + Math.sin(a) * k, vy: rnd(.2, .55), life: rnd(.8, 1.4), size: rnd(.03, .06), c: pick(["#ffd76a", "#fff0b8"]), gain: 1.8 }); }
    if (S.candle && on(9)) { const p = this.head(); fx.fire(v3(p.x, p.y + .40, p.z), 1, { r: .012, s: .26, up: .5, life: .4, c: ["#ffb35a", "#ffd48a"] }); }
    if (S.echo && on(7)) { const a = G.time * 2.6 + (Math.random() < .5 ? Math.PI : 0); fx.emit({ x: this.pos.x + Math.cos(a) * .62, y: 1.05 + .5 * Math.sin(G.time * 1.3 + a), z: this.pos.z + Math.sin(a) * .5, life: .8, size: .10, c: pick(["#ffe7a8", "#bfe0ff"]), gain: 1.8 }); }
    if (S.poised && on(3)) fx.ring(v3(this.pos.x, .05, this.pos.z), "#dfe9f5", 1.1, 1.1, { flat: true, w: .03, gain: 1 });
    if (S.kindled && on(26)) { for (const n of ["handL", "handR"]) fx.fire(this.bone(n), 1, { r: .04, s: .24, up: 1.1, life: .34 }); }
    this.halo("root", S.root, () => this.brambles()); this.halo("flow", S.flow, () => this.stream()); this.halo("thorns", S.thorns, () => this.stones()); if (S.warlord && !this.giant && mode === "fight") this.summon("warlord").catch(() => {}); else if (this.giant && !S.warlord && !this.giant.held) { this.giant.leave(.8); this.giant = null; if (!G.active?.busy) wide(); }
    this.halo("expose", S.expose, () => this.mark("#ff4a3a", 3)); this.halo("seal", S.seal, () => this.glyph()); this.halo("tag", S.tag && this.model, () => sealed(this, fx, G)); this.halo("dream", S.dream && mode === "fight", () => dreaming(this, ctx)); this.halo("mirror", S.mirror, () => this.pane()); this.halo("veil", S.veil, () => this.circle());
  }
  // The giant that stands around its owner for as long as the condition lasts
  async summon(kind, { scale = 3.7, rise = .9, held = false } = {}) {
    const hold = this.giant = { held: true, leave() { this.gone = true; }, dispose() {}, play: async () => {}, root: { rotation: {} } }, ep = G.epoch, g = await Spirit.make(kind, { scene, fx, assets, clone: cloneSkinned }); if (ep !== G.epoch || this.giant !== hold) { g.dispose(); return null; }
    this.giant = g; g.held = held; g.owner = this; g.size = g.sizeT = scale; g.root.rotation.y = this.yaw; giants.push(g); const c = v3(), off = v3(), lag = v3();
    g.follow = dt => {
      g.size += (g.sizeT - g.size) * Math.min(1, dt * 4); let t = this.yaw - g.root.rotation.y; t = ((t + Math.PI) % TAU + TAU) % TAU - Math.PI; g.root.rotation.y += t * (g.set ? Math.min(1, dt * 12) : 1); g.root.scale.setScalar(g.size);
      // where its spine stands above its own root, so its breast can be laid around the owner's
      g.bone("spine", off).sub(g.pos).setY(0); if (g.set) lag.lerp(off, 1 - Math.exp(-dt * 5)); else lag.copy(off); g.set = true;
      this.bone("spine", c); g.pos.set(c.x - lag.x, this.pos.y + .10 - g.K.hem * g.size + .05 * Math.sin(G.time * 1.7), c.z - lag.z); g.who.set(c.x, this.pos.y + 1.72 * this.scale, c.z, 1);
      const busy = G.active === this && this.busy && !g.held && !g.striking, thin = this.gone > .4 ? 1 : busy ? .62 : 0; g.thin += (thin - g.thin) * Math.min(1, dt * 9); if (this.hp <= 0 && this.giant === g) { g.leave(.7); this.giant = null; }
    };
    g.follow(0); if (rise) g.rise(rise); return g;
  }
  // Thorny shoots around the legs
  brambles() {
    const g = new THREE.Group(), mat = propMat, n = 4; for (let i = 0; i < n; i++) g.add(bramble(i, .30 + .05 * (i % 2), .46 + i * .13, .62 + i * .17, .020 + .004 * (i % 2), i * 1.63)); return Object.assign(fx.mesh(g, 0, (it, dt) => { if (it.bye) { if ((it.bye -= dt * 2.2) <= 0) return false; } else g.position.set(this.pos.x, 0, this.pos.z); const k = easeOut(clamp(it.t * 2.2, 0, 1)) * smooth(it.bye || 1); for (const m of g.children) m.geometry.setDrawRange(0, Math.floor(m.userData.count * k / 3) * 3); }), { soft: true });
  }
  // Two ribbons of water that never stop turning
  stream() {
    const g = new THREE.Group(), mk = (i, c, w) => { const N = 34, P = Array.from({ length: N }, () => v3()); return fx.cord(t => { for (let k = 0; k < N; k++) { const a = G.time * (2.3 + i * .5) * (i ? -1 : 1) - k * .085 * (i ? -1 : 1), y = (i ? 1.22 : .62) + .16 * Math.sin(G.time * 1.6 + k * .10 + i * 2), r = .60 + .05 * Math.sin(k * .3 + G.time * 3); P[k].set(this.pos.x + Math.cos(a) * r, this.pos.y + y, this.pos.z + Math.sin(a) * r); } return P; }, 1e5, { c, w, add: true, gain: 1.2 }); }; const L = [mk(0, "#5cc3ee", .055), mk(1, "#8fe0ff", .045), mk(0, "#e9fbff", .014), mk(1, "#ffffff", .012)];
    return { all: L, set dead(v) { for (const x of L) x.dead = v; } };
  }
  // Splinters of stone that circle the body and strike back
  stones() {
    const g = new THREE.Group(), n = 6; for (let i = 0; i < n; i++) { const m = new THREE.Mesh(assets.props.StoneFang, propMat); m.userData.shared = true; m.castShadow = true; m.scale.setScalar(.115 + .03 * (i % 3)); g.add(m); }
    const face = v3(), way = v3(), at = v3();
    return Object.assign(fx.mesh(g, 0, (it, dt) => { if (it.bye && (it.bye -= dt * 2) <= 0) return false; const k = easeOut(clamp(it.t * 1.6, 0, 1)), b = it.bye || 1; if (!it.bye) this.bone("head", face); way.subVectors(face, camera.position); const L = way.length(); way.divideScalar(L);
      g.children.forEach((m, i) => { const a = G.time * .9 + i * TAU / n, y = (.40 + (i % 3) * .27 + .05 * Math.sin(G.time * 2 + i)) * b * b; m.position.set(this.pos.x + Math.cos(a) * .76 * k, this.pos.y + y * k, this.pos.z + Math.sin(a) * .76 * k); m.rotation.set(Math.sin(a) * 1.35, G.time * .7 + i, -Math.cos(a) * 1.35);
        const s = at.subVectors(m.position, camera.position).dot(way), off = at.addScaledVector(way, -s).length(), clear = s < L && s > 0 ? smooth(clamp((off - .16) / .26, 0, 1)) : 1; m.scale.setScalar(Math.max(.001, (.115 + .03 * (i % 3)) * clear * smooth(b))); }); }), { soft: true }); // never across the face
  }
  halo(k, on, make) { this.halos ||= {}; if (on && !this.halos[k]) this.halos[k] = make(); else if (!on && this.halos[k]) { const h = this.halos[k]; if (h.soft && h.m.visible) h.bye = 1; else h.dead = true; this.halos[k] = null; } }
  mark(c, n) { const g = new THREE.Group(), mat = fx.basic(c, { gain: 1.3 }); for (let i = 0; i < n; i++) { const m = new THREE.Mesh(new THREE.RingGeometry(.52, .57, 24, 1, i * TAU / n, TAU / n * .62), mat); g.add(m); } g.rotation.x = -Math.PI / 2; return fx.mesh(g, 0, () => { g.position.set(this.pos.x, .04, this.pos.z); g.rotation.z = G.time * .8; mat.opacity = .5 + .3 * Math.sin(G.time * 5); }); }
  glyph() { const m = new THREE.Mesh(new THREE.PlaneGeometry(.62, .62), new THREE.MeshBasicMaterial({ map: fx.sigil_, color: "#050308", transparent: true, depthWrite: false, side: THREE.DoubleSide })), e = m.clone(); e.material = fx.basic("#8a3ad0", { gain: 1.1, mat: { map: fx.sigil_ } }); e.scale.setScalar(1.06); const g = new THREE.Group(); g.add(e, m); g.renderOrder = 9; return fx.mesh(g, 0, (it, dt) => { const p = this.bone("chest"), f = tmpV2.set(Math.sin(this.yaw), 0, Math.cos(this.yaw)); g.position.copy(p).addScaledVector(f, .24); g.position.y += .06; g.lookAt(p.addScaledVector(f, 3).setY(g.position.y)); g.children.forEach(x => { x.rotation.z += dt * .7; x.material.opacity = .85 * easeOut(it.t * 3); }); }); }
  // The mirror that waits above its owner until somebody attacks
  mirrorSeat(g) { const f = this.dir; g.position.set(this.pos.x - f * .16, this.pos.y + (2.24 + .035 * Math.sin(G.time * 1.6)) * this.scale, this.pos.z - .16); g.rotation.set(0, f * .52 + .10 * Math.sin(G.time * .9), .03 * Math.sin(G.time * 1.2)); }
  pane() { const g = ctx.mirror({ size: .30 }), pop = this.seated ? 0 : 1; this.seated = false; return fx.mesh(g, 0, it => { this.mirrorSeat(g); g.scale.setScalar(pop ? easeOut(clamp(it.t * 2.6, .01, 1)) : 1); const blink = Math.abs(((it.t + 1.3) % 3.4) - 1.7) < .09 && it.t > 1 ? .08 : 1; g.userData.eye(pop ? Math.min(blink, it.t * 2.2) : blink, 1); g.visible = this.hp > 0 && mode === "fight"; }); }
  // Somebody struck it: the glass stands between the two, takes the blow, bursts and throws everything back
  answer(a) {
    const g = ctx.mirror({ size: .66, live: true }), dir = v3(a.pos.x - this.pos.x, 0, a.pos.z - this.pos.z), L = dir.length(); dir.normalize(); const at = v3(this.pos.x, 1.22 * this.scale, this.pos.z).addScaledVector(dir, clamp(L * .42, .45, .95)); g.position.copy(at); g.rotation.y = Math.atan2(dir.x, dir.z); this.seated = false;
    fx.mesh(g, .50, it => { const t = it.t; g.scale.setScalar(easeOut(clamp(t * 14, .2, 1))); g.position.copy(at).addScaledVector(dir, t < .1 ? -t * 1.2 : 0); g.userData.eye(1, 1, clamp((t - .06) * 7, 0, 1)); }, () => {
      sfx("ice"); fx.flare(at, "#ffe4dc", 1.5, .3); fx.ring(at, "#ff5a4a", 1.9, .4, { w: .07 }); for (let i = 0; i < 44; i++) { const q = rnd(0, TAU), r = Math.sqrt(Math.random()) * .6, s = rnd(3.5, 9); fx.emit({ kind: 4, x: at.x - dir.z * Math.cos(q) * r, y: at.y + Math.sin(q) * r, z: at.z + dir.x * Math.cos(q) * r, vx: dir.x * s + rnd(-1, 1), vy: Math.sin(q) * r * 3 + rnd(-.5, 1.6), vz: dir.z * s + rnd(-1.4, 1.4), life: rnd(.5, 1), size: rnd(.08, .24), grav: 9, spin: 12, gain: 1.3, c: pick(["#dfe9ff", "#f6fbff", "#ff8a7a", "#c98a3c"]) }); }
      for (const o of [0, .12, -.12]) fx.bolt(at.clone().add(v3(0, o, 0)), a.chest(), { c: o ? "#ffd6cc" : "#ff4a3a", w: o ? .02 : .06, d: .32, amp: .10 }); });
  }
  circle() { return fx.crows(7, 0, (i, t, p, v) => { const a = t * (1.6 + i * .09) + i * TAU / 7, r = .8 + .16 * Math.sin(t * 1.3 + i); p.set(this.pos.x + Math.cos(a) * r, .5 + (i % 4) * .38 + Math.sin(t * 2 + i) * .12, this.pos.z + Math.sin(a) * r); v.set(-Math.sin(a), .1, Math.cos(a)); }, { size: .20 }); }
  raiseWard() {
    const m = this.ward = new THREE.Mesh(new THREE.IcosahedronGeometry(1.12 * this.scale, 3), new THREE.ShaderMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, uniforms: { uC: { value: col(this.look.glow).clone() }, uT: World.state.uT, uHit: this.wardHit = { value: 0 }, uK: this.wardK = { value: 0 }, uAt: this.wardAt = { value: v3(0, 0, 1) } },
      vertexShader: "varying vec3 vN, vV, vP; void main(){ vP = position; vec4 mv = modelViewMatrix * vec4(position,1.); vN = normalize(normalMatrix * normal); vV = normalize(-mv.xyz); gl_Position = projectionMatrix * mv; }",
      fragmentShader: `uniform vec3 uC, uAt; uniform float uT, uHit, uK; varying vec3 vN, vV, vP; float hex(vec2 p){ p.x *= 1.1547; p.y += mod(floor(p.x), 2.) * .5; p = abs(mod(p, 1.) - .5); return abs(max(p.x * 1.5 + p.y, p.y * 2.) - 1.); }
        void main(){ float f = pow(max(0., 1. - abs(dot(vN, vV))), 2.6); float h = 1. - smoothstep(.02, .10, hex(vec2(atan(vP.x, vP.z) * 3.2, vP.y * 4.2))); float s = .5 + .5 * sin(vP.y * 5. - uT * 5.); float y = normalize(vP).y * .5 + .5, top = uK * 1.12, seam = exp(-pow((y - top) * 13., 2.)) * (1. - smoothstep(.9, 1., uK)); float away = acos(clamp(dot(normalize(vP), uAt), -1., 1.)), t = -log(max(uHit, .0004) / 1.6) / 5., wave = exp(-pow((away - t * 5.5) * 4.5, 2.)) * smoothstep(.02, .5, uHit) + exp(-away * 5.) * uHit; gl_FragColor = vec4(uC * (.9 + wave * 1.8 + seam * 1.6), (f * .42 + h * (.02 + .05 * s + wave * .75) + wave * .16 + seam * (.25 + h * .6)) * (1. - smoothstep(top - .02, top + .03, y))); }` }));
    m.position.y = .95 * this.scale; m.renderOrder = 8; this.root.add(m);
  }
  // Verlet cloth for the scarf or cape and the sash ends
  cloth(dt) {
    if (dt > 0) dt = Math.min(dt, 1 / 30);
    for (const ch of this.chains) {
      const b0 = this.bones[ch.n + 1]; if (!b0 || !this.rest[ch.n + 1]) continue;
      const len = (ch.n === "tailA" ? .138 : .12) * this.scale, back = tmpV2.set(-Math.sin(this.yaw), 0, -Math.cos(this.yaw)).clone();
      const root = b0.getWorldPosition(v3());
      if (!ch.pts || ch.pts[0].p.distanceToSquared(root) > 2.2) ch.pts = Array.from({ length: ch.k + 1 }, (_, i) => { const p = root.clone().add(v3(0, -i * len, 0)).addScaledVector(back, i * .02); return { p, q: p.clone() }; });
      const P = ch.pts; P[0].p.copy(root); P[0].q.copy(root);
      if (dt > 0) {
        const cape = ch.n === "tailA", w = Math.sin(G.time * 1.7 + this.home.x) * .5 + Math.sin(G.time * 4.1 + this.home.z * 3) * .3;
        const sh = this.bones.armR.getWorldPosition(v3()).sub(this.bones.armL.getWorldPosition(v3())), behind = v3(-sh.z, 0, sh.x).normalize(); if (behind.dot(back) < 0) behind.negate(); // where the back points, however the chest twists
        const drag = Math.pow(cape ? .88 : .92, dt * 60), most = len * 9 * dt; // cloth has air to push through and cannot whip about
        for (let i = 1; i <= ch.k; i++) { const o = P[i], g = drag * Math.min(1, most / (o.p.distanceTo(o.q) || 1e-6)), vx = (o.p.x - o.q.x) * g, vy = (o.p.y - o.q.y) * g, vz = (o.p.z - o.q.z) * g; o.q.copy(o.p); const k = dt * dt; o.p.x += vx + (back.x * (cape ? 5 : 1.6) + 1.2 + w * 2.2) * k; o.p.y += vy - (cape ? 8.5 : 12) * k; o.p.z += vz + (back.z * (cape ? 5 : 1.6) - .6 + w * 1.4) * k; }
        const hip = this.bones.hips.getWorldPosition(v3()), chest = this.bones.neck.getWorldPosition(v3()), ax = chest.clone().sub(hip), L2 = ax.lengthSq();
        for (let it = 0; it < 5; it++) for (let i = 1; i <= ch.k; i++) {
          const a = P[i - 1].p, c = P[i].p, dl = v3().subVectors(c, a), l = dl.length() || 1e-4, k = (l - len) / l;
          if (i === 1) c.addScaledVector(dl, -k); else { a.addScaledVector(dl, k * .5); c.addScaledVector(dl, -k * .5); }
          const t = clamp(v3().subVectors(c, hip).dot(ax) / L2, -.7, 1), n = v3().copy(hip).addScaledVector(ax, t), off = v3().subVectors(c, n), r = (t < 0 ? .20 : .165) * this.scale, dd = off.length(); // stay outside the body
          if (dd < r) c.copy(n).addScaledVector(off.lengthSq() > 1e-6 ? off.normalize() : back, r);
          if (cape) { const e = v3().subVectors(c, root), h = e.dot(behind), lift = c.y - a.y - len * .30; if (h < .02 * i) c.addScaledVector(behind, .02 * i - h); if (lift > 0) c.y -= lift; } // never over the shoulder, never folded up
          if (c.y < .03) c.y = .03;
        }
      }
      b0.parent.getWorldQuaternion(tmpQ);
      for (let i = 1; i <= ch.k; i++) { const b = this.bones[ch.n + i], w = tmpQ2.copy(tmpQ).multiply(this.rest[ch.n + i]), cur = tmpV.set(0, 1, 0).applyQuaternion(w), want = v3().subVectors(P[i].p, P[i - 1].p).normalize(), nw = new THREE.Quaternion().setFromUnitVectors(cur, want).multiply(w); b.quaternion.copy(tmpQ.clone().invert().multiply(nw)); tmpQ.copy(nw); }
    }
    this.root.updateMatrixWorld(true);
  }
  // A translucent double, for Mirage Rush
  ghost(c, mat = null) {
    mat ||= new THREE.MeshBasicMaterial({ color: col(c).clone().multiplyScalar(.8), transparent: true, opacity: .55, blending: THREE.AdditiveBlending, depthWrite: false });
    const m = cloneSkinned(this.model); m.traverse(o => { if (o.isSkinnedMesh) { o.material = mat; o.customDepthMaterial = undefined; o.castShadow = false; o.userData.shared = true; o.frustumCulled = false; if (o.name.startsWith("hair") || o.name.startsWith("worn")) o.visible = false; } });
    const g = new THREE.Group(); g.add(m); scene.add(g); const mixer = new THREE.AnimationMixer(m);
    return { g, mat, mixer, play: (n, loop, rate = 1) => { if (this.monk && STAFF[n]) n = STAFF[n]; mixer.stopAllAction(); const a = mixer.clipAction(assets.clips[n]); a.setLoop(loop ? THREE.LoopRepeat : THREE.LoopOnce); a.clampWhenFinished = true; a.timeScale = rate; a.play(); mixer.update(0); } };
  }
  dispose() {
    for (const k in this.halos || {}) if (this.halos[k]) this.halos[k].dead = true; if (this.giant) { this.giant.leave(.3); this.giant = null; } this.left = true; this.pet?.dispose(); this.pet = null; this.root.removeFromParent(); for (const m of this.doll?.mats || []) m.dispose(); if (this.ward) { this.ward.geometry.dispose(); this.ward.material.dispose(); } this.mixer?.stopAllAction(); if (this.once) { this.once.rej(ABORT); this.once = null; } }
}
const bySide = s => fighters.find(f => f.side === s);
const foesOf = f => fighters.filter(x => x.team !== f.team);
const nearestFoe = f => foesOf(f).find(x => x.hp > 0) || foesOf(f)[0];

/* ---------- camera ---------- */
const cam = { room: 1, keep: null, pos: v3(0, 2.4, 9), look: v3(0, 1.2, 0), fov: 34, posT: v3(0, 2.4, 9), lookT: v3(0, 1.2, 0), fovT: 34, k: 3.2, follow: null };
// On narrow screens the lens widens so fighters stay in frame
const lens = fov => { const w = clamp(1.25 / camera.aspect, 1, 1.9); return 2 * Math.atan(Math.tan(fov * Math.PI / 360) * w) * 180 / Math.PI; };
// Close shots also have to fit between the panels
const closeLens = fov => { const W = wrap?.clientWidth || 1, H = wrap?.clientHeight || 1, w = clamp(Math.max(1.25 / (camera.aspect * clamp(1 - (inset.left + inset.right) / W, .3, 1)), .86 / clamp(1 - (inset.top + inset.bottom) / H, .3, 1)), 1, 2.2); return 2 * Math.atan(Math.tan(fov * Math.PI / 360) * w) * 180 / Math.PI; };
const spread = () => camera.aspect < 1 ? .56 : 1;
function wide(k = 3.2) {
  cam.follow = cam.keep = null; cam.k = k; cam.fovT = lens(34);
  const duo = fighters.length > 2, solo = mode === "show", span = solo ? .95 : (duo ? 6.7 : fighters.some(f => f.wears.pet) ? 6.0 : 5.5) * (spread() < 1 ? .43 : 1), a = camera.aspect, W = wrap?.clientWidth || 1, H = wrap?.clientHeight || 1, tv = Math.tan(cam.fovT * Math.PI / 360), seeW = clamp(1 - (inset.left + inset.right) / W, .3, 1), seeH = clamp(1 - (inset.top + inset.bottom) / H, .3, 1), dist = clamp(Math.max(span / (tv * a * seeW), (solo ? 1.16 : 2.15) / (tv * seeH)), solo ? 3.9 : duo ? 9.4 : 8.2, 23);
  const tall = !solo && fighters.some(f => f.giant && f.status.warlord);
  if (solo) { const f = fighters[0], z = cam.zoom || 0; if (!f) return; if (z < 0) { cam.posT.set(f.pos.x + .95, .78, dist * .74); cam.lookT.set(f.pos.x + .46, .60, 0); return; } // the companion comes first
    const x = f.pos.x + (cam.shift + (f.wears.pet ? .20 : 0)) * (1 - z); cam.posT.set(x + .25, 1.25 + z * .34, dist * (1 - z * .72) * (f.wears.pet && !z ? 1.07 : 1)); cam.lookT.set(x, .93 + z * .62, 0); return; }
  cam.posT.set(0, duo ? 3.05 : 2.15, dist * (tall ? 1.12 : 1)); cam.lookT.set(0, (duo ? 1.15 : 1.42) + (tall ? .42 : 0), 0);
}
function shot(pos, look, { k = 6, fov = 34, cut = false, keep = null } = {}) { cam.follow = null; cam.keep = keep; cam.posT.copy(pos); cam.lookT.copy(look); cam.fovT = fov = closeLens(fov); cam.k = k; if (cut && !REDUCED) { cam.pos.copy(pos); cam.look.copy(look); cam.fov = fov; cam.fresh = true; } }
// Low hero shot of a caster, from the front and slightly to the side
function closeup(f, { cut = true, side = 1, dist = 2.5, h = 1.05, fov = 36 } = {}) { const d = f.dir; shot(v3(f.pos.x + d * dist * .78, h, f.pos.z + dist * .74 * side), v3(f.pos.x - d * .05, 1.30 * f.scale, f.pos.z), { cut, fov, k: 2.2 }); }
// The hands forming a sign, close enough to see the fingers
function handshot(f, { side = 1 } = {}) { const x = Math.sin(f.yawT), z = Math.cos(f.yawT), p = f.pos.clone().add(v3(x * .24, 1.30 * f.scale, z * .24)); shot(p.clone().add(v3(x * 1.05 - z * .42 * side, .10, z * 1.05 + x * .42 * side)), p, { cut: true, fov: 26, k: 1.6 }); cam.posT.add(v3(x * -.22, .03, z * -.22)); }
function over(a, d, { cut = false, k = 5 } = {}) { const far = Math.abs(d.pos.x - a.pos.x); shot(v3(a.pos.x - a.dir * 1.9, 1.6, a.pos.z + 3.7), v3(a.pos.x + a.dir * far * .44, 1.08, (a.pos.z + d.pos.z) / 2), { cut, k, fov: 38, keep: [a, d] }); }
function on(d, { cut = false, k = 6, dist = 4.6, h = 1.7, fov = 36 } = {}) { shot(v3(d.pos.x - d.dir * -1 * dist * .45, h, d.pos.z + dist), v3(d.pos.x, 1.1, d.pos.z), { cut, k, fov, keep: G.active && G.active !== d && G.active.pos.distanceTo(d.pos) < 3 ? [d, G.active] : [d] }); }
// Keeps a companion and the one it runs to in one picture, and moves in as they meet
function track(p, d, { near = 2.5, h = 1.15, fov = 34 } = {}) { cam.k = 5; cam.follow = () => { if (p.gone) return; const L = Math.hypot(p.pos.x - d.pos.x, p.pos.z - d.pos.z), y = Math.max(p.pos.y, 0), x = p.pos.x * .45 + d.pos.x * .55, z = p.pos.z * .45 + d.pos.z * .55; cam.lookT.set(x, .82 + y * .32, z); cam.posT.set(x - (d.pos.x - p.pos.x) * .16, h + y * .2, z + near + Math.max(L * .85, y * 1.05)); cam.fovT = closeLens(fov); }; }
function updateCamera(dt) {
  if (cam.follow) cam.follow();
  const k = 1 - Math.exp(-dt * cam.k); cam.pos.lerp(cam.posT, k); cam.look.lerp(cam.lookT, k); cam.fov += (cam.fovT - cam.fov) * k;
  const t = G.time, s = G.shake; G.shake *= Math.exp(-dt * 7);
  camera.position.copy(cam.pos); camera.position.x += Math.sin(t * .35) * .16 + rnd(-s, s); camera.position.y += Math.sin(t * .5) * .06 + rnd(-s, s); camera.position.z += rnd(-s, s) * .5;
  if (camera.position.y < .25) camera.position.y = .25;
  if (glass.enabled) { const d = camera.position.distanceTo(cam.look), near = clamp((4.6 - d) / 2.6, 0, 1), show = mode === "show", e = 1 - Math.exp(-dt * 5); glass.focus += (d - glass.focus) * e; glass.blur += ((show ? .75 : .22 + near * .55) - glass.blur) * e; glass.reach = show ? 9 : 13 - near * 7; } // what the camera looks at is sharp, the mountains behind it are not
  camera.lookAt(cam.look); if (G.warpK > .01) camera.rotateZ(Math.sin(t * .9) * .05 * G.warpK);
  const off = Math.round((inset.bottom - inset.top) / 2 * (mode === "show" || inset.firm || !G.active?.busy ? 1 : .55)); inset.now += (off - inset.now) * k; inset.side += (Math.round((inset.right - inset.left) / 2) - inset.side) * k; // keep the fight clear of the panels
  camera.fov = widen(cam.fov, cam.room); if (wrap) { const w = wrap.clientWidth, h = wrap.clientHeight; camera.setViewOffset(w, h, inset.side, inset.now, w, h); } camera.updateProjectionMatrix(); camera.updateMatrixWorld();
  if (mode === "fight") { const n = room(); cam.room = cam.fresh ? n : cam.room + (n - cam.room) * (1 - Math.exp(-dt * (n > cam.room ? 11 : 2.4))); cam.fresh = false; camera.fov = widen(cam.fov, cam.room); camera.updateProjectionMatrix(); } else cam.room = 1;
  pinAll();
}
const widen = (fov, k) => k === 1 ? fov : 2 * Math.atan(Math.tan(fov * Math.PI / 360) * k) * 180 / Math.PI;
// How far the lens has to open so nobody loses their head in a leap. In shots of two people their feet and sides count too.
function room() {
  let n = 1; const now = camera.projectionMatrix.elements, r = cam.room;
  for (const f of fighters) {
    if (!f.doll || !f.root.visible || f.gone > .5 || f.hp <= 0) continue; const keep = cam.keep?.includes(f), h = f.bone("head", tmpV); h.y += .30 * f.scale; if (h.y > 3.1 || !keep && h.distanceTo(camera.position) < 2.2) continue;
    h.project(camera); if (h.z > 1 || !keep && Math.abs(h.x) > .9) continue; n = Math.max(n, h.y * r / .90); if (!keep) continue; n = Math.max(n, Math.abs(h.x) * r / .92);
    for (const q of ["footL", "footR"]) { const p = f.bone(q, tmpV); p.y -= .10; p.project(camera); if (p.z < 1) n = Math.max(n, -p.y * r / .90, Math.abs(p.x) * r / .94); }
  }
  return Math.min(n, 1.5);
}

/* ---------- text over the stage ---------- */
function floater(f, text, cls = "", sub = "") {
  const e = document.createElement("div"); e.className = "dmg " + cls; e.textContent = text; if (sub) { const s = document.createElement("small"); s.textContent = sub; e.append(s); }
  const n = overlay.querySelectorAll(`[data-f="${f.side}"]`).length; e.dataset.f = f.side;
  const T = { e, f, n: n % 4, dx: rnd(-2, 2), up: f.pos ? f.head().sub(f.pos) : null }; pin(T); tags.push(T);
  overlay.append(e); setTimeout(() => e.remove(), 1300);
}
const tags = []; // texts that stay with the one they are about, also when the camera cuts
function pin(T) { const p = T.up ? tmpV.copy(T.f.pos).add(T.up) : T.f.head(tmpV), e = T.e; p.y += .22; p.project(camera); const away = p.z > 1 || Math.abs(p.x) > 1.2; e.style.visibility = away ? "hidden" : ""; if (away) return; e.style.left = clamp((p.x * .5 + .5) * 100 + T.dx, 6, 94) + "%"; const roof = Math.max(8, (inset.top + (innerHeight > innerWidth ? 66 : 34)) / innerHeight * 100); const y = (-p.y * .5 + .5) * 100; T.down ??= y < roof + 14; e.style.top = (T.down ? clamp(y, roof, 60) + T.n * 7 : clamp(y - T.n * 7, roof, 88)) + "%"; } // texts stack upwards, and downwards where there is no room above
function pinAll() { for (let i = tags.length; i--;) if (tags[i].e.isConnected) pin(tags[i]); else tags.splice(i, 1); }
function title(text, c) { titleEl.textContent = text; titleEl.style.setProperty("--c", c); titleEl.classList.remove("show"); void titleEl.offsetWidth; titleEl.classList.add("show"); }
const letterbox = v => bars.classList.toggle("show", v);
function banner(text, foe) { bannerEl.textContent = text; bannerEl.className = "banner" + (foe ? " foe" : ""); void bannerEl.offsetWidth; bannerEl.classList.add("show"); }

/* ---------- applying results ---------- */
const COMBO = { Shatter: "#bfefff", Conduct: "#9fc4ff", Blast: "#b8e04a", Wildfire: "#ff9a3c", Steam: "#dfe9f2" };
const label = id => hooks.condition(id);
function afflict(f, list = []) { for (const e of list) { f.status[e.id] = Math.max(f.status[e.id] || 0, e.turns); const c = label(e.id); floater(f, c.name, "note " + (c.good ? "good" : "bad")); hooks.log(`${f.name}: ${c.name}.`, "w"); if (e.id === "freeze") { sfx("ice"); fx.burst(f.chest(), "ice", .9); } } if (list.length && !f.busy && !f.once) f.idle(); }
// How a body answers to what hit it: lightning shakes it, stone lifts it, wind carries it off,
// fire leaves it smoking, water runs down, and an illusion holds the head and not the feet.
const PUSH = { wind: [1.55, 0], earth: [1.05, .16], storm: [.55, 0], water: [1.25, 0], fire: [1, 0], illusion: [0, 0] };
function react(d, el, amount) {
  if ((d.reacted || -9) > G.time - .45) return; d.reacted = G.time; const n = fx.low ? .5 : 1, limb = () => d.bone(pick(["head", "chest", "handL", "handR", "shinL", "shinR", "hips"]), v3(0, 0, 0)), long = clamp(.4 + amount * .02, .5, 1.1);
  if (el === "storm") { d.jolt = Math.max(d.jolt || 0, .22 + amount * .008); let next = 0; fx.item({ dur: long, step: it => { if (it.t < next) return; next = it.t + .07 / n; const p = limb(); fx.bolt(p, limb(), { c: "#bcd4ff", w: .018, d: .12, amp: .12, branches: 0, seg: 4 }); } }); }
  else if (el === "fire") fx.item({ dur: long, step: () => { if (Math.random() > .5 * n) return; const p = limb(); fx.emit({ kind: 2, x: p.x, y: p.y, z: p.z + .06, vx: rnd(-.1, .1), vy: rnd(.5, 1.1), life: 1.1, size: .10, size1: .5, alpha: .3, gain: 1, c: "#2a2320" }); fx.emit({ x: p.x, y: p.y, z: p.z + .1, vx: rnd(-.3, .3), vy: rnd(.4, 1.2), life: .6, size: .05, c: "#ff9a4a", gain: 2 }); } });
  else if (el === "water") fx.item({ dur: long, step: () => { if (Math.random() > .7 * n) return; const p = limb(); fx.emit({ x: p.x, y: p.y, z: p.z + .1, vx: rnd(-.4, .4), vy: rnd(-.2, .4), grav: 8, floor: true, life: .7, size: .06, c: "#a8e2fb", gain: 1.3 }); } });
  else if (el === "wind") fx.item({ dur: .5, step: () => { if (Math.random() > .5 * n) return; const p = limb(); fx.emit({ kind: 3, x: p.x, y: p.y, z: p.z + .1, vx: -d.dir * rnd(1.5, 4), vy: rnd(0, 1), life: .8, size: .08, spin: 9, c: pick(["#cfeedd", "#8fbf6a"]), gain: 1 }); } });
  else if (el === "earth") fx.spray(ground(d).setY(.08), Math.round(14 * n), { kind: 4, solid: true, c: ["#7d6a52", "#a59078"], s0: 1, s1: 4, up: 2, size: .10, life: .9, grav: 13, floor: true, spin: 9, gain: 1 });
  else if (el === "illusion") { d.jolt = Math.max(d.jolt || 0, .16); fx.item({ dur: long, step: () => { if (Math.random() > .45 * n) return; const p = d.bone("head", v3(0, 0, 0)), q = rnd(0, TAU); fx.emit({ kind: 2, x: p.x + Math.cos(q) * .22, y: p.y + rnd(-.1, .2), z: p.z + Math.sin(q) * .22, vx: -Math.sin(q) * .4, vy: .15, vz: Math.cos(q) * .4, life: .8, size: .10, size1: .32, alpha: .5, gain: 1, c: pick(["#1a0a22", "#5a2a7c"]) }); } }); }
}
function applyHit(m, h, opt = {}) {
  if (!h || h.done) return; h.done = true;
  const a = m.a, d = bySide(h.target); if (!d) return;
  if (h.miss) {
    if (d.hp <= 0 || h.miss === "down") return h;
    if (h.miss === "veil") { d.status.veil = 0; d.scatter(30); d.gone = 1; d.fade(0, .7).catch(() => {}); floater(d, "Only crows", "note"); hooks.log(`${m.a.name} strikes a flock of crows.`, "w"); if (h.back) afflict(a, h.back); hooks.hud(); return h; }
    if (!m.missed) { m.missed = 1; floater(d, "Miss", "miss", h.miss === "blind" ? "Blind" : h.miss === "smoke" ? "Smoke" : h.miss === "dodge" ? "Dodged" : ""); if (h.miss === "dodge") { fx.puff(ground(d), 6, ["#c9c1b8"], .5); fx.spray(d.chest(), 16, { kind: 3, c: ["#7fb04a", "#a8c95a", "#d9a441"], s0: 1, s1: 4, size: .1, life: 1.1, grav: 1, spin: 8, gain: 1 }); } sfx("whoosh"); if (h.miss === "smoke") fx.puff(d.chest().setY(.5), 14); d.play("dodge", { fade: .04 }).then(over => over && d.idle()).catch(() => {}); }
    return h;
  }
  if (h.parry) { // the waiting blade was faster
    d.status.poised = 0; const c = d.chest(), way = v3(a.pos.x - d.pos.x, 0, a.pos.z - d.pos.z).normalize(); fx.arc(c.clone().addScaledVector(way, .3), way, "#ffffff", { r: 1.4, w: .3, spin: .2, d: .3, gain: 1.9 }); fx.cut(c.clone().addScaledVector(way, -.6), a.chest().addScaledVector(way, .4), "#eaf2ff", { w: .05, d: .45 }); sfx("star"); d.answer(a); a.hp = Math.max(0, a.hp - h.parry); a.flash = .9; floater(a, h.parry, "", "Cut down"); fx.burst(a.chest(), "impact", .6); floater(d, label("poised").name, "note good"); hooks.log(`${d.name} was waiting and cuts ${a.name} for ${h.parry}.`, "w");
  }
  if (h.nature) { const c = { fire: "#ff8a3c", wind: "#a8f0c8", storm: "#a9c0ff", earth: "#e0b878", water: "#7fd4f8" }[h.nature]; if (c) fx.ring(d.chest(), c, 2.2, .4, { w: .07 }); }
  if (h.moth) { // the blow turns into butterflies on its way
    a.status.dream = 0; const c = d.chest(), from = a.chest(), n = fx.low ? 14 : 30, S = Array.from({ length: n }, () => [v3(rnd(-1, 1), rnd(-.2, 1), rnd(-1, 1)), rnd(1.4, 3.4), rnd(.09, .17)]); sfx("whoosh"); sfx("bell", .5); butterflies(ctx, n, 1.7, (i, t, p, v, dt) => { const [w, s, k] = S[i]; if (t <= dt) p.copy(from).lerp(c, rnd(.55, 1)).add(v3(rnd(-.3, .3), rnd(-.5, .5), rnd(-.2, .2))); v.copy(w).multiplyScalar(s * Math.exp(-t * 1.2)); v.y += .5 + Math.sin(t * 8 + i) * .5; p.addScaledVector(v, dt); return k * Math.min(1, t * 8) * clamp((1.7 - t) * 2, 0, 1); });
    fx.spray(c, 20, { c: ["#6fd8ff", "#b07aff", "#dffcff"], s0: .5, s1: 3, size: .08, life: 1, grav: -.4, gain: 2 }); floater(d, "Only a dream", "note good"); if (h.dream) { d.hp = Math.min(d.maxHp, d.hp + h.dream); floater(d, "+" + h.dream, "heal"); sfx("heal"); } hooks.log(`${a.name}'s blow turns into butterflies${h.dream ? ` and heals ${d.name} for ${h.dream}` : ""}.`, "w"); hooks.hud(); return h;
  }
  if (d.giant && h.amount > 0) { d.giant.heat = 1.3; fx.ring(d.chest(), "#b06bff", 2.2, .35, { w: .1 }); }
  if (h.flow) { d.energy = Math.max(0, d.energy - h.flow); floater(d, `−${h.flow} energy`, "note blue", "Flow"); fx.ring(d.chest(), "#8fe0ff", 1.9, .5, { w: .22 }); fx.spray(d.chest(), 22, { kind: 0, c: ["#5cc3ee", "#e9fbff"], s0: 1, s1: 4, size: .11, life: .7, grav: 8, floor: true, gain: 1.4 }); sfx("water", .5); }
  if (h.stripped) for (const id of h.stripped) { d.status[id] = 0; floater(d, `${label(id).name} ${h.stolen ? "stolen" : "torn away"}`, "note bad"); if (h.stolen) { a.status[id] = Math.max(1, a.status[id] || 0); floater(a, label(id).name, "note good"); } fx.ring(d.chest(), "#ffffff", 2.1, .4, { w: .06 }); }
  const strong = h.edge > 0 ? "Strong" : h.edge < 0 ? "Weak" : "";
  if (h.amount > 0 || !h.effects) { d.hp = Math.max(0, d.hp - h.amount); floater(d, h.amount, h.crit ? "crit" : h.guarded ? "guarded" : h.edge > 0 ? "strong" : "", h.crit ? "Critical" : h.guarded ? (h.held ? `Blocked ${h.held}` : "Guarded") : strong); }
  if (h.saved) { fx.flare(d.chest(), "#ffb35a", 2.6, .5); fx.ring(d.chest(), "#ffb35a", 1.8, .6, { w: .08 }); sfx("bell", .7); floater(d, label("candle").name, "note good", "Still standing"); hooks.log(`${d.name} should be down, but the candle still burns.`, "w"); }
  if (h.combo) { floater(d, h.combo, "combo"); fx.ring(d.chest(), COMBO[h.combo] || "#ffffff", 2.8, .5); fx.flare(d.chest(), COMBO[h.combo] || "#ffffff", 3, .25); if (h.combo === "Shatter") { sfx("ice"); d.status.freeze = 0; fx.spray(d.chest(), 40, { kind: 4, c: ["#e6faff", "#9bd8f7"], s0: 2, s1: 8, size: .22, life: 1.1, grav: 12, spin: 9, floor: true, gain: 1.1 }); } if (h.combo === "Steam") { d.status.burn = 0; fx.puff(d.chest(), 26, ["#e8eef2", "#c9d3da"], 1.2); } if (h.combo === "Blast") { d.status.poison = 0; fx.burst(d.chest(), "fire", 1.6); fx.puff(d.chest(), 10, ["#6d8f2a", "#4a6a1a"], 1); sfx("boom", .7); } hooks.log(`${h.combo}.`, "w"); }
  if (h.woke) { d.status.sleep = 0; floater(d, "Awake", "note"); }
  if (h.shieldBreak) { d.status.guard = 0; sfx("ice"); fx.spray(d.chest(), 30, { kind: 4, solid: true, c: d.look.glow, s0: 2, s1: 6, size: .18, life: .9, grav: 10, spin: 8, gain: 1.4 }); floater(d, "Guard broken", "note"); hooks.log(`${d.name}'s guard breaks.`, "w"); }
  if (h.cracked) { d.status.guard = 0; sfx("ice"); shake(.12); fx.spray(d.chest(), 40, { kind: 4, solid: true, c: [d.look.glow, "#ffffff"], s0: 2, s1: 8, size: .20, life: 1, grav: 11, spin: 9, gain: 1.5 }); fx.ring(d.chest(), "#ffffff", 2.6, .4, { w: .08 }); floater(d, "Guard cracked", "note bad"); hooks.log(`That was too much for ${d.name}'s guard.`, "w"); }
  if (h.opening) { d.status.opening = 1; const c = d.chest(); m.open = wait(.30).then(() => { fx.flare(c, "#ffe08a", 1.5, .35); fx.ring(c, "#ffe08a", 1.5, .4, { w: .05 }); sfx("star", .5); floater(d, "Opening", "note good"); hooks.log(`${d.name} blocks and sees an opening. The next attack hits harder.`, "w"); hooks.hud(); }); }
  if (h.amount > 0) { if (h.guarded) { sfx("block"); if (d.wardHit) { const way = v3(a.pos.x - d.pos.x, 0, a.pos.z - d.pos.z).normalize(), p = v3(d.pos.x, d.pos.y + 1.05 * d.scale, d.pos.z).addScaledVector(way, 1.05 * d.scale); d.wardHit.value = 1.6; d.wardK.value = 1; d.wardAt.value.copy(way).setY(.12).normalize().applyAxisAngle(v3(0, 1, 0), -d.yaw); fx.flare(p, d.look.glow, 1.3, .22); fx.spray(p, 16, { kind: 1, c: [d.look.glow, "#ffffff"], s0: 2, s1: 7, size: .08, life: .4, grav: 5, gain: 2 }); for (const n of ["footL", "footR"]) { const f = d.bone(n); fx.puff(v3(f.x, .06, f.z), 3, ["#a59c92"], .4); } } } else sfx("hit", clamp(h.amount / 22, .45, 1.3)); }
  const kind = h.broke ? "stagger" : opt.kind || (h.amount > 17 ? "stagger" : pick(["hurt", "hurt2"]));
  if (h.broke) { d.status.charging = 0; G.dimT = 0; floater(d, "Storm broken", "note"); hooks.log(`${a.name} breaks the storm.`, "w"); fx.ring(d.chest(), "#a9cbff", 2.6); }
  const el = m.ev?.move ? hooks.element?.(m.ev.move, m.ev.awake) || "" : "", [far, up] = PUSH[el] || [1, 0];
  if (h.amount > 0) d.hit(kind, opt.flash || "#ffffff"); if (h.amount >= 5 && !h.guarded && !d.status.freeze && d.hp > 0) react(d, el, h.amount);
  if (h.amount >= 12 && far > 0 && !opt.soft && !h.guarded && !d.status.freeze && d.hp > 0 && (!d.tween || d.tween.end <= G.time) && d.pos.distanceTo(d.home) < .1) { // slides back over the stone, then steps up again
    const dir = v3(d.home.x - a.pos.x, 0, d.home.z - a.pos.z).normalize(), mine = d.move(d.home.clone().addScaledVector(dir, clamp(h.amount * .016 * far, .15, .85)), up ? .26 : .16 + .06 * Math.max(0, far - 1), easeOut, up), t = d.tween; fx.item({ dur: .2, step: () => { for (const n of ["footL", "footR"]) { const p = d.bone(n); fx.emit({ kind: 2, x: p.x, y: .06, z: p.z, vx: dir.x * rnd(.3, 1.4), vy: rnd(.2, .7), vz: rnd(-.3, .3), life: rnd(.5, .9), size: .16, size1: .6, alpha: .42, gain: 1, c: "#a59c92" }); } } });
    mine.then(() => wait(.34)).then(() => { if (d.tween === t && d.hp > 0) return d.stepTo(d.home); }).catch(() => {});
  }
  if (h.effects) afflict(d, h.effects);
  if (h.resisted) for (const id of h.resisted) floater(d, `Resisted ${label(id).name}`, "note good");
  if (h.slipped) for (const id of h.slipped) { floater(d, `No ${label(id).name.toLowerCase()} this time`, "note"); hooks.log(`${label(id).name} was only a chance, and it didn't take.`); }
  if (h.pushed) { floater(d, "Stumbles", "note bad", "Next turn later"); hooks.log(`${d.name} stays standing, but the next turn comes later.`, "w"); }
  if (h.delayed) { for (const id of h.delayed) if (id !== undefined) d.cooldowns && (d.cooldowns[id] = Math.max(1, d.cooldowns[id] || 0)); floater(d, "Time stolen", "note bad"); hooks.log(`${d.name} loses time: ${h.delayed.map(id => hooks.moveName(id)).join(", ")} must rest longer.`, "w"); }
  if (h.drain) { d.energy = Math.max(0, d.energy - h.drain); floater(d, `−${h.drain} energy`, "note blue"); }
  const back = (n, text) => { a.hp = Math.max(0, a.hp - n); a.flash = .9; floater(a, n, "", text); fx.burst(a.chest(), "impact", .5); };
  if (h.counter) back(h.counter, "Counter"); if (h.shock) back(h.shock, "Shocked"); if (h.thorn) { const p = a.chest(); fx.spray(p.clone().lerp(d.chest(), .25), 9, { kind: 4, solid: true, c: ["#8c725c", "#5d4a3c", "#c0a585"], s0: 2, s1: 5, size: .12, life: .7, grav: 10, spin: 9, gain: 1, floor: true }); sfx("rock", .4); back(h.thorn, "Thorns"); }
  if (h.reflect || h.back) { d.status.mirror = 0; d.answer(a); m.late = wait(.52).then(() => { if (h.reflect) { back(h.reflect, "Reflected"); a.jolt = .3; } if (h.back) afflict(a, h.back); hooks.hud(); }); }
  if (h.amount > 0 && !h.guarded && (h.crit || !opt.soft && h.amount >= 13)) impact(d.chest(), h.crit ? 1 : .8);
  shake(clamp(h.amount * .0036, .0, .17)); if (!opt.soft && h.amount) hitstop(h.crit ? .13 : h.amount >= 14 ? .08 : .045);
  hooks.hud(); return h;
}
function applyHeal(h) { if (!h || h.done) return; h.done = true; const f = bySide(h.target); if (!f) return; f.hp = Math.min(f.maxHp, f.hp + h.amount); floater(f, "+" + h.amount, "heal"); hooks.hud(); }
function applySnap(ev) {
  if (!ev.snaps) return;
  for (const side in ev.snaps) { const f = bySide(side); if (!f) continue; f.sync(ev.snaps[side]); if (!f.once && !f.busy) f.idle(); } hooks.hud();
}

/* ---------- event playback ---------- */
const MOVES = { ...OLD, ...HUNDRED };
const ctx = { get fx() { return fx; }, G, wait, shake, lines, impact, hitstop, slowmo, flash, title, letterbox, floater, applyHit, applyHeal, wide, shot, closeup, handshot, over, on, track, cam, sfx, foesOf, teamOf: f => fighters.filter(x => x.team === f.team), world: World, clips: () => assets.clips, get scene() { return scene; }, get camera() { return camera; }, skyOrb() {},
  prop: (n, mat) => { const m = new THREE.Mesh(assets.props[n], mat || (n === "IceLance" ? iceMat : propMat)); m.userData.shared = true; m.castShadow = true; return m; } };
// The stone fist is a real hand: a fighter's own closed fist, taken from the skin and carved rough
let fistGeo = null;
ctx.stoneFist = f => {
  if (!fistGeo && f.doll) {
    const src = assets.props.Fist, sp = src.attributes.position, sc = src.attributes.color, pos = [], colr = [], v = v3(), n = v3(), put = (p, c) => { pos.push(p.x, p.y, p.z); colr.push(...c); };
    for (let i = 0; i < src.index.count; i += 3) { const t = [0, 1, 2].map(k => src.index.array[i + k]); if (t.every(k => sp.getY(k) > 2.92 && sc.array[k * 4 + 3] === 11)) continue; for (const k of t) put(v.fromBufferAttribute(sp, k), sc.array.slice(k * 4, k * 4 + 4)); }
    const H = f.doll.fist(), min = Math.min(...H.map(p => p.y)), S = 21; for (let i = 0; i < H.length; i += 3) { const tone = 78 + Math.round(26 * Math.abs(Math.sin(i * 12.9898))); for (let k = 0; k < 3; k++) { const p = H[i + k], j = Math.sin(p.x * 900) * Math.cos(p.y * 700) * Math.sin(p.z * 800) * .0011; put(v.set(p.z * S + j * S, 2.55 + (p.y - min) * S + j * S, -p.x * S), [tone + 8, tone + 3, tone - 3, 11]); } }
    const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute("color", new THREE.BufferAttribute(new Uint8Array(colr), 4, true)); g.computeVertexNormals(); fistGeo = g;
  }
  const m = new THREE.Mesh(fistGeo || assets.props.Fist, propMat); m.userData.shared = true; m.castShadow = true; return m;
};
const propMat = surfaceMaterial({ scale: 3 }), iceMat = surfaceMaterial({ scale: 3 });
Object.assign(iceMat, { transparent: true, opacity: .86, emissiveIntensity: .5 }); iceMat.opacity = .74; iceMat.emissive.set("#1c6ea8"); iceMat.userData.u.uFrost.value = .45;
propMat.userData.shared = iceMat.userData.shared = true; ctx.propMat = propMat; ctx.iceMat = iceMat;
const LOST = { stun: "is stunned", freeze: "is frozen solid", sleep: "is asleep", fear: "is too afraid to act" };
const TICK = { tag: ["#ff8a3c", "fire", "Paper Seal"],  burn: ["#ff9a4a", "fire", "Burn"], blackfire: ["#7a1020", "dark", "Black Flame"], poison: ["#9ad84a", "poison", "Poison"], dusk: ["#a08ab8", "", "Dusk"] };
const list = a => a.map(f => f.name).join(" and ");

async function playEvent(ev) {
  if (ev.kind === "turnStart") {
    const f = bySide(ev.actor); if (!f) return; G.active = f; for (const k of ["guard", "smoke", "veil", "mirror", "candle", "poised"]) f.status[k] = 0;
    for (const t of ev.ticks || []) {
      on(f, { k: 4 }); const side = f.team === myTeam ? "p" : "e";
      if (t.amount < 0) { f.hp = Math.min(f.maxHp, f.hp - t.amount); floater(f, "+" + -t.amount, "heal"); fx.burst(f.chest(), "spirit", .5); sfx("heal"); hooks.log(`${f.name} heals ${-t.amount}.`, side); }
      else { const [c, cls, name] = TICK[t.id] || TICK.dusk; f.hp = Math.max(0, f.hp - t.amount); floater(f, t.amount, cls, name); f.hit("hurt", c); sfx(t.id === "poison" ? "water" : "fire"); if (t.id === "burn") fx.burst(f.chest(), "fire", .6); else if (t.id === "tag") { for (const b of ["chest", "armL", "thighR"]) fx.burst(f.bone(b), "fire", .8); fx.shock(ground(f), "#ff8a3c", 2.6); fx.puff(f.chest(), 12, ["#3a302c", "#51433c"], .9); fx.spray(f.chest(), 24, { kind: 3, c: ["#f3ead6", "#5a4630", "#ff9a4a"], s0: 2, s1: 6, size: .07, life: 1, grav: 2, spin: 9, gain: 1 }); f.status.tag = 0; flash("#ffb060", .3); shake(.2); sfx("boom", .9); f.hit("stagger", c); } else if (t.id === "blackfire") { for (let i = 0; i < 5; i++) fx.blackfire(f.chest(), 5, .35, 1.3); } else if (t.id === "poison") fx.spray(f.chest(), 16, { kind: 0, c: ["#8fe03a", "#5a9a1f"], s0: .5, s1: 2, size: .2, life: .7, grav: -1 }); hooks.log(`${f.name} takes ${t.amount} from ${name}.`, side); }
      hooks.hud(); await wait(.62);
    }
    if (ev.washed) { f.status[ev.washed] = 0; floater(f, `${label(ev.washed).name} washed off`, "note good"); fx.burst(f.chest(), "water", .6); sfx("water", .5); hooks.hud(); await wait(.35); }
    if ((ev.ticks || []).length) wide();
  } else if (ev.kind === "skip") {
    const f = bySide(ev.actor); floater(f, "Turn lost", "combo", label(ev.why).name); on(f, { k: 5, dist: 5.4 }); hooks.note?.(`${f.name} ${LOST[ev.why] || "can't move"} and loses the turn.`); hooks.log(`${f.name} ${LOST[ev.why] || "can't move"} and loses the turn.`, "w");
    if (ev.why === "fear") { f.play("stagger", { rate: .8 }).catch(() => {}); for (let i = 0; i < 8; i++) fx.emit({ kind: 2, x: f.pos.x + rnd(-.6, .6), y: rnd(.2, 1.8), z: f.pos.z + rnd(-.4, .5), vy: .5, life: 1.2, size: .4, size1: 1.2, alpha: .6, gain: 1, c: "#14060a" }); }
    await wait(1.0); wide();
  } else if (ev.kind === "confused") {
    const f = bySide(ev.actor); f.busy = true; on(f, { k: 4 }); floater(f, "Confused", "note bad"); hooks.log(`${f.name} is confused and strikes the wrong ninja.`, "w"); f.play("punch", { rate: 1.1 }).catch(() => {}); await wait(.35);
    f.busy = false; for (const h of ev.hits || []) { fx.burst(bySide(h.target).chest(), "impact", .8); applyHit({ a: f, ev }, { ...h }, { kind: "stagger" }); } await wait(.8); wide();
  } else if (ev.kind === "ko") { const f = bySide(ev.actor); f.hp = 0; f.status = {}; f.gone = 0; f.play("ko", { fade: .06, hold: true }).catch(() => {}); hooks.log(`${f.name} is down.`, "w"); hooks.hud(); sfx("boom", .6); slowmo(.5); const p = f.pet; if (p && !p.busy) p.go(v3(f.home.x - f.dir * .55, 0, f.home.z - .82 - .25 * p.size), { speed: 1.5 }).then(() => p.gone || p.face(v3(f.home.x - f.dir * .9, 0, f.home.z))); await wait(.8);
  } else if (ev.kind === "move") {
    const a = bySide(ev.actor), all = (ev.hits || []).map(h => ({ ...h })), hits = all.filter(h => !h.spirit && !h.echo), again = all.filter(h => h.echo), ghosts = all.filter(h => h.spirit), heals = (ev.heals || []).map(h => ({ ...h })), mine = a.team === myTeam;
    const d = bySide(ev.target || (hits[0] && hits[0].target)) || nearestFoe(a), ds = [...new Set(hits.map(h => h.target))].map(bySide).filter(Boolean); if (!ds.length) ds.push(d);
    const slot = a.moves.find(x => (x.id || x) === ev.move) || {}, known = hooks.moveName(ev.move, slot.awake); G.active = a; a.busy = true; hooks.log(`${a.name} uses ${known}.`, mine ? "p" : "e"); hooks.acting(a, ev.move, slot.awake);
    const rank = slot.rank || 1, goal = ev.snaps?.[a.side]?.energy, m = { ev, a, d, ds, hits, heals, rank, fill: (T, wait_ = 0) => { if (goal === undefined || m.filled) return; m.filled = true; const from = a.energy; let seen = -1; fx.item({ dur: T + wait_, step: it => { a.energy = Math.round(from + (goal - from) * smooth(clamp((it.t - wait_) / T, 0, 1))); if (a.energy !== seen) { seen = a.energy; hooks.hud(); } } }); }, was: World.state.name, k: 1 + (rank - 1) * .2, hit: o => applyHit(m, hits.find(h => !h.done), o), hitOn: (f, o) => applyHit(m, hits.find(h => !h.done && h.target === f.side), o), rest: o => { for (const h of hits) if (!h.done) applyHit(m, h, o); }, heal: () => heals.forEach(applyHeal), name: () => known,
      buff: () => { for (const b of ev.buffs || []) if (!b.done) { b.done = true; const f = bySide(b.target); if (f) { f.status[b.id] = b.turns; const c = label(b.id); floater(f, c.name, "note good"); if (!f.busy && !f.once) f.idle(); } } for (const s of ev.cleansed || []) { const f = bySide(s); if (f && !m.clean?.has(s)) { (m.clean ||= new Set()).add(s); for (const k in f.status) if (k !== "blackfire" && !label(k).good) f.status[k] = 0; floater(f, "Cleansed", "note good"); } } hooks.hud(); } };
    if (ev.static) { a.energy = Math.max(0, a.energy - ev.static); on(a, { k: 6 }); for (let i = 0; i < 7; i++) fx.bolt(a.chest(), a.chest().add(v3(rnd(-.8, .8), rnd(-1, .7), rnd(-.4, .6))), { c: "#ffe27a", w: .03, d: rnd(.15, .3), amp: .2, branches: 2, seg: 4 }); sfx("zap"); a.jolt = .18; floater(a, `−${ev.static} energy`, "note blue", "Static"); if (ev.sting) { a.hp = Math.max(0, a.hp - ev.sting); a.flash = .8; floater(a, ev.sting, "", "Static"); } hooks.hud(); await wait(.45); }
    if (goal < a.energy && !ev.static) m.fill(.5); if (ev.blood) { a.hp = Math.max(0, a.hp - ev.blood); } if (d !== a) a.face(d.pos); const was = World.state.name;
    try { const play = MOVES[ev.move] || MOVES.focus; await (slot.awake && AWAKE[ev.move] ? awakened(ctx, m, play) : play(ctx, m)); }
    catch (e) { if (e === ABORT) throw e; console.error("move", ev.move, e); }
    a.busy = false; a.gone = 0; a.shout = 0; m.rest({ soft: true }); await m.late; m.heal(); m.buff(); a.rearm(); if (again.length) await echoBlow(m, again).catch(e => { if (e === ABORT) throw e; console.error("echo", e); }); if (ghosts.length && a.giant?.play) await giantBlow(m, ghosts).catch(e => { if (e === ABORT) throw e; console.error("giant", e); }); for (const h of ghosts) if (!h.done) applyHit(m, h, { soft: true });
    if (ev.kindled) { a.status.kindled = 1; floater(a, label("kindled").name, "note good"); fx.burst(a.chest(), "fire", .5); } if (ev.rewound) floater(a, "Cooldowns turned back", "note good");
    if (ev.bleed) { a.hp = Math.max(0, a.hp - ev.bleed); floater(a, ev.bleed, "blood", "Bleed"); a.flash = .7; fx.spray(a.chest(), 14, { kind: 0, solid: true, c: "#8f0d12", s0: 1, s1: 3, size: .08, life: .6, grav: 9, floor: true, gain: 1 }); hooks.hud(); }
    letterbox(false); G.dimT = 0; G.warp = 0; G.paper = 0; if (World.state.name !== was) World.setTheme(was); if (a.pos.distanceTo(a.home) > .05 && a.hp > 0) a.pos.copy(a.home); a.faceHome(); if (!a.once) a.idle(); wide();
  } else if (ev.kind === "ally") { await visit(ev);
  } else if (ev.kind === "pet") {
    const a = bySide(ev.actor), p = a.pet, hits = (ev.hits || []).map(h => ({ ...h })), heals = (ev.heals || []).map(h => ({ ...h })), d = bySide(hits[0]?.target || ev.target) || nearestFoe(a), m = { a, ev, d };
    let helped = false; const help = () => { if (helped) return; helped = true; heals.forEach(applyHeal); for (const b of ev.buffs || []) { a.status[b.id] = b.turns; floater(a, label(b.id).name, "note good"); } if (!a.busy && !a.once && a.hp > 0) a.idle(); if (ev.gain) floater(a, `+${ev.gain} energy`, "note blue"); if (ev.washed) { a.status[ev.washed] = 0; floater(a, `${label(ev.washed).name} washed off`, "note good"); } hooks.hud(); };
    const hit = o => { const h = hits.find(h => !h.done); if (h) applyHit(m, h, o); }; hooks.log(hooks.petLine(ev.move, a.name, ev.big), a.team === myTeam ? "p" : "e"); hooks.petting(a, ev.move, ev.big);
    if (p) { p.busy = p.poised = true; p.act_ = null; const home = a.den(), step = ev.big && p.pos.z < a.pos.z && Math.abs(p.pos.x - a.pos.x) < .95 && (p.pos.x - a.pos.x) * a.dir > 0, at = step ? v3(a.pos.x + a.dir * 1.15, 0, a.pos.z + .55) : p.pos.clone(), ahead = Math.sign(d.pos.x - at.x) || a.dir, k = Math.max(.75, p.size / .5); /* on a narrow stage it waits behind its owner and steps out in front for its great moment */ if (step) p.go(at, { speed: 6.5 }).then(() => p.face(d.pos)); else p.face(d.pos); try { shot(v3(at.x + ahead * (at.z < a.pos.z && (at.x - a.pos.x) * a.dir < 0 ? -.80 : 1.25) * k, .55 * k, at.z + 1.75 * k), v3(at.x + ahead * .12, p.size * .72, at.z), { cut: true, fov: 32, k: 2 }); const S = Object.create(ctx, { help: { value: help } }), act = { p, a, d, hit, help, home }; if (ev.big) { letterbox(true); title(hooks.petMove(ev.move, true), TINT[ev.move] || "#ffffff"); p.shine(TINT[ev.move], 1.2); await wait(.62); await ARTS[ev.move](S, act); } else { floater({ head: o => p.head(o || v3()).add(v3(0, .1, 0)), scale: 1 }, hooks.petMove(ev.move), "note good"); await wait(.42); await ACTS[ev.move](S, act); } } catch (e) { if (e === ABORT) throw e; console.error("pet", e); } letterbox(false); G.dimT = 0; p.busy = p.poised = p.glide = false; p.flyT = p.howlT = p.spin = 0; p.root.visible = true; p.root.scale.setScalar(1); p.others = () => fighters; if (!p.gone) { p.pos.copy(home); p.face(d.pos); p.glad = G.time + 1.2; } }
    for (const h of hits) if (!h.done) applyHit(m, h, { soft: true }); help(); await wait(.35); wide();
  } else if (ev.kind === "end") {
    applySnap(ev); const team = ev.winner, win = fighters.filter(f => f.team === team), lose = fighters.filter(f => f.team !== team);
    for (const f of lose) { f.hp = 0; f.status = {}; f.idle(.06); } G.dimT = 0; G.active = null; hooks.hud();
    for (const f of win) f.won = true;
    for (const f of win) if (f.hp > 0) { f.status = {}; f.play("victory", { fade: .25, hold: true }).then(() => f.play("proud", { loop: true, fade: .3 })).catch(() => {}); }
    const w = win.find(f => f.hp > 0) || win[0]; const mine = team === myTeam; sfx(mine ? "win" : "lose"); hooks.log(`${list(win)} win${win.length > 1 ? "" : "s"}.`, "w");
    await wait(.5); if (w) closeup(w, { cut: false, dist: 3.0, h: 1.0 }); await wait(1.0); return;
  }
  applySnap(ev);
}
// Somebody who was called jumps in, does one thing and is gone in a puff of smoke
let guest = null;
async function visit(ev) {
  const me = fighters.find(f => f.team === myTeam), foe = bySide(ev.target) || nearestFoe(me); if (!guest) return; const dir = me.dir, s = spread(), at = v3(me.home.x - dir * .25 * s, 0, 1.75);
  const f = new Fighter({ side: "ally", team: me.team, kind: guest.id, name: guest.name, look: { ...guest.look, pet: "" }, hp: 200, maxHp: 200, energy: 100, status: {}, moves: [{ id: ev.move, rank: 1 }] }, at, dir), puff = () => { fx.puff(v3(f.pos.x, .7, f.pos.z), 26, ["#e8e4da", "#b9b4aa", "#8f8a80"], 1.1); fx.shock(v3(f.pos.x, .04, f.pos.z), "#ffe7a8", 1.6, false); sfx("smoke"); };
  f.guest = true; const up = f.ready; f.root.visible = false; await up; f.root.visible = false; fighters.push(f);
  try {
    f.faceHome(); f.yaw = f.yawT; hooks.log(`${f.name} jumps in.`, "p"); shot(v3(at.x + dir * 2.3, 1.25, at.z + 2.5), v3(at.x, 1.0, at.z), { cut: true, fov: 34, k: 2 }); puff(); await wait(.12); f.root.visible = true; f.play("victory", { fade: 0, rate: 1.25 }).catch(() => {}); title(f.name, "#ffe7a8"); await wait(.8); f.idle(.15); wide();
    await playEvent({ ...ev, kind: "move", heals: (ev.heals || []).filter(h => h.target !== "ally"), snaps: undefined }); applySnap(ev); if (foe.hp > 0) await wait(.15);
  } finally { if (fighters.includes(f)) { puff(); fighters = fighters.filter(x => x !== f); if (G.active === f) G.active = null; f.dispose(); } }
}
// The giant around the attacker strikes after its owner
// What was done is done once more, by a pale copy of whoever did it
async function echoBlow(m, hits) {
  const { a } = m, c = "#ffe7a8"; a.status.echo = 0; floater(a, label("echo").name, "note good"); sfx("bell", .8); const f = bySide(hits[0].target), g = a.ghost(c), o = g.mat.opacity, d0 = v3(f.home.x - a.home.x, 0, f.home.z - a.home.z).normalize(), from = f.pos.clone().addScaledVector(d0, -2.6), to = f.pos.clone().addScaledVector(d0, -.9); g.g.rotation.y = Math.atan2(d0.x, d0.z); g.play("run", true, 1.4); on(f, { k: 7 }); let struck = false;
  fx.item({ m: g.g, dur: .85, keep: true, step: (it, dt) => { g.mixer.update(dt); const u = clamp(it.t / .24, 0, 1); g.g.position.lerpVectors(from, to, easeOut(u)); if (u >= 1 && !struck) { struck = true; g.play("slash", false, 2); } g.mat.opacity = o * Math.min(1, it.t * 8) * clamp((.85 - it.t) * 3, 0, 1); }, done: () => g.mat.dispose() }); await wait(.42);
  const seen = new Set(); for (const h of hits) if (!h.done) { const t = bySide(h.target); if (!seen.has(t)) { seen.add(t); fx.arc(t.chest(), d0, c, { r: 1.3, w: .4, spin: .4, d: .3, gain: 1.4 }); fx.ring(t.chest(), c, 1.9, .4, { w: .07 }); } applyHit(m, h, { kind: "stagger", flash: c }); } sfx("whoosh", .7); shake(.1); await wait(.5);
}
async function giantBlow(m, hits) {
  const { a } = m, g = a.giant, d = bySide(hits[0].target); if (!g.root.visible || !d) return; a.face(d.pos); const dir = v3(d.pos.x - a.pos.x, 0, d.pos.z - a.pos.z), L = dir.length(); dir.normalize(); G.dimT = .45; g.striking = true; g.sizeT = 4.5; g.heat = 1.2;
  shot(v3(a.pos.x + dir.x * L * .5 - dir.z * .2, .7, Math.max(a.pos.z, d.pos.z) + 6.6), v3(a.pos.x + dir.x * L * .42, 1.95, (a.pos.z + d.pos.z) / 2), { cut: true, fov: 52 }); cam.k = 1.6; cam.posT.x += dir.x * .7; sfx("charge"); const an = g.play("o_hit", { from: .62, rate: .95, fade: .16, hold: false }); await wait(.24); g.swing(.36); sfx("whoosh"); await wait(.22);
  const p = d.chest(); fx.cut(p.clone().add(v3(-dir.x * .7, 2.0, .1)), p.clone().add(v3(dir.x * .5, -1.1, .15)), "#e2b8ff", { w: .22, d: .42 }); fx.arc(p.clone().addScaledVector(dir, -.4), dir, "#8a3cff", { r: 2.0, w: .7, spin: 1.2, d: .4, gain: 1.6 }); fx.shock(ground(d), "#a45cff", 4); for (let i = 0; i < 26; i++) { const u = rnd(-1, 1), q = ground(d).addScaledVector(dir, u * 1.3); fx.emit({ kind: 7, x: q.x, y: .05, z: q.z + rnd(-.2, .2), vy: rnd(2, 5.5) * (1.1 - Math.abs(u)), life: rnd(.4, .8), size: rnd(.4, .9), size1: .2, fade: .7, gain: 1.2, c: pick(["#8a3cff", "#c98aff", "#ff8af0"]) }); }
  fx.spray(ground(d).setY(.15), 22, { kind: 4, solid: true, c: ["#7d766c", "#a59c92"], s0: 2, s1: 7, up: 3, size: .13, life: 1, grav: 13, floor: true, spin: 9, gain: 1 }); sfx("boom", 1.1); sfx("rock", .6); shake(.24); flash("#d9b0ff", .35); for (const h of hits) applyHit(m, h, { kind: "stagger", flash: "#d9a8ff" }); await wait(.55); g.striking = false; g.sizeT = 3.7; G.dimT = 0; await wait(.35);
}
const ground = f => v3(f.pos.x, .04, f.pos.z);
// One thorny shoot, wound upward around an upright line. turns: how often, h: how high
function bramble(seed, r, h, turns, w, phase = 0) {
  const pts = Array.from({ length: 22 }, (_, i) => { const t = i / 21, a = phase + t * turns * TAU; return v3(Math.cos(a) * r * (1.15 - .25 * t + .06 * Math.sin(t * 19 + seed)), -.03 + h * Math.pow(t, 1.15), Math.sin(a) * r * (1.15 - .25 * t)); }); return thorny(new THREE.CatmullRomCurve3(pts), w, 72);
}
// A shoot along any curve: bark, thorns and small leaves in one mesh that can be drawn from root to tip
function thorny(curve, w, n = 90, side = 7) {
  const F = curve.computeFrenetFrames(n, false), pos = [], nor = [], colr = [], idx = [], P = v3(), put = (p, m, c) => { pos.push(p.x, p.y, p.z); nor.push(m.x, m.y, m.z); colr.push(...c); return pos.length / 3 - 1; }, rings = []; const bark = SLOT.K;
  for (let i = 0; i <= n; i++) { const t = i / n; curve.getPointAt(t, P); const k = w * (1 - .82 * t * t) * (1 + .12 * Math.sin(i * 1.7)), ring = []; for (let j = 0; j < side; j++) { const a = j / side * TAU, m = F.normals[i].clone().multiplyScalar(Math.cos(a)).addScaledVector(F.binormals[i], Math.sin(a)), v = 118 + 24 * Math.sin(j * 2.1 + i * .9); ring.push(put(P.clone().addScaledVector(m, k), m, [v * (.78 + .22 * Math.sin(i * .31)), v * .98, v * .46, bark])); } rings.push(ring); }
  for (let i = 0; i < n; i++) { for (let j = 0; j < side; j++) { const a = rings[i][j], b = rings[i][(j + 1) % side], c = rings[i + 1][j], d = rings[i + 1][(j + 1) % side]; idx.push(a, c, b, b, c, d); }
    if (i % 3 === 1 && i < n - 2) { const a = i * 2.4, m = F.normals[i].clone().multiplyScalar(Math.cos(a)).addScaledVector(F.binormals[i], Math.sin(a)), T = F.tangents[i], k = w * (1 - .82 * (i / n) ** 2); curve.getPointAt(i / n, P); const B = P.clone().addScaledVector(m, k * .8), X = v3().crossVectors(m, T).normalize(), tip = B.clone().addScaledVector(m, w * 2.3).addScaledVector(T, w * 1.1), c1 = [150, 96, 60, bark], c2 = [226, 190, 150, bark], q = [[T, 1], [X, 1], [T, -1], [X, -1]].map(([d, s]) => put(B.clone().addScaledVector(d, s * w * .5), d.clone().multiplyScalar(s).add(m).normalize(), c1)), e = put(tip, m, c2); for (let j = 0; j < 4; j++) idx.push(q[j], q[(j + 1) % 4], e); }
    if (i % 9 === 5 && w > .012) { const a = i * 1.3, m = F.normals[i].clone().multiplyScalar(Math.cos(a)).addScaledVector(F.binormals[i], Math.sin(a)), T = F.tangents[i], X = v3().crossVectors(m, T).normalize(), s = w * 4.2; curve.getPointAt(i / n, P); const B = P.clone().addScaledVector(m, w * .6), g1 = [88, 118, 48, bark], g2 = [138, 160, 66, bark], N = v3().crossVectors(X, m).normalize(), q = [put(B, N, g1), put(B.clone().addScaledVector(m, s * .5).addScaledVector(X, s * .30), N, g2), put(B.clone().addScaledVector(m, s).addScaledVector(T, s * .3), N, g1), put(B.clone().addScaledVector(m, s * .5).addScaledVector(X, -s * .30), N, g2)]; idx.push(q[0], q[1], q[2], q[0], q[2], q[3]); } }
  const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute("normal", new THREE.Float32BufferAttribute(nor, 3)); g.setAttribute("color", new THREE.BufferAttribute(new Uint8Array(colr), 4, true)); g.setIndex(idx); const m = new THREE.Mesh(g, propMat); m.userData = { sharedMat: true, count: idx.length }; m.castShadow = true; m.frustumCulled = false; return m;
}
ctx.thorny = thorny; ctx.mirror = o => makeMirror({ mat: propMat, ...o, live: o.live && quality > 1 }); ctx.relic = async (n, file = "relics") => { const ep = G.epoch, g = (await part(file)).userData.all.find(x => x.name === n); if (ep !== G.epoch) throw ABORT; const m = new THREE.Mesh(g, propMat); m.userData.shared = true; m.castShadow = true; return m; }; ctx.spirit = async (kind, { scale = 2.8, at = v3(), yaw = 0, rise = .8 } = {}) => { const ep = G.epoch, g = await Spirit.make(kind, { scene, fx, assets, clone: cloneSkinned }); if (ep !== G.epoch) { g.dispose(); throw ABORT; } g.root.scale.setScalar(scale); g.pos.copy(at); g.root.rotation.y = yaw; giants.push(g); if (rise) g.rise(rise); return g; };

/* The caster's face slides across the picture before a great technique. It is the fighter itself, filmed by a second
   camera in the middle of the fight, with its own clothes, mask and expression. */
let cut = null, cutKit = null;
ctx.cutin = async (f, c, name) => {
  cut = { f, c: col(c).clone(), t: 0, d: 1.12, dir: f.dir }; titleEl.classList.remove("show"); titleEl.classList.add("cut"); titleEl.classList.toggle("flip", f.dir < 0); titleEl.textContent = name; titleEl.style.setProperty("--c", c); sfx("whoosh"); sfx("charge"); await wait(1.05); titleEl.classList.remove("cut", "flip"); titleEl.style.opacity = titleEl.style.transform = titleEl.style.letterSpacing = "";
};
function drawCut(build = false) {
  let made = null;
  if (!cutKit) {
    const w = quality > 1 ? 1440 : 800, rt = new THREE.WebGLRenderTarget(w, w / 3 | 0, { type: THREE.HalfFloatType, samples: quality > 1 ? 4 : 2 }), eye = new THREE.PerspectiveCamera(17, 3, .1, 40), stage = new THREE.Scene(); eye.layers.set(2);
    const mat = new THREE.ShaderMaterial({ transparent: true, depthTest: false, depthWrite: false, uniforms: { tF: { value: rt.texture }, uC: { value: new THREE.Color() }, uK: { value: 0 }, uIn: { value: 0 }, uT: { value: 0 }, uA: { value: 1 }, uDir: { value: 1 } }, vertexShader: "varying vec2 vU; void main(){ vU = uv; gl_Position = vec4(position.xy, 0., 1.); }",
      fragmentShader: NOISE + `varying vec2 vU; uniform sampler2D tF; uniform vec3 uC; uniform float uK, uIn, uT, uA, uDir; float h1(float n){ return fract(sin(n * 91.17) * 43758.5); }
      void main(){ float mid = .56, H = .185, slant = (vU.x - .5) * .11 * uDir, y = (vU.y - mid - slant) / H, open = abs(y) / max(uK, .001); vec2 px = fwidth(vU);
        if (open > 1.) { float g = exp(-(open - 1.) * 5.) * .35 * uK; gl_FragColor = vec4(uC * g * .5, .62 * uK * (1. - g)); return; }
        float x = uDir > 0. ? vU.x : 1. - vU.x, row = floor((y * .5 + .5) * 34.), sp = h1(row), run = fract(x * (.35 + sp * .5) + uT * (1.6 + sp * 2.4) + sp * 7.), streak = smoothstep(.0, .5, run) * smoothstep(1., .55, run) * step(.52, h1(row + 3.)) * (1. - abs(fract((y * .5 + .5) * 34.) - .5) * 1.7);
        float glow = exp(-pow((x - .30) * 2.6, 2.)) , band = 1. - abs(y); vec3 bg = mix(uC * .030, uC * .55, glow * (.35 + .65 * band)) + uC * streak * (.30 + .9 * glow) + vec3(1.) * streak * streak * .20; bg += uC * .30 * smoothstep(.2, 1., sn(vec3(x * 3. + uT * 2., y * 1.3, uT * .7))) * band;
        vec2 q = vec2(vU.x + (1. - uIn) * .55 * uDir, y * .5 + .5); vec4 f = q.x < 0. || q.x > 1. ? vec4(0.) : texture2D(tF, q); vec4 s = texture2D(tF, q + vec2(.012 * uDir, 0.)); float edge = clamp(s.a - f.a, 0., 1.); vec3 c = mix(bg, f.rgb, f.a) + uC * edge * 1.6; c += (1. - uIn) * f.a * uC * 2.; float bar = smoothstep(.90, .925, open); c = mix(c, mix(uC, vec3(1.), .45) * 1.7, bar * smoothstep(.975, .95, open)); c = mix(c, vec3(0.), smoothstep(.975, .985, open)); gl_FragColor = vec4(c, 1.);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }` });
    const quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), mat); quad.frustumCulled = false; stage.add(quad); cutKit = { rt, eye, stage, mat, flat: new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1) };
  }
  const { rt, eye, stage, mat, flat } = cutKit, { f, t, d, dir } = cut, u = mat.uniforms, A = camera.aspect / .37, wideStrip = A > 2, h = f.bone("head"), n = v3(Math.sin(f.yaw), 0, Math.cos(f.yaw)); if (!f.doll) return;
  f.root.traverse(o => o.layers.enable(2)); scene.traverse(o => { if (o.isLight) o.layers.enable(2); });
  // three quarters from the front, a little below the eyes, drifting closer
  const D = (wideStrip ? 1.30 : 1.70) - t * .10, turn = .74, toward = v3(-n.z * n.x, 0, 1 - n.z * n.z).normalize(), eyeDir = n.clone().multiplyScalar(Math.cos(turn)).addScaledVector(toward, Math.sin(turn)), aim = h.clone().add(v3(0, .055 * f.scale, 0)); eye.aspect = A; eye.position.copy(aim).addScaledVector(eyeDir, D * f.scale).add(v3(0, -.07, 0)); eye.lookAt(aim); eye.updateProjectionMatrix(); eye.updateMatrixWorld();
  const right = v3().setFromMatrixColumn(eye.matrixWorld, 0), off = Math.tan(eye.fov * Math.PI / 360) * D * A * (wideStrip ? .44 : .20) * dir; eye.position.addScaledVector(right, off); eye.updateMatrixWorld();
  if (!cutKit.lamp) { cutKit.lamp = new THREE.DirectionalLight("#fff4e6", 0); cutKit.rim = new THREE.DirectionalLight("#ffffff", 0); for (const l of [cutKit.lamp, cutKit.rim]) { l.layers.set(2); scene.add(l, l.target); } }
  const { lamp, rim } = cutKit; lamp.position.copy(aim).addScaledVector(eyeDir, 2).addScaledVector(right, -1.4 * dir).add(v3(0, 1.3, 0)); lamp.target.position.copy(aim); rim.position.copy(aim).addScaledVector(eyeDir, -2).addScaledVector(right, -1.2 * dir).add(v3(0, .6, 0)); rim.target.position.copy(aim); lamp.target.updateMatrixWorld(); rim.target.updateMatrixWorld(); lamp.intensity = 2.7; rim.intensity = 3.4; rim.color.copy(cut.c).lerp(new THREE.Color("#ffffff"), .4);
  const bg = scene.background, fogs = scene.fog, auto = renderer.shadowMap.autoUpdate; scene.background = null; scene.fog = null; renderer.shadowMap.autoUpdate = false; renderer.setRenderTarget(rt); renderer.setClearColor(0, 0); renderer.clear(); if (build) made = renderer.compileAsync(f.root, eye, scene); else renderer.render(scene, eye); renderer.setRenderTarget(null); lamp.intensity = rim.intensity = 0; scene.background = bg; scene.fog = fogs; renderer.shadowMap.autoUpdate = auto;
  const back = clamp((t - d + .16) / .16, 0, 1); u.uC.value.copy(cut.c); u.uK.value = easeOut(clamp(t / .13, 0, 1)) * (1 - back * back); u.uIn.value = REDUCED ? 1 : 1 - Math.pow(1 - clamp((t - .04) / .30, 0, 1), 4); u.uT.value = t; u.uDir.value = dir;
  const k = easeOut(clamp((t - .12) / .26, 0, 1)), out = clamp((t - d + .22) / .18, 0, 1); titleEl.style.opacity = k * (1 - out); titleEl.style.letterSpacing = (.14 * (1 - k) + .01).toFixed(3) + "em"; titleEl.style.transform = REDUCED ? "none" : `translateX(${(((1 - k) * 60 - t * 9 + out * 40) * dir).toFixed(1)}px) scale(${(1.45 - .45 * k).toFixed(3)})`; const ac = renderer.autoClear; renderer.autoClear = false; renderer.render(stage, flat); renderer.autoClear = ac;
  return made;
}
/* The graphics chip builds an effect the first time it is seen, and that costs a moment. So the common ones are
   built while everybody gets dressed, and nothing that was built is ever thrown away. */
const kinds = new Set(), let_go = THREE.Material.prototype.dispose; // the first of each kind stays, later copies reuse what was built for it
THREE.ShaderMaterial.prototype.dispose = function () { const k = this.side + this.vertexShader + this.fragmentShader; if (kinds.has(k)) let_go.call(this); else kinds.add(k); };
const kept = new WeakSet(); let keptN = 0, warmFor = -1, warming = Promise.resolve();
function keepBuilt() { const P = renderer.info.programs; if (P.length === keptN) return; for (const p of P) if (!kept.has(p)) { kept.add(p); p.usedTimes++; } keptN = P.length; }
async function warm() {
  if (warmFor === quality || !fighters[0]?.doll) return; warmFor = quality; const g = new THREE.Group(), home = fx.scene, items = fx.items, A = v3(0, 1, 0), B = v3(1, 1.2, 0), one = new THREE.PlaneGeometry(1, 1), own = [];
  const put = (m, n = 0) => { const o = n ? new THREE.InstancedMesh(assets.props.StoneFang, m, 1) : new THREE.Mesh(assets.props.StoneFang, m); o.castShadow = o.receiveShadow = true; g.add(o); };
  fx.scene = g; fx.items = [];
  try {
    fx.flare(A, "#fff"); fx.ring(A, "#fff"); fx.sigil(A, "#fff"); fx.bolt(A, B); fx.arc(A, B, "#fff"); fx.blade((b, t) => { b.copy(A); t.copy(B); }, "#fff"); fx.cut(A, B, "#fff"); fx.crows(1, 1, () => true); fx.shade(A, 1, 1); fx.pillar(A, "#fff"); fx.backlight(A, "#fff"); fx.cord(() => [A, B], 1); fx.cord(() => [A, B], 1, { add: true });
    g.add(fx.orb(.1, "#fff", "#fff", "#fff"), new THREE.Mesh(one, fx.wingMaterial()), new THREE.Mesh(one, fx.windMaterial()), new THREE.Mesh(one, fx.basic("#fff"))); for (const it of fx.items) { own.push(it); it.t = 0; it.step?.(it, .016, .3); }
    put(propMat); put(propMat, 1); put(iceMat); put(iceMat, 1);
  } catch (e) { console.warn(e); } finally { fx.scene = home; fx.items = items; }
  g.traverse(o => { o.frustumCulled = false; }); g.scale.setScalar(1e-4); g.position.y = -1; const ep = G.epoch;
  renderer.setRenderTarget(composer.renderTarget2); const built = renderer.compileAsync(g, camera, scene); renderer.setRenderTarget(null); let face = null; const css = titleEl.style.cssText, look = build => { cut = { f: fighters[0], c: col("#fff").clone(), t: .4, d: 1.12, dir: 1 }; const r = drawCut(build); cut = null; titleEl.style.cssText = css; return r; };
  if (!cut) face = look(true); await Promise.all([built, face]).catch(() => {}); if (ep !== G.epoch) { warmFor = -1; return; }
  scene.add(g); renderer.shadowMap.needsUpdate = true; for (const p of [warp, ink]) p.enabled = true; if (!G.blind) composer.render(); g.removeFromParent();
  if (!cut) { look(false); renderer.shadowMap.needsUpdate = true; if (!G.blind) composer.render(); }
  keepBuilt(); g.traverse(o => { if (o.isMesh && o.geometry !== assets.props.StoneFang || o.isSprite) { if (!o.isSprite) o.geometry.dispose(); if (!o.material.userData?.shared) o.material.dispose(); } });
}
let chain = Promise.resolve(), pending = 0;
function playEvents(events) {
  const ep = G.epoch; pending++;
  chain = chain.catch(() => {}).then(async () => {
    await Promise.all(fighters.map(f => f.ready)).catch(() => {}); await warming; pending--;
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
  G.epoch++; for (const t of G.timers.splice(0)) t.rej(ABORT); fx.clear(); for (const g of giants) g.dispose(); giants = []; cut = null; for (const f of fighters) f.dispose(); fighters = [];
  for (const f of fighters) f.rime = false;
  G.warp = G.warpK = G.paper = G.paperK = G.ink = G.lines = 0; G.inkAt = -9; G.dim = G.dimT = G.shake = G.hold = G.slow = 0; G.active = null; selectable = null; hovered = null; target = null; if (targetRing) targetRing.visible = false; letterbox(false); overlay.replaceChildren(); titleEl.classList.remove("show"); bannerEl.className = "banner";
}
// list: fighter states. The viewer's team always stands on the left. Resolves when everyone is dressed.
function setup(list, { team = "p", theme: th = "dusk" } = {}) {
  reset(); mode = "fight"; myTeam = team; const land = Promise.race([World.setTheme(th), new Promise(r => setTimeout(r, 5000))]); // the right mountains before the curtain opens
  const teams = { l: list.filter(f => (f.team || f.side) === team), r: list.filter(f => (f.team || f.side) !== team) };
  for (const [k, dir] of [["l", 1], ["r", -1]]) teams[k].forEach((d, i, all) => { const pos = all.length > 1 ? (i ? v3(-dir * 3.85, 0, -1.30) : v3(-dir * 2.8, 0, 1.0)) : v3(-dir * 2.8, 0, 0); pos.x *= spread() < 1 && all.length > 1 ? (i ? .70 : .57) : spread(); fighters.push(new Fighter(d, pos, dir)); });
  for (const f of fighters) { f.faceHome(); f.yaw = f.yawT; }
  wide(); cam.pos.copy(cam.posT).add(v3(0, 1.6, 3)); cam.look.copy(cam.lookT); hooks.hud(); const ep = G.epoch; return Promise.all([land, ...fighters.map(f => f.ready)]).then(() => (warming = ep === G.epoch ? warm().catch(e => console.warn(e)) : Promise.resolve()));
}
/* One fighter on stage, for the menus. Calling it again with another look changes the clothes without a blink. */
let dressing = 0;
async function showcase(look, { theme: th = home, shift = 0, zoom = 0, clip = null } = {}) {
  const turn = ++dressing, fresh = mode !== "show"; if (fresh) { reset(); mode = "show"; myTeam = "p"; cam.turn = .38; }
  if (World.state.name !== th) World.setTheme(th); await loadLook(look).catch(() => {}); if (turn !== dressing || mode !== "show") return;
  const f = new Fighter({ side: "p", name: "", look, maxHp: 1, hp: 1, energy: 0 }, v3(0, 0, 0), 1); f.yaw = f.yawT = cam.turn; f.faceHome = () => { f.yawT = cam.turn; }; await f.ready;
  if (turn !== dressing || mode !== "show") { f.dispose(); return; }
  for (const o of fighters) o.dispose(); fighters = [f]; cam.shift = shift; cam.zoom = zoom; wide(); if (fresh) { cam.pos.copy(cam.posT); cam.look.copy(cam.lookT); cam.fov = cam.fovT; } if (clip) { f.arm(true); f.play(clip).then(() => { f.rearm(); f.idle(); }).catch(() => {}); } return f;
}
function frameShow({ shift = cam.shift, zoom = cam.zoom } = {}) { cam.shift = shift; cam.zoom = zoom; if (mode === "show" && fighters[0]) wide(); }

// One picture of a fighter on the stage in a size of its own, for the card a winner sends to friends. Nothing is drawn over it, and the screen doesn't notice.
function snap(w, h, side) {
  const f = bySide(side) || fighters[0]; if (!f?.doll || !renderer) return null; const kept = { posT: cam.posT.clone(), lookT: cam.lookT.clone(), fovT: cam.fovT, k: cam.k, keep: cam.keep, follow: cam.follow }, out = Object.assign(document.createElement("canvas"), { width: w, height: h });
  const d = camera.position.clone().sub(f.pos).setY(0); if (d.lengthSq() < .01) d.set(0, 0, 1); d.normalize(); d.z = Math.max(d.z, .75); d.normalize();
  try {
    renderer.setPixelRatio(1); renderer.setSize(w, h, false); composer.setPixelRatio(1); composer.setSize(w, h); for (const p of [edges, crisp]) p.uniforms.uPx.value.set(1 / w, 1 / h);
    camera.clearViewOffset(); camera.aspect = w / h; camera.fov = 34; camera.position.copy(f.pos).addScaledVector(d, 4.5).add(v3(0, 1.15, 0)); camera.lookAt(f.pos.x, .72, f.pos.z); camera.updateProjectionMatrix(); camera.updateMatrixWorld(); renderer.shadowMap.needsUpdate = true;
    composer.render(); out.getContext("2d").drawImage(canvas, 0, 0, w, h);
  } finally { resize(); Object.assign(cam, { fovT: kept.fovT, k: kept.k, keep: kept.keep, follow: kept.follow }); cam.posT.copy(kept.posT); cam.lookT.copy(kept.lookT); updateCamera(0); }
  return out;
}

/* ---------- frame ---------- */
function frame(now) {
  if (!running) return; requestAnimationFrame(frame);
  const raw = Math.min(.05, (now - last) / 1000); last = now; if (G.manual) return;
  let k = 1; if (G.hold > 0) { G.hold -= raw; k = .04; } else if (G.slow > 0) { G.slow -= raw; k = .35; }
  if (mode === "fight") k *= pacing;
  step(raw * k, raw);
  pace(now);
}
function step(dt, raw = dt) {
  G.time += dt; G.dim += (G.dimT - G.dim) * Math.min(1, raw * 6); G.warpK = (G.warpK || 0) + ((G.warp || 0) - (G.warpK || 0)) * Math.min(1, raw * 3.5);
  for (let i = 0; i < G.timers.length; i++) { const t = G.timers[i]; t.tick?.(); if (G.time >= t.at) { G.timers.splice(i--, 1); t.res(); } }
  for (const f of fighters) { f.update(dt); if (f.wardHit) f.wardHit.value *= Math.exp(-dt * 5); }
  for (const g of giants) { g.follow?.(dt); g.update(dt); } if (giants.some(g => g.dead)) giants = giants.filter(g => !g.dead);
  if (scene.fog) World.update(dt, G.time, G.dim, fx, () => { if (G.dim < .1) sfx("thunder", .3); }); fx.update(dt); updateCamera(raw);
  if (warp) { warp.enabled = G.warpK > .01; warp.uniforms.uK.value = G.warpK; warp.uniforms.uT.value = G.time; }
  G.lines = Math.max(0, (G.lines || 0) - raw * 2.6); G.ink = Math.max(0, (G.ink || 0) - raw);
  G.paperK = (G.paperK || 0) + clamp((G.paper || 0) - (G.paperK || 0), -raw * 2.2, raw * 1.9);
  if (ink) { ink.enabled = G.lines > .02 || G.ink > 0 || G.paperK > .01; ink.uniforms.uP.value = G.paperK; if (ink.enabled) { const p = (G.aim ? tmpV.copy(G.aim) : tmpV.set(0, 1.2, 0)).project(camera), u = ink.uniforms; u.uAim.value.set(p.x * .5 + .5, p.y * .5 + .5); u.uK.value = Math.min(1, G.lines * 1.4); u.uInk.value = G.ink > 0 ? 1 : 0; u.uT.value = Math.floor(G.time * 24); u.uAspect.value = camera.aspect; } }
  const t = selectable ? (hovered && selectable.includes(hovered.side) ? hovered : target && bySide(target)) : null;
  if (targetRing) { targetRing.visible = !!t && t.hp > 0; if (t) { targetRing.position.set(t.pos.x, .045, t.pos.z); targetRing.scale.setScalar(1 + .06 * Math.sin(G.time * 6)); } }
  if (cut && (cut.t += dt) > cut.d) cut = null;
  if (quality === 1 && (G.odd = !G.odd)) renderer.shadowMap.needsUpdate = true; // shadows at half the pace
  if (!G.blind) { composer.render(); if (cut) drawCut(); keepBuilt(); }
}
// Keeps the picture fluid: first fewer pixels, then fewer effects. Loading and hidden tabs do not count.
const clock = { at: 0, n: 0, sum: 0, wait: 40, roof: 1, calm: 0 };
function pace(now) {
  const d = now - clock.at; clock.at = now; if (d > 250 || document.hidden) return; if (clock.wait > 0) { clock.wait--; return; } clock.n++; clock.sum += d; if (clock.sum < 700 || clock.n < 12) return;
  const ms = clock.sum / clock.n; clock.n = clock.sum = 0; const floor = quality ? .74 : .55;
  if (ms > 23) { clock.calm = 0; if (sharp > floor) { clock.roof = sharp - .04; sharp = Math.max(floor, sharp * Math.max(.8, Math.sqrt(19 / ms))); clock.wait = 8; resize(); } else if (quality > 0) { quality -= ms > 55 && quality > 1 ? 2 : 1; sharp = clock.roof = 1; clock.wait = 30; applyQuality(); try { localStorage.setItem("koda-auto", quality); } catch { /* storage blocked */ } } }
  else if (ms < 18 && sharp < clock.roof && ++clock.calm > 9) { clock.calm = 0; sharp = Math.min(clock.roof, sharp + .06); clock.wait = 8; resize(); }
}
// Which level a machine starts with: small graphics chips begin low and stay fluid
function guess() {
  let q = null; try { q = localStorage.getItem("koda-auto"); } catch { /* storage blocked */ } if (q !== null) return clamp(+q, 0, 4);
  const gl = renderer.getContext(), x = gl.getExtension("WEBGL_debug_renderer_info"), n = x ? String(gl.getParameter(x.UNMASKED_RENDERER_WEBGL)) : ""; if (/swiftshader|llvmpipe|basic render/i.test(n)) return 0;
  return /intel(?!.*arc)|radeon(\(tm\))? (graphics|vega|[0-9]{3}m\b)|mali|adreno|powervr/i.test(n) ? 1 : /rtx|radeon rx [6-9]\d{3}|arc\W+b\d/i.test(n) ? 4 : 3;
}
// 4 strong graphics card, 3 desktop, 2 modest desktop, 1 phone or small graphics chip, 0 whatever still runs
function applyQuality() {
  const lite = quality < 2; fx.low = lite; bloom.enabled = quality > 0; edges.enabled = lite; World.shadows([0, 1024, 2048, 2048, 4096][quality]); World.detail(quality); fx.lights.forEach((l, i) => { l.visible = !lite || !i; }); renderer.shadowMap.autoUpdate = !lite; renderer.shadowMap.needsUpdate = true;
  composer.renderTarget1.samples = 0; const ultra = quality > 3, n = [0, 0, 2, 4, 4][quality], t = composer.renderTarget2; if (t.samples !== n || !t.depthTexture) { t.samples = n; t.dispose(); t.depthTexture?.dispose(); t.depthTexture = new THREE.DepthTexture(t.width, t.height, THREE.FloatType); } pen.u.tDepth.value = t.depthTexture; glass.enabled = ultra; glass.depth.value = t.depthTexture; parts.ultra = ultra;
  parts.lite = lite; const all = new Set([propMat, iceMat]); scene.traverse(o => { if (o.material?.userData?.u) all.add(o.material); }); for (const m of all) if (!!m.defines.LITE !== lite || !!m.defines.ULTRA !== ultra) { if (lite) m.defines.LITE = 1; else delete m.defines.LITE; if (ultra) m.defines.ULTRA = 1; else delete m.defines.ULTRA; m.needsUpdate = true; }
  resize();
}
// The best level draws larger than the screen and shrinks the picture
function resize() {
  if (!wrap || !renderer) return; const w = wrap.clientWidth, h = wrap.clientHeight; if (!w || !h) return;
  const dpr = window.devicePixelRatio || 1, pr = (quality > 3 ? Math.max(1, Math.min(dpr * 1.5, Math.sqrt(8.3e6 / (w * h)))) : Math.min(dpr, [1, 1.6, 1.5, 2][quality])) * sharp; renderer.setPixelRatio(pr); renderer.setSize(w, h, false); composer.setPixelRatio(pr); composer.setSize(w, h); edges.uniforms.uPx.value.set(1 / (w * pr), 1 / (h * pr)); { const wide = Math.max(1, pr / dpr); crisp.uniforms.uPx.value.set(wide / (w * pr), wide / (h * pr)); }
  camera.aspect = w / h; camera.updateProjectionMatrix(); if (mode !== "none" && !G.active?.busy) wide();
  if (running && !G.blind) composer.render(); // a new size clears the picture
}
const ray = new THREE.Raycaster(), ndc = new THREE.Vector2();
function pickAt(e) {
  const r = canvas.getBoundingClientRect(); ndc.set((e.clientX - r.left) / r.width * 2 - 1, -((e.clientY - r.top) / r.height * 2 - 1)); ray.setFromCamera(ndc, camera);
  let best = null, bd = .75; for (const f of fighters) { if (f.hp <= 0) continue; const d = ray.ray.distanceSqToSegment(f.pos, f.pos.clone().setY(1.8 * f.scale)); if (Math.sqrt(d) < bd) { bd = Math.sqrt(d); best = f; } } return best;
}

// Leaving in the middle of a technique cancels it; that is not an error
addEventListener("unhandledrejection", e => { if (e.reason === ABORT) e.preventDefault(); });
window.KodaEngine = {
  load, snap, sfx, isMuted, setMuted, get speed() { return pacing; }, setSpeed(v) { pacing = v; }, setup, showcase, frameShow, playEvents, loadLook, expect(a) { guest = a || null; if (a) loadLook({ ...a.look, pet: "" }).catch(() => {}); },
  mount(el) {
    wrap = el; canvas = document.createElement("canvas"); canvas.setAttribute("aria-label", "Battle stage"); const mk = c => { const d = document.createElement("div"); d.className = c; return d; };
    overlay = mk("overlay"); bars = mk("bars"); titleEl = mk("techtitle"); flashEl = mk("flash"); bannerEl = mk("banner"); el.prepend(canvas, bars, flashEl, overlay, titleEl, bannerEl);
    renderer = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: "high-performance" }); renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.16; renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFShadowMap;
    scene = new THREE.Scene(); camera = new THREE.PerspectiveCamera(34, 2, .1, 400); World.lights(scene, renderer);
    const small = matchMedia("(pointer: coarse)").matches && Math.min(screen.width, screen.height) < 900, ask = new URLSearchParams(location.search).get("q");
    quality = ask !== null ? clamp(+ask, 0, 4) : small ? Math.min(1, guess()) : guess(); parts.lite = quality < 2; parts.ultra = quality > 3;
    fx = new Effects(scene, camera, G);
    const rt = new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, samples: 0 }); composer = new EffectComposer(renderer, rt); composer.addPass(new RenderPass(scene, camera)); pen = new Lines(camera); composer.addPass(pen); glass = new Lens(camera, null); glass.enabled = false; composer.addPass(glass);
    { const draw = composer.render.bind(composer); composer.render = () => { composer.writeBuffer = composer.renderTarget1; composer.readBuffer = composer.renderTarget2; draw(); }; } // the scene always lands in the target with smooth edges
    warp = new ShaderPass({ uniforms: { tDiffuse: { value: null }, uK: { value: 0 }, uT: { value: 0 } }, vertexShader: "varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }",
      fragmentShader: `uniform sampler2D tDiffuse; uniform float uK, uT; varying vec2 vUv; void main(){ vec2 p = vUv - .5; float r = length(p); vec2 o = p * sin(r * 26. - uT * 4.) * .010 + vec2(sin(p.y * 17. + uT * 2.), cos(p.x * 14. - uT * 1.7)) * .0045; vec2 u = vUv + o * uK; vec2 s = p * .010 * uK;
        vec3 c = vec3(texture2D(tDiffuse, u + s).r, texture2D(tDiffuse, u).g, texture2D(tDiffuse, u - s).b); float l = dot(c, vec3(.3, .55, .15)); c = mix(c, vec3(l * 1.25, l * .30, l * .32) + c * vec3(.35, .12, .12), uK * .62); c *= 1. - uK * smoothstep(.25, .75, r) * .8; gl_FragColor = vec4(c, 1.); }` }); warp.enabled = false; composer.addPass(warp);
    bloom = new UnrealBloomPass(new THREE.Vector2(256, 256), .30, .55, 1.0); composer.addPass(bloom);
    { const m = bloom.materialHighPassFilter, line = "vec4 texel = texture2D( tDiffuse, vUv );"; if (m?.fragmentShader.includes(line)) m.fragmentShader = m.fragmentShader.replace(line, line + " if (!(texel.r + texel.g + texel.b < 3e4)) texel = vec4(0.); texel.rgb = min(texel.rgb, vec3(40.));"); } // one invalid pixel must not black out the glow
    composer.addPass(new OutputPass());
    ink = new ShaderPass({ uniforms: { tDiffuse: { value: null }, uK: { value: 0 }, uInk: { value: 0 }, uP: { value: 0 }, uT: { value: 0 }, uAspect: { value: 1 }, uAim: { value: new THREE.Vector2(.5, .5) } }, vertexShader: "varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }",
      fragmentShader: `uniform sampler2D tDiffuse; uniform float uK, uInk, uT, uAspect, uP; uniform vec2 uAim; varying vec2 vUv; float h(float n){ return fract(sin(n * 91.17 + uT * 3.71) * 43758.5); }
      void main(){ vec2 p = (vUv - uAim) * vec2(uAspect, 1.); float r = length(p), a = (atan(p.y, p.x) / 6.2832 + .5) * 110., id = floor(a), f = abs(fract(a) - .5) * 2., k = h(id), at = .36 + .34 * h(id + 7.);
        float l = step(.52, k) * smoothstep(at, at + .5, r) * smoothstep(1., .55, f + (1. - smoothstep(at, at + .7, r)) * .8); vec3 c = texture2D(tDiffuse, vUv).rgb;
        if (uP > .01) { // brush and paper; only blood-red things keep their colour
          vec2 q = vec2(vUv.x * uAspect, vUv.y); float wob = sin(q.x * 9. + sin(q.y * 7.) * 1.7) * .05 + sin(q.y * 23. + q.x * 11.) * .025, wet = r + wob, on_ = smoothstep(uP * 2.1, uP * 2.1 - .16, wet), rim = exp(-pow((wet - uP * 2.1 + .10) / .05, 2.)) * step(uP, .97);
          vec2 e = vec2(.0013 / uAspect * 1.6, .0021); float g = dot(c, vec3(.3, .59, .11)), g1 = dot(texture2D(tDiffuse, vUv + vec2(e.x, 0.)).rgb, vec3(.3, .59, .11)), g2 = dot(texture2D(tDiffuse, vUv + vec2(0., e.y)).rgb, vec3(.3, .59, .11)); float edge = smoothstep(.035, .13, (abs(g - g1) + abs(g - g2)) / (.35 + g));
          float grain = h(floor(q.x * 420.)) * .5 + h(floor(q.y * 380.) + 9.) * .5; vec3 paper = vec3(.945, .915, .850) - grain * .035; float shade = smoothstep(.42, .06, g) * .34 + smoothstep(.075, .03, g) * .62; float red = smoothstep(.10, .26, c.r - max(c.g, c.b) * 1.35);
          vec3 k = mix(paper, vec3(.055, .045, .06), clamp(shade + edge * .75, 0., .97)); k = mix(k, mix(vec3(.72, .10, .09), vec3(.32, .03, .04), smoothstep(.5, .1, c.r)), red * .85); c = mix(c, k, on_); c = mix(c, vec3(.05, .04, .06), rim * .85); }
        if (uInk > .5) { vec2 e = vec2(.0016, .0016 * uAspect); vec3 L3 = vec3(.3, .59, .11), wide_ = c, wx = vec3(0.), wy = vec3(0.); for (int i = 0; i < 12; i++) { float q = float(i) * 2.4, w = .0062 * sqrt((float(i) + .5) / 12.); vec2 o = vec2(cos(q), sin(q) * uAspect) * w; wide_ += texture2D(tDiffuse, vUv + o).rgb; wx += texture2D(tDiffuse, vUv + o + vec2(e.x * 2., 0.)).rgb; wy += texture2D(tDiffuse, vUv + o + vec2(0., e.y * 2.)).rgb; } /* broad strokes, no pine needles */ float g = dot(wide_ / 13., L3), gx = dot(wx / 12., L3), gy = dot(wy / 12., L3); float v = smoothstep(.50, .56, g + .32 * smoothstep(.55, .0, r)); v = mix(v, 1. - v, smoothstep(.06, .13, abs(g - gx) + abs(g - gy))); c = mix(vec3(.03, .02, .04), vec3(.98, .96, .93), max(v, l)); c = mix(c, vec3(.78, .06, .07), (1. - v) * smoothstep(.20, .0, r)); }
        else c = mix(c, vec3(1.), l * uK * .55); gl_FragColor = vec4(c, 1.); }` }); ink.enabled = false; composer.addPass(ink);
    // Smooth edges for small graphics chips: a look at the neighbours instead of four times the pixels
    edges = new ShaderPass({ uniforms: { tDiffuse: { value: null }, uPx: { value: new THREE.Vector2(1, 1) } }, vertexShader: "varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }",
      fragmentShader: `uniform sampler2D tDiffuse; uniform vec2 uPx; varying vec2 vUv; const vec3 L = vec3(.299, .587, .114);
      void main(){ vec4 m = texture2D(tDiffuse, vUv); float M = dot(m.rgb, L), a = dot(texture2D(tDiffuse, vUv + vec2(-.5, -.5) * uPx).rgb, L), b = dot(texture2D(tDiffuse, vUv + vec2(.5, -.5) * uPx).rgb, L), c = dot(texture2D(tDiffuse, vUv + vec2(-.5, .5) * uPx).rgb, L), d = dot(texture2D(tDiffuse, vUv + vec2(.5, .5) * uPx).rgb, L);
        float lo = min(M, min(min(a, b), min(c, d))), hi = max(M, max(max(a, b), max(c, d))); if (hi - lo < max(.035, hi * .10)) { gl_FragColor = m; return; }
        vec2 g = vec2(-((a + b) - (c + d)), (a + c) - (b + d)); float k = 1. / (min(abs(g.x), abs(g.y)) + max((a + b + c + d) * .03125, .0078)); g = clamp(g * k, vec2(-6.), vec2(6.)) * uPx;
        vec3 A = .5 * (texture2D(tDiffuse, vUv - g * .1667).rgb + texture2D(tDiffuse, vUv + g * .1667).rgb), B = A * .5 + .25 * (texture2D(tDiffuse, vUv - g * .5).rgb + texture2D(tDiffuse, vUv + g * .5).rgb); float l = dot(B, L); gl_FragColor = vec4(l < lo || l > hi ? A : B, 1.); }` }); composer.addPass(edges);
    // The last look: every edge a little crisper where there is room for it, colours a little fuller
    crisp = new ShaderPass({ uniforms: { tDiffuse: { value: null }, uPx: { value: new THREE.Vector2(1, 1) }, uK: { value: 1 } }, vertexShader: "varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }",
      fragmentShader: `uniform sampler2D tDiffuse; uniform vec2 uPx; uniform float uK; varying vec2 vUv;
      void main(){ vec3 c = texture2D(tDiffuse, vUv).rgb, n = texture2D(tDiffuse, vUv + vec2(0., uPx.y)).rgb, s = texture2D(tDiffuse, vUv - vec2(0., uPx.y)).rgb, e = texture2D(tDiffuse, vUv + vec2(uPx.x, 0.)).rgb, w = texture2D(tDiffuse, vUv - vec2(uPx.x, 0.)).rgb;
        vec3 lo = min(c, min(min(n, s), min(e, w))), hi = max(c, max(max(n, s), max(e, w))), k = -sqrt(clamp(min(lo, 1. - hi) / max(hi, vec3(1e-3)), 0., 1.)) * .135 * uK; float g = min(k.r, min(k.g, k.b)); c = clamp((c + (n + s + e + w) * g) / (1. + 4. * g), 0., 1.);
        float l = dot(c, vec3(.3, .59, .11)); c = max(vec3(0.), mix(vec3(l), c, 1.10)); c = mix(c, c * c * (3. - 2. * c), .16); gl_FragColor = vec4(c, 1.); }` }); composer.addPass(crisp);
    applyQuality(); new ResizeObserver(resize).observe(el); resize();
    let grab = null; canvas.addEventListener("pointerdown", e => { if (mode === "show") { grab = { x: e.clientX, t: cam.turn }; canvas.setPointerCapture(e.pointerId); } });
    canvas.addEventListener("pointermove", e => { if (grab && fighters[0]) { cam.turn = grab.t + (e.clientX - grab.x) * .011; fighters[0].yawT = cam.turn; } }); for (const k of ["pointerup", "pointercancel"]) canvas.addEventListener(k, () => { grab = null; });
    canvas.addEventListener("pointermove", e => { hovered = selectable ? pickAt(e) : null; canvas.style.cursor = hovered && selectable.includes(hovered.side) ? "pointer" : ""; });
    canvas.addEventListener("click", e => { if (!selectable) return; const f = pickAt(e); if (f && selectable.includes(f.side)) hooks.target(f.side); });
  },
  setHooks(h) { hooks = { ...hooks, ...h }; },
  setSelectable(s) { selectable = s; if (!s) { hovered = null; canvas.style.cursor = ""; } },
  setTarget(s) { target = s; },
  setInset(i) { Object.assign(inset, { top: 0, bottom: 0, left: 0, right: 0, firm: false, hold: false }, i); if (!inset.hold && mode !== "none" && !G.active?.busy) wide(); },
  get quality() { return quality; }, setQuality(q) { quality = clamp(q, 0, 4); sharp = clock.roof = 1; clock.wait = 40; applyQuality(); },
  banner, preload: (ids = []) => Promise.all([World.skyOf("crimson"), ...[["warlord", "warlord"], ["ashcolossus", "colossus"], ["dawnguardian", "dawn"], ["golem", "golem"]].filter(([id]) => ids.includes(id)).map(([, k]) => loadLook(SPIRITS[k].look)), ...(ids.includes("hourglass") || ids.includes("mirroreye") ? [part("relics")] : []), ...[["tidewyrm", "wyrm"], ["thunderhawk", "hawk"], ["viperkiss", "viper"], ["umbrella", "paper"], ["skydrums", "sky"], ["lastbell", "temple"], ["dawnbow", "dawnbow"], ["koiascent", "carp"], ["bamboosea", "grove"], ["magmajaws", "maw"]].filter(([id]) => ids.includes(id)).map(([, f]) => part(f)), ...[...new Set(ids.flatMap(id => NEEDS[id] || []))].map(f => part("a_" + f))]).catch(() => {}),
  flushed: () => chain,
  start() { if (!running) { running = true; last = performance.now(); requestAnimationFrame(frame); } resize(); },
  stop() { running = false; },
  get fighters() { return fighters; }, bySide,
  // for screenshots and tests: advance time by hand
  _debug: { step, G, cam, get renderer() { return renderer; }, get composer() { return composer; }, get fighters() { return fighters; }, get fx() { return fx; }, get camera() { return camera; }, render: () => composer.render(), info: () => renderer.info.render, World, wide, closeup, ctx, get scene() { return scene; }, get assets() { return assets; }, clone: cloneSkinned },
};
