// The companions: fur, a small skeleton moved by rules instead of clips, and what each one does in a fight.
import * as THREE from "./vendor/three.module.js";
import { part, surfaceMaterial, quality, wind } from "./look.js";
import { NOISE } from "./fx.js";

const v3 = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z), rnd = (a, b) => a + Math.random() * (b - a), clamp = (v, a, b) => Math.min(b, Math.max(a, v)), ease = t => t * t * (3 - 2 * t);
const DRAWN = true; // no single hairs in a drawing: the coat is one clean shape
const WHITE = new THREE.Color(1, 1, 1), T = { a: v3(), b: v3(), c: v3(), q: new THREE.Quaternion() };
/* len: fur length in metres, cells: strands per metre, kind: how it moves, pace: metres a second it likes to run at */
const KIND = {
  cat: { kind: "quad", len: .060, cells: 300, pace: 5.5, stride: 1.05 }, fox: { kind: "quad", len: .080, cells: 330, pace: 7.5, stride: 1.12 }, lion: { kind: "quad", len: .085, cells: 300, pace: 6, stride: 1.4 }, hare: { kind: "hare", len: .070, cells: 330, pace: 6.5 }, wolf: { kind: "quad", len: .105, cells: 200, pace: 7, stride: 1.9 },
  dragon: { kind: "quad", wings: true, pace: 5, stride: 1.1, tint: "#ff8a3a" }, toad: { kind: "toad", pace: 3.2 }, turtle: { kind: "turtle", len: .05, cells: 260, pace: .8 },
  crow: { kind: "bird", len: .030, cells: 200, pace: 6 }, owl: { kind: "bird", len: .040, cells: 190, pace: 4.6 },
};
// how big they stand beside their owner
const SIZE = { cat: .80, fox: .72, lion: .72, hare: .74, wolf: .70, dragon: .74, toad: .74, turtle: .74, crow: .86, owl: .82 };
export const PETS = Object.keys(KIND);
export const petFile = id => part("pet_" + id);

/* ---------- fur: the skin again and again, a little further out each time, with holes between the hairs ---------- */
function furry(g, layers) {
  const n = g.attributes.position.count, out = new THREE.BufferGeometry(), I = g.index.array, ix = new Uint32Array(I.length * layers), at = new Float32Array(n * layers);
  for (const [k, a] of Object.entries(g.attributes)) { const arr = new a.array.constructor(a.array.length * layers); for (let l = 0; l < layers; l++) arr.set(a.array, l * a.array.length); out.setAttribute(k, new THREE.BufferAttribute(arr, a.itemSize, a.normalized)); }
  for (let l = 0; l < layers; l++) { at.fill(l / (layers - 1), l * n, (l + 1) * n); for (let i = 0; i < I.length; i++) ix[l * I.length + i] = I[i] + l * n; }
  out.setAttribute("aLayer", new THREE.BufferAttribute(at, 1)); out.setIndex(new THREE.BufferAttribute(ix, 1)); return out;
}
function furMaterial(k) {
  const m = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: .82, metalness: 0, side: THREE.FrontSide }), u = m.userData.u = { uLen: { value: k.len || 0 }, uCells: { value: k.cells || 200 }, uWind: wind, uSway: { value: v3() }, uRoot: { value: v3(...(k.root || [0, 0, 0])) }, uFlash: { value: new THREE.Color(0, 0, 0) }, uGone: { value: 0 } };
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, u);
    s.vertexShader = s.vertexShader.replace("#include <common>", "#include <common>\nattribute float aLayer; uniform float uLen, uWind; uniform vec3 uRoot; uniform vec3 uSway; varying vec3 vRest, vRestN; varying float vLayer, vFur;")
      .replace("#include <color_vertex>", "vColor = vec4(color.rgb * color.rgb, 1.);")
      .replace("#include <begin_vertex>", `#include <begin_vertex>
        vRest = position; vRestN = normal; vLayer = aLayer; vFur = uv.x;
        { float L = uLen * uv.x, b = aLayer * aLayer; transformed += normal * L * aLayer * (1. - .30 * b); vec3 comb = vec3(0., -.42, -.85) + uSway + vec3(.10 * sin(uWind * 2.1 + position.z * 9.), 0., .10 * sin(uWind * 1.7 + position.y * 11.)); if (uv.y > .01) comb = mix(comb, normalize(position - uRoot) + .12 * sin(uWind * 2. + position.x * 14.) * vec3(position.y, -position.x, 0.), uv.y); transformed += (comb - normal * dot(comb, normal)) * L * b * .80; }`)
      .replace("#include <uv_vertex>", "");
    s.fragmentShader = s.fragmentShader.replace("#include <common>", `#include <common>
        uniform float uCells, uGone; uniform vec3 uFlash; varying vec3 vRest, vRestN; varying float vLayer, vFur;
        float hsh(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }`)
      .replace("#include <color_fragment>", `
        vec3 an = abs(vRestN); vec2 q = (an.x > an.y && an.x > an.z ? vRest.zy : an.y > an.z ? vRest.xz : vRest.xy) * uCells; vec2 id = floor(q), f = fract(q) - .5; float h = hsh(id), h2 = hsh(id + 17.);
        if (uGone > 0. && hsh(id * .37) < uGone) discard;
        if (vLayer > .001) { if (vFur < .03) discard; f += (vec2(h2, hsh(id + 5.)) - .5) * .45; float top = .40 + .60 * h; if (length(f) > .66 * (1. - vLayer / top)) discard; }
        float root = mix(1., mix(.50, 1.12, smoothstep(0., .8, vLayer)), smoothstep(.02, .14, vFur));
        diffuseColor.rgb = vColor.rgb * root * (.84 + .32 * h2);`)
      .replace("#include <opaque_fragment>", `float ndv = clamp(dot(normalize(vViewPosition), normal), 0., 1.); outgoingLight += diffuseColor.rgb * (reflectedLight.directDiffuse * .7 + reflectedLight.indirectDiffuse) * pow(1. - ndv, 2.5) * (.5 + vLayer) + uFlash * (.04 + pow(1. - ndv, 2.));
        #include <opaque_fragment>`);
  };
  m.customProgramCacheKey = () => "koda-fur"; return m;
}

