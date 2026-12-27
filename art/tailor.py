"""Cuts clothes around a real body and drapes them with Blender's cloth simulation."""
import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from rig import *

CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cache")
OURS = JOINTS
IX = {n: i for i, n in enumerate(OURS)}
FINGERS = DIGITS
PLAIN = {d + s: ("hand" if d == "t1" else "th" if d[0] == "t" else {"1": "fing", "2": "f2", "3": "f3"}[d[1]]) + s for s in "LR" for d in DIGITS}
AXIS = {}
for _s in "LR":
    AXIS["arm" + _s] = (BONES["arm" + _s][1], (BONES["arm" + _s][2] - BONES["arm" + _s][1]).normalized())
    AXIS["leg" + _s] = (BONES["thigh" + _s][1], (BONES["shin" + _s][2] - BONES["thigh" + _s][1]).normalized())


class Body:
    """A person from people.py with quick lookups."""

    def __init__(self, sex):
        r = np.load(os.path.join(CACHE, "body_" + sex + ".npz"))
        self.sex, self.P, self.F, self.W = sex, r["pos"], r["faces"], r["wei"]
        self.arm = {s: self.W[:, [IX[x + s] for x in ["arm", "fore", "hand"] + DIGITS]].sum(1) for s in "LR"}
        self.leg = {s: self.W[:, [IX[x + s] for x in ("thigh", "shin", "foot")]].sum(1) for s in "LR"}
        self.tree = tree_of(self.P, self.F)
        a = np.maximum(self.arm["L"], self.arm["R"])
        self.trunk = tree_of(self.P, self.F[(a[self.F] < .5).all(1)])

    def weights(self, p, k=4):
        """Weights of the nearest spot on the skin, as a dict of our export bones."""
        loc, nrm, i, d = self.tree.find_nearest(Vector(p))
        return self.at(loc, self.F[i])

    def at(self, loc, f):
        w = np.array([1 / (1e-5 + (Vector(self.P[v]) - loc).length) for v in f])
        return pack((self.W[f] * w[:, None]).sum(0) / w.sum())


def pack(w):
    """Row of OURS weights -> dict of exported bones; finger joints fall back to the hand's."""
    out = {}
    for i in np.nonzero(w > .004)[0]:
        n = PLAIN.get(OURS[i], OURS[i])
        out[n] = out.get(n, 0) + float(w[i])
    return out


def tree_of(P, F):
    return BVHTree.FromPolygons([tuple(p) for p in P], [tuple(dict.fromkeys(int(i) for i in f)) for f in F])


def obj(name, V_, F_):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in V_], [], [tuple(dict.fromkeys(int(i) for i in f)) for f in F_]); me.update()
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    return o


def grid(ob):
    n = len(ob.data.vertices); a = np.empty(n * 3); ob.data.vertices.foreach_get("co", a)
    return a.reshape(-1, 3)


def remesh(P, F, voxel, relax=6):
    """One clean, even surface around everything that is passed in."""
    o = obj("shell", P, F)
    # close open borders so the volume is well defined
    bm = bmesh.new(); bm.from_mesh(o.data)
    bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0)
    bm.to_mesh(o.data); bm.free()
    m = o.modifiers.new("r", "REMESH"); m.mode, m.voxel_size, m.use_smooth_shade = "VOXEL", voxel, True
    s = o.modifiers.new("s", "SMOOTH"); s.factor, s.iterations = .5, relax
    me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(o)
    return me


def arm_d(p):
    """(side, distance along the arm from the shoulder, offset from its axis)"""
    s = "L" if p[0] > 0 else "R"
    a, d = AXIS["arm" + s]
    q = Vector(p) - a
    t = q.dot(d)
    return s, t, q - d * t


class Cloth:
    """A garment under construction: a bmesh plus the weights of the shell it was cut from."""

    def __init__(self, me, src=None):
        self.bm = bmesh.new(); self.bm.from_mesh(me)
        self.src = src

    def cut(self, co, no, where=None, remove=True):
        """Slices along a plane; with remove, drops everything on the side the normal points to."""
        bm = self.bm
        co, no = Vector(co), Vector(no).normalized()
        fs = [f for f in bm.faces if where is None or where(f.calc_center_median())]
        es = {e for f in fs for e in f.edges}; vs = {v for f in fs for v in f.verts}
        bmesh.ops.bisect_plane(bm, geom=fs + list(es) + list(vs), plane_co=co, plane_no=no, dist=1e-4)
        if remove:
            bmesh.ops.delete(bm, geom=[f for f in bm.faces if (where is None or where(f.calc_center_median())) and (f.calc_center_median() - co).dot(no) > 0], context="FACES")
        bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
        return self

    def drop(self, test):
        bmesh.ops.delete(self.bm, geom=[f for f in self.bm.faces if test(f.calc_center_median())], context="FACES")
        return self

    def tidy(self):
        """Keeps the largest piece and removes slivers."""
        bm = self.bm
        bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=.0012)
        seen, best = set(), []
        for f in bm.faces:
            if f in seen:
                continue
            st, comp = [f], []
            seen.add(f)
            while st:
                g = st.pop(); comp.append(g)
                for e in g.edges:
                    for h in e.link_faces:
                        if h not in seen:
                            seen.add(h); st.append(h)
            if len(comp) > len(best):
                best = comp
        keep = set(best)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f not in keep], context="FACES")
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
        for _ in range(10):  # even out cut edges
            new = {}
            for v in bm.verts:
                q = [e.other_vert(v) for e in v.link_edges if e.is_boundary]
                if len(q) == 2 and (q[0].co - v.co).normalized().dot((q[1].co - v.co).normalized()) < -.05:
                    new[v] = v.co * .5 + (q[0].co + q[1].co) * .25
            for v, c in new.items():
                v.co = c
        bm.verts.ensure_lookup_table(); bm.verts.index_update()
        return self

    def arrays(self):
        self.bm.verts.index_update()
        return np.array([v.co for v in self.bm.verts]), [tuple(v.index for v in f.verts) for f in self.bm.faces]


