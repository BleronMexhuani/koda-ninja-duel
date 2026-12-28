// The mountain arena: sky, light and weather. Geometry comes from art/world.py.
import * as THREE from "./vendor/three.module.js";
import { part, surfaceMaterial, wind } from "./look.js";
import { NOISE, rnd, pick, v3 } from "./fx.js";
import { fileAt } from "./at.js";

export const THEMES = {
  dusk:    { fog: "#6f7490", sun: "#ffe9d2", sunI: 3.4, rim: "#ff9a58", rimI: 1.9, env: .50, hemi: .75, sunPos: [-4, 8, 11], rimPos: [5, 6, -9], cloud: "#a9a4b8", leaves: ["#c2452a", "#d98a34", "#a8321f"], lamp: 1, sky: .9 },
  day:     { fog: "#8ea6ba", sun: "#ffe6c0", sunI: 3.3, rim: "#cfe4ff", rimI: 2.0, env: .56, sunPos: [-4, 10, 11], rimPos: [6, 7, -8], cloud: "#dfe8ef", leaves: ["#c2452a", "#d98a34", "#d8b04a"], lamp: .2, sky: .86, air: "#a9c6e4", haze: .24 },
  night:   { fog: "#232c46", sun: "#b4c8ff", sunI: 2.7, rim: "#7fa4ff", rimI: 2.6, env: 1.05, sunPos: [4, 9, 11], rimPos: [-6, 7, -8], cloud: "#5b6a94", leaves: ["#a8432a", "#b97a34"], lamp: 1.5, sky: 1.7, air: "#33508c", haze: .20 },
  storm:   { fog: "#3c4050", sun: "#cfd4ff", sunI: 2.4, rim: "#a9b4ff", rimI: 2.0, env: .9, sunPos: [4, 10, 11], rimPos: [-6, 7, -8], cloud: "#6d7186", leaves: ["#8f3a28"], lamp: 1.3, sky: 1, rain: 1 },
  crimson: { fog: "#3a0608", sun: "#ffb0a0", sunI: 2.0, rim: "#ff2a1a", rimI: 5.0, env: .9, sunPos: [-3, 9, 9], rimPos: [2, 6, -9], cloud: "#5c0c10", leaves: ["#1a0a0c"], lamp: .5, sky: 1.1 },
};
export const state = { uT: { value: 0 }, uDim: { value: 0 }, uBolt: { value: 0 }, theme: null, name: "" };

const skies = new Map(), vistas = new Map();
let vista = null, level = 3, scene, renderer, sun, rim, hemi, sea, leaves, lamps = [], pmrem, want = "";

export function lights(sc, rd) {
  scene = sc; renderer = rd; pmrem = new THREE.PMREMGenerator(rd);
  hemi = new THREE.HemisphereLight("#dfe6ff", "#4a4038", .35); sun = new THREE.DirectionalLight("#ffffff", 3); rim = new THREE.DirectionalLight("#ffffff", 2);
  sun.castShadow = true; Object.assign(sun.shadow.camera, { left: -8, right: 8, top: 8, bottom: -6, near: 1, far: 32 }); sun.shadow.bias = -.0005; sun.shadow.normalBias = .011;
  scene.add(sun, sun.target, rim, rim.target, hemi);
}
export function shadows(size) { if (!size) { sun.castShadow = false; return; } sun.castShadow = true; if (sun.shadow.mapSize.x !== size) { sun.shadow.mapSize.set(size, size); sun.shadow.map?.dispose(); sun.shadow.map = null; } }

