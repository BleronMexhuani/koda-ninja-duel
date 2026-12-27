// Giants that a technique calls up. Each is a full figure on the fighters' own skeleton, so it moves like one,
// drawn as flame and light (or, for the golem, as stone).
import * as THREE from "./vendor/three.module.js";
import { NOISE, rnd, pick, clamp, smooth, easeOut, v3, TAU } from "./fx.js";
import { Blend, MOVED } from "./blend.js";
import { dress, loadLook, part, surfaceMaterial, wind, quality } from "./look.js";

const BASE = { face: "calm", hair: "shaved", outfit: "samurai", gear: "", back: "", weapon: "", skin: "ash", hairC: "#ffffff", eyes: "#ffffff", a: "#ffffff", b: "#8a8a8a", t: "#ffffff" };
/* c: deep, middle and edge colour. solid: how much of the background it hides. hem: rest height where the body turns into flame. */
export const SPIRITS = {
  warlord:  { look: { ...BASE, gear: "titan", back: "titan", extra: ["hold_titan", "back_ribs"] }, c: ["#0b0220", "#6a22e0", "#d6a2ff"], spark: ["#b06bff", "#ff8af0", "#7a4dff"], solid: .84, hem: 1.02, stance: "o_idle", lift: .02, stiff: .72, stages: { back_ribs: 0, hold_titan: 2, gear_titan: 1, back_titan: 2 } },
  colossus: { look: { ...BASE, gear: "colossus", back: "titan", extra: ["hold_colossus"] }, c: ["#0c0403", "#8a1f06", "#ffa23a"], spark: ["#ff6a14", "#ffb347", "#ff3d1a"], solid: .94, hem: .98, stance: "o_idle", lift: .06, crust: 1 },
  dawn:     { look: { ...BASE, hair: "topknot", outfit: "monk", gear: "aureole", back: "ribbon" }, c: ["#5a2a06", "#e09a2c", "#ffe9b0"], spark: ["#ffe7a8", "#fff6de", "#ffc65a"], solid: .96, hem: .95, stance: "seal", hands: "pray", arms: 6, metal: 1, shut: true, calm: true, stages: { back_ribbon: 1.2 } },
  golem:    { look: { ...BASE, outfit: "golem" }, stone: true, bare: true, stance: "proud", lift: -.10, spark: ["#a8f0ff", "#8fdca0"], hem: 0 },
};