def drape(P, F, body, pin, frames=34, grow=.05, mass=.25, bend=1.2, stiff=18, gap=.004, extra=(), selfc=False, damp=6, gravity=1.0, friction=6):
    """Runs the cloth simulation. pin: weight per vertex. grow: how much larger the cloth is than its cut (this makes folds)."""
    sc = bpy.context.scene
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    cols = [obj("body", *body)] + [obj("under%d" % i, *e) for i, e in enumerate(extra)]
    for c in cols:
        c.modifiers.new("c", "COLLISION")
        c.collision.thickness_outer, c.collision.thickness_inner, c.collision.cloth_friction, c.collision.damping = gap, .02, friction, .3
    o = obj("cloth", P, F)
    g = o.vertex_groups.new(name="pin")
    for i, w in enumerate(pin):
        if w > .001:
            g.add([i], float(w), "REPLACE")
    m = o.modifiers.new("cloth", "CLOTH"); s = m.settings
    s.quality, s.mass, s.air_damping = 7, mass, 2
    s.tension_stiffness = s.compression_stiffness = stiff; s.shear_stiffness, s.bending_stiffness = stiff * .4, bend
    s.tension_damping = s.compression_damping = damp; s.bending_damping = .6
    s.vertex_group_mass, s.pin_stiffness = "pin", 1
    s.shrink_min = -grow
    s.effector_weights.gravity = gravity
    c = m.collision_settings; c.collision_quality, c.distance_min, c.use_self_collision, c.self_distance_min = 4, gap, selfc, .004
    m.point_cache.frame_start, m.point_cache.frame_end = 1, frames
    sc.frame_start, sc.frame_end = 1, frames
    for f in range(1, frames + 1):
        sc.frame_set(f)
    me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    a = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", a)
    a = a.reshape(-1, 3)
    if not np.isfinite(a).all() or np.abs(a - P).max() > 1.2:
        print("CLOTH BLEW UP, using the cut shape"); return P.copy()
    return a


def iron(D, F, tree, name="", gap=.006, rounds=80):
    """Finds cloth that the simulation left crumpled, smooths it and lifts it off the body again."""
    D = np.array(D, float); T = np.array([f[:3] for f in F]); own = {}
    for i, f in enumerate(F):
        for a, b in zip(f, f[1:] + f[:1]):
            own.setdefault((min(a, b), max(a, b)), []).append(i)
    pairs = np.array([v for v in own.values() if len(v) == 2]); rim = np.array([k for k, v in own.items() if len(v) == 1]); FA = np.array(F); first = None; busy = np.zeros(len(D))
    for r in range(rounds):
        n = np.cross(D[T[:, 1]] - D[T[:, 0]], D[T[:, 2]] - D[T[:, 0]]); n /= np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
        bad = pairs[(n[pairs[:, 0]] * n[pairs[:, 1]]).sum(1) < .45]; first = len(bad) if first is None else first
        if not len(bad):
            break
        hot = np.zeros(len(D)); hot[FA[bad.ravel()].ravel()] = 1; hot = np.minimum(1, smooth_attr(hot, F, 3) * 3); busy = np.maximum(busy, hot)
        soft = smooth_attr(D, F, 2); line, cnt = np.zeros_like(D), np.zeros(len(D))  # an edge is evened out along itself
        for a, b in ((0, 1), (1, 0)):
            np.add.at(line, rim[:, a], D[rim[:, b]]); np.add.at(cnt, rim[:, a], 1)
        e = cnt > 1; soft[e] = .5 * D[e] + .5 * line[e] / cnt[e][:, None]; D += (soft - D) * hot[:, None] * .8
        for i in np.nonzero(hot > .05)[0]:
            h = tree.find_nearest(Vector(D[i]), .06)
            if h[0]:
                far = (Vector(D[i]) - h[0]).dot(h[1])
                if far < gap:
                    D[i] += np.array(h[1]) * (gap - far)
    print("IRON", name, "creases", first, "->", len(bad), flush=True)
    return D


def smooth_attr(X, F, n):
    """Averages a per-vertex array over neighbours."""
    e = np.array([(f[i], f[(i + 1) % len(f)]) for f in F for i in range(len(f))])
    for _ in range(n):
        acc, cnt = X.copy(), np.ones(len(X))
        np.add.at(acc, e[:, 0], X[e[:, 1]]); np.add.at(cnt, e[:, 0], 1)
        np.add.at(acc, e[:, 1], X[e[:, 0]]); np.add.at(cnt, e[:, 1], 1)
        X = acc / cnt.reshape(-1, *([1] * (X.ndim - 1)))
    return X


def carry(P, SP, SF, SW, F, n=4):
    """Weights for cloth points from the shell they were cut from."""
    t = tree_of(SP, SF)
    W = np.zeros((len(P), SW.shape[1]))
    for i, p in enumerate(P):
        loc, _, k, _ = t.find_nearest(Vector(p))
        f = [int(x) for x in SF[k]]
        w = np.array([1 / (1e-5 + (Vector(SP[v]) - loc).length) for v in f])
        W[i] = (SW[f] * w[:, None]).sum(0) / w.sum()
    return smooth_attr(W, F, n)


