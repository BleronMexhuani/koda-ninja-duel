// Shapes the great techniques are made of: running liquid, clear ice, the gate of the nightmare and a painted dragon
import * as THREE from "./vendor/three.module.js";
import { NOISE, TAU, rnd, clamp, smooth, easeOut, v3 } from "./fx.js";

export const lerp = (a, b, u) => a + (b - a) * u;

/* A stream of thick liquid along a curve: swells, thins and runs from one end to the other */
export function liquid(S, curve, w, { d = 1.2, len = .5, delay = 0, over = 1.5, c = "#8a0512", n = 90, ease = u => u, glow = .30, still = false, dull = 0, em = c } = {}) {
  const geo = new THREE.TubeGeometry(curve, n, w, 12, false), u = { uH: { value: 0 }, uL: { value: len }, uW: { value: w }, uT: S.world.state.uT, uS: { value: rnd(0, 40) } };
  const mat = new THREE.MeshPhysicalMaterial({ color: c, roughness: .10 + .5 * dull, metalness: 0, clearcoat: 1 - .8 * dull, clearcoatRoughness: .05 + .4 * dull, emissive: em, emissiveIntensity: glow, envMapIntensity: 1.5 - dull });
  mat.onBeforeCompile = s => {
    Object.assign(s.uniforms, u);
    s.vertexShader = s.vertexShader.replace("#include <common>", "#include <common>\nuniform float uH, uL, uW, uT, uS;\n" + NOISE).replace("#include <begin_vertex>", `vec3 transformed = position; { float k = (uv.x - (uH - uL)) / uL, r = k <= 0. || k >= 1. ? 0. : pow(sin(3.14159 * pow(k, 1.5)), .62) * smoothstep(0., .03, uv.x) * smoothstep(1., .97, uv.x);
      r *= .80 + .55 * sn(vec3(uv.x * 11. - uT * 2.2, uv.y * 2., uS)) + .16 * sn(vec3(uv.x * 34. - uT * 4., uv.y * 5., uS)); transformed -= normal * uW * (1. - max(0., r)); }`);
  }; mat.customProgramCacheKey = () => "liquid";
  const m = new THREE.Mesh(geo, mat); m.castShadow = true; m.frustumCulled = false;
  return S.fx.mesh(m, d + delay, it => { const t = clamp((it.t - delay) / d, 0, 1); m.visible = it.t > delay; u.uH.value = ease(t) * over; if (still) u.uL.value = len * (1 - smooth((t - .75) * 4)); });
}

/* Ice you can look through: bright at the rims, with white flaws inside */
export function clearIce() {
  const u = { uT: { value: 0 } }, m = new THREE.MeshPhysicalMaterial({ color: "#8fcdf2", roughness: .14, metalness: 0, clearcoat: 1, clearcoatRoughness: .08, transparent: true, depthWrite: false, side: THREE.DoubleSide, emissive: "#2d84c4", emissiveIntensity: .22, envMapIntensity: 1.6 });
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, u); s.vertexShader = s.vertexShader.replace("#include <common>", "#include <common>\nvarying vec3 vIce;").replace("#include <begin_vertex>", "#include <begin_vertex>\nvIce = position;");
    s.fragmentShader = s.fragmentShader.replace("#include <common>", "#include <common>\nvarying vec3 vIce;\n" + NOISE).replace("#include <opaque_fragment>", `float rimI = pow(1. - abs(dot(normalize(normal), normalize(vViewPosition))), 1.8), flaw = smoothstep(.45, .75, sn(vIce * vec3(9., 3., 9.)) + .4 * sn(vIce * 21.)), foot = smoothstep(.10, -.35, vIce.y);
      outgoingLight += vec3(.55, .80, 1.) * (rimI * .55 + flaw * .20) + foot * vec3(.10, .16, .20); diffuseColor.a = clamp(.16 + rimI * .72 + flaw * .24 + foot * .35, 0., .94);\n#include <opaque_fragment>`);
  }; m.customProgramCacheKey = () => "clearice"; return m;
}