/* ---------- a likeness: the skin only, made of ash, light or water. c is its edge, b its body ---------- */
const spectre = ({ c, b, solid = 0, sharp = 1.7 }) => new THREE.ShaderMaterial({ transparent: true, uniforms: { uC: { value: new THREE.Color(c) }, uB: { value: new THREE.Color(b) }, uA: { value: 1 }, uT: { value: Math.random() * 20 }, uGone: { value: 0 }, uSolid: { value: solid }, uSharp: { value: sharp } },
  vertexShader: `#include <common>
    #include <skinning_pars_vertex>
    varying vec3 vN, vV, vR;
    void main(){
      #include <beginnormal_vertex>
      #include <skinbase_vertex>
      #include <skinnormal_vertex>
      #include <begin_vertex>
      #include <skinning_vertex>
      vR = position; vec4 q = modelViewMatrix * vec4(transformed, 1.); vN = normalMatrix * objectNormal; vV = -q.xyz; gl_Position = projectionMatrix * q; }`,
  fragmentShader: NOISE + `varying vec3 vN, vV, vR; uniform vec3 uC, uB; uniform float uA, uT, uGone, uSolid, uSharp;
    void main(){ float f = 1. - abs(dot(normalize(vN), normalize(vV))), rim = pow(f, uSharp), n = sn(vR * 9. - vec3(0., uT * 1.3, -uT * .5)), left = .5 + .5 * sn(vR * 13. + 4.) - uGone * 1.12 + .06; if (left < 0.) discard;
      float burn = uGone > .01 ? smoothstep(.16, 0., left) : 0.; vec3 c = mix(uB, uC, clamp(rim * .9 + .16 * n, 0., 1.)) + uC * (rim * .75 + burn * 1.05 + .10 * max(0., n)); gl_FragColor = vec4(c, clamp(max(uSolid, .26) + rim * .85 + .14 * n + burn, 0., 1.) * uA); }` });

/* ---------- the animal ---------- */
export class Pet {
  /* env: scene, fx, sfx, wait (all from the engine) */
  static async make(id, env) { const g = await petFile(id); return new Pet(id, g, env); }
  // as: { c, b, solid } makes a likeness of it instead of the animal itself
  constructor(id, g, env, as = null) {
    const K = this.K = KIND[id]; Object.assign(this, { id, env, geo: g, as }); this.root = new THREE.Group(); this.body = new THREE.Group(); this.root.add(this.body); if (!as) this.root.scale.setScalar(SIZE[id] || 1);
    this.b = {}; this.rest = {}; const list = [], byName = {};
    for (const [n, p, x, y, z] of g.userData.head.bones) { const b = new THREE.Bone(); b.name = n; const P = byName[p]; b.position.set(x, y, z); if (P) { b.position.sub(P.at); P.b.add(b); } else this.body.add(b); byName[n] = { b, at: v3(x, y, z) }; this.b[n] = b; this.rest[n] = b.position.clone(); list.push(b); }
    this.at = Object.fromEntries(Object.entries(byName).map(([n, o]) => [n, o.at])); this.body.updateMatrixWorld(true); const skel = this.skel = new THREE.Skeleton(list);
    this.hide = as ? spectre(as) : surfaceMaterial({ scale: 16, drawn: true }); this.mats = [this.hide]; this.mesh = {};
    for (const geo of g.userData.all) {
      const N = geo.attributes.normal; if (!geo.userData.sound) { geo.userData.sound = true; for (let i = 0; i < N.count; i++) if (Math.abs(N.getX(i)) + Math.abs(N.getY(i)) + Math.abs(N.getZ(i)) < .1) N.setXYZ(i, 0, 1, 0); } // folded skin at the tip of a tail has no direction of its own
      let G = geo, M = this.hide; if (geo.name === "body" && K.len && !as && !DRAWN) { G = furry(geo, quality.lite ? 7 : Math.max(9, Math.min(16, Math.round(1.1e6 / (geo.index.count / 3))))); M = this.fur = furMaterial({ ...K, root: g.userData.head.root }); this.mats.push(M); this.own = G; }
      const m = new THREE.SkinnedMesh(G, M); m.bind(skel, new THREE.Matrix4()); m.frustumCulled = false; m.receiveShadow = !as; if (as) m.renderOrder = 8; this.body.add(m); this.mesh[geo.name] = m;
      if (G !== geo) { const s = new THREE.SkinnedMesh(geo, new THREE.MeshBasicMaterial({ colorWrite: false, depthWrite: false })); s.bind(skel, new THREE.Matrix4()); s.frustumCulled = false; s.castShadow = true; this.mats.push(s.material); this.body.add(s); } else m.castShadow = !as || as.solid > .5; // sixteen coats of fur need only one shadow
    }
    this.size = this.at.head?.y || .4; this.reach = (this.at.head?.z || .2) + (K.kind === "bird" ? .10 : .16); env.scene.add(this.root); // reach: from the middle of the body to the nose
    Object.assign(this, { yaw: 0, yawT: 0, speed: 0, phase: Math.random() * 9, t: Math.random() * 20, fly: 0, flyT: 0, look: v3(), gaze: { x: 0, y: 0 }, blink: rnd(1, 4), habit: rnd(3, 9), act_: null, down: 0, joy: 0, flap: 0, hop: 0, pose: {}, v: v3(), last: v3(), sway: v3(), open: 0, bite: 0, tense: 0 });
    this.air(0);
  }
  get pos() { return this.root.position; }
  head(out = v3()) { return this.b.head.getWorldPosition(out); }
  mouth(out = v3()) { return out.set(0, 0, this.K.kind === "bird" ? .10 : this.id === "dragon" ? .20 : .16).applyMatrix4(this.b.head.matrixWorld); }
  air(v) { if (this.mesh.wings) { this.mesh.wings.visible = v > .08; this.mesh.folded.visible = v <= .08; } }
  face(p) { const x = p.x - this.pos.x, z = p.z - this.pos.z; if (x * x + z * z > 1e-4) this.yawT = Math.atan2(x, z); }
  // Travels to a place on foot or in the air. arc lifts the path.
  go(to, { speed = this.K.pace, arc = 0, turn = true, curve = u => u } = {}) {
    if (turn) this.face(to); const a = this.pos.clone(), d = Math.max(.12, a.distanceTo(to) / speed); this.way?.res(); return new Promise(res => { this.way = { a, b: to.clone(), d, t: 0, arc, curve, res, turn, bow: this.around(a, to) }; });
  }
  // Who stands in the way is passed at the side: where the path bends, which way and how far
  around(a, b) {
    const dx = b.x - a.x, dz = b.z - a.z, L = Math.hypot(dx, dz), out = []; if (L < .4) return out; const need = .40 + .30 * this.size;
    for (const f of this.others?.() || []) {
      if (!f.root.visible) continue; const x = f.pos.x - a.x, z = f.pos.z - a.z, u = (x * dx + z * dz) / (L * L); if (u < .04 || u > .97 || a.y + (b.y - a.y) * u > 1.7) continue; const side = (x * dz - z * dx) / L, far = Math.abs(side); if (far >= need || Math.hypot(b.x - f.pos.x, b.z - f.pos.z) < need * .9 && u > .8) continue;
      const s = side >= 0 ? -1 : 1; out.push({ u, w0: Math.min(u, 1.5 / L), w1: Math.min(1 - u, 1.5 / L), x: s * dz / L * (need - far), z: -s * dx / L * (need - far) });
    }
    return out;
  }
  place(p, yaw) { this.pos.copy(p); this.last.copy(p); this.yaw = this.yawT = yaw; }