def borders(F):
    """Border loops of a mesh as lists of vertices."""
    cnt = {}
    for f in F:
        for i in range(len(f)):
            a, b = f[i], f[(i + 1) % len(f)]
            cnt[(a, b)] = 1
    nxt = {a: b for a, b in cnt if (b, a) not in cnt}
    out = []
    while nxt:
        a = next(iter(nxt)); loop = [a]
        while a in nxt:
            b = nxt.pop(a)
            if b == loop[0]:
                break
            loop.append(b); a = b
        out.append(loop)
    return out


def normals(P, F):
    N = np.zeros_like(P)
    for f in F:
        a, b, c = P[f[0]], P[f[1]], P[f[2]]
        n = np.cross(b - a, P[f[-1]] - a) if len(f) == 3 else np.cross(c - a, P[f[3]] - b)
        for i in f:
            N[i] += n
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)


def lay(m, P, F, W, ref, col, thick=.0025, lining=None):
    """Adds draped cloth to a Mesh with a turned hem, so edges have thickness. col: colour, or a function of the face centre on the cut pattern (ref)."""
    N = normals(P, F)
    base = len(m.v)
    ws = [pack(w) for w in W]
    for p, w in zip(P, ws):
        m.vert(p, w)
    cs = []
    for f in F:
        k = col(ref[list(f)].mean(0)) if callable(col) else col; cs.append(k)
        m.face([base + i for i in f], k)
    if not thick:
        return base
    fc = {}
    for f, k in zip(F, cs):
        for i in f:
            fc.setdefault(i, k)
    for loop in borders(F):
        if len(loop) < 6:
            continue
        # neighbours of the border point into the cloth, so the hem folds back under itself
        ins, deep = [], []
        near = {}
        L = set(loop)
        for f in F:
            for i in f:
                if i in L:
                    near.setdefault(i, []).extend(j for j in f if j not in L)
        n = len(loop)
        for i in loop:
            q = P[near[i]].mean(0) if near.get(i) else P[i]
            qn = N[near[i]].mean(0) if near.get(i) else N[i]
            d = q - P[i]; far = max(np.linalg.norm(d), 1e-9)
            t = min(1, .012 / far); o = N[i] * (1 - t) + qn * t; o /= max(np.linalg.norm(o), 1e-9)
            d = d / far
            ins.append(m.vert(P[i] - N[i] * thick - d * .0005, ws[i])); deep.append(m.vert(P[i] + d * far * t - o * thick * 1.7, ws[i]))
        for a in range(n):
            b = (a + 1) % n
            if np.linalg.norm(P[loop[a]] - P[loop[b]]) > .08:
                continue
            m.face((base + loop[b], base + loop[a], ins[a], ins[b]), fc[loop[a]])
            m.face((ins[b], ins[a], deep[a], deep[b]), lining or fc[loop[a]])
    return base


# ---------- measuring the dressed body ----------
class Tape:
    """Measures the outside of whatever has been put on so far."""

    def __init__(self, body):
        self.b = body
        a = np.maximum(body.arm["L"], body.arm["R"])
        self.sets = {"trunk": [(body.P, [tuple(f) for f in body.F[(a[body.F] < .5).all(1)]])], "all": [(body.P, [tuple(f) for f in body.F])]}
        self.t = {}

    def add(self, P, F, W=None):
        self.sets["all"].append((P, F))
        if W is not None:
            a = W[:, [IX[x + q] for q in "LR" for x in ("arm", "fore", "hand")]].sum(1)
            F = [f for f in F if a[list(f)].max() < .45]
        self.sets["trunk"].append((P, F))
        self.t = {}

    def tree(self, k):
        if k not in self.t:
            vs, fs = [], []
            for P, F in self.sets[k]:
                b = len(vs); vs += [tuple(p) for p in P]; fs += [tuple(dict.fromkeys(int(i) + b for i in f)) for f in F]
            self.t[k] = BVHTree.FromPolygons(vs, fs)
        return self.t[k]

    def ring(self, u, n=64, c=None, taut=3, key="trunk", tilt=0.0):
        """Radii around the trunk at height u, evened out like a pulled belt."""
        c = c or V(0, -.005, u)
        out = []
        for k in range(n):
            a = math.tau * k / n
            d = V(math.sin(a), math.cos(a), 0)
            o = Vector((c.x, c.y, u + tilt * math.cos(a)))
            h = self.tree(key).ray_cast(o + d * .6, -d, .62)
            out.append((h[0] - o).length if h[0] else .1)
        r = np.array(out)
        for _ in range(taut):
            r = np.maximum(r, (np.roll(r, 1) + np.roll(r, -1)) / 2)
        for _ in range(taut):
            r = (np.roll(r, 1) + r * 2 + np.roll(r, -1)) / 4
        return c, r

    def limb(self, kind, side, d, n=28, taut=2, key="all", reach=.10):
        """The same around an arm or a leg, d metres along it."""
        a, x = bent(kind, side, d)
        h1 = V(0, 1, 0); h1 = (h1 - x * h1.dot(x)).normalized(); h2 = x.cross(h1)
        out = []
        for k in range(n):
            q = math.tau * k / n
            v = h1 * math.cos(q) + h2 * math.sin(q)
            h = self.tree(key).ray_cast(a + v * reach, -v, reach)
            out.append((h[0] - a).length if h[0] else .03)
        r = np.array(out)
        for _ in range(taut):
            r = np.minimum(r, np.median(r) * 1.5)
            r = (np.roll(r, 1) + r * 2 + np.roll(r, -1)) / 4
        return a, x, h1, h2, r