/* ---------- petals ---------- */
// A petal of ice: a long leaf that curls inward, standing on its root
export function petal() {
  const W = 10, H = 18, pos = [], uv = [], ix = []; for (let j = 0; j <= H; j++) for (let i = 0; i <= W; i++) { const t = j / H, s = i / W * 2 - 1, w = .34 * Math.pow(Math.sin(Math.PI * Math.pow(t * .94 + .03, .72)), .85), b = .30 * Math.sin(t * 2.5) - .16 * t; pos.push(s * w, t, b + s * s * w * .55); uv.push(i / W, t); }
  for (let j = 0; j < H; j++) for (let i = 0; i < W; i++) { const o = j * (W + 1) + i; ix.push(o, o + 1, o + W + 1, o + 1, o + W + 2, o + W + 1); } const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute("uv", new THREE.Float32BufferAttribute(uv, 2)); g.setIndex(ix); g.computeVertexNormals(); return g;
}
const rgb = a => ({ value: new THREE.Vector3(...a) });
export const frost = (deep = [.12, .34, .55], lit = [.55, .85, 1.0], line = [.55, .80, .95], solid = 0) => new THREE.ShaderMaterial({ transparent: true, side: THREE.DoubleSide, uniforms: { uT: { value: 0 }, uK: { value: 0 }, uDeep: rgb(deep), uLit: rgb(lit), uLine: rgb(line), uSolid: { value: solid } }, vertexShader: "varying vec2 vU; varying vec3 vN, vV; void main(){ vU = uv; vec4 q = modelViewMatrix * vec4(position, 1.); vN = normalMatrix * normal; vV = -q.xyz; gl_Position = projectionMatrix * q; }",
  fragmentShader: NOISE + `varying vec2 vU; varying vec3 vN, vV; uniform float uT, uK, uSolid; uniform vec3 uDeep, uLit, uLine; void main(){ vec3 N = normalize(vN), V = normalize(vV); float f = 1. - abs(dot(N, V)), x = abs(vU.x - .5) * 2.; if (vU.y > uK * 1.02) discard;
    float vein = pow(abs(sin((vU.y * 7. - x * 2.2) * 3.1416)), 10.) * (1. - x) + smoothstep(.07, .0, x) * .9, n = sn(vec3(vU * vec2(6., 9.), 1.)), rim = smoothstep(.72, 1., x) + smoothstep(.90, 1., vU.y); vec3 L = normalize(vec3(.3, .9, .5)); float sp = pow(max(dot(reflect(-L, N * sign(dot(N, V))), V), 0.), 40.);
    vec3 c = mix(uDeep, uLit, f * .8 + .18 * n + .25 * vU.y) + uLine * (vein * .45 + rim * .55) + sp; gl_FragColor = vec4(c, clamp(.50 + uSolid + .4 * f + .35 * rim + .25 * vein, 0., .96)); }` });

