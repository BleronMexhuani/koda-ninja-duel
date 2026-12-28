// The wardrobe: loads Blender-made parts, dyes them and dresses the shared skeleton.
import { ROBES } from "./robes.js";
import { ARMS, PACKS, COLOURS } from "./armoury.js";
import "./crafted.js";
import "./drawn.js";
import { fileAt } from "./at.js";
import * as THREE from "./vendor/three.module.js";

// Material slots, in the order art/rig.py numbers them
export const SLOT = Object.fromEntries([..."CSHABTLMEWGKDXFNPVQR"].map((k, i) => [k, i]));
const N = 20;
//            C    S    H    A    B    T    L    M    E    W    G    K    D    X    F    N    P    V    Q    R  (Q and R: brocade on the ground of B and of A)
const ROUGH = [.86, .55, .60, .82, .82, .58, .55, .30, .12, .10, .60, .88, .62, .24, .80, .95, .36, .48, .66, .66];
const METAL = [0,   0,   0,   0,   0,   .15, 0,   .92, 0,   0,   0,   0,   0,   0,   0,   0,   0,   .05, 0,   0];
const BUMP  = [.8, .22, .9, 1.0, 1.0, .70, .85, .22, 0,   0,   0,   1.5, .8,  .05, .5,  1.3, .06, .35, .8,  .8];
const KIND  = [0,   1,   2,   0,   0,   0,   3,   1,   1,   1,   1,   1,   2,   1,   1,   1,   1,   2,   0,   0]; // weave, pores, strands, hide
const arr = (a, f = v => v) => a.map(v => f(v).toFixed(3)).join(",");

/* One tiling texture holds four height maps: weave, grain, strands, hide. */
let detail = null;
function detailTexture() {
  if (detail) return detail;
  const S = 256, d = new Uint8Array(S * S * 4), T = Math.PI * 2;
  let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const lattice = n => { const g = Float32Array.from({ length: n * n }, rnd), m = i => ((i % n) + n) % n; return (x, y) => { const u = x * n, v = y * n, a = Math.floor(u), b = Math.floor(v), s = t => t * t * (3 - 2 * t), p = s(u - a), q = s(v - b), G = (i, j) => g[m(j) * n + m(i)]; return (G(a, b) * (1 - p) + G(a + 1, b) * p) * (1 - q) + (G(a, b + 1) * (1 - p) + G(a + 1, b + 1) * p) * q; }; };
  const n8 = lattice(8), n24 = lattice(24), n64 = lattice(64), n128 = lattice(128), col = Float32Array.from({ length: S }, rnd);
  const cells = Array.from({ length: 220 }, () => [rnd(), rnd()]);
  for (let y = 0; y < S; y++) for (let x = 0; x < S; x++) {
    const u = x / S, v = y / S, i = (y * S + x) * 4, a = Math.sin(u * T * 32), b = Math.sin(v * T * 32), over = Math.sin(u * T * 16) * Math.sin(v * T * 16) > 0;
    d[i] = 255 * (.35 + .35 * (over ? Math.abs(a) : Math.abs(b)) + .3 * n64(u, v));
    d[i + 1] = 255 * (.45 * n24(u, v) + .25 * n64(u, v) + .3 * n128(u, v));
    { const q = (u * S + n8(u, v) * 7) / 3, k = Math.floor(q), f = q - k, w = f * f * (3 - 2 * f), h = j => col[(j * 3) % 255]; d[i + 2] = 255 * (.7 * (h(k) * (1 - w) + h(k + 1) * w) + .3 * n64(u, v)); }
    let p = 9, q = 9; for (const c of cells) { let dx = Math.abs(c[0] - u), dy = Math.abs(c[1] - v); if (dx > .5) dx = 1 - dx; if (dy > .5) dy = 1 - dy; const r = dx * dx + dy * dy; if (r < p) { q = p; p = r; } else if (r < q) q = r; }
    d[i + 3] = 255 * Math.min(1, (Math.sqrt(q) - Math.sqrt(p)) * 34 * .8 + .2 * n128(u, v));
  }
  detail = new THREE.DataTexture(d, S, S); detail.wrapS = detail.wrapT = THREE.RepeatWrapping; detail.magFilter = THREE.LinearFilter; detail.minFilter = THREE.LinearMipmapLinearFilter; detail.generateMipmaps = true; detail.anisotropy = 4; detail.needsUpdate = true;
  return detail;
}

/* A physically based material that reads its surface type from the vertex colour's alpha.
   scale: size of the detail texture in metres. */
export const wind = { value: 0 };
/* Woven patterns and embroidery (art/motifs.py): two stacks of square tiles, shared by every outfit. */
const ARM = { at: ".170, 1.375, -.005", dir: "0.6428, -0.7660, 0.", up: "0.7660, 0.6428, 0." }; // the arm as it was cut: from the shoulder down and out
const loom = { weave: { value: null }, thread: { value: null } };
let spun = null;
export const spin = () => spun ||= Promise.all([["weave", 512, "weave"], ["thread", quality.lite ? 512 : 1024, "thread", "stitch"]].map(async ([n, S, ...files]) => {
  const ims = await Promise.all(files.map(f => new THREE.ImageLoader().loadAsync(fileAt(`parts/${quality.lite && f !== "weave" ? "lite/" : ""}${f}.webp`)))), ks = ims.map(im => Math.round(im.height / im.width)), k = ks.reduce((a, b) => a + b), all = new Uint8Array(S * S * 4 * k); let at = 0;
  ims.forEach((im, i) => { const cv = Object.assign(document.createElement("canvas"), { width: S, height: S * ks[i] }), g = cv.getContext("2d", { willReadFrequently: true }); g.drawImage(im, 0, 0, S, S * ks[i]); all.set(g.getImageData(0, 0, S, S * ks[i]).data, at); at += S * S * 4 * ks[i]; });
  const t = new THREE.DataArrayTexture(all, S, S, k); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.magFilter = THREE.LinearFilter; t.minFilter = THREE.LinearMipmapLinearFilter; t.generateMipmaps = true; t.anisotropy = 4; t.needsUpdate = true; loom[n].value = t;
})).catch(e => { spun = null; throw e; });
// The needlework is a large picture. On a slow connection nobody waits for it: it appears on the cloth when it is there.
const soon = p => Promise.race([p, new Promise(r => setTimeout(r, 2500))]);
const WEAVE = Object.fromEntries("seigaiha asanoha shippo kikko karakusa kumo lacing plume net".split(" ").map((k, i) => [k, i])), THREAD = Object.fromEntries("waves flames clouds flock ridges petals gate crow dragon lotus cranes maple bamboo bolts snow koi phoenix moon web".split(" ").map((k, i) => [k, i]));
/* What is sewn on each outfit. a, b, q, r, t: [pattern, tile in metres, how much shows in thread, how much in the weave itself] for the cloth in colour A, in B, the two brocades and the trim.
   hem: [picture, lowest point, height, times around, slot]; cuff: [picture, distance from the shoulder, height]; art: [picture, x, y, size] on the back; crest: the same on both sides of the chest. */