def bent(kind, side, d):
    """Point and direction d metres along an arm or leg, following the joint."""
    a, b = (("arm", "fore") if kind == "arm" else ("thigh", "shin"))
    h, k, e = BONES[a + side][1], BONES[a + side][2], BONES[b + side][2]
    l = (k - h).length
    if d < l:
        return h.lerp(k, d / l), (k - h).normalized()
    return k + (e - k).normalized() * (d - l), (e - k).normalized()


def belt(m, tape, prof, col, n=64, w=None, tilt=0.0, taut=4, key="trunk", base=None):
    """A band around the trunk. prof: (height, lift) from bottom to top. base: what another belt returned, to lie on that one."""
    ids = []
    us = [u for u, _ in prof]
    if base is None:
        base = np.mean([tape.ring(u, n, taut=taut, key=key, tilt=tilt)[1] for u in np.linspace(min(us) + .008, max(us) - .008, 4)], 0)
    for u, lift in prof:
        ring = []
        for k in range(n):
            a = math.tau * k / n
            p = V(math.sin(a) * (base[k] + lift), math.cos(a) * (base[k] + lift) - .005, u + tilt * math.cos(a))
            ring.append(m.vert(p, w or trunk_w(p)))
        ids.append(ring)
    for i in range(len(ids) - 1):
        cc = col[i] if isinstance(col, list) else col
        for k in range(n):
            m.face((ids[i][k], ids[i][(k + 1) % n], ids[i + 1][(k + 1) % n], ids[i + 1][k]), cc)
    return base


def trunk_w(p):
    u = p[2]
    if u < .98:
        return {"hips": 1}
    if u < 1.08:
        t = smooth((u - .98) / .10); return {"hips": 1 - t, "spine": t}
    if u < 1.26:
        t = smooth((u - 1.12) / .14); return {"spine": 1 - t, "chest": t}
    return {"chest": 1}


def cuff(m, tape, kind, side, prof, col, n=28, tilt=0.0, key="all", tight=None):
    """A band around an arm or leg. prof: (distance, lift)."""
    ids = []
    for d, lift in prof:
        a, x, h1, h2, r = tape.limb(kind, side, d, n, key=key)
        ring = []
        for k in range(n):
            q = math.tau * k / n
            v = h1 * math.cos(q) + h2 * math.sin(q)
            p = a + v * (r[k] + lift) + x * tilt * math.cos(q)
            ring.append(m.vert(p, limb_w(kind, side, d + tilt * math.cos(q))))
        ids.append(ring)
    for i in range(len(ids) - 1):
        cc = col[i] if isinstance(col, list) else col
        for k in range(n):
            m.face((ids[i][k], ids[i][(k + 1) % n], ids[i + 1][(k + 1) % n], ids[i + 1][k]), cc)


def limb_w(kind, side, d):
    a, b, e = (("arm", "fore", "hand") if kind == "arm" else ("thigh", "shin", "foot"))
    la = (BONES[a + side][2] - BONES[a + side][1]).length; lb = (BONES[b + side][2] - BONES[b + side][1]).length
    k = smooth((d - la + .05) / .10); q = smooth((d - la - lb + .02) / .05)
    return {a + side: 1 - k, b + side: k * (1 - q), e + side: k * q}


# ---------- garment cuts ----------
NECKY = -.004  # the neck's centre line


def edge(u, vee, neck, high):
    """Half width of the front opening at height u; negative below the crossing."""
    return neck * 1.02 * (u - vee) / (high - vee)


def top(body, tape, sleeve=.40, ease=.010, wide=0.0, droop=0.0, hem=.98, waist=1.035, neck=.070, vee=1.27, grow=.085, voxel=.0112, bend=3.0, high=1.43, frames=38):
    """A jacket or tunic: sleeve = length along the arm, wide = extra sleeve radius at the cuff, vee = where the crossed neckline meets."""
    a = np.maximum(body.arm["L"], body.arm["R"]); lg = np.maximum(body.leg["L"], body.leg["R"])
    P = smooth_attr(body.P, [tuple(f) for f in body.F], 5)
    N = normals(P, [tuple(f) for f in body.F])
    Q = P + N * ease
    for i in np.nonzero(a > .05)[0]:
        s, t, r = arm_d(P[i])
        if t > 0:
            k = smooth(t / max(sleeve, .1)) * min(1, a[i] * 1.2)
            R = r.length + ease
            n = r.normalized() if r.length > 1e-6 else Vector((0, 0, 1))
            q = Vector(P[i]) - r + n * (max(R, .046 * k + R * (1 - k)) + wide * k)
            q.z -= droop * k * max(0, -n.z) ** .7
            Q[i] = Q[i] * 0 + np.array(q)
    keep = np.array([(body.W[f][:, IX["head"]] < .4).all() and (lg[f] < .985).all() and P[f, 2].min() > hem - .14 for f in body.F])
    F = body.F[keep]
    me = remesh(Q, F, voxel)
    c = Cloth(me)
    for s in "LR":
        o, d = AXIS["arm" + s]; q = 1 if s == "L" else -1
        side = lambda p, q=q: p.x * q > .16 and arm_d(p)[1] > .08
        c.cut(o + d * sleeve, d, side); c.cut(o + d * (sleeve - .016), d, side, remove=False)
    c.cut((0, 0, hem), (0, 0, -1), lambda p: abs(p.x) < .30 and arm_d(p)[1] < .10 or abs(p.x) < .16)
    c.cut((0, 0, 1.475), (0, 0, 1))
    c.drop(lambda p: p.z > 1.36 and math.hypot(p.x, p.y - NECKY) < neck)
    if vee:  # open the front between the two collar bands
        front = lambda p: p.y < .0 and abs(p.x) < .13 and p.z > vee - .03
        for q in (1, -1):
            c.cut((0, 0, vee), (q * (high - vee), 0, -neck * 1.02), front, remove=False)
        c.drop(lambda p: p.y < NECKY and p.z > vee and abs(p.x) < edge(p.z, vee, neck, high))
    c.tidy()
    P0, F0 = c.arrays()
    W = carry(P0, Q, [tuple(f) for f in F], body.W, F0, 5)
    pin = np.zeros(len(P0)); inn = P0.copy()
    NN = normals(P0, F0)
    for i, p in enumerate(P0):
        s, t, r = arm_d(p)
        if waist and W[i, [IX["armL"], IX["armR"], IX["foreL"], IX["foreR"]]].sum() < .3:
            k = math.exp(-((p[2] - waist) / .022) ** 2)
            pin[i] = max(pin[i], k)
        inn[i] = p - NN[i] * ease * .7 * pin[i]
        r = math.hypot(p[0], p[1] - NECKY)
        if p[2] > 1.36 and r < neck + .030:
            pin[i] = max(pin[i], smooth((neck + .030 - r) / .012))
        if vee and p[1] < NECKY:  # held along the collar
            e = min(abs(p[0] - q * edge(p[2], vee, neck, high)) for q in ((1, -1) if p[2] < vee else (1 if p[0] > 0 else -1,)))
            pin[i] = max(pin[i], smooth((.024 - e) / .010))
    D = drape(inn, F0, (body.P, body.F), pin, grow=grow, bend=bend, frames=frames)
    tape.add(D, F0, W)
    return D, F0, W, P0