export function skyOf(name) {
  if (!skies.has(name)) skies.set(name, new THREE.TextureLoader().loadAsync(fileAt(`img/sky-${name}.webp`)).then(t => { t.mapping = THREE.EquirectangularReflectionMapping; t.colorSpace = THREE.SRGBColorSpace; return { t, env: pmrem.fromEquirectangular(t).texture }; }).catch(e => { skies.delete(name); throw e; }));
  return skies.get(name);
}
// The view behind the gate is a picture of its own with far more detail than the sky around it. Angles as in FRONT, art/sky.py.
const TURN = Math.PI / 2, FRONT = [-72, 72, -12, 40].map(d => d * Math.PI / 180);
function vistaOf(name) {
  const key = name + ["-s", "-s", "-m", "-m", ""][level]; if (vistas.has(key)) return vistas.get(key);
  const p = new THREE.ImageBitmapLoader().setOptions({ colorSpaceConversion: "none", premultiplyAlpha: "none" }).loadAsync(fileAt(`img/vista-${key}.webp`)).then(b => { const t = new THREE.Texture(b); t.flipY = false; t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; t.needsUpdate = true; renderer.initTexture(t); return t; }).catch(() => { vistas.delete(key); return null; });
  vistas.set(key, p); for (const [k, old] of vistas) { if (vistas.size < 3) break; if (k === key || !k.indexOf(want) || !k.indexOf(state.name)) continue; vistas.delete(k); old.then(t => t?.dispose()); }
  return p;
}
function hang(t) {
  if (!vista) {
    const [a, b, lo, hi] = FRONT, g = new THREE.SphereGeometry(300, 72, 32, a - Math.PI / 2 + Math.PI, b - a, Math.PI / 2 - hi, hi - lo), P = g.attributes.position, U = g.attributes.uv;
    for (let i = 0; i < P.count; i++) { const e = hi - (hi - lo) * Math.floor(i / 73) / 32, w = a + (b - a) * (i % 73) / 72; P.setXYZ(i, Math.sin(w) * Math.cos(e) * 300, Math.sin(e) * 300, -Math.cos(w) * Math.cos(e) * 300); U.setXY(i, (w - a) / (b - a), (hi - e) / (hi - lo)); }
    vista = new THREE.Mesh(g, new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, uniforms: { tV: { value: null }, uK: { value: 1 }, uAir: { value: new THREE.Vector4() } }, vertexShader: "varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }",
      fragmentShader: "uniform sampler2D tV; uniform float uK; uniform vec4 uAir; varying vec2 vUv; void main(){ vec2 e = smoothstep(vec2(0.), vec2(.05, .09), min(vUv, 1. - vUv)); gl_FragColor = vec4(mix(texture2D(tV, vUv).rgb, uAir.rgb, uAir.a * smoothstep(.40, .80, vUv.y)) * uK, e.x * e.y); }" }));
    vista.frustumCulled = false; vista.renderOrder = -10; vista.onBeforeRender = (r, s, cam) => { vista.position.setFromMatrixPosition(cam.matrixWorld); vista.updateMatrixWorld(); vista.modelViewMatrix.multiplyMatrices(cam.matrixWorldInverse, vista.matrixWorld); }; scene.add(vista);
  }
  { const c = new THREE.Color(state.theme.air ?? state.theme.fog); vista.material.uniforms.uAir.value.set(c.r, c.g, c.b, state.theme.haze ?? .16); } vista.visible = !!t; vista.material.uniforms.tV.value = t;
}
export function setTheme(name) {
  if (!THEMES[name]) name = "dusk"; const T = THEMES[name]; state.theme = T; state.name = want = name;
  scene.fog = new THREE.FogExp2(T.fog, .0065); if (sea) { sea.material.uniforms.uCloud.value.set(T.cloud); sea.material.uniforms.uFog.value.set(T.fog); }
  sun.color.set(T.sun); sun.position.set(...T.sunPos); rim.color.set(T.rim); rim.position.set(...T.rimPos);
  return Promise.all([skyOf(name), vistaOf(name)]).then(([s, v]) => { if (want !== name) return; scene.background = s.t; scene.environment = s.env; scene.backgroundRotation.y = scene.environmentRotation.y = TURN; hang(v); }).catch(() => { scene.background = new THREE.Color(T.fog); });
}
export async function build() {
  const g = await part("arena"), [set, leaf] = g.userData.all, mat = surfaceMaterial({ scale: 1.6, solid: true });
  const m = new THREE.Mesh(set, mat); m.name = "arena"; m.receiveShadow = m.castShadow = true;
  leaves = new THREE.Mesh(leaf, mat); leaves.receiveShadow = true; leaves.castShadow = true; leaves.userData.full = leaf.index.count / leaf.userData.share; scene.add(m, leaves);
  sea = new THREE.Mesh(new THREE.PlaneGeometry(340, 340), new THREE.ShaderMaterial({ transparent: true, depthWrite: false, vertexShader: "varying vec2 vP; void main(){ vP = position.xy; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }",
    fragmentShader: NOISE + `uniform vec3 uCloud, uFog; uniform float uT, uDim; varying vec2 vP; void main(){ float r = length(vP), n = sn(vec3(vP * .05 + vec2(uT * .02, 0.), uT * .03)) + .5 * sn(vec3(vP * .14 - vec2(uT * .03, 0.), 4.)); float a = smoothstep(-.35, .45, n) * smoothstep(20., 34., r) * smoothstep(165., 90., r);
      gl_FragColor = vec4(mix(uFog, uCloud, smoothstep(-.2, .7, n)) * (1. - uDim * .7), a * .85); }`, uniforms: { uT: state.uT, uDim: state.uDim, uCloud: { value: new THREE.Color("#c9988c") }, uFog: { value: new THREE.Color("#8d6f73") } } }));
  sea.rotation.x = -Math.PI / 2; sea.position.y = -10; sea.renderOrder = -5; scene.add(sea);
  for (const a of [28, 62, 118, 152]) { const r = a * Math.PI / 180, l = new THREE.PointLight("#ffab55", 9, 7, 1.8); l.position.set(Math.cos(r) * 9.3, .9, -Math.sin(r) * 9.3); lamps.push(l); scene.add(l); }
}
// Real leaf shapes for strong graphics cards: maple stars, fir twigs with needles, and leaves that have fallen on the stones
const MAPLE = [[0, 0], [.05, .27], [.17, .17], [.30, .20], [.47, .50], [.50, .24], [.62, .16], [1, 0], [.62, -.16], [.50, -.24], [.47, -.50], [.30, -.20], [.17, -.17], [.05, -.27]];
let fine = null;
function finest(g0) {
  if (fine) return fine; const A = g0.attributes, P = A.position.array, C = A.color.array, M = A.normal.array, nc = A.normal.itemSize, n = A.position.count / 4, pos = [], nor = [], col = [], idx = [], a = new THREE.Vector3(), d = new THREE.Vector3(), s = new THREE.Vector3(), up = new THREE.Vector3(), N = new THREE.Vector3(), reds = [];
  const put = (u, v, h, c, shade) => { pos.push(a.x + d.x * u + s.x * v + up.x * h, a.y + d.y * u + s.y * v + up.y * h, a.z + d.z * u + s.z * v + up.z * h); nor.push(N.x, N.y, N.z); col.push(c[0] * shade, c[1] * shade, c[2] * shade, c[3]); return pos.length / 3 - 1; };
  const maple = (c, curl) => { const m = put(.36, 0, 0, c, .90), f = MAPLE.map(([u, v]) => put(u, v * .92, -Math.abs(v) * curl - u * u * curl * .5, c, u === 0 ? .7 : 1.03)); const flip = d.clone().cross(s).dot(N) > 0; f.forEach((x, i) => { const y = f[(i + 1) % f.length]; idx.push(m, flip ? y : x, flip ? x : y); }); };
  for (let i = 0; i < n; i++) {
    const o = i * 12, c = C.slice(i * 16, i * 16 + 4); a.fromArray(P, o); d.fromArray(P, o + 6).sub(a); s.fromArray(P, o + 3); s.x -= P[o + 9]; s.y -= P[o + 10]; s.z -= P[o + 11]; const size = d.length(), wide = s.length() / size / 2; N.set(M[i * 4 * nc], M[i * 4 * nc + 1], M[i * 4 * nc + 2]).normalize(); s.normalize().multiplyScalar(size); up.copy(d).cross(s).normalize().multiplyScalar(size); if (up.dot(N) < 0) up.negate();
    if (wide > .3) { maple(c, .22); if (i % 40 === 0) reds.push(c); }
    else if (wide > .11) { const r = put(0, 0, 0, c, .55), q = put(.45, -.13, 0, c, .80), t = put(1, 0, 0, c, 1.05), w = put(.45, .13, 0, c, .80); idx.push(r, q, t, r, t, w); for (let k = 0; k < 9; k++) { const u = .04 + k * .10, L = .40 * (1 - u * .60); for (const z of [1, -1]) { const x = put(u, 0, 0, c, .72), y = put(u + .055, 0, 0, c, .72), e = put(u + L * .72, z * L, -.05, c, 1.1); idx.push(x, y, e); } } }
    else { const k = [0, 1, 2, 3].map(j => { a.fromArray(P, o + j * 3); pos.push(a.x, a.y, a.z); nor.push(N.x, N.y, N.z); col.push(...c); return pos.length / 3 - 1; }); idx.push(k[0], k[1], k[2], k[0], k[2], k[3]); }
  }
  let seed = 11; const rn = () => (seed = seed * 16807 % 2147483647) / 2147483647;
  for (let i = 0; i < 620; i++) { // more of them near the rim and under the two trees, few where people fight
    const w = rn() * Math.PI * 2, r = 9.0 * Math.pow(rn(), .42), x = Math.cos(w) * r, z = Math.sin(w) * r; if (rn() > .22 + .78 * Math.min(1, Math.max(0, r - 3.5) / 5) * (z < 1 ? 1 : .55)) continue; const size = .10 + rn() * .07, t = rn() * 6.3, c = [...reds[Math.floor(rn() * reds.length)]], b = .55 + rn() * .55; c[3] = 12;
    a.set(x, .014 + rn() * .012, z); d.set(Math.cos(t), (rn() - .4) * .22, Math.sin(t)).multiplyScalar(size); s.set(-Math.sin(t), (rn() - .5) * .22, Math.cos(t)).multiplyScalar(size); up.set(0, size, 0); N.set((rn() - .5) * .5, 1, (rn() - .5) * .5).normalize(); for (let k = 0; k < 3; k++) c[k] = Math.min(255, c[k] * Math.sqrt(b)); maple(c, -.22 * rn());
  }
  const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute("normal", new THREE.Float32BufferAttribute(nor, 3)); g.setAttribute("color", new THREE.BufferAttribute(Uint8Array.from(col, (v, i) => i % 4 === 3 ? v : Math.min(255, v)), 4, true)); g.setIndex(idx); g.userData.keep = true; return fine = g;
}
export function detail(q) { if (level !== q) { level = q; if (scene?.background?.isTexture) { const n = state.name; vistaOf(n).then(t => { if (want === n) hang(t); }); } } if (leaves) { leaves.userData.plain ||= leaves.geometry; leaves.geometry = q > 3 ? finest(leaves.userData.plain) : leaves.userData.plain; if (q > 3) leaves.castShadow = true; else leaves.geometry.setDrawRange(0, Math.min(leaves.geometry.index.count, Math.floor(leaves.userData.full * [.22, .34, .8, 1, 1][q] / 3) * 3)); leaves.castShadow = q > 1; } for (const l of lamps) l.visible = q > 1; }