const SEWN = {
  wanderer: { a: ["karakusa", .30, 0, .20], b: ["asanoha", .22, 0, .22], q: ["shippo", .11, .9, 0], r: ["asanoha", .16, .8, 0], hem: ["flames", .775, .13, 5, "A"], cuff: ["flames", .235, .085], art: ["gate", 0, 1.285, .20] },
  shinobi: { a: ["net", .10, 0, .20], b: ["asanoha", .20, 0, .30], q: ["asanoha", .14, .8, 0], r: ["shippo", .12, .8, 0], art: ["gate", 0, 1.275, .17], crest: ["gate", .078, 1.335, .046] },
  rogue: { a: ["karakusa", .24, 0, .2], b: ["kikko", .20, 0, .2], q: ["karakusa", .14, .8, 0], r: ["karakusa", .14, .8, 0] },
  duelist: { a: ["seigaiha", .24, 0, .16], b: ["seigaiha", .34, 0, .16], q: ["shippo", .11, .9, 0], r: ["shippo", .12, .8, 0], hem: ["waves", .16, .22, 5, "B"], cuff: ["waves", .285, .10], art: ["dragon", 0, 1.255, .27], crest: ["gate", .080, 1.325, .046] },
  kimono: { a: ["seigaiha", .28, 0, .20], b: ["shippo", .16, 0, .2], q: ["kikko", .15, .9, 0], r: ["shippo", .12, .8, 0], hem: ["waves", .14, .30, 4, "A"], cuff: ["waves", .275, .14], art: ["cranes", 0, 1.24, .26] },
  monk: { a: ["kumo", .34, 0, .22], b: ["kikko", .16, .75, 0], q: ["kikko", .16, .9, 0], r: ["shippo", .12, .8, 0], hem: ["petals", .40, .11, 7, "A"], cuff: ["petals", .325, .075], art: ["lotus", 0, 1.25, .26] },
  crow: { a: ["plume", .20, 0, .35], b: ["plume", .16, 0, .2], q: ["plume", .16, .8, 0], r: ["plume", .16, .8, 0], hem: ["flock", .25, .34, 3, "A"], cuff: ["flock", .36, .10], art: ["crow", 0, 1.22, .28] },
  vanguard: { a: ["asanoha", .15, 0, .28], b: ["net", .10, 0, .2], q: ["asanoha", .14, .8, 0], r: ["shippo", .12, .8, 0] }, regent: { a: ["karakusa", .20, .75, .12], b: ["kikko", .13, .35, .2], q: ["kikko", .15, .9, 0], r: ["shippo", .12, .8, 0], hem: ["flames", .665, .10, 6, "A"] },
  samurai: { a: ["lacing", .11, .55, .2], b: ["shippo", .20, 0, .2], q: ["shippo", .12, .9, 0], r: ["kikko", .13, .8, 0] },
};
for (const id in ROBES) SEWN[id] = ROBES[id].sewn;
// Armour of the same cut is forged from another metal for every suit: [plates, fittings]
const PLATES = { rivergeneral: ["#2f6fa8", "#d8ecf8"], seawall: ["#3f8f7c", "#e6c676"], tigerstripe: ["#2b2b31", "#f0902c"], hollowknight: ["#e9edf4", "#7fa6cc"], towerplate: ["#7a2026", "#f2cf86"], nightregent: ["#39408f", "#d5dcff"], whiteregent: ["#f3f1ea", "#5a8fd0"], goldregent: ["#f0b63c", "#fff2c8"] };
function forged(g, name, outfit) {
  const to = PLATES[outfit] || ROBES[outfit]?.plates; if (!to || !name.startsWith("outfit_")) return g; const kept = g.userData.forged ||= new Map(); if (kept.has(outfit)) return kept.get(outfit);
  const A = g.attributes.color, C = new Uint8Array(A.array), rich = name.includes("regent"), T = to.map(c => new THREE.Color(c).toArray()), sum = [0, 0, 0, 0], n = [0, 0, 0, 0], group = new Int8Array(A.count).fill(-1), lum = i => .3 * (C[i] / 255) ** 2 + .6 * (C[i + 1] / 255) ** 2 + .1 * (C[i + 2] / 255) ** 2;
  for (let i = 0; i < A.count; i++) { const o = i * 4, s = C[o + 3] & 63, warm = (C[o + 2] / (C[o] || 1)) ** 2; if (s !== SLOT.M && !(s === SLOT.L && lum(o) > .16) && s !== SLOT.D && (rich || s !== SLOT.C || C[o + 2] <= C[o])) continue; const k = s === SLOT.C ? 2 : s === SLOT.L || s === SLOT.D ? 3 : (warm < (rich ? .34 : .75)) !== rich ? 1 : 0; group[i] = k; sum[k] += lum(o); n[k]++; }
  for (let i = 0; i < A.count; i++) { const k = group[i]; if (k < 0) continue; const o = i * 4, f = Math.min(1.6, .35 + .65 * lum(o) / (sum[k] / n[k])) * (k === 2 ? .42 : k === 3 ? .55 : .9), t = T[k & 1]; for (let e = 0; e < 3; e++) C[o + e] = Math.min(255, Math.round(Math.sqrt(t[e] * f) * 255)); }
  const out = new THREE.BufferGeometry(); Object.assign(out, { attributes: { ...g.attributes, color: new THREE.BufferAttribute(C, 4, true) }, index: g.index, name: g.name }); out.userData = g.userData; kept.set(outfit, out); return out;
}
/* What the Workshop has forged carries a mark in its colours: bit 128 for the weapon in the hand, bit 32 for what is worn on the back. The surface lights it up. */
function marked(g, bit) {
  if (g.userData.marked) return g.userData.marked; const A = g.attributes.color, C = new Uint8Array(A.array); for (let i = 3; i < C.length; i += 4) C[i] |= bit;
  const out = new THREE.BufferGeometry(); Object.assign(out, { attributes: { ...g.attributes, color: new THREE.BufferAttribute(C, 4, true) }, index: g.index, name: g.name }); out.userData = g.userData; return g.userData.marked = out;
}
const GLOW = pal => "#" + (/G#(\w+) M#\w+ C#\w+$/.exec(COLOURS[pal] || "")?.[1] || "ffb45a");
export const cutOf = outfit => ROBES[outfit]?.cut || outfit; // whose shape an outfit has
const GLOVES = { vanguard: "#17191f", regent: "#7a5220", wanderer: "#3a281c", shinobi: "#20262e", rogue: "#33241a", crow: "#15131a", samurai: "#1f1a1c" };
export function sew(mat, outfit) {
  const u = mat.userData.u, s = SEWN[outfit], g = GLOVES[cutOf(outfit)]; if (g) { const c = new THREE.Color(g); u.uGlove.value.set(c.r, c.g, c.b, 1); } else u.uGlove.value.set(0, 0, 0, 0); u.uSewn.value = s ? 1 : 0; if (!s) return; const none = [-1, 0, 1, 0];
  ["a", "b", "q", "r", "t"].forEach((k, i) => { const p = s[k] || (k === "t" ? ["kikko", .085, 0, .30] : null); u.uPat.value[i].set(...(p ? [WEAVE[p[0]], 1 / p[1], p[2], p[3]] : none)); });
  const h = s.hem; u.uHem.value.set(...(h ? [THREAD[h[0]], h[1], h[2], h[3]] : none)); u.uHemS.value.set(h ? SLOT[h[4] || "A"] : -1, 0, 0, 0); const c = s.cuff; u.uCuff.value.set(...(c ? [THREAD[c[0]], c[1], c[2], 0] : none));
  for (const [k, v] of [["art", u.uArt], ["crest", u.uCrest]]) v.value.set(...(s[k] ? [THREAD[s[k][0]], s[k][1], s[k][2], s[k][3]] : none));
}
export function surfaceMaterial({ scale = 7, rim = 0, flat = false, map = null, strands = false, share = null, solid = false, moss = false, drawn = false } = {}) {
  const m = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 1, metalness: 1, side: THREE.DoubleSide, flatShading: flat, map });
  if (map) m.alphaToCoverage = true;
  if (strands) m.defines.STRANDS = 1; else if (map) m.defines.SKINMAP = 1; if (quality.lite) m.defines.LITE = 1; if (quality.ultra) m.defines.ULTRA = 1; if (drawn) m.defines.TOON = 1; if (solid) m.defines.SOLID = 1; if (moss) m.defines.MOSS = 1; // every surface pays only for what it uses
  const u = m.userData.u = {
    uDye: { value: Array.from({ length: N }, () => new THREE.Color(1, 1, 1)) }, uDetail: { value: detailTexture() }, uScale: { value: scale },
    uRim: { value: new THREE.Color("#ffffff") }, uRimK: { value: rim }, uFlash: { value: new THREE.Color(0, 0, 0) }, uGlow: { value: 2.2 },
    uWind: wind, uFrost: { value: 0 }, uStone: { value: 0 }, uBurnt: { value: 0 }, uGone: { value: 0 }, uGoneC: { value: new THREE.Color("#000000") }, uSway: { value: new THREE.Vector3() }, uTuck: { value: 0 }, uAside: { value: 0 }, uMask: { value: 0 }, uHat: { value: new THREE.Vector2(9, 0) }, uTaint: { value: new THREE.Color("#000000") }, uTaintK: { value: 0 }, uWet: { value: 0 }, uMoss: { value: 0 },
    uWeave: loom.weave, uThread: loom.thread, uSewn: { value: 0 }, uPat: { value: Array.from({ length: 5 }, () => new THREE.Vector4()) }, uHem: { value: new THREE.Vector4() }, uHemS: { value: new THREE.Vector4() }, uCuff: { value: new THREE.Vector4() }, uArt: { value: new THREE.Vector4() }, uCrest: { value: new THREE.Vector4() }, uGlove: { value: new THREE.Vector4() }, uHone: { value: 0 }, uBound: { value: 0 }, uRune: { value: .062 }, uHoneC: { value: new THREE.Color("#ffb45a") }, uBoundC: { value: new THREE.Color("#ffb45a") },
  };
  if (share) for (const k in u) if (k !== "uScale") u[k] = share.userData.u[k]; // one set of dyes and effects for a whole fighter
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, u);
    s.vertexShader = s.vertexShader.replace("#include <common>", "#include <common>\nuniform float uWind; uniform vec3 uSway; uniform float uTuck; uniform vec2 uHat; varying vec3 vRest; varying vec3 vHairT; varying vec3 vRestN; flat varying int vSlot; flat varying int vForge; bool hangs;")
      .replace("#include <color_vertex>", `vColor = vec4(1.); vColor.rgb = color.rgb * color.rgb; vSlot = int(color.a * 255. + .5); vForge = vSlot > 127 ? 1 : vSlot % 64 > 31 ? 2 : 0; hangs = vSlot % 128 > 63; vSlot = vSlot % 32;\n      #ifdef USE_SKINNING\n        if (skinIndex.x > ${CORD0}. - .5) hangs = false;\n      #endif\n`)
      .replace("#include <skinnormal_vertex>", `#include <skinnormal_vertex>
      #if defined(STRANDS) && defined(USE_SKINNING)
        { vec2 o = color.gb * 2. - 1.; vec3 t = vec3(o, 1. - abs(o.x) - abs(o.y)); if (t.z < 0.) t.xy = (1. - abs(t.yx)) * vec2(t.x >= 0. ? 1. : -1., t.y >= 0. ? 1. : -1.); vHairT = normalMatrix * (skinMatrix * vec4(normalize(t), 0.)).xyz; if (vSlot == 2) vColor.rgb = vec3(color.r * color.r); }
      #endif`)
      .replace("#include <begin_vertex>", `#include <begin_vertex>
      vRest = position; vRestN = normal;
      #ifdef SKINMAP
        if (position.z > .03 && position.y > 1.56) { vec2 d = position.xy - vec2(position.x < 0. ? -.032 : .032, 1.616); transformed.xy += d * vec2(.13, .24) * exp(-dot(d / vec2(.026, .020), d / vec2(.026, .020))); } // eyes as a painter would set them: a little larger
      #endif
      #ifdef USE_SKINNING
        if (uTuck > 0. && (vSlot == 0 || vSlot == 4 || uTuck > .03 && vSlot != 3 && position.y < .62)) { float j = skinIndex.x; vec2 leg = position.xz - vec2(position.x < 0. ? -.09 : .09, 0.); if ((abs(j - 9.5) < 1. || abs(j - 16.5) < 1. || j < .5) && length(leg) < .15 && dot(leg, normal.xz) > 0.) { vec3 up = normalize((getBoneMatrix(0.) * vec4(0., 1., 0., 0.)).xyz), leg = normalize((getBoneMatrix(j < 13. ? 9. : 16.) * vec4(0., 1., 0., 0.)).xyz); float inside = smoothstep(.12, .45, dot(up, leg)); /* a leg that kicks out of the cloth has its full shape */ transformed -= normal * inside * uTuck * smoothstep(uTuck > .03 ? .26 : .46, uTuck > .03 ? .40 : .60, position.y) * (1. - (vSlot == 4 ? smoothstep(.975, .995, position.y) : smoothstep(.99, 1.02, position.y))); } } // trousers stay under a long coat
      #endif
      #if defined(USE_SKINNING) && !defined(STRANDS) && !defined(SKINMAP)
        if (hangs) { float free = smoothstep(.0, .95, 1.04 - position.y), a = atan(position.x, position.z); transformed += uSway * free * 1.5 + vec3(sin(a), .0, cos(a)) * (.011 * sin(uWind * 1.5 + a * 3. + position.y * 6.) + .006 * sin(uWind * 3.7 + a * 5. - position.y * 9.)) * free; } // coat tails, skirts and cords trail behind and never hang still
      #endif
      #ifdef STRANDS
        if (vSlot == 2 && uHat.x < 8.) { vec2 e = vec2(position.x / .0745, (position.z - .02) / .098); float r = length(e), w = 1. - smoothstep(.004, .085 + .26 * clamp(r - 1.3, 0., 1.), 1.608 + uHat.x + uHat.y * position.z - position.y); if (r > 1.04) transformed.xz = mix(transformed.xz, vec2(0., .02) + e * vec2(.0745, .098) * (1.04 + .10 * min(1., r - 1.04)) / r, w); } /* under a hat hair lies flat and comes out below the rim */
        if (vSlot == 2) { float free = smoothstep(.02, .42, 1.62 - position.y) + smoothstep(.13, .24, length(position - vec3(0., 1.62, .03))) * .35; transformed += (uSway + vec3(.010 * sin(uWind * 1.7 + position.y * 9.), 0., .008 * sin(uWind * 2.3 + position.x * 14. + position.y * 7.))) * free; } // loose hair trails behind
      #endif
      if (vSlot == ${SLOT.F}) { float s = sin(uWind * 1.6 + position.x * .7 + position.z * .5) + .5 * sin(uWind * 4.3 + position.x * 5. + position.y * 7.); transformed += vec3(.020, .012, .014) * s * clamp(position.y + .8, 0., 2.); }`)
      .replace("#include <skinning_vertex>", `#include <skinning_vertex>
      #if defined(USE_SKINNING) && !defined(STRANDS) && !defined(SKINMAP)
        if (hangs) { // a leg that would come through pushes the cloth outward and the cloth lies over it
          vec3 P = skinned.xyz, way = vec3(0.), out0 = normalize((skinMatrix * vec4(normalize(vec3(position.x, 0., position.z + .005)), 0.)).xyz * mat3(bindMatrixInverse)); float far = 0.; /* outward in the world, whichever way the body is turned */
          for (int i = 0; i < 4; i++) {
            float s = i < 2 ? 1. : -1.; bool shin = i % 2 == 1; mat4 B = getBoneMatrix(shin ? (i < 2 ? 10. : 17.) : (i < 2 ? 9. : 16.)); vec3 a = (B * vec4(shin ? vec3(.100 * s, .495, .015) : vec3(.092 * s, .900, .0), 1.)).xyz, b = (B * vec4(shin ? vec3(.102 * s, .085, -.02) : vec3(.100 * s, .495, .015), 1.)).xyz;
            vec3 ab = b - a, o = out0; float lean = abs(dot(ab, o)) / length(ab); if (lean > .5) { vec3 top = vec3(0., 1., 0.) - ab * (ab.y / dot(ab, ab)); o = normalize(mix(o, normalize(top + o * .15), smoothstep(.5, .85, lean))); } /* over a raised thigh it lies on top */ vec3 n = cross(ab, o); float ln = length(n); if (ln < 1e-4) continue; n /= ln; float h = dot(P - a, n), r = (shin ? .072 : .092) + uTuck * .3; if (abs(h) > r * 2.1) continue; // how far the line that leaves the cloth passes the leg
            vec3 w = P - a; float d = dot(ab, ab), e = dot(ab, o), den = d - e * e, t = (dot(w, ab) - dot(w, o) * e) / max(den, 1e-5), k = clamp(t, 0., 1.), hit = dot(a + ab * k - P, o), side = length(a + ab * k - P - o * hit); if (side > r * 2.1) continue;
            float s1 = hit + sqrt(max(0., r * r - side * side)); float k1 = s1 > 0. ? min(s1, .34) * (1. - smoothstep(r * .75, r * 2.1, side)) * (1. - (shin ? smoothstep(.09, .17, s1) : smoothstep(.20, .32, s1))) : 0.; if (k1 > far) { far = k1; way = o; }
          }
          transformed = (bindMatrixInverse * vec4(P + way * far, 1.)).xyz;
        }
      #endif`);
    s.fragmentShader = s.fragmentShader.replace("#include <common>", `#include <common>
      varying vec3 vRest; varying vec3 vRestN; varying vec3 vHairT; flat varying int vSlot; flat varying int vForge; uniform float uHone, uBound, uRune, uWind; uniform vec3 uHoneC, uBoundC;
      uniform vec3 uDye[${N}]; uniform sampler2D uDetail;
      #if !defined(SOLID) && !defined(STRANDS) && !defined(SKINMAP)
      #define SEWN 1
      uniform highp sampler2DArray uWeave, uThread; uniform vec4 uPat[5], uHem, uHemS, uCuff, uArt, uCrest; float goldK = 0., silkK = 0.;
      #endif
      uniform vec2 uHat; uniform float uSewn; float scalpK = 0., gloveK = 0.; uniform vec4 uGlove; uniform float uScale, uRimK, uGlow, uFrost, uStone, uBurnt, uGone, uMoss, uAside, uMask, uTaintK, uWet; uniform vec3 uRim, uFlash, uGoneC, uTaint;
      const float ROUGH[${N}] = float[${N}](${arr(ROUGH)}); const float METAL[${N}] = float[${N}](${arr(METAL)}); const float BUMP[${N}] = float[${N}](${arr(BUMP)}); const int KIND[${N}] = int[${N}](${KIND.join(",")});
      #ifdef LITE
      vec4 tri(vec3 p, vec3 n, float k){ vec3 a = abs(n); return texture2D(uDetail, (a.y > a.x && a.y > a.z ? p.xz : a.x > a.z ? p.zy : p.xy) * k); } // one look instead of three
      #else
      vec4 tri(vec3 p, vec3 n, float k){ vec3 w = pow(abs(n), vec3(4.)); w /= w.x + w.y + w.z; return texture2D(uDetail, p.zy * k) * w.x + texture2D(uDetail, p.xz * k) * w.y + texture2D(uDetail, p.xy * k) * w.z; }
      #endif
      float hh, broad, crease = 0., inLips = 0., seam = 0.;
      #ifdef ULTRA
      float vh(vec3 p){ p = fract(p * vec3(.1031, .1030, .0973)); p += dot(p, p.yxz + 33.33); return fract((p.x + p.y) * p.z); }
      float vn(vec3 p){ vec3 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(mix(vh(i), vh(i + vec3(1., 0., 0.)), f.x), mix(vh(i + vec3(0., 1., 0.)), vh(i + vec3(1., 1., 0.)), f.x), f.y), mix(mix(vh(i + vec3(0., 0., 1.)), vh(i + vec3(1., 0., 1.)), f.x), mix(vh(i + vec3(0., 1., 1.)), vh(i + vec3(1.)), f.x), f.y), f.z); }
      float bend(vec3 p, vec3 c, float r){ p = (p - c) / r; return exp(-dot(p, p)); }
      #endif`)
      .replace("#include <color_fragment>", `
        #if defined(SOLID) && !defined(LITE)
        vec3 side3 = normalize(cross(dFdx(vRest), dFdy(vRest))); // the true side of a stone, so its grain does not smear over the edge
        #else
        vec3 side3 = normalize(vRestN);
        #endif
        vec4 dt = tri(vRest, side3, uScale), db = tri(vRest + .37, side3, uScale * .17);
        hh = dt[KIND[vSlot]]; broad = db.g;
        #ifdef ULTRA
        if (vSlot == 1) hh = .45 * hh + .55 * tri(vRest + .2, normalize(vRestN), uScale * 3.3).g; else if (KIND[vSlot] == 0 || KIND[vSlot] == 3) hh = .72 * hh + .28 * tri(vRest + .2, normalize(vRestN), uScale * 3.1)[KIND[vSlot]]; // pores and threads for the close look
        #endif
        #ifdef TOON
        hh = .5 + (hh - .5) * .16; broad = .5 + (broad - .5) * .25; // a drawing has no grain
        #endif
        #if defined(ULTRA) && !defined(SOLID) && !defined(TOON)
        if (vSlot == 0 || vSlot == 3 || vSlot == 4 || vSlot > 17) { // cloth folds where the body bends and hangs smoother in between
          vec3 p = vec3(abs(vRest.x), vRest.yz); float near = .30 + .70 * min(1., bend(p, vec3(.343, 1.168, 0.), .10) + bend(p, vec3(.10, .50, .0), .13) + bend(vec3(p.x * .5, p.yz), vec3(.05, 1.02, 0.), .11) + bend(p, vec3(.19, 1.33, 0.), .08) + bend(p, vec3(.09, .88, .06), .10));
          vec3 q = vRest * vec3(8., 19., 8.) + (vn(vRest * 5.) - .5) * 3.4 + vRest.x * 6.; float a = 1. - abs(vn(q) * 2. - 1.), b = 1. - abs(vn(q * 1.9 + 7.) * 2. - 1.); crease = (a * a * .72 + b * b * .28) * near;
        }
        #endif
        #ifndef SOLID
        if (uGone > 0.) { float g = db.g * .6 + dt.g * .4 + (vRest.y - 1.) * .12; if (g < uGone) discard; if (g < uGone + .05) hh = 0.; }
        #endif
        #ifdef STRANDS
          if (vSlot == 2 && vRest.y - 1.608 > uHat.x + uHat.y * vRest.z) discard; // what the hat covers
          if (uMask > .5 && vSlot == 2 && vRest.z > .035) { vec2 o = vec2(vRest.x / .092, (vRest.y - 1.572) / .122); if (dot(o, o) < 1.) discard; } // no strand in front of a mask
          if (uAside > .5 && vSlot == 2 && dot(vRest, vec3(.905, -.407, .127)) > -.632) { vec2 o = vec2(dot(vRest, vec3(-.139, 0., .990)) - .008, dot(vRest, vec3(.4027, .9135, .0566)) - 1.560) / vec2(.080, .108); if (dot(o, o) < 1.) discard; } // hair lies flat under a mask worn on the side
          { vec4 h = texture2D(map, vMapUv); vec2 px = fwidth(vMapUv) * vec2(1024., 1024.); float lod = log2(max(1., max(px.x, px.y * .5))); float a = min(1., h.a * (1. + lod * .30)); a = clamp((a - .22) * 3.2, 0., 1.); float root = step(.757, vMapUv.x) * step(vMapUv.x, .915); if (root > .5) { float soft = texture2D(map, vMapUv, 4.).a; a = clamp((soft * soft * 1.15 * mix(.55, 1., h.a) - .36) * 2.8 + .40, 0., 1.); h.r = mix(h.r, .62, .6); } // the roots thin out softly at the hairline
            #ifdef TOON
            a = clamp((a - .45) / max(fwidth(a), .08) + .5, 0., 1.); h.r = mix(.62, smoothstep(.30, .62, h.r) * .75 + .15, .42);
            #endif
            if (a < .1) discard; diffuseColor.a = a; diffuseColor.rgb = vec3(.42 + .88 * h.r) * mix(.52, 1., smoothstep(.01, .16, dot(uDye[2], vec3(.3, .55, .15)))); hh = h.r; broad = .5; }
        #endif
        vec3 dyeC = uDye[vSlot];
        #ifdef STRANDS
          if (vSlot == 2) dyeC /= 1. + .55 * smoothstep(.12, .70, dot(dyeC, vec3(.3, .55, .15))); // even white hair swallows light between the strands
        #endif
        #ifdef SKINMAP
          { vec4 h = texture2D(map, vMapUv);
            #ifdef TOON
            if (vSlot == 1) h.rgb = mix(h.rgb, texture2D(map, vMapUv, 4.).rgb, .75);
            #endif
            diffuseColor.rgb = h.rgb * 2.; hh = mix(hh, clamp(dot(h.rgb, vec3(.7)), 0., 1.), .5);
            if (vSlot == 2 && abs(vRest.x) < .0085 && vRest.y > 1.60 && vRest.z > .08) discard; // brows end before the bridge of the nose
            diffuseColor.a = 1.; if (vSlot == 8) dyeC = mix(vec3(1.), dyeC, clamp((1. - h.a) * 2., 0., 1.)); else if (vSlot != 1 && vSlot != 9) { float cut = vSlot == 2 ? mix(h.a, texture2D(map, vMapUv, 1.6).a, .75) : h.a; float a = clamp((cut - (vSlot == 2 ? .47 : .42)) / max(fwidth(cut), vSlot == 2 ? .22 : .1) + .5, 0., 1.); if (a < .1) discard; diffuseColor.a = a; } }
        #endif
        #ifdef SKINMAP
          float eyeFar = smoothstep(.0009, .0026, length(fwidth(vRest))); // how small the face is in the picture
          vec3 rootC = uDye[2] * mix(vec3(1.), vec3(.60, .44, .32), smoothstep(.12, .55, dot(uDye[2], vec3(.33)))); if (vSlot == 2) dyeC = rootC; // fair hair has darker, warmer roots and brows
          if (vSlot == 2) diffuseColor.rgb = vec3(.75 + .5 * clamp(diffuseColor.r, 0., 1.)), hh = .5, broad = .5; // brows take the colour of the hair, not black
        #endif
        diffuseColor.rgb *= vColor.rgb * dyeC;
        #ifdef SEWN
        if (uSewn > .5 && vRest.y < 1.50 && (vSlot == 3 || vSlot == 4 || vSlot == 5 || vSlot > 17)) { // where on the cut pattern are we: along a sleeve, or around the body in four panels
          vec3 p = vRest, a0 = vec3(abs(p.x), p.yz) - vec3(${ARM.at}), aD = vec3(${ARM.dir}), aU = vec3(${ARM.up}); float t = dot(a0, aD), off = dot(a0, aU); bool arm = t > .045 && abs(p.x) > .185 && p.y > .80;
          float th = atan(p.x, p.z + .004), tl = th - floor(th / 1.5708 + .5) * 1.5708, R = .150 + max(0., 1. - p.y) * .17, px = max(length(dFdx(p)), length(dFdy(p))); vec2 uv = arm ? vec2(off * sign(p.x), t) : vec2(tl * R, -p.y);
          vec4 w = vSlot == 3 ? uPat[0] : vSlot == 4 ? uPat[1] : vSlot == 18 ? uPat[2] : vSlot == 19 ? uPat[3] : uPat[4]; vec3 T = vSlot == 5 ? dyeC : uDye[5], other = vSlot == 3 || vSlot == 19 ? uDye[4] : uDye[3], m = vec3(0.);
          if (w.x > -.5) { vec3 k = textureLod(uWeave, vec3(uv * w.y, w.x), log2(max(1., px * w.y * 512.)) - .4).rgb; diffuseColor.rgb *= 1. + w.w * (max(k.r, k.g * .6) * 1.7 - .55); m = k * w.z; }
          vec3 e = vec3(0.); 
          if (!arm && uHem.x > -.5 && float(vSlot) == uHemS.x && p.y > uHem.y - .03 && p.y < uHem.y + uHem.z) e = textureLod(uThread, vec3(th / 6.28319 * uHem.w, clamp(1. - (p.y - uHem.y) / uHem.z, .004, .996), uHem.x), log2(max(1., px / uHem.z * float(textureSize(uThread, 0).x))) - .5).rgb;
          else if (arm && uCuff.x > -.5 && vSlot == 3 && t > uCuff.y && t < uCuff.y + uCuff.z) e = textureLod(uThread, vec3(off * sign(p.x) / (uCuff.z * 2.), clamp((t - uCuff.y) / uCuff.z, .004, .996), uCuff.x), log2(max(1., px / uCuff.z * float(textureSize(uThread, 0).x))) - .5).rgb;
          else if (!arm && (vSlot == 3 || vSlot == 4)) {
            vec2 q = p.z < 0. ? vec2(uArt.y - p.x, uArt.z - p.y) / uArt.w : vec2(abs(p.x) - uCrest.y, uCrest.z - p.y) / uCrest.w; float l = p.z < 0. ? uArt.x : uCrest.x, z = p.z < 0. ? uArt.w : uCrest.w;
            if (l > -.5 && max(abs(q.x), abs(q.y)) < .5) e = textureLod(uThread, vec3(q + .5, l), log2(max(1., px / z * float(textureSize(uThread, 0).x))) - .5).rgb;
          }
          m = max(m, e); float hi = .62 + .55 * m.b; diffuseColor.rgb = mix(diffuseColor.rgb, other * (dot(other, vec3(.3, .55, .15)) < .03 ? 1.8 : 1.) * hi, m.g); diffuseColor.rgb = mix(diffuseColor.rgb, T * 1.15 * hi, m.r); goldK = m.r; silkK = max(m.r, m.g);
        }
        #endif
        #ifdef SKINMAP
          if (vSlot == 1) {
            vec3 q = vec3(abs(vRest.x), vRest.yz); float up = step(1.42, q.y); vec3 k = diffuseColor.rgb; float lum = dot(k, vec3(.3, .55, .15));
            k = max(vec3(0.), mix(vec3(lum), k, 1.16)) * .90; // a little deeper, so light has somewhere to go
            float blush = exp(-dot((q - vec3(.044, 1.573, .098)) / vec3(.026, .020, .05), (q - vec3(.044, 1.573, .098)) / vec3(.026, .020, .05))) * .42 + exp(-dot((q - vec3(0., 1.574, .142)) / .017, (q - vec3(0., 1.574, .142)) / .017)) * .22 + smoothstep(.066, .080, q.x) * smoothstep(1.55, 1.58, q.y) * .6;
            k *= mix(vec3(1.), vec3(1.05, .84, .80), blush * up);
            float socket = exp(-dot((q - vec3(.032, 1.616, .10)) / vec3(.024, .013, .04), (q - vec3(.032, 1.616, .10)) / vec3(.024, .013, .04))); k *= mix(vec3(1.), vec3(.88, .78, .75), socket * up * .8 * (1. - .7 * eyeFar)); k *= 1. + .50 * socket * up * eyeFar;
            k *= mix(vec3(1.), vec3(.62, .50, .47), smoothstep(.0, .85, -vRestN.y) * up * .8); // under brow, nose, lip and chin
            float line = mix(mix(1.525, 1.646, smoothstep(-.025, .012, q.z)), 1.678 - q.x * .16, smoothstep(.05, .11, q.z)) + (hh - .5) * .008 + .003 * sin(vRest.x * 90.); float scalp = smoothstep(-.005, .015, q.y - line) * step(q.z, .125); scalpK = max(scalp, .75 * smoothstep(-.022, .010, q.y - line) * step(q.z, .125));
            k = mix(k, rootC * (.95 + .5 * hh) + k * .14, scalp * .92); k *= 1. - .30 * smoothstep(-.020, .004, q.y - line) * (1. - scalp); diffuseColor.rgb = k; // no bare edge under the hair
            float gt = dot(vec3(abs(vRest.x), vRest.yz) - vec3(${ARM.at}), vec3(${ARM.dir})); gloveK = uGlove.w * step(.42, gt) * step(gt, .598) * step(.3, abs(vRest.x)); // fingerless gloves
            if (gloveK > 0.) { float seam = smoothstep(.004, .0, abs(gt - .594)) + smoothstep(.0012, .0, abs(gt - .586)); diffuseColor.rgb = uGlove.rgb * (.75 + .5 * hh) * (1. - .45 * min(1., seam)); }
          }
          if (vSlot == 8 || vSlot == 9 && vRest.z > .085 && vRest.y > 1.58) diffuseColor.rgb *= mix(vec3(1.), mix(vec3(.42, .36, .35), vec3(1.), eyeFar), smoothstep(-.05, .62, vRestN.y)) * (1. + (vSlot == 8 ? 1.7 : .40) * eyeFar); // the lid throws a shadow on the eye; from far away it would swallow the eye, so it goes
        #endif
        #ifndef STRANDS
          diffuseColor.rgb *= mix(1., .62 + .62 * hh, BUMP[vSlot] > .6 ? .5 : .18) * mix(1., .80 + .4 * broad, .6);
        #endif
        #ifdef ULTRA
        if (vSlot == 0 || vSlot == 3 || vSlot == 4 || vSlot > 17) { float l = dot(diffuseColor.rgb, vec3(.3, .55, .15)); diffuseColor.rgb = mix(vec3(l), diffuseColor.rgb, .90) * mix(.80, 1.10, smoothstep(.0, .55, crease)) * mix(.90, 1.06, broad); } // worn high spots, deeper colour in the folds
        #endif
        #if defined(SEWN) && !defined(LITE)
        crease += silkK * .34; // thread stands on the cloth
        #endif
        if (!gl_FrontFacing && vSlot != 2 && vSlot != 17 && vSlot != 14) diffuseColor.rgb *= .5; // the inside of clothes
        #if defined(ULTRA) && defined(SOLID) && !defined(MOSS)
        if (vSlot == 11 || vSlot == 15) { // cut stone: cloudy tone, grit, pits, hairline cracks, and dirt with a little moss in the joints
          vec3 p = vRest; float px = length(fwidth(p)), close = smoothstep(.016, .004, px), big = vn(p * 1.1 + 3.), mid = vn(p * 6.3), grit = mix(.5, vn(p * 46.), close), sand = mix(.5, vn(p * 150.), smoothstep(.006, .0015, px)), pit = smoothstep(.34, .08, vn(p * 38.)) * close, crack = 0.; for (int i = 0; i < 2; i++) { vec2 u = p.xz / 1.9 + float(i) * .47, c = floor(u); vec3 r = vec3(vh(vec3(c, 3. + float(i))), vh(vec3(c, 7.)), vh(vec3(c, 11.))); if (r.x < .62) continue; u = fract(u) - .5; float a = r.y * 3.1416, run = dot(u, vec2(cos(a), sin(a))), off = dot(u, vec2(-sin(a), cos(a))) + (r.z - .5) * .2 + (vn(p * 3.7) - .5) * .15 + (vn(p * 14.) - .5) * .035, thin = .0035 * smoothstep(.40, .05, abs(run)); crack = max(crack, smoothstep(thin + px * .55, thin * .3, abs(off)) * smoothstep(.40, .30, abs(run))); }
          #ifdef TOON
          mid = .5 + (mid - .5) * .25; big = .5 + (big - .5) * .5; grit = sand = .5; pit = 0.;
          #endif
          if (vSlot == 11) { diffuseColor.rgb *= mix(.76, 1.12, mid) * mix(.82, 1.10, big) * (.86 + .28 * grit) * (.92 + .16 * sand) * (1. - .55 * crack) * (1. - .20 * pit); float old = smoothstep(.52, .80, vn(p * .62 + 20.)); diffuseColor.rgb = mix(diffuseColor.rgb, diffuseColor.rgb * vec3(.74, .76, .64), old * .6);
            float joint = smoothstep(.985, .80, vRestN.y) * step(abs(p.y + .02), .10); diffuseColor.rgb = mix(diffuseColor.rgb, mix(vec3(.085, .075, .060), vec3(.070, .095, .030), smoothstep(.45, .65, vn(p * 3.1 + 4.))), joint * (.45 + .45 * grit)); crease = mid * .30 + grit * .20 + sand * .06 - crack * .75 - pit * .35; }
          else { diffuseColor.rgb *= mix(.62, 1.18, mid) * mix(.75, 1.15, big) * (.74 + .5 * grit); crease = mid * .8 + grit * .35; }
        }
        #endif
        #ifdef MOSS
        if (uMoss > 0. && vSlot == 15) { // river stone: layers, lichen, and moss where rain settles
          vec4 d1 = tri(vRest + .11, normalize(vRestN), 1.7), d2 = tri(vRest, normalize(vRestN), 6.5); float lay = .5 + .5 * sin(vRest.y * 46. + d1.g * 9. + vRest.x * 11.); diffuseColor.rgb *= .70 + .22 * lay + .55 * d2.g; diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.46, .47, .38), smoothstep(.66, .74, d1.g + .20 * d2.g) * .55);
          float up = normalize(vRestN).y, ms = smoothstep(.62, .74, up * .55 + d1.g * .50 + d2.g * .22); diffuseColor.rgb = mix(diffuseColor.rgb, mix(vec3(.035, .070, .012), vec3(.150, .215, .045), d2.g * dt.g * 2.1), ms); }
        #endif
        if (vSlot == 16) diffuseColor.rgb *= vec3(.76, .75, .72); // lacquer, not a lamp
        diffuseColor.rgb *= 1. - .34 * uWet; if (uTaintK > .01) diffuseColor.rgb = mix(diffuseColor.rgb, uTaint * (.35 + .9 * hh), uTaintK * (vSlot == 2 ? .10 : .05 + .46 * smoothstep(.50, .64, broad + .09 * sin(vRest.y * 7. + vRest.x * 4.)))); // poison, blood and decay show on the body
        diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.30, .60, .84) * (.45 + .6 * hh), uFrost);
        diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.34, .31, .28) * (.5 + .9 * dt.g), uStone);
        diffuseColor.rgb *= 1. - .82 * uBurnt * smoothstep(.75, .35, broad + .2 * (1. - uBurnt));`)
      .replace("#include <roughnessmap_fragment>", `float roughnessFactor = clamp(ROUGH[vSlot] + (broad - .5) * .28 * step(.15, ROUGH[vSlot]) + (.5 - hh) * .16 * BUMP[vSlot], .06, 1.); 
        #ifdef SKINMAP
          if (vSlot == 1) { vec2 m = (vec2(vMapUv.x * 1024., (1. - vMapUv.y) * 2048.) - vec2(572., 700.)) / vec2(36., 46.); float lips = inLips = smoothstep(1.15, .75, length(m)); seam = lips * smoothstep(9., 3., abs(m.x * 36. + 4.)); float oil = exp(-pow(vRest.x / .021, 2.)) * smoothstep(1.55, 1.58, vRest.y) * step(.08, vRest.z); roughnessFactor = mix(roughnessFactor - .10 * oil, .40, lips); } // forehead, nose and lips shine a little more
        #endif
        roughnessFactor = mix(roughnessFactor, .20, max(uFrost * 1.1 * step(uWet, uFrost), uWet * .75)); roughnessFactor = mix(roughnessFactor, .95, uStone);
        #ifdef SEWN
        roughnessFactor = mix(roughnessFactor, .44 + .12 * goldK, silkK * (1. - uStone));
        #endif
        roughnessFactor = mix(mix(roughnessFactor, .95, scalpK), .62, gloveK);`)
      .replace("#include <metalnessmap_fragment>", `float metalnessFactor = METAL[vSlot] * (1. - uFrost) * (1. - uStone);
        #ifdef SEWN
        metalnessFactor = mix(metalnessFactor, .55, goldK * (1. - uFrost) * (1. - uStone));
        #endif`)
      .replace("#include <normal_fragment_maps>", `
        if (vSlot == ${SLOT.F}) normal = normalize(vNormal); // leaves are lit from both sides
        #if !defined(STRANDS) && !defined(LITE)
        { float b = BUMP[vSlot] * .0011 * (7. / uScale);
        #ifdef TOON
          b *= .25;
        #elif defined(ULTRA)
          if (vSlot == 1) b *= 2.1;
        #endif
           vec3 dpx = dFdx(-vViewPosition), dpy = dFdy(-vViewPosition); float w = KIND[vSlot] == 0 ? .0016 : 0.; float hx = dFdx(hh) * b + dFdx(broad) * w, hy = dFdy(hh) * b + dFdy(broad) * w; 
           #if defined(SOLID) && !defined(LITE)
           { vec3 q = abs(normalize(cross(dFdx(vRest), dFdy(vRest)))); float keep = smoothstep(.80, .96, abs(vRest.y) < .12 ? q.y : max(q.x, max(q.y, q.z))) * smoothstep(.10, .45, length(fwidth(vRest)) * uScale * 256.); hx *= keep; hy *= keep; crease *= mix(.35, 1., keep); } // no grain where a slanted edge or a very close look would show it as squares
           #endif
           vec3 r1 = cross(dpy, normal), r2 = cross(normal, dpx); float det = dot(dpx, r1);
          float fade = 1. - smoothstep(3., 9., length(vViewPosition)), far = 1. - smoothstep(9., 24., length(vViewPosition)); hx = hx * fade + dFdx(crease) * .0052 * far; hy = hy * fade + dFdy(crease) * .0052 * far; vec3 g = sign(det) * (hx * r1 + hy * r2); float steep = length(g) / max(abs(det), 1e-12); if (abs(det) > 1e-12) normal = normalize(abs(det) * normal - g / max(1., steep / .85)); }
        #endif`)
      .replace("#include <opaque_fragment>", `
        float ndv = clamp(dot(normalize(vViewPosition), normal), 0., 1.);
        if (vSlot == ${SLOT.S}) outgoingLight += diffuseColor.rgb * vec3(.30, .09, .05) * (.35 + pow(max(0., 1. - ndv), 2.)) * (reflectedLight.directDiffuse + reflectedLight.indirectDiffuse) * .75; // light bleeding through skin
        if (vSlot == 1) outgoingLight += reflectedLight.indirectDiffuse * vec3(.62, .50, .46); // a face never drowns in its own shadow
        #if defined(ULTRA) && !defined(TOON) && NUM_DIR_LIGHTS > 0
          if (vSlot == 1) for (int i = 0; i < min(2, NUM_DIR_LIGHTS); i++) { vec3 w = vec3(.44, .17, .08); float nl = dot(normal, directionalLights[i].direction); outgoingLight += diffuseColor.rgb * directionalLights[i].color * RECIPROCAL_PI * max(vec3(0.), clamp((vec3(nl) + w) / ((1. + w) * (1. + w)), 0., 1.) - max(nl, 0.)) * .8; } // light goes round the edge of a shadow, red furthest
        #endif
        #ifdef SKINMAP
          if (vSlot == 9 && vRest.y > 1.585) outgoingLight = (outgoingLight - totalSpecular) * vec3(.34, .22, .20); // the rim inside the lids is moist flesh, not a white line
          if (vSlot == 8) outgoingLight -= totalSpecular * .88 + reflectedLight.indirectDiffuse * vec3(.0, .04, .12); // the sky does not wash over the white
          if (vSlot == 8) { vec3 R = reflect(-normalize(vViewPosition), normal); outgoingLight += vec3(1., .98, .95) * (smoothstep(.965, .985, dot(R, vec3(-.43, .57, .70))) * .85 + smoothstep(.955, 1., dot(R, vec3(.40, -.38, .83))) * .10); } // the spark in the eye
        #endif
        if (vSlot == ${SLOT.F}) outgoingLight += diffuseColor.rgb * reflectedLight.directDiffuse * vec3(1.1, .8, .3) * .5; // and through leaves
        if (vSlot == ${SLOT.C} || vSlot == ${SLOT.A} || vSlot == ${SLOT.B} || vSlot > 17) outgoingLight += reflectedLight.indirectDiffuse * pow(max(0., 1. - ndv), 3.) * .5; // cloth fuzz
        if (vSlot == ${SLOT.G}) { outgoingLight = diffuseColor.rgb * uGlow * (.55 + .45 * ndv); float L = max(outgoingLight.r, max(outgoingLight.g, outgoingLight.b)); float pale = min(outgoingLight.r, min(outgoingLight.g, outgoingLight.b)) / max(L, .001); if (L > .85) outgoingLight *= (.85 + .55 * (1. - exp((.85 - L) * 1.2))) / L; outgoingLight *= 1. - .42 * smoothstep(.45, 1., pale) * (1.15 - .45 * ndv); } // a lamp has a shape and a colour, not just light
        if (inLips > 0.) outgoingLight -= totalSpecular * inLips * max(seam, .85 * pow(max(0., 1. - ndv), 2.)); // no edge light on the inside of the lips
        if (vSlot == ${SLOT.W} && vRest.y < 1.585) outgoingLight = (outgoingLight - totalSpecular * .8) * ${quality.lite ? .2 : .55}; // teeth and mouth lie in the shade of the lips
        #if defined(STRANDS) && NUM_DIR_LIGHTS > 0
          if (vSlot == 2) { // light runs along the strands in two bands
            vec3 T = normalize(vHairT), V = normalize(vViewPosition); outgoingLight -= totalSpecular * .85;
            for (int i = 0; i < min(2, NUM_DIR_LIGHTS); i++) { vec3 H = normalize(directionalLights[i].direction + V); float a = dot(normalize(T + normal * (hh - .5) * .5), H), b = dot(normalize(T + normal * (.25 + (hh - .5) * .6)), H), k = clamp(dot(normal, directionalLights[i].direction) * .7 + .4, 0., 1.);
              outgoingLight += directionalLights[i].color * k * (pow(max(0., 1. - a * a), 90.) * (.020 + .055 * hh * hh) * mix(.80, 1., clamp(dot(diffuseColor.rgb, vec3(2.2)), 0., 1.)) + diffuseColor.rgb * pow(max(0., 1. - b * b), 24.) * .55); }
            outgoingLight += (diffuseColor.rgb * 1.5 + .010) * vec3(.62, .58, .64) * (.45 + .55 * hh) * (.55 + .45 * normal.y) * .55 / (1. + 6. * dot(diffuseColor.rgb, vec3(.3, .55, .15))); // light from all around: hair never sinks into a black lump
            float L = max(outgoingLight.r, max(outgoingLight.g, outgoingLight.b)); if (L > .62) outgoingLight *= (.62 + .40 * (1. - exp((.62 - L) * 1.6))) / L; // fair hair shines, it does not glow
          }
        #endif
        #ifndef SOLID
        if (vSlot != ${SLOT.G}) { float L = max(outgoingLight.r, max(outgoingLight.g, outgoingLight.b)); if (L > .85) outgoingLight *= (.85 + .38 * (1. - exp((.85 - L) * 1.2))) / L; } // white silk and bare steel catch the sun without glaring
        #endif
        outgoingLight += uTaint * uTaintK * pow(max(0., 1. - ndv), 2.8) * (vSlot == 2 ? .22 : .85);
        outgoingLight += uRim * pow(max(0., 1. - ndv), 3.2) * uRimK * (.35 + .65 * smoothstep(-.3, .8, normal.y)) * (vSlot == 2 ? .20 : vSlot == ${SLOT.W} ? 0. : (1. - .95 * inLips) * (1. - scalpK) * (1. - .7 * gloveK)) + uFlash * (.025 + 1.05 * pow(max(0., 1. - ndv), 2.4));
        #if !defined(STRANDS) && !defined(SKINMAP) && !defined(SOLID)
        if (vForge == 1) { // forged steps: every one lights two more signs along the blade, and later ones its edge
          bool r = vRest.x < 0.; float u = ((r ? vRest.z : -vRest.z) + .005 - uRune * 2.3) / uRune, v = ((r ? .9322 : .9164) - vRest.y) / uRune, c = floor(u), w = fwidth(u);
          if (c >= 0. && c < uHone * 2. && abs(vRestN.x) > .45) { float h = fract(sin(c * 12.99 + 4.1) * 437.58), k = h < .5 ? -1. : 1.; vec2 q = vec2(u - c - .5, v);
            float d = min(max(abs(q.x - (h - .5) * .36) - .001, abs(q.y) - .21), min(max(abs(q.y - k * q.x * .8) * .78, abs(q.x) - .24), max(abs(q.y + k * .13), abs(q.x) - .17))); float g = smoothstep(.045 + w, .02, d) * .06 / (.06 + w * .5) * (.82 + .18 * sin(uWind * 1.7 - c * .8));
            outgoingLight = mix(outgoingLight, uHoneC * uGlow * .85, g) + uHoneC * smoothstep(.22, .0, d) * .10; }
          outgoingLight += uHoneC * pow(max(0., 1. - ndv), 2.6) * max(0., uHone - 1.) * .11;
        } else if (vForge == 2) { float f = fract(vRest.y * .9 - uWind * .16); outgoingLight += uBoundC * uBound * (pow(max(0., 1. - ndv), 2.2) * .30 + (vSlot == 7 || vSlot == 5 ? .16 : .035) * smoothstep(.12, .0, abs(f - .5)) * step(2.5, uBound)); }
        #endif
        #ifdef SKINMAP
        if (vSlot == 0) outgoingLight = mix(vec3(.006, .004, .004), uDye[1] * .26, eyeFar * .85); // lashes are lines, not cloth, and thin ones
        #endif
        #if defined(SOLID)
        if (vSlot != ${SLOT.G}) { float L = max(outgoingLight.r, max(outgoingLight.g, outgoingLight.b)); outgoingLight *= L > .9 ? (.9 + .35 * (1. - exp((.9 - L) * 1.4))) / L : 1.; } // painted posts shine, they are not lamps
        #endif
        #ifdef SKINMAP
        if (!(dot(abs(outgoingLight), vec3(1.)) < 9.)) outgoingLight = diffuseColor.rgb * .35; // where skin is folded flat, light has no direction
        outgoingLight = clamp(outgoingLight, 0., mix(2., .9, inLips));
        #endif
        if (uGone > 0.) outgoingLight = mix(outgoingLight, uGoneC, step(hh, 0.));
        #include <opaque_fragment>
        #if defined(TOON) && !defined(STRANDS) && !defined(SKINMAP)
        gl_FragColor.a = vSlot == ${SLOT.F} ? .2 : .50 + .02 * float(vSlot); // tells the pen what this is
        #endif
        #ifdef STRANDS
        gl_FragColor.a = gl_FragColor.a < .62 ? gl_FragColor.a * .7 : 1.; // the pen draws no line around the ends of a strand
        #endif`);
  };
  m.customProgramCacheKey = () => "koda-surface" + (strands ? "-hair" : map ? "-skin" : "") + Object.keys(m.defines).join("");
  return m;
}