def trousers(body, tape, ease=.014, wide=.03, to=.60, waist=1.0, grow=.075, voxel=.0125, bend=1.0, cuffd=.03):
    """Loose trousers gathered at the shin."""
    lg = np.maximum(body.leg["L"], body.leg["R"]); a = np.maximum(body.arm["L"], body.arm["R"])
    P = smooth_attr(body.P, [tuple(f) for f in body.F], 5); N = normals(P, [tuple(f) for f in body.F])
    Q = P + N * ease
    for i in np.nonzero(lg > .3)[0]:
        s = "L" if P[i][0] > 0 else "R"
        t = (HIP.z - P[i][2])
        k = math.sin(math.pi * min(1, max(0, t / (to + .02)))) ** .7
        o, x = bent("leg", s, max(0, t))
        r = Vector(P[i]) - o; r.z = 0
        r = r.normalized(); inner = max(0, -r.x * (1 if s == "L" else -1))
        Q[i] += np.array(r) * (wide * k * (1 - .9 * min(1, inner * 1.6)) - ease * .55 * inner)
    keep = np.array([(a[f] < .5).all() and P[f, 2].max() < waist + .10 and (body.W[f][:, [IX["footL"], IX["footR"]]] < .5).all() for f in body.F])
    F = body.F[keep]
    c = Cloth(remesh(Q, F, voxel))
    c.cut((0, 0, waist), (0, 0, 1)); c.cut((0, 0, HIP.z - to), (0, 0, -1)); c.tidy()
    P0, F0 = c.arrays()
    W = carry(P0, Q, [tuple(f) for f in F], body.W, F0, 6)
    pin = np.zeros(len(P0)); inn = P0.copy()
    for i, p in enumerate(P0):
        k = smooth((p[2] - waist + .05) / .03)
        t = HIP.z - p[2]
        e = smooth((t - to + cuffd) / .02)
        if e > 0:
            s = "L" if p[0] > 0 else "R"
            ax, x = bent("leg", s, t)
            r = Vector(p) - ax
            tgt = ax + r * .62
            h = body.tree.find_nearest(tgt)
            inn[i] = np.array(Vector(p).lerp(h[0] + h[1] * .007, e))
        pin[i] = max(k, e)
    D = drape(inn, F0, (body.P, body.F), pin, grow=grow, bend=bend, frames=36)
    # between the legs the cloth is pushed together from both sides: iron out the folds that this leaves
    k = np.array([smooth((.105 - abs(p[0])) / .05) * smooth((p[2] - .66) / .06) * smooth((.97 - p[2]) / .05) for p in D])[:, None]
    D = D * (1 - k) + smooth_attr(D, F0, 14) * k; W = W * (1 - k) + smooth_attr(W, F0, 10) * k
    tape.add(D, F0)
    return D, F0, W, P0