  update(dt, { see = null, still = false, down = false, joy = false } = {}) {
    if (dt <= 0) return; this.t += dt; const W = this.way, B = this.b, t = this.t;
    if (W) { W.t += dt; const u = clamp(W.t / W.d, 0, 1), e = W.curve(u); this.pos.lerpVectors(W.a, W.b, e); this.pos.y += W.arc * 4 * u * (1 - u); for (const q of W.bow) { const k = ease(clamp(1 - Math.abs(e - q.u) / (e < q.u ? q.w0 : q.w1), 0, 1)); this.pos.x += q.x * k; this.pos.z += q.z * k; } if (W.turn && W.bow.length && u < .95) { const x = this.pos.x - this.last.x, z = this.pos.z - this.last.z; if (x * x + z * z > 1e-6) this.yawT = Math.atan2(x, z); } if (u >= 1) { this.way = null; W.res(); } }
    this.v.subVectors(this.pos, this.last).divideScalar(dt); if (this.v.lengthSq() > 900) this.v.set(0, 0, 0); this.last.copy(this.pos); const fast = Math.hypot(this.v.x, this.v.z); this.speed += (fast - this.speed) * Math.min(1, dt * 14);
    let dy = this.yawT - this.yaw; dy = Math.atan2(Math.sin(dy), Math.cos(dy)); this.yaw += dy * (1 - Math.exp(-dt * (this.speed > 1 ? 14 : 7))); this.turning = dy; this.root.rotation.y = this.yaw + (this.spin || 0);
    this.fly += (this.flyT - this.fly) * Math.min(1, dt * 7); this.down += ((down ? 1 : 0) - this.down) * Math.min(1, dt * 3); this.joy += ((joy ? 1 : 0) - this.joy) * Math.min(1, dt * 4); this.tense += ((this.poised ? 1 : 0) - this.tense) * Math.min(1, dt * 12);
    for (const n in B) { B[n].rotation.set(0, 0, 0); B[n].position.copy(this.rest[n]); } this.body.position.set(0, 0, 0); this.body.rotation.set(0, 0, 0); B.eyeL.scale.set(1, 1, 1); B.eyeR.scale.set(1, 1, 1);
    // where it looks, in quick glances rather than one smooth turn
    if (see) { const c = Math.cos(this.yaw), s = Math.sin(this.yaw), h = this.head(T.a), x = see.x - h.x, y = see.y - h.y, z = see.z - h.z, X = x * c - z * s, Z = x * s + z * c; this.wantX = clamp(Math.atan2(X, Z), -1.1, 1.1); this.wantY = clamp(Math.atan2(y, Math.hypot(X, Z)), -.4, .7); if (Math.abs(Math.atan2(X, Z)) > 2.2) this.wantX *= .3; }
    if ((this.glance = (this.glance ?? 2) - dt) < 0) { this.aside = this.aside ? null : [rnd(-.9, .9), rnd(-.25, .35)]; this.glance = this.aside ? rnd(.5, 1.6) : rnd(2, 6); }
    const w = this.aside && this.speed < .5 && !this.busy ? this.aside : [this.wantX || 0, this.wantY || 0], q = this.K.kind === "bird" ? 22 : 9; if (this.K.kind !== "bird" || Math.abs(w[0] - this.gaze.x) + Math.abs(w[1] - this.gaze.y) > .16 || this.jerk > 0) { this.jerk = (this.jerk > 0 ? this.jerk : .22) - dt; this.gaze.x += (w[0] - this.gaze.x) * Math.min(1, dt * q); this.gaze.y += (w[1] - this.gaze.y) * Math.min(1, dt * q); }
    if ((this.blink -= dt) < 0) { if (this.blink < -.14) this.blink = rnd(1.4, 5); } const lid = this.blink < 0 ? Math.max(.08, Math.abs(this.blink + .07) / .07) : 1, low = Math.min(lid, 1 - .92 * (still ? 1 : this.down * .6)); B.eyeL.scale.y = B.eyeR.scale.y = low;
    this[this.K.kind](dt, t, B, still); this.air(this.fly);
    if (this.fur) { const c = Math.cos(this.yaw), s = Math.sin(this.yaw), u = this.fur.userData.u.uSway.value; T.b.set(-(this.v.x * c - this.v.z * s), -this.v.y * .7, -(this.v.x * s + this.v.z * c)).multiplyScalar(.10).clampLength(0, .8); this.sway.lerp(T.b, Math.min(1, dt * 8)); u.copy(this.sway); }
    const f = this.glow = Math.max(0, (this.glow || 0) - dt * 2.4); for (const m of this.mats) if (m.userData.u?.uFlash) m.userData.u.uFlash.value.copy(this.glowC || WHITE).multiplyScalar(f);
  }
  shine(c, k = 1) { this.glowC = new THREE.Color(c); this.glow = k; }

