// Particles and reusable visual effects.
import * as THREE from "./vendor/three.module.js";

export const rnd = (a, b) => a + Math.random() * (b - a);
export const pick = a => a[Math.floor(Math.random() * a.length)];
export const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
export const smooth = u => { u = clamp(u, 0, 1); return u * u * (3 - 2 * u); };
export const easeOut = u => 1 - Math.pow(1 - clamp(u, 0, 1), 3);
export const easeIn = u => Math.pow(clamp(u, 0, 1), 2.4);
export const v3 = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
const TAU = Math.PI * 2;
const colCache = new Map();
export const col = c => { if (c.isColor) return c; let k = colCache.get(c); if (!k) colCache.set(c, k = new THREE.Color(c)); return k; };

/* ---------- particles ---------- */
// One instanced quad per particle. kind: 0 glow, 1 streak along velocity, 2 smoke, 3 leaf, 4 shard, 5 black flame, 6 feather, 7 flame.
const PVERT = `
attribute vec3 iPos; attribute vec3 iVel; attribute vec4 iCol; attribute vec3 iDat;
varying vec2 vUv; varying vec4 vCol; varying float vKind, vSeed, vLow;
void main(){
  vUv = uv; vCol = iCol; vKind = iDat.y; vSeed = iDat.z;
  vec4 mv = viewMatrix * vec4(iPos, 1.0);
  vec2 q = position.xy * iDat.x;
  if (iDat.y > .5 && iDat.y < 1.5) {
    vec2 d = (viewMatrix * vec4(iVel, 0.0)).xy; float l = length(d); d = l > 1e-4 ? d / l : vec2(1.0, 0.0);
    q = d * position.x * (iDat.x + l * .055) + vec2(-d.y, d.x) * position.y * iDat.x * .22;
  } else if (iDat.y > 4.5 && iDat.y < 5.5 || iDat.y > 6.5) { // flames lean the way they travel
    vec2 d = (viewMatrix * vec4(iVel, 0.0)).xy + vec2(0., .6); d = normalize(d); q = vec2(d.y, -d.x) * q.x + d * (q.y + iDat.x * .3) * 1.8;
  } else {
    float c = cos(iDat.z), s = sin(iDat.z); q = vec2(c * q.x - s * q.y, s * q.x + c * q.y);
    if (iDat.y > 2.5) q.x *= .35 + .65 * abs(cos(iDat.z * 1.7));
  }
  q *= smoothstep(.45, 1.3, -mv.z); // nothing smears across the lens
  mv.xy += q; gl_Position = projectionMatrix * mv;
  bool soft = iDat.y < .5 || iDat.y > 1.5 && iDat.y < 2.5 || iDat.y > 4.5; // glow, smoke and flames thin out where they touch the ground instead of being cut by it
  vec3 w = (inverse(viewMatrix) * mv).xyz; vLow = soft ? smoothstep(.0, .10 + iDat.x * .22, w.y) : 1.;
}`;
const PFRAG = `
varying vec2 vUv; varying vec4 vCol; varying float vKind, vSeed, vLow;
float h(vec2 p){ return fract(sin(dot(p, vec2(41.3, 289.1))) * 43758.5); }
float n(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.-2.*f); return mix(mix(h(i), h(i+vec2(1,0)), f.x), mix(h(i+vec2(0,1)), h(i+vec2(1,1)), f.x), f.y); }
void main(){
  vec2 p = vUv * 2.0 - 1.0; float r = length(p), a;
  vec3 c = vCol.rgb;
  if (vKind < .5) { a = pow(max(0., 1. - r), 2.2); c += vCol.rgb * pow(max(0., 1. - r * 2.2), 2.) * 1.5; }
  else if (vKind < 1.5) { a = max(0., 1. - abs(p.y)) * pow(max(0., 1. - abs(p.x)), .7); }
  else if (vKind < 2.5) { float m = n(p * 2.6 + vCol.rg * 9.) * .6 + n(p * 6. + 3.) * .4; a = smoothstep(1., .25, r + (m - .5) * .9); c *= .72 + .5 * smoothstep(-.6, .8, p.y) ; }
  else if (vKind < 3.5) { float t = clamp(p.x * .53 + .5, 0., 1.), w = .62 * pow(sin(3.1416 * pow(t, .82)), .85) * (1. - .18 * t), y = p.y + .10 * sin(t * 4. + vSeed * .2); a = max(step(abs(y), w), step(abs(y), .035) * step(t, .10)); float mid = smoothstep(.09, .03, abs(y)), vein = smoothstep(.80, .97, abs(sin((t * 5.5 - abs(y) * 1.9) * 3.1416))), turn = cos(vSeed * 1.7); c *= (.80 + .24 * step(0., y) + .20 * turn) * (1. - .22 * vein * step(.05, abs(y))) * (1. - .25 * smoothstep(w * .55, w, abs(y))); c += vCol.rgb * mid * .35; }
  else if (vKind < 4.5) { a = step(abs(p.x) * .9 + abs(p.y) * .7, .5); c *= .8 + .5 * step(0., p.x); }
  else if (vKind < 5.5 || vKind > 6.5) { // a drawn tongue of flame: root at the bottom, licking tip; 5 burns black, 7 burns in its own colour
    float y = p.y * .5 + .5, t = vCol.a * 3.2, w = n(vec2(p.x * 1.3 + vSeed, y * 2.6 + t)) - .5, w2 = n(vec2(p.x * 3.4 - vSeed, y * 5. + t * 2.)) - .5;
    float x = p.x + (w * 1.5 + w2 * .5) * y; float d = .66 * pow(max(0., 1. - y), .62) * smoothstep(-.02, .30, y) - abs(x); d -= (1. - min(1., vCol.a * 1.15)) * (.42 + w2 * .8) * (.45 + y);
    a = smoothstep(0., .05, d); if (a < .02) discard;
    if (vKind < 5.5) { float edge = (1. - smoothstep(.01, .085, d)) * smoothstep(.30, .75, y) * step(.35, fract(vSeed * 7.3)); c = mix(vec3(.0025, .0, .004), vCol.rgb * 1.6, edge); gl_FragColor = vec4(c, a * min(1., vCol.a * 6.)); return; }
    float h = d * 1.9 + (1. - y) * .30 - (1. - vCol.a) * .35; c = vCol.rgb * vec3(.50, .26, .22); c = mix(c, vCol.rgb * .92, smoothstep(.12, .20, h)); c = mix(c, vCol.rgb * 1.25 + vec3(.55, .42, .10) * vCol.r, smoothstep(.44, .54, h)); c = mix(c, vCol.b > vCol.r * 1.05 ? vCol.rgb * 1.35 + .20 : (vCol.rgb * .5 + vec3(.95, .85, .55)) * max(vCol.r, vCol.b), smoothstep(.80, .90, h));
    gl_FragColor = vec4(c, a * min(1., vCol.a * 6.)); return; }
  else { a = step(abs(p.y) + p.x * p.x * .55, .42) * step(.03, abs(p.y) + max(0., p.x)); c *= .7 + .5 * step(0., p.y); }
  a *= vCol.a; if (a < .004) discard;
  #ifdef GLOW
  c *= .5; // adds up where particles overlap, so each one stays modest
  #endif
  gl_FragColor = vec4(c, a);
  gl_FragColor.a *= vLow;
}`;