def skirt(body, tape, length=.40, waist=1.045, flare=.06, gaps=(), full=1.5, rows=None, cols=150, grow=.02, bend=.8, lift=.003, legs=1.0, mass=.3, follow=False):
    """Hanging panels pinned at the waist. gaps: (centre angle, half width) of openings; full: cloth width against waist width.
    follow: trousers are worn below, so the cloth lies on the thigh and moves with it instead of letting the knee through."""
    rows = rows or max(10, int(length / .013))
    under = tape.sets["trunk"]
    c0, r0 = tape.ring(waist, 128, taut=5)
    hipr = np.max([tape.ring(u, 128, taut=5)[1] for u in np.linspace(waist, max(.80, waist - length), 6)], 0)
    ang = [math.tau * k / cols for k in range(cols)]
    P, F, use = [], [], {}
    rnd = np.random.default_rng(5); ph = rnd.uniform(0, 6.28, 6)
    turn = lambda x: (x + math.pi) % math.tau - math.pi
    grid = np.arange(129) * math.tau / 128; ring0, ring1 = np.append(r0, r0[0]), np.append(hipr, hipr[0])
    # The columns next to an opening bend along its line, so the edge is one clean cut and not a staircase
    cuts = []
    for g, h in gaps:
        reach = min([.7] + [abs(turn(g - g2)) - h2 for g2, h2 in gaps if g2 != g])
        edge = {s: min(s * turn(a - g) for a in ang if s * turn(a - g) + (math.pi / cols if s > 0 else -math.pi / cols) * s >= h - 1e-9) for s in (1, -1)}
        cuts.append((g, h, reach, edge))

    def cut(a, t):
        o = 0
        for g, h, reach, edge in cuts:
            d = turn(a - g); s = 1 if d > 0 else -1; e = edge[s]; d = abs(d)
            if e - 1e-9 <= d < reach:
                o += s * (h * (.55 + .45 * t) - e) * (1 - (d - e) / (reach - e))
        return a + o
    for j in range(rows + 1):
        t = j / rows; u = waist - length * t
        for k, a in enumerate(ang):
            a = cut(a, t)
            r = lerp(float(np.interp(a % math.tau, grid, ring0)), float(np.interp(a % math.tau, grid, ring1)), smooth(t * 3)) + lift + flare * t
            r += (full - 1) * .020 * smooth((t - .06) * 3) * (math.sin(a * 11 + ph[0]) + .6 * math.sin(a * 17 + ph[1]) + .5 * math.sin(a * 5 + ph[2]))
            P.append((math.sin(a) * r, -(math.cos(a) * r - .005), u))
    P = np.array(P)
    for j in range(rows):
        for k in range(cols):
            a = (ang[k] + math.pi / cols)
            if any(abs(turn(a - g)) < h for g, h in gaps):
                continue
            F.append((j * cols + k, (j + 1) * cols + k, (j + 1) * cols + (k + 1) % cols, j * cols + (k + 1) % cols))
    used = sorted({i for f in F for i in f}); ren = {v: i for i, v in enumerate(used)}
    P = P[used]; F = [tuple(ren[i] for i in f) for f in F]
    pin = np.array([smooth((p[2] - waist + .062) / .012) for p in P])
    D = drape(P, F, (body.P, body.F), pin, grow=grow, bend=bend, frames=44, extra=[(q, f) for q, f in under[1:]], selfc=False, mass=mass, gap=.006)
    D = iron(D, F, tape.tree("trunk"), "skirt")
    if follow:  # keep a finger's width between the leg and the cloth
        t, off = tape.tree("trunk"), np.zeros((len(D), 3))
        for i, p in enumerate(D):
            h = t.find_nearest(Vector(p), .06); far = (Vector(p) - h[0]).dot(h[1]) if h[0] else 1
            if far < .015:
                off[i] = np.array(h[1]) * min(.022, .015 - far) * smooth((waist - .028 - p[2]) / .035)
        D = D + np.where(np.abs(off).sum(1)[:, None] > 0, .5 * off, 0) + .5 * smooth_attr(off, F, 6) * 1.6
    W = np.zeros((len(P), len(OURS)))
    for i, p in enumerate(P):
        t = (waist - p[2]) / max(length, .3)
        left = .5 + .5 * p[0] / max(1e-6, math.hypot(p[0], p[1]))
        k = legs * (smooth((waist - p[2] - .045) / .18) if follow else .85 * smooth((waist - p[2] - .02) / .36))
        l = smooth(left * 2.1 - .55 if follow else left * 1.5 - .25)
        W[i, IX["hips"]] = 1 - k; W[i, IX["thighL"]] = k * l; W[i, IX["thighR"]] = k * (1 - l)
        low = smooth((.52 - p[2]) / .3) * .45 * k
        for s, q in (("L", l), ("R", 1 - l)):
            W[i, IX["thigh" + s]] -= low * q; W[i, IX["shin" + s]] += low * q
    W = smooth_attr(W, F, 3)
    tape.add(D, F)
    return D, F, W, P


def collar(m, tape, D, F, vee=1.27, high=1.43, neck=.070, width=.036, end=1.04, col="T", under="C#e9e4d8", lift=.003, stand=.016):
    """The crossed collar, left side over right, with a thin under-collar."""
    t = tree_of(D, F)

    def path(q, end, inset=0.0):
        P_, N_ = [], []
        for i in range(15):  # from the nape around the side of the neck
            a = math.pi - q * math.pi * .74 * i / 14
            r = neck - .004 - inset * .4
            d = V(math.sin(a), math.cos(a), 0)
            x, y = d.x * r, d.y * r + NECKY
            h = [t.ray_cast(Vector((d.x * (neck + o), d.y * (neck + o) + NECKY, 1.6)), Vector((0, 0, -1)), .4)[0] for o in (.012, .020, .028)]
            z = [p.z for p in h if p]
            z = (max(z) if z else 1.43) + stand * (1 - smooth((i - 8) / 6)) - inset * .3
            P_.append(Vector((x, y, z))); N_.append((d + Vector((0, 0, .35))).normalized())
        for i in range(1, 25):
            u = lerp(high - .012, end, i / 24)
            x = q * edge(u, vee, neck, high) + q * (width * .30 - inset)
            h = t.ray_cast(Vector((x, -.5, u)), Vector((0, 1, 0)), .8)
            if h[0] and h[0].y < 0:  # through the open neckline the ray would find the inside of the back
                n = h[1] if h[1].y < 0 else -h[1]
                P_.append(h[0] + n * lift); N_.append(n)
        for _ in range(7):
            P_ = [P_[0]] + [(P_[i - 1] + P_[i] * 2 + P_[i + 1]) / 4 for i in range(1, len(P_) - 1)] + [P_[-1]]
            N_ = [N_[0]] + [((N_[i - 1] + N_[i] * 2 + N_[i + 1]) / 4).normalized() for i in range(1, len(N_) - 1)] + [N_[-1]]
        for i in range(1, len(P_) - 1):  # lie on top of the cloth, not in it
            side = (P_[i + 1] - P_[i - 1]).cross(N_[i]).normalized(); top_ = 0
            for k in (-.5, -.25, 0, .25, .5):
                h = t.ray_cast(P_[i] + side * width * k + N_[i] * .03, -N_[i], .05)
                if h[0]:
                    top_ = max(top_, .03 - h[3])
            P_[i] = P_[i] + N_[i] * (top_ + .001)
        for _ in range(2):
            P_ = [P_[0]] + [(P_[i - 1] + P_[i] * 2 + P_[i + 1]) / 4 for i in range(1, len(P_) - 1)] + [P_[-1]]
        return [(p, n, width, trunk_w(p) if p.z < 1.38 else {"chest": 1}) for p, n in zip(P_, N_)]
    for q, up in ((-1, 0), (1, .0045)):
        if under:
            m.strip([(p - n * .002, n, w * .9, ww) for p, n, w, ww in path(q, vee - .03, inset=.011)], width, "chest", under, thick=.003)
        m.strip([(p + n * up, n, w, ww) for p, n, w, ww in path(q, end)], width, "chest", col, thick=.0045)


