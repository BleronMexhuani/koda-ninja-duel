// Choreography for every technique. Each function receives the stage tools (S)
// and the move (m): caster a, main target d, all targets ds, hits and heals.
import * as THREE from "./vendor/three.module.js";
import { rnd, pick, clamp, smooth, easeOut, easeIn, v3, col, TAU } from "./fx.js";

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

// Seal, sigil and title card shared by every cast technique
async function cast(S, m, c, { d = .62, big = false, clip = "seal" } = {}) {
  const { a } = m; a.play(a.monk && clip === "seal" ? "m_raise" : clip, { loop: true, fade: .08 }); S.sfx("charge"); S.fx.sigil(a.pos, c[0], big ? 2.2 : 1.35, d + (big ? .9 : .5));
  if (big) { S.letterbox(true); S.closeup(a); S.title(m.name(), c[0]); S.G.dimT = .6; aura(S, a, c, d, 2); S.fx.light(a.chest().add(v3(a.dir * .9, .3, 1.1)), c[0], 6, d); }
  gather(S, () => a.hand(), c, d, big ? 1.5 : 1);
  await S.wait(d);
}

export const MOVES = {
  /* ---------- steel ---------- */
  async strike(S, m) {
    const { a, d } = m; S.over(a, d, { k: 4 });
    await a.dash(a.near(d, 1.0)); S.on(d, { dist: 4.0, k: 7 });
    const blow = async (clip, t, bone, p, kind) => { const an = a.play(clip, { fade: .05, rate: 1.25 }); await S.wait(t / 1.25); const at = bone().lerp(d.chest(), .5); if (m.hits.some(h => !h.done && !h.miss)) S.fx.burst(at, "impact", p); S.sfx("whoosh"); m.hit({ kind }); return an; };
    await blow("punch", .22, () => a.hand(), .6, "hurt"); await S.wait(.13);
    await blow("kick", .36, () => a.bone("footR"), .95, "hurt2"); d.move(d.home.clone().add(v3(-d.dir * .3, 0, 0)), .16, easeOut).then(() => d.move(d.home, .3)).catch(() => {});
    await S.wait(.28); S.wide(); await a.goHome();
  },
  async staff(S, m) {
    const { a, d } = m; S.over(a, d, { k: 4 }); await a.dash(a.near(d, 1.35)); S.on(d, { dist: 4.2, k: 7 });
    const an = a.play("m_swing", { fade: .06 }); await S.wait(.36); S.fx.burst(d.chest(), "void", .8); S.sfx("whoosh"); m.hit(); await an; S.wide(); await a.goHome();
  },
  async shuriken(S, m) {
    const { a, d } = m, fl = []; S.over(a, d, { k: 3.4 });
    for (let i = 0; i < 3; i++) {
      const an = a.play("throw", { fade: .05, rate: 1.75, from: i ? .06 : 0 }); await S.wait((i ? .20 : .26) / 1.0 * .72);
      const o = S.prop("Shuriken"); o.scale.setScalar(1.35 * m.k); S.sfx("star");
      fl.push(fly(S, a.hand(), d.chest().add(v3(0, rnd(-.25, .3), rnd(-.15, .15))), .27, { obj: o, arc: .08, side: (i - 1) * .22, spin: (x, dt) => { x.rotation.z -= dt * 38; x.rotation.x = .5; }, trail: p => S.fx.emit({ x: p.x, y: p.y, z: p.z, life: .16, size: .28, c: "#cfe3ff", alpha: .6 }) }).then(() => { S.fx.burst(d.chest(), "impact", .42); m.hit({ soft: true }); }));
      await S.wait(.17);
    }
    await Promise.all(fl); await S.wait(.35);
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
      const at = d.chest(), sl = v3(rnd(-1, 1), rnd(-.7, .7), 0).normalize().multiplyScalar(1.5); S.fx.bolt(at.clone().sub(sl), at.clone().add(sl), { c, w: .07 * m.k, d: .2, amp: .02, branches: 0, seg: 2 }); S.fx.burst(at, "impact", last ? 1.2 : .55); m.hit({ soft: !last });
      if (last) S.flash("#fff", .35); await S.wait(last ? .3 : .10);
    }
    m.over = true; a.pos.copy(a.home); a.root.visible = true; S.fx.puff(a.chest().setY(.6), 18); a.idle(0); S.G.dimT = 0; S.letterbox(false); S.wide(); await S.wait(.35);
  },

  /* ---------- wards and breath ---------- */
  async guard(S, m) { const { a } = m; a.status.guard = true; a.play(a.monk ? "m_guard" : "guard", { loop: true }); S.sfx("block"); S.fx.ring(a.chest(), a.look.glow, 1.9, .45); S.fx.sigil(a.pos, a.look.glow, 1.1, .8); S.fx.light(a.chest(), a.look.glow, 20, .5); await S.wait(.35); if (a.wardHit) a.wardHit.value = 1; await S.wait(.35); },
  async barrier(S, m) { return MOVES.guard(S, m); },
  async focus(S, m) { const { a } = m; a.play(a.monk ? "m_raise" : "seal", { loop: true }); S.sfx("charge"); gather(S, () => a.chest(), [a.look.glow, "#ffffff"], .7, 1.5); S.fx.ring(a.pos, a.look.glow, 1.5, .7, { flat: true }); await S.wait(.75); S.fx.ring(a.chest(), a.look.glow, 1.6, .4); a.floated = S.floater(a, "Focus", "note blue"); await S.wait(.25); },
  async meditate(S, m) {
    const { a } = m; S.closeup(a, { cut: false, dist: 3.2, h: 1.1 }); a.play("meditate", { loop: true, fade: .3 }); S.sfx("heal"); S.fx.sigil(a.pos, "#9ff0b8", 1.6, 1.9);
    S.fx.item({ dur: 1.6, step: it => { const t = it.t * 5; for (let k = 0; k < 2; k++) { const q = t + k * Math.PI; S.fx.emit({ x: a.pos.x + Math.cos(q) * .8, y: .1 + it.t * .95, z: a.pos.z + Math.sin(q) * .8, vy: .5, life: .8, size: .26, c: k ? "#9ff0b8" : "#ffe7a8", gain: 2 }); } } });
    await S.wait(1.05); m.heals.forEach(S.applyHeal); if (m.ev.cleansed) { a.status.burn = 0; S.floater(a, "Cleansed", "note"); } S.fx.burst(a.chest(), "spirit", .8); await S.wait(.75); a.idle(.3);
  },
  async mend(S, m) { const { a } = m, c = [a.look.glow, "#9ff0d0"]; await cast(S, m, c, { clip: "m_cast" }); aura(S, a, c, .8, 4); m.heals.forEach(S.applyHeal); S.sfx("heal"); S.fx.burst(a.chest(), "spirit", .9); await S.wait(.6); },
  async springrain(S, m) {
    const { a } = m, team = S.foesOf(m.d).filter(f => f.hp > 0), c = ["#b8f5d8", "#8fe0ff"]; await cast(S, m, c, { big: true }); a.play("summon", { from: .2 }); S.sfx("water");
    const o = mid(team); S.G.dimT = .3; S.shot(v3(o.x + a.dir * 1.6, 1.9, o.z + 6.2), v3(o.x, 1.1, o.z), { k: 5 });
    S.fx.item({ dur: 1.7, step: () => { for (const f of team) for (let i = 0; i < 3; i++) { const x = f.pos.x + rnd(-.9, .9), z = f.pos.z + rnd(-.8, .8); S.fx.emit({ kind: 1, x, y: 4.4, z, vy: -9.5, life: .45, size: .09, c: pick(c), gain: 2, fade: .2 }); if (Math.random() < .25) S.fx.ring(v3(x, .05, z), c[1], .3, .4, { flat: true, w: .12, r0: .02 }); if (Math.random() < .4) S.fx.emit({ x, y: .1, z, vy: rnd(.6, 1.6), life: .9, size: .2, c: "#d6ffe0", gain: 2 }); } } });
    await S.wait(.85); S.sfx("heal"); for (const f of team) { S.fx.sigil(f.pos, "#9ff0b8", 1.2, 1); S.fx.burst(f.chest(), "spirit", .8); f.status.burn = 0; } m.heals.forEach(S.applyHeal); await S.wait(.95);
  },
  async smoke(S, m) { const { a } = m; const an = a.play("throw", { rate: 1.5 }); await S.wait(.2); S.sfx("smoke"); S.fx.puff(v3(a.pos.x, .3, a.pos.z), 46, undefined, 1.25); S.flash("#cfd3da", .22); a.status.smoke = true; S.floater(a, "Hidden", "note"); await an; await S.wait(.2); },

  /* ---------- fire ---------- */
  async fireball(S, m) {
    const { a, d } = m; S.closeup(a, { cut: false, dist: 3.6 }); await cast(S, m, ["#ffb347", "#ff7a2f", "#fff1c2"], { d: .65 });
    S.over(a, d, { k: 6 }); const orb = S.fx.orb(.42 * m.k, "#c41e00", "#ff8a1f", "#fff0b0", .32); orb.position.copy(a.hand()); orb.scale.setScalar(.01); S.scene.add(orb);
    a.play("cast", { fade: .06 }); await S.wait(.25); S.scene.remove(orb); orb.scale.setScalar(1); S.sfx("fire"); S.shake(.06);
    S.fx.shock(ground(a), "#ff9a3c", 1.4);
    await fly(S, a.hand().add(v3(a.dir * .4, .05, 0)), d.chest(), .5, { obj: orb, arc: .12, ease: u => Math.pow(u, 1.3), trail: (p, dv) => { S.scene.add(orb); S.fx.light(p, "#ff8a2a", 26, .12); for (let i = 0; i < 7; i++) S.fx.emit({ x: p.x + rnd(-.25, .25), y: p.y + rnd(-.25, .25), z: p.z + rnd(-.25, .25), vx: -a.dir * rnd(1, 4), vy: rnd(-.4, 1.5), life: rnd(.25, .5), size: rnd(.3, .6) * m.k, c: pick(FIRE), c1: "#b01500", gain: 1.8 }); if (Math.random() < .5) S.fx.emit({ kind: 2, x: p.x, y: p.y, z: p.z, vy: .5, life: .9, size: .4, size1: 1.1, c: "#3b302b", alpha: .4, gain: 1 }); } });
    S.fx.burst(d.chest(), "fire", 1.7 * m.k); S.fx.shock(ground(d), "#ff9a4a", 2.6); S.flash("#ff9a4a", .3); S.sfx("boom", .8); S.shake(.12); m.hit({ flash: "#ffae6b" }); await S.wait(.6);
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
      for (const sd of [-1, 1]) for (let i = 0; i < 3; i++) { const t = rnd(.2, 1) * 2.9 * m.k * open; S.fx.emit({ x: c.x + sd * t * .95, y: c.y + .5 + beat * t * .28 + rnd(-.7, .2), z: c.z - .3, vx: -a.dir * rnd(.5, 2), vy: rnd(-1.6, .6), life: rnd(.35, .8), size: rnd(.08, .22), c: pick(FIRE), c1: "#c01800", gain: 1.7 }); }
      S.fx.light(c.add(v3(0, 0, 1.4)), "#ff8a2a", 5, .15);
    });
    await S.wait(.62); S.shot(v3(d.pos.x + d.dir * 3.4, 1.0, d.pos.z + 4.6), v3(d.pos.x, 1.5, d.pos.z), { cut: true, fov: 42 }); S.cam.follow = () => S.cam.lookT.lerpVectors(d.pos, a.pos, .5).setY(Math.max(1, a.pos.y * .6));
    await a.move(a.near(d, .7), .30, easeIn); flap.dead = true; S.cam.follow = null;
    S.G.dimT = 0; S.flash("#ffd08a", .75); S.sfx("boom", 1.2); S.shake(.3); S.fx.burst(d.chest(), "fire", 3 * m.k); S.fx.shock(ground(d), "#ffb347", 5); S.fx.shock(ground(d), "#ff5a1f", 3.2);
    S.fx.item({ dur: .8, step: () => { for (let i = 0; i < 9; i++) { const q = rnd(0, TAU), r = rnd(0, .8); S.fx.emit({ x: d.pos.x + Math.cos(q) * r, y: rnd(0, .4), z: d.pos.z + Math.sin(q) * r, vy: rnd(4, 9), life: rnd(.4, .7), size: rnd(.4, .8), c: pick(FIRE), c1: "#a01000", gain: 1.8 }); } } });
    a.play("slam", { from: .4, fade: .03 }); m.hit({ kind: "stagger", flash: "#ffae6b" }); await S.wait(.8); S.letterbox(false); S.wide(); await a.goHome();
  },

  /* ---------- wind ---------- */
  async windblade(S, m) {
    const { a, d } = m; S.over(a, d, { k: 4 }); gather(S, () => a.hand(), ["#c9fff6", "#8fe3dc"], .35, .9); await S.wait(.18); const an = a.play("slash", { fade: .06 }); await S.wait(.30); S.sfx("whoosh");
    const g = new THREE.Group(); for (const [r, w, c, k] of [[.95, .30, "#5fd8cc", .8], [.95, .12, "#d8fff8", 2.4], [.80, .04, "#ffffff", 2.6]]) { const x = new THREE.Mesh(new THREE.RingGeometry(r - w, r, 40, 1, -1.15, 2.3), S.fx.basic(c, { gain: k })); g.add(x); } g.scale.setScalar(m.k); g.rotation.set(.25, a.dir > 0 ? 0 : Math.PI, .35);
    await fly(S, a.chest().add(v3(a.dir * .4, 0, 0)), d.chest(), .34, { obj: g, trail: p => { for (let i = 0; i < 5; i++) S.fx.emit({ kind: 1, x: p.x - a.dir * rnd(0, .4), y: p.y + rnd(-.9, .9), z: p.z + rnd(-.3, .3), vx: -a.dir * rnd(2, 6), life: .3, size: .12, c: "#d8fff8", gain: 2 }); S.fx.emit({ kind: 2, x: p.x, y: .15, z: p.z, vx: a.dir, vy: .4, life: .6, size: .3, size1: .9, alpha: .28, gain: 1, c: "#b8b2aa" }); } });
    S.fx.burst(d.chest(), "wind", 1.2 * m.k); m.hit({ flash: "#c9fff6" }); await an; await S.wait(.25);
  },

  /* ---------- storm ---------- */
  async thunderpalm(S, m) {
    const { a, d } = m, c = "#9fc4ff"; let on = true; const arcs = S.fx.item({ step: it => { if (!on) return false; if (it.t > (it.n || 0)) { it.n = it.t + .05; const h = a.hand(); S.fx.bolt(h, h.clone().add(v3(rnd(-.6, .6), rnd(-.6, .6), rnd(-.6, .6))), { c, w: .03 * m.k, d: .09, amp: .15, branches: 1, seg: 3 }); S.fx.light(h, c, 5, .12); S.fx.emit({ x: h.x, y: h.y, z: h.z, life: .1, size: .34, c: "#cfe0ff", alpha: .6 }); } } });
    await cast(S, m, [c, "#ffffff"], { big: true, d: .7 }); S.sfx("zap"); S.over(a, d, { cut: true, k: 7 }); const start = a.chest();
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
  async storm(S, m) { const { a } = m; S.closeup(a, { cut: false, dist: 3.4 }); a.play("m_raise", { loop: true }); S.G.dimT = .5; S.sfx("charge"); S.fx.sigil(a.pos, a.look.glow, 2.4, 1.8); gather(S, () => a.staff ? a.staffTip() : a.hand(), [a.look.glow, "#8fb8ff", "#fff"], 1.1, 2.4, 6); await S.wait(1.1); a.status.charging = true; S.sfx("thunder", .5); S.fx.ring(a.chest(), a.look.glow, 3.2, .6); S.shake(.1); S.floater(a, "Storm gathering", "note"); await S.wait(.4); },
  async thunderfall(S, m) {
    const { a, d } = m, c = "#9fc4ff"; a.status.charging = false; S.letterbox(true); S.title(m.name(), a.look.glow); S.closeup(a); a.play("m_raise", { loop: true }); S.G.dimT = .8; await S.wait(.6); S.on(d, { cut: true, dist: 6.4, h: .8, fov: 48 });
    const n = m.hits.length; for (let i = 0; i < n; i++) { const big = i === n - 1, o = big ? v3() : v3(rnd(-.7, .7), 0, rnd(-.7, .7)), g = ground(d).add(o);
      for (let k = 0; k < (big ? 5 : 1); k++) S.fx.bolt(v3(g.x + rnd(-2, 2), 9, g.z - rnd(0, 2)), g, { c: big ? a.look.glow : c, w: big ? .2 : .09, d: big ? .6 : .28, amp: .8, branches: 3, seg: 6 }); S.flash("#e8f0ff", big ? .85 : .3); S.sfx("thunder", big ? 1 : .5); S.shake(big ? .34 : .1); S.fx.burst(d.chest(), big ? "void" : "bolt", big ? 2.4 : .8); if (big) S.fx.shock(ground(d), a.look.glow, 5); m.hit({ soft: !big, kind: big ? "stagger" : "hurt2", flash: "#cfe0ff" }); await S.wait(big ? .9 : .2); }
  },

  /* ---------- water and ice ---------- */
  async frostlance(S, m) {
    const { a, d } = m, L = []; await cast(S, m, ["#b8ecff", "#7fc4ee", "#ffffff"], { d: .5 }); S.over(a, d, { k: 5 }); a.play("summon", { from: .2, fade: .08 }); S.sfx("ice");
    for (let i = 0; i < 3; i++) { const o = S.prop("IceLance"), p = a.head().add(v3(-a.dir * .25, .45 + (i === 1 ? .35 : 0), (i - 1) * .75)), t = d.chest().add(v3(0, (i - 1) * .16, 0)); o.position.copy(p); o.quaternion.setFromUnitVectors(v3(0, 1, 0), v3().subVectors(t, p).normalize()); S.scene.add(o); L.push([o, p, t]); S.fx.item({ dur: .5, step: (it, dt, u) => { o.scale.setScalar(m.k * .95 * easeOut(u * 1.6)); S.fx.emit({ x: p.x + rnd(-.3, .3), y: p.y + rnd(-.3, .3), z: p.z + rnd(-.3, .3), life: .5, size: .2, c: "#e6faff" }); } }); await S.wait(.09); }
    await S.wait(.38); a.play("cast", { from: .16, fade: .06 }); const fl = [];
    for (const [i, [o, p, t]] of L.entries()) { S.scene.remove(o); S.sfx("star"); fl.push(fly(S, p, t, .24, { obj: o, ease: u => u * u, trail: q => { if (!o.parent) S.scene.add(o); for (let j = 0; j < 3; j++) S.fx.emit({ x: q.x, y: q.y, z: q.z, vx: rnd(-.6, .6), vy: rnd(-.6, .6), vz: rnd(-.6, .6), life: .4, size: .26, c: "#b8ecff" }); } }).then(() => { S.fx.burst(t, "ice", .9); S.sfx("ice"); m.hit({ soft: i < 2, flash: "#b8ecff" }); })); S.scene.add(o); await S.wait(.13); }
    await Promise.all(fl);
    if (m.hits.some(h => h.stun)) { for (let i = 0; i < 7; i++) { const o = S.prop("IceLance"), q = i / 7 * TAU, r = .42; o.position.set(d.pos.x + Math.cos(q) * r, .3, d.pos.z + Math.sin(q) * r); o.rotation.set(Math.sin(q) * .4, 0, -Math.cos(q) * .4); S.fx.mesh(o, 1.3, (it, dt, u) => o.scale.setScalar(rnd(.98, 1) * easeOut(u * 6) * (1 - easeIn(clamp(u * 3 - 2, 0, 1))))); } S.sfx("ice"); await S.wait(.6); }
    await S.wait(.4);
  },
  async tidewyrm(S, m) {
    const { a, d, ds } = m, c = ["#5cc3ee", "#e9fbff", "#1f86c9"]; await cast(S, m, c, { big: true, d: .9 }); a.play("summon", { fade: .08, hold: true }); S.sfx("water"); S.shake(.1);
    const c0 = mid(ds), dir = a.dir, b = v3(a.pos.x - dir * 1.8, -1.2, a.pos.z - 1.6), far = c0.clone().add(v3(dir * 2.4, 0, 0));
    const curve = new THREE.CatmullRomCurve3([b, v3(b.x - dir * .4, 2.2, b.z), v3(b.x + dir * 1.0, 4.3, b.z + 1.2), v3(a.pos.x + dir * 1.8, 3.3, a.pos.z + 1.5), v3(a.pos.x + dir * 2.6, 2.0, -.6), v3(c0.x - dir * 1.7, 3.0, c0.z - 1.0), v3(c0.x - dir * .5, 1.7, c0.z), v3(c0.x + dir * .6, .9, c0.z), v3(far.x, .5, far.z), v3(far.x + dir * 2.5, -1.8, far.z)]);
    const N = 70, M = 12, geo = new THREE.BufferGeometry(), pos = new Float32Array((N + 1) * (M + 1) * 3), nor = new Float32Array(pos.length), uv = new Float32Array((N + 1) * (M + 1) * 2), idx = [];
    for (let i = 0; i <= N; i++) for (let j = 0; j <= M; j++) { uv.set([i / N, j / M], (i * (M + 1) + j) * 2); if (i < N && j < M) { const k = i * (M + 1) + j; idx.push(k, k + M + 1, k + 1, k + 1, k + M + 1, k + M + 2); } }
    geo.setAttribute("position", new THREE.BufferAttribute(pos, 3)); geo.setAttribute("normal", new THREE.BufferAttribute(nor, 3)); geo.setAttribute("uv", new THREE.BufferAttribute(uv, 2)); geo.setIndex(idx);
    const body = new THREE.Mesh(geo, new THREE.ShaderMaterial({ transparent: true, side: THREE.DoubleSide, uniforms: { uT: { value: 0 }, uA: { value: 1 } }, vertexShader: "varying vec2 vU; varying vec3 vN, vV; void main(){ vU = uv; vec4 mv = modelViewMatrix * vec4(position,1.); vN = normalize(normalMatrix * normal); vV = normalize(-mv.xyz); gl_Position = projectionMatrix * mv; }",
      fragmentShader: `varying vec2 vU; varying vec3 vN, vV; uniform float uT, uA; void main(){ float f = 1. - abs(dot(normalize(vN), normalize(vV))); vec2 s = vec2(vU.x * 46., vU.y * 10.); s.x += mod(floor(s.y), 2.) * .5; float sc = smoothstep(.62, .40, length(fract(s) - vec2(.35, .5))); float fl = .5 + .5 * sin(vU.x * 60. - uT * 16. + sin(vU.y * 12.56) * 2.);
        vec3 c = mix(vec3(.03, .25, .55), vec3(.12, .58, .90), sc * .8 + fl * .25); c = mix(c, vec3(.85, .98, 1.) * 1.35, pow(f, 2.) * .9 + smoothstep(.86, 1., fl) * .25); float belly = smoothstep(.12, .0, abs(vU.y - .75)); c = mix(c, vec3(.88, .97, 1.), belly * .6); gl_FragColor = vec4(c, uA * (.90 + .1 * f)); }` }));
    body.frustumCulled = false; const g = new THREE.Group(), head = S.prop("WyrmHead"); head.material = new THREE.MeshLambertMaterial({ vertexColors: true, emissive: "#1f6fa8", emissiveIntensity: .5, side: THREE.DoubleSide }); g.add(body, head);
    const len = .50, D = 1.85, P = v3(), T = v3(), X = v3(), Y = v3(), UPV = v3(0, 1, 0), hitAt = .60; let hx = v3();
    S.fx.mesh(g, D, (it, dt, u) => {
      body.material.uniforms.uT.value = S.G.time; const h = easeOut(u * .5) * .55 + u * .56, h1 = Math.min(1, h);
      for (let i = 0; i <= N; i++) { const t = clamp(h1 - len * (1 - i / N) + (h > 1 ? (h - 1) : 0), 0, 1); curve.getPointAt(t, P); curve.getTangentAt(t, T); X.crossVectors(UPV, T).normalize(); Y.crossVectors(T, X); const k = i / N, r = (.10 + .46 * Math.pow(Math.sin(Math.PI * Math.min(1, k * .56 + .03)), .8)) * m.k * (1 + .06 * Math.sin(k * 40 - S.G.time * 12)); for (let j = 0; j <= M; j++) { const q = j / M * TAU, ca = Math.cos(q), sa = Math.sin(q), o = (i * (M + 1) + j) * 3; for (const [e, w] of [["x", 0], ["y", 1], ["z", 2]]) { const nn = X[e] * ca + Y[e] * sa; nor[o + w] = nn; pos[o + w] = P[e] + nn * r; } } }
      geo.attributes.position.needsUpdate = geo.attributes.normal.needsUpdate = true;
      curve.getPointAt(h1, P); curve.getTangentAt(Math.min(.999, h1), T); hx.copy(P); head.position.copy(P).addScaledVector(T, .06); head.lookAt(P.x + T.x * 5, P.y + T.y * 5, P.z + T.z * 5); head.scale.setScalar(1.55 * m.k); head.visible = h < .985;
      for (let i = 0; i < 6; i++) { const t = Math.max(0, h1 - Math.random() * len); curve.getPointAt(t, X); S.fx.emit({ x: X.x + rnd(-.5, .5), y: X.y + rnd(-.5, .5), z: X.z + rnd(-.5, .5), vx: rnd(-1, 1), vy: rnd(-.5, 1.2), vz: rnd(-1, 1), grav: 8, life: .6, size: .22, c: pick(c), gain: 1.6, floor: true }); }
    });
    S.shot(v3(a.pos.x - dir * 1.2, .55, 7.6), v3(a.pos.x + dir * .6, 2.3, 0), { cut: true, fov: 50 }); S.cam.follow = () => { S.cam.k = 4; S.cam.lookT.set(hx.x * .75, clamp(hx.y * .7, 1, 2.6), 0); S.cam.posT.x = hx.x * .55; };
    await S.wait(D * hitAt); S.cam.follow = null; S.sfx("boom", 1); S.sfx("water"); S.shake(.28); S.flash("#bfeaff", .45);
    for (const f of ds) { S.fx.burst(f.chest(), "water", 2 * m.k); S.fx.shock(ground(f), "#8fe0ff", 3.6, false); S.fx.spray(ground(f), 40, { kind: 0, c, s0: 1, s1: 4, up: 5, size: .22, life: 1.1, grav: 11, floor: true }); m.hitOn(f, { kind: "stagger", flash: "#8fe0ff" }); }
    S.G.dimT = .2; await S.wait(1.1); head.material.dispose();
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

  /* ---------- void ---------- */
  async orbs(S, m) {
    const { a, d } = m, g1 = a.monk ? a.look.glow : "#c79bff", c = [g1, "#7a4fd1"]; await cast(S, m, c, { clip: a.monk ? "m_cast" : "seal", d: .5 }); if (!a.monk) a.play("cast"); S.over(a, d, { k: 4 });
    const at = () => (a.monk ? a.staffTip() : a.hand()).add(v3(0, .1, 0)), O = [0, 1, 2].map(() => S.fx.orb(.19 * m.k, "#2a0a4a", "#8a4be0", "#f1e0ff", .25)); let hold = true; O.forEach(o => S.scene.add(o));
    S.fx.item({ step: it => { if (!hold) return false; const p = at(); O.forEach((o, i) => { const q = it.t * 7 + i * TAU / 3, r = Math.min(.55, it.t * 1.6); o.position.set(p.x + Math.cos(q) * r * .4, p.y + Math.sin(q) * r, p.z + Math.cos(q) * r); }); } }); await S.wait(.45); hold = false;
    await Promise.all(O.map(async (o, i) => { await S.wait(i * .13); const p = o.position.clone(); S.scene.remove(o); S.sfx("whoosh"); const f = fly(S, p, d.chest(), .5, { obj: o, arc: [.9, .1, .5][i], side: [.5, -.9, .9][i] * .6, ease: u => u * u * (1.6 - .6 * u), trail: q => { S.fx.emit({ x: q.x, y: q.y, z: q.z, life: .4, size: .5, c: pick(c), gain: 1.8 }); } }); S.scene.add(o); await f; S.fx.burst(d.chest(), "void", .85); m.hit({ soft: i < 2, flash: "#d9bfff" }); }));
    if (m.heals.length) { S.fx.item({ dur: .5, step: () => { const s = d.chest(), e = a.chest(); for (let i = 0; i < 2; i++) S.fx.emit({ x: s.x, y: s.y + rnd(-.3, .3), z: s.z + rnd(-.3, .3), vx: (e.x - s.x) * 1.9, vy: rnd(.2, 1.2), vz: (e.z - s.z) * 1.9, life: .52, size: .28, c: g1, gain: 2 }); } }); await S.wait(.6); m.heals.forEach(S.applyHeal); S.fx.burst(a.chest(), "spirit", .6); } await S.wait(.35);
  },
  async voidlotus(S, m) {
    const { a, d } = m, c = ["#d08cff", "#ff6ad5", "#7a2fd1"]; await cast(S, m, c, { big: true, d: 1.05 }); S.G.dimT = .92; a.play("crush", { fade: .08, hold: true }); S.sfx("void");
    S.shot(v3(d.pos.x - d.dir * -2.4, 1.0, d.pos.z + 6.2), v3(d.pos.x, 1.35, d.pos.z), { cut: true, fov: 44 }); S.cam.posT.z -= 1.2; S.cam.k = .9; S.fx.sigil(d.pos, c[0], 2.6, 2.6, 2);
    const mat = new THREE.MeshLambertMaterial({ vertexColors: true, side: THREE.DoubleSide, emissive: "#7a1fa8", emissiveIntensity: .12 }), lot = new THREE.Group(), pet = []; lot.position.copy(ground(d));
    for (const [n, s, off, tilt] of [[8, 1.2, 0, .86], [6, 1.0, .4, .58], [5, .78, .1, .34]]) for (let i = 0; i < n; i++) { const p = new THREE.Group(), o = S.prop("Petal"); o.material = mat; p.rotation.y = i / n * TAU + off; p.add(o); o.scale.setScalar(.01); lot.add(p); pet.push([o, s * m.k, tilt, i * .025]); }
    let close = 0, gone = 0; S.fx.mesh(lot, 3.2, (it, dt) => { for (const [o, s, tilt, dl] of pet) { const k = easeOut((it.t - dl) * 1.9); o.scale.setScalar(Math.max(.01, s * k * (1 - gone))); o.rotation.x = .95 * tilt * k * (1 - close) - .62 * close; } lot.rotation.y += dt * (.35 + close * 3); });
    d.move(v3(d.home.x, .5, d.home.z), .8, smooth).catch(() => {}); d.play("stun", { loop: true, fade: .3 });
    S.fx.item({ dur: 1.75, step: it => { const p = d.chest(); for (let i = 0; i < 7; i++) { const q = rnd(0, TAU), r = rnd(1.4, 3.4); S.fx.emit({ kind: 1, x: p.x + Math.cos(q) * r, y: rnd(.1, 3.2), z: p.z + Math.sin(q) * r, vx: -Math.cos(q) * r * 2.6 - Math.sin(q) * 3, vy: rnd(-.6, .6), vz: -Math.sin(q) * r * 2.6 + Math.cos(q) * 3, life: .38, size: .14, c: pick(c), gain: 2.6 }); } } });
    const core = S.fx.orb(.95, "#000000", "#1a0630", "#e06aff", .12); core.position.copy(d.chest()).setY(1.7); S.fx.mesh(core, 1.95, (it, dt, u) => { core.scale.setScalar(Math.max(.01, smooth(clamp(u * 3 - 1.1, 0, 1)) * (1 - easeIn(clamp(u * 5 - 4, 0, 1))))); });
    await S.wait(1.05); S.fx.item({ dur: .5, step: (it, dt, u) => { close = easeIn(u); } }); await S.wait(.52); close = 1; S.sfx("void"); await S.wait(.36);
    gone = 1; S.G.dimT = 0; S.slowmo(.25); S.flash("#f3d8ff", .9); S.sfx("boom", 1.4); S.shake(.4); const p = d.chest(); S.fx.burst(p, "void", 3.4 * m.k); S.fx.ring(p, "#ff9ae8", 6, .8, { w: .08 }); S.fx.ring(p, "#d08cff", 4.4, .6); S.fx.shock(ground(d), "#d08cff", 6);
    S.fx.spray(p, 60, { kind: 3, c: ["#c24fd6", "#ff9ae8", "#5a1c78"], s0: 1, s1: 6, size: .22, size1: .16, life: 2, drag: 1.6, grav: 1.2, spin: 6, gain: 1.3, fade: .5 });
    m.hit({ kind: "stagger", flash: "#e8b8ff" }); d.move(d.home, .35, easeIn).catch(() => {}); await S.wait(1.25); mat.dispose();
  },
};