/* ---------- parts ---------- */
const cache = new Map();
export const MORPHS = ["blink", "shout"], MORPH = .04;
export function parsePart(buf) {
  const n = new DataView(buf).getUint32(0, true), head = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 4, n))), at = 4 + n;
  return { head, geos: head.meshes.map(m => {
    const g = new THREE.BufferGeometry(), A = (T, off, c, norm) => new THREE.BufferAttribute(new T(buf, at + off, m.n * c), c, norm);
    g.setAttribute("position", A(Float32Array, m.pos, 3)); g.setAttribute("normal", A(Int8Array, m.nor, 4, true)); g.setAttribute("color", A(Uint8Array, m.col, 4, true));
    if (m.joi !== undefined) { g.setAttribute("skinIndex", A(Uint8Array, m.joi, 4)); g.setAttribute("skinWeight", A(Uint8Array, m.wei, 4, true)); }
    if (m.uv !== undefined) g.setAttribute("uv", A(Uint16Array, m.uv, 2, true));
    if (m.morph) { g.morphTargetsRelative = true; g.morphAttributes.position = MORPHS.map(k => { const s = new Int16Array(buf, at + m.morph[k], m.n * 4), d = new Float32Array(m.n * 3); for (let i = 0; i < m.n; i++) for (let c = 0; c < 3; c++) d[i * 3 + c] = s[i * 4 + c] / 32767 * MORPH; return new THREE.BufferAttribute(d, 3); }); }
    g.setIndex(new THREE.BufferAttribute(new (m.big ? Uint32Array : Uint16Array)(buf, at + m.idx, m.i), 1)); g.name = m.name; g.userData.keep = true;
    return g;
  }) };
}
export const quality = { lite: false, ultra: false }; // phones load the lighter copies
const ONLY_FULL = /^((face_|props|a_).*\.bin|(mark|iris)_.*)$/; // these have no lighter copy
const get = (name, f) => { const k = (quality.lite && !ONLY_FULL.test(name) ? "lite/" : quality.ultra && /^(hair_|strands)/.test(name) ? "hd/" : "") + name; if (!cache.has(k)) cache.set(k, f(fileAt(`parts/${k}`)).catch(e => { cache.delete(k); throw e; })); return cache.get(k); };
const texture = url => new THREE.TextureLoader().loadAsync(url).then(t => { t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; return t; });
export const picture = name => get(name + ".webp", texture);
const raw = url => fetch(url).then(r => { if (!r.ok) throw Error(`${url}: ${r.status}`); return r.arrayBuffer(); });
// The light face: the same points and expressions, drawn with fewer triangles
const lightFace = name => get(name + ".idx", url => Promise.all([raw(url), full(name)]).then(([b, g0]) => { const n = new DataView(b).getUint32(0, true), h = JSON.parse(new TextDecoder().decode(new Uint8Array(b, 4, n))), g = new THREE.BufferGeometry(); Object.assign(g, { attributes: g0.attributes, morphAttributes: g0.morphAttributes, morphTargetsRelative: true, name: g0.name }); g.userData = { keep: true, head: { ...g0.userData.head, zones: h.zones }, all: [g] }; g.setIndex(new THREE.BufferAttribute(new Uint16Array(b, 4 + n, h.i), 1)); return g; }));
export const part = name => quality.lite && name.startsWith("face_") ? lightFace(name) : made(name) || full(name);

