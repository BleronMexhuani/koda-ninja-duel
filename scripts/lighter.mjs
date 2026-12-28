// Makes the light copies that phones and small graphics chips load: the same shapes with fewer triangles.
// Usage: node scripts/lighter.mjs [name ...]   (reads web/static/parts, writes web/static/parts/lite)
// Every step folds one point into a neighbour, always the pair that changes the outline least. Points keep
// their own normal, colour, skin weights and texture spot, so materials, faces and movement stay intact.
import fs from "fs";
import path from "path";
import { fileURLToPath } from "url";

const DIR = path.join(path.dirname(fileURLToPath(import.meta.url)), "../web/static/parts/");
const read = f => { const b = fs.readFileSync(DIR + f), n = b.readUInt32LE(0); return { b, at: 4 + n, head: JSON.parse(b.subarray(4, 4 + n)) }; };
const slice = (b, o, T, n) => new T(b.buffer.slice(b.byteOffset + o, b.byteOffset + o + n * T.BYTES_PER_ELEMENT));

class Heap {
  constructor() { this.k = []; this.v = []; }
  push(k, v) { const K = this.k, V = this.v; let i = K.length; K.push(k); V.push(v); while (i) { const p = (i - 1) >> 1; if (K[p] <= k) break; K[i] = K[p]; V[i] = V[p]; i = p; } K[i] = k; V[i] = v; }
  pop() { const K = this.k, V = this.v, out = V[0], k = K.pop(), v = V.pop(), n = K.length; if (n) { let i = 0; for (;;) { let c = 2 * i + 1; if (c >= n) break; if (c + 1 < n && K[c + 1] < K[c]) c++; if (K[c] >= k) break; K[i] = K[c]; V[i] = V[c]; i = c; } K[i] = k; V[i] = v; } return out; }
  get size() { return this.k.length; }
}