class Cloud {
  constructor(scene, max, additive) {
    this.max = max; this.list = [];
    const g = this.geo = new THREE.InstancedBufferGeometry(), quad = new THREE.PlaneGeometry(1, 1);
    g.index = quad.index; g.setAttribute("position", quad.attributes.position); g.setAttribute("uv", quad.attributes.uv);
    const mk = n => { const a = new THREE.InstancedBufferAttribute(new Float32Array(max * n), n); a.setUsage(THREE.DynamicDrawUsage); return a; };
    this.pos = mk(3); this.vel = mk(3); this.colr = mk(4); this.dat = mk(3);
    g.setAttribute("iPos", this.pos); g.setAttribute("iVel", this.vel); g.setAttribute("iCol", this.colr); g.setAttribute("iDat", this.dat);
    g.instanceCount = 0;
    this.mesh = new THREE.Mesh(g, new THREE.ShaderMaterial({ vertexShader: PVERT, fragmentShader: PFRAG, defines: additive ? { GLOW: 1 } : {}, transparent: true, depthWrite: false, blending: additive ? THREE.AdditiveBlending : THREE.NormalBlending }));
    this.mesh.frustumCulled = false; this.mesh.renderOrder = additive ? 12 : 10; scene.add(this.mesh);
  }
  add(p) { if (this.list.length >= this.max) this.list.shift(); this.list.push(p); }
  update(dt) {
    const L = this.list, P = this.pos.array, V = this.vel.array, C = this.colr.array, D = this.dat.array;
    let n = 0;
    for (let i = 0; i < L.length; i++) {
      const p = L[i]; p.t += dt; if (p.t >= p.life) continue;
      const k = Math.exp(-p.drag * dt); p.vx *= k; p.vy = p.vy * k - p.grav * dt; p.vz *= k;
      p.x += p.vx * dt; p.y += p.vy * dt; p.z += p.vz * dt; p.rot += p.spin * dt;
      if (p.floor && p.y < .03) { p.y = .03; p.vy *= -.35; p.vx *= .6; p.vz *= .6; }
      if (p.swirl) { const a = p.swirl * dt, dx = p.x - p.cx, dz = p.z - p.cz, c = Math.cos(a), s = Math.sin(a); p.x = p.cx + dx * c - dz * s; p.z = p.cz + dx * s + dz * c; }
      const u = p.t / p.life, j3 = n * 3, j4 = n * 4;
      P[j3] = p.x; P[j3 + 1] = p.y; P[j3 + 2] = p.z; V[j3] = p.vx; V[j3 + 1] = p.vy; V[j3 + 2] = p.vz;
      const c = p.c, c1 = p.c1; C[j4] = (c.r + (c1.r - c.r) * u) * p.gain; C[j4 + 1] = (c.g + (c1.g - c.g) * u) * p.gain; C[j4 + 2] = (c.b + (c1.b - c.b) * u) * p.gain;
      C[j4 + 3] = p.alpha * Math.min(1, u / Math.max(.001, p.fadeIn)) * Math.pow(1 - u, p.fade);
      D[j3] = p.size + (p.size1 - p.size) * u; D[j3 + 1] = p.kind; D[j3 + 2] = p.rot;
      L[n++] = p;
    }
    L.length = n; this.geo.instanceCount = n;
    for (const a of [this.pos, this.vel, this.colr, this.dat]) { a.clearUpdateRanges(); a.addUpdateRange(0, n * a.itemSize); a.needsUpdate = true; }
  }
}

/* ---------- textures drawn once ---------- */
function canvasTex(size, draw) {
  const c = document.createElement("canvas"); c.width = c.height = size; draw(c.getContext("2d"), size);
  const t = new THREE.CanvasTexture(c); t.anisotropy = 4; return t;
}
const sigilTex = () => canvasTex(512, (g, S) => {
  g.translate(S / 2, S / 2); g.strokeStyle = g.fillStyle = "#fff"; g.lineCap = "round";
  const circ = (r, w) => { g.lineWidth = w; g.beginPath(); g.arc(0, 0, r, 0, TAU); g.stroke(); };
  circ(246, 5); circ(228, 2); circ(176, 3); circ(92, 3); circ(80, 1.5);
  for (let i = 0; i < 24; i++) { // brush-like ticks that suggest writing without being any real script
    g.save(); g.rotate(i * TAU / 24); g.translate(0, -202); g.lineWidth = 5;
    const s = i * 7919 % 13; g.beginPath(); g.moveTo(-9, -12 + s); g.lineTo(9, -10); g.moveTo(0, -14); g.lineTo(s % 3 - 1, 14); g.moveTo(-8, 4 + s % 5); g.lineTo(8, 8 - s % 4); g.stroke(); g.restore();
  }
  g.lineWidth = 3;
  for (let k = 0; k < 2; k++) { g.beginPath(); for (let i = 0; i <= 3; i++) { const a = i * TAU / 3 + k * Math.PI; g[i ? "lineTo" : "moveTo"](Math.sin(a) * 174, Math.cos(a) * 174); } g.stroke(); }
  for (let i = 0; i < 6; i++) { const a = i * TAU / 6; g.beginPath(); g.arc(Math.sin(a) * 174, Math.cos(a) * 174, 11, 0, TAU); g.fill(); }
  for (let i = 0; i < 8; i++) { g.save(); g.rotate(i * TAU / 8); g.beginPath(); g.moveTo(0, -16); g.quadraticCurveTo(17, -44, 0, -70); g.quadraticCurveTo(-17, -44, 0, -16); g.fill(); g.restore(); }
});
const glowTex = () => canvasTex(128, (g, S) => { const r = g.createRadialGradient(S / 2, S / 2, 0, S / 2, S / 2, S / 2); r.addColorStop(0, "rgba(255,255,255,1)"); r.addColorStop(.25, "rgba(255,255,255,.55)"); r.addColorStop(.6, "rgba(255,255,255,.12)"); r.addColorStop(1, "rgba(255,255,255,0)"); g.fillStyle = r; g.fillRect(0, 0, S, S); });

const NOISE = `
vec3 h3(vec3 p){ p = vec3(dot(p,vec3(127.1,311.7,74.7)), dot(p,vec3(269.5,183.3,246.1)), dot(p,vec3(113.5,271.9,124.6))); return -1. + 2. * fract(sin(p) * 43758.5453); }
float sn(vec3 p){ vec3 i=floor(p), f=fract(p), u=f*f*(3.-2.*f);
 return mix(mix(mix(dot(h3(i),f),dot(h3(i+vec3(1,0,0)),f-vec3(1,0,0)),u.x),mix(dot(h3(i+vec3(0,1,0)),f-vec3(0,1,0)),dot(h3(i+vec3(1,1,0)),f-vec3(1,1,0)),u.x),u.y),
 mix(mix(dot(h3(i+vec3(0,0,1)),f-vec3(0,0,1)),dot(h3(i+vec3(1,0,1)),f-vec3(1,0,1)),u.x),mix(dot(h3(i+vec3(0,1,1)),f-vec3(0,1,1)),dot(h3(i+vec3(1,1,1)),f-vec3(1,1,1)),u.x),u.y),u.z); }`;
const ORB_VERT = NOISE + `uniform float uT; uniform float uAmp; varying float vN; varying vec3 vNo; varying vec3 vV, vO;
void main(){ float n = sn(normal * 2.2 + vec3(0., 0., uT * 2.4)) + .5 * sn(normal * 5. - vec3(0., uT * 3., 0.)); vN = n; vO = normal; vec3 p = position + normal * n * uAmp;
 vec4 mv = modelViewMatrix * vec4(p, 1.); vNo = normalize(normalMatrix * normal); vV = normalize(-mv.xyz); gl_Position = projectionMatrix * mv; }`;