/* ---------- the gate ---------- */
let plankTex, sealTex;
const canvas = (w, h, draw) => { const c = document.createElement("canvas"); c.width = w; c.height = h; draw(c.getContext("2d")); return c; };
function planks() {
  if (plankTex) return plankTex; let s = 11; const R = () => (s = s * 16807 % 2147483647) / 2147483647, W = 512, H = 1024;
  const draw = bump => g => { g.fillStyle = bump ? "#808080" : "#4a1a16"; g.fillRect(0, 0, W, H); s = 11;
    for (let p = 0; p < 6; p++) { const x = p * W / 6, w = W / 6, tone = 40 + R() * 40; if (!bump) { g.fillStyle = `rgba(${tone + 60},${tone * .45 + 10},${tone * .35 + 8},.55)`; g.fillRect(x, 0, w, H); }
      for (let i = 0; i < 46; i++) { const gx = x + R() * w, a = R() * 6, v = R(); g.strokeStyle = bump ? `rgba(${v > .5 ? 200 : 40},${v > .5 ? 200 : 40},${v > .5 ? 200 : 40},.22)` : v > .55 ? "rgba(190,84,56,.20)" : "rgba(10,2,3,.38)"; g.lineWidth = .7 + R() * 2.2; g.beginPath(); for (let y = 0; y <= H; y += 32) g.lineTo(clamp(gx + Math.sin(y * .008 + a) * 5 + Math.sin(y * .031 + a * 2) * 1.6, x + 2, x + w - 2), y); g.stroke(); }
      for (let i = 0; i < 2; i++) { const kx = x + w * (.3 + R() * .4), ky = R() * H; for (let r = 17; r > 2; r -= 4) { g.strokeStyle = bump ? "rgba(30,30,30,.5)" : "rgba(14,3,3,.55)"; g.lineWidth = 2; g.beginPath(); g.ellipse(kx, ky, r * .55, r, .1, 0, 7); g.stroke(); } }
      g.fillStyle = bump ? "#000" : "#080102"; g.fillRect(x - 2, 0, 5, H); }
    for (let i = 0; i < 26; i++) { const x = R() * W, y = R() * H, l = 20 + R() * 90; g.strokeStyle = bump ? "rgba(0,0,0,.8)" : "rgba(6,1,2,.8)"; g.lineWidth = 1 + R() * 2; g.beginPath(); g.moveTo(x, y); g.lineTo(x + (R() - .5) * 26, y + l); g.stroke(); } };
  const T = b => { const t = new THREE.CanvasTexture(canvas(W, H, draw(b))); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 8; if (!b) t.colorSpace = THREE.SRGBColorSpace; return t; }; return plankTex = [T(false), T(true)];
}
// A paper seal with a ward written on it
export const paperSeal = () => sealTex ||= (() => { const t = new THREE.CanvasTexture(canvas(128, 320, g => { g.fillStyle = "#e9dcbd"; g.fillRect(0, 0, 128, 320); g.fillStyle = "rgba(120,80,40,.18)"; for (let i = 0; i < 40; i++) g.fillRect((i * 37) % 128, (i * 71) % 320, 9, 14); g.strokeStyle = "#8f0d12"; g.lineWidth = 5; g.strokeRect(9, 9, 110, 302); g.lineCap = "round"; g.lineWidth = 9; g.beginPath(); g.arc(64, 66, 27, .4, 6); g.moveTo(64, 50); g.lineTo(64, 82); for (const y of [122, 156, 190]) { g.moveTo(34, y); g.lineTo(94, y - 6); } g.moveTo(64, 108); g.lineTo(62, 226); g.moveTo(62, 226); g.quadraticCurveTo(40, 262, 26, 268); g.moveTo(62, 226); g.quadraticCurveTo(88, 262, 104, 266); g.stroke(); })); t.colorSpace = THREE.SRGBColorSpace; return t; })();
export function dreadGate(S) {
  const [map, bump] = planks(), g = new THREE.Group(), own = [], keep = m => (own.push(m), m);
  const wood = keep(new THREE.MeshStandardMaterial({ map, bumpMap: bump, bumpScale: 3, roughness: .62, emissive: "#ff5038", emissiveMap: map, emissiveIntensity: .20 })), iron = keep(new THREE.MeshStandardMaterial({ color: "#3a3034", metalness: .85, roughness: .38, emissive: "#4a0c0c", emissiveIntensity: .35 })), gold = keep(new THREE.MeshStandardMaterial({ color: "#c98f3a", metalness: .9, roughness: .30, emissive: "#5a2a08", emissiveIntensity: .5 })), tile = keep(new THREE.MeshStandardMaterial({ color: "#2b1c24", metalness: .25, roughness: .42, emissive: "#3a060a", emissiveIntensity: .5 })), bone = keep(new THREE.MeshStandardMaterial({ color: "#cbb894", roughness: .55, emissive: "#4a1a10", emissiveIntensity: .35 }));
  const add = (geo, mat, x, y, z, to = g) => { const m = new THREE.Mesh(geo, mat); m.position.set(x, y, z); m.castShadow = true; to.add(m); return m; }, fit = (geo, u, v) => { const a = geo.attributes.uv; for (let i = 0; i < a.count; i++) a.setXY(i, a.getX(i) * u, a.getY(i) * v); return geo; };
  for (const s of [-1, 1]) {
    add(fit(new THREE.CylinderGeometry(.21, .25, 4.5, 20), 1.4, 1.6), wood, s * 1.86, 2.25, 0); add(new THREE.CylinderGeometry(.34, .40, .30, 20), iron, s * 1.86, .15, 0); for (const y of [.62, 1.9, 3.2]) { add(new THREE.CylinderGeometry(.262, .262, .13, 20), iron, s * 1.86, y, 0); add(new THREE.TorusGeometry(.262, .018, 8, 24), gold, s * 1.86, y + .065, 0).rotation.x = Math.PI / 2; add(new THREE.TorusGeometry(.262, .018, 8, 24), gold, s * 1.86, y - .065, 0).rotation.x = Math.PI / 2; }
    // horns grow out of the roof ends
    const horn = new THREE.CatmullRomCurve3([v3(s * 2.55, 4.70, 0), v3(s * 3.02, 4.86, .03), v3(s * 3.30, 5.28, .06), v3(s * 3.26, 5.82, .04)]), hg = new THREE.TubeGeometry(horn, 26, .15, 12), hp = hg.attributes.position, c = v3(), q = v3(); for (let i = 0; i <= 26; i++) { horn.getPointAt(i / 26, c); const k = Math.pow(1 - i / 26, .8) * (1 + .10 * Math.sin(i * 2.1)); for (let j = 0; j <= 12; j++) { const n = i * 13 + j; q.fromBufferAttribute(hp, n).sub(c).multiplyScalar(k).add(c); hp.setXYZ(n, q.x, q.y, q.z); } } hg.computeVertexNormals(); add(hg, bone, 0, 0, 0); add(new THREE.CylinderGeometry(.19, .19, .10, 16), gold, s * 2.60, 4.71, 0).rotation.z = Math.PI / 2 - s * .3;
    // a lantern on each side
    add(new THREE.CylinderGeometry(.012, .012, .42, 6), iron, s * 2.32, 4.06, .22); add(new THREE.SphereGeometry(.17, 20, 14).scale(1, 1.25, 1), keep(new THREE.MeshStandardMaterial({ color: "#d8301c", emissive: "#ff3a18", emissiveIntensity: 2.2, roughness: .7 })), s * 2.32, 3.66, .22); for (const y of [3.45, 3.87]) add(new THREE.CylinderGeometry(.10, .10, .05, 14), iron, s * 2.32, y, .22);
  }
  add(fit(new THREE.BoxGeometry(5.1, .34, .42), 3, .4), wood, 0, 4.33, 0); add(fit(new THREE.BoxGeometry(4.0, .24, .28), 3, .4), wood, 0, 3.74, 0); for (const s of [-1, 1]) add(new THREE.BoxGeometry(.10, .40, .48), gold, s * 2.56, 4.33, 0);
  // the roof: a bent slab with rows of tiles and gold ends
  const bend = x => .035 * x * x, RN = 27; for (const f of [1, -1]) { const slab = new THREE.BoxGeometry(5.7, .10, .62, 24, 1, 1), p = slab.attributes.position; for (let i = 0; i < p.count; i++) p.setY(i, p.getY(i) + bend(p.getX(i))); slab.computeVertexNormals(); const m = add(slab, tile, 0, 4.70, f * .24); m.rotation.x = f * .46; const rib = new THREE.InstancedMesh(new THREE.CylinderGeometry(.055, .055, .64, 10), tile, RN), cap = new THREE.InstancedMesh(new THREE.CylinderGeometry(.060, .060, .03, 12), gold, RN), M = new THREE.Matrix4(), Q = new THREE.Quaternion().setFromEuler(new THREE.Euler(Math.PI / 2, 0, 0)), O = v3(1, 1, 1); for (let i = 0; i < RN; i++) { const x = (i / (RN - 1) - .5) * 5.55; rib.setMatrixAt(i, M.compose(v3(x, bend(x) + .06, 0), Q, O)); cap.setMatrixAt(i, M.compose(v3(x, bend(x) + .06, f * .33), Q, O)); } m.add(rib, cap); }
  { const ridge = new THREE.TubeGeometry(new THREE.CatmullRomCurve3([-2.9, -1.5, 0, 1.5, 2.9].map(x => v3(x, 4.86 + bend(x), 0))), 40, .11, 12); add(ridge, tile, 0, 0, 0); }
  // the two leaves: planks, iron straps, studs, a ring, a seal
  const studs = new THREE.SphereGeometry(.052, 12, 8), leaves = [-1, 1].map(s => {
    const h = new THREE.Group(), w = 1.60, mid = -s * w / 2; h.position.x = s * 1.63; add(fit(new THREE.BoxGeometry(w, 3.56, .12), 1, 1), wood, mid, 1.80, 0, h); for (const y of [.42, 1.45, 2.35, 3.25]) { add(new THREE.BoxGeometry(w * .98, .17, .17), iron, mid, y, 0, h); const im = new THREE.InstancedMesh(studs, gold, 10), M = new THREE.Matrix4(); for (let i = 0; i < 10; i++) im.setMatrixAt(i, M.makeTranslation(mid + (i % 5 - 2) * .33, y, i < 5 ? .09 : -.09)); h.add(im); }
    add(new THREE.TorusGeometry(.15, .024, 10, 28), gold, -s * (w - .24), 1.76, .13, h); add(new THREE.SphereGeometry(.065, 14, 10), gold, -s * (w - .24), 1.92, .10, h); const pap = add(new THREE.PlaneGeometry(.36, .90, 1, 6), keep(new THREE.MeshStandardMaterial({ map: paperSeal(), roughness: .9, side: THREE.DoubleSide, emissive: "#ffffff", emissiveMap: paperSeal(), emissiveIntensity: .22, transparent: true })), -s * (w - .62), 2.72, .115, h); pap.rotation.z = s * .06; h.userData.paper = pap; g.add(h); return h;
  });
  // a chain across the gap, which snaps when the leaves move
  const link = new THREE.TorusGeometry(.075, .022, 8, 18).scale(1, 1.45, 1), chains = [], N = 17; for (const k of [1, -1]) for (let i = 0; i < N; i++) { const t = i / (N - 1), m = add(link, iron, (t - .5) * 2.7, 1.85 + k * (t - .5) * 1.7 - .22 * Math.sin(Math.PI * t), .20 + .02 * k); m.rotation.set(i % 2 ? Math.PI / 2 : 0, 0, Math.PI / 2 + k * .55); m.userData.v = v3(rnd(-2.5, 2.5), rnd(.5, 4), rnd(1.5, 5)); m.userData.w = v3(rnd(-9, 9), rnd(-9, 9), rnd(-9, 9)); chains.push(m); }
  return { group: g, leaves, chains, open(k, dt, snapped) { leaves[0].rotation.y = -k * 1.95; leaves[1].rotation.y = k * 1.95; if (snapped) for (const m of chains) { m.userData.v.y -= 11 * dt; m.position.addScaledVector(m.userData.v, dt); if (m.position.y < .06) { m.position.y = .06; m.userData.v.multiplyScalar(.4); m.userData.v.y = Math.abs(m.userData.v.y); } m.rotation.x += m.userData.w.x * dt; m.rotation.y += m.userData.w.y * dt; } for (const l of leaves) { const p = l.userData.paper; p.material.opacity = clamp(1.2 - k * 2.4, 0, 1); p.material.color.setRGB(1, 1 - k, 1 - k); } }, dispose: () => own.forEach(m => m.dispose()) };
}