function thin(m, ix, goal, weight = () => 1, hard = false) { // hard: built things, with sharp edges and small ornaments that must stay readable
  const n = m.n, pos = m.pos, nor = m.nor, col = m.col, uv = m.uv, T = ix.length / 3, cls = new Int32Array(n), P = [], verts = [], seen = new Map();
  for (let i = 0; i < n; i++) { const k = `${Math.round(pos[i * 3] * 2e4)},${Math.round(pos[i * 3 + 1] * 2e4)},${Math.round(pos[i * 3 + 2] * 2e4)}`; let c = seen.get(k); if (c === undefined) { seen.set(k, c = P.length); P.push([pos[i * 3], pos[i * 3 + 1], pos[i * 3 + 2]]); verts.push([]); } cls[i] = c; verts[c].push(i); }
  const N = P.length, tri = Int32Array.from(ix), alive = new Uint8Array(T).fill(1), at = Array.from({ length: N }, () => new Set()), Q = Array.from({ length: N }, () => new Float64Array(10)), W = P.map(p => weight(p)), root = Int32Array.from({ length: N }, (_, i) => i), top = i => { while (root[i] !== i) i = root[i] = root[root[i]]; return i; };
  if (hard) { // every separate piece counts by its own size
    for (let t = 0; t < T; t++) for (let k = 1; k < 3; k++) root[top(cls[ix[t * 3 + k]])] = top(cls[ix[t * 3]]); const box = new Map(); P.forEach((p, i) => { const r = top(i), b = box.get(r) || box.set(r, [9e9, 9e9, 9e9, -9e9, -9e9, -9e9]).get(r); for (let k = 0; k < 3; k++) { b[k] = Math.min(b[k], p[k]); b[k + 3] = Math.max(b[k + 3], p[k]); } });
    P.forEach((p, i) => { const b = box.get(top(i)), D = Math.hypot(b[3] - b[0], b[4] - b[1], b[5] - b[2]); W[i] *= 1 / Math.max(.02, Math.min(4, D)) ** 3; });
  }
  const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2], len = a => Math.hypot(a[0], a[1], a[2]);
  const plane = (q, nx, ny, nz, d, w) => { q[0] += w * nx * nx; q[1] += w * nx * ny; q[2] += w * nx * nz; q[3] += w * nx * d; q[4] += w * ny * ny; q[5] += w * ny * nz; q[6] += w * ny * d; q[7] += w * nz * nz; q[8] += w * nz * d; q[9] += w * d * d; };
  const err = (q, p) => { const [x, y, z] = p; return q[0] * x * x + 2 * q[1] * x * y + 2 * q[2] * x * z + 2 * q[3] * x + q[4] * y * y + 2 * q[5] * y * z + 2 * q[6] * y + q[7] * z * z + 2 * q[8] * z + q[9]; };
  let left = 0; const edges = new Map(), ek = (a, b) => a < b ? a * N + b : b * N + a;
  for (let t = 0; t < T; t++) {
    const a = cls[tri[t * 3]], b = cls[tri[t * 3 + 1]], c = cls[tri[t * 3 + 2]]; if (a === b || b === c || a === c) { alive[t] = 0; continue; } left++;
    const cr = cross(sub(P[b], P[a]), sub(P[c], P[a])), L = len(cr) || 1e-12, q = [cr[0] / L, cr[1] / L, cr[2] / L], d = -dot(q, P[a]); for (const v of [a, b, c]) { at[v].add(t); plane(Q[v], q[0], q[1], q[2], d, L / 2 * W[v]); }
    for (const [u, v] of [[a, b], [b, c], [c, a]]) { const k = ek(u, v), e = edges.get(k); if (e) e.c++; else edges.set(k, { u, v, c: 1, n: q }); }
  }
  const rim = new Uint8Array(N); for (const e of edges.values()) if (e.c !== 2) { rim[e.u] = rim[e.v] = 1; const d = sub(P[e.v], P[e.u]), L = len(d) || 1e-9, s = cross(d, e.n), S = len(s) || 1e-9, w = L * L * 4; s[0] /= S; s[1] /= S; s[2] /= S; for (const v of [e.u, e.v]) plane(Q[v], s[0], s[1], s[2], -dot(s, P[e.u]), w * W[v]); }
  const twin = (a, B) => { let best = -1, bd = 1e9; for (const b of verts[B]) { let d = col[a * 4 + 3] !== col[b * 4 + 3] ? 50 : 0; d += 1 - (nor[a * 4] * nor[b * 4] + nor[a * 4 + 1] * nor[b * 4 + 1] + nor[a * 4 + 2] * nor[b * 4 + 2]) / 16129; for (let k = 0; k < 3; k++) d += Math.abs(col[a * 4 + k] - col[b * 4 + k]) / 700; if (uv) d += Math.hypot(uv[a * 2] - uv[b * 2], (uv[a * 2 + 1] - uv[b * 2 + 1]) * .25) / 65535 * 24; if (d < bd) { bd = d; best = b; } } return [best, bd]; };
  const shared = (A, B) => { let c = 0; for (const t of at[A]) if (at[B].has(t)) c++; return c; };
  const cost = (A, B) => {
    const s = shared(A, B); if (!s || rim[A] && (!rim[B] || s !== 1)) return Infinity; const q = new Float64Array(10); for (let k = 0; k < 10; k++) q[k] = Q[A][k] + Q[B][k]; let e = Math.max(0, err(q, P[B])); const L2 = dot(sub(P[A], P[B]), sub(P[A], P[B])); let pen = 0; const done = new Set();
    for (const t of at[A]) {
      const c = [cls[tri[t * 3]], cls[tri[t * 3 + 1]], cls[tri[t * 3 + 2]]], i = c.indexOf(A), va = tri[t * 3 + i]; if (!done.has(va)) { done.add(va); pen = Math.max(pen, twin(va, B)[1]); } if (c.includes(B)) continue;
      const a = P[c[(i + 1) % 3]], b = P[c[(i + 2) % 3]], n0 = cross(sub(a, P[A]), sub(b, P[A])), n1 = cross(sub(a, P[B]), sub(b, P[B])), l0 = len(n0), l1 = len(n1); if (l1 < 1e-10 || dot(n0, n1) < (hard ? .92 : .35) * l0 * l1) return Infinity;
    }
    if (pen > (hard ? .22 : 20)) return Infinity; return e + pen * L2 * L2 * 2 * W[A] + L2 * 1e-9;
  };
  const heap = new Heap(), ver = new Int32Array(N), offer = (A, B) => { const c = cost(A, B); if (c < Infinity) heap.push(c, [A, B, ver[A], ver[B]]); }; for (const e of edges.values()) { offer(e.u, e.v); offer(e.v, e.u); }
  while (left > goal && heap.size) {
    const [A, B, x, y] = heap.pop(); if (ver[A] !== x || ver[B] !== y || !at[A].size) continue;
    for (const t of [...at[A]]) { const c = [0, 1, 2].map(k => cls[tri[t * 3 + k]]); if (c.includes(B)) { alive[t] = 0; left--; for (const v of c) at[v].delete(t); } else { const i = c.indexOf(A); tri[t * 3 + i] = twin(tri[t * 3 + i], B)[0]; at[A].delete(t); at[B].add(t); } }
    for (let k = 0; k < 10; k++) Q[B][k] += Q[A][k]; ver[A]++; ver[B]++; const near = new Set(); for (const t of at[B]) for (let k = 0; k < 3; k++) near.add(cls[tri[t * 3 + k]]); near.delete(B); for (const v of near) { offer(v, B); offer(B, v); }
  }
  const out = [], from = []; for (let t = 0; t < T; t++) if (alive[t]) { out.push(tri[t * 3], tri[t * 3 + 1], tri[t * 3 + 2]); from.push(t); } return { ix: out, from };
}