function spiritMaterial(K, share = null) {
  const u = share ? { ...share, uTurn: { value: new THREE.Matrix4() } } : { uShut: { value: K.shut ? 1 : 0 }, uTurn: { value: new THREE.Matrix4() }, uArms: { value: 1 }, uC0: { value: new THREE.Color(K.c[0]) }, uC1: { value: new THREE.Color(K.c[1]) }, uC2: { value: new THREE.Color(K.c[2]) }, uT: wind, uForm: { value: 0 }, uFade: { value: 1 }, uSolid: { value: K.solid }, uHem: { value: K.hem }, uCrust: { value: K.crust || 0 }, uMetal: { value: K.metal || 0 }, uHeat: { value: 0 }, uPart: { value: 1 }, uWob: { value: K.metal || K.crust ? 0 : 1 }, uWho: { value: new THREE.Vector4() }, uThin: { value: 0 } };
  const vert = `#include <common>
    #include <morphtarget_pars_vertex>
    #include <skinning_pars_vertex>
    attribute vec4 color; varying vec3 vN, vV, vR, vW; varying vec3 vC; flat varying int vS; uniform float uT, uWob; uniform mat4 uTurn;
    void main(){ vC = color.rgb * color.rgb; vS = int(color.a * 255. + .5); vR = position; vec3 objectNormal = normal; vec3 transformed = position;
      #include <morphtarget_vertex>
      transformed += normal * uWob * .006 * sin(uT * 3. + position.y * 14. + position.x * 9.);
      #include <skinbase_vertex>
      #include <skinnormal_vertex>
      #include <skinning_vertex>
      vec4 wp = uTurn * (modelMatrix * vec4(transformed, 1.)); vW = wp.xyz; vec4 mv = viewMatrix * wp; vN = mat3(viewMatrix) * mat3(uTurn) * mat3(modelMatrix) * objectNormal; vV = -mv.xyz; gl_Position = projectionMatrix * mv; }`;
  const cut = `float flow = sn(vec3(vR.x * 5., vR.y * 3.2 - uT * 1.5, vR.z * 5.)) * .6 + sn(vec3(vR.x * 13., vR.y * 8. - uT * 3.1, vR.z * 13.)) * .4;
      float arm = smoothstep(.25, .31, abs(vR.x)) * step(vR.y, 1.36) * uArms; float born = (uForm * uPart) * 3.0 - .1 - mix(vR.y, 1.30 + abs(vR.x) * .7, arm) + flow * .16; float hem = vR.y - uHem + flow * .22 + .06 + arm * 2.; if (born < 0. || hem < 0. || uFade < .5 + flow * .55 * step(uFade, .985) - .02 * step(.985, uFade)) discard;`;
  const main = new THREE.ShaderMaterial({ uniforms: u, side: THREE.DoubleSide, transparent: true, premultipliedAlpha: true, blending: THREE.NormalBlending, depthWrite: false, depthFunc: THREE.LessEqualDepth, vertexShader: vert, fragmentShader: NOISE + `
    varying vec3 vN, vV, vR, vC, vW; flat varying int vS; uniform vec4 uWho; uniform vec3 uC0, uC1, uC2; uniform float uT, uForm, uFade, uSolid, uHem, uCrust, uMetal, uHeat, uPart, uArms, uThin;
    void main(){ ${cut}
      vec3 N = normalize(vN), V = normalize(vV); if (!gl_FrontFacing) N = -N; float ndv = clamp(dot(N, V), 0., 1.), rim = pow(1. - ndv, 2.2), lum = dot(vC, vec3(.34)), key = clamp(dot(N, normalize(vec3(-.35, .8, .55))), 0., 1.);
      float edge = 1. - smoothstep(0., .10, born), low = 1. - smoothstep(0., .30, hem), vein = pow(1. - abs(sn(vec3(vR * 7. + vec3(0., -uT * .5, 0.)))), 9.);
      vec3 c; float a;
      if (uCrust > .5) { float crack = pow(1. - abs(sn(vR * 6.5 + 3.)), 26.) + .6 * pow(1. - abs(sn(vR * 15.)), 34.), pulse = .65 + .35 * sin(uT * 3. + vR.y * 5.); c = mix(uC0, vec3(.052, .036, .032), key * .9) * (.5 + lum); c += uC1 * crack * pulse * (1.3 + uHeat * .9) + uC2 * crack * crack * pulse * (.9 + uHeat * .6) + uC1 * rim * rim * (.75 + .3 * uHeat); a = uSolid; }
      else if (uMetal > .5) { // polished gold: a dark ground, a bright horizon and a warm sky mirrored in it
        vec3 q = reflect(-V, N); float h = q.y + .10 * sn(vR * 9.) + .05 * q.x, line = exp(-pow((h - .10) / .10, 2.)); vec3 sky = mix(uC1, uC2, smoothstep(.15, .95, h)); c = mix(uC0 * .55, sky * .80, smoothstep(-.32, .10, h)) + uC2 * line * .28; float sp = pow(clamp(dot(N, normalize(V + vec3(-.35, .8, .55))), 0., 1.), 40.); c = c * (.24 + .60 * lum) + uC2 * (sp * .7 + pow(rim, 1.9) * .62); a = uSolid; }
      else { float in_ = smoothstep(.15, .95, lum); c = mix(uC0, uC1, .02 + .50 * key * key * key + .10 * smoothstep(0., .9, flow)) * (.25 + .85 * in_) + uC1 * pow(rim, 1.8) * .85 + uC2 * (pow(rim, 4.) * 1.5 + vein * .14 * in_); c += uC1 * uHeat * (.10 + .8 * rim) + uC2 * uHeat * pow(rim, 3.); a = clamp(uSolid + rim * .4, 0., 1.); }
      if (vS == 16) c = mix(c, mix(uC0 + uC1 * .30, mix(uC1, uC2, .55), clamp(key * key * key * 1.2 + rim * rim * .6, 0., 1.)) * (.35 + .75 * lum), uCrust > .5 ? .45 : .85); // bone and horn
      if (vS == 5) c += uC1 * .10 + uC2 * .30 * pow(key, 5.); // trim
      if (uMetal > .5 && vS == 10) c = uC2 * 1.5; else if (vS == 10) c = vR.z > .02 ? uC2 * 2.8 : mix(uC1, uC2, smoothstep(.1, 1., rim + key * .4)) * 1.15; // eyes and burning tongues
      c += uC2 * edge * 1.5 + uC1 * low * .9; a = mix(a, .35, low * .7); a *= smoothstep(0., .05, hem) * (1. - .78 * uThin);
      if (uWho.w > .5) { // whoever stands inside shines through: thin where the line of sight passes them
        vec3 rd = normalize(vW - cameraPosition); vec2 o = uWho.xz - cameraPosition.xz; vec3 p = cameraPosition + rd * (dot(o, rd.xz) / max(dot(rd.xz, rd.xz), 1e-4)); float d = length(vec2(length(p.xz - uWho.xz), max(p.y - uWho.y, 0.))), win = 1. - smoothstep(.34, .78, d + flow * .05); c *= a * (1. - .72 * win); a *= 1. - win * .94; gl_FragColor = vec4(c + uC1 * win * .035, a);
        #include <colorspace_fragment>
        return; }
      gl_FragColor = vec4(c * a, a);
      #include <colorspace_fragment>
    }` });
  main.toneMapped = false;
  const depth = new THREE.ShaderMaterial({ uniforms: u, side: THREE.DoubleSide, colorWrite: false, vertexShader: vert, fragmentShader: NOISE + `varying vec3 vN, vV, vR, vC; flat varying int vS; uniform float uT, uForm, uFade, uHem, uPart, uArms; void main(){ ${cut} gl_FragColor = vec4(0.); }` });
  return { u, main, depth };
}