/* ---------- the armoury: weapons and back items put together from shared parts (art/forge.py) in colours of their own (art/armoury.py) ---------- */
export const kindOf = weapon => ARMS[weapon]?.of || weapon; // how a weapon is held, carried and swung
const built = new Map();
function made(name) {
  const [, how, id] = /^(hold|worn|back)_(.+)$/.exec(name) || [], it = how === "back" ? PACKS[id] : ARMS[id]; if (!it) return null;
  const k = quality.lite + name; if (!built.has(k)) built.set(k, build(how, it).catch(e => { built.delete(k); throw e; })); return built.get(k);
}
// Places a weapon goes to: where its grip is, where it points and where its edge looks, each as [out to the left, up, forward], and the bone that carries it
const n3 = v => { const l = Math.hypot(...v); return v.map(x => x / l); }, x3 = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const PLACE = {
  hold: [{ at: [-.5415, .9322, -.005], d: [0, 0, 1], y: [0, -1, 0] }],
  left: { at: [.5274, .9164, -.005], d: [0, 0, -1], y: [0, -1, 0], on: "handL" },
  katana: [{ at: [.165, 1.055, .085], back: .108, d: [.10, -.32, -1], y: [0, 1, 0], on: "hips" }],
  odachi: [{ at: [-.215, 1.52, -.150], back: .150, d: [.62, -.95, -.02], y: [.8, .5, 0], on: "chest" }],
  daggers: [1, -1].map(q => ({ at: [q * .075, 1.075, -.150], back: .072, d: [q * .9, -.42, 0], y: [0, 1, 0], on: "hips" })),
  fan: [{ at: [-.10, 1.04, -.165], d: [.42, 1, -.10], y: [1, -.42, 0], on: "chest", size: .62 }],
  scythe: [{ at: [.05, 1.10, -.185], d: [-.53, .85, 0], y: [.85, .53, 0], on: "chest" }],
};
async function build(how, it) {
  const lots = []; // [part, place, along, size]
  if (how === "back") for (const [p, x = 0, s = 1] of it.parts) lots.push([p, null, x, s]);
  else { const own = it.cover && how === "worn" ? it.parts.filter(p => /^(hilt|guard|hang)_/.test(p[0])) : it.parts; for (const pl of how === "hold" ? it.of === "daggers" ? [...PLACE.hold, PLACE.left] : PLACE.hold : PLACE[it.of]) { for (const [p, x = 0, s = 1] of own) lots.push([p, pl, x, s]); if (it.cover && how === "worn") lots.push([it.cover, pl, it.of === "odachi" ? .15 : .107, it.of === "odachi" ? 1.45 : 1]); } }
  const geos = await Promise.all(lots.map(l => full("k_" + l[0]))), nv = geos.reduce((n, g) => n + g.attributes.position.count, 0), ni = geos.reduce((n, g) => n + g.index.count, 0);
  const P = new Float32Array(nv * 3), R = new Int8Array(nv * 4), C = new Uint8Array(nv * 4), J = new Uint8Array(nv * 4), W = new Uint8Array(nv * 4), I = new (nv > 65535 ? Uint32Array : Uint16Array)(ni), G = PLACE.hold[0].at, tint = COLOURS[it.pal].split(" ").map(c => [SLOT[c[0]], ...new THREE.Color(c.slice(1)).toArray().map(Math.sqrt)]); let v = 0, q = 0;
  geos.forEach((g, n) => {
    const [, pl, along, size] = lots[n], A = g.attributes, p = A.position.array, r = A.normal.array, c = A.color.array, N = A.position.count, on = pl?.on ? JOINTS.indexOf(pl.on) : -1; let D, Y, Z, O, k = size;
    if (pl) { D = n3(pl.d); const t = D[0] * pl.y[0] + D[1] * pl.y[1] + D[2] * pl.y[2]; Y = n3(pl.y.map((a, i) => a - D[i] * t)); Z = x3(D, Y); const m = pl.size || 1; k = size * m; O = pl.at.map((a, i) => a + D[i] * (along * m - (pl.back || 0))); }
    for (let i = 0; i < N; i++) {
      const a = i * 3, b = i * 4, o = (v + i) * 3, u = (v + i) * 4;
      if (pl) { const x = (p[a + 2] - G[2]) * k, y = (G[1] - p[a + 1]) * k, z = (p[a] - G[0]) * k; for (let e = 0; e < 3; e++) { P[o + e] = O[e] + D[e] * x + Y[e] * y + Z[e] * z; R[u + e] = Math.round(D[e] * r[b + 2] - Y[e] * r[b + 1] + Z[e] * r[b]); } }
      else for (let e = 0; e < 3; e++) { P[o + e] = p[a + e]; R[u + e] = r[b + e]; }
      const slot = c[b + 3] & 63, T = tint[slot - 21]; for (let e = 0; e < 3; e++) C[u + e] = T ? Math.round(c[b + e] * T[e + 1]) : c[b + e]; C[u + 3] = T ? c[b + 3] - slot + T[0] : c[b + 3];
      if (on >= 0) { J[u] = on; W[u] = 255; } else for (let e = 0; e < 4; e++) { J[u + e] = A.skinIndex.array[b + e]; W[u + e] = A.skinWeight.array[b + e]; }
    }
    const x = g.index.array; for (let i = 0; i < x.length; i++) I[q + i] = x[i] + v; v += N; q += x.length;
  });
  const g = new THREE.BufferGeometry(); for (const [n, a, s, norm] of [["position", P, 3], ["normal", R, 4, true], ["color", C, 4, true], ["skinIndex", J, 4], ["skinWeight", W, 4, true]]) g.setAttribute(n, new THREE.BufferAttribute(a, s, norm));
  g.setIndex(new THREE.BufferAttribute(I, 1)); g.userData = { keep: true, head: {}, share: 1 }; g.userData.all = [g]; return g;
}
function full(name) {
  return get(name + ".bin", url => raw(url).then(b => { const p = parsePart(b), g = p.geos[0]; g.userData.head = p.head; g.userData.all = p.geos; p.geos.forEach((x, i) => { x.userData.share = p.head.meshes[i].share || 1; }); if (name.startsWith("face_")) wideEyes(g); if (/^(outfit|add)_.*_f$/.test(name)) p.geos.forEach(slim); return g; }));
}