const mesh = (p, m) => ({ ...m, pos: slice(p.b, p.at + m.pos, Float32Array, m.n * 3), nor: slice(p.b, p.at + m.nor, Int8Array, m.n * 4), col: slice(p.b, p.at + m.col, Uint8Array, m.n * 4), joi: m.joi === undefined ? null : slice(p.b, p.at + m.joi, Uint8Array, m.n * 4), wei: m.wei === undefined ? null : slice(p.b, p.at + m.wei, Uint8Array, m.n * 4), uv: m.uv === undefined ? null : slice(p.b, p.at + m.uv, Uint16Array, m.n * 2), idx: slice(p.b, p.at + m.idx, m.big ? Uint32Array : Uint16Array, m.i) });
function save(file, head, list) {
  const meshes = [], blobs = []; let at = 0; const put = a => { const o = at, b = Buffer.from(a.buffer, a.byteOffset, a.byteLength); blobs.push(b); at += b.length; const pad = -at & 3; if (pad) { blobs.push(Buffer.alloc(pad)); at += pad; } return o; };
  for (const { name, m, ix, more } of list) { const map = new Int32Array(m.n).fill(-1), keep = []; const idx = ix.map(v => map[v] < 0 ? (map[v] = keep.push(v) - 1) : map[v]), pick = (a, c) => { const r = new a.constructor(keep.length * c); keep.forEach((v, i) => { for (let k = 0; k < c; k++) r[i * c + k] = a[v * c + k]; }); return r; }, big = keep.length > 65535;
    const h = { name, n: keep.length, pos: put(pick(m.pos, 3)), nor: put(pick(m.nor, 4)), col: put(pick(m.col, 4)) }; if (m.joi) { h.joi = put(pick(m.joi, 4)); h.wei = put(pick(m.wei, 4)); } if (m.uv) h.uv = put(pick(m.uv, 2)); h.idx = put(big ? Uint32Array.from(idx) : Uint16Array.from(idx)); h.i = idx.length; h.big = big; meshes.push({ ...h, ...more }); }
  let j = Buffer.from(JSON.stringify({ ...head, meshes })); j = Buffer.concat([j, Buffer.alloc((-(4 + j.length) & 3), 32)]); const n = Buffer.alloc(4); n.writeUInt32LE(j.length); fs.writeFileSync(DIR + "lite/" + file, Buffer.concat([n, j, ...blobs])); return 4 + j.length + at;
}

const names = process.argv.slice(2), all = fs.readdirSync(DIR).filter(f => /^(face_.*|arena)\.bin$/.test(f) && (!names.length || names.some(n => f.startsWith(n))));
for (const f of all) {
  const t0 = Date.now(), p = read(f), head = p.head; let size, was = 0, now = 0;
  if (f.startsWith("face_")) { // only the order of the triangles is stored; points and expressions are shared with the full face
    const m = mesh(p, head.meshes[0]), r = thin(m, m.idx, Math.round(m.i / 3 * .41), ([x, y, z]) => y > 1.592 && y < 1.660 && z > .05 && Math.abs(x) > .008 && Math.abs(x) < .058 ? 400 : y > 1.50 && y < 1.555 && z > .08 && Math.abs(x) < .034 ? 400 /* lids and lips first */ : y > 1.535 && y < 1.68 && z > .07 ? 14 : y > 1.47 ? 2 : Math.abs(x) > .44 && y < 1.05 ? 5 : 1), zones = {}; let k = 0;
    for (const [z, [a, n]] of Object.entries(head.zones).sort((a, b) => a[1][0] - b[1][0])) { const from = k; while (k < r.from.length && r.from[k] * 3 < a + n) k++; zones[z] = [from * 3, (k - from) * 3]; }
    let j = Buffer.from(JSON.stringify({ zones, i: r.ix.length })); j = Buffer.concat([j, Buffer.alloc((-(4 + j.length) & 3), 32)]); const n = Buffer.alloc(4); n.writeUInt32LE(j.length); const o = Buffer.concat([n, j, Buffer.from(Uint16Array.from(r.ix).buffer)]); fs.writeFileSync(DIR + "lite/" + f.replace(".bin", ".idx"), o); size = o.length; was = m.i / 3; now = r.ix.length / 3;
  } else size = save(f, head, head.meshes.map(h => { const m = mesh(p, h); was += m.i / 3; if (h.name === "Leaves") { const ix = Array.from(m.idx.subarray(0, Math.floor(m.i * .45 / 3) * 3)); now += ix.length / 3; return { name: h.name, m, ix, more: { share: .45 } }; } const r = thin(m, m.idx, Math.round(m.i / 3 * (f === "arena.bin" ? .5 : .46)), f === "arena.bin" ? ([x, y, z]) => Math.hypot(x, z) < 2.4 && y < .4 ? 60 : 1 : undefined, f === "arena.bin"); now += r.ix.length / 3; return { name: h.name, m, ix: r.ix }; }));
  console.log(f, was, "->", now, "triangles,", Math.round(size / 1024), "KB,", Date.now() - t0, "ms");
}