  /* ---------- four legs ---------- */
  quad(dt, t, B, still) {
    const k = this.size / .62, v = this.speed, run = clamp((v - 1.6) / 2.5, 0, 1), walk = clamp(v / .5, 0, 1), air = this.fly, wag = this.id === "wolf" ? .5 : 1; this.phase += dt * (v < .05 ? 0 : (v / this.K.stride) * Math.PI * 2 * (1 + .5 * (1 - run))); const p = this.phase;
    // breathing, and weight that shifts from leg to leg
    const br = Math.sin(t * (2.3 + run * 5)), idle = 1 - walk; B.chest.scale.set(1 + .014 * br, 1 + .012 * br, 1); B.hips.position.x += idle * .008 * k * Math.sin(t * .7); B.chest.rotation.z += idle * .02 * Math.sin(t * .7 + 1); B.neck.rotation.x += .03 * br * idle;
    // gait: a diagonal trot that turns into a bounding run
    const A = (.34 + .42 * run) * walk, legs = [["armA", "armB", "armC", "L", 0, 0], ["armA", "armB", "armC", "R", Math.PI, .55], ["legA", "legB", "legC", "L", Math.PI, Math.PI], ["legA", "legB", "legC", "R", 0, Math.PI + .5]];
    for (const [a, b, c, s, o1, o2] of legs) {
      const o = o1 * (1 - run) + o2 * run, sw = Math.sin(p + o), up = Math.max(0, Math.cos(p + o)) * walk, hind = a === "legA"; B[a + s].rotation.x += -A * sw * (hind ? .9 : 1) - up * (hind ? .35 : .15); B[b + s].rotation.x += up * (hind ? .85 : .95); B[c + s].rotation.x += -up * (hind ? .7 : -.55);
      if (hind && B["legD" + s]) B["legD" + s].rotation.x += up * .5 + A * sw * .6; else if (!hind) B[c + s].rotation.x += A * sw * .5;
      if (air > .02) { B[a + s].rotation.x += air * (hind ? .75 : .55); B[b + s].rotation.x += air * (hind ? -.35 : .7); }
    }
    this.body.position.y += walk * (Math.abs(Math.sin(p)) * .014 * (1 - run) + .055 * run * Math.max(0, Math.sin(p + .8))) * k; const g = Math.sin(p + .4) * run; B.hips.rotation.x += .16 * g; B.spine.rotation.x += -.10 * g; B.chest.rotation.x += -.13 * g; B.neck.rotation.x += .16 * g + .25 * run;
    B.spine.rotation.y += clamp(this.turning, -1, 1) * .22; B.chest.rotation.y += clamp(this.turning, -1, 1) * .22;
    // ready to spring: chest low, hips high, tail still
    if (this.tense > .01) { const z = this.tense; this.body.position.y -= .05 * k * z; this.body.rotation.x += .10 * z; for (const s of "LR") { B["armA" + s].rotation.x += -.42 * z; B["armB" + s].rotation.x += .55 * z; B["legA" + s].rotation.x += -.32 * z; B["legB" + s].rotation.x += .50 * z; B["legC" + s].rotation.x += -.30 * z; } B.neck.rotation.x += .20 * z; }
    // small habits while nothing happens
    if (idle > .9 && !this.busy && this.down < .1 && !still) { if ((this.habit -= dt) < 0) { this.act_ = { n: ["paw", "stretch", "shake", "sniff"][Math.random() * 4 | 0], t: 0, d: rnd(1.6, 2.6) }; this.habit = rnd(7, 15); } } else this.act_ = null;
    let headX = 0, headY = 0; const H = this.act_;
    if (H) { H.t += dt; const u = H.t / H.d, e = ease(clamp(Math.min(u, 1 - u) * 4, 0, 1)); if (u >= 1) this.act_ = null;
      if (H.n === "paw") { B.armAL.rotation.x += -1.15 * e; B.armBL.rotation.x += -.35 * e + .25 * Math.sin(H.t * 11) * e; B.armCL.rotation.x += 1.0 * e; headX = .55 * e + .12 * Math.sin(H.t * 11) * e; headY = .25 * e; B.chest.rotation.z += .05 * e; }
      else if (H.n === "stretch") { this.body.rotation.x += .20 * e; this.body.position.y -= .035 * k * e; for (const s of "LR") { B["armA" + s].rotation.x += -.85 * e; B["legA" + s].rotation.x += -.20 * e; } headX = -.45 * e; this.open = Math.max(this.open, e * .9); }
      else if (H.n === "shake") { const w = Math.sin(H.t * 34) * e; B.head.rotation.z += w * .34; B.neck.rotation.z += w * .16; B.chest.rotation.z += w * .10; for (const s of "LR") B["ear" + s].rotation.z += w * .5; }
      else { B.neck.rotation.x += .75 * e; headX = .25 * e + .05 * Math.sin(H.t * 16) * e; } }
    B.neck.rotation.y += this.gaze.x * .38; B.head.rotation.y += this.gaze.x * .55 + headY; B.neck.rotation.x += -this.gaze.y * .3; B.head.rotation.x += -this.gaze.y * .5 + headX + .02 * br; B.head.rotation.z += this.gaze.x * .10 + .05 * Math.sin(t * .9);
    B.head.rotation.x += -.30 * g * .6; if (this.bite > 0) { const w = Math.sin(this.t * 38) * this.bite; B.head.rotation.y += w * .5; B.neck.rotation.y += w * .25; this.bite = Math.max(0, this.bite - dt * 1.6); }
    this.open = Math.max(0, this.open - dt * 2.5); B.jaw.rotation.x += this.open * .55;
    this.howl = (this.howl || 0) + ((this.howlT || 0) - (this.howl || 0)) * Math.min(1, dt * 9); if (this.howl > .01) { const z = this.howl; B.neck.rotation.x += -.62 * z; B.head.rotation.x += -.80 * z + .03 * Math.sin(t * 24) * z; B.jaw.rotation.x += .34 * z; B.chest.rotation.x += -.12 * z; for (const s of "LR") B["ear" + s].rotation.x += -.7 * z; }
    if ((this.ear = (this.ear ?? 1) - dt) < -.18) { this.ear = rnd(.6, 3.5); this.earS = Math.random() < .5 ? "L" : "R"; } if (this.ear < 0) B["ear" + (this.earS || "L")].rotation.y += Math.sin(this.ear * 35) * .5; for (const s of "LR") B["ear" + s].rotation.x += -.55 * run - .35 * this.tense - .5 * this.down;
    const wave = this.id === "cat" ? 1.7 : this.id === "fox" ? 2.6 : 2.2; for (let i = 1; i <= 5; i++) { const T_ = B["tail" + i]; T_.rotation.y += wag * (.10 + .04 * i) * Math.sin(t * wave * (1 + this.joy * 3.2) - i * .75) * (1 - .6 * run) * (1 + this.joy) - clamp(this.turning, -1, 1) * .2; T_.rotation.x += .05 * Math.sin(t * 1.3 - i * .6) - .10 * run - .05 * this.tense + (this.id === "cat" ? .30 * run : 0) + .12 * this.down; }
    for (let i = 0; B[`fan${i}_0`]; i++) { const n = this.fans ??= Object.keys(B).filter(x => /^fan\d+_0$/.test(x)).length, a = n > 1 ? i / (n - 1) * 2 - 1 : 0, open = .5 * this.tense + .35 * this.joy + .10 * Math.sin(t * .8), back = .85 * run + .25 * walk + .55 * this.down; for (let j = 0; j < 3; j++) { const T_ = B[`fan${i}_${j}`], w = Math.sin(t * (1.5 + 2.5 * this.joy + 2 * run) - j * .85 + i * 1.3), w2 = Math.sin(t * 1.15 - j * .7 + i * 2.1); T_.rotation.z += -(a * open * .22) + w * (.035 + .030 * j) + a * back * .20; T_.rotation.x += -back * .42 * (j ? .55 : 1) + w2 * (.030 + .028 * j) + .10 * this.tense - clamp(this.v.y, -3, 3) * .05; T_.rotation.y += -clamp(this.turning, -1, 1) * .10; } }
    if (this.K.wings) { const f = Math.sin(this.flap += dt * (9 + 5 * air)), rest = 1 - air, br2 = .05 * Math.sin(t * 1.6); for (const [s, q] of [["L", 1], ["R", -1]]) { B["wingA" + s].rotation.z += q * (air * (.10 + .62 * f) + rest * (.22 + br2)); B["wingA" + s].rotation.y += q * rest * .55; B["wingB" + s].rotation.z += q * (air * .45 * Math.sin(this.flap - .9) + rest * .15); B["wingB" + s].rotation.y += q * rest * .95; } this.body.position.y += air * (.46 + .035 * Math.sin(this.flap + 1.2)); this.body.rotation.x += -.18 * air + run * air * .3; }
    this.joyHop(k); if (this.down > .01 || still) { const z = Math.max(this.down, still ? 1 : 0) * 1; this.lie = (this.lie || 0) + (z - (this.lie || 0)) * Math.min(1, dt * 3); } else this.lie = Math.max(0, (this.lie || 0) - dt * 3);
    if (this.lie > .01) { const z = ease(this.lie); this.body.position.y -= this.at.chest.y * .50 * z; for (const s of "LR") { B["armA" + s].rotation.x += -.95 * z; B["armB" + s].rotation.x += -.35 * z; B["armC" + s].rotation.x += 1.0 * z; B["legA" + s].rotation.x += -1.05 * z; B["legB" + s].rotation.x += 1.55 * z; B["legC" + s].rotation.x += -1.25 * z; B["legD" + s].rotation.x += .75 * z; } B.neck.rotation.x += .55 * z; B.head.rotation.x += -.25 * z; }
  }
  joyHop(k) { if (this.joy > .02) { const u = (this.t * 1.5) % 1, h = u < .5 ? Math.sin(u * 2 * Math.PI) : 0; this.body.position.y += this.joy * .16 * k * h; this.body.rotation.x += -.16 * this.joy * h; } }