/* Women's sleeves lie closer to the shoulder and the upper arm: cloth that stands far from the arm comes nearer, and the shoulder line falls softly. */
function slim(g) {
  const P = g.attributes.position; for (let i = 0; i < P.count; i++) {
    const x = P.getX(i), y = P.getY(i), z = P.getZ(i), s = x < 0 ? -1 : 1, a = Math.abs(x) - .160, b = y - 1.375, c = z + .005, t = Math.max(-.02, Math.min(.30, a * .6428 - b * .766)); if (y < 1.12 || a < -.085) continue;
    const dx = a - t * .6428, dy = b + t * .766, d = Math.hypot(dx, dy, c), k = Math.min(1, Math.max(0, (a + .085) / .085)) * Math.min(1, (y - 1.12) / .10); if (d < .046) continue;
    const f = 1 + ((.046 + (d - .046) * .50) / d - 1) * k * k * (3 - 2 * k); P.setXYZ(i, s * (.160 + t * .6428 + dx * f), 1.375 - t * .766 + dy * f, -.005 + t * 0 + c * f);
  }
}

/* Drawn heroes have larger eyes than people: everything around the two eyes grows a little, lids, lashes and their blink included. The bridge of the nose stays where it is, or it would fold over itself. */
function wideEyes(g, grow = .17, reach = .036) {
  const P = g.attributes.position, C = g.attributes.color.array, M = g.morphAttributes.position || [], box = [new THREE.Box3(), new THREE.Box3()], p = new THREE.Vector3();
  for (let i = 0; i < P.count; i++) if (C[i * 4 + 3] === SLOT.E) box[P.getX(i) > 0 ? 1 : 0].expandByPoint(p.fromBufferAttribute(P, i));
  if (box[0].isEmpty() || box[1].isEmpty()) return;
  const eyes = box.map(b => b.getCenter(new THREE.Vector3()));
  for (let i = 0; i < P.count; i++) { p.fromBufferAttribute(P, i); const c = eyes[p.x > 0 ? 1 : 0]; if (Math.abs(p.y - c.y) > reach || Math.abs(p.z - c.z) > .05) continue; const dx = p.x - c.x, dy = p.y - c.y, r = Math.hypot(dx * .82, dy) / reach; if (r >= 1) continue; const f = 1 - r * r, k = grow * f * f * (1 + .6 * r * r), mid = Math.min(1, Math.abs(p.x) / .012); P.setXYZ(i, p.x + dx * k * .9 * mid * mid * (3 - 2 * mid), p.y + dy * k * 1.12, p.z); for (const m of M) m.setXYZ(i, m.getX(i) * (1 + k), m.getY(i) * (1 + k * 1.2), m.getZ(i)); }
}

/* Four triangles for every one, bent the way the surface curves (curved point-normal patches): round cheeks, lids and fingers. */
function rounder(g0) {
  if (g0.userData.round) return g0.userData.round;
  const A = g0.attributes, M = g0.morphAttributes.position || [], n = A.position.count, I = g0.index.array, mid = new Map(), pairs = [], out = new Uint32Array(I.length * 4);
  const edge = (a, b) => { const k = a < b ? a * n + b : b * n + a; let v = mid.get(k); if (v === undefined) { mid.set(k, v = n + pairs.length / 2); pairs.push(a, b); } return v; };
  for (let i = 0, o = 0; i < I.length; i += 3, o += 12) { const a = I[i], b = I[i + 1], c = I[i + 2], x = edge(a, b), y = edge(b, c), z = edge(c, a); out.set([a, x, z, x, b, y, z, y, c, x, y, z], o); }
  const N = n + pairs.length / 2, grow = (t, avg) => { const s = t.itemSize, B = new t.array.constructor(N * s); B.set(t.array.subarray(0, n * s)); if (avg) for (let i = 0; i < pairs.length; i += 2) for (let c = 0; c < s; c++) B[(n + i / 2) * s + c] = (t.array[pairs[i] * s + c] + t.array[pairs[i + 1] * s + c]) / 2; return new THREE.BufferAttribute(B, s, t.normalized); };
  const g = new THREE.BufferGeometry(), P = grow(A.position, true), R = grow(A.normal, true), C = grow(A.color, true), J = grow(A.skinIndex), W = grow(A.skinWeight), a = new THREE.Vector3(), b = new THREE.Vector3(), na = new THREE.Vector3(), nb = new THREE.Vector3(), d = new THREE.Vector3();
  for (let i = 0; i < pairs.length; i += 2) {
    const p = pairs[i], q = pairs[i + 1], v = n + i / 2; a.fromBufferAttribute(A.position, p); b.fromBufferAttribute(A.position, q); na.fromBufferAttribute(A.normal, p).normalize(); nb.fromBufferAttribute(A.normal, q).normalize(); d.copy(b).sub(a);
    if (na.dot(nb) > .2) { const x = d.dot(na) / 8, y = -d.dot(nb) / 8; P.array[v * 3] -= na.x * x + nb.x * y; P.array[v * 3 + 1] -= na.y * x + nb.y * y; P.array[v * 3 + 2] -= na.z * x + nb.z * y; }
    C.array[v * 4 + 3] = A.color.array[p * 4 + 3]; const w = new Map(); for (const u of [p, q]) for (let k = 0; k < 4; k++) { const f = A.skinWeight.array[u * 4 + k]; if (f) { const j = A.skinIndex.array[u * 4 + k]; w.set(j, (w.get(j) || 0) + f); } }
    const top = [...w].sort((x, y) => y[1] - x[1]).slice(0, 4), sum = top.reduce((s, x) => s + x[1], 0) || 1; let left = 255; top.forEach(([j, f], k) => { const h = k === top.length - 1 ? left : Math.min(left, Math.round(f / sum * 255)); left -= h; J.array[v * 4 + k] = j; W.array[v * 4 + k] = h; });
  }
  g.setAttribute("position", P); g.setAttribute("normal", R); g.setAttribute("color", C); g.setAttribute("uv", grow(A.uv, true)); g.setAttribute("skinIndex", J); g.setAttribute("skinWeight", W); g.morphTargetsRelative = true; g.morphAttributes.position = M.map(m => grow(m, true));
  g.setIndex(new THREE.BufferAttribute(out, 1)); g.name = g0.name; g.userData = { keep: true }; return g0.userData.round = g;
}
/* ---------- painted faces: scars, war paint and eye patterns go onto a copy of the face picture ---------- */
// [colour, strength]: a colour of the look, a fixed colour, or a tint of the skin itself
export const MARKS = { scar: [[.98, .50, .45], .9], claws: [[.98, .48, .42], .9], band: ["a", .88], kabuki: ["#a8121b", .92], tears: ["a", .92], fang: ["a", .92], moon: ["a", .95], runes: ["#141018", .88], flame: ["#141018", .85], freckles: [[.66, .42, .32], .9], plaster: ["#efe6d6", .97], shade: ["#0e0b10", .85], stubble: ["hairC", .62], mole: ["#2a1712", .95] };
const enc = v => (v = Math.min(1, Math.max(0, v)), Math.round(255 * (v <= .0031308 ? v * 12.92 : 1.055 * v ** (1 / 2.4) - .055)));
async function painted(L) {
  const base = await picture("face_" + L.face); if (!L.mark && !L.iris) return base;
  const [mark, iris] = await Promise.all([L.mark && MARKS[L.mark] ? picture("mark_" + L.mark).catch(() => null) : null, L.iris ? picture("iris_" + L.iris).catch(() => null) : null]), im = base.image, W = im.width, H = im.height, k = W / 1024;
  const cv = Object.assign(document.createElement("canvas"), { width: W, height: H }), g = cv.getContext("2d"); g.drawImage(im, 0, 0); g.globalCompositeOperation = "source-atop";
  if (mark) {
    const [c, a] = MARKS[L.mark], skin = new THREE.Color(SKINS[L.skin] || L.skin), t = Array.isArray(c) ? c : new THREE.Color(L[c] || c).toArray().map((v, i) => v / Math.max(.05, skin.toArray()[i])), m = mark.image, tint = Object.assign(document.createElement("canvas"), { width: m.width, height: m.height }), q = tint.getContext("2d");
    q.drawImage(m, 0, 0); q.globalCompositeOperation = "source-in"; q.fillStyle = `rgb(${t.map(v => enc(v * .5)).join(",")})`; q.fillRect(0, 0, m.width, m.height); g.globalAlpha = a; g.drawImage(tint, 0, 0, 754 * k, 1414 * k); g.globalAlpha = 1;
  }
  if (iris) g.drawImage(iris.image, 764 * k, 0, 250 * k, 506 * k);
  const tex = new THREE.CanvasTexture(cv); tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 4; tex.userData = { own: true }; return tex;
}

export const SKINS = { ivory: "#eec2a3", sand: "#e2ae86", honey: "#c98d60", bronze: "#9c6440", umber: "#6b4029", ash: "#c3b7b4" };
export const FEMALE = new Set(["sharp", "gentle", "bold", "fair", "soft", "wise", "fiery"]);
export const DEFAULT_LOOK = { face: "calm", hair: "spiky", outfit: "wanderer", gear: "", back: "scarf", weapon: "katana", skin: "sand", hairC: "#2a1c16", eyes: "#7a4a1e", a: "#8f3526", b: "#2a3247", t: "#b98d4c", build: 1 };
const MASKED = new Set(["cat", "fox", "wolf", "bear", "hawk", "rabbit", "monkey", "hollow", "oni", "crow"]);
const NO_HAIR = new Set(["hood", "kabuto", "wrap", "fleece"]), HAT = { straw: [.052, 0], bandana: [.012, .20], bowler: [.036, 0], chef: [.044, 0], desert: [.034, .20] }; // where a hat begins: height over the ears, and how much higher at the brow
export const STAVES = new Set(["staff", "ringstaff"]);

export function partList(L) {
  const s = FEMALE.has(L.face) ? "f" : "m", out = ["face_" + L.face, `outfit_${cutOf(L.outfit)}_${s}`, ...(ROBES[L.outfit]?.add || []).map(a => `add_${a}_${s}`)];
  if (NO_HAIR.has(L.gear)) out.push("hair_shaved"); else out.push("hair_" + L.hair);
  if (L.gear) out.push("gear_" + L.gear);
  if (L.back) out.push("back_" + L.back);
  if (L.extra) out.push(...L.extra); // the giants wear pieces nobody can buy
  if (L.weapon) { out.push("hold_" + L.weapon); if (!STAVES.has(kindOf(L.weapon))) out.push("worn_" + L.weapon); }
  return out;
}
// A look from the server leaves out an empty head or back slot
export const fullLook = L => (L ? { ...DEFAULT_LOOK, back: "", ...L } : { ...DEFAULT_LOOK });
export const loadLook = L => { L = fullLook(L); return Promise.all([...partList(L).map(part), picture("face_" + L.face), ...(L.mark ? [picture("mark_" + L.mark).catch(() => {})] : []), ...(L.iris ? [picture("iris_" + L.iris).catch(() => {})] : [])]); };

export function dye(mat, L) {
  const d = mat.userData.u.uDye.value, set = (k, c) => d[SLOT[k]].set(c);
  set("S", SKINS[L.skin] || L.skin); set("H", L.hairC); set("A", L.a); set("B", L.b); set("T", L.t); set("E", L.eyes); set("V", L.feather || "#26262e"); set("Q", L.b); set("R", L.a);
  d[SLOT.H].multiplyScalar(1.15);
}

const DIGITS = [..."imrpt"].flatMap(f => [1, 2, 3].map(n => f + n));
const JOINTS = "hips spine chest neck head armL foreL handL fingL thighL shinL footL armR foreR handR fingR thighR shinR footR staff tailA1 tailA2 tailA3 tailA4 tailA5 tailB1 tailB2 tailB3 tailB4 f2L f3L thL f2R f3R thR".split(" ").concat([..."LR"].flatMap(s => DIGITS.map(d => d + s)), ["cord0", "cord1", "cord2", "cord3"]); // order used by the part files

// Where the two eyes are, seen from the head bone. Every face has its own.
function eyesOf(g, head) {
  if (g.userData.eyes) return g.userData.eyes; const P = g.attributes.position, C = g.attributes.color, box = [new THREE.Box3(), new THREE.Box3()], p = new THREE.Vector3(), w = C.array;
  for (let i = 0; i < P.count; i++) if (w[i * 4 + 3] === SLOT.E) box[P.getX(i) > 0 ? 1 : 0].expandByPoint(p.fromBufferAttribute(P, i));
  return g.userData.eyes = box.map(b => { const c = b.getCenter(new THREE.Vector3()); c.z = b.max.z + .004; return c.applyMatrix4(head); });
}

/* Hand shapes: bend of the three joints of index, middle, ring and little finger, then thumb [across the palm, bend, tip], then how far the fingers fan out, then the thumb's swing toward them. Radians. */
export const SHAPE = {
  relax: [[.22, .42, .22], [.32, .50, .26], [.40, .56, .28], [.46, .56, .28], [.25, .25, .20], .0],
  open:  [[.02, .10, .05], [.00, .10, .05], [.03, .12, .05], [.06, .16, .06], [.05, .05, .00], .35],
  blade: [[.05, .10, .06], [.04, .10, .06], [.06, .11, .06], [.09, .13, .06], [.30, .30, .35], -1.35, -.30],
  ready: [[.10, .22, .12], [.16, .28, .15], [.22, .33, .17], [.28, .36, .18], [.28, .28, .25], -.55, -.10],
  flat:  [[-.10, .0, .0], [-.10, .0, .0], [-.10, .0, .0], [-.10, .0, .0], [.0, .0, .0], -1.4, -.42],
  tiger: [[-.10, .0, .0], [-.10, .0, .0], [1.25, 1.25, .55], [1.25, 1.25, .55], [.0, .0, .0], -1.4, -.42],
  claw:  [[.10, .75, .50], [.14, .80, .52], [.18, .82, .52], [.20, .85, .55], [.30, .45, .35], .6],
  fist:  [[1.18, 1.48, .72], [1.24, 1.52, .72], [1.28, 1.52, .72], [1.30, 1.48, .72], [.63, -.18, 1.12], -1.1, -.54],
  sword: [[.02, .06, .04], [.04, .08, .04], [1.26, 1.52, .72], [1.28, 1.48, .72], [.72, -.18, 1.10], -1.3, -.81],
  grip:  [[1.00, 1.32, .80], [1.08, 1.38, .82], [1.14, 1.38, .82], [1.10, 1.12, .60], [.20, .85, 1.0], -.3, -.31],
};
// clip -> [left, right], each [shape, roll of the palm (+ turns it down), wrist back, wrist toward the little finger] in radians
const h = (shape, roll = 0, back = 0, side = 0) => ({ shape: SHAPE[shape], roll, back, side });
const GRIP = h("grip"), LEFT = h("grip", .3), FISTS = [h("fist", .35), h("fist", .35)];
const HANDS = {
  idle: [h("blade", .5, .25), h("fist", .35)], run: [h("blade"), h("blade")], punch: [h("fist", .3), h("fist", 1.2)], kick: FISTS, uppercut: [h("fist", .3), h("fist", -1.2)],
  throw: [h("blade", .4, .3), h("sword", .9)], cast: [h("claw", .9, 1.0), h("claw", .9, 1.0)], slash: [h("blade", .4, .2), h("blade", 1.0)], slam: [h("open", 1.3, .9), h("open", 1.3, .9)],
  summon: [h("claw", -.6, .4), h("claw", -.6, .4)], crush: [h("fist", .3), h("claw", .6, .5)], backflip: FISTS, leap: FISTS, dive: [h("blade", .3), h("fist", 1.0)], guard: FISTS, block: FISTS,
  hurt: [h("relax", .3), h("relax", .3)], hurt2: [h("relax", .3), h("relax", .3)], dodge: [h("blade", .4), h("blade", .4)], stagger: [h("relax", .3), h("relax", .3)], stun: [h("relax"), h("relax")], meditate: [h("relax", -1.2), h("relax", -1.2)],
  ko: [h("relax"), h("relax")], victory: [h("fist"), h("fist")], proud: [h("fist"), h("relax", .2)], m_idle: [h("blade", 0, .2), GRIP], m_glide: [h("relax"), GRIP], m_swing: [GRIP, GRIP], m_raise: [h("claw", -.4, .3), GRIP], m_cast: [h("claw", .9, .8), GRIP], m_guard: [GRIP, GRIP],
};
/* Hand signs are placed in front of the chest instead of following the clip: where the wrist goes, where the fingers point and where the palm faces,
   each as [out to the hand's own side, forward, up]. Without a place the arm keeps the clip's pose and only the hand turns. */