export class Spirit {
  static async make(kind, env) { const K = SPIRITS[kind]; await loadLook(K.look); const bare = K.arms ? await part("face_" + K.look.face) : null, mat = surfaceMaterial({ scale: 5, moss: !!K.stone }), doll = await dress(env.assets.rig, K.look, env.clone, mat); return new Spirit(kind, env, doll, mat, bare); }
  constructor(kind, env, doll, mat, bare) {
    const K = this.K = SPIRITS[kind]; Object.assign(this, { kind, env, doll, mat, bones: doll.bones, form: 0, formT: 0, fade: 1, fadeT: 1, speed: 1.4, heat: 0, clip: "", acts: {}, cur: null, once: null, home: null, bend: null, extra: [], shut: !!K.shut, who: new THREE.Vector4(), thin: 0 });
    this.root = new THREE.Group(); this.root.add(doll.root); this.meshes = doll.meshes; this.sets = [];
    this.meshes.forEach((m, i) => {
      m.castShadow = !!K.stone; const n = m.name; if (n === "nails" || n.startsWith("face_") && K.bare || n === "hair_shaved") { m.visible = false; return; } if (K.stone) { m.castShadow = m.receiveShadow = true; mat.userData.u.uMoss.value = 1; return; }
      const S = this.sets.find(s => s.stage === (K.stages?.[n] ?? 1)) || (this.sets.push({ stage: K.stages?.[n] ?? 1, ...spiritMaterial(K) }), this.sets[this.sets.length - 1]);
      if (n === "back_ribbon") S.u.uArms.value = 0; m.customDepthMaterial = undefined; m.material = S.main; m.renderOrder = 21 + S.stage * 2; m.receiveShadow = false; const d = new THREE.SkinnedMesh(m.geometry, S.depth); d.bind(m.skeleton, m.bindMatrix); d.frustumCulled = false; d.renderOrder = 20 + S.stage * 2; if (m.morphTargetInfluences) d.morphTargetInfluences = m.morphTargetInfluences; m.parent.add(d);
    });
    if (K.stages) this.sets.sort((a, b) => a.stage - b.stage); for (const s of this.sets) { s.at = K.stages ? s.stage * .28 : 0; s.main.defaultAttributeValues.color = [1, 1, 1, 1]; }
    this.mixer = new THREE.AnimationMixer(doll.root); this.flow = new Blend(MOVED.map(n => this.bones[n]).filter(Boolean)); this.play(K.stance, { loop: true, fade: 0 }); this.root.visible = false; env.scene.add(this.root); if (K.arms) this.fan(K.arms, bare);
  }
  get pos() { return this.root.position; }
  /* Extra pairs of arms, opened like a fan. They keep the straight pose the model was built in and hang on the chest. */
  fan(n, g) {
    const bones = this.meshes[0].skeleton.bones, inv = this.meshes[0].skeleton.boneInverses, set = side => new Set(bones.map((b, i) => new RegExp(`^(arm|fore|hand|fing|f2|f3|th|[imrpt][123])${side}$`).test(b.name) ? i : -1).filter(i => i >= 0)); this.chestInv = inv[bones.findIndex(b => b.name === "chest")]; const S = this.sets[0], own = { uHem: { value: -9 } };
    for (const side of ["L", "R"]) {
      const arm = set(side), J = g.attributes.skinIndex, W = g.attributes.skinWeight, I = g.index.array, ix = [], on = i => { let s = 0; for (let k = 0; k < 4; k++) if (arm.has(J.getComponent(i, k))) s += W.getComponent(i, k); return s > .5; };
      for (let i = 0; i < I.length; i += 3) if (on(I[i]) && on(I[i + 1]) && on(I[i + 2])) ix.push(I[i], I[i + 1], I[i + 2]); if (!ix.length) continue;
      const h = new THREE.BufferGeometry(); for (const k of ["position", "normal", "color"]) h.setAttribute(k, g.attributes[k]); h.setIndex(ix); this.extra.push({ h, q: side === "L" ? 1 : -1, arms: Array.from({ length: n }, (_, i) => { const M = spiritMaterial(this.K, { ...S.u, ...own }), parts = [[M.depth, 20], [M.main, 21]].map(([mat, o]) => { const x = new THREE.Mesh(h, mat); x.frustumCulled = false; x.renderOrder = o; this.root.add(x); return x; }); return { M, i, u: (i + .5) / n }; }) });
    }
  }
  play(n, { loop = false, rate = 1, fade = .18, hold = true, from = 0 } = {}) {
    const c = this.env.assets.clips[n]; if (!c) return Promise.resolve(); const a = this.acts[n] ||= this.mixer.clipAction(c); a.reset(); a.setLoop(loop ? THREE.LoopRepeat : THREE.LoopOnce); a.clampWhenFinished = true; a.timeScale = rate; a.time = from; a.setEffectiveWeight(1); a.play();
    if (this.cur && this.cur !== a) this.cur.stop(); this.flow.start(fade ? clamp(fade * 1.7, .14, .5) : 0); this.cur = a; this.clip = n; this.once?.(); return loop ? Promise.resolve() : new Promise(res => { this.left = (c.duration - from) / rate; this.once = () => { this.once = null; res(); }; this.after = hold ? null : this.K.stance; });
  }
  rise(d = 1) { this.root.visible = true; this.fade = this.fadeT = 1; this.form = 0; this.formT = 1; this.speed = 1 / d; }
  leave(d = .7) { this.fadeT = 0; this.speed2 = 1 / d; }
  bone(n, out = v3()) { return this.bones[n].getWorldPosition(out); }
  // Base and tip of the blade in the world
  edge(b, t) { const L = this.kind === "colossus" ? 1.75 : 1.40; this.bones.staff.localToWorld(b.set(0, .15, 0)); this.bones.staff.localToWorld(t.set(0, L, 0)); }
  swing(d, c = this.K.c[2]) { const end = this.t + d; this.env.fx.blade((b, t) => { if (this.t > end || this.dead) return false; this.edge(b, t); }, c, { gain: this.K.crust ? .55 : .9, d: d + .3, life: .24 }); }
  update(dt) {
    if (this.dead || !this.root.visible) return; this.t = (this.t || 0) + dt; const K = this.K, fx = this.env.fx; this.doll.undo(); this.flow.undo(); this.mixer.update(dt); this.flow.apply(dt); if (this.once && (this.left -= dt) <= 0) { const f = this.once, b = this.after; f(); if (b && !this.once) this.play(b, { loop: true, fade: .3 }); }
    if (K.hem) { const h = this.bones.hips.position; this.hipY ??= h.y; h.y = this.hipY + (h.y - this.hipY) * .15; } if (K.stiff) for (const n of ["hips", "spine"]) { const q = this.bones[n].quaternion, r = (this.upright ||= {})[n]; if (this.clip === K.stance || !r) (r || (this.upright[n] = q.clone())).slerp(q, r ? Math.min(1, dt * 3) : 1); else q.slerp(r, K.stiff); } // a body of flame that has somebody inside does not bow
    if (K.lift != null) this.face(dt); this.bend?.(this.bones, this.t); this.doll.live(this.t, { asleep: this.shut, clip: K.hands || this.clip, grip: !!this.doll.held.length, dt, gaze: null, shout: this.roar = Math.max(0, (this.roar || 0) - dt) }); if (this.form < this.formT) this.form = Math.min(1, this.form + dt * this.speed); this.fade += clamp(this.fadeT - this.fade, -dt * (this.speed2 || 1.4), dt * 3); this.heat = Math.max(0, this.heat - dt * 1.6);
    for (const s of this.sets) { s.u.uForm.value = clamp((this.form - s.at) / (1 - .56 * (K.stages ? 1 : 0)), 0, 1); s.u.uFade.value = this.fade; s.u.uHeat.value = this.heat; s.u.uWho.value.copy(this.who); s.u.uThin.value = this.thin; }
    this.root.updateMatrixWorld(true); if (this.extra.length) this.fanOut(); if (this.fadeT === 0 && this.fade <= .02) { this.dispose(); return; }
    if (dt > 0 && !K.stone && this.fade > .3) { const s = this.root.scale.x, n = quality.lite || K.calm ? 1 : 2, bx = -Math.sin(this.root.rotation.y) * .3 * s, bz = -Math.cos(this.root.rotation.y) * .3 * s; for (let i = 0; i < n; i++) { const b = this.bone(pick(["chest", "spine", "armL", "armR", "head", "foreL", "foreR"])); fx.emit({ kind: K.calm ? 0 : Math.random() < .5 ? 7 : 0, x: b.x + bx + rnd(-.26, .26) * s, y: b.y + rnd(-.2, .2) * s, z: b.z + bz + rnd(-.1, .1) * s, vy: rnd(.6, 1.8) * Math.sqrt(s), vx: rnd(-.2, .2), life: rnd(.5, .9), size: rnd(.10, .24) * Math.sqrt(s) * (i ? .5 : 1), size1: .05, fade: .7, gain: K.crust ? 1 : 1.3, c: pick(K.spark) }); }
      if (K.hem && !K.calm && Math.random() < .8) { const a = rnd(0, TAU), r = rnd(.12, .34) * s; fx.emit({ kind: 7, x: this.pos.x + Math.cos(a) * r, y: Math.max(.05, this.pos.y + K.hem * s + rnd(-.05, .10) * s), z: this.pos.z + Math.sin(a) * r, vy: rnd(.8, 2), life: rnd(.4, .8), size: rnd(.3, .6) * Math.sqrt(s) * .7, size1: .2, fade: .7, gain: 1, c: pick(K.spark) }); } }
  }
  /* Whatever the body does, the face stays on the enemy: spine and chest give a little, the head does the rest.
     Set `look` to a point in the world, otherwise it looks straight ahead. */
  face(dt) {
    const B = this.bones, T = this.T ||= { f: v3(0, 0, 1).transformDirection(this.meshes.find(m => m.skeleton).skeleton.boneInverses[this.meshes.find(m => m.skeleton).skeleton.bones.indexOf(B.head)]), at: v3(), now: v3(), h: v3(), q: new THREE.Quaternion(), p: new THREE.Quaternion(), i: new THREE.Quaternion(), w: 1 };
    T.w += ((this.clip === this.K.stance ? 1 : .55) - T.w) * Math.min(1, dt * 6); this.root.updateMatrixWorld(true);
    if (this.look) T.at.copy(this.look).sub(B.head.getWorldPosition(T.h)).normalize(); else T.at.set(Math.sin(this.root.rotation.y), this.K.lift, Math.cos(this.root.rotation.y)).normalize();
    for (const [n, k, most] of [["spine", .22, .30], ["chest", .34, .40], ["neck", .3, .3], ["head", 1, 1.15]]) { const b = B[n]; if (!b) continue; b.updateWorldMatrix(true, true); T.now.copy(T.f).applyQuaternion(B.head.getWorldQuaternion(T.q)); T.q.setFromUnitVectors(T.now, T.at); const a = 2 * Math.acos(clamp(Math.abs(T.q.w), 0, 1)); if (a < .002) continue; T.q.slerp(T.i, 1 - Math.min(k * (n === "head" ? .5 + .5 * T.w : T.w), most / a)); b.parent.getWorldQuaternion(T.p); b.quaternion.premultiply(T.p).premultiply(T.q).premultiply(T.p.invert()); }
  }
  fanOut() { // each pair a little higher and further back than the last, all of them breathing
    const chest = this.bones.chest.matrixWorld, A = this.M1 ||= new THREE.Matrix4(), B = this.M2 ||= new THREE.Matrix4(), W = this.M3 ||= new THREE.Matrix4().copy(this.root.matrixWorld), back = this.M4 ||= new THREE.Matrix4(); W.copy(this.root.matrixWorld).invert(); back.multiplyMatrices(chest, this.chestInv);
    for (const { q, arms } of this.extra) for (const { M, u } of arms) { const k = easeOut(clamp(this.form * 2.2 - .8 - u * .3, 0, 1)), a = (.55 + u * 1.75) * k + .035 * Math.sin(this.t * 1.3 + u * 7); A.makeTranslation(q * .15, 1.375, -.03 - u * .05); B.makeRotationZ(q * a); A.multiply(B); B.makeRotationY(q * (.25 - u * .35)); A.multiply(B); B.makeTranslation(-q * .15, -1.375, 0); A.multiply(B); M.main.uniforms.uTurn.value.copy(back).multiply(A).multiply(W); }
  }
  dispose() { if (this.dead) return; this.dead = true; this.once?.(); this.mixer.stopAllAction(); this.root.removeFromParent(); for (const s of this.sets) { s.main.dispose(); s.depth.dispose(); } for (const m of this.doll.mats || []) m.dispose(); for (const { h, arms } of this.extra) { for (const { M } of arms) { M.main.dispose(); M.depth.dispose(); } for (const k in h.attributes) h.deleteAttribute(k); h.dispose(); } }
}