def boots(m, tape, body, top=.30, col="L#1d1916", sole="L#0f0c0a", strap="L#3b2a1e", straps=(.085, .115, .20), ease=.0055):
    """Soft boots: the real foot and shin, smoothed until the toes close up."""
    P0 = body.P; N = normals(P0, [tuple(f) for f in body.F])
    for s, q in (("L", 1), ("R", -1)):
        lw = body.leg[s]
        keep = np.array([(lw[f] > .5).all() and P0[f, 2].max() < top + .06 for f in body.F])
        Q = P0 + N * ease
        c = Cloth(remesh(Q, body.F[keep], .0075, relax=9))
        c.cut((0, 0, top), (0, 0, 1)); c.cut((0, 0, .016), (0, 0, 1), remove=False); c.tidy()
        P, F = c.arrays()
        toe = -P[:, 1]
        for i, p in enumerate(P):
            if p[2] < .055:
                p[2] = max(p[2], 0) if p[2] > .010 else 0
                p[0] -= q * .0
        W = carry(P, body.P, [tuple(f) for f in body.F], body.W, F, 5)
        N2 = normals(P, F)
        rib = np.array([.0011 * math.sin(p[2] * 210 + 3 * math.sin(p[1] * 22)) * smooth((p[2] - .07) / .05) for p in P])
        P = P + N2 * rib[:, None]
        base = lay(m, P, F, W, P, lambda c: sole if c[2] < .016 else col)
        tape.add(P, F)
        S = P[P[:, 2] < .05]
        n, ring0, ring1, ring2 = 40, [], [], []
        ctr = S.mean(0)
        for k in range(n):  # sole welt
            a = math.tau * k / n; d = np.array([math.sin(a), math.cos(a)])
            pr = (S[:, :2] - ctr[:2]) @ d
            e = S[pr > pr.max() - .012][:, :2].mean(0)
            o = e + d * .0035
            ring0.append(m.vert((o[0], o[1], .0), "foot" + s)); ring1.append(m.vert((o[0], o[1], .013), "foot" + s)); ring2.append(m.vert((e[0] - d[0] * .006, e[1] - d[1] * .006, .0165), "foot" + s))
        for k in range(n):
            k2 = (k + 1) % n
            m.face((ring0[k], ring0[k2], ring1[k2], ring1[k]), sole); m.face((ring1[k], ring1[k2], ring2[k2], ring2[k]), sole)
        L = (KNEE - HIP).length + (ANKLE - KNEE).length
        for u in straps:
            if u < top:
                d = L - (u - ANKLE.z)
                cuff(m, tape, "leg", s, [(d, .001), (d + .001, .0055), (d + .013, .0055), (d + .014, .001)], strap, n=36, tilt=.004)
        d = L - (top - ANKLE.z)
        cuff(m, tape, "leg", s, [(d - .001, .000), (d - .001, .006), (d + .012, .006), (d + .013, .001)], strap, n=36)


def wraps(m, tape, kind, d0, d1, col, col2, step=.022, lift=.006, n=30):
    """Bandage wound around a limb: overlapping, slightly tilted turns."""
    for s in "LR":
        d, i = d0, 0
        while d < d1:
            cuff(m, tape, kind, s, [(d - .002, lift * .2), (d, lift + .0022), (d + step * .8, lift + .0010), (d + step * 1.25, lift * .3)], col if i % 2 else col2, n=n, tilt=(.006 if i % 2 else -.005) * (1 if s == "L" else -1))
            d += step; i += 1


def bracers(m, tape, d0=.335, d1=.492, col="L#4a3324", rim="M#8f8a80", lace="L#1d1512"):
    for s in "LR":
        N = 8
        cuff(m, tape, "arm", s, [(d0 - .001, .001), (d0, .008)] + [(lerp(d0, d1, i / N), .009 - .002 * i / N) for i in range(1, N)] + [(d1, .007), (d1 + .001, .001)], [rim] * 2 + [col] * (N - 2) + [rim] * 2, n=30)
        for i in range(4):
            d = lerp(d0 + .022, d1 - .022, i / 3)
            cuff(m, tape, "arm", s, [(d, .007), (d + .001, .0108), (d + .006, .0108), (d + .007, .007)], lace, n=30, tilt=.007 * (1 if i % 2 else -1))