const sign = (shape, at, dir, palm) => ({ shape: SHAPE[shape], roll: 0, back: 0, side: 0, at, dir, palm });
const IN = [-1, 0, 0], UP = [0, .10, 1], BACK = [0, -1, 0];
const PRAY = [sign("flat", [.030, .25, -.15], UP, IN), sign("flat", [.030, .25, -.15], UP, IN)];
const TIGER = [sign("tiger", [.030, .25, -.145], UP, IN), sign("tiger", [.030, .25, -.155], UP, IN)];
const CROSS = [sign("sword", [.012, .24, -.14], [0, .05, 1], IN), sign("sword", [.125, .292, .0], [-1, 0, .10], BACK)];
const PALM = [sign("flat", [.036, .25, -.13], UP, IN), sign("fist", [.115, .25, -.045], [-1, 0, .05], BACK)];
HANDS.pray = PRAY;
const SIGNS = [[PRAY, CROSS, TIGER], [PALM, PRAY, TIGER], [CROSS, PALM, TIGER]], BEAT = .27; // three signs, one flowing into the next, then the last one is held
const glide = t => { t = Math.min(1, Math.max(0, t)); return t * t * t * (t * (t * 6 - 15) + 10); };
// A hand on its way from one sign to the next: it opens a little, and the fingers follow one another from the index to the little finger
function between(p, q, f) {
  const g = glide(f), mix = (a, b, u = g) => a.map((v, i) => v + (b[i] - v) * u), A = p.shape, B = q.shape, S = []; for (let i = 0; i < 5; i++) S.push(mix(A[i], B[i], glide(f * 1.28 - [.07, .14, .21, .28, 0][i])));
  S.push(A[5] + (B[5] - A[5]) * g, (A[6] || 0) + ((B[6] || 0) - (A[6] || 0)) * g); return { shape: S, roll: 0, back: 0, side: 0, at: p.at && q.at ? mix(p.at, q.at) : null, dir: mix(p.dir, q.dir), palm: mix(p.palm, q.palm), part: .042 * Math.sin(Math.PI * g), exact: true };
}
HANDS.idle = [sign("ready", null, [-.22, .72, .62], [-.90, .10, -.30]), sign("fist", null, [-.42, .84, .30], [-.86, -.40, -.10])];
HANDS.step = HANDS.stepb = HANDS.idle;
for (const c of ["k_idle", "k_hit", "o_idle", "o_hit", "m_hit"]) HANDS[c] = [GRIP, GRIP];
HANDS.d_idle = HANDS.d_hit = [LEFT, GRIP]; HANDS.f_idle = [h("relax", -.4), GRIP]; HANDS.f_hit = [h("blade", .3, .3), GRIP]; HANDS.s_idle = [h("blade", .5, .3), GRIP]; HANDS.s_hit = [h("open", .3, .2), GRIP]; HANDS.w_guard = HANDS.w_block = [h("flat", .8, .5), GRIP];
// Where the second hand holds a long weapon, measured along it from the first, and during which movements
const SECOND = { katana: -.125, odachi: -.20, staff: -.34, ringstaff: -.34 }, BOTH = new Set(["k_idle", "k_hit", "o_idle", "o_hit", "m_swing", "m_hit", "m_guard", "drawn"]);
/* How somebody stands there when nobody attacks. The free hand has its own shape, and every weapon a place: where the right hand is,
   where the weapon points and where its edge looks, each as [out to the right, forward, up] from the ground under the fighter. */
const HIP = sign("fist", [.262, .050, -.375], [-.66, .62, -.42], [-.40, -.70, -.60]);
HANDS.swagger = [HIP, h("relax", .2)];
HANDS.folded = [sign("relax", [-.085, .222, -.235], [-.88, -.36, .30], [.36, -.92, 0]), sign("flat", [-.045, .150, -.300], [-.84, -.50, .16], [.50, -.86, 0])];
HANDS.drawn = [sign("fist", [.245, .13, -.40], [-.50, .80, -.33], [-.80, -.50, -.30]), h("relax", .2)];
HANDS.beckon = [sign("relax", null, [.05, .62, .78], [-.10, -.78, .62]), h("relax", .2)];
HANDS.perch = [sign("relax", null, [-.22, .70, -.68], [-.25, -.66, -.70]), h("relax", .3)];
const READY = sign("grip", [.20, .27, -.26], [-.62, .72, .10], [-.10, -.30, -.95]), SHOWN = new Set(["swagger", "folded", "drawn", "beckon", "perch"]), COME = [HANDS.beckon[0], sign("claw", null, [.05, .50, .86], [-.10, -.86, .50])];
const pole = (at, aim) => ({ staff: { at, aim }, ringstaff: { at, aim } }), SHOULDER = { at: [.285, .235, 1.19], aim: [.06, -.70, .72], edge: [0, .7, .7] };
const CARRY = {
  swagger: { odachi: SHOULDER, scythe: { at: [.40, .17, .87], aim: [.03, .02, 1], edge: [.80, .60, 0] }, ...pole([.40, .17, .83], [.03, .02, 1]) },
  folded: pole([.37, .20, .80], [.0, -.05, 1]),
  drawn: { daggers: { at: [.27, .27, .93], aim: [-.25, .85, -.10] }, scythe: { at: [.38, .20, .96], aim: [.62, .28, .72], edge: [.2, .9, -.3] }, ...pole([.37, .24, .98], [.62, .30, .72]) },
  beckon: { katana: { at: [.36, -.13, .84], aim: [.34, -.55, -.60], edge: [.3, -.6, -.7] }, odachi: SHOULDER, daggers: { at: [.34, -.12, .84], aim: [.25, .55, -.75] }, fan: { at: [.36, -.12, .86], aim: [.45, -.50, -.60], edge: [.7, .2, -.6] }, scythe: { at: [.40, -.06, .90], aim: [.25, -.60, .74], edge: [.1, -.7, -.7] }, ...pole([.38, -.08, .90], [.20, -.62, .74]) },
  perch: { katana: { at: [.30, .33, .80], aim: [0, .06, -1], edge: [0, 1, 0] }, odachi: { at: [.27, .24, .80], aim: [.10, -.66, .74], edge: [0, .7, .7] }, scythe: { at: [.36, .22, .87], aim: [.05, .0, 1], edge: [.80, .60, 0] }, ...pole([.36, .22, .78], [.05, 0, 1]) },
};
const AWAY = { folded: new Set(["katana", "odachi", "daggers", "fan", "scythe"]), drawn: new Set(["katana"]), perch: new Set(["daggers", "fan"]) }; // arms crossed or a hand on the hilt: the blade is in its sheath
export const stowed = (pose, weapon) => !!AWAY[pose]?.has(kindOf(weapon));
HANDS.m_idle = [sign("blade", [.015, .22, -.17], [-.05, .16, 1], IN), GRIP];

const T = { m: new THREE.Matrix4(), n: new THREE.Matrix4() }; for (const k of "abcdegsw") T[k] = new THREE.Vector3(); T.k = new THREE.Vector3(); for (const k of ["q", "p", "cq"]) T[k] = new THREE.Quaternion();
const SHOULDERS = new THREE.Vector3(0, 1.375, .005); // the point hand signs are measured from

/* Fifteen finger joints, each hinged the way the hand itself is built. */
export class Hand {
  constructor(s, bones, inv, J) {
    const P = n => new THREE.Vector3(...J[n + s]), rot = m => new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().extractRotation(m)), wrist = new THREE.Vector3().setFromMatrixPosition(new THREE.Matrix4().copy(inv["hand" + s]).invert());
    const frame = (d, n) => { const y = d.clone().normalize(), x = y.clone().cross(n).normalize(); return new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().makeBasis(x, y, x.clone().cross(y))); };
    const across = P("i1").sub(P("p1")).normalize(), along = P("m1").sub(wrist).normalize(), palm = across.clone().cross(along).multiplyScalar(s === "L" ? -1 : 1).normalize();
    this.bone = bones["hand" + s]; this.sign = s === "L" ? 1 : -1; this.rest = rot(new THREE.Matrix4().copy(inv["hand" + s]).invert()); this.frame = frame(along, palm); this.joints = [];
    const spreadOf = f => { const d = P(f + "2").sub(P(f + "1")).normalize(); return Math.atan2(d.dot(across), d.dot(along)); }, mid = spreadOf("m");
    [..."imrpt"].forEach((f, k) => {
      let parent = this.bone, pq = this.rest, pp = wrist;
      for (let n = 1; n < 4; n++) {
        const at = P(f + n), d = P(f + (n + 1)).sub(at), nrm = f === "t" ? palm.clone().multiplyScalar(.55).addScaledVector(across, -.85) : palm, q = frame(d, nrm), b = new THREE.Bone();
        b.name = f + n + s; b.position.copy(at).sub(pp).applyQuaternion(pq.clone().invert()); parent.add(b); bones[b.name] = b;
        inv[b.name] = new THREE.Matrix4().compose(at, q, new THREE.Vector3(1, 1, 1)).invert();
        if (n > 1) { const w = f === "t" ? .97 : n === 2 ? .95 : .94; b.scale.set(w, 1, w); } // fingers taper toward the tip
        this.joints.push({ b, k, n, base: pq.clone().invert().multiply(q), fan: n === 1 && f !== "t" ? spreadOf(f) - mid : 0, at: 0, fanAt: 0, turn: 0 });
        parent = b; pq = q; pp = at;
      }
    });
    const local = v => v.clone().applyQuaternion(this.rest.clone().invert());
    this.across = local(across); this.hold = local(P("m1").add(P("r1")).multiplyScalar(.5).addScaledVector(palm, .021).addScaledVector(along, -.014).sub(wrist)); // where a handle lies in the closed hand
    this.now = { roll: 0, back: 0, side: 0 }; this.q = new THREE.Quaternion(); this.r = new THREE.Quaternion(); this.e = new THREE.Euler(); this.v = new THREE.Vector3(); this.staff = s === "R" ? bones.staff : null; if (this.staff) this.staffAt = this.staff.position.clone();
    this.toBone = this.rest.clone().invert().multiply(this.frame); this.fromBone = this.toBone.clone().invert();
    this.arm = bones["arm" + s]; this.fore = bones["fore" + s]; this.chest = bones.chest; this.chestInv = inv.chest; this.raws = [this.arm, this.fore, this.bone].map(b => [b, new THREE.Quaternion()]);
    this.w = 0; this.wAt = 0; this.at = new THREE.Vector3(); this.dir = new THREE.Vector3(0, 0, 1); this.palm = new THREE.Vector3(0, -1, 0);
  }
  /* The mixer only writes a bone when its clip value changes, so what pose() adds has to come off again first. */
  undo() { if (!this.raw) return; for (const [b, q] of this.raws) b.quaternion.copy(q); if (this.staff) { this.staff.quaternion.copy(this.rawStaff); this.staff.position.copy(this.staffAt); } }
  pose(p, dt) {
    this.raw = true; for (const [b, q] of this.raws) q.copy(b.quaternion); if (this.staff) { this.rawStaff = (this.rawStaff || new THREE.Quaternion()).copy(this.staff.quaternion); this.staffAt.copy(this.staff.position); }
    const k = 1 - Math.exp(-dt * (p.exact ? 42 : 16)), N = this.now, S = p.shape; for (const x of ["roll", "back", "side"]) N[x] += (p[x] - N[x]) * k;
    this.r.setFromEuler(this.e.set(-N.back, N.roll * this.sign, N.side * this.sign, "YXZ")); this.bone.quaternion.multiply(this.q.copy(this.toBone).multiply(this.r).multiply(this.fromBone));
    if (p === GRIP && this.staff) { // the wrist gives way until the handle lies across the palm
      const st = this.staff, d = this.v.set(0, 1, 0).applyQuaternion(st.quaternion); if (d.dot(this.across) < 0) d.negate();
      this.q.setFromUnitVectors(this.across, d); const a = 2 * Math.acos(Math.min(1, Math.abs(this.q.w))); if (a > 1.25) this.r.identity().slerp(this.q, 1.25 / a), this.q.copy(this.r);
      this.bone.quaternion.multiply(this.q); st.quaternion.premultiply(this.q.invert()); st.position.copy(this.hold);
    }
    for (const j of this.joints) {
      j.at += (S[j.k][j.n - 1] - j.at) * k; j.fanAt += (S[5] - j.fanAt) * k;
      const turn = j.k === 4 && j.n === 1 ? S[6] || 0 : 0; j.turn += (turn - j.turn) * k;
      j.b.quaternion.copy(j.base).multiply(this.q.setFromEuler(this.e.set(j.at, 0, (j.fan * j.fanAt + j.turn) * this.sign, "ZXY")));
    }
    this.place(p, dt);
  }
  /* Brings the hand to its sign: two-bone reach for the arm, then the hand is turned in the chest's frame. */
  place(p, dt) {
    const k = 1 - Math.exp(-dt * (p.exact ? 42 : 24)), slow = 1 - Math.exp(-dt * 14), set = (v, [o, f, u]) => v.set(o * this.sign, u, f);
    if (p.dir) {
      const fresh = this.w < .02, to = fresh ? 1 : k; this.dir.lerp(set(T.a, p.dir), to); this.palm.lerp(set(T.a, p.palm), to);
      if (p.at) { set(T.a, p.at); T.a.x += (p.part || 0) * this.sign; this.at.lerp(T.a, this.wAt < .02 ? 1 : k); }
    }
    this.w += ((p.dir ? 1 : 0) - this.w) * slow; this.wAt += ((p.at ? 1 : 0) - this.wAt) * slow; if (this.w < .005) return;
    this.chest.updateWorldMatrix(true, false); const M = T.m.multiplyMatrices(this.chest.matrixWorld, this.chestInv); T.cq.setFromRotationMatrix(T.n.extractRotation(M));
    if (this.wAt > .005) {
      const S = T.s.setFromMatrixPosition(this.arm.matrixWorld.multiplyMatrices(this.arm.parent.matrixWorld, this.arm.matrix)); this.arm.updateWorldMatrix(true, true);
      const E = T.e.setFromMatrixPosition(this.fore.matrixWorld), W = T.w.setFromMatrixPosition(this.bone.matrixWorld), G = T.g.copy(this.at).add(SHOULDERS).applyMatrix4(M);
      const a = E.distanceTo(S), b = W.distanceTo(E), n = T.b.copy(G).sub(S), d = Math.min(n.length(), (a + b) * .995); n.normalize(); G.copy(S).addScaledVector(n, d);
      const x = (a * a + d * d - b * b) / (2 * a * d), pole = T.c.set(.62 * this.sign, -.78, -.12).applyQuaternion(T.cq); pole.addScaledVector(n, -pole.dot(n)).normalize();
      const K = T.k.copy(S).addScaledVector(n, a * x).addScaledVector(pole, a * Math.sqrt(Math.max(0, 1 - x * x)));
      this.aim(this.arm, T.a.copy(E).sub(S), T.d.copy(K).sub(S)); this.arm.updateWorldMatrix(false, true);
      E.setFromMatrixPosition(this.fore.matrixWorld); W.setFromMatrixPosition(this.bone.matrixWorld); this.aim(this.fore, T.a.copy(W).sub(E), T.d.copy(G).sub(E));
    }
    this.fore.updateWorldMatrix(true, false);
    const y = T.a.copy(this.dir).normalize(), z = T.b.copy(this.palm); z.addScaledVector(y, -z.dot(y)).normalize(); T.q.setFromRotationMatrix(T.n.makeBasis(T.c.copy(y).cross(z), y, z)).premultiply(T.cq).multiply(this.fromBone);
    this.bone.quaternion.slerp(T.q.premultiply(T.p.setFromRotationMatrix(T.n.extractRotation(this.fore.matrixWorld)).invert()), this.w);
  }
  /* Closes the left hand around the weapon the right hand carries: reach for the handle, then turn the knuckles along it. */
  grab(staff, along, on, dt) {
    this.gw = (this.gw || 0) + ((on ? 1 : 0) - (this.gw || 0)) * (1 - Math.exp(-dt * 18)); if (this.gw < .01) return; if (on) { this.along = along; this.what = staff; } staff = this.what;
    staff.updateWorldMatrix(true, false); this.reach(T.g.set(0, this.along, 0).applyMatrix4(staff.matrixWorld), T.d.set(0, 1, 0).transformDirection(staff.matrixWorld));
  }
  /* The weapon has a place of its own while its owner shows himself: the arm goes there and the weapon turns in the hand until it points the right way. */
  carry(C, root, edge, dt) {
    this.gw = (this.gw || 0) + ((C ? 1 : 0) - (this.gw || 0)) * (1 - Math.exp(-dt * 18)); if (this.gw < .01) return; if (C) this.place3 = C; C = this.place3; root.updateWorldMatrix(true, false);
    const M = root.matrixWorld, to = ([o, f, u], v) => v.set(-o, u, f), d = to(C.aim, C.d ||= new THREE.Vector3()).transformDirection(M); this.reach(to(C.at, T.g).applyMatrix4(M), T.d.copy(d));
    const st = this.staff, e = to(C.edge || [0, .7, -.7], C.e ||= new THREE.Vector3()).transformDirection(M); e.addScaledVector(d, -e.dot(d)).normalize(); this.bone.updateWorldMatrix(true, false);
    const X = new THREE.Vector3(0, 1, 0), own = T.q2.setFromRotationMatrix(T.n.makeBasis(X, edge, X.clone().cross(edge))).invert(); T.q.setFromRotationMatrix(T.n.makeBasis(d, e, X.crossVectors(d, e))).multiply(own).premultiply(T.p.setFromRotationMatrix(T.n.extractRotation(this.bone.matrixWorld)).invert());
    st.quaternion.slerp(T.q, this.gw); st.position.lerp(this.hold, this.gw);
  }
  reach(H, d) {
    this.arm.parent.updateWorldMatrix(true, false); this.arm.updateWorldMatrix(false, true);
    const S = T.s.setFromMatrixPosition(this.arm.matrixWorld); T.cq.setFromRotationMatrix(T.n.extractRotation(this.chest.matrixWorld));
    const elbow = T.c.set(.20 * this.sign, -.30, -.02).applyQuaternion(T.cq).add(S), y = T.k.copy(H).sub(elbow); y.addScaledVector(d, -y.dot(d)).normalize(); // fingers point away from the elbow
    const palm = T.w.copy(d).cross(y).multiplyScalar(-this.sign).normalize(), q = T.q2 ||= new THREE.Quaternion(), M = T.n.makeBasis(T.a.copy(y).cross(palm), y, palm); q.setFromRotationMatrix(M).multiply(this.fromBone); const want = (T.q3 ||= new THREE.Quaternion()).copy(q);
    const k = this.bone.getWorldScale(T.a).x, G = (T.v ||= new THREE.Vector3()).copy(H).sub(T.b.copy(this.hold).multiplyScalar(k).applyQuaternion(want)); // where the wrist has to be
    const E = T.e.setFromMatrixPosition(this.fore.matrixWorld), W = T.w.setFromMatrixPosition(this.bone.matrixWorld), a = E.distanceTo(S), b = W.distanceTo(E), n = T.b.copy(G).sub(S), L = Math.min(n.length(), (a + b) * .995); n.normalize(); G.copy(S).addScaledVector(n, L);
    const x = (a * a + L * L - b * b) / (2 * a * L), pole = T.c.set(.55 * this.sign, -.80, -.15).applyQuaternion(T.cq); pole.addScaledVector(n, -pole.dot(n)).normalize(); const K = T.k.copy(S).addScaledVector(n, a * x).addScaledVector(pole, a * Math.sqrt(Math.max(0, 1 - x * x)));
    this.aim(this.arm, T.a.copy(E).sub(S), T.d.copy(K).sub(S), this.gw); this.arm.updateWorldMatrix(false, true);
    E.setFromMatrixPosition(this.fore.matrixWorld); W.setFromMatrixPosition(this.bone.matrixWorld); this.aim(this.fore, T.a.copy(W).sub(E), T.d.copy(G).sub(E), this.gw); this.fore.updateWorldMatrix(true, false);
    this.bone.quaternion.slerp(T.q.copy(want).premultiply(T.p.setFromRotationMatrix(T.n.extractRotation(this.fore.matrixWorld)).invert()), this.gw);
  }
  aim(bone, from, to, w = this.wAt) {
    T.q.setFromRotationMatrix(T.n.extractRotation(bone.matrixWorld)).premultiply(T.p.setFromUnitVectors(from.normalize(), to.normalize()));
    bone.quaternion.slerp(T.q.premultiply(T.p.setFromRotationMatrix(T.n.extractRotation(bone.parent.matrixWorld)).invert()), w);
  }
}

