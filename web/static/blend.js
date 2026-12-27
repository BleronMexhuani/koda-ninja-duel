/* One movement flows into the next. The new clip plays at once and in full; what the body still has to
   make up for (how far each joint is away, and how fast it was turning) dies out on top of it. A movement
   that is cut short halfway through therefore never makes a joint jump, however often it happens. */
import * as THREE from "./vendor/three.module.js";
const Q = new THREE.Quaternion(), P = new THREE.Quaternion(), V = new THREE.Vector3(), clamp = (x, a, b) => Math.min(b, Math.max(a, x));

// A curve from x with speed v down to nothing in at most T seconds, without a kick at either end
function settle(c, x, v, T) {
  c.x = x; if (x < 1e-5) { c.T = 0; return; } v = clamp(v, -x / T * 5, 0); T = v < 0 ? Math.min(T, -5 * x / v) : T; const a = Math.max(0, (-8 * v * T - 20 * x) / (T * T));
  c.T = T; c.v = v; c.a = a; c.k5 = -(a * T * T + 6 * v * T + 12 * x) / (2 * T ** 5); c.k4 = (3 * a * T * T + 16 * v * T + 30 * x) / (2 * T ** 4); c.k3 = -(3 * a * T * T + 12 * v * T + 20 * x) / (2 * T ** 3);
}
const left = (c, t) => t >= c.T ? 0 : Math.max(0, ((((c.k5 * t + c.k4) * t + c.k3) * t + c.a / 2) * t + c.v) * t + c.x);
const angle = (q, axis) => { const s = q.w < 0 ? -1 : 1, d = (q.x * axis.x + q.y * axis.y + q.z * axis.z) * s; return 2 * Math.atan2(d, q.w * s); };

export class Blend {
  // bones: the joints the clips move; the first one also travels
  constructor(bones) { this.J = bones.map(b => ({ b, raw: b.quaternion.clone(), now: b.quaternion.clone(), was: b.quaternion.clone(), axis: new THREE.Vector3(1, 0, 0), T: 0, x: 0 })); const h = this.hip = bones[0]; this.at = { raw: h.position.clone(), now: h.position.clone(), was: h.position.clone(), axis: new THREE.Vector3(), T: 0, x: 0 }; this.t = 0; this.fresh = 0; this.dt = 1 / 60; this.any = false; }
  // The clip has just changed: make up for the difference within T seconds
  start(T) { this.fresh = T; if (!T) { this.at.T = 0; for (const j of this.J) j.T = 0; } }
  // The mixer writes a joint only when the clip's value changes, so what was added comes off before it runs
  undo() { if (!this.any) return; for (const j of this.J) j.b.quaternion.copy(j.raw); this.hip.position.copy(this.at.raw); }
  apply(dt) {
    const A = this.at; for (const j of this.J) j.raw.copy(j.b.quaternion); A.raw.copy(this.hip.position);
    if (this.fresh && this.any) {
      const T = this.fresh, d = Math.max(this.dt, .004); this.fresh = 0; this.t = 0;
      for (const j of this.J) { P.copy(j.raw).invert(); Q.copy(j.now).multiply(P); if (Q.w < 0) Q.set(-Q.x, -Q.y, -Q.z, -Q.w); const s = Math.hypot(Q.x, Q.y, Q.z); if (s < 1e-4) { j.T = 0; continue; } j.axis.set(Q.x / s, Q.y / s, Q.z / s); const x = 2 * Math.atan2(s, Q.w); Q.copy(j.was).multiply(P); let w = angle(Q, j.axis); if (Math.abs(x - w) > 1.2) w = x; settle(j, x, (x - w) / d, T); }
      V.subVectors(A.now, A.raw); const x = V.length(); if (x < 1e-4) A.T = 0; else { A.axis.copy(V).divideScalar(x); settle(A, x, (x - V.subVectors(A.was, A.raw).dot(A.axis)) / d, T); }
    }
    this.t += dt; let live = false;
    for (const j of this.J) { const x = j.T ? left(j, this.t) : 0; if (x > 1e-5) { j.b.quaternion.premultiply(Q.setFromAxisAngle(j.axis, x)); live = true; } else j.T = 0; if (dt > 0) { j.was.copy(j.now); j.now.copy(j.b.quaternion); } }
    const x = A.T ? left(A, this.t) : 0; if (x > 1e-5) this.hip.position.addScaledVector(A.axis, x); else A.T = 0; if (dt > 0) { A.was.copy(A.now); A.now.copy(this.hip.position); this.dt = dt; } this.any = true; return live;
  }
}
export const MOVED = ["hips", "spine", "chest", "neck", "head", "armL", "foreL", "handL", "fingL", "thighL", "shinL", "footL", "armR", "foreR", "handR", "fingR", "thighR", "shinR", "footR", "staff"];