  /* ---------- birds ---------- */
  bird(dt, t, B, still) {
    const a = this.fly, v = this.speed, k = this.size / .45, rest = 1 - a, br = Math.sin(t * 2.6); this.flap += dt * (a > .1 ? (this.glide ? 2 : this.id === "owl" ? 13 : 17) + 5 * Math.max(0, this.v.y) : 0); const f = Math.sin(this.flap), f2 = Math.sin(this.flap - .75), f3 = Math.sin(this.flap - 1.5), g = this.glide ? .15 : 1;
    B.chest.scale.setScalar(1 + .015 * br * rest);
    for (const [s, q] of [["L", 1], ["R", -1]]) { B["wingA" + s].rotation.z += q * (.12 + .72 * f * g); B["wingB" + s].rotation.z += q * (.42 * f2 * g - .06); B["wingC" + s].rotation.z += q * (.48 * f3 * g - .05); B["wingA" + s].rotation.x += .22 * Math.cos(this.flap) * g; B["wingA" + s].rotation.y += q * .10; B["leg" + s].rotation.x += a * 1.15; if (this.hug) { const z = this.hug; B["wingA" + s].rotation.y += -q * 1.05 * z; B["wingB" + s].rotation.y += -q * .95 * z; B["wingC" + s].rotation.y += -q * .60 * z; B["wingA" + s].rotation.z += -q * .30 * z; } }
    this.body.position.y += a * (.035 * k * -f * g) + rest * .003 * br; this.body.rotation.x += a * clamp(.62 + v * .06 - this.v.y * .12, .1, 1.25); this.body.rotation.z += -clamp(this.turning, -1, 1) * .5 * a; B.tail1.rotation.x += -.35 * a + .06 * rest * br; B.neck.rotation.x += -.50 * a; B.head.rotation.x += -.28 * a;
    // on the ground: small hops, pecking, a shuffle of the feathers
    if (rest > .9 && !this.busy && this.down < .1 && !still) { if ((this.habit -= dt) < 0) { this.act_ = { n: ["peck", "hop", "ruffle", "tilt"][Math.random() * 4 | 0], t: 0, d: rnd(.9, 1.7) }; this.habit = rnd(3, 8); } } else if (rest <= .9) this.act_ = null;
    const H = this.act_; if (H) { H.t += dt; const u = H.t / H.d, e = ease(clamp(Math.min(u, 1 - u) * 4, 0, 1)); if (u >= 1) this.act_ = null;
      if (H.n === "peck" && this.id === "crow") { const p = Math.max(0, Math.sin(H.t * 9)); B.hips.rotation.x += (.55 + .25 * p) * e; B.neck.rotation.x += (.45 + .4 * p) * e; for (const s of "LR") B["leg" + s].rotation.x += -(.55 + .25 * p) * e; } else if (H.n === "hop") { this.body.position.y += Math.abs(Math.sin(H.t * 7)) * .05 * k * e; } else if (H.n === "ruffle") { B.chest.scale.multiplyScalar(1 + .07 * e + .02 * Math.sin(H.t * 40) * e); B.tail1.rotation.y += Math.sin(H.t * 30) * .3 * e; } else B.head.rotation.z += .55 * e * (this.wantX > 0 ? 1 : -1); }
    const far = this.id === "owl" ? 1.35 : 1; B.neck.rotation.y += this.gaze.x * .35 * far; B.head.rotation.y += this.gaze.x * .75 * far; B.head.rotation.x += -this.gaze.y * .7;
    if (this.K.kind === "bird" && v > .2 && a < .3) this.body.position.y += Math.abs(Math.sin(t * 11)) * .05 * k; this.joyHop(k); this.lie = clamp((this.lie || 0) + (this.down > .5 || still ? dt : -dt) * 2.5, 0, 1); if (this.lie > .01) { const z = ease(this.lie); this.body.position.y -= .085 * k * z; for (const s of "LR") B["leg" + s].rotation.x += -1.2 * z; B.neck.rotation.x += .5 * z; }
  }