/* Fingernails, laid onto the skin of each fingertip. One small mesh per face, shared by everyone wearing it. */
const NAIL = { t: [.80, .36, .90], i: [.74, .40, .90], m: [.74, .40, .90], r: [.74, .40, .90], p: [.74, .40, .90] }; // share of the finger's width, start and end along the last joint
function nails(g, J) {
  if (g.userData.nails) return g.userData.nails;
  const P = g.attributes.position, I = g.index.array, pos = [], nor = [], tone = [], joi = [], idx = [], v = new THREE.Vector3(), at = n => new THREE.Vector3(...J[n]), X = 7, Y = 8;
  for (const s of ["L", "R"]) {
    const across = at("i1" + s).sub(at("p1" + s)).normalize(), palm = across.clone().cross(at("m2" + s).sub(at("m1" + s)).normalize()).multiplyScalar(s === "L" ? -1 : 1).normalize();
    for (const f of "imrpt") {
      const a = at(f + 3 + s), y = at(f + 4 + s).sub(a), len = y.length(); y.normalize();
      const back = (f === "t" ? palm.clone().multiplyScalar(.55).addScaledVector(across, -.85) : palm.clone()).negate(); back.addScaledVector(y, -back.dot(y)).normalize(); const x = y.clone().cross(back).normalize();
      const loc = new Map(), L = i => { let q = loc.get(i); if (!q) { v.fromBufferAttribute(P, i).sub(a); q = [v.dot(x), v.dot(y), v.dot(back)]; loc.set(i, q); } return q; }, tris = [];
      for (let i = 0; i < I.length; i += 3) { v.fromBufferAttribute(P, I[i]); if (v.distanceToSquared(a) > .0016) continue; const q = [L(I[i]), L(I[i + 1]), L(I[i + 2])]; if (q.every(c => Math.abs(c[0]) < .016 && c[1] > -.004)) tris.push(q); }
      const top = (px, py) => { let z = null; for (const [A, B, C] of tris) { const d = (B[1] - C[1]) * (A[0] - C[0]) + (C[0] - B[0]) * (A[1] - C[1]); if (Math.abs(d) < 1e-14) continue; const u = ((B[1] - C[1]) * (px - C[0]) + (C[0] - B[0]) * (py - C[1])) / d, w = ((C[1] - A[1]) * (px - C[0]) + (A[0] - C[0]) * (py - C[1])) / d; if (u < -.001 || w < -.001 || u + w > 1.001) continue; const h = u * A[2] + w * B[2] + (1 - u - w) * C[2]; if (z === null || h > z) z = h; } return z; };
      const [share, y0, y1] = NAIL[f]; let lo = 0, hi = 0; for (let q = 0; q < .014; q += .0004) { const h = top(q, len * .62), l = top(-q, len * .62); if (h !== null && h > -.001) hi = q; if (l !== null && l > -.001) lo = q; }
      const mid = (hi - lo) / 2, half = (hi + lo) / 2 * share, rows = [], first = pos.length / 3; if (half < .001) continue;
      for (let j = 0; j <= Y; j++) for (let i = 0; i <= X; i++) { // sample the skin, then smooth it into one curved plate
        const q = i / X * 2 - 1, r = j / Y, end = Math.max(0, (r - .72) / .28), base = Math.max(0, (.30 - r) / .30), wide = half * (1 - .16 * end * end - .22 * base * base), py = len * (y0 + (y1 - y0) * r) - half * (.34 * end + .42 * base * -1) * q * q; rows.push([mid + q * wide, py, q, r, top(mid + q * wide, py)]);
      }
      const good = rows.filter(q => q[4] !== null), c = fit(good.map(q => [1, q[1] * 100, (q[0] * 100) ** 2, (q[1] * 100) ** 2, q[0] * 100]), good.map(q => q[4])), zAt = (px, py) => c[0] + c[1] * py * 100 + c[2] * (px * 100) ** 2 + c[3] * (py * 100) ** 2 + c[4] * px * 100;
      for (const [px, py, q, r] of rows) {
        const rim = Math.max(Math.abs(q) > .99 ? 1 : 0, r < .01 ? 1 : 0), z = zAt(px, py) + (rim ? -.0004 : .00045), dx = (zAt(px + 1e-4, py) - zAt(px - 1e-4, py)) / 2e-4, dy = (zAt(px, py + 1e-4) - zAt(px, py - 1e-4)) / 2e-4;
        v.copy(a).addScaledVector(x, px).addScaledVector(y, py).addScaledVector(back, z); pos.push(v.x, v.y, v.z); v.copy(back).addScaledVector(x, -dx * 1.25).addScaledVector(y, -dy).normalize(); nor.push(v.x, v.y, v.z);
        tone.push(rim ? -1 : r > .86 ? 1 : r < .24 && Math.abs(q) < .7 ? .45 : 0); joi.push(JOINTS.indexOf(f + 3 + s));
      }
      const flip = x.clone().cross(y).dot(back) < 0; for (let j = 0; j < Y; j++) for (let i = 0; i < X; i++) { const p = first + j * (X + 1) + i, t = [p, p + 1, p + X + 2, p, p + X + 2, p + X + 1]; if (flip) t.reverse(); idx.push(...t); }
    }
  }
  return g.userData.nails = { pos: new Float32Array(pos), nor: new Float32Array(nor), tone, joi, idx };
}
function fit(A, b) { // least squares by normal equations
  const n = A[0].length, M = Array.from({ length: n }, (_, i) => [...Array.from({ length: n }, (_, j) => A.reduce((s, r) => s + r[i] * r[j], i === j ? 1e-9 : 0)), A.reduce((s, r, k) => s + r[i] * b[k], 0)]);
  for (let i = 0; i < n; i++) { let p = i; for (let r = i + 1; r < n; r++) if (Math.abs(M[r][i]) > Math.abs(M[p][i])) p = r; [M[i], M[p]] = [M[p], M[i]]; for (let r = 0; r < n; r++) if (r !== i) { const f = M[r][i] / M[i][i]; for (let c = i; c <= n; c++) M[r][c] -= f * M[i][c]; } }
  return M.map((r, i) => r[n] / r[i]);
}
function nailGeometry(src, skin) { // coloured to go with the skin
  const n = src.tone.length, g = new THREE.BufferGeometry(), col = new Uint8Array(n * 4), si = new Uint8Array(n * 4), sw = new Uint8Array(n * 4), S = new THREE.Color(SKINS[skin] || skin), c = new THREE.Color();
  src.tone.forEach((t, i) => { c.copy(S); if (t < 0) c.multiplyScalar(.55); else { c.lerp(NAILTONE, .30); if (t) c.lerp(NAILTIP, t * .5); } ["r", "g", "b"].forEach((k, q) => col[i * 4 + q] = Math.round(Math.sqrt(Math.min(1, c[k])) * 255)); col[i * 4 + 3] = SLOT.P; si[i * 4] = src.joi[i]; sw[i * 4] = 255; });
  g.setAttribute("position", new THREE.BufferAttribute(src.pos, 3)); g.setAttribute("normal", new THREE.BufferAttribute(src.nor, 3)); g.setAttribute("color", new THREE.BufferAttribute(col, 4, true)); g.setAttribute("skinIndex", new THREE.BufferAttribute(si, 4)); g.setAttribute("skinWeight", new THREE.BufferAttribute(sw, 4, true)); g.setIndex(src.idx); return g;
}
const NAILTONE = new THREE.Color("#f0b0a4"), NAILTIP = new THREE.Color("#fff1e6");

/* Whatever dangles has a joint of its own that hangs from its highest point and swings like a weight on a string: tassels, ribbons and charms on a
   held weapon (bound to the first two tail joints in the part files) and cords at the belt (hanging cloth bound to a fingertip there). */
const DANGLE = ["tailA1", "tailA2"], CORDS = ["t3L", "t3R", "p3L", "p3R"], CORD0 = JOINTS.indexOf("cord0");
function hook(g, id) { // where it hangs and how long it is
  const P = g.attributes.position, J = g.attributes.skinIndex, known = (g.userData.dangle ||= {}); if (known[id] !== undefined) return known[id];
  const v = []; for (let i = 0; i < P.count; i++) if (J.getX(i) === id) v.push([P.getX(i), P.getY(i), P.getZ(i)]); v.sort((a, b) => b[1] - a[1]); const top = v.slice(0, Math.max(1, v.length >> 5));
  return known[id] = v.length ? { at: new THREE.Vector3(...[0, 1, 2].map(k => top.reduce((n, p) => n + p[k], 0) / top.length)), long: Math.max(.05, v[0][1] - v[v.length - 1][1]) } : null;
}
function cords(g) { // gives the cords in an outfit their own joints, once
  if (g.userData.corded) return; g.userData.corded = true; const J = g.attributes.skinIndex, C = g.attributes.color.array, ids = CORDS.map(n => JOINTS.indexOf(n));
  for (let i = 0; i < J.count; i++) if (C[i * 4 + 3] > 63) { const n = ids.indexOf(J.getX(i)); if (n >= 0) J.setX(i, CORD0 + n); }
}
function swing(b, k, holder, inv, seen, legs) {
  const L = k.long * .75, v = () => new THREE.Vector3(), q = () => new THREE.Quaternion(), turn = q().setFromRotationMatrix(new THREE.Matrix4().extractRotation(inv)), S = q(), R = q(), Q = q(), M = new THREE.Matrix4(), O = v(), tip = v(), old = v(), d = v(), n = v(), a = v(), c = v(); let fresh = true;
  b.position.copy(k.at).applyMatrix4(inv); holder.add(b);
  return dt => {
    if (!seen.visible) { fresh = true; return; } holder.updateWorldMatrix(true, false); O.copy(b.position).applyMatrix4(holder.matrixWorld); S.setFromRotationMatrix(M.extractRotation(holder.matrixWorld)); R.copy(S).multiply(turn);
    if (fresh || tip.distanceTo(O) > .9) { tip.copy(O); tip.y -= L; old.copy(tip); fresh = false; }
    for (let left = Math.min(dt, .05); left > 1e-4;) {
      const h = Math.min(left, 1 / 120); left -= h; d.copy(tip).sub(old).multiplyScalar(Math.exp(-h * 3.2)).clampLength(0, .07); old.copy(tip); tip.add(d); tip.y -= 9.8 * h * h;
      if (legs) for (const [A, B, r] of legs) { a.setFromMatrixPosition(A.matrixWorld); c.setFromMatrixPosition(B.matrixWorld).sub(a); n.copy(tip).sub(a); const u = Math.min(1, Math.max(0, n.dot(c) / c.lengthSq())); n.addScaledVector(c, -u); const far = n.length(); if (far < r && far > 1e-4) tip.addScaledVector(n, (r - far) / far); }
      d.copy(tip).sub(O).setLength(L); tip.copy(O).add(d);
    }
    d.copy(tip).sub(O).normalize(); n.set(0, -1, 0).applyQuaternion(R); Q.setFromUnitVectors(n, d).multiply(R); b.quaternion.copy(S.invert().multiply(Q));
  };
}
const from = v => new THREE.Matrix4().makeTranslation(-v.x, -v.y, -v.z);
function swings(mesh, bones, inv) {
  const own = mesh.skeleton.bones.slice(), at = mesh.skeleton.boneInverses.slice(), out = [];
  for (const name of DANGLE) { const id = JOINTS.indexOf(name), k = hook(mesh.geometry, id); if (!k) continue; const b = new THREE.Bone(); own[id] = b; at[id] = from(k.at); out.push(swing(b, k, bones.staff, inv.staff, mesh)); }
  if (out.length) mesh.bind(new THREE.Skeleton(own, at), mesh.bindMatrix); return out;
}

/* Skin that lies under tight cloth is left out, or it would show through where the two are closer than a finger. A triangle goes
   when the cloth covers all of it and one and a half centimetres around it, so nothing is missing at a neckline or a sleeve. */