const ORB_FRAG = NOISE + `uniform vec3 uA, uB, uC; uniform float uAlpha, uT; varying float vN; varying vec3 vNo; varying vec3 vV, vO;
void main(){ float f = max(dot(normalize(vNo), normalize(vV)), 0.); vec3 q = vO * 2.1 + vec3(0., -uT * 1.5, uT * .6); float s = sn(q) + .55 * sn(q * 2.3 + sn(q) * 1.6);
 float k = f * .62 + s * .62 + .06; vec3 c = mix(uA * .55, uA, smoothstep(.02, .16, k)); c = mix(c, uB, smoothstep(.26, .36, k)); c = mix(c, uC * 1.25, smoothstep(.60, .74, k));
 gl_FragColor = vec4(c * 1.12, uAlpha * smoothstep(.05, .30, f + s * .30)); }`;

export class Effects {
  constructor(scene, camera, G) {
    this.scene = scene; this.camera = camera; this.G = G;
    this.add_ = new Cloud(scene, 5000, true); this.mix = new Cloud(scene, 2600, false);
    this.items = []; this.sigil_ = sigilTex(); this.glow_ = glowTex();
    this.lights = Array.from({ length: 4 }, () => { const l = new THREE.PointLight("#ffffff", 0, 11, 1.6); l.userData = { t: 1, d: 1, i: 0 }; scene.add(l); return l; });
    this.low = false;
  }
  emit(o) {
    if (this.low && Math.random() < .45) return;
    const p = { t: 0, x: 0, y: 0, z: 0, vx: 0, vy: 0, vz: 0, life: .6, size: .2, size1: .02, kind: 0, drag: 0, grav: 0, alpha: 1, fade: 1.2, fadeIn: .02, gain: 1.5, rot: Math.random() * TAU, spin: 0, ...o };
    p.c = col(o.c || "#ffffff"); p.c1 = col(o.c1 || o.c || "#ffffff");
    (p.kind >= 2 || o.solid ? this.mix : this.add_).add(p);
  }
  // n particles thrown outward from a point
  spray(at, n, o = {}) {
    const s0 = o.s0 ?? 1, s1 = o.s1 ?? 4;
    for (let i = 0; i < n; i++) {
      const a = Math.random() * TAU, e = Math.acos(rnd(-1, 1)), s = rnd(s0, s1), up = o.up || 0;
      this.emit({ kind: 1, size: rnd(.10, .22), size1: .02, life: rnd(.2, .55), drag: 3, grav: 6, ...o, c: Array.isArray(o.c) ? pick(o.c) : o.c,
        ...(o.life ? { life: o.life * rnd(.6, 1.2) } : {}), ...(o.size ? { size: o.size * rnd(.6, 1.3) } : {}),
        x: at.x + (o.r ? rnd(-o.r, o.r) : 0), y: at.y + (o.r ? rnd(-o.r, o.r) : 0), z: at.z + (o.r ? rnd(-o.r, o.r) : 0),
        vx: Math.sin(e) * Math.cos(a) * s + (o.dir ? o.dir.x : 0), vy: Math.abs(Math.cos(e)) * s * (o.flat ?? 1) + up + (o.dir ? o.dir.y : 0), vz: Math.sin(e) * Math.sin(a) * s + (o.dir ? o.dir.z : 0) });
    }
  }
  item(o) { o.t = 0; this.items.push(o); return o; }
  mesh(m, dur, step, done) { this.scene.add(m); return this.item({ m, dur, step, done }); }
  kill(it) { if (it) it.dead = true; }
  update(dt) {
    for (const it of this.items) {
      it.t += dt;
      if (it.dead || (it.dur && it.t >= it.dur) || it.step?.(it, dt, it.dur ? it.t / it.dur : 0) === false) {
        it.gone = true; it.done?.();
        if (it.m) { it.m.removeFromParent(); if (!it.keep) it.m.traverse(o => { if (o.isMesh || o.isSprite) { if (!o.userData.shared) o.geometry?.dispose(); if (!o.material.userData?.shared) o.material.dispose(); } }); }
      }
    }
    this.items = this.items.filter(i => !i.gone);
    this.add_.update(dt); this.mix.update(dt);
    for (const l of this.lights) { const u = l.userData; u.t += dt; l.intensity = u.t < u.d ? u.i * (1 - u.t / u.d) : 0; }
  }
  clear() { for (const i of this.items) i.dead = true; this.update(0); this.add_.list.length = this.mix.list.length = 0; for (const l of this.lights) l.userData.t = 9; }
  light(at, c, i = 40, d = .5) { let b = this.lights[0]; for (const l of this.lights) if (l.userData.t / l.userData.d > b.userData.t / b.userData.d) b = l; b.position.copy(at); b.color.copy(col(c)); b.userData = { t: 0, d, i: i * .45 }; }
  basic(c, o = {}) { return new THREE.MeshBasicMaterial({ color: col(c).clone().multiplyScalar((o.gain ?? 1.6) * .6), transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide, fog: false, ...o.mat }); }