  /* ---------- the hare: on two legs, with a blade. swing 0..1: from the shoulder, over the head and down ---------- */
  hare(dt, t, B, still) {
    const W = this.way, v = this.speed, k = this.size / .62, move = clamp((v - .15) / .5, 0, 1), u = W ? clamp(W.t / W.d, 0, 1) : 0, br = Math.sin(t * 2.2), idle = 1 - move; this.phase += dt * (v < .1 ? 0 : 1.9 + v * .42) * Math.PI * 2 * .5; const p = this.phase, hop = Math.abs(Math.sin(p)), up = W?.arc ? Math.sin(Math.PI * u) : hop * move, push = W?.arc ? clamp(1 - u * 2.2, 0, 1) : Math.max(0, Math.cos(p * 2)) * move;
    B.chest.scale.set(1 + .016 * br, 1 + .012 * br, 1 + .016 * br); B.hips.position.x += idle * .010 * k * Math.sin(t * .8); this.body.position.y += (W?.arc ? 0 : hop * .16 * k * move) - .035 * k * this.tense; this.body.rotation.x += .20 * move + .16 * this.tense; B.spine.rotation.x += .06 * br * .3 + .10 * move; B.chest.rotation.z += idle * .03 * Math.sin(t * .8 + 1); B.neck.rotation.x += -.16 * move - .10 * this.tense;
    for (const s of "LR") { const q = s === "L" ? 1 : -1; B["legA" + s].rotation.x += .75 * up * move + .55 * push - .30 * this.tense; B["legB" + s].rotation.x += -.95 * up * move - .10 * push + .45 * this.tense; B["legC" + s].rotation.x += .85 * up * move + .35 * push - .15 * this.tense; B["ear" + s].rotation.x += -.55 * move - .25 * up + .05 * Math.sin(t * 1.4 + q) - .7 * this.down; B["ear" + s].rotation.z += q * -.04 * Math.sin(t * 1.1); B["earB" + s].rotation.x += -.35 * move + .08 * Math.sin(t * 1.4 + q - .8) - .5 * this.down; }
    if ((this.ear = (this.ear ?? 1) - dt) < -.2) { this.ear = rnd(.8, 3.5); this.earS = Math.random() < .5 ? "L" : "R"; } if (this.ear < 0) { B["earB" + (this.earS || "L")].rotation.x += Math.sin(this.ear * 32) * .45; }
    B.armAL.rotation.x += .10 * br * idle - .5 * up * move; B.armAL.rotation.z += .05 * br; B.armBL.rotation.x += -.25 * move; B.tail1.rotation.y += .2 * Math.sin(t * 9) * (this.joy + .15);
    // the blade: it rises a little with every breath, and comes down when it is told to
    B.armAR.rotation.x += .03 * br; const z = this.swing || 0; if (z > .001) { const lift = Math.min(1, z * 2.6), cut = ease(clamp((z - .38) / .30, 0, 1)), o = 1 - ease(clamp((z - .80) / .20, 0, 1)); B.armAR.rotation.x += (-1.5 * lift + 1.75 * cut) * o; B.armBR.rotation.x += (-.65 * lift + .75 * cut) * o; B.blade.rotation.x += (.15 * lift + 2.05 * cut) * o; B.armAL.rotation.x += (-1.1 * lift + 1.0 * cut) * o; B.chest.rotation.x += (-.30 * lift + .85 * cut) * o; B.spine.rotation.x += (-.15 * lift + .45 * cut) * o; B.chest.rotation.y += (-.45 * lift + .75 * cut) * o; }
    if (this.round) { B.armAR.rotation.z += -.95 * this.round; B.armAR.rotation.x += -.35 * this.round; B.blade.rotation.x += 1.35 * this.round; B.chest.rotation.x += .25 * this.round; }
    if (idle > .9 && !this.busy && this.down < .1 && !still) { if ((this.habit -= dt) < 0) { this.act_ = { n: ["sniff", "look", "tap"][Math.random() * 3 | 0], t: 0, d: rnd(1.4, 2.4) }; this.habit = rnd(5, 11); } } else this.act_ = null;
    const H = this.act_; if (H) { H.t += dt; const e = ease(clamp(Math.min(H.t / H.d, 1 - H.t / H.d) * 4, 0, 1)); if (H.t >= H.d) this.act_ = null; if (H.n === "sniff") B.head.rotation.x += (.06 * Math.sin(H.t * 22) - .10) * e; else if (H.n === "tap") { B.legCL.rotation.x += -.35 * Math.max(0, Math.sin(H.t * 12)) * e; } else { for (const s of "LR") B["ear" + s].rotation.x += .35 * e; B.neck.rotation.x += -.18 * e; } }
    B.neck.rotation.y += this.gaze.x * .32; B.head.rotation.y += this.gaze.x * .55; B.head.rotation.x += -this.gaze.y * .5 - .06 * move; this.open = Math.max(0, this.open - dt * 2.5); this.joyHop(k); this.lie = clamp((this.lie || 0) + (this.down > .5 || still ? dt : -dt) * 2.2, 0, 1); if (this.lie > .01) { const y = ease(this.lie); this.body.position.y -= .105 * k * y; B.spine.rotation.x += .45 * y; B.head.rotation.x += .35 * y; for (const s of "LR") { B["legA" + s].rotation.x += -.55 * y; B["legB" + s].rotation.x += .75 * y; B["legC" + s].rotation.x += -.25 * y; } }
  }

  /* ---------- toad ---------- */
  toad(dt, t, B, still) {
    const W = this.way, u = W ? W.t / W.d : 0, leap = W?.arc ? Math.sin(Math.PI * clamp(u * 1.1, 0, 1)) : 0, push = W?.arc ? clamp(1 - u * 1.6, 0, 1) : 0, br = Math.sin(t * 2), crouch = this.tense, k = 1.45;
    B.jaw.scale.set(1 + .10 * Math.max(0, Math.sin(t * 7.5)) + .5 * this.open, 1 + .12 * Math.max(0, Math.sin(t * 7.5)) + .5 * this.open, 1 + .10 * Math.max(0, Math.sin(t * 7.5)) + .4 * this.open); B.chest.scale.set(1 + .022 * br, 1 + .018 * br, 1);
    this.body.position.y += -.030 * k * crouch; this.body.rotation.x += -.55 * push * leap - .30 * leap + .4 * (W?.arc ? clamp(u - .6, 0, .4) : 0);
    for (const s of "LR") { B["legA" + s].rotation.x += 1.25 * leap; B["legB" + s].rotation.x += -1.9 * leap; B["legC" + s].rotation.x += 1.1 * leap; B["armA" + s].rotation.x += -.5 * leap; }
    if (!this.busy && !W && this.down < .1 && !still) { if ((this.habit -= dt) < 0) { this.act_ = { n: ["puff", "hop", "settle"][Math.random() * 3 | 0], t: 0, d: rnd(.8, 1.6) }; this.habit = rnd(3, 8); } } else this.act_ = null;
    const H = this.act_; if (H) { H.t += dt; const e = ease(clamp(Math.min(H.t / H.d, 1 - H.t / H.d) * 4, 0, 1)); if (H.t >= H.d) this.act_ = null; if (H.n === "puff") { B.jaw.scale.multiplyScalar(1 + .55 * e); B.chest.rotation.x += -.10 * e; } else if (H.n === "hop") this.body.position.y += Math.abs(Math.sin(H.t * Math.PI / H.d)) * .10; else { this.body.rotation.z += .05 * Math.sin(H.t * 6) * e; } }
    B.head.rotation.y += this.gaze.x * .28; B.chest.rotation.y += this.gaze.x * .18; B.head.rotation.x += -this.gaze.y * .3 - .35 * this.open; this.open = Math.max(0, this.open - dt * 2.2); this.joyHop(1); this.lie = clamp((this.lie || 0) + (this.down > .5 || still ? dt : -dt) * 2.5, 0, 1); this.body.position.y -= .045 * this.lie; B.head.rotation.x += .2 * this.lie;
  }