const BARE = ["chest", "vee", "arm", "fore"], under_ = new WeakMap();
function buried(g, zones, cloth, shown) {
  const Z = BARE.filter(z => shown.has(z) && zones[z]), out = new Uint8Array(g.index.count / 3); if (!shown.has("arm")) return out; // long sleeves hide the rest anyway
  let mine = under_.get(cloth); if (!mine) under_.set(cloth, mine = new WeakMap()); if (mine.has(g)) return mine.get(g); mine.set(g, out);
  const P = cloth.attributes.position, Q = cloth.index, C = .016, grid = new Map(), key = (x, y, z) => (Math.floor(x / C) + 128) * 65536 + Math.floor(y / C) * 256 + Math.floor(z / C) + 128;
  const put = (x, y, z) => { const k = key(x, y, z), l = grid.get(k); if (l) l.push(x, y, z); else grid.set(k, [x, y, z]); };
  for (let t = 0, n = Q ? Q.count : P.count; t < n; t += 3) {
    const [i, j, k] = [0, 1, 2].map(q => Q ? Q.getX(t + q) : t + q), ay = P.getY(i); if (ay < .85 || ay > 1.62) continue;
    const ax = P.getX(i), az = P.getZ(i), ux = P.getX(j) - ax, uy = P.getY(j) - ay, uz = P.getZ(j) - az, vx = P.getX(k) - ax, vy = P.getY(k) - ay, vz = P.getZ(k) - az, m = Math.min(12, Math.ceil(Math.max(Math.hypot(ux, uy, uz), Math.hypot(vx, vy, vz)) / .007));
    for (let a = 0; a <= m; a++) for (let b = 0; a + b <= m; b++) put(ax + (ux * a + vx * b) / m, ay + (uy * a + vy * b) / m, az + (uz * a + vz * b) / m);
  }
  const S = g.attributes.position, N = g.attributes.normal, seen = new Map(), I = g.index;
  const near = (x, y, z, nx, ny, nz) => { for (let a = -2; a < 3; a++) for (let b = -2; b < 3; b++) for (let c = -2; c < 3; c++) { const l = grid.get(key(x + a * C, y + b * C, z + c * C)); if (l) for (let i = 0; i < l.length; i += 3) { const dx = l[i] - x, dy = l[i + 1] - y, dz = l[i + 2] - z, h = dx * nx + dy * ny + dz * nz; if (h > -.026 && h < .024 && dx * dx + dy * dy + dz * dz - h * h < 6.4e-5) return true; } } return false; };
  const hid = v => { let r = seen.get(v); if (r !== undefined) return r; const x = S.getX(v), y = S.getY(v), z = S.getZ(v), nx = N.getX(v), ny = N.getY(v), nz = N.getZ(v), l = Math.hypot(ny, nx) || 1, ux = ny / l, uy = -nx / l, wx = -uy * nz, wy = ux * nz, wz = uy * nx - ux * ny, e = .015; r = near(x, y, z, nx, ny, nz); for (const [a, b] of [[e, 0], [-e, 0], [0, e], [0, -e]]) r = r && near(x + ux * a + wx * b, y + uy * a + wy * b, z + wz * b, nx, ny, nz); seen.set(v, r); return r; };
  for (const z of Z) for (let [t, n] = zones[z], e = t + n; t < e; t += 3) out[t / 3] = hid(I.getX(t)) && hid(I.getX(t + 1)) && hid(I.getX(t + 2)) ? 1 : 0;
  return out;
}
/* Dress a skeleton: returns { root, bones, held, worn, meshes }. rig is the scene of anims.glb. */
export async function dress(rig, look, clone, mat) {
  const L = fullLook(look), names = partList(L), arm = kindOf(L.weapon);
  const [geos, skin, strands] = await Promise.all([Promise.all(names.map(part)), painted(L), picture("strands"), soon(spin())]);
  const root = clone(rig), bones = {}; let base = null;
  root.traverse(o => { if (o.isBone) bones[o.name] = o; if (o.isSkinnedMesh) base = o; });
  const sk = base.skeleton, face = geos[0], info = face.userData.head;
  const inv = Object.fromEntries(sk.bones.map((b, i) => [b.name, sk.boneInverses[i]]));
  // Finger and thumb joints that the clips don't know about: they follow the knuckles
  for (const s of ["L", "R"]) for (const [n, parent] of [["f2", "fing"], ["f3", "f2"], ["th", "hand"]]) {
    const b = new THREE.Bone(), rest = new THREE.Matrix4().copy(inv[parent + s]).invert(), m = rest.clone().setPosition(...info.joints[n + s]);
    b.name = n + s; bones[parent + s].add(b); b.position.setFromMatrixPosition(new THREE.Matrix4().multiplyMatrices(inv[parent + s], m)); bones[b.name] = b; inv[b.name] = m.clone().invert();
  }
  bones.head.scale.setScalar(L.giant ? 1 : info.sex === "f" ? 1.17 : 1.15); // a drawn hero's head is a little larger than a person's
  const hands = { L: new Hand("L", bones, inv, info.joints), R: new Hand("R", bones, inv, info.joints) };
  const loose = [], legs = [["thighL", "shinL", .118], ["thighR", "shinR", .118], ["shinL", "footL", .085], ["shinR", "footR", .085]].map(([a, b, r]) => [bones[a], bones[b], r]);
  for (let n = 0; n < CORDS.length; n++) { const b = bones["cord" + n] = new THREE.Bone(); inv["cord" + n] = new THREE.Matrix4(); b.name = "cord" + n; const g = geos.find(g => g.attributes.color && (cords(g), hook(g, CORD0 + n))); if (!g) { bones.hips.add(b); continue; } const k = hook(g, CORD0 + n); inv[b.name] = from(k.at); loose.push(swing(b, k, bones.hips, inv.hips, root, legs)); }
  const skeleton = new THREE.Skeleton(JOINTS.map(n => bones[n]), JOINTS.map(n => inv[n]));
  const skinMat = surfaceMaterial({ scale: 9, map: skin, share: mat }), hairMat = surfaceMaterial({ map: strands, strands: true, share: mat }); if (skin.userData?.own) skinMat.addEventListener("dispose", () => skin.dispose());
  mat.userData.u.uTuck.value = { wanderer: .020, kimono: .046, crow: .046, marshal: .046, haori: .020, ranger: .020 }[cutOf(L.outfit)] || 0;
  mat.userData.u.uAside.value = /_side$/.test(L.gear || "") ? 1 : 0; mat.userData.u.uMask.value = MASKED.has(L.gear) ? 1 : 0; mat.userData.u.uHat.value.set(...(HAT[L.gear] || [9, 0])); dye(mat, L); sew(mat, L.outfit); { const u = mat.userData.u; u.uHone.value = L.honed || 0; u.uBound.value = L.bound || 0; u.uRune.value = arm === "daggers" ? .034 : .062; u.uHoneC.value.set(GLOW(ARMS[L.weapon]?.pal)); u.uBoundC.value.set(GLOW(PACKS[L.back]?.pal)); } const held = [], worn = [], meshes = [], zones = new Set(geos[1].userData.head.skin || ["head", "neck", "hand"]); let head = null;
  geos.forEach((g0, i) => {
    let g = forged(g0, names[i], L.outfit); if (L.honed && names[i].startsWith("hold_")) g = marked(g, 128); if (L.bound && names[i].startsWith("back_")) g = marked(g, 32);
    if (i === 0) { // only the skin that shows
      const src = quality.ultra && g0.attributes.uv ? rounder(g0) : g0, k4 = src === g0 ? 1 : 4; g = new THREE.BufferGeometry(); Object.assign(g, { attributes: src.attributes, morphAttributes: src.morphAttributes, morphTargetsRelative: true }); g.userData.keep = true;
      const ix = [], under = buried(g0, info.zones, geos[1], zones); for (const z in info.zones) if (zones.has(z)) { const [a, n] = info.zones[z]; for (let k = 0; k < n * k4; k++) if (!under[Math.floor((a + k / k4) / 3)]) ix.push(src.index.array[a * k4 + k]); } g.setIndex(ix);
    }
    const m = new THREE.SkinnedMesh(g, i === 0 ? skinMat : g.attributes.uv ? hairMat : mat); if (i === 0) m.updateMorphTargets(); m.name = names[i]; m.bind(skeleton, base.bindMatrix); m.frustumCulled = false; m.castShadow = true; m.receiveShadow = !(i && g.attributes.uv); /* the grid of the shadow map shows on thin strands */
    if (m.material === hairMat) m.receiveShadow = false, m.castShadow = !MASKED.has(L.gear), m.customDepthMaterial = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking, map: strands, alphaTest: .4, side: THREE.DoubleSide });
    base.parent.add(m); meshes.push(m); if (i === 0) head = m; if (m.name.startsWith("hold_")) held.push(m); if (m.name.startsWith("worn_")) worn.push(m);
  });
  loose.push(...held.flatMap(m => swings(m, bones, inv)));
  if (zones.has("hand")) { const m = new THREE.SkinnedMesh(nailGeometry(nails(geos[0], info.joints), L.skin), mat); m.name = "nails"; m.bind(skeleton, base.bindMatrix); m.frustumCulled = false; m.receiveShadow = true; base.parent.add(m); meshes.push(m); }
  base.removeFromParent();
  /* Call after the mixer: poses hands and fingers and keeps the face alive. */
  let was = "", since = 0, turn = 0; const HEADS = new Set(["idle", "m_idle", "guard", "m_guard", "run", "step", "stepb", "proud", "meditate", "m_raise", "seal", "k_idle", "o_idle", "d_idle", "f_idle", "s_idle", "w_guard"]), POSED = new Set(["swagger", "folded", "drawn", "beckon", "perch"]);
  const edgeAt = new THREE.Vector3(0, -1, 0).transformDirection(inv.staff), hilt = new THREE.Object3D(); edgeAt.y = 0; edgeAt.normalize(); hilt.position.set(.135, .185, .235); hilt.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), new THREE.Vector3(.12, -.35, -.91).normalize()); bones.hips.add(hilt);
  const live = (t, { shout = 0, asleep = false, clip = "idle", grip = false, dt = 1, gaze = null, pain = 0 } = {}) => {
    if (clip !== was) { was = clip; since = t; if (clip === "seal") turn++; }
    let pose = HANDS[clip] || HANDS.idle;
    if (clip === "seal" && !grip) { const run = SIGNS[turn % SIGNS.length], at = (t - since) / BEAT, i = Math.min(run.length - 1, Math.floor(at)), f = i ? Math.min(1, (at - i) / .62) : 1; pose = [0, 1].map(s => between(run[Math.max(0, i - 1)][s], run[i][s], f)); } // most of a beat to change, the rest to be read
    if (clip === "beckon") { const k = (t - since) % 2.5; pose = [between(COME[0], COME[1], k > .55 && k < 1.3 ? .5 - .5 * Math.cos((k - .55) / .375 * Math.PI * 2) : 0), pose[1]]; }
    const iai = clip === "drawn" && !grip && arm === "katana"; if (iai) pose = [LEFT, LEFT]; else if (clip === "drawn" && arm === "daggers") pose = [READY, pose[1]];
    hands.L.pose(grip && arm === "daggers" && !SHOWN.has(clip) ? LEFT : grip && arm === "daggers" ? { ...LEFT, dir: pose[0].dir, palm: pose[0].palm, at: null } : pose[0], dt); hands.R.pose(grip ? GRIP : pose[1], dt);
    if (iai) { hands.R.grab(hilt, 0, true, dt); hands.L.grab(hilt, .20, true, dt); }
    else { hands.R.carry(grip ? CARRY[clip]?.[arm] : null, root, edgeAt, dt); hands.L.grab(bones.staff, SECOND[arm] || 0, grip && !!SECOND[arm] && BOTH.has(clip), dt); }
    if (head.morphTargetInfluences) { const k = (t * .27 + L.hair.length * .13) % 1, b = k < .035 ? Math.sin(k / .035 * Math.PI) : 0; head.morphTargetInfluences[0] = asleep ? 1 : Math.max(b, Math.min(.75, pain * 1.3)); head.morphTargetInfluences[1] = Math.max(shout, pain * .55); }
    for (const w of loose) w(dt);
    turnHead(t, asleep ? null : gaze, HEADS.has(clip) ? 1 : POSED.has(clip) ? .75 : 0, dt);
  };
  // The head follows what the fighter is looking at, as far as a neck turns, and is never perfectly still
  const N = { raw: new THREE.Quaternion(), set: false, w: 0, y: 0, p: 0, m: new THREE.Matrix4(), q: new THREE.Quaternion(), v: new THREE.Vector3(), f: new THREE.Vector3(), e: new THREE.Euler(0, 0, 0, "YXZ"), rest: new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().extractRotation(new THREE.Matrix4().copy(inv.head).invert())), r: new THREE.Quaternion() }; N.back = N.rest.clone().invert();
  function turnHead(t, gaze, on, dt) {
    const B = bones.head, k = 1 - Math.exp(-dt * 7); N.raw.copy(B.quaternion); N.set = true; let y = 0, p = 0;
    B.updateWorldMatrix(true, false); N.q.setFromRotationMatrix(N.m.extractRotation(B.matrixWorld)).multiply(N.back); // the head's own axes in the world
    const lean = Math.asin(Math.max(-1, Math.min(1, N.v.set(1, 0, 0).applyQuaternion(N.q).y))); let r = 0;
    if (gaze && on) { r = -.6 * lean; N.f.setFromMatrixPosition(B.matrixWorld); N.v.copy(gaze).sub(N.f).applyQuaternion(N.q.invert()).normalize(); y = Math.atan2(N.v.x, N.v.z); p = -Math.asin(Math.max(-1, Math.min(1, N.v.y))); if (Math.abs(y) > 1.9) y = p = 0; y = Math.max(-.62, Math.min(.62, y * .85)); p = Math.max(-.40, Math.min(.42, p * .85 + .09)); y *= on; p *= on; }
    N.w += (on - N.w) * k; N.y += (y - N.y) * k; N.p += (p - N.p) * k; N.l = (N.l || 0) + (r - (N.l || 0)) * k;
    N.e.set(N.p + N.w * (.012 * Math.sin(t * 1.3) + .008 * Math.sin(t * 2.9 + 1)), N.y + N.w * .018 * Math.sin(t * .7 + 2), N.l + N.w * .012 * Math.sin(t * .9), "YXZ");
    B.quaternion.multiply(N.q.copy(N.back).multiply(N.r.setFromEuler(N.e)).multiply(N.rest));
  }
  const undo = () => { hands.L.undo(); hands.R.undo(); if (N.set) bones.head.quaternion.copy(N.raw); }; // call before the mixer
  // The skin of the right hand closed to a fist, as loose triangles: palm toward +z, knuckles up
  const fist = () => {
    const H = hands.R, keep = H.joints.map(j => j.b.quaternion.clone()), own = H.bone.quaternion.clone(), S = SHAPE.fist, q = new THREE.Quaternion(), e = new THREE.Euler(), out = [];
    for (const j of H.joints) j.b.quaternion.copy(j.base).multiply(q.setFromEuler(e.set(S[j.k][j.n - 1], 0, (j.fan * S[5] + (j.k === 4 && j.n === 1 ? S[6] : 0)) * H.sign, "ZXY")));
    root.updateMatrixWorld(true); const g = geos[0], P = g.attributes.position, J = g.attributes.skinIndex, W = g.attributes.skinWeight, back = new THREE.Matrix4().makeRotationFromQuaternion(H.toBone).invert().multiply(H.bone.matrixWorld.clone().invert()), scale = 1 / new THREE.Vector3().setFromMatrixScale(back).x || 1;
    const M = JOINTS.map(n => new THREE.Matrix4().multiplyMatrices(bones[n].matrixWorld, inv[n]).premultiply(back)), mine = new Set(JOINTS.map((n, i) => n === "handR" || /^[imrpt]\dR$/.test(n) || ["fingR", "f2R", "f3R", "thR"].includes(n) ? i : -1)), v = new THREE.Vector3(), a = new THREE.Vector3();
    const at = i => { a.set(0, 0, 0); let sum = 0; for (let k = 0; k < 4; k++) { const w = W.getComponent(i, k); if (!w) continue; sum += w; a.addScaledVector(v.fromBufferAttribute(P, i).applyMatrix4(M[J.getComponent(i, k)]), w); } return a.clone().divideScalar(sum || 1); }, big = i => { let b = 0; for (let k = 1; k < 4; k++) if (W.getComponent(i, k) > W.getComponent(i, b)) b = k; return mine.has(J.getComponent(i, b)); };
    const I = g.index.array, z = info.zones.hand, end = z ? z[0] + z[1] : I.length; for (let i = z ? z[0] : 0; i < end; i += 3) { const t = [I[i], I[i + 1], I[i + 2]]; if (t.every(big)) out.push(...t.map(at)); }
    H.joints.forEach((j, i) => j.b.quaternion.copy(keep[i])); H.bone.quaternion.copy(own); root.updateMatrixWorld(true); return out;
  };
  const EDGE = { katana: [[.11, 0], [.79, 0]], odachi: [[.15, 0], [1.17, 0]], daggers: [[.07, 0], [.34, 0]], fan: [[.10, 0], [.50, 0]], scythe: [[.80, .06], [.60, .53]], staff: [[.45, 0], [1.00, 0]], ringstaff: [[.45, 0], [1.10, 0]] }[arm] || [[.1, 0], [.8, 0]];
  const grip0 = new THREE.Vector3().setFromMatrixPosition(new THREE.Matrix4().copy(inv.staff).invert()), edges = [{ bone: bones.staff, ends: EDGE.map(([f, u]) => new THREE.Vector3(0, -u, f).add(grip0).applyMatrix4(inv.staff)) }];
  if (arm === "daggers") { const d = new THREE.Vector3(0, 0, -1).transformDirection(inv.handL); edges.push({ bone: bones.handL, ends: EDGE.map(([f]) => hands.L.hold.clone().addScaledVector(d, f)) }); }
  return { edges, eyes: eyesOf(geos[0], inv.head), root, bones, held, worn, meshes, look: L, live, undo, fist, head, hands, mats: [mat, skinMat, hairMat] };
}
