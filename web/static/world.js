// The mountain arena: sky, light and weather. Geometry comes from art/world.py.
import * as THREE from "./vendor/three.module.js";
import { part, surfaceMaterial, wind } from "./look.js";
import { NOISE, rnd, pick, v3 } from "./fx.js";

export const THEMES = {
  dusk:    { fog: "#6f7490", sun: "#ffe9d2", sunI: 3.4, rim: "#ff9a58", rimI: 1.9, env: .50, hemi: .75, sunPos: [-4, 8, 11], rimPos: [5, 6, -9], cloud: "#a9a4b8", leaves: ["#c2452a", "#d98a34", "#a8321f"], lamp: 1, sky: .9 },
  day:     { fog: "#8ea6ba", sun: "#ffe6c0", sunI: 3.3, rim: "#cfe4ff", rimI: 2.0, env: .56, sunPos: [-4, 10, 11], rimPos: [6, 7, -8], cloud: "#dfe8ef", leaves: ["#c2452a", "#d98a34", "#d8b04a"], lamp: .2, sky: 1 },
  night:   { fog: "#232c46", sun: "#b4c8ff", sunI: 2.7, rim: "#7fa4ff", rimI: 2.6, env: 1.05, sunPos: [4, 9, 11], rimPos: [-6, 7, -8], cloud: "#5b6a94", leaves: ["#a8432a", "#b97a34"], lamp: 1.5, sky: 1 },
  storm:   { fog: "#3c4050", sun: "#cfd4ff", sunI: 2.4, rim: "#a9b4ff", rimI: 2.0, env: .9, sunPos: [4, 10, 11], rimPos: [-6, 7, -8], cloud: "#6d7186", leaves: ["#8f3a28"], lamp: 1.3, sky: 1, rain: 1 },
  crimson: { fog: "#3a0608", sun: "#ffb0a0", sunI: 2.0, rim: "#ff2a1a", rimI: 5.0, env: .9, sunPos: [-3, 9, 9], rimPos: [2, 6, -9], cloud: "#5c0c10", leaves: ["#1a0a0c"], lamp: .5, sky: 1.1 },
};
export const state = { uT: { value: 0 }, uDim: { value: 0 }, uBolt: { value: 0 }, theme: null, name: "" };

const skies = new Map();
let scene, renderer, sun, rim, hemi, sea, leaves, lamps = [], pmrem, want = "";

export function lights(sc, rd) {
  scene = sc; renderer = rd; pmrem = new THREE.PMREMGenerator(rd);
  hemi = new THREE.HemisphereLight("#dfe6ff", "#4a4038", .35); sun = new THREE.DirectionalLight("#ffffff", 3); rim = new THREE.DirectionalLight("#ffffff", 2);
  sun.castShadow = true; Object.assign(sun.shadow.camera, { left: -8, right: 8, top: 8, bottom: -6, near: 1, far: 32 }); sun.shadow.bias = -.0005; sun.shadow.normalBias = .011;
  scene.add(sun, sun.target, rim, rim.target, hemi);
}
export function shadows(size) { if (!size) { sun.castShadow = false; return; } sun.castShadow = true; if (sun.shadow.mapSize.x !== size) { sun.shadow.mapSize.set(size, size); sun.shadow.map?.dispose(); sun.shadow.map = null; } }

export function skyOf(name) {
  if (!skies.has(name)) skies.set(name, new THREE.TextureLoader().loadAsync(`img/sky-${name}.webp`).then(t => { t.mapping = THREE.EquirectangularReflectionMapping; t.colorSpace = THREE.SRGBColorSpace; return { t, env: pmrem.fromEquirectangular(t).texture }; }).catch(e => { skies.delete(name); throw e; }));
  return skies.get(name);
}
export function setTheme(name) {
  if (!THEMES[name]) name = "dusk"; const T = THEMES[name]; state.theme = T; state.name = want = name;
  scene.fog = new THREE.FogExp2(T.fog, .012); if (sea) { sea.material.uniforms.uCloud.value.set(T.cloud); sea.material.uniforms.uFog.value.set(T.fog); }
  sun.color.set(T.sun); sun.position.set(...T.sunPos); rim.color.set(T.rim); rim.position.set(...T.rimPos);
  return skyOf(name).then(s => { if (want !== name) return; scene.background = s.t; scene.environment = s.env; scene.backgroundRotation.y = scene.environmentRotation.y = 0; }).catch(() => { scene.background = new THREE.Color(T.fog); });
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
export function detail(q) { if (leaves) { leaves.geometry.setDrawRange(0, Math.min(leaves.geometry.index.count, Math.floor(leaves.userData.full * [.22, .34, .8, 1][q] / 3) * 3)); leaves.castShadow = q > 1; } for (const l of lamps) l.visible = q > 1; }

let leafT = 0, boltT = 4;
export function update(dt, time, dim, fx, onBolt) {
  const T = state.theme; if (!T) return;
  state.uT.value = wind.value = time; state.uDim.value = dim; const b = state.uBolt.value *= Math.exp(-dt * 6), k = 1 - dim * .9;
  scene.fog.color.set(T.fog).multiplyScalar(1 - dim * .9);
  sun.intensity = T.sunI * (1 - dim * .72) + b * 3; rim.intensity = T.rimI * (1 - dim * .4); hemi.intensity = (T.hemi ?? .35) * k; scene.environmentIntensity = T.env * (1 - dim * .8); scene.backgroundIntensity = T.sky * k + b * 1.5;
  for (const l of lamps) l.intensity = 9 * T.lamp * (.92 + .08 * Math.sin(time * 9 + l.position.x));
  if ((leafT -= dt) <= 0) { leafT = .22; fx.emit({ kind: 3, x: rnd(-9, 6), y: rnd(3, 5.5), z: rnd(-8, 3.5), vx: rnd(.5, 1.5), vy: -.55, vz: rnd(-.2, .5), life: rnd(4, 7), size: rnd(.06, .11), size1: .08, spin: rnd(-3, 3), gain: .8, fade: .3, fadeIn: .1, c: pick(T.leaves) }); }
  if (T.rain) {
    for (let i = 0; i < 5; i++) fx.emit({ kind: 1, x: rnd(-9, 9), y: rnd(6, 9), z: rnd(-7, 5), vx: -1.5, vy: -17, life: .5, size: .045, size1: .04, c: "#9fb4e6", alpha: .3, gain: 1, fade: .1 });
    if ((boltT -= dt) <= 0) { boltT = rnd(6, 13); state.uBolt.value = 1; onBolt?.(); }
  }
}