  /* ---------- turtle ---------- */
  turtle(dt, t, B, still) {
    this.phase += dt * this.speed * 9; const p = this.phase, walk = clamp(this.speed / .3, 0, 1), br = Math.sin(t * 1.3), hide = this.lie = clamp((this.lie || 0) + (this.down > .5 || still || this.tense > .4 ? dt : -dt) * 2.4, 0, 1), z = ease(hide);
    this.body.position.y += .006 * br + .008 * Math.abs(Math.sin(p)) * walk - .055 * z; this.body.rotation.z += .05 * Math.sin(p) * walk; B.chest.rotation.x += .012 * br;
    for (const [s, o] of [["L", 0], ["R", Math.PI]]) { B["armA" + s].rotation.y += Math.sin(p + o) * .5 * walk + (s === "L" ? 1 : -1) * .35 * z; B["legA" + s].rotation.y += Math.sin(p + o + Math.PI) * .5 * walk; B["armA" + s].position.multiplyScalar(1 - .35 * z); B["legA" + s].position.multiplyScalar(1 - .3 * z); }
    const reach = .5 + .5 * Math.sin(t * .45); B.neck.position.z += (.030 * reach * (1 - z) - .17 * z); B.neck.rotation.x += -.16 * reach * (1 - z) + .05 * br; B.neck.rotation.y += this.gaze.x * .45; B.head.rotation.y += this.gaze.x * .45; B.head.rotation.x += .12 * reach - this.gaze.y * .4; B.tail1.rotation.y += .25 * Math.sin(t * 1.1); this.body.position.y += this.joy * .03 * Math.abs(Math.sin(t * 6)); if (this.joy > .1) this.body.rotation.y += Math.sin(t * 3) * .3 * this.joy;
  }
  dispose() { this.root.removeFromParent(); this.own?.dispose(); for (const m of this.mats) m.dispose(); this.skel.dispose(); this.way?.res(); this.gone = true; }
}