def hakama(body, tape, waist=1.045, bottom=.13, width=.128, grow=.0, bend=1.4):
    """Wide pleated trousers: one tube per leg, hung from the waist."""
    P, F = [], []
    c0, r0 = tape.ring(waist, 128, taut=5)
    N, J = 84, 58
    for q in (1, -1):
        b = len(P)
        for j in range(J + 1):
            t = j / J; u = lerp(waist, bottom, t)
            for k in range(N):
                a = math.tau * k / N; sa, ca = math.sin(a), math.cos(a)
                # at the top the tube is the matching half of the waist, further down a wide oval
                g = math.asin(max(-1, min(1, ca)))
                th = math.pi / 2 - g if True else 0
                ang = (math.pi * .5 - math.asin(ca)) * 1.0  # 0 front .. pi back
                rr = r0[int(((ang if q > 0 else math.tau - ang) % math.tau) / math.tau * 128) % 128] + .004
                outer = sa * q > 0
                wx = math.sin(ang) * rr * (1 if outer else .04) * q; wy = math.cos(ang) * rr - .005
                ox = q * (.098 + .02 * t) + sa * width * (.86 + .14 * t); oy = ca * width * 1.14 - .012
                if ox * q < .006:
                    ox = q * .006
                k2 = smooth(t * 3.2)
                pl = 1 + .10 * smooth(t * 4 + .1) * math.sin(a * 12) * (.5 + .5 * abs(ca))
                x, y = lerp(wx, ox, k2), lerp(wy, oy, k2)
                cx = q * .10 * k2
                P.append(((x - cx) * pl + cx, -(y * pl), u))
        for j in range(J):
            for k in range(N):
                f = (b + j * N + k, b + (j + 1) * N + k, b + (j + 1) * N + (k + 1) % N, b + j * N + (k + 1) % N)
                F.append(f if q > 0 else f)
    P = np.array(P)
    pin = np.array([smooth((p[2] - waist + .062) / .012) for p in P])
    D = drape(P, F, (body.P, body.F), pin, grow=grow, bend=bend, frames=30, extra=[(a_, f_) for a_, f_ in tape.sets["trunk"][1:]], gap=.005, mass=.35)
    side = np.where(np.arange(len(D)) < len(D) // 2, 1.0, -1.0)  # each leg stays on its own side of the middle
    for n in (6, 2):
        k = np.array([smooth((.07 - abs(p[0])) / .04) for p in D])[:, None]; D = D * (1 - k) + smooth_attr(D, F, n) * k
        s = side * D[:, 0]; soft = .002 + .006 * np.logaddexp(0, (s - .002) / .006); D[:, 0] = side * np.where(D[:, 2] < 1.0, np.where(s > .06, s, soft), s)
    W = np.zeros((len(P), len(OURS)))
    for i, p in enumerate(P):
        s = "L" if i < len(P) // 2 else "R"
        k = smooth((1.0 - p[2]) / .20); l = smooth((.60 - p[2]) / .20)
        W[i, IX["hips"]] = 1 - k; W[i, IX["thigh" + s]] = k * (1 - l); W[i, IX["shin" + s]] = k * l
    tape.add(D, F)
    return D, F, W, P


def vest(body, tape, ease=.020, low=1.03, high=1.44, neck=.074, arm_r=.082, voxel=.0115, relax=10, open_front=0.0, D=None, quilt=0.0, room=0.0):
    """A stiff sleeveless layer over whatever is worn already. room: extra space around the armholes, where bare shoulders swell when the arms come forward."""
    P = smooth_attr(body.P, [tuple(f) for f in body.F], 8); N = normals(P, [tuple(f) for f in body.F])
    a = np.maximum(body.arm["L"], body.arm["R"]); lg = np.maximum(body.leg["L"], body.leg["R"])
    keep = np.array([(body.W[f][:, IX["head"]] < .4).all() and (lg[f] < .9).all() and P[f, 2].min() > .90 for f in body.F])
    Q = P + N * ease; F = body.F[keep]
    c = Cloth(remesh(Q, F, voxel, relax=relax))
    c.cut((0, 0, low), (0, 0, -1)); c.cut((0, 0, 1.475), (0, 0, 1))
    c.drop(lambda p: p.z > 1.33 and math.hypot(p.x, p.y - NECKY) < neck)
    c.drop(lambda p: abs(p.x) > .165 and p.z > 1.2 or (Vector((abs(p.x), p.y, p.z)) - AXIS["armL"][0]).length < arm_r)
    if open_front:
        c.drop(lambda p: p.y < 0 and abs(p.x) < open_front)
    c.tidy()
    P0, F0 = c.arrays()
    W = carry(P0, Q, [tuple(f) for f in F], body.W, F0, 2 if room else 6)
    # clear the layer underneath
    t = tape.tree("trunk"); NN = normals(P0, F0); push = np.zeros(len(P0))
    for i, p in enumerate(P0):
        h = t.ray_cast(Vector(p) + Vector(NN[i]) * .05, -Vector(NN[i]), .08)
        if h[0]:
            push[i] = max(0, .05 - h[3] + .003)
    push = smooth_attr(np.minimum(push, .03), F0, 3)
    P1 = P0 + NN * push[:, None]
    if room:
        o = AXIS["armL"][0]
        P1 = P1 + NN * np.array([room * smooth((.175 - math.dist((abs(p[0]), p[1], p[2]), o)) / .06) for p in P0])[:, None]
    if quilt:
        P1 = P1 + NN * np.array([quilt * (abs(math.sin((p[2] - low) * math.pi / .042)) ** .5 - .6) for p in P0])[:, None]
    tape.add(P1, F0, W)
    return P1, F0, W, P0