  // One flame wing on a unit plane: x runs from shoulder to tip, feathers hang below
  wingMaterial() {
    return new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, uniforms: { uT: { value: 0 } },
      vertexShader: "varying vec2 vU; void main(){ vU = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }",
      fragmentShader: NOISE + `varying vec2 vU; uniform float uT;
        float rim(float x){ return .42 + .48 * sin(pow(max(x, 0.), .7) * 2.35); }
        void main(){ vec2 p = vU; float n = sn(vec3(p.x * 4. - uT * 1.5, p.y * 5. + uT * 4., uT)), n2 = sn(vec3(p * 13., uT * 2.4)); p += vec2(.006, .010) * n; vec3 c = vec3(0.); float a = 0.;
          for (int i = 0; i < 11; i++) { float t = float(i) / 10., g = mix(-1.72, -.30, pow(t, 1.45)) + .035 * sin(uT * 5. + t * 6.), L = .34 + .40 * sin(pow(t, .85) * 2.75) - .06 * t; vec2 r = vec2(.05 + .59 * t, rim(.05 + .59 * t) - .015), e = vec2(cos(g), sin(g)), q = p - r; float u = dot(q, e) / L, v = dot(q, vec2(-e.y, e.x)); if (u < 0. || u > 1.) continue;
            float w = .058 * pow(u + .04, .35) * pow(1. - u, .55) * (1. + .22 * n2 * u), k = 1. - abs(v) / max(w, .0005); if (k <= 0.) continue; float al = smoothstep(0., .30, k) * smoothstep(1., .80, u + .10 * n), shaft = smoothstep(.10, .0, abs(v) / .058) * (1. - u);
            vec3 f = mix(vec3(1.25, .62, .12), vec3(1.05, .22, .02), smoothstep(0., .38, u + n * .10)); f = mix(f, vec3(.72, .05, .01), smoothstep(.45, 1., u)) * (.62 + .38 * k) + vec3(.42, .20, .04) * shaft; c = mix(c, f, al); a = max(a, al); }
          float d = rim(p.x) - p.y, th = .050 * (1. - .75 * p.x / .70), bone = smoothstep(-.012, .010, d) * smoothstep(th, th * .35, d) * smoothstep(.70, .60, p.x) * smoothstep(0., .03, p.x); c = mix(c, vec3(1.25, .60, .12) * (.80 + .30 * n2), bone); a = max(a, bone);
          gl_FragColor = vec4(c * .66, a * .94); }` });
  }
  // Twisting streaks for one shell of a whirlwind
  windMaterial(speed = 1, alpha = .8) {
    return new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, uniforms: { uT: { value: 0 }, uK: { value: 0 }, uS: { value: speed }, uA: { value: alpha } },
      vertexShader: "varying vec2 vU; uniform float uT; void main(){ vU = uv; vec3 p = position; float h = uv.y; p.x += sin(h * 5. + uT * 4.) * .16 * h; p.z += cos(h * 4. + uT * 3.4) * .16 * h; gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 1.); }",
      fragmentShader: NOISE + `varying vec2 vU; uniform float uT, uK, uS, uA; void main(){ float a = vU.x * 6.2832 + vU.y * 7. * sign(uS) - uT * 9. * uS; vec2 q = vec2(cos(a), sin(a)); float n = sn(vec3(q * 1.5, vU.y * 9. - uT * 1.4)) + .5 * sn(vec3(q * 3.6, vU.y * 20.)); float s = smoothstep(.02, .55, n);
        float e = smoothstep(0., .08, vU.y) * smoothstep(1., .68, vU.y); vec3 c = mix(vec3(.38, .72, .74), vec3(1.15, 1.3, 1.28), s); gl_FragColor = vec4(c, e * uA * uK * (.10 + .85 * s)); }` });
  }
  flare(at, c, size = 2, d = .3) {
    const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: this.glow_, color: col(c).clone().multiplyScalar(.9), blending: THREE.AdditiveBlending, depthWrite: false, transparent: true, fog: false }));
    s.userData.shared = true; s.position.copy(at); s.renderOrder = 13;
    return this.mesh(s, d, (it, _, u) => { s.scale.setScalar(size * (.45 + easeOut(u) * .8)); s.material.opacity = 1 - u; });
  }
  // Expanding ring. flat = lying on the ground, otherwise facing the camera.
  ring(at, c, r1 = 2, d = .45, { flat = false, w = .16, r0 = .1, gain = 1.8 } = {}) {
    // a bright thin front with a soft wake behind it, torn a little like dust or light
    const m = new THREE.Mesh(new THREE.PlaneGeometry(2.1, 2.1), new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, uniforms: { uC: { value: col(c).clone().multiplyScalar(gain * .62) }, uW: { value: w }, uA: { value: 1 }, uS: { value: rnd(0, 40) }, uU: { value: 0 } }, vertexShader: "varying vec2 vU; void main(){ vU = position.xy; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }",
      fragmentShader: NOISE + `varying vec2 vU; uniform vec3 uC; uniform float uW, uA, uS, uU; void main(){ float r = length(vU); if (r > 1.) discard; vec2 a = vU / max(r, .001); float n = sn(vec3(a * 2.6, uS + r * 1.5)), f = sn(vec3(a * 9., uS + r * 4.)); float wake = pow(smoothstep(1. - uW * (2.6 + n), 1., r), 2.4) * (.62 + .30 * n + .22 * f); float px = fwidth(r), t = .008 + uW * .05 + px; float front = exp(-pow((r - .985 + t) / t, 2.)); float al = wake * .55 + front * (.85 + .25 * n); gl_FragColor = vec4(uC * al * uA, 1.); }` }));
    m.position.copy(at); m.renderOrder = 11; if (flat) { m.rotation.x = -Math.PI / 2; m.position.y = Math.max(.04, at.y); }
    return this.mesh(m, d, (it, _, u) => { m.scale.setScalar(r0 + (r1 - r0) * easeOut(u)); m.material.uniforms.uA.value = Math.pow(1 - u, 1.5); if (!flat) m.quaternion.copy(this.camera.quaternion); });
  }
  sigil(at, c, r = 1.6, d = 1.2, gain = 1.5) {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), this.basic(c, { gain, mat: { map: this.sigil_ } }));
    m.rotation.x = -Math.PI / 2; m.position.set(at.x, .035, at.z); m.renderOrder = 9;
    return this.mesh(m, d, (it, dt, u) => { m.rotation.z += dt * 1.1; m.scale.setScalar(r * easeOut(Math.min(1, u * 4))); m.material.opacity = Math.min(1, u * 8) * Math.min(1, (1 - u) * 3.5) * .95; });
  }
  shock(at, c, r = 3, dust = true) {
    this.ring(at, c, r, .55, { flat: true, w: .26, gain: 1.5 }); this.ring(at, "#ffffff", r * .72, .32, { flat: true, w: .10, gain: 1.1 });
    if (dust) for (let i = 0; i < 18; i++) { const a = i / 18 * TAU + rnd(-.1, .1), s = rnd(1.6, 3.6) * r / 3; this.emit({ kind: 2, x: at.x + Math.cos(a) * .3, y: .12, z: at.z + Math.sin(a) * .3, vx: Math.cos(a) * s, vz: Math.sin(a) * s, vy: rnd(.2, .8), drag: 2.2, life: rnd(.6, 1.1), size: .35, size1: 1.2, alpha: .35, gain: 1, c: "#a79f98" }); }
  }
  // Jagged ribbon between two points, redrawn a few times while it lives.
  bolt(p0, p1, { c = "#9fc4ff", core = "#ffffff", w = .09, d = .28, amp = .35, branches = 2, seg = 5 } = {}) {
    const g = new THREE.Group(); g.renderOrder = 12; this.scene.add(g);
    const from = p0.isVector3 ? () => p0 : p0, to = p1.isVector3 ? () => p1 : p1;
    // one ribbon carries both: a white-hot thread and the glow of the air around it
    const mat = new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, uniforms: { uC: { value: col(c).clone() }, uH: { value: col(core).clone() }, uA: { value: 1 } }, vertexShader: "attribute vec3 uw; varying vec3 vU; void main(){ vU = uw; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }", fragmentShader: "varying vec3 vU; uniform vec3 uC, uH; uniform float uA; void main(){ float y = vU.y * vU.y; float e = (1. - abs(vU.y)) * vU.z; gl_FragColor = vec4((uC * exp(-y * 7.) * .85 + mix(uC, uH, .75) * exp(-y * 120.) * 3.2) * e * uA, 1.); }" });
    const path = (a, b, disp, depth) => { let pts = [a, b]; for (let k = 0; k < depth; k++) { const n = [pts[0]]; for (let i = 1; i < pts.length; i++) { const m = pts[i - 1].clone().lerp(pts[i], .5 + rnd(-.12, .12)); m.x += rnd(-disp, disp); m.y += rnd(-disp, disp); m.z += rnd(-disp, disp); n.push(m, pts[i]); } pts = n; disp *= .53; } return pts; };
    const ribbon = (pts, wd, tail) => {
      const N = pts.length, pos = new Float32Array(N * 6), uw = new Float32Array(N * 6), idx = [], dir = v3(), side = v3(), eye = v3();
      pts.forEach((p, i) => { const t = i / (N - 1), k = tail ? 1 - t : Math.min(1, t * 14 + .25); dir.subVectors(pts[Math.min(i + 1, N - 1)], pts[Math.max(i - 1, 0)]); eye.subVectors(this.camera.position, p); side.crossVectors(dir, eye).normalize().multiplyScalar(wd * (tail ? .35 + .65 * k : .8 + .35 * Math.sin(i * 2.1)) * Math.min(1, eye.length() / 3));
        pos.set([p.x + side.x, p.y + side.y, p.z + side.z, p.x - side.x, p.y - side.y, p.z - side.z], i * 6); uw.set([t, 1, k, t, -1, k], i * 6); if (i) { const k = i * 2; idx.push(k - 2, k - 1, k, k, k - 1, k + 1); } });
      const geo = new THREE.BufferGeometry(); geo.setAttribute("position", new THREE.BufferAttribute(pos, 3)); geo.setAttribute("uw", new THREE.BufferAttribute(uw, 3)); geo.setIndex(idx); const m = new THREE.Mesh(geo, mat); m.frustumCulled = false; m.renderOrder = 12; g.add(m);
    };
    const draw = () => { for (const m of [...g.children]) { m.geometry.dispose(); g.remove(m); }
      const A = from().clone(), B = to().clone(), pts = path(A, B, amp, seg); ribbon(pts, w * 3.3, false);
      for (let b = 0; b < branches; b++) { const k = Math.floor(rnd(.1, .8) * (pts.length - 1)), s = pts[k], l = A.distanceTo(B) * rnd(.16, .34), fw = v3().subVectors(B, A).normalize().multiplyScalar(l * .8); ribbon(path(s, s.clone().add(fw).add(v3(rnd(-l, l), rnd(-l, l * .5), rnd(-l, l)).multiplyScalar(.75)), amp * .42, 3), w * 1.7, true); } };
    let next = 0;
    return this.item({ m: g, dur: d, step: (it, dt, u) => { if (it.t >= next) { next = it.t + rnd(.035, .06); draw(); } mat.uniforms.uA.value = (1 - u * u) * (Math.random() < .12 ? .45 : 1); } });
  }
  // A burning sun, always facing the camera: a rolling ball with a crust of fire, and tongues that the wind pulls behind it
  sun(r, a, b, c) {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), new THREE.ShaderMaterial({ transparent: true, depthWrite: false, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor, uniforms: { uT: { value: 0 }, uAlpha: { value: 1 }, uWind: { value: new THREE.Vector2(0, .35) }, uRoll: { value: 0 }, uR: { value: r * 2.3 }, uA: { value: col(a) }, uB: { value: col(b) }, uC: { value: col(c) } },
      vertexShader: "varying vec2 vU; uniform float uR; void main(){ vU = position.xy * 2.3; float s = length(modelMatrix[0].xyz); vec4 q = viewMatrix * vec4(modelMatrix[3].xyz, 1.); q.xy += position.xy * uR * s; q.z += uR * s * .30; gl_Position = projectionMatrix * q; }",
      fragmentShader: NOISE + `varying vec2 vU; uniform float uT, uAlpha, uRoll; uniform vec2 uWind; uniform vec3 uA, uB, uC;
        float fb(vec3 p){ return sn(p) * .55 + sn(p * 2.07 + 3.1) * .28 + sn(p * 4.3 + 7.7) * .15 + sn(p * 8.9) * .07; }
        void main(){ vec2 p = vU; float l = length(p), W = length(uWind); vec2 w = uWind / max(W, .001); float along = dot(p, w), side = dot(p, vec2(-w.y, w.x));
          vec2 q = p; q -= w * max(0., along) * .52 * min(1., W); float d = length(q);
          vec3 flow = vec3(p * 1.15 - uWind * uT * 2.6, uT * .9); float f = fb(flow + .35 * vec3(sn(flow * .8), sn(flow * .8 + 9.), 0.)), g = fb(flow * 2.1 + 4.);
          float edge = d + (f * .46 + g * .20) * smoothstep(.35, 1.15, l) * (1. + .5 * smoothstep(-.4, 1.4, along)), body = smoothstep(1.12, .74, edge), lick = smoothstep(1.55, .80, edge);
          float z = sqrt(max(0., 1. - min(1., l * l))); vec3 s = vec3(p, z); float C = cos(uRoll), S = sin(uRoll); s.xz = mat2(C, -S, S, C) * s.xz; s.xy = mat2(C, S * .4, -S * .4, C) * s.xy; float n = fb(s * 1.55 + vec3(0., 0., uT * .5) + .55 * vec3(sn(s * 1.8 + uT * .6), sn(s * 1.8 + 5. - uT * .5), 0.)), vein = pow(1. - abs(n), 7.);
          float hot = clamp(.30 + n * .62 + vein * .42, 0., 1.3); hot *= smoothstep(1.25, .55, edge); hot += .16 * smoothstep(.8, .0, l) + .22 * smoothstep(.55, 1.0, l) * body;
          vec3 k = mix(uA * .10, uA * .75, smoothstep(.02, .30, hot)); k = mix(k, uB * .95, smoothstep(.26, .60, hot)); k = mix(k, uC * 1.15, smoothstep(.62, .92, hot)); k = mix(k, vec3(1.9) * mix(vec3(1.), uC, .4), smoothstep(.98, 1.32, hot));
          vec3 t = mix(uA * .8, uB * 1.05, smoothstep(.35, .95, lick + g * .3)); vec3 o = mix(t * lick, k, body); float al = max(body, lick * .55); float halo = exp(-2.6 * max(0., d - .8)) * .07 * smoothstep(2.3, 1.5, l); o += uB * halo; float cut = smoothstep(2.28, 1.7, l); gl_FragColor = vec4(o, al) * uAlpha * cut; }` }));
    m.renderOrder = 11; m.frustumCulled = false; m.onBeforeRender = () => { m.material.uniforms.uT.value = this.G.time; }; return m;
  }
  // Living ball of fire, water or void
  orb(r, a, b, c, amp = .3) {
    const m = new THREE.Mesh(new THREE.IcosahedronGeometry(r, 5), new THREE.ShaderMaterial({ vertexShader: ORB_VERT, fragmentShader: ORB_FRAG, transparent: true, depthWrite: false, uniforms: { uT: { value: 0 }, uAmp: { value: amp * r }, uAlpha: { value: 1 }, uA: { value: col(a) }, uB: { value: col(b) }, uC: { value: col(c) } } }));
    m.renderOrder = 11; m.onBeforeRender = () => { m.material.uniforms.uT.value = this.G.time; }; return m;
  }
  burst(at, kind, p = 1) {
    const S = { fire: ["#ffd27a", ["#ff7a1f", "#ffb347", "#ff4a12"], "#ff9a3c"], bolt: ["#ffffff", ["#cfe0ff", "#8fb8ff"], "#a9cbff"], impact: ["#fff3d8", ["#ffffff", "#ffd48a"], "#ffe6b8"], wind: ["#e8fffb", ["#c9fff6", "#8fe3dc"], "#b8fff2"], ice: ["#f2fdff", ["#b8ecff", "#7fc4ee"], "#bfefff"], water: ["#d8f6ff", ["#5cc3ee", "#1f86c9", "#e9fbff"], "#8fe0ff"], void: ["#f1d8ff", ["#c24fd6", "#7a2fd1"], "#d08cff"], earth: ["#ffe2b0", ["#c9a067", "#8c725c"], "#e8c890"], spirit: ["#e9ffe9", ["#9ff0b8", "#ffe7a8"], "#c8f7d4"] }[kind];
    this.flare(at, S[0], .95 * Math.pow(p, .8), .13); this.ring(at, S[2], 1.1 * p, .26, { w: .05, gain: .8 }); this.light(at, S[2], 16 * Math.sqrt(p), .32);
    this.spray(at, Math.round(26 * p), { c: S[1], s0: 2, s1: 8 * Math.sqrt(p), size: .16, life: .42, drag: 4, gain: 2.4 });
    this.spray(at, Math.round(16 * p), { kind: 1, c: S[1], s0: 5, s1: 13 * Math.sqrt(p), size: .10, life: .26, drag: 5, gain: 2.6 }); this.spray(at, Math.round(8 * p), { kind: 0, c: S[1], s0: .5, s1: 2.6, size: .34 * p, size1: .05, life: .5, grav: -1.2, drag: 3 });
    if (kind === "fire") this.fire(at, Math.round(16 * p), { r: .35 * p, s: 1.1 * Math.sqrt(p), out: 2.6 });
    if (kind === "fire") this.spray(at, Math.round(9 * p), { kind: 2, c: ["#3a302c", "#51433c"], s0: .4, s1: 1.8, size: .5, size1: 1.5 * p, life: 1.1, grav: -1.4, drag: 1.6, alpha: .55, gain: 1 });
    if (kind === "ice" || kind === "earth") this.spray(at, Math.round(16 * p), { kind: 4, c: S[1], s0: 2, s1: 6, size: .18, size1: .12, life: .9, grav: 13, drag: .6, floor: true, spin: 9, gain: 1.1, fade: .6 });
    if (kind === "water") this.spray(at, Math.round(26 * p), { kind: 0, c: S[1], s0: 2, s1: 6, up: 1.5, size: .16, size1: .05, life: .9, grav: 13, drag: .6, floor: true });
  }
  // A cut in the air: a crescent that sweeps open along its edge. spin = tilt around the line of attack.
  arc(at, dir, c, { r = 1.5, w = .5, sweep = 2.7, spin = 0, d = .26, gain = 1.6, back = false } = {}) {
    const m = new THREE.Mesh(new THREE.RingGeometry(r - w, r, 56, 1, -sweep / 2, sweep), new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, uniforms: { uC: { value: col(c).clone().multiplyScalar(gain) }, uU: { value: 0 }, uR: { value: new THREE.Vector4(r - w, w, sweep, back ? -1 : 1) } },
      vertexShader: "varying vec2 vP; void main(){ vP = position.xy; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }",
      fragmentShader: "varying vec2 vP; uniform vec3 uC; uniform float uU; uniform vec4 uR; void main(){ float a = atan(vP.y, vP.x) / uR.z * uR.w + .5, h = (length(vP) - uR.x) / uR.y; float head = uU * 1.7, tail = head - .75; float k = smoothstep(tail, head, a) * step(a, head); float thin = 1. - pow(abs(a * 2. - 1.), 2.6); k *= smoothstep(1. - thin, 1., h + .02); gl_FragColor = vec4(mix(uC, vec3(2.6), smoothstep(.86, .98, h) * k), k * (1. - uU * uU)); }" }));
    const x = v3().copy(dir).normalize(), y = v3(0, 1, 0).applyAxisAngle(x, spin), z = v3().crossVectors(x, y); y.crossVectors(z, x);
    m.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(x, y, z)); m.position.copy(at); m.renderOrder = 12;
    return this.mesh(m, d, (it, _, u) => { m.material.uniforms.uU.value = u; m.scale.setScalar(.9 + .22 * easeOut(u)); });
  }
  /* The path a blade leaves in the air. sample(base, tip) fills in where the two ends are now and returns false when the swing is over. */
  blade(sample, c, { life = .15, gain = 1.2, d = 3 } = {}) {
    const N = 72, g = new THREE.BufferGeometry(), P = new Float32Array(N * 6), A = new Float32Array(N * 4), ix = []; for (let i = 0; i < N - 1; i++) { const k = i * 2; ix.push(k, k + 1, k + 3, k, k + 3, k + 2); }
    g.setAttribute("position", new THREE.BufferAttribute(P, 3)); g.setAttribute("aA", new THREE.BufferAttribute(A, 2)); g.setIndex(ix); g.setDrawRange(0, 0);
    const m = new THREE.Mesh(g, new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, uniforms: { uC: { value: col(c).clone().multiplyScalar(gain) } }, vertexShader: "attribute vec2 aA; varying vec2 vA; void main(){ vA = aA; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }",
      fragmentShader: "varying vec2 vA; uniform vec3 uC; void main(){ float a = 1. - clamp(vA.x, 0., 1.), v = vA.y; float hair = .72 + .28 * sin(v * 46.) * sin(v * 17. + 2.); float k = a * a * smoothstep(0., .35, v) * hair, edge = smoothstep(.86, .97, v) * a; gl_FragColor = vec4(mix(uC, vec3(2.4), max(edge, smoothstep(.82, 1., a) * .6)), min(1., k * .62 + edge * .9)); }" }));
    m.frustumCulled = false; m.renderOrder = 12; const pts = [], b = v3(), t = v3(), u0 = v3(), u1 = v3(), q = new THREE.Quaternion(), id = new THREE.Quaternion(), r = new THREE.Quaternion(); let last = null;
    return this.mesh(m, d, (it, dt) => {
      const on = sample(b, t);
      if (on !== false && dt > 0) { // between two frames the blade turns, so fill in the arc and not the chord
        const now = { b: b.clone(), t: t.clone(), at: it.t }; if (last && now.t.distanceTo(last.t) < 3.2) { const l0 = last.t.distanceTo(last.b), l1 = now.t.distanceTo(now.b); u0.subVectors(last.t, last.b).normalize(); u1.subVectors(now.t, now.b).normalize(); q.setFromUnitVectors(u0, u1); for (let i = 1; i < 5; i++) { const k = i / 5, x = last.b.clone().lerp(now.b, k), dir = u0.clone().applyQuaternion(r.copy(id).slerp(q, k)); pts.push({ b: x, t: x.clone().addScaledVector(dir, l0 + (l1 - l0) * k), at: last.at + (now.at - last.at) * k }); } }
        pts.push(now); last = now;
      } else if (on === false) last = null;
      while (pts.length && (it.t - pts[0].at > life || pts.length > N)) pts.shift();
      pts.forEach((p, i) => { p.b.toArray(P, i * 6); p.t.toArray(P, i * 6 + 3); const a = 1 - (1 - (it.t - p.at) / life) * clamp((p.at - (it.from ??= p.at)) / .07, 0, 1); A[i * 4] = A[i * 4 + 2] = a; A[i * 4 + 1] = 0; A[i * 4 + 3] = 1; });
      g.attributes.position.needsUpdate = g.attributes.aA.needsUpdate = true; g.setDrawRange(0, Math.max(0, pts.length - 1) * 6); return on !== false || pts.length > 0;
    });
  }
  // One straight cut, thin at both ends
  cut(p0, p1, c, { w = .12, d = .25 } = {}) {
    const len = p0.distanceTo(p1), m = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, uniforms: { uC: { value: col(c) }, uU: { value: 0 } }, vertexShader: "varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }",
      fragmentShader: "varying vec2 vUv; uniform vec3 uC; uniform float uU; void main(){ float x = vUv.x * 2. - 1., y = abs(vUv.y * 2. - 1.), w = (1. - x * x) * (1. - uU * .8); float k = smoothstep(w, 0., y) * step(vUv.x, uU * 5.); gl_FragColor = vec4(uC * k + vec3(2.2) * smoothstep(w * .42, w * .2, y) * step(vUv.x, uU * 5.), (1. - uU) * step(.001, w)); }" }));
    const x = v3().subVectors(p1, p0).normalize(), z = v3(), y = v3(); m.position.copy(p0).lerp(p1, .5); m.scale.set(len, w * 2, 1); m.renderOrder = 12;
    return this.mesh(m, d, (it, _, u) => { z.subVectors(this.camera.position, m.position).normalize(); y.crossVectors(z, x).normalize(); z.crossVectors(x, y); m.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(x, y, z)); m.material.uniforms.uU.value = u; });
  }
  /* A flock of n crows. fly(i, t, p, v) moves bird i: change p (position) and v (heading); return false to fold it away. */
  crows(n, d, fly, { size = .34, c = "#0c0a12" } = {}) {
    if (this.low) n = Math.ceil(n * .6);
    const g = new THREE.BufferGeometry(), P = [], ix = [], put = (x, y, z) => P.push(x, y, z) / 3 - 1; // a bird of about two metres across, scaled down by its size
    { const R = [[-.42, 0, .018, .014], [-.24, .010, .075, .060], [0, .020, .105, .088], [.18, .032, .085, .078], [.30, .055, .056, .056], [.40, .060, .056, .052], [.47, .054, .028, .026], [.64, .030, .003, .003]], K = 8; // body, head and beak
      R.forEach(([z, y, a, b], j) => { for (let k = 0; k < K; k++) { const q = k / K * TAU; put(Math.cos(q) * a, y + Math.sin(q) * b, z); if (j) { const o = j * K, m = (k + 1) % K; ix.push(o + k - K, o + m - K, o + m, o + k - K, o + m, o + k); } } });
      const vane = (ax, az, bx, bz, w, y = .045) => { const L = Math.hypot(bx - ax, bz - az), nx = -(bz - az) / L * w, nz = (bx - ax) / L * w, mx = ax + (bx - ax) * .62, mz = az + (bz - az) * .62, i = put(ax - nx * .7, y, az - nz * .7); put(ax + nx * .7, y, az + nz * .7); put(mx + nx, y - .006, mz + nz); put(bx, y - .014, bz); put(mx - nx, y - .006, mz - nz); ix.push(i, i + 1, i + 2, i, i + 2, i + 4, i + 4, i + 2, i + 3); };
      for (let k = -2; k < 3; k++) vane(k * .012, -.34, k * .075, -.80 + Math.abs(k) * .030, .038, .004 + .004 * (k & 1)); // tail
      for (const s of [1, -1]) { const A = [[.07, .24], [.44, .33], [.70, .22], [.62, .04], [.32, .0], [.08, -.05]].map(([x, z]) => put(s * x, .050, z)); for (let k = 1; k < 5; k++) ix.push(A[0], A[k], A[k + 1]);
        for (let k = 0; k < 7; k++) { const t = k / 6; vane(s * (.12 + .50 * t), .02 + .06 * t, s * (.15 + .60 * t), -.34 - .03 * Math.sin(t * 3), .052, .044 + .003 * (k & 1)); }
        for (let k = 0; k < 6; k++) { const q = -1.25 + k * .29; vane(s * .67, .13 + .012 * k, s * (.67 + Math.cos(q) * (.46 + .03 * k)), .13 + Math.sin(q) * (.46 + .03 * k), .034, .046 + .003 * k); } } }
    g.setAttribute("position", new THREE.Float32BufferAttribute(P, 3)); g.setIndex(ix);
    const beat = new Float32Array(n).map(() => rnd(0, TAU)); g.setAttribute("aBeat", new THREE.InstancedBufferAttribute(beat, 1));
    const mat = new THREE.ShaderMaterial({ side: THREE.DoubleSide, transparent: true, uniforms: { uT: { value: 0 }, uC: { value: col(c).clone() }, uA: { value: 1 } },
      vertexShader: "attribute float aBeat; uniform float uT; varying vec3 vP; varying float vF; void main(){ vec3 p = position; float x = abs(p.x), f = sin(uT * 15. + aBeat), w = max(0., x - .10); p.y += w * (f * .95 + .15) - max(0., x - .55) * f * .55; p.x *= 1. - .22 * abs(f) * step(.11, x); vP = p; vF = f; vec4 mv = viewMatrix * modelMatrix * instanceMatrix * vec4(p, 1.); if (-(viewMatrix * modelMatrix * instanceMatrix[3]).z < 2.1) mv.xyz = vec3(0., 0., 9.); gl_Position = projectionMatrix * mv; }",
      fragmentShader: "uniform vec3 uC; uniform float uA; varying vec3 vP; varying float vF; void main(){ vec3 n = normalize(cross(dFdx(vP), dFdy(vP))); float l = pow(abs(n.y), 2.), x = abs(vP.x), quill = smoothstep(.55, 1., abs(fract(vP.z * 9. + x * 2.) - .5) * 2.) * step(.14, x); vec3 c = uC + vec3(.030, .036, .062) * l * (1. - .18 * quill) + vec3(.09, .008, .012) * smoothstep(.55, 1.15, x); if (vP.z > .375 && vP.z < .425 && vP.y > .058 && vP.y < .088 && x > .034 && x < .09) c = vec3(1.7, .12, .06); gl_FragColor = vec4(c, uA); }" });
    const m = new THREE.InstancedMesh(g, mat, n), L = Array.from({ length: n }, () => ({ p: v3(), v: v3(0, 0, 1), s: size * rnd(.8, 1.25), on: true })), M = new THREE.Matrix4(), q = new THREE.Quaternion(), up = v3(0, 1, 0), S = v3(), O = v3(), z0 = v3(0, 0, 1), x = v3(), y = v3(); m.frustumCulled = false; m.renderOrder = 9;
    return this.mesh(m, d, (it, dt, u) => {
      mat.uniforms.uT.value = this.G.time; mat.uniforms.uA.value = Math.min(1, (1 - u) * 6);
      L.forEach((b, i) => { b.on = fly(i, it.t, b.p, b.v, dt) !== false; z0.copy(b.v).normalize(); x.crossVectors(up, z0); if (x.lengthSq() < 1e-5) x.set(1, 0, 0); x.normalize(); y.crossVectors(z0, x); M.makeBasis(x, y, z0); q.setFromRotationMatrix(M); m.setMatrixAt(i, M.compose(b.p, q, S.setScalar(b.on ? b.s : 0))); });
      m.instanceMatrix.needsUpdate = true;
    });
  }
  feathers(at, n = 14, s = 1) { for (let i = 0; i < n; i++) this.emit({ kind: 6, x: at.x + rnd(-.4, .4) * s, y: at.y + rnd(-.6, .6) * s, z: at.z + rnd(-.4, .4) * s, vx: rnd(-2, 2) * s, vy: rnd(-.2, 2) * s, vz: rnd(-1.5, 1.5) * s, drag: 2.4, grav: .9, life: rnd(1, 2), size: rnd(.12, .24), size1: .12, spin: rnd(-4, 4), gain: 1, fade: .5, c: "#15121c" }); }
  // Tongues of black flame around a point
  blackfire(p, n = 3, r = .3, s = 1) { for (let i = 0; i < n; i++) { const a = rnd(0, TAU), k = Math.sqrt(Math.random()) * r; this.emit({ kind: 5, x: p.x + Math.cos(a) * k, y: p.y + rnd(-.1, .1), z: p.z + Math.sin(a) * k, vy: rnd(.7, 1.9) * s, vx: rnd(-.2, .2), vz: rnd(-.2, .2), life: rnd(.4, .85), size: rnd(.34, .70) * s, size1: rnd(.4, .7) * s, fade: .7, gain: 1, c: pick(["#c01030", "#7a1fd0", "#e02a1a"]) }); } if (Math.random() < .5) this.emit({ x: p.x + rnd(-r, r), y: p.y, z: p.z + rnd(-r, r), vy: rnd(1, 2.6), life: rnd(.4, .9), size: rnd(.03, .07), c: "#ff3a4a", gain: 2 }); }
  // Flames in the drawn style around a point. dir blows them along, out throws them outward.
  fire(p, n = 3, { r = .3, s = 1, dir = null, out = 0, up = 1.6, c = ["#ff6a14", "#ff8a1f", "#ff4a10"], life = .5 } = {}) { for (let i = 0; i < n; i++) { const a = rnd(0, TAU), k = Math.sqrt(Math.random()) * r; this.emit({ kind: 7, x: p.x + Math.cos(a) * k, y: p.y + rnd(-r, r) * .5, z: p.z + Math.sin(a) * k, vx: Math.cos(a) * out * Math.random() + (dir ? dir.x : 0), vy: rnd(.5, 1.3) * up + (dir ? dir.y : 0), vz: Math.sin(a) * out * Math.random() + (dir ? dir.z : 0), drag: 1.5, life: life * rnd(.6, 1.25), size: rnd(.35, .75) * s, size1: rnd(.5, .9) * s, fade: .8, gain: 1, c: pick(c), c1: "#d02a08" }); } }
  // A soft dark patch on the ground that grows, holds and shrinks. along: stretch it toward a point.
  shade(at, r, d, { c = "#000000", a = .85, to = null, w = .5, wob = .12, mud = 0 } = {}) {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), new THREE.ShaderMaterial({ transparent: true, depthWrite: false, uniforms: { uT: { value: 0 }, uC: { value: col(c) }, uA: { value: 0 }, uW: { value: wob }, uL: { value: 0 }, uM: { value: mud } }, vertexShader: "varying vec2 vU; void main(){ vU = position.xy; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }",
      fragmentShader: NOISE + "varying vec2 vU; uniform vec3 uC; uniform float uT, uA, uW, uL, uM; void main(){ vec2 p = vU; float n = sn(vec3(p * 2.2, uT * .8)) + .5 * sn(vec3(p * 6., uT)); float r = uL > .5 ? max(abs(p.y) * (1.5 - .3 * p.x), 0.) + smoothstep(.9, 1., abs(p.x)) : length(p); float k = smoothstep(1., .72, r + n * uW * 2.); vec3 c = uC; if (uM > .5) { float a = atan(p.y, p.x), l = length(p), s = sin(a * 3. + l * 11. - uT * 2.6 + n * 2.2); c = uC * (.75 + .7 * smoothstep(-.4, 1., s)) + vec3(.34, .30, .25) * pow(max(0., s * .5 + .5 * sn(vec3(p * 5., uT * .7))), 3.) * .55; c *= .55 + .6 * smoothstep(.05, .8, l); } gl_FragColor = vec4(c, k * uA); }" }));
    m.rotation.x = -Math.PI / 2; m.position.set(at.x, .028, at.z); m.renderOrder = 7; if (to) { m.material.uniforms.uL.value = 1; m.rotation.z = -Math.atan2(to.z - at.z, to.x - at.x); }
    const L = to ? Math.hypot(to.x - at.x, to.z - at.z) : 0;
    return this.mesh(m, d, (it, dt, u) => { const k = easeOut(it.t * 2.2), e = Math.min(1, (d - it.t) * 3); m.material.uniforms.uT.value = this.G.time; m.material.uniforms.uA.value = a * e; if (to) { m.scale.set(L / 2 * k, w * r, 1); m.position.x = at.x + (to.x - at.x) / 2 * k; m.position.z = at.z + (to.z - at.z) / 2 * k; } else m.scale.setScalar(r * k); });
  }
  // Light standing on the ground like a column
  pillar(at, c, { r = .9, h = 6, d = 1.2, gain = 1 } = {}) {
    const m = new THREE.Mesh(new THREE.CylinderGeometry(r, r, h, 40, 1, true), new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, uniforms: { uC: { value: col(c).clone().multiplyScalar(gain) }, uT: { value: 0 }, uK: { value: 0 } }, vertexShader: "varying vec2 vU; varying vec3 vN, vV; void main(){ vU = uv; vec4 q = modelViewMatrix * vec4(position, 1.); vN = normalMatrix * normal; vV = -q.xyz; gl_Position = projectionMatrix * q; }",
      fragmentShader: NOISE + "varying vec2 vU; varying vec3 vN, vV; uniform vec3 uC; uniform float uT, uK; void main(){ float f = abs(dot(normalize(vN), normalize(vV))); float s = .5 + .5 * sn(vec3(vU.x * 26., vU.y * 1.2 - uT * 1.8, uT * .4)); gl_FragColor = vec4(uC * (.45 + .9 * s * s), pow(max(0., 1. - vU.y), 1.7) * f * f * (.45 + .55 * smoothstep(-.6, .8, sn(vec3(vU.x * 9., vU.y * .4, uT * .5)))) * uK * .62); }" }));
    m.position.set(at.x, h / 2, at.z); m.renderOrder = 10; return this.mesh(m, d, (it, dt, u) => { const k = Math.min(1, it.t * 5) * Math.min(1, (1 - u) * 3); m.material.uniforms.uT.value = this.G.time; m.material.uniforms.uK.value = k; m.scale.set(.35 + .65 * easeOut(it.t * 3), 1, .35 + .65 * easeOut(it.t * 3)); });
  }
  // A glow far behind something dark, so its outline reads
  backlight(at, c, { size = 9, d = 2, gain = .5, back = 4.5 } = {}) {
    const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: this.glow_, color: col(c).clone().multiplyScalar(gain), blending: THREE.AdditiveBlending, depthWrite: false, transparent: true, fog: false })); s.userData.shared = true; s.renderOrder = 2;
    const v = v3(); return this.mesh(s, d, (it, dt, u) => { v.subVectors(at, this.camera.position).normalize(); s.position.copy(at).addScaledVector(v, back); const k = easeOut(it.t * 2.4) * Math.min(1, (1 - u) * 4); s.scale.set(size * k, size * k, 1); s.material.opacity = k; });
  }
  // A thread or tentacle that follows a curve of points. path() returns an array of Vector3.
  cord(path, d, { c = "#000000", w = .05, taper = true, add = false, gain = 1.4, grow = 3 } = {}) {
    const mat = add ? this.basic(c, { gain }) : new THREE.MeshBasicMaterial({ color: col(c), transparent: true, side: THREE.DoubleSide }), geo = new THREE.BufferGeometry(), N = path().length, pos = new Float32Array(N * 6), ix = [], a = v3(), b = v3(), s = v3(); for (let i = 1; i < N; i++) { const k = i * 2; ix.push(k - 2, k - 1, k, k, k - 1, k + 1); }
    geo.setAttribute("position", new THREE.BufferAttribute(pos, 3).setUsage(THREE.DynamicDrawUsage)); geo.setIndex(ix); const m = new THREE.Mesh(geo, mat); m.frustumCulled = false; m.renderOrder = 11;
    return this.mesh(m, d, (it, dt, u) => { const P = path(it.t), g = clamp(it.t * grow, 0, 1); P.forEach((p, i) => { a.subVectors(P[Math.min(i + 1, N - 1)], P[Math.max(i - 1, 0)]); b.subVectors(this.camera.position, p); s.crossVectors(a, b).normalize().multiplyScalar(w * (taper ? 1 - .92 * i / (N - 1) : 1) * (i / (N - 1) <= g ? 1 : 0)); pos.set([p.x + s.x, p.y + s.y, p.z + s.z, p.x - s.x, p.y - s.y, p.z - s.z], i * 6); }); geo.attributes.position.needsUpdate = true; mat.opacity = Math.min(1, (1 - u) * 5); });
  }
  puff(at, n = 20, c = ["#d8dbe0", "#b6bcc6", "#f0f1f3"], s = 1) { for (let i = 0; i < n; i++) { const a = Math.random() * TAU, k = rnd(.4, 2.2) * s; this.emit({ kind: 2, x: at.x, y: at.y + rnd(-.3, .8) * s, z: at.z, vx: Math.cos(a) * k, vz: Math.sin(a) * k, vy: rnd(.1, 1), drag: 2.4, life: rnd(.7, 1.3), size: .5 * s, size1: 1.5 * s, alpha: .75, gain: 1, spin: rnd(-1, 1), c: pick(c) }); } }
}
export { NOISE, TAU };