/* ---------- what they do in a fight ---------- */
// S: the stage tools of moves.js. p: the pet, a: its owner, d: the target, hit(o): lands the next hit, help(): what it gives its owner
export const beside = (p, d, gap) => { const v = T.a.set(p.pos.x - d.pos.x, 0, p.pos.z - d.pos.z).normalize(); return v3(d.pos.x + v.x * gap, 0, d.pos.z + v.z * gap); };
export const ACTS = {
  async cat(S, { p, d, hit, home }) {
    p.poised = true; S.track(p, d); await S.wait(.10); p.poised = false; S.sfx("dash", .5); await p.go(beside(p, d, .95)); const at = d.chest(); S.fx.puff(v3(p.pos.x, .06, p.pos.z), 3, ["#a59c92"], .4);
    p.go(beside(p, d, p.reach + .14).setY(.55), { speed: 4, turn: false }); await S.wait(.13);
    for (let i = 0; i < 3; i++) { const q = i % 2 ? -1 : 1, c = d.chest(); p.open = .8; for (const o of [-.07, 0, .07]) S.fx.cut(c.clone().add(v3(-.30 * q + o, .28 + o, .12)), c.clone().add(v3(.24 * q + o, -.22 + o, .16)), "#f4f6ff", { w: .035, d: .2 }); S.sfx("whoosh", .5); hit({ kind: "hurt", soft: i < 2 }); p.body.rotation.y = q * .3; await S.wait(.15); }
    await p.go(v3((p.pos.x * .55 + home.x * .45), 0, (p.pos.z * .55 + home.z * .45)), { speed: 5, arc: .35, turn: false }); await p.go(home);
  },
  async fox(S, { p, d, hit, home }) {
    p.poised = true; S.track(p, d); p.shine("#bfe8ff", .8); await S.wait(.12); p.poised = false; const dir = v3(d.pos.x - p.pos.x, 0, d.pos.z - p.pos.z).normalize(), past = d.pos.clone().addScaledVector(dir, 1.25).setY(0), from = p.pos.clone(); S.sfx("dash"); let on = true, n = 0;
    S.fx.item({ step: () => { if (!on || p.gone) return false; if (n++ % 2) return; S.fx.emit({ x: p.pos.x + rnd(-.1, .1), y: rnd(.12, .5), z: p.pos.z + rnd(-.1, .1), life: .45, size: .16, size1: .02, c: "#cfeeff", gain: 1.6 }); } }); const run = p.go(past, { speed: 13 }); await S.wait(Math.max(.05, from.distanceTo(d.pos) / 13 - .03));
    S.fx.cut(d.chest().addScaledVector(dir, -.6).setY(.55), d.chest().addScaledVector(dir, .6).setY(.95), "#dff4ff", { w: .10, d: .28 }); S.fx.burst(d.chest(), "ice", .6); S.fx.spray(d.chest(), 16, { kind: 3, c: ["#ffffff", "#bfe6ff"], s0: 1, s1: 5, size: .06, life: .7, grav: 5, gain: 1.4 }); S.sfx("ice", .6); hit({ kind: "hurt" }); await run; on = false; await S.wait(.16); await p.go(home, { arc: .0 });
  },
  async wolf(S, { p, d, hit, home }) {
    p.poised = true; p.open = 1; S.track(p, d); S.sfx("growl"); await S.wait(.22); p.poised = false; S.sfx("dash", .6); await p.go(beside(p, d, p.reach + .75)); p.open = 1.2; const at = beside(p, d, p.reach + .13); S.fx.puff(v3(p.pos.x, .08, p.pos.z), 5, ["#a59c92"], .6); await p.go(at.setY(.30), { speed: 5.5, arc: .22 });
    p.open = 1; p.bite = 1; const c = d.chest(); S.fx.burst(c, "impact", .6); S.fx.spray(c, 16, { kind: 0, solid: true, c: "#8f0d12", s0: 1, s1: 4, size: .07, life: .6, grav: 9, floor: true, gain: 1 }); S.sfx("thump", .8); S.shake(.05); hit({ kind: "hurt" }); await S.wait(.42);
    await p.go(v3((at.x * .6 + home.x * .4), 0, (at.z * .6 + home.z * .4)), { speed: 5, arc: .3, turn: false }); await p.go(home);
  },
  async crow(S, { p, d, hit, home }) {
    p.flyT = 1; p.fly = Math.max(p.fly, .3); S.sfx("whoosh", .5); S.track(p, d); const h = d.head(), top = v3((home.x + h.x) / 2, 2.7, (home.z + h.z) / 2 - .4); await p.go(top, { speed: 5.4, curve: ease }); p.glide = true; p.flap = 1.2; p.go(h.clone().add(v3(0, -.12, .12)), { speed: 11, curve: u => u * u }); await S.wait(top.distanceTo(h) / 11);
    const e = d.head(); S.fx.burst(e, "impact", .5); S.fx.spray(e, 14, { kind: 3, c: ["#15161c", "#2a3040"], s0: 1, s1: 4, size: .10, life: 1.3, grav: 1.2, spin: 7, gain: 1 }); S.sfx("star", .6); hit({ kind: "hurt" }); p.glide = false; await p.go(v3(e.x + (e.x - home.x) * .12, 2.6, e.z - .8), { speed: 6 }); await p.go(home.clone().setY(.05), { speed: 6, arc: .3, curve: ease }); p.flyT = 0; await p.go(home, { speed: 1, turn: false });
  },
  async toad(S, { p, d, hit, home }) {
    S.track(p, d); p.poised = true; await S.wait(.22); p.poised = false; const mid = v3(home.x * .55 + d.pos.x * .45, 0, home.z * .55 + d.pos.z * .45 + .2); S.sfx("whoosh", .4); await p.go(mid, { speed: 4.4, arc: .75 }); S.fx.puff(v3(mid.x, .06, mid.z), 5, ["#a59c92"], .5); p.face(d.pos); await S.wait(.22);
    p.open = 1; const g = new THREE.CylinderGeometry(.018, .030, 1, 8, 1); g.translate(0, .5, 0); const m = new THREE.Mesh(g, new THREE.MeshStandardMaterial({ color: "#d8566a", roughness: .25 })), tip = new THREE.Mesh(new THREE.SphereGeometry(.055, 12, 8), m.material); m.add(tip); let u = 0, struck = false; S.sfx("whoosh");
    await new Promise(res => S.fx.mesh(m, 0, (it, dt) => { if (p.gone) return res(), false; u += dt / .30; const k = u < .4 ? u / .4 : u < .55 ? 1 : Math.max(0, 1 - (u - .55) / .45), a = p.mouth(T.b).add(T.c.set(0, .0, 0)), b = d.chest(), L = a.distanceTo(b) * k; p.open = 1; m.position.copy(a); m.quaternion.setFromUnitVectors(T.c.set(0, 1, 0), b.sub(a).normalize()); m.scale.set(1, Math.max(.01, L), 1); tip.position.y = 1; tip.scale.set(1, .055 / Math.max(.055, L) * 18 * .055, 1); if (u >= .4 && !struck) { struck = true; S.fx.spray(d.chest(), 22, { kind: 0, c: ["#a6e04a", "#5a9a1f"], s0: 1, s1: 4, size: .10, life: .7, grav: 6, floor: true, gain: 1.2 }); S.fx.burst(d.chest(), "impact", .4); S.sfx("water", .7); hit({ kind: "hurt" }); } if (u >= 1) return res(), false; }));
    await S.wait(.25); await p.go(home, { speed: 4.4, arc: .7 }); S.fx.puff(v3(home.x, .06, home.z), 4, ["#a59c92"], .4); p.face(d.pos);
  },
  async turtle(S, { p, a, help }) {
    S.track(p, a); p.poised = true; await S.wait(.12); p.poised = false; p.shine("#7fd8ff", 1.2); S.sfx("water"); for (const o of [0, .18]) S.fx.item({ dur: o + .02, done: () => {}, step: it => { if (it.t >= o && !it.on) { it.on = 1; S.fx.ring(v3(p.pos.x, .05, p.pos.z), "#7fd8ff", 1.3 - o, .8, { flat: true, w: .10, gain: 1.2 }); } } }); S.fx.light(v3(p.pos.x, .7, p.pos.z), "#6fd0ff", 26, .9);
    for (let i = 0; i < 26; i++) { const o = p.pos.clone().add(v3(rnd(-.2, .2), .35, rnd(-.2, .2))), t0 = -i * .018, side = rnd(-.7, .7), up = rnd(.5, 1.1); S.fx.item({ q: t0, step: (it, dt) => { it.q += dt / .75; if (it.q < 0) return; if (it.q > 1) return false; const e = a.chest(), u = ease(it.q); S.fx.emit({ x: o.x + (e.x - o.x) * u + side * Math.sin(u * Math.PI) * .5, y: o.y + (e.y - o.y) * u + up * Math.sin(u * Math.PI), z: o.z + (e.z - o.z) * u, life: .16, size: .075, size1: .02, c: "#8fe2ff", gain: 1.7 }); } }); }
    await S.wait(.85); S.fx.burst(a.chest(), "water", .6); S.sfx("heal"); help(); await S.wait(.55);
  },
  async owl(S, { p, a, help, home }) {
    p.flyT = 1; p.fly = Math.max(p.fly, .3); S.track(p, a); S.sfx("whoosh", .4); await p.go(a.head().add(v3(0, .75, .15)), { speed: 3.4, curve: ease }); p.yawT = 0; p.shine("#ffe6a0", 1.3); S.sfx("bell"); const top = p.pos.clone();
    S.fx.light(top, "#ffe2a0", 40, 1.1); for (let i = 0; i < 3; i++) S.fx.flare(top, "#ffeec0", 1.1 - i * .25, .5 + i * .2); S.fx.item({ dur: 1, step: (it, dt) => { for (let i = 0; i < 3; i++) if (Math.random() < dt * 60) S.fx.emit({ kind: 3, x: a.pos.x + rnd(-.5, .5), y: top.y + rnd(-.2, .1), z: a.pos.z + rnd(-.4, .4), vy: rnd(-1.6, -.8), life: 1.1, size: .07, c: ["#fff1c4", "#e9b85a"][i & 1], gain: 1.5, spin: 4 }); } });
    await S.wait(.7); help(); S.sfx("heal"); await S.wait(.45); await p.go(home.clone().setY(.05), { speed: 3.6, curve: ease }); p.flyT = 0; await p.go(home, { speed: 1, turn: false });
  },
  async dragon(S, { p, d, hit, home }) {
    p.flyT = 1; S.sfx("whoosh", .5); S.track(p, d); const at = v3(home.x * .45 + d.pos.x * .55, .55, home.z * .45 + d.pos.z * .55 + .25); await p.go(at, { speed: 4.6, curve: ease }); p.face(d.pos); p.open = 1; await S.wait(.18); S.sfx("fire"); let n = 0; const dir = v3(); p.shine("#ff8a3a", .7);
    S.fx.item({ dur: .66, step: (it, dt) => { if (p.gone) return false; p.open = 1; const m = p.mouth(), e = d.chest(); dir.subVectors(e, m); const L = dir.length(); dir.normalize(); for (n += dt * 95; n > 1; n--) { T.c.copy(dir).multiplyScalar(L / .30); S.fx.fire(m.clone().addScaledVector(dir, rnd(0, .12)), 1, { r: .02, s: rnd(.22, .42), dir: T.c, out: 0, up: .4, life: .5 }); if (Math.random() < .35) S.fx.emit({ x: m.x, y: m.y, z: m.z, vx: dir.x * L / .4 + rnd(-.9, .9), vy: dir.y * L / .4 + rnd(-.3, 1.2), vz: dir.z * L / .4 + rnd(-.9, .9), life: .5, size: .045, c: "#ffd27a", gain: 2.2, grav: 1.5 }); } } });
    S.fx.light(at, "#ff8a3a", 30, .7); await S.wait(.40); S.fx.burst(d.chest(), "fire", .6); hit({ kind: "hurt" }); await S.wait(.4); await p.go(home.clone().setY(.02), { speed: 4.2, curve: ease }); p.flyT = 0; p.face(d.pos); await p.go(home, { speed: 1, turn: false });
  },
};