let leafT = 0, boltT = 4;
export function update(dt, time, dim, fx, onBolt) {
  const T = state.theme; if (!T) return;
  state.uT.value = wind.value = time; state.uDim.value = dim; const b = state.uBolt.value *= Math.exp(-dt * 6), k = 1 - dim * .9;
  scene.fog.color.set(T.fog).multiplyScalar(1 - dim * .9);
  sun.intensity = T.sunI * (1 - dim * .72) + b * 3; rim.intensity = T.rimI * (1 - dim * .4); hemi.intensity = (T.hemi ?? .35) * k; scene.environmentIntensity = T.env * (1 - dim * .8); scene.backgroundIntensity = T.sky * k + b * 1.5; if (vista) vista.material.uniforms.uK.value = scene.backgroundIntensity;
  for (const l of lamps) l.intensity = 9 * T.lamp * (.92 + .08 * Math.sin(time * 9 + l.position.x));
  if ((leafT -= dt) <= 0) { leafT = .22; fx.emit({ kind: 3, x: rnd(-9, 6), y: rnd(3, 5.5), z: rnd(-8, 3.5), vx: rnd(.5, 1.5), vy: -.55, vz: rnd(-.2, .5), life: rnd(4, 7), size: rnd(.06, .11), size1: .08, spin: rnd(-3, 3), gain: .8, fade: .3, fadeIn: .1, c: pick(T.leaves) }); }
  if (T.rain) {
    for (let i = 0; i < 5; i++) fx.emit({ kind: 1, x: rnd(-9, 9), y: rnd(6, 9), z: rnd(-7, 5), vx: -1.5, vy: -17, life: .5, size: .045, size1: .04, c: "#9fb4e6", alpha: .3, gain: 1, fade: .1 });
    if ((boltT -= dt) <= 0) { boltT = rnd(6, 13); state.uBolt.value = 1; onBolt?.(); }
  }
}
