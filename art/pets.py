"""The pets: one blended body each, a small skeleton, and a fur length for every vertex.
blender -b --factory-startup -P art/pets.py -- <out dir> [names]

Each file holds a "body" (fur grows on it), "hard" parts such as eyes and claws, and for birds "wings" and "folded".
The header lists the bones as [name, parent, x, y, z]."""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np
from mathutils import Vector, noise
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
from pack import write
from rig import Mesh, V, bake, lerp, paint, smooth
from tailor import remesh
from trim import charm, gourd, rope, shield, stud, tassel, tube


def N(p, k, seed=0):
    return noise.noise(Vector((p[0] * k + seed * 7.1, p[1] * k, p[2] * k)))


def mixc(a, b, t):
    t = max(0., min(1., t))
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def C(h):
    return paint(h)[0]


class Beast:
    def __init__(self, name, voxel=.008, tris=5200, lite=2200):
        self.name, self.voxel, self.tris, self.lite = name, voxel, tris, lite
        self.vol, self.hard, self.wings, self.folded = Mesh(), Mesh(), Mesh(), Mesh()
        self.bones, self.reach, self.side = {}, {}, {}
        self.eyes = []
        self.colour = lambda p, n: (C("#888888"), "V")
        self.fur = lambda p, n: 0.
        self.comb = lambda p: 0.  # 1: the hair here runs away from the root of the tails
        self.root = None
        self.bump = None

    def bone(self, name, parent, a, b, r):
        self.bones[name] = (parent, V(*a), V(*b)); self.reach[name] = r
        self.side[name] = 1 if name.endswith("L") else -1 if name.endswith("R") else 0

    def pair(self, name, parent, a, b, r):
        for q, s in ((1, "L"), (-1, "R")):
            p = parent + s if parent + s in self.bones else parent
            self.bone(name + s, p, (a[0] * q, a[1], a[2]), (b[0] * q, b[1], b[2]), r)

    def tube(self, rings, n=16, hint=None):
        """rings: ((s, f, u), side radius, other radius)"""
        self.vol.loft([(V(*c), a, b, "x") for c, a, b in rings], "#888888", n=n, hint=hint or V(1, 0, 0))

    def tubes(self, rings, **k):
        for q in (1, -1):
            self.tube([((c[0] * q, c[1], c[2]), a, b) for c, a, b in rings], **k)

    def blob(self, c, r):
        for q in ((1, -1) if c[0] else (1,)):
            self.vol.ball(V(c[0] * q, c[1], c[2]), r, "x", "#888888", n=12, m=8)

    def eye(self, c, r, look, iris, pupil="E#060504", rim="E#0b0908", big=.55, squash=1.0, sunk=None, lid=None, frown=.45, cover=62):
        """An eyeball whose pole looks outward: pupil, iris, dark rim. It hangs on its own bone so it can blink.
        sunk moves it onto the finished skin and leaves that part of its radius below it."""
        for q, s in ((1, "L"), (-1, "R")):
            p, d = V(c[0] * q, c[1], c[2]), V(look[0] * q, look[1], look[2]).normalized()
            b, first = "eye" + s, len(self.hard.v)
            self.bone(b, "head", (c[0] * q, c[1], c[2]), (c[0] * q, c[1] + .01, c[2]), .001)
            x = d.cross(Vector((0, 0, 1))).normalized(); y = x.cross(d)
            rows = [[self.hard.vert(p + d * r, b)]]
            m, n = 9, 14
            for j in range(1, m):
                th = math.pi * .62 * j / (m - 1)
                rows.append([self.hard.vert(p + (d * math.cos(th) + (x * math.cos(a) * (squash if j < 4 else 1) + y * math.sin(a)) * math.sin(th)) * r, b) for a in (math.tau * k / n for k in range(n))])
            deep = tuple(v * .45 for v in C(iris)) + ("E",)
            for j in range(m - 1):
                u = (j + .5) / (m - 1)
                col = pupil if u < big * .55 else (tuple(C(iris)) + ("E",) if u < big * 1.1 else deep if u < big * 1.35 else rim)
                for k in range(n):
                    k2 = (k + 1) % n
                    if j == 0:
                        self.hard.face((rows[0][0], rows[1][k], rows[1][k2]), col)
                    else:
                        self.hard.face((rows[j][k], rows[j + 1][k], rows[j + 1][k2], rows[j][k2]), col)
            if lid:  # an upper lid that gives the animal its expression: a cap on the eyeball, lower towards the nose
                nose = x if x.x * q < 0 else -x; up = (y if y.z > 0 else -y); ax = (up + nose * frown + d * .18).normalized(); e1 = ax.cross(d).normalized(); e2 = ax.cross(e1); rows = [[self.hard.vert(p + ax * r * 1.10, "head")]]
                for j in range(1, 6):
                    th = math.radians(cover) * j / 5; R = r * (1.12 if j < 5 else 1.02)
                    rows.append([self.hard.vert(p + (ax * math.cos(th) + (e1 * math.cos(a) + e2 * math.sin(a)) * math.sin(th)) * R, "head") for a in (math.tau * k / 16 for k in range(16))])
                for j in range(5):
                    tone = lid if j < 4 else "X#0d0a09"
                    for k in range(16):
                        k2 = (k + 1) % 16
                        self.hard.face((rows[0][0], rows[1][k], rows[1][k2]) if j == 0 else (rows[j][k], rows[j + 1][k], rows[j + 1][k2], rows[j][k2]), tone)
            self.eyes.append([p, r, d, sunk, first, len(self.hard.v), b])

    def shadow(self, p, c):  # dark skin around the eyes
        for e, r, *_ in self.eyes:
            g = (Vector(p) - e).length / r
            if g < 1.5:
                c = mixc((.012, .010, .009), c, smooth((g - .95) / .5))
        return c

    def refine(self, P, no, W, T, out, lite):
        """Splits the skin where two colours meet, so that painted marks have clean edges."""
        P, no, W, out, T = [np.array(p) for p in P], [np.array(x) for x in no], list(W), list(out), list(T); least = (.011 if lite else .0034) * SIZE[self.name]
        tone = [np.sqrt(np.clip(o[0], 0, 1)) for o in out]
        for _ in range(1 if lite else 4):
            new, mid = [], {}
            def cut(a, b):
                k = (min(a, b), max(a, b))
                if k in mid:
                    return mid[k]
                if np.abs(tone[a] - tone[b]).max() < .10 or np.linalg.norm(P[a] - P[b]) < least:
                    mid[k] = None; return None
                p, n = (P[a] + P[b]) / 2, no[a] + no[b]; n = n / max(1e-6, np.linalg.norm(n)); c, slot = self.colour((p[0], -p[1], p[2]), (n[0], -n[1], n[2])); c = self.shadow(p, c)
                P.append(p); no.append(n); W.append((W[a] + W[b]) / 2); out.append((c, slot, *((out[a][j] + out[b][j]) / 2 for j in (2, 3, 4)))); tone.append(np.sqrt(np.clip(c, 0, 1))); mid[k] = len(P) - 1; return mid[k]
            for a, b, c in T:
                x, y, z = cut(a, b), cut(b, c), cut(c, a); m = (x is not None) + (y is not None) + (z is not None)
                if m == 0:
                    new.append((a, b, c)); continue
                while m == 1 and x is None or m == 2 and z is not None:  # turn it until the cut edges come first
                    a, b, c, x, y, z = b, c, a, y, z, x
                new += [(a, x, c), (x, b, c)] if m == 1 else [(x, b, y), (a, x, y), (a, y, c)] if m == 2 else [(a, x, z), (x, b, y), (z, y, c), (x, y, z)]
            T = new
        return np.array(P), np.array(no), np.array(W), T, out

    # ---- skinning ----
    def weights(self, P, skip=()):
        names = [b for b in self.bones if not b.startswith("eye") and b not in skip]
        W = np.zeros((len(P), len(names)))
        for j, b in enumerate(names):
            _, a, t = self.bones[b]
            a, t = np.array(a), np.array(t); d = t - a; L = max(1e-9, d @ d)
            u = np.clip(((P - a) @ d) / L, 0, 1)
            dist = np.linalg.norm(P - a - u[:, None] * d, axis=1) / self.reach[b]
            w = 1 / (.02 + dist ** 5)
            if self.side[b]:
                w = w * np.clip(P[:, 0] * self.side[b] / .018 + .5, 0, 1)
            W[:, j] = w
        return names, W / np.maximum(W.sum(1, keepdims=True), 1e-9)

    def finish(self, lite=False):
        me = remesh([tuple(v) for v in self.vol.v], self.vol.f, self.voxel, relax=4)
        me.calc_loop_triangles(); skin = BVHTree.FromPolygons([tuple(v.co) for v in me.vertices], [tuple(t.vertices) for t in me.loop_triangles])
        for e in self.eyes:
            p, r, d, sunk, a, z, b = e
            if sunk is None:
                continue
            at = skin.ray_cast(p + d * r * 12, -d)[0]
            to = at - d * r * sunk; e[0] = to
            for i in range(a, z):
                self.hard.v[i] = self.hard.v[i] + (to - p)
            q, o, t = self.bones[b]; self.bones[b] = (q, o + to - p, t + to - p)
        first = len(self.hard.v); self.kk = SIZE[self.name]; GEAR[self.name](Kit(self, skin, lite), self); worn = KDTree(max(1, len(self.hard.v) - first))
        for i in range(first, len(self.hard.v)):
            worn.insert(self.hard.v[i], i)
        worn.balance()
        if self.bump:
            for v in me.vertices:
                v.co += v.normal * self.bump(v.co, v.normal)
            me.update()
        o = bpy.data.objects.new("b", me); bpy.context.scene.collection.objects.link(o)
        n = sum(len(p.vertices) - 2 for p in me.polygons)
        d = o.modifiers.new("d", "DECIMATE"); d.ratio = min(1, (self.lite if lite else self.tris) / n); d.use_symmetry, d.symmetry_axis = True, "X"
        me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        me.calc_loop_triangles()
        P = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", P); P = P.reshape(-1, 3)
        no = np.empty(len(P) * 3); me.vertices.foreach_get("normal", no); no = no.reshape(-1, 3); flat = np.linalg.norm(no, axis=1) < .5; no[flat] = (0, 0, 1)  # a point in a folded face has no direction of its own
        T = [tuple(t.vertices) for t in me.loop_triangles]
        names, W = self.weights(P)
        A = [set() for _ in P]
        for t in T:
            for i in range(3):
                A[t[i]].update((t[i - 1], t[i - 2]))
        for _ in range(3):  # soft joints
            W = np.array([W[i] * .5 + W[list(A[i])].mean(0) * .5 if A[i] else W[i] for i in range(len(P))])
        tree, rnd, dirs = BVHTree.FromPolygons([tuple(p) for p in P], T), random.Random(3), []
        while len(dirs) < 26:
            v = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1)))
            if .1 < v.length < 1:
                dirs.append(v.normalized())
        out, order = [], list(self.bones)
        ix = [order.index(b) for b in names]
        size = max(P.max(0) - P.min(0))
        for i, p in enumerate(P):
            q, nn = (p[0], -p[1], p[2]), (no[i][0], -no[i][1], no[i][2])
            c, slot = self.colour(q, nn)
            hit = tot = 0
            for v in dirs:
                k = v.dot(Vector(no[i]))
                if k > .08:
                    h = tree.ray_cast(Vector(p) + Vector(no[i]) * .003, v, size * .3); tot += k
                    if h[0]:
                        hit += k * (1 - .6 * h[3] / (size * .3))
            bare = 1.
            c = self.shadow(p, c)
            for e, r, _, sunk, *_ in self.eyes:  # no fur in front of the eye
                g = (Vector(p) - e).length / r
                if sunk is not None:
                    bare = min(bare, smooth((g - 1.25) / 1.5))
            if len(self.hard.v) > first:  # hair lies flat under what they wear
                bare = min(bare, .10 + .90 * smooth((worn.find(Vector(p))[2] - .016 * self.kk) / (.045 * self.kk)))
            out.append((c, slot, lerp(.42, 1, 1 - hit / max(tot, 1e-6)), max(0., min(1., self.fur(q, nn) * bare)), self.comb(q)))
        P, no, W, T, out = self.refine(P, no, W, T, out, lite)
        uv = [(o[3], o[4]) for o in out]; out = [(i, {"S": 1, "V": 17, "K": 11, "X": 13, "E": 8, "F": 14, "C": 0}[o[1]], np.array(o[0]) * o[2]) for i, o in enumerate(out)]
        wt = [sorted(((float(w), ix[j]) for j, w in enumerate(r) if w > .004), reverse=True)[:4] for r in W]
        parts = [dict(name="body", co=P, no=no, wt=wt, out=out, idx=[i for t in T for i in t], uv=np.array(uv))]
        for nm, m in (("hard", self.hard), ("wings", self.wings), ("folded", self.folded)):
            if not m.v:
                continue
            b = bake(m, nm, skinned=False, ao=False)
            b["wt"] = [sorted(((x, order.index(k)) for k, x in w.items()), reverse=True)[:4] for w in m.w]
            parts.append(b)
        up = lambda v: [round(v.x, 4), round(v.z, 4), round(-v.y, 4)]
        return parts, {**({"root": up(self.root)} if self.root else {}), "bones": [[b, p, *up(a)] for b, (p, a, t) in self.bones.items()]}


def stroke(x, y, L):
    """How far a point is from a brush stroke; less than 0 is inside. L: (x, y, half its width) from end to end."""
    best = 9.
    for (ax, ay, aw), (bx, by, bw) in zip(L, L[1:]):
        dx, dy = bx - ax, by - ay; u = max(0., min(1., ((x - ax) * dx + (y - ay) * dy) / max(1e-9, dx * dx + dy * dy))); best = min(best, math.hypot(x - ax - dx * u, y - ay - dy * u) - lerp(aw, bw, u))
    return best


def curl(pts, w, n=14):
    """A smooth brush stroke through a few points, thick in the middle and thin at its ends."""
    P = [Vector((*p, 0)) for p in pts]; out = []
    for i in range(n + 1):
        t = i / n * (len(P) - 1); j = min(len(P) - 2, int(t)); u = t - j; a, b, d, e = (P[max(0, min(len(P) - 1, j + k))] for k in (-1, 0, 1, 2)); q = (b * 2 + (d - a) * u + (a * 2 - b * 5 + d * 4 - e) * u * u + (b * 3 - a - d * 3 + e) * u ** 3) * .5; out.append((q.x, q.y, w * (math.sin(math.pi * min(1, .12 + .88 * i / n)) ** .7 + .03)))
    return out


def tri(x):
    return abs((x % 1) * 2 - 1)


# ---------- four legs and fur ----------
def quad(name, k=1., body=1., legs=1., girth=1., head=1., muzzle=1., snout=1., ears=(.045, .375, .685, .062, .365, .80, .034), tail=None, neck=1., **kw):
    """A fox-sized animal, bent into shape. k scales everything at the end."""
    b = Beast(name, voxel=.0085 * k, **kw)
    dl = .37 * (legs - 1)  # how much taller it stands
    X = lambda s, f, u: (s * k, f * k, u * k)
    B = lambda s, f, u: X(s, f * body, u + dl)  # torso
    hx, hu = (.20 * body + .16 * neck), .42 + dl + .20 * neck  # back of the head
    H = lambda s, f, u: X(s * head, hx + (f - .36) * head, hu + (u - .62) * head)
    G = lambda s, f, u: X(s, f, u * legs)
    r = lambda a, c=None, m=1.: (a * k * m, (c or a) * k * m)
    b.H, b.B, b.G, b.X = H, B, G, X
    b.tube([(B(0, -.33, .41), *r(.035, .040, girth)), (B(0, -.28, .405), *r(.074, .084, girth)), (B(0, -.18, .40), *r(.086, .098, girth)), (B(0, -.04, .39), *r(.082, .094, girth)),
            (B(0, .10, .375), *r(.094, .118, girth)), (B(0, .20, .38), *r(.096, .128, girth)), (B(0, .27, .405), *r(.074, .100, girth)), (B(0, .32, .43), *r(.03, .045, girth))], hint=V(1, 0, 0))
    n0, n1 = B(0, .20, .425), H(0, .385, .605)
    mid = tuple((x + y) / 2 for x, y in zip(n0, n1))
    b.tube([(n0, *r(.078, .092, girth)), ((mid[0], mid[1] - .01 * k, mid[2] + .008 * k), *r(.066, .074, girth)), (n1, *r(.058 * head, .060 * head))])
    M = lambda f: .45 + (f - .45) * muzzle if f > .45 else f
    b.tube([(H(0, .335, .625), *r(.030, .030, head)), (H(0, .365, .632), *r(.066, .062, head)), (H(0, .405, .632), *r(.071, .064, head)), (H(0, .45, .620), *r(.056, .052, head)),
            (H(0, M(.49), .603), *r(.036 * snout, .034 * snout, head)), (H(0, M(.54), .596), *r(.026 * snout, .024 * snout, head)), (H(0, M(.585), .594), *r(.020 * snout, .019 * snout, head)), (H(0, M(.602), .594), *r(.011 * snout, .011 * snout, head))])
    b.blob(H(.040, .40, .605), [.036 * k * head] * 3)
    s, f, u, s1, f1, u1, w = ears
    for q in (1, -1):
        a, t = Vector(H(s * q, f, u)), Vector(H(s1 * q, f1, u1))
        b.vol.loft([(V(*a.lerp(t, x)), w * k * head * (1 - x) ** .75 * (1 + .35 * math.sin(math.pi * x)) + .002, w * k * head * .42 * (1 - x) ** .6 + .004 * k, "x") for x in (0, .2, .4, .6, .8, .97)], "#888888", n=10, hint=V(1, 0, 0))
    b.tubes([(B(.060, .19, .38), *r(.048, .070, girth)), (X(.074, .185 * body, .30 * legs), *r(.038, .050)), (X(.076, .165 * body, .225 * legs), *r(.028, .032)), (X(.073, .19 * body, .12 * legs), *r(.0195, .021)), (X(.072, .197 * body, .055 * legs), *r(.021, .021)),
             (X(.072, .205 * body, .028), *r(.026, .024)), (X(.072, .205 * body + .038, .020), *r(.026, .017)), (X(.072, .205 * body + .055, .016), *r(.017, .010))])
    b.tubes([(B(.052, -.235, .40), *r(.060, .085, girth)), (X(.078, -.215 * body, .32 * legs), *r(.050, .070)), (X(.085, -.195 * body, .235 * legs), *r(.036, .044)), (X(.081, -.25 * body, .17 * legs), *r(.023, .026)), (X(.078, -.295 * body, .115 * legs), *r(.0185, .021)),
             (X(.076, -.285 * body, .055 * legs), *r(.0195, .020)), (X(.076, -.275 * body, .028), *r(.025, .023)), (X(.076, -.275 * body + .040, .020), *r(.026, .017)), (X(.076, -.275 * body + .058, .016), *r(.017, .010))])
    tail = tail or [((0, -.33, .42), .026), ((0, -.42, .44), .045), ((0, -.52, .43), .062), ((0, -.61, .40), .066), ((0, -.69, .38), .050), ((0, -.755, .38), .012)]
    tp = [B(0, tail[0][0][1], tail[0][0][2])] + [X(p[0], tail[0][0][1] * body + p[1] - tail[0][0][1], p[2] + dl) for p, _ in tail[1:]]
    b.tube([(p, *r(q)) for p, (_, q) in zip(tp, tail)])
    # bones
    b.bone("hips", None, B(0, -.20, .40), B(0, -.30, .40), .115 * k * girth); b.bone("spine", "hips", B(0, -.20, .40), B(0, .02, .395), .105 * k * girth); b.bone("chest", "spine", B(0, .02, .395), B(0, .24, .40), .125 * k * girth)
    b.bone("neck", "chest", B(0, .22, .44), n1, .075 * k); b.bone("head", "neck", n1, H(0, M(.56), .60), .070 * k * head)
    b.bone("jaw", "head", H(0, .42, .592), H(0, M(.585), .578), .016 * k * head)
    for q, sd in ((1, "L"), (-1, "R")):
        b.bone("ear" + sd, "head", H(s * q, f, u + .008), H(s1 * q, f1, u1), .030 * k * head)
    b.pair("armA", "chest", B(.060, .19, .37), X(.076, .165 * body, .225 * legs), .050 * k); b.pair("armB", "armA", X(.076, .165 * body, .225 * legs), X(.072, .197 * body, .055 * legs), .030 * k); b.pair("armC", "armB", X(.072, .197 * body, .050 * legs), X(.072, .25 * body, .015), .030 * k)
    b.pair("legA", "hips", B(.060, -.235, .39), X(.085, -.195 * body, .235 * legs), .062 * k); b.pair("legB", "legA", X(.085, -.195 * body, .235 * legs), X(.078, -.295 * body, .115 * legs), .034 * k); b.pair("legC", "legB", X(.078, -.295 * body, .115 * legs), X(.076, -.275 * body, .035), .028 * k); b.pair("legD", "legC", X(.076, -.275 * body, .030), X(.076, -.23 * body, .015), .030 * k)
    for i in range(5):
        b.bone("tail%d" % (i + 1), "tail%d" % i if i else "hips", tp[i], tp[i + 1], (.03 + tail[i][1]) * k)
    # nose, claws
    b.hard.ball(V(*H(0, M(.607), .600)), (.0135 * k * snout * head, .010 * k * head, .0105 * k * head), "head", "X#0c0a0a", n=10, m=7)
    for q, sd in ((1, "L"), (-1, "R")):
        for (x, y), bn in (((.072, .205 * body + .052), "armC"), ((.076, -.275 * body + .055), "legD")):
            for j in (-1.5, -.5, .5, 1.5):
                c = X(x * q + j * .0095, y + .004 - abs(j) * .004, .012)
                b.hard.spike(V(*c), V(c[0], c[1] + .016 * k, .003 * k), .0036 * k, bn + sd, "X#1a1614", thick=.8, n=5, segs=3)
    return b


def fox():
    """Nine painted tails open like a fan behind it."""
    k, legs, body, neck, hs = 1.16, .80, .86, .72, 1.52
    b = quad("fox", k, body=body, legs=legs, girth=.92, head=hs, muzzle=.52, snout=.80, neck=neck, ears=(.046, .372, .672, .078, .338, .800, .040), tris=15000, lite=5200,
             tail=[((0, -.33, .42), .040), ((0, -.35, .43), .040), ((0, -.37, .44), .036), ((0, -.385, .45), .030), ((0, -.395, .455), .022), ((0, -.405, .46), .010)])
    H, B = b.H, b.B; dl = .37 * (legs - 1); hx, hu = .20 * body + .16 * neck, .42 + dl + .20 * neck
    for q in (1, -1):  # cheeks that end in points, and a ruff on the chest
        for a, t, w in (((.052, .395, .600), (.100, .335, .560), .026), ((.050, .390, .582), (.080, .340, .520), .024)):
            b.vol.spike(V(*H(a[0] * q, a[1], a[2])), V(*H(t[0] * q, t[1], t[2])), w * k * hs * .8, "x", "#888888", n=10)
        b.vol.spike(V(*B(.035 * q, .24, .42)), V(*B(.050 * q, .345, .315)), .042 * k, "x", "#888888", n=10)
    b.vol.spike(V(*B(0, .26, .44)), V(*B(0, .385, .300)), .046 * k, "x", "#888888", n=10)
    fan = Fan(b, B(0, -.315, .425), 9, 1.72, .66 * k, .080 * k)
    white, shade, ink, sky, red = C("#f6f7fa"), C("#c3d0e4"), C("#1d2f86"), C("#54c8f4"), C("#d62a1c")
    hook = [curl([(-.62, -1.75), (.02, -1.45), (.42, -.70), (.22, .10), (-.22, .12), (-.30, -.28)], .150), curl([(-.66, -1.05), (-.52, -.10), (.02, .62)], .105), curl([(.62, -1.05), (.66, -.30), (.40, .46)], .070)]
    flank = [curl([(-.300, .280), (-.215, .305), (-.190, .365), (-.235, .400), (-.272, .378), (-.255, .350)], .0125), curl([(-.315, .335), (-.315, .395), (-.262, .438)], .0085), curl([(.100, .285), (.165, .300), (.190, .350), (.160, .390), (.125, .378)], .0115), curl([(.215, .305), (.232, .360), (.205, .420)], .0075)]
    face = [curl([(.084, .618), (.066, .600), (.046, .598)], .0056), curl([(.082, .598), (.066, .583), (.050, .583)], .0048)]

    def places(p):
        q = [v / k for v in p]
        return q, (abs(q[0]) / hs, (q[1] - hx) / hs + .36, (q[2] - hu) / hs + .62), q[2] - dl

    def tail(p):
        return fan.at(p) if p[1] < -.26 * k and p[2] > .30 * k else (9, 0, 0, 0)

    def colour(p, n):
        q, h, up = places(p); e, i, t, x = tail(p); front = (n[1] > -.2)
        if e < 1.7 and t > .10:
            c = mixc(shade, white, smooth(t / .4)); edge = .755 + .085 * tri(x * 1.5 + .5) + .05 * tri(x * 3.1 + .2)
            if t > edge:
                return mixc(ink, sky, smooth((t - .87) / .13) * .9), "V"
            xx, yy = x * fan.shape(t), (t - .52) * .66 / .080
            if any(stroke(xx, yy, L) < 0 for L in hook):
                return red, "V"
            return c, "V"
        c = mixc(white, shade, .25 + .5 * N(p, 7) + .4 * smooth(-n[2] - .2))
        if h[1] > .28 and h[2] > .50:
            if h[2] > .700 and n[1] > .30 and h[0] > .030:
                c = red if h[2] < .765 else ink
            elif h[2] > .755 + .02 * tri(q[0] * 30):
                c = ink
            elif abs(h[0]) < .010 * max(0, 1 - abs(h[2] - .668) / .026) and front:
                c = red
            elif any(stroke(h[0], h[2], L) < 0 for L in face) and h[1] < .47:
                c = red
            elif stroke(h[0], h[2], [(.030, .672, .004), (.050, .690, .0065), (.066, .692, .002)]) < 0 and n[1] > .1:
                c = ink
            return c, "V"
        if q[2] < .115 + .050 * tri(q[1] * 11 + q[0] * 17):
            return mixc(ink, sky, smooth((.030 - q[2]) / .03) * .6), "V"
        if abs(n[0]) > .35 and abs(q[0]) > .045 and any(stroke(q[1] / body, up, L) < 0 for L in flank):
            return red, "V"
        return c, "V"

    def fur(p, n):
        q, h, up = places(p); e, i, t, x = tail(p)
        if e < 1.7 and t > .10:
            return .20 + .34 * smooth((t - .70) / .25) + .16 * smooth((abs(x) - .6) / .4)
        l = .24 + .40 * smooth((q[1] - .12) / .1) * smooth((.56 - up) / .06) * smooth((up - .30) / .06)
        if h[1] > .33 and h[2] > .54:
            l = .10 + .34 * smooth((h[0] - .050) / .03) * smooth((.625 - h[2]) / .04)
        if h[1] > .45 and h[2] > .54:
            l = .05
        return .10 if q[2] < .15 and q[1] > -.40 else l
    b.colour, b.fur = colour, fur
    b.comb = lambda p: smooth((tail(p)[2] - .08) / .15)
    return b


def cat():
    """A cat made of ash and embers, with two tails."""
    k, body, legs, neck, hs = .98, .80, .84, .84, 1.58
    b = quad("cat", k, body=body, legs=legs, girth=.96, head=hs, muzzle=.24, snout=.98, neck=neck, ears=(.046, .378, .676, .078, .372, .782, .040), tris=11000, lite=4200,
             tail=[((0, -.33, .42), .034), ((0, -.35, .43), .034), ((0, -.37, .44), .030), ((0, -.385, .45), .024), ((0, -.395, .455), .018), ((0, -.405, .46), .008)])
    H, B = b.H, b.B; dl = .37 * (legs - 1); hx, hu = .20 * body + .16 * neck, .42 + dl + .20 * neck
    b.blob(H(.017, .492, .594), [.024 * k, .020 * k, .019 * k]); b.blob(H(0, .484, .578), [.022 * k, .022 * k, .014 * k])
    for q in (1, -1):
        b.vol.spike(V(*H(.052 * q, .390, .600)), V(*H(.104 * q, .345, .565)), .028 * k, "x", "#888888", n=10); b.vol.spike(V(*H(.048 * q, .388, .585)), V(*H(.080 * q, .345, .525)), .024 * k, "x", "#888888", n=10)
    fan = Fan(b, B(0, -.315, .425), 2, .50, .60 * k, .040 * k, back=.20, thick=.9)
    ash, dark, ember, hot, pale = C("#34363f"), C("#121318"), C("#f0601a"), C("#ffc04a"), C("#d8d4cc")
    bars = [curl([(-.27, .47), (-.20, .40), (-.205, .33)], .0110), curl([(-.19, .48), (-.125, .41), (-.13, .34)], .0105), curl([(-.11, .47), (-.05, .41), (-.055, .345)], .0095), curl([(-.03, .47), (.03, .41), (.02, .34)], .0100), curl([(.06, .47), (.115, .41), (.10, .34)], .0095), curl([(.15, .43), (.185, .36), (.165, .29)], .0090)]
    face = [curl([(.094, .612), (.070, .598), (.050, .600)], .0052), curl([(.088, .590), (.068, .580), (.052, .584)], .0046), curl([(.010, .700), (.014, .676), (.008, .652)], .0040), curl([(.024, .704), (.032, .684), (.028, .666)], .0042)]

    def places(p):
        q = [v / k for v in p]
        return q, (abs(q[0]) / hs, (q[1] - hx) / hs + .36, (q[2] - hu) / hs + .62), q[2] - dl

    def tail(p):
        return fan.at(p) if p[1] < -.26 * k and p[2] > .30 * k else (9, 0, 0, 0)

    def colour(p, n):
        q, h, up = places(p); e, i, t, x = tail(p); c = mixc(ash, dark, .35 + .6 * N(q, 8) + .3 * smooth(-n[2]))
        if e < 1.9 and t > .10:
            if t > .80 + .05 * tri(x * 1.5 + .5):
                return mixc(ember, hot, smooth((t - .88) / .10)), "V"
            return (ember if tri(t * 5.2) > .80 and t > .2 else c), "V"
        if h[1] > .28 and h[2] > .50:
            if h[2] > .690 and n[1] > .35 and h[0] > .03:
                return C("#a8482a"), "V"
            if math.dist((h[0], h[1], h[2]), (0, .490, .586)) < .026 or h[2] < .572 and h[1] > .42:
                return pale, "V"
            return (ember if h[1] < .470 and any(stroke(h[0], h[2], L) < 0 for L in face) else c), "V"
        if q[2] < .060 + .022 * tri(q[1] * 13):
            return pale, "V"
        if abs(q[0]) > .035 and any(stroke(q[1] / body, up, L) < 0 for L in bars):
            return ember, "V"
        if q[2] < .24 and tri(q[2] * 17) > .84:
            return ember, "V"
        return c, "V"

    def fur(p, n):
        q, h, up = places(p); e, i, t, x = tail(p)
        if e < 1.9 and t > .10:
            return .20 + .40 * smooth((t - .74) / .2)
        if h[1] > .33 and h[2] > .54:
            return .08 + .24 * smooth((h[0] - .055) / .03) if h[1] < .44 else .05
        return .09 if q[2] < .13 and q[1] > -.33 else .18 + .20 * smooth((q[1] - .15) / .1) * smooth((.40 - up) / .06)
    b.colour, b.fur = colour, fur
    b.comb = lambda p: smooth((tail(p)[2] - .08) / .15)
    for q in (1, -1):  # whiskers
        for j in range(3):
            a = V(*H(.026 * q, .498, .598 - j * .007)); b.hard.spike(a, a + V(q * .085 * k, .004, (.012 - j * .013) * k), .0010, "head", "W#e8e8ea", bend=V(0, .012, .004), n=4, segs=4)
    return b


def wolf():
    k = 1.55
    b = quad("wolf", k, body=.90, legs=.90, girth=1.20, head=1.36, muzzle=.74, snout=1.16, neck=.86, ears=(.044, .370, .678, .064, .350, .782, .033), tris=14000, lite=5000,
             tail=[((0, -.33, .42), .028), ((0, -.40, .40), .042), ((0, -.46, .345), .052), ((0, -.505, .28), .052), ((0, -.53, .215), .036), ((0, -.54, .165), .010)])
    H = b.H
    legs, body, neck, hs = .90, .90, .86, 1.36
    for q in (1, -1):  # a mane that stands off the neck and the cheeks
        for a, t, w in (((.054, .385, .605), (.112, .330, .565), .030), ((.050, .380, .585), (.090, .325, .520), .030), ((.040, .350, .660), (.085, .270, .670), .030)):
            b.vol.spike(V(*H(a[0] * q, a[1], a[2])), V(*H(t[0] * q, t[1], t[2])), w * k * hs * .8, "x", "#888888", n=10)
        for f, u, l in ((.20, .47, .10), (.13, .49, .10), (.24, .40, .09)):
            b.vol.spike(V(*b.B(.045 * q, f, u)), V(*b.B(.120 * q, f - l, u + .045)), .046 * k, "x", "#888888", n=10)
    for f, u in ((.24, .53), (.17, .52), (.10, .50)):
        b.vol.spike(V(*b.B(0, f, u - .03)), V(*b.B(0, f - .12, u + .055)), .050 * k, "x", "#888888", n=10)
    bolt = [[(-.30, .475, .010), (-.235, .405, .012), (-.255, .400, .010), (-.175, .315, .002)], [(-.335, .420, .007), (-.295, .365, .009), (-.310, .360, .008), (-.250, .285, .001)], [(.080, .465, .009), (.145, .395, .011), (.122, .388, .009), (.190, .300, .001)]]
    dl = .37 * (legs - 1); hx, hu = .20 * body + .16 * neck, .42 + dl + .20 * neck

    def rest(p):  # the same spot on a wolf of plain proportions
        q = [v / k for v in p]; h = (q[0] / hs, (q[1] - hx) / hs + .342, (q[2] - hu) / hs + .600)
        return h if h[1] > .29 and h[2] > .50 else (q[0], q[1] / body if q[1] > -.33 * body else q[1] - .33 * (body - 1), q[2] / legs if q[2] < .3 else q[2] - dl)
    grey, dark, pale, light = C("#3f4d72"), C("#151b30"), C("#e4e8f0"), C("#8fd8ff")

    def colour(p, n):
        q = rest(p)
        saddle = smooth((n[2] + .15) * 1.2) * (1 if q[2] < .60 else .5)
        c = mixc(grey, dark, saddle * (.65 + .5 * N(q, 8)))
        c = mixc(c, pale, smooth((-n[2] - .05) * 1.5) * .9)
        if q[1] > .29 and q[2] > .50:
            c = pale if abs(q[0]) > .030 + .012 * tri(q[2] * 40) and q[2] < .615 or q[1] > .40 and q[2] < .592 else mixc(c, dark, .4)
            if q[2] > .700 and n[1] > .35:
                c = C("#5f7396")
            if stroke(abs(q[0]), q[2], [(.012, .664, .002), (.034, .682, .009), (.056, .690, .002)]) < 0 and n[1] > -.1:
                c = light
            if abs(q[0]) < .0085 * max(0, 1 - abs(q[2] - .690) / .040) and n[1] > -.1:
                c = light
            if q[0] > 0 and stroke(q[0], q[2], [(.028, .688, .002), (.044, .640, .0045), (.056, .586, .001)]) < 0 and n[1] > 0:
                c = C("#b87a78")
            return c, "V"
        if abs(q[0]) > .045 and any(stroke(q[1], q[2], L) < 0 for L in bolt):
            return light, "V"
        if q[2] < .075 + .03 * tri(q[1] * 12) or q[1] < -.47 and q[2] < .235 + .03 * tri(q[0] * 30):
            return pale, "V"
        return mixc(c, C("#6b7ba4"), .10 + .3 * N(q, 26)), "V"

    def fur(p, n):
        q = rest(p)
        l = .34 + .62 * smooth((q[1] - .10) / .12) * smooth((q[2] - .28) / .08) + .30 * smooth((-q[1] - .36) / .06)
        if q[1] > .34 and q[2] > .52:
            l = .15 + .42 * smooth((abs(q[0]) - .042) / .03) * smooth((.66 - q[2]) / .05) * smooth((.44 - q[1]) / .05)
        if q[1] > .46:
            l = .05
        return .10 if q[2] < .20 and q[1] > -.36 else l
    b.colour, b.fur = colour, fur
    return b


def membrane(b, pts, side, col, bone):
    """A bat wing: finger bones with skin hanging between them. pts: fingers as lists of points, first point shared."""
    m = b.hard
    for f in pts:
        m.loft([(V(p[0] * side, p[1], p[2]), max(.0025, .010 * (1 - .75 * i / len(f))), max(.0025, .010 * (1 - .75 * i / len(f))), bone(i, side)) for i, p in enumerate(f)], "V#4b1a16", n=6)
    for f, g in zip(pts, pts[1:]):
        n = max(len(f), len(g)); R = lambda h, i: Vector(h[min(i, len(h) - 1)])
        for i in range(n - 1):
            for j in range(4):
                q = []
                for (ii, jj) in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
                    t = jj / 4; p = R(f, ii).lerp(R(g, ii), t); sag = math.sin(math.pi * t) * ii / n
                    d = (R(f, 0) - p); p = p + d * sag * .22; p.z -= .015 * sag
                    q.append(m.vert(V(p.x * side, p.y, p.z), bone(ii, side)))
                m.face(q if side > 0 else q[::-1], col(i / n, j))


def dragon():
    k = .92
    b = quad("dragon", k, body=.94, legs=.86, girth=.98, head=1.36, muzzle=.74, snout=1.36, neck=1.05, ears=(.040, .345, .665, .060, .27, .720, .014), tris=12000, lite=3400,
             tail=[((0, -.33, .41), .052), ((0, -.46, .36), .038), ((0, -.59, .31), .029), ((0, -.72, .29), .021), ((0, -.85, .33), .013), ((0, -.94, .40), .005)])
    H, B, X = b.H, b.B, b.X
    b.blob(H(.034, .452, .652), [.018 * k, .024 * k, .014 * k])  # brow ridge
    red, deep, gold = C("#c42a18"), C("#260b10"), C("#f2b84a")

    def colour(p, n):
        q = [v / k for v in p]
        c = mixc(red, deep, smooth((n[2] + .1) * 1.1) * .8 + .35 * N(q, 14))
        belly = smooth((-n[2] - .25) * 2.2) + smooth((n[1] - .45) * 2.5) * smooth((.62 - q[2]) / .06) * (q[1] > .15)
        if belly > .5:
            return (gold if tri(q[1] * 24 + q[2] * 24) > .16 else C("#9a4a1c")), "V"
        side = (q[1] * .8 + q[2] * .55) * 13 + .5 * N(q, 5)
        if tri(side) > .60 + .40 * smooth((.36 - q[2]) / .16) and q[2] > .16 and n[2] > -.3 and not (q[1] > .33 and q[2] > .60):
            return deep, "V"
        if q[2] < .075 + .025 * tri(q[1] * 14):
            return deep, "V"
        return mixc(red, C("#ff6a2a"), .25 + .6 * N(q, 12)), "V"
    b.colour = colour
    b.bump = lambda p, n: .0022 * k * abs(N(p, 85)) - .001 * k
    # horns, back spikes, tail blade
    for q in (1, -1):
        b.hard.spike(V(*H(.036 * q, .365, .685)), V(*H(.062 * q, .235, .765)), .0155 * k, "head", "X#d8c7a4", bend=V(q * .014, 0, .024), thick=1, n=8, segs=7)
        b.hard.spike(V(*H(.060 * q, .385, .625)), V(*H(.100 * q, .30, .640)), .0085 * k, "head", "X#c8b48e", thick=1, n=6, segs=4)
        for j in range(3):
            b.hard.spike(V(*H((.017 - j * .001) * q, .545 - j * .022, .585)), V(*H((.019 - j * .001) * q, .547 - j * .022, .567)), .0034 * k, "head", "W#f3ead6", thick=1, n=5, segs=2)
        b.hard.ball(V(*H(.012 * q, .565, .607)), (.0035 * k, .005 * k, .0035 * k), "head", "X#160807", n=7, m=5)
    spine = [(B(0, f, .40 + h), bn) for f, h, bn in ((.26, .135, "neck"), (.18, .120, "chest"), (.10, .112, "chest"), (.02, .100, "spine"), (-.06, .090, "spine"), (-.14, .090, "spine"), (-.22, .086, "hips"), (-.29, .066, "hips"))]
    for i in range(1, 5):
        (_, a, t) = b.bones["tail%d" % i]; c = a.lerp(t, .4); spine.append(((0, -c.y, c.z + (.050 - .008 * i) * k), "tail%d" % i))
    for i, (p, bn) in enumerate(spine):
        z = (.050 - .0022 * abs(i - 3)) * k; a = V(*p) - V(0, 0, .012)
        b.hard.spike(a, a + V(0, -.034 * k, z), .016 * k, bn, "X#e2b065", bend=V(0, .010, 0), thick=.35, n=6, segs=4, hint=V(0, 1, 0))
    (_, a, t) = b.bones["tail5"]
    b.hard.loft([(a.lerp(t, x), w * k, .005 * k, "tail5") for x, w in ((.5, .004), (.75, .030), (1.0, .036), (1.35, .001))], "X#e2b065", n=8, hint=V(1, 0, 0))
    # wings, half open
    sh = B(.055, .13, .475)
    b.pair("wingA", "chest", sh, (.17 * k, .06 * k, sh[2] + .15 * k), .03 * k); b.pair("wingB", "wingA", (.17 * k, .06 * k, sh[2] + .15 * k), (.40 * k, -.10 * k, sh[2] + .20 * k), .03 * k)
    e, w = Vector((.17 * k, .06 * k, sh[2] + .15 * k)), Vector((.30 * k, .10 * k, sh[2] + .245 * k)); s0 = Vector(sh)
    F = [[s0, s0.lerp(e, .5), e, e.lerp(w, .5), w, w + Vector((.13, -.10, .02)) * k, w + Vector((.25, -.26, -.05)) * k],
         [s0, s0.lerp(e, .5), e, e.lerp(w, .5), w, w + Vector((.07, -.18, -.04)) * k, w + Vector((.12, -.36, -.15)) * k],
         [s0, s0.lerp(e, .5), e, e.lerp(w, .5), w + Vector((-.01, -.02, -.01)) * k, w + Vector((-.02, -.20, -.10)) * k, w + Vector((-.04, -.36, -.22)) * k],
         [s0, s0 + Vector((.01, -.04, .0)) * k, s0 + Vector((.02, -.09, .0)) * k, s0 + Vector((.03, -.15, -.01)) * k, s0 + Vector((.03, -.19, -.02)) * k, s0 + Vector((.03, -.23, -.03)) * k, s0 + Vector((.03, -.27, -.04)) * k]]
    for q in (1, -1):
        sd = "L" if q > 0 else "R"
        membrane(b, F, q, lambda i, j: mixc(C("#c0572a"), C("#4a1712"), i * .9 + .1 * (j % 2)) + ("V",), lambda i, side: {"wingA" + sd: 1.} if i < 2 else {"wingA" + sd: .5, "wingB" + sd: .5} if i == 2 else {"wingB" + sd: 1.})
    for q, sd in ((1, "L"), (-1, "R")):
        b.reach["ear" + sd] = .010 * k
    return b


# ---------- toad and turtle ----------
def low(name, k, **kw):
    b = Beast(name, voxel=.0075 * k, **kw)
    b.X = lambda s, f, u: (s * k, f * k, u * k)
    return b


def toad():
    k = 1.45
    b = low("toad", k, tris=6000, lite=2400); X = b.X; r = lambda a, c=None: (a * k, (c or a) * k)
    b.tube([(X(0, -.175, .075), *r(.035, .028)), (X(0, -.13, .095), *r(.095, .070)), (X(0, -.05, .125), *r(.135, .100)), (X(0, .03, .150), *r(.140, .108)), (X(0, .10, .172), *r(.122, .088)), (X(0, .155, .180), *r(.098, .060)), (X(0, .195, .176), *r(.060, .036)), (X(0, .212, .172), *r(.022, .014))])
    b.blob(X(.068, .098, .232), [.034 * k] * 3)
    b.blob(X(0, .115, .125), [.085 * k, .070 * k, .050 * k])  # throat
    b.blob(X(.098, .035, .205), [.022 * k, .045 * k, .018 * k])  # glands
    b.tubes([(X(.090, -.075, .105), *r(.050, .050)), (X(.150, -.030, .115), *r(.048, .044)), (X(.200, .035, .095), *r(.030, .030))])
    b.tubes([(X(.200, .035, .095), *r(.030, .030)), (X(.195, -.035, .055), *r(.026, .024)), (X(.180, -.085, .028), *r(.020, .018))])
    b.tubes([(X(.090, .085, .125), *r(.036, .036)), (X(.140, .080, .080), *r(.028, .028)), (X(.135, .120, .030), *r(.019, .019))])
    for (x, f), (dx, df) in (((.180, -.085), (.32, .95)), ((.135, .120), (.25, .95))):
        for j in (-1, 0, 1):
            a = math.atan2(dx, df) + j * .48; L = .080 if f < 0 else .045
            b.tubes([(X(x, f, .020), *r(.016, .013)), (X(x + math.sin(a) * L * .6, f + math.cos(a) * L * .6, .012), *r(.010, .008)), (X(x + math.sin(a) * L, f + math.cos(a) * L, .011), *r(.012, .008))], n=8)
    b.bone("hips", None, X(0, -.08, .10), X(0, -.15, .09), .13 * k); b.bone("chest", "hips", X(0, -.06, .115), X(0, .06, .15), .15 * k); b.bone("head", "chest", X(0, .075, .175), X(0, .20, .180), .10 * k); b.bone("jaw", "head", X(0, .08, .135), X(0, .16, .135), .055 * k)
    b.pair("legA", "hips", X(.080, -.075, .105), X(.200, .035, .095), .045 * k); b.pair("legB", "legA", X(.200, .035, .095), X(.180, -.085, .028), .028 * k); b.pair("legC", "legB", X(.180, -.085, .025), X(.205, .0, .012), .030 * k)
    b.pair("armA", "chest", X(.090, .085, .125), X(.140, .080, .080), .034 * k); b.pair("armB", "armA", X(.140, .080, .080), X(.135, .120, .030), .026 * k); b.pair("armC", "armB", X(.135, .120, .025), X(.150, .165, .012), .028 * k)
    jade, dark, pale, paint_ = C("#2f8a62"), C("#123b30"), C("#e6dcae"), C("#c4221a")
    bars = [curl([(.020, .150), (.052, .120), (.050, .080)], .0085), curl([(.006, .110), (.030, .080), (.026, .035)], .0085), curl([(.070, .165), (.096, .140), (.112, .100)], .0080), curl([(.045, .195), (.070, .182), (.090, .160)], .0060)]
    warts = [Vector((random.Random(i).uniform(-.13, .13), random.Random(i + 99).uniform(-.15, .10), 0)) for i in range(46)]

    def wart(q):
        return max((smooth(1 - math.hypot(q[0] - w.x, q[1] - w.y) / (.010 + .006 * (i % 3))) for i, w in enumerate(warts)), default=0) if q[2] > .11 else 0

    def colour(p, n):
        q = [v / k for v in p]
        c = mixc(jade, dark, smooth((N(q, 9) - .02) * 3) * .55 + .35 * smooth(-n[2]))
        c = mixc(c, C("#7fc48a"), wart(q) * .6)
        if n[2] < -.30 and q[2] < .19 and abs(q[0]) < .115 or q[1] > .13 and q[2] < .150 and abs(q[0]) < .10:
            return pale if math.sin(q[2] * 260 + q[1] * 60) > -.93 else mixc(pale, C("#8f8a55"), .7), "V"
        x = abs(q[0]); limb = max(abs(q[0]) - .125, 0)
        if q[2] > .165 and any(stroke(x, q[1], L) < 0 for L in bars):
            return paint_, "V"
        if limb and q[2] > .035 and not (q[1] > .02 and q[2] > .125) and tri((q[1] * 1.0 + q[2] * .6) * 17 + .25) > .74 + .25 * smooth((.135 - x) / .02) and n[2] > -.4:  # rings around the arms and legs
            return paint_, "V"
        return c, "V"
    b.colour, b.bump = colour, lambda p, n: (.0055 * k * wart((p[0] / k, -p[1] / k, p[2] / k)) + .0022 * k * N(p, 42)) * smooth(n[2] * 2 + .6)
    b.hard.tint = {}
    pts = []
    for i in range(17):  # the line of the mouth
        a = lerp(-1.25, 1.25, i / 16); pts.append((V(*X(math.sin(a) * .100, .098 + math.cos(a) * .112, .163 - .010 * math.cos(a * 1.6))), V(math.sin(a), math.cos(a), 0)))
    b.hard.strip(pts, .0045 * k, "head", "X#1c160c", thick=.0012)
    return b


def hare():
    """A hare that stands on its hind legs and carries a blade as long as itself."""
    k = 1.22
    b = low("hare", k, tris=11000, lite=4200); X = b.X; r = lambda a, c=None: (a * k, (c or a) * k); b.G = X
    b.tube([(X(0, -.115, .235), *r(.050, .050)), (X(0, -.085, .265), *r(.092, .092)), (X(0, -.045, .325), *r(.098, .098)), (X(0, -.005, .395), *r(.090, .092)), (X(0, .030, .465), *r(.092, .086)), (X(0, .050, .520), *r(.070, .062)), (X(0, .062, .560), *r(.046, .044)), (X(0, .085, .600), *r(.050, .048))])
    b.tube([(X(0, .015, .640), *r(.030, .034)), (X(0, .045, .650), *r(.074, .070)), (X(0, .090, .655), *r(.084, .078)), (X(0, .130, .645), *r(.072, .066)), (X(0, .165, .630), *r(.052, .045)), (X(0, .195, .620), *r(.036, .030)), (X(0, .212, .618), *r(.018, .016))])
    b.blob(X(.024, .180, .606), [.028 * k, .026 * k, .022 * k])  # cheeks and whisker pads
    for q in (1, -1):
        for a, t, w in (((.060, .080, .630), (.118, .030, .575), .030), ((.055, .080, .610), (.090, .035, .535), .026)):
            b.vol.spike(V(*X(a[0] * q, a[1], a[2])), V(*X(t[0] * q, t[1], t[2])), w * k, "x", "#888888", n=10)
        E = [((.030, .055, .705), .022), ((.044, .030, .770), .032), ((.066, -.010, .860), .040), ((.092, -.075, .945), .034), ((.110, -.135, 1.000), .018), ((.116, -.160, 1.018), .005)] if q > 0 else [((.030, .055, .705), .022), ((.042, .035, .775), .032), ((.056, .010, .870), .040), ((.070, -.035, .970), .035), ((.078, -.075, 1.045), .018), ((.080, -.095, 1.070), .005)]
        b.tube([(X(p[0] * q, p[1], p[2]), w * k, w * .46 * k) for p, w in E], n=12)
        if q > 0:
            b.bone("earL", "head", X(*E[0][0]), X(*E[2][0]), .035 * k); b.bone("earBL", "earL", X(*E[2][0]), X(*E[5][0]), .035 * k)
        else:
            b.bone("earR", "head", X(-E[0][0][0], *E[0][0][1:]), X(-E[2][0][0], *E[2][0][1:]), .035 * k); b.bone("earBR", "earR", X(-E[2][0][0], *E[2][0][1:]), X(-E[5][0][0], *E[5][0][1:]), .035 * k)
    b.tubes([(X(.060, -.075, .285), *r(.066, .078)), (X(.092, -.030, .245), *r(.066, .076)), (X(.112, .035, .200), *r(.050, .052)), (X(.118, .070, .165), *r(.034, .034)), (X(.112, .020, .115), *r(.030, .032)), (X(.106, -.055, .065), *r(.024, .026)), (X(.106, -.075, .035), *r(.026, .024)),
             (X(.108, -.030, .024), *r(.030, .019)), (X(.112, .050, .022), *r(.034, .019)), (X(.114, .110, .020), *r(.032, .017)), (X(.114, .138, .017), *r(.018, .010))])
    b.tubes([(X(.060, .035, .500), *r(.046, .044)), (X(.105, .020, .475), *r(.038, .038)), (X(.140, .000, .420), *r(.031, .031)), (X(.158, .010, .380), *r(.026, .026)), (X(.158, .060, .372), *r(.024, .024)), (X(.152, .105, .378), *r(.024, .024)), (X(.147, .132, .382), *r(.030, .030)), (X(.143, .160, .384), *r(.014, .014))])
    b.blob(X(0, -.165, .255), [.055 * k, .050 * k, .052 * k])
    b.bone("hips", None, X(0, -.070, .275), X(0, -.045, .325), .105 * k); b.bone("spine", "hips", X(0, -.045, .325), X(0, .005, .410), .100 * k); b.bone("chest", "spine", X(0, .005, .410), X(0, .050, .520), .100 * k); b.bone("neck", "chest", X(0, .050, .530), X(0, .070, .590), .050 * k); b.bone("head", "neck", X(0, .070, .605), X(0, .180, .640), .085 * k); b.bone("jaw", "head", X(0, .120, .600), X(0, .185, .590), .012 * k)
    b.pair("armA", "chest", X(.075, .030, .490), X(.155, .000, .390), .038 * k); b.pair("armB", "armA", X(.155, .000, .385), X(.146, .130, .380), .028 * k); b.pair("legA", "hips", X(.075, -.055, .265), X(.118, .070, .170), .062 * k); b.pair("legB", "legA", X(.118, .070, .165), X(.106, -.070, .045), .032 * k); b.pair("legC", "legB", X(.106, -.065, .030), X(.114, .120, .020), .030 * k)
    b.bone("tail1", "hips", X(0, -.130, .260), X(0, -.200, .260), .045 * k)
    snow, grey, ink, rose = C("#f4f1ea"), C("#b4bcc6"), C("#2a3350"), C("#d98f8c")
    face = [curl([(.034, .700), (.052, .655), (.060, .612)], .0050), curl([(.086, .628), (.066, .615), (.052, .620)], .0055)]

    def colour(p, n):
        q = [v / k for v in p]; x = abs(q[0]); c = mixc(snow, grey, .15 + .5 * N(q, 8) + .45 * smooth(-n[2] - .1))
        if q[2] > .72 and q[1] < .07 or q[2] > .80:
            top = q[2] - (0 if q[0] < 0 else -.055)
            if top > .950 + .020 * tri(q[0] * 38):
                return ink, "V"
            return (mixc(rose, C("#a8504e"), smooth((q[2] - .75) / .2)) if n[1] > .42 and q[2] > .735 else c), "V"
        if q[2] > .56 and q[1] > .02:
            if stroke(x, q[2], face[1]) < 0 and q[1] < .15:
                return ink, "V"
            if q[0] > 0 and stroke(q[0], q[2], face[0]) < 0 and n[1] > 0:  # an old cut over the left eye
                return C("#c86a5c"), "V"
            if x < .012 * max(0, 1 - abs(q[2] - .705) / .024) and n[1] > -.2:
                return ink, "V"
        if q[2] < .040 + .018 * tri(q[1] * 14) and q[1] > -.02:
            return mixc(c, grey, .8), "V"
        return c, "V"

    def fur(p, n):
        q = [v / k for v in p]
        if q[2] > .575 and q[1] > .02:
            return .10 + .34 * smooth((abs(q[0]) - .070) / .03) * smooth((.65 - q[2]) / .04) if q[1] < .13 else .05
        if q[2] > .70:
            return .10
        return .75 if q[1] < -.13 and q[2] < .33 else .12 if q[2] < .20 or abs(q[0]) > .12 else .26
    b.colour, b.fur = colour, fur
    b.hard.ball(V(*X(0, .222, .628)), (.0120 * k, .0085 * k, .0085 * k), "head", "X#3a1c1f", n=10, m=7)
    for q in (1, -1):  # two long teeth, whiskers, claws
        b.hard.loft([(V(*X(.0065 * q, .206, .600)), .0062 * k, .0030 * k, "head"), (V(*X(.0060 * q, .203, .574)), .0052 * k, .0024 * k, "head")], "W#fbf6ea", n=6)
        for j in range(3):
            a = V(*X(.030 * q, .195, .612 - j * .008)); b.hard.spike(a, a + V(q * .090, .004, .012 - j * .013) * k, .0010, "head", "W#e8e8ea", bend=V(0, .012, .004), n=4, segs=4)
        for j in (-1, 0, 1):
            a = V(*X(.114 * q + j * .016, .142, .014)); b.hard.spike(a, a + V(0, .022, -.004) * k, .0055 * k, "legC" + ("L" if q > 0 else "R"), "X#2a2422", thick=.8, n=6, segs=3)
    return b


def lion():
    """A temple lion with a tail for each of the five elements, and the sign of each painted on it."""
    k, legs, body, neck, hs = 1.34, .80, .84, .78, 1.62
    b = quad("lion", k, body=body, legs=legs, girth=1.10, head=hs, muzzle=.52, snout=1.55, neck=neck, ears=(.056, .372, .660, .108, .345, .640, .036), tris=15000, lite=5200,
             tail=[((0, -.33, .42), .044), ((0, -.35, .43), .042), ((0, -.37, .44), .038), ((0, -.385, .45), .030), ((0, -.395, .455), .022), ((0, -.405, .46), .010)])
    H, B = b.H, b.B; dl = .37 * (legs - 1); hx, hu = .20 * body + .16 * neck, .42 + dl + .20 * neck; rnd = random.Random(4); curls = []
    for ring, (f, u, rad, m) in enumerate(((.385, .640, .080, 11), (.350, .618, .098, 13), (.305, .590, .104, 14))):  # the mane: rows of curls around the face and the neck
        for i in range(m):
            a = math.tau * (i + .5 * (ring % 2)) / m; x, z = math.sin(a) * rad, math.cos(a) * rad * 1.02
            if ring == 0 and abs(a - math.pi) < .9:
                continue
            p = H(x, f + .012 * rnd.random(), u + z - .012); curls.append(Vector(p)); b.vol.ball(V(*p), [.030 * k * hs * .80] * 3, "x", "#888888", n=12, m=8)
    for q in (1, -1):  # curls at the elbows and the heels
        for p, w in ((b.X(.092 * q, .125 * body, .240 * legs), .030), (b.X(.100 * q, -.265 * body, .205 * legs), .032), (b.X(.094 * q, .110 * body, .285 * legs), .030)):
            curls.append(Vector(p)); b.vol.ball(V(*p), [w * k] * 3, "x", "#888888", n=12, m=8)
    b.blob(H(.030, .478, .588), [.030 * k * hs * .8, .026 * k * hs * .8, .022 * k * hs * .8]); b.blob(H(.036, .440, .664), [.028 * k * hs * .7, .022 * k * hs * .7, .014 * k * hs * .7])
    fan = Fan(b, B(0, -.310, .425), 5, 1.12, .74 * k, .112 * k, thick=.50)
    signs = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ink", "signs.npy")); order = (0, 2, 1, 4, 3)  # fire, thunder, wind, water, earth, seen from the left
    tones = [(C("#ffb13a"), C("#e2401a"), C("#7c0f0c")), (C("#d8c4ff"), C("#7d4be0"), C("#35136e")), (C("#c9f5c0"), C("#33a862"), C("#0c4a30")), (C("#bfeeff"), C("#2f8fe0"), C("#123a86")), (C("#ffe9a8"), C("#d99a22"), C("#6a4310"))]; place = {0: 0, 2: 1, 1: 2, 3: 4, 4: 3}
    ivory, warm, mane, gold = C("#f6efe0"), C("#d9c7a6"), C("#27365e"), C("#e0a83a")
    cloud = [curl([(-.300, .320), (-.225, .335), (-.205, .385), (-.255, .400), (-.262, .368)], .011), curl([(-.30, .350), (-.325, .400), (-.27, .440)], .008)]

    def places(p):
        q = [v / k for v in p]
        return q, (abs(q[0]) / hs, (q[1] - hx) / hs + .36, (q[2] - hu) / hs + .62), q[2] - dl

    def tail(p):
        return fan.at(p) if p[1] < -.24 * k and p[2] > .30 * k else (9, 0, 0, 0)

    def colour(p, n):
        q, h, up = places(p); e, i, t, x = tail(p)
        if e < 1.7 and t > .10:
            a, m, d = tones[i]; edge = .780 + .075 * tri(x * 1.4 + .5) + .05 * tri(x * 3.3 + .1)
            c = mixc(ivory, a, smooth((t - .10) / .16)); c = mixc(c, m, smooth((t - .24) / .22))
            if t > edge:
                return d, "V"
            yy, xx = .5 - (t - .595) / .30, .5 + x * .62 * (1 if n[1] < 0 else -1) * -1
            if 0 <= yy < 1 and 0 <= xx < 1 and signs[order[i]][int(yy * 96)][int(xx * 96)] > 96:
                return (.010, .008, .012), "V"
            if abs(t - (.335 + .03 * math.sin(x * 4))) < .012:
                return ivory, "V"
            return c, "V"
        near = min(((Vector(p) - v).length, j) for j, v in enumerate(curls)); w = .030 * k * hs * .80
        if near[0] < w * 1.22 and (h[1] < .445 or h[2] < .50):  # a spiral on every curl, seen from outside
            v = Vector(p) - curls[near[1]]; o = curls[near[1]] - Vector(H(0, .33, .60)); o = (o if up > .42 else Vector((curls[near[1]].x, 0, 0))).normalized(); e1 = o.cross(Vector((0, 0, 1)) if abs(o.z) < .9 else Vector((0, 1, 0))).normalized(); e2 = o.cross(e1); a = math.atan2(v.dot(e2), v.dot(e1)); rr = math.hypot(v.dot(e2), v.dot(e1)) / w
            return (gold if rr < .95 and abs(rr - .20 - .62 * ((a / math.tau) % 1)) < .085 else mixc(mane, C("#141d38"), .3 + .7 * smooth(rr - .3))), "V"
        c = mixc(ivory, warm, .15 + .5 * N(q, 7) + .5 * smooth(-n[2] - .1))
        if h[1] > .34 and h[2] > .50:
            if h[2] > .670 - .10 * smooth((h[0] - .05) / .03) and h[0] > .060:
                return mane, "V"
            if stroke(h[0], h[2], [(.014, .668, .003), (.036, .686, .010), (.062, .684, .002)]) < 0 and n[1] > -.2:
                return gold, "V"
            if stroke(h[0], h[2], [(.076, .632, .002), (.062, .606, .008), (.046, .604, .002)]) < 0 and h[1] < .47:
                return C("#c22a1e"), "V"
            if h[0] < .011 * max(0, 1 - abs(h[2] - .690) / .032) and n[1] > 0:
                return C("#c22a1e"), "V"
            if h[1] > .465 and h[2] < .582 and h[0] < .05:  # the dark lip
                return C("#3a2a30"), "V"
            if h[1] > .47 and h[2] > .585 and tri(h[0] * 60 + .5) > .86 and h[0] > .012 and h[2] < .600:
                return C("#8a7a66"), "V"
        if q[2] < .060 + .030 * tri(q[1] * 12):
            return mane, "V"
        if abs(n[0]) > .35 and abs(q[0]) > .05 and any(stroke(q[1] / body, up, L) < 0 for L in cloud):
            return mane, "V"
        return c, "V"

    def fur(p, n):
        q, h, up = places(p); e, i, t, x = tail(p)
        if e < 1.7 and t > .10:
            return .09 + .46 * smooth((t - .76) / .20) + .22 * smooth((abs(x) - .7) / .3)
        if h[1] > .40 and h[2] > .53:
            return .06
        return .09 if q[2] < .14 else .20
    b.colour, b.fur = colour, fur
    b.comb = lambda p: smooth((tail(p)[2] - .08) / .15)
    M = lambda f: .45 + (f - .45) * .52
    for q in (1, -1):  # tusks
        b.hard.spike(V(*H(.030 * q, M(.560), .572)), V(*H(.034 * q, M(.580), .606)), .0085 * k, "jaw", "W#fbf3de", bend=V(0, .008, 0), thick=1, n=7, segs=5)
        b.hard.spike(V(*H(.018 * q, M(.590), .584)), V(*H(.018 * q, M(.590), .560)), .0065 * k, "head", "W#fbf3de", thick=1, n=7, segs=4)
    return b


def turtle():
    k = 1.35
    b = low("turtle", k, tris=13000, lite=3600); X = b.X; r = lambda a, c=None: (a * k, (c or a) * k)
    b.vol.ball(V(*X(0, -.02, .115)), (.165 * k, .205 * k, .125 * k), "x", "#888888", n=26, m=16, shape=lambda x, y, z: (x, y, z if z > 0 else z * .42))
    b.tube([(X(0, .13, .105), *r(.050, .040)), (X(0, .20, .125), *r(.040, .036)), (X(0, .255, .160), *r(.036, .036))])
    b.tube([(X(0, .232, .172), *r(.022, .022)), (X(0, .255, .180), *r(.045, .040)), (X(0, .295, .182), *r(.046, .040)), (X(0, .335, .172), *r(.034, .030)), (X(0, .357, .166), *r(.014, .014))])
    b.tubes([(X(.100, .095, .080), *r(.042, .040)), (X(.165, .125, .060), *r(.034, .034)), (X(.180, .150, .028), *r(.032, .028)), (X(.182, .170, .014), *r(.030, .013))])
    b.tubes([(X(.100, -.130, .080), *r(.042, .040)), (X(.155, -.170, .060), *r(.034, .034)), (X(.165, -.180, .028), *r(.031, .028)), (X(.168, -.160, .014), *r(.030, .013))])
    b.tube([(X(0, -.20, .080), *r(.024, .020)), (X(0, -.26, .066), *r(.012, .011)), (X(0, -.30, .060), *r(.003, .003))])
    b.bone("hips", None, X(0, -.02, .09), X(0, -.14, .10), .20 * k); b.bone("chest", "hips", X(0, -.10, .13), X(0, .08, .13), .20 * k); b.bone("neck", "chest", X(0, .155, .115), X(0, .245, .160), .050 * k); b.bone("head", "neck", X(0, .245, .172), X(0, .345, .174), .052 * k)
    b.pair("armA", "hips", X(.105, .100, .080), X(.170, .135, .050), .040 * k); b.pair("armB", "armA", X(.170, .135, .050), X(.182, .165, .012), .036 * k); b.pair("legA", "hips", X(.105, -.135, .080), X(.158, -.172, .050), .040 * k); b.pair("legB", "legA", X(.158, -.172, .050), X(.168, -.165, .012), .036 * k); b.bone("tail1", "hips", X(0, -.20, .080), X(0, -.30, .060), .022 * k)
    centres = [Vector((0, f, .24)) for f in (-.155, -.075, .01, .095)] + [Vector((s * .085, f, .205)) for s in (1, -1) for f in (-.125, -.035, .055)] + [Vector((math.sin(a) * .160, -.02 + math.cos(a) * .200, .115)) for a in (math.tau * (i + .5) / 20 for i in range(20))]

    def scute(q):
        d = sorted((Vector((q[0], q[1], q[2])) - c).length * (1 if c.z > .15 else 1.35) for c in centres)
        return d[1] - d[0], d[0]
    shell = lambda q: ((q[0] / .160) ** 2 + ((q[1] + .02) / .200) ** 2 + (max(0, q[2] - .115) / .120) ** 2) > .86 and q[2] > .088 and abs(q[0]) < .172 and -.232 < q[1] < .192
    skin, spot = C("#3b7d74"), C("#e8d68a")

    def colour(p, n):
        q = [v / k for v in p]
        if shell(q):
            e, d = scute(q)
            if e < .0062:  # seams of gold between plates of deep green
                return C("#f0b83c"), "V"
            c = mixc(C("#1c6a62"), C("#0d2f3a"), smooth((d - .006) / .040))
            if abs(d - .0205) < .0024 or d < .0062:
                c = C("#6ff0dc")
            moss = smooth((N(q, 13) + n[2] * .35 - .50) * 3.2)
            return mixc(c, mixc(C("#48602a"), C("#83973a"), .5 + N(q, 60)), moss), "V"
        c = mixc(skin, C("#2c3a29"), .5 + .9 * N(q, 26))
        if q[1] > .225 and q[2] > .12 and (stroke(abs(q[0]), q[1], [(.012, .350, .002), (.020, .300, .0055), (.034, .262, .002)]) < 0 or tri(q[1] * 17) > .82 and q[2] < .176):
            return C("#f0b83c"), "V"
        if abs(q[0]) > .115 and tri((abs(q[0]) + q[2] * .5) * 26) > .78:
            return C("#143c44"), "V"
        return mixc(c, spot, smooth((N(q, 34, 3) - .16) * 6) * .6 + smooth(-n[2] * 1.4) * .5), "V"

    def fur(p, n):
        q = [v / k for v in p]
        return .16 * smooth((N(q, 13) + n[2] * .55 - .46) * 3.2) if shell(q) else 0.
    b.colour, b.fur = colour, fur
    b.bump = lambda p, n: (lambda q: -.0045 * k * (1 - smooth(scute(q)[0] / .014)) if shell(q) else .0016 * k * N(p, 60))((p[0] / k, -p[1] / k, p[2] / k))
    # a sprig that has taken root on the shell
    a = V(*X(.045, -.06, .232))
    b.hard.spike(a, a + V(.02, -.012, .085 * 1.35), .0035 * k, "chest", "F#5b6b2a", bend=V(.012, 0, 0), thick=1, n=5, segs=5)
    for i, (t, s, d) in enumerate(((.45, 1, .3), (.6, -1, .1), (.8, 1, -.2), (1., -1, -.1), (1., .3, .4))):
        c = a + V(.02 * t, -.012 * t, .115 * t); e = c + V(s * .035, d * .05, .018) * k
        b.hard.loft([(c, .001, .0008, "chest"), (c.lerp(e, .45), .011 * k, .0012, "chest"), (e, .0008, .0006, "chest")], "F#86a13c" if i % 2 else "F#6d8c33", n=6, hint=V(0, 1, 0) if abs(s) > .5 else V(1, 0, 0))
    return b


# ---------- birds ----------
def feather(m, a, b, w, col, tip, bone, n=None, curve=0.):
    """A flat vane from a to b with a dark shaft."""
    a, b = V(*a), V(*b); d = b - a; nrm = V(*n) if n else V(0, 0, 1); side = d.cross(nrm).normalized()
    rows = []
    for i in range(7):
        t = i / 6; wd = w * (math.sin(math.pi * min(1, .18 + t * .80)) ** .6) * (1 if t < .98 else .15)
        c = a + d * t - nrm.normalized() * curve * t * t
        rows.append([m.vert(c - side * wd, bone), m.vert(c + nrm.normalized() * .0016, bone), m.vert(c + side * wd * .8, bone)])
    for i in range(6):
        k = mixc(col, tip, (i / 6) ** 1.5) + ("V",); k2 = tuple(v * .72 for v in k[:3]) + ("V",)
        for j, cc in ((0, k), (1, k2)):
            m.face((rows[i][j], rows[i][j + 1], rows[i + 1][j + 1], rows[i + 1][j]), cc)


def bird(name, k, girth=1., head=1., tris=4200, lite=1800, tint=None, neck=1.):
    b = Beast(name, voxel=.0062 * k, tris=tris, lite=lite)
    X = b.X = lambda s, f, u: (s * k, f * k, u * k); r = lambda a, c=None: (a * k * girth, (c or a) * k * girth)
    H = b.H = lambda s, f, u: X(s * head, .075 + (f - .075) * head, .335 + (u - .335) * head)
    b.tube([(X(0, -.165, .115), *r(.018, .012)), (X(0, -.11, .140), *r(.046, .042)), (X(0, -.04, .175), *r(.068, .070)), (X(0, .03, .225), *r(.066, .072)), (X(0, .055, .275), *r(.050, .054)), (X(0, .065, .315), *r(.038 * neck, .040 * neck))])
    b.tube([(H(0, .030, .338), *r(.018, .020)), (H(0, .045, .342), .040 * k * head, .038 * k * head), (H(0, .075, .345), .043 * k * head, .040 * k * head), (H(0, .105, .340), .030 * k * head, .029 * k * head), (H(0, .120, .336), .010 * k * head, .010 * k * head)])
    b.tubes([(X(.034, .000, .150), *r(.030, .032)), (X(.038, .010, .105), *r(.018, .019)), (X(.040, .004, .070), .0085 * k, .0085 * k)])
    for q, sd in ((1, "L"), (-1, "R")):
        b.hard.loft([(V(*X(.040 * q, .004, .085)), .0060 * k, .0060 * k, "leg" + sd), (V(*X(.040 * q, -.004, .040)), .0050 * k, .0050 * k, "leg" + sd), (V(*X(.040 * q, .004, .010)), .0058 * k, .0058 * k, "leg" + sd)], "X#2a2622", n=7)
        for a, L in ((-.45, .042), (0, .050), (.45, .042), (math.pi, .032)):
            c = V(*X(.040 * q, .004, .009)); e = c + V(math.sin(a) * L * k, math.cos(a) * L * k, -.004 * k)
            b.hard.spike(c, e, .0050 * k, "leg" + sd, "X#2a2622", bend=V(0, 0, .006 * k), thick=1, n=6, segs=4)
            b.hard.spike(e - (e - c) * .12, e + (e - c).normalized() * .014 * k + V(0, 0, -.005 * k), .0030 * k, "leg" + sd, "X#0d0c0b", thick=1, n=5, segs=3)
    b.bone("hips", None, X(0, -.02, .17), X(0, -.12, .14), .075 * k * girth); b.bone("chest", "hips", X(0, -.01, .19), X(0, .05, .27), .080 * k * girth); b.bone("neck", "chest", X(0, .055, .275), H(0, .065, .325), .050 * k); b.bone("head", "neck", H(0, .062, .328), H(0, .11, .342), .050 * k * head)
    b.pair("leg", "hips", X(.036, .004, .125), X(.040, .004, .02), .022 * k); b.bone("tail1", "hips", X(0, -.13, .135), X(0, -.28, .10), .035 * k)
    b.pair("wingA", "chest", X(.058 * girth, .035, .265), X(.17, .015, .275), .012 * k); b.pair("wingB", "wingA", X(.17, .015, .275), X(.31, .045, .28), .012 * k); b.pair("wingC", "wingB", X(.31, .045, .28), X(.47, .0, .28), .012 * k)
    return b


def plumes(b, k, col, tip, cov, girth, span=1., broad=1., spots=0.):
    """Open wings in three joints, and folded ones for sitting."""
    m, rnd = b.wings, random.Random(4)
    for q, sd in ((1, "L"), (-1, "R")):
        X = lambda s, f, u: (s * q * k, f * k, u * k)
        z = .275
        Z = lambda c, i: mixc(c, C("#e6dcc8"), spots * (i % 3 == 0))
        for i in range(8):  # secondaries
            t = i / 7; a = (lerp(.075, .305, t), .012 + .02 * t, z); feather(m, X(*a), X(a[0] + .012 + .02 * t, a[1] - (.165 + .02 * t) * broad, z - .010), .021 * k * broad, Z(col, i), tip, ("wingA" if t < .42 else "wingB") + sd, curve=.006)
        for i in range(9):  # primaries fan out
            t = i / 8; g = lerp(-1.45, -.28, t ** .85); L = lerp(.185, .255, math.sin(t * 2.2)) * span; a = (lerp(.312, .345, t), .040 - .012 * t, z + .003 + .001 * i)
            feather(m, X(*a), X(a[0] + math.cos(g) * L, a[1] + math.sin(g) * L, z - .004), .0155 * k * broad, Z(col, i + 1), tip, "wingC" + sd, curve=.010)
        for i in range(11):  # coverts
            t = i / 10; a = (lerp(.060, .345, t), .035 + .014 * math.sin(t * 3), z + .008); feather(m, X(*a), X(a[0] + .02 * t + .004, a[1] - .078 * broad, z + .006), .020 * k * broad, Z(cov, i), col, ("wingA" if t < .38 else "wingB" if t < .85 else "wingC") + sd)
        m.loft([(V(*X(.050, .035, z)), .013 * k, .016 * k, "wingA" + sd), (V(*X(.17, .030, z + .004)), .010 * k, .014 * k, {"wingA" + sd: .5, "wingB" + sd: .5}), (V(*X(.31, .052, z + .004)), .008 * k, .011 * k, {"wingB" + sd: .5, "wingC" + sd: .5}), (V(*X(.365, .035, z + .002)), .002, .003, "wingC" + sd)], tuple(cov) + ("V",), n=8)
        m = b.folded
        for j, (n, u0, L, c0, c1) in enumerate(((7, .185, .215, col, tip), (6, .215, .150, cov, col), (5, .245, .100, cov, cov))):  # rows of feathers lie along the flank
            for i in range(n):
                t = i / max(1, n - 1); s = (.063 + .012 * j * .5) * girth + .010 * math.sin(t * 3) + .003 * i / n
                a = (s - .004, .050 - .030 * t - .012 * j * .3, u0 + .050 - .058 * t); e = (s * lerp(.45, .82, t) * .9, a[1] - L * lerp(1.12, .72, t), a[2] - L * lerp(.62, .52, t))
                feather(m, X(*a), X(*e), .019 * k * broad, Z(c0, i + j), c1, "chest", n=(q * 1., .0, .25), curve=-.004)
        m = b.wings
    for i in range(9):  # tail fan
        t = i / 8 * 2 - 1; feather(b.hard, (t * .014 * k, -.125 * k, (.140 - .004 * abs(t)) * k), ((t * .060) * k, (-.290 + .018 * abs(t)) * k * (.8 + .2 * span), (.098 - .006 * abs(t)) * k), .017 * k, col, tip, "tail1", curve=.003)


def crow():
    k = 1.35
    b = bird("crow", k, head=1.22, tris=9000, lite=2600); H = b.H
    black, sheen, blood = C("#14151f"), C("#33428a"), C("#d0201a")

    def colour(p, n):
        q = [v / k for v in p]; g = math.dist((abs(q[0]), q[1], q[2]), (.030, .092, .353))
        if q[2] > .30 and q[1] > .04 and (abs(q[0]) > .012 and stroke(q[1], q[2], [(.118, .350, .002), (.090, .362, .0060), (.052, .372, .001)]) < 0 or stroke(q[1], q[2], [(.108, .336, .001), (.084, .326, .0048), (.056, .318, .001)]) < 0):
            return blood, "V"
        if q[1] > .03 and .20 < q[2] < .30 and tri(abs(q[0]) * 14 + q[2] * 22) > .84:
            return C("#5a6ed0"), "V"
        return mixc(black, sheen, .30 + .9 * N(p, 14) + .40 * n[2]), "V"
    b.colour = colour
    b.fur = lambda p, n: .20 + .22 * smooth((p[1] / k - .02) / .05) * smooth((.33 - p[2] / k) / .05) if p[1] / k < .10 or p[2] / k < .30 else .07
    b.hard.loft([(V(*H(0, .108, .343)), .0130 * k, .0135 * k, "head"), (V(*H(0, .130, .342)), .0105 * k, .0115 * k, "head"), (V(*H(0, .152, .337)), .0068 * k, .0080 * k, "head"), (V(*H(0, .172, .327)), .0012 * k, .0016 * k, "head")], "X#1b1c20", n=10)
    b.hard.loft([(V(*H(0, .108, .333)), .0110 * k, .0060 * k, "head"), (V(*H(0, .135, .329)), .0080 * k, .0045 * k, "head"), (V(*H(0, .160, .326)), .0014 * k, .0012 * k, "head")], "X#121215", n=9)
    plumes(b, k, C("#1b2040"), C("#b01c1a"), C("#2b3566"), 1.)
    return b


def owl():
    k = 1.45
    b = bird("owl", k, girth=1.16, head=1.56, neck=1.35, tris=11000, lite=3000); H = b.H
    cream, tan, dark = C("#fbf1dc"), C("#c98a3c"), C("#3a2140")
    fc = Vector(H(.020, .098, .346))

    def colour(p, n):
        q = [v / k for v in p]
        c = mixc(tan, dark, smooth((N(q, 30) - .02) * 5) * .7)
        front = smooth((n[1] - .05) * 1.8) * (q[2] < .335)
        bars = smooth((math.sin(q[2] * 260 + 2 * N(q, 20)) - .35) * 3)
        c = mixc(c, mixc(cream, tan, bars * .8), front)
        g = (Vector((abs(p[0]), p[1], p[2])) - fc).length / k  # pale discs around the eyes with a dark rim
        if q[1] > .070 and q[2] > .27:
            c = cream if g < .036 else C("#d0541e") if g < .0405 else dark if g < .046 else c
            if abs(q[0]) < .0070 * max(0, 1 - abs(q[2] - .388) / .030):
                c = C("#d0541e")
        return c, "V"
    b.colour = colour
    b.fur = lambda p, n: .30 if p[2] / k < .30 else .10
    b.hard.loft([(V(*H(0, .112, .345)), .0055 * k, .0065 * k, "head"), (V(*H(0, .128, .338)), .0055 * k, .0070 * k, "head"), (V(*H(0, .131, .322)), .0012 * k, .0016 * k, "head")], "X#3a3228", n=9)
    for q in (1, -1):  # ear tufts
        for j in range(3):
            feather(b.hard, H((.022 + j * .005) * q, .070 - j * .006, .372), H((.050 + j * .012) * q, .040 - j * .016, .430 - j * .012), .0095 * k, tan, dark, "head", n=(q * .4, 1, .2))
    plumes(b, k, C("#b8702c"), C("#3a2140"), C("#e0a850"), 1.16, span=.92, broad=1.22, spots=.55)
    return b


# ---------- a fan of tails ----------
class Fan:
    """Many tails side by side, each on three bones of its own. at(p): which one a point belongs to, how far along and how far across it is."""
    def __init__(self, b, root, n, spread, length, width, back=.16, thick=.55, first=0.):
        self.b, self.n, self.width = b, n, width; self.lines = []; b.root = V(*root)
        for i in range(n):
            a = (0 if n == 1 else lerp(-spread, spread, i / (n - 1))) + first; L = length * (1 - .13 * abs(a) / max(spread, .01)); P = []
            deep = (.030 if i % 2 else 0.)
            for j in range(13):
                t = j / 12; r = L * t; bend = a + .20 * math.copysign(1, a or 1) * t * t * min(1, abs(a) * 2)
                P.append((root[0] + math.sin(bend) * r, root[1] - (back + deep) * math.sin(math.pi * .62 * t) / .93 - .02 * t, root[2] + math.cos(bend) * r))
            side = (math.cos(a), 0, -math.sin(a)); self.lines.append((np.array(P), np.array(side)))
            b.vol.loft([(V(*p), width * self.shape(j / 12) + .0035, width * self.shape(j / 12) * thick + .0035, "x") for j, p in enumerate(P)], "#888888", n=16, hint=V(*side))
            for j in range(3):
                b.bone(f"fan{i}_{j}", f"fan{i}_{j - 1}" if j else "hips", P[j * 4 + (1 if not j else 0)], P[j * 4 + 4], width * .9)

    def shape(self, t):
        return (.24 + .76 * smooth((t - .06) / .52)) * (1 - max(0., (t - .60) / .40) ** 1.7) ** .85

    def at(self, p):
        q, best = np.array(p), (9., 0, 0., 0.)
        for i, (P, side) in enumerate(self.lines):
            A, D = P[:-1], np.diff(P, axis=0); u = np.clip(((q - A) * D).sum(1) / (D * D).sum(1), 0, 1); u[-1] = max(u[-1], 0); C_ = A + D * u[:, None]; d = np.linalg.norm(q - C_, axis=1); j = int(d.argmin()); t = (j + float(u[j])) / 12; w = self.width * self.shape(t) + .004; e = float(d[j]) / w
            if e < best[0]:
                best = (e, i, t, float((q - C_[j]) @ side) / w)
        return best


# ---------- what they wear ----------
class Kit:
    """Gear fitted to the finished skin. Everything is measured from inside the body outward, and moves with the nearest bones."""
    def __init__(self, b, skin, lite):
        self.b, self.m, self.skin, self.lite = b, b.hard, skin, lite; self.k = b.kk

    def out(self, c, d, lift=0.):
        h = self.skin.ray_cast(c, d)[0]; return (h if h else c + d * .05) + d * lift

    def wt(self, p):
        names, W = self.b.weights(np.array([tuple(p)])); top = sorted(zip(W[0], names), reverse=True)[:3]; s = sum(x for x, _ in top); return {n: float(x / s) for x, n in top}

    def ring(self, c, up, lift, a0=0., a1=math.tau, n=None, shift=0., side=None, cap=9.):
        """Points around a limb or the trunk. up: where angle 0 points; shift: along the axis."""
        n = n or (22 if self.lite else 44); c, up = Vector(c), Vector(up).normalized(); s = Vector(side or (1, 0, 0)); ax = up.cross(s).normalized(); full = abs(a1 - a0 - math.tau) < 1e-6; L = []
        for i in range(n if full else n + 1):
            a = lerp(a0, a1, i / n); d = up * math.cos(a) + s * math.sin(a); o = c + ax * shift; L.append((o, d, min(cap, (self.out(o, d) - o).length)))
        R = [r for *_, r in L]
        for _ in range(3):  # cloth and rope span the hollows
            R = [max(r, (R[i - 1] + R[(i + 1) % len(R)]) / 2) if full or 0 < i < len(R) - 1 else r for i, r in enumerate(R)]
        return [(o + d * (r + lift), d) for (o, d, _), r in zip(L, R)]

    def band(self, c, up, width, lift, col, rim=None, a0=0., a1=math.tau, puff=0., side=None, cap=9.):
        """A strap: flat, with a raised border, or puffed up like rolled cloth."""
        full = abs(a1 - a0 - math.tau) < 1e-6; prof = [(-.5, -.004, 0), (-.5, 0, 0), (-.36, .0014, 1), (-.30, 0, 1), (0, 0, 1), (.30, 0, 1), (.36, .0014, 1), (.5, 0, 0), (.5, -.004, 0)]; rows = []
        for x, h, _ in prof:
            w = puff * math.sqrt(max(0, 1 - (2 * x) ** 2)); rows.append([self.m.vert(p + d * w * (1 + .16 * math.sin(i * 1.9 + x * 5) if puff else 1), self.wt(p)) for i, (p, d) in enumerate(self.ring(c, up, lift + h * self.k, a0, a1, shift=x * width, side=side, cap=cap))])
        n = len(rows[0])
        for j in range(len(rows) - 1):
            cc = (rim or col) if j in (0, 1, 6, 7) else col
            for i in range(n if full else n - 1):
                self.m.face((rows[j][i], rows[j][(i + 1) % n], rows[j + 1][(i + 1) % n], rows[j + 1][i]), cc)

    def rope(self, c, up, lift, r, col, col2=None, **q):
        P = [(p, self.wt(p)) for p, _ in self.ring(c, up, lift, n=16 if self.lite else 30, **q)]; full = "a1" not in q
        tube(self.m, P, r, col, n=6, closed=full) if self.lite else rope(self.m, P, r, col, closed=full, col2=col2)

    def plate(self, c, up, half, width, lift, col, rim, mid=0., bulge=0., nu=12, nv=6, pattern=None, taper=0., side=None):
        """A bent plate on the ring around c: half its angle to each side of mid."""
        c, up = Vector(c), Vector(up).normalized(); s = Vector(side or (1, 0, 0)); ax = up.cross(s).normalized()
        def at(u, v):
            a = mid + u * half * (1 - taper * v); d = up * math.cos(a) + s * math.sin(a); o = c + ax * (v - .5) * width; return self.out(o, d, lift + bulge * (1 - u * u) * math.sin(math.pi * v)), d
        shield(self.m, at, lambda p, u, v: self.wt(p), col, rim, nu=max(4, nu // (2 if self.lite else 1)), nv=max(2, nv // (2 if self.lite else 1)), edge=.12, up=.0022 * self.k, thick=.005 * self.k, pattern=pattern)

    def coat(self, rows, col, rim, lift=.010, thick=.008, n=None, pattern=None, folds=.0, cap=9., fine=4):
        """A garment around the trunk. rows: (centre, angle where it opens to each side of the belly, extra lift[, where its middle points[, widest radius]])."""
        n = n or (26 if self.lite else 72); G = []; rows = [(Vector(c), o, e, Vector(x[0]) if x else V(0, 0, 1), x[1] if len(x) > 1 else cap) for c, o, e, *x in rows]
        if not self.lite:
            rows = [(a[0].lerp(b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t), a[3].lerp(b[3], t), lerp(a[4], b[4], t)) for a, b in zip(rows, rows[1:]) for t in (i / fine for i in range(fine))] + rows[-1:]
        for c, open_, more, ax, cp in rows:
            a = math.pi - open_; G.append([(p, d, self.wt(p)) for p, d in self.ring(c, ax, (lift + more) * self.k, -a, a, n=n, cap=cp * self.k)])
        m, J = self.m, len(G); v = []
        for j, row in enumerate(G):
            v.append([m.vert(p + d * self.k * folds * math.sin(i * 1.1 + j * .7) * (j / J), w) for i, (p, d, w) in enumerate(row)])
        for j in range(J - 1):
            for i in range(n):
                u = (i + .5) / n * 2 - 1; m.face((v[j][i], v[j][i + 1], v[j + 1][i + 1], v[j + 1][i]), pattern(u, (j + .5) / (J - 1)) if pattern else col)
        edge = [G[0][i] for i in range(n + 1)] + [G[j][n] for j in range(1, J)] + [G[J - 1][i] for i in range(n - 1, -1, -1)] + [G[j][0] for j in range(J - 2, 0, -1)]
        tube(m, [(p, w) for p, d, w in edge], thick * self.k, rim, n=5 if self.lite else 7, closed=True)
        return G

    def over(self, G):
        """What a coat looks like from outside, to paint on."""
        n = len(G[0]); P = [tuple(p) for row in G for p, *_ in row]; return BVHTree.FromPolygons(P, [(j * n + i, j * n + i + 1, j * n + n + i + 1, j * n + n + i) for j in range(len(G) - 1) for i in range(n - 1)])

    def ribbon(self, pts, w, col, thick=.0022):
        """A length of cloth in the wind. pts: (point, half its width, which way its width runs)."""
        P = [(Vector(p), r, Vector(x)) for p, r, x in pts]; m = self.m; rows = []
        for i, (p, r, x) in enumerate(P):
            t = (P[min(i + 1, len(P) - 1)][0] - P[max(0, i - 1)][0]).normalized(); x = (x - t * t.dot(x)).normalized(); y = t.cross(x) * thick * self.k; rows.append([m.vert(q, w) for q in (p - x * r + y, p + y, p + x * r + y, p + x * r - y, p - y, p - x * r - y)])
        for a, b in zip(rows, rows[1:]):
            for i in range(6):
                m.face((a[i], a[(i + 1) % 6], b[(i + 1) % 6], b[i]), col)
        m.face(tuple(rows[0][::-1]), col); m.face(tuple(rows[-1]), col)

    def paint(self, c, d, lines, width, col, up=(0, 0, 1), lift=.0025, size=1., tree=None):
        """Brush strokes that lie on whatever is under them. lines: lists of (x, y[, how thick]) in the plane that d looks at."""
        c, d = Vector(c), Vector(d).normalized(); y = Vector(V(*up)); y = (y - d * y.dot(d)).normalized(); x = y.cross(d); tree = tree or self.skin
        for L in lines:
            pts = []
            for q in L:
                o = c + (x * q[0] + y * q[1]) * size + d * .5 * self.k; h, nn = tree.ray_cast(o, -d)[:2]
                if h:
                    nn = nn if nn.dot(d) > 0 else -nn; pts.append((h + nn * lift * self.k, nn, width * size * (q[2] if len(q) > 2 else 1), self.wt(h)))
            if len(pts) > 1:
                self.m.strip(pts, width, "head", col, thick=.0016 * self.k)

    def glare(self, c, look, w, h, iris, tilt=.30, pupil="slit", lid=.52, white="X#f3f0e6", ink="X#0b0908", size=.62, up=None, brow=None, out=None):
        """A drawn eye: a thick black outline that is heavy on top, a glowing iris, a pupil and a glint. It lies on the face and blinks on its own bone."""
        b, m = self.b, self.m; up = up or V(0, 0, 1); n, R = (18, 7) if self.lite else (36, 12)
        for q, s in ((1, "L"), (-1, "R")):
            d = V(look[0] * q, look[1], look[2]).normalized(); C0 = V(c[0] * q, c[1], c[2]); y = (up - d * up.dot(d)).normalized(); x = d.cross(y).normalized()
            x = x if x.x * q > 0 else -x; flip = x.cross(y).dot(d) < 0; at = self.skin.ray_cast(C0 + d * .4 * self.k, -d)[0] or C0; bn = "eye" + s; b.bone(bn, "head", (at.x, -at.y, at.z), (at.x, -at.y + .01, at.z), .001); b.side[bn] = 0
            ct, st = math.cos(tilt), math.sin(tilt)
            def put(px, py, lift):
                o = at + x * (px * ct - py * st) + y * (px * st + py * ct); f = self.skin.ray_cast(o + d * .2 * self.k, -d)[0] or o; f = o + d * max(-.018 * self.k, min(.018 * self.k, (f - o).dot(d))); return m.vert(f + d * lift, bn)
            def edge(a):
                X, Y = math.cos(a), math.sin(a); return X * w * (1 - .06 * abs(Y)), Y * h * ((lid if Y > 0 else .48) * 2) * (.72 + .28 * abs(Y)) * (1 + .35 * X * (1 if Y > 0 else -.6))
            def tone(px, py, r, a):
                Y = math.sin(a)
                if r > (.80 if Y > .10 else .90):
                    return ink
                ix, iy = px + w * .10, py - h * .06; e = math.hypot(ix, iy * .92) / (h * size)
                if math.hypot(px + w * .22, py - h * .30) < h * .15:
                    return "E#ffffff"
                if e > 1.12:
                    return white
                if e > .94:
                    return ink
                if (abs(ix) / (h * .13)) ** 1.4 + (abs(iy) / (h * size * .82)) ** 1.6 < 1 if pupil == "slit" else abs(iy) < h * .13 and abs(ix) < h * size * .72 if pupil == "bar" else e < .40:
                    return "X#050404"
                g = C(iris); f = .45 if iy > h * .16 else 1.15 if iy < -h * .20 else .85; return tuple(v * f for v in g) + ("E",)
            rows = [[put(0, 0, .0062 * self.k)] * n]
            for j in range(1, R + 1):
                r = j / R; rows.append([put(edge(a)[0] * r * (1.10 if j == R else 1), edge(a)[1] * r * (1.12 if j == R else 1), (.0062 - .0050 * r ** 3) * self.k) for a in (math.tau * i / n for i in range(n))])
            for j in range(R):
                for i in range(n):
                    a = math.tau * (i + .5) / n; r = (j + .5) / R; ex, ey = edge(a); col = tone(ex * r, ey * r, r, a); i2 = (i + 1) % n
                    f = (rows[0][0], rows[1][i], rows[1][i2]) if j == 0 else (rows[j][i], rows[j + 1][i], rows[j + 1][i2], rows[j][i2]); m.face(f[::-1] if flip else f, col)
            b.eyes.append([at, h * .85, d, None, 0, 0, bn])
            if brow:  # a heavy brow stroke above it
                L = [(-w * 1.25, h * .62, 1.25), (-w * .55, h * 1.02, 1.3), (w * .25, h * 1.36, 1.1), (w * 1.05, h * 1.52, .7), (w * 1.55, h * 1.45, .2)]; pts = []
                for px, py, k in L:
                    o = at + x * (px * ct - py * st) + y * (px * st + py * ct); hit, nn = self.skin.ray_cast(o + d * .2 * self.k, -d)[:2]
                    if hit:
                        nn = nn if nn.dot(d) > 0 else -nn; pts.append((hit + nn * .004 * self.k, nn, h * .52 * k, "head"))
                m.strip(pts, h * .5, "head", brow, thick=.004 * self.k)

    def bell(self, p, r, col="M#d0a24a"):
        w = self.wt(p); self.m.ball(p - V(0, 0, r), (r, r, r * .96), w, col, n=14, m=10); tube(self.m, [(p - V(0, 0, r * 1.12) + V(math.cos(a) * r * 1.02, math.sin(a) * r * 1.02, 0), w) for a in (math.tau * i / 16 for i in range(16))], r * .11, "M#8a6426", n=5, closed=True)
        self.m.ball(p - V(0, 0, r * 1.80), (r * .16, r * .42, r * .18), w, "X#1a120a", n=8, m=5)

    def charm(self, p, d, s=1., seed=1):
        charm(self.m, p, d, self.wt(p), L=.105 * s, width=.034 * s, seed=seed, curl=.008 * s)

    def scroll(self, c, half, r, w, col, end="M#b8924a", tie="C#8f2f26"):
        """A rolled scroll lying across the back."""
        x = Vector((1, 0, 0)); self.m.loft([(c + x * half * t, r * g, r * g, w) for t, g in ((-1, .97), (-.9, 1), (.9, 1), (1, .97))], col, n=16, caps=(True, True), hint=V(0, 0, 1))
        for q in (1, -1):
            self.m.loft([(c + x * q * half * t, r * g, r * g, w) for t, g in ((.98, .52), (1.10, .52), (1.12, .74), (1.24, .74), (1.27, .40))], end, n=14, caps=(True, True), hint=V(0, 0, 1))
            tube(self.m, [(c + x * q * half * .42 + V(0, math.cos(a) * r * 1.05, math.sin(a) * r * 1.05), w) for a in (math.tau * i / 14 for i in range(14))], r * .11, tie, n=5, closed=True)


def brow(K, H, cloth, metal, rim, f=.400, u=.648, studs=3, width=.030, half=.62, cap=.092):
    """A headband tied around the skull: over the brow, under the ears, knotted at the back, with a metal plate in front."""
    k = K.k; c, up = V(*H(0, f, u)), V(0, 1., .52)
    K.band(c, up, width * .72 * k, .0050 * k, cloth, cap=cap * k); K.plate(c, up, half, width * k, .0085 * k, metal, rim, bulge=.0015 * k)
    for i in range(studs):
        a = (i - (studs - 1) / 2) * half * .62; d = up.normalized() * math.cos(a) + Vector((1, 0, 0)) * math.sin(a); p = K.out(c, d, .0125 * k); stud(K.m, p, d, K.wt(p), r=.0052 * k, col=rim)
    p, d = K.ring(c, up, .012 * k, n=16, cap=cap * k)[8]; K.m.ball(p, (.013 * k, .011 * k, .012 * k), "head", cloth, n=10, m=7)
    for q, L in ((1, .115), (-1, .090)):  # the knot's two ends
        K.m.strip([(p, V(0, -1, .2)), (p + V(q * .014, -.022, -.012) * k, V(0, -1, .4)), (p + V(q * .026, -.030 - L * .35, -.030 - L * .25) * k, V(0, -.6, 1)), (p + V(q * .034, -.030 - L * .8, -.040 - L * .5) * k, V(0, -.4, 1))], .021 * k, "head", cloth, thick=.003)


def cat_gear(K, b):
    k = K.k; K.glare(b.H(.0400, .440, .632), (.50, .86, .06), .0390 * k, .0215 * k, "#ffb01e", tilt=.46, lid=.38, ink="X#07070a", size=.84)
    night, steel = "L#241d1c", "M#aeb6c2"; G = K.coat([(V(*b.B(0, f, .40)), 1.30, e) for f, e in ((-.150, .004), (-.08, .001), (.00, 0), (.07, .001), (.125, .004))], night, "L#5a3a22", lift=.009, thick=.0045, pattern=lambda u, v: "L#5a3a22" if abs(abs(u) - .55) < .03 else night)
    for f in (-.10, .06):
        K.band(V(*b.B(0, f, .39)), V(0, 0, 1), .016 * k, .006 * k, "L#33231a", a0=1.35, a1=math.tau - 1.35)
    for q in (1, -1):  # three throwing knives on each side
        for j in range(3):
            d = V(q * .92, 0, .55).normalized(); p = K.out(V(*b.B(0, .055 - j * .060, .40)), d, .014 * k); w = K.wt(p); ax = V(q * .10, .42, -1); ax = (ax - d * ax.dot(d)).normalized(); s_ = d.cross(ax)
            K.m.loft([(p + ax * t * k, r_ * k, .0024 * k, w) for t, r_ in ((-.004, .004), (.004, .0115), (.022, .0095), (.066, .0006))], steel, n=6, hint=s_); K.m.loft([(p + ax * t * k, .0040 * k, .0040 * k, w) for t in (-.036, -.002)], "C#a8432c", n=7, hint=s_); tube(K.m, [(p + (ax * (-.044 + .0085 * math.sin(a)) + s_ * .0085 * math.cos(a)) * k, w) for a in (math.tau * i / 10 for i in range(10))], .0021 * k, steel, n=5, closed=True)
    n0, n1 = b.bones["neck"][1:]; c = n0.lerp(n1, .42); up = V(0, .9, -.55)
    K.band(c, up, .052 * k, .004 * k, "C#a8432c", puff=.017 * k); K.band(c + V(0, -.012, -.018) * k, up, .040 * k, .010 * k, "C#8c3422", puff=.013 * k)
    p, d = K.ring(c, up, .024 * k, n=16)[0]; K.bell(p, .0175 * k)
    for q, s in ((1, .10), (-1, .075)):  # the ends of the scarf fly behind the shoulders
        a = K.ring(c, up, .014 * k, n=16)[8][0] + Vector((q * .012 * k, 0, 0)); K.m.strip([(a, V(0, -.3, 1)), (a + V(q * .012, -.055, .012) * k, V(0, -.2, 1)), (a + V(q * .030, -.055 - s * .6, .002) * k, V(0, 0, 1)), (a + V(q * .040, -.055 - s, -.022) * k, V(0, .2, 1))], .034 * k, {"chest": 1.}, "C#a8432c", thick=.004)
    for bn in ("armB", "legC"):  # wrapped wrists
        for sd in "LR":
            a, t = b.bones[bn + sd][1:]; ax = (t - a).normalized(); s = Vector((1, 0, 0)); u = s.cross(ax).normalized()
            for j in range(3):
                K.band(a.lerp(t, .42 + .17 * j), u, .016 * k, .0030 * k, "C#d9cdb4" if j % 2 else "C#c9bb9e", side=(1, 0, 0))


def fox_gear(K, b):
    k = K.k; n0, n1 = b.bones["neck"][1:]; c = n0.lerp(n1, .22); up = V(0, .85, -.65); red, gold = "C#b3201a", "M#d2a545"
    K.glare(b.H(.0415, .449, .633), (.60, .80, .10), .0400 * k, .0205 * k, "#22c8f0", tilt=.50, ink="X#120a10", lid=.40, size=.80)
    G = K.coat([(V(*b.B(0, f, .40)), 1.55, e) for f, e in ((-.235, .004), (-.17, .002), (-.09, 0), (-.01, 0), (.055, .002))], red, gold, lift=.012, thick=.0055, pattern=lambda u, v: "M#d2a545" if abs(abs(u) - .80) < .035 or abs(v - .5) + abs(u) * 1.15 < .24 and abs(v - .5) + abs(u) * 1.15 > .16 else "C#7c1220" if abs(u) > .84 else red)
    for q in (3, -4):  # tassels at its corners
        for j in (0, -1):
            p, d, w = G[j][q]; tassel(K.m, p + d * .004, w, "C#e8d9b0", s=1.0 * k)
    for f in (-.17, .03):
        K.band(V(*b.B(0, f, .39)), V(0, 0, 1), .018 * k, .008 * k, "C#e8d9b0", a0=1.5, a1=math.tau - 1.5)
    K.rope(c, up, .014 * k, .0155 * k, "C#e4d6ae", "C#b8322a"); R = K.ring(c, up, .026 * k, n=24)
    for i in (2, 22, 5, 19):
        p, d = R[i]; K.bell(p, (.0150 if i in (2, 22) else .0120) * k)
    p, d = R[0]; tassel(K.m, p + d * .004, K.wt(p), "C#b8322a", s=1.7 * k, L=.070)
    for i, i2 in ((8, 1), (16, 4)):
        p, d = R[i]; K.charm(p, (d + V(0, .3, 0)).normalized(), 1.0 * k, seed=i2)
    for sd in "LR":
        a, t = b.bones["armB" + sd][1:]; ax = (t - a).normalized(); u = Vector((1, 0, 0)).cross(ax).normalized(); K.band(a.lerp(t, .55), u, .020 * k, .005 * k, gold, "M#8a6426")


def wolf_gear(K, b):
    k = K.k; up = V(0, 0, 1)
    lace = lambda u, v: .0024 * k * (1 if int((u + 1) * 7) % 2 else -.4)
    for j in range(5):  # rows of laced plates over the back, the front ones on top
        K.plate(V(*b.B(0, -.155 + .070 * j, .40)), up, 1.18 - .03 * abs(j - 2), .088 * k, (.010 + .0036 * j) * k, "A#7a2b22" if j % 2 else "A#8c3527", "M#b8924a", nu=26, nv=4, pattern=lace)
    for f in (-.10, .085):
        K.band(V(*b.B(0, f, .39)), up, .026 * k, .009 * k, "L#33231a", "L#1f1510", a0=1.0, a1=math.tau - 1.0)
    c = V(*b.B(0, .245, .415)); K.plate(c, V(0, 1, .10), .95, .095 * k, .016 * k, "M#4a4e57", "M#b8924a", bulge=.010 * k, nu=18, nv=8)  # breast plate
    p, d = K.ring(c, V(0, 1, .10), .032 * k, n=16)[0]; stud(K.m, p, d, K.wt(p), r=.014 * k, col="M#b8924a")
    K.glare(b.H(.0385, .448, .636), (.56, .82, .10), .0360 * k, .0185 * k, "#ffc62e", tilt=.50, lid=.36, ink="X#07080e", size=.88, brow="X#0f1424"); m = K.m
    for q, sd in ((1, "L"), (-1, "R")):  # shoulder guards in three rows
        for j in range(3):
            K.plate(V(*b.B(.045 * q, .165, .40)), V(q * 1., .1, .62 - .34 * j), .62, .060 * k, (.024 - .004 * j) * k, "M#3a3f4c" if j else "A#7a2b22", "M#c99a45", bulge=.010 * k, nu=12, nv=5, side=(0, -1, 0))
    p = K.out(V(*b.B(0, -.02, .40)), V(-.55, 0, 1).normalized(), .040 * k); ax = V(.10, .92, .16).normalized(); w = {"spine": .6, "chest": .4}; wide = V(0, 0, 1); wide = (wide - ax * ax.dot(wide)).normalized()  # a long sword on its back
    m.loft([(p + ax * t * k, .0185 * k, .0095 * k, w) for t in (-.36, .110)], "L#1a1d2a", n=14, hint=wide)
    for t0, t1 in ((-.375, -.330), (-.16, -.14), (.06, .115)):
        m.loft([(p + ax * t * k, .0215 * k, .0125 * k, w) for t in (t0, t1)], "M#c99a45", n=14, hint=wide)
    m.loft([(p + ax * t * k, .034 * k, .026 * k, w) for t in (.120, .128)], "M#c99a45", n=16, hint=wide); m.loft([(p + ax * t * k, .0135 * k, .0100 * k, w) for t in (.128, .290)], "C#e6e0d0", n=10, hint=wide)
    for i in range(7):
        m.loft([(p + ax * t * k, .0148 * k, .0112 * k, w) for t in (.136 + i * .021, .147 + i * .021)], "C#1d2f58", n=10, hint=wide)
    m.loft([(p + ax * t * k, .0160 * k, .0125 * k, w) for t in (.286, .304)], "M#c99a45", n=10, hint=wide); tassel(m, p + ax * .300 * k - V(0, 0, .012 * k), w, "C#b3201a", s=1.2 * k)
    for f in (-.12, .06):
        K.band(V(*b.B(0, f, .39)), V(-.2, 0, 1), .016 * k, .030 * k, "L#33231a", a0=-1.0, a1=1.1)
    for sd in "LR":  # greaves
        a, t = b.bones["armB" + sd][1:]; ax = (t - a).normalized(); s = Vector((1, 0, 0)); K.plate(a.lerp(t, .42), s.cross(ax) * (1 if s.cross(ax).y < 0 else -1), 1.15, .085 * k, .005 * k, "M#4a4e57", "M#b8924a", nu=10, nv=6)


def dragon_gear(K, b):
    k = K.k; K.glare(b.H(.0410, .452, .636), (.66, .74, .12), .0370 * k, .0185 * k, "#ffe03a", tilt=.52, lid=.34, ink="X#14060a", size=.90); H = b.H; m = K.m
    for q in (1, -1):  # long whiskers, and a mane of flame down the neck
        a = V(*H(.022 * q, .545, .590)); tube(m, [(a + V(q * (.02 + .10 * t), .015 - .20 * t * t, .010 + .045 * math.sin(t * 4.2)) * k, "head") for t in (i / 12 for i in range(13))], lambda t: (.0055 * (1 - t) + .0008) * k, "S#f2b84a", n=6)
        for j in range(4):
            m.spike(V(*H(.050 * q, .355 - .012 * j, .650 - j * .024)), V(*H((.092 + .006 * j) * q, .235 - .010 * j, .690 - j * .045)), .0165 * k, "head", "H#ff8a2a" if j % 2 else "H#e2401a", bend=V(q * .010, 0, .012), thick=.6, n=7, segs=6)
    n0, n1 = b.bones["neck"][1:]
    for i in range(9 if not K.lite else 5):
        t = i / (8 if not K.lite else 4); p = n0.lerp(n1, t); d = V(0, -.9, .55).normalized(); o = K.out(p, d, -.006 * k)
        for q in (-1, 0, 1):
            m.spike(o + V(q * .012, 0, 0) * k, o + V(q * .030, -.085 - .02 * (i % 2), .060 + .02 * (q == 0)) * k, .0150 * k, K.wt(o), ("H#ffb23a", "H#ff7a24", "H#e2401a")[(i + q) % 3], bend=V(0, -.004, .018), thick=.6, n=6, segs=5)
    K.plate(V(*b.B(0, .245, .405)), V(0, 1, .12), .88, .100 * k, .014 * k, "M#2e3038", "M#d8a63e", bulge=.012 * k, nu=16, nv=8); p, d = K.ring(V(*b.B(0, .245, .405)), V(0, 1, .12), .030 * k, n=16)[0]; m.ball(p, (.017 * k, .010 * k, .017 * k), K.wt(p), "E#ff7a2a", n=12, m=8); tube(m, [(p + V(math.cos(a), .25, math.sin(a)) * .021 * k, K.wt(p)) for a in (math.tau * i / 16 for i in range(16))], .0045 * k, "M#d8a63e", n=6, closed=True)
    for q, sd in ((1, "L"), (-1, "R")):
        for j in range(2):
            K.plate(V(*b.B(.040 * q, .180, .40)), V(q * 1., .1, .30 - .42 * j), .62, .062 * k, (.018 - .004 * j) * k, "M#2e3038", "M#d8a63e", bulge=.008 * k, nu=10, nv=5, side=(0, -1, 0))
    n0, n1 = b.bones["neck"][1:]; c = n0.lerp(n1, .32); up = V(0, .9, -.4)
    K.band(c, up, .050 * k, .008 * k, "L#2b211c", "M#c99a45")
    for i, (p, d) in enumerate(K.ring(c, up, .011 * k, n=14)):
        if i % 14 in (2, 4, 10, 12, 1, 13):
            stud(K.m, p, d, K.wt(p), r=.0075 * k, col="M#c99a45")
    p, d = K.ring(c, up, .014 * k, n=14)[0]; K.bell(p, .024 * k)
    for i, t0 in ((2, .3), (2, .8), (3, .3)):
        a, t = b.bones["tail%d" % i][1:]; ax = (t - a).normalized(); u = Vector((1, 0, 0)).cross(ax).normalized(); K.band(a.lerp(t, t0), u, .018 * k, .005 * k, "M#c99a45", "M#8a6426")
    for bn in ("armB", "legC"):
        for sd in "LR":
            a, t = b.bones[bn + sd][1:]; ax = (t - a).normalized(); u = Vector((1, 0, 0)).cross(ax).normalized(); K.band(a.lerp(t, .60), u, .022 * k, .005 * k, "M#c99a45", "M#8a6426")


def toad_gear(K, b):
    k = K.k; X = b.X; m = K.m; navy, white, sun = "C#1c2338", "C#f2ece0", "C#e08a1e"
    K.glare(X(.082, .118, .238), (.62, .74, .22), .0370 * k, .0250 * k, "#ffc21e", tilt=.34, pupil="bar", ink="X#0a0c08", lid=.36, size=.98)
    # a dark coat over the back with the gate of the village on it
    up3 = lambda q: V(0, -math.sin(q), math.cos(q)); G = K.coat([(V(*X(0, f, u)), o, e, up3(q)) for f, u, o, e, q in ((.012, .120, 1.20, .016, -.05), (-.030, .118, 1.10, .008, .10), (-.070, .116, 1.05, .008, .35), (-.100, .114, 1.05, .008, .70), (-.115, .112, 1.10, .008, 1.05), (-.120, .105, 1.20, .012, 1.40))], navy, white, lift=.008, thick=.0055, cap=.200, pattern=lambda u, v: sun if abs(v - .90) < .025 or abs(abs(u) - .93) < .02 else navy)
    on = K.over(G); d = V(0, -.62, 1).normalized(); c = V(*X(0, -.075, .12)); S = .066 * k
    ringp = [(math.cos(a), math.sin(a)) for a in (math.tau * i / 40 for i in range(41))]; K.paint(c, d, [ringp], .15, white, lift=.002, size=S, tree=on); K.paint(c, d, [[(-.66, .40, .7), (-.3, .28), (0, .25), (.3, .28), (.66, .40, .7)], [(-.44, .02), (0, .02), (.44, .02)], [(-.32, .26), (-.33, -.1), (-.36, -.60)], [(.32, .26), (.33, -.1), (.36, -.60)]], .17, white, lift=.0022, size=S, tree=on)
    # a scarf around the throat, knotted on the nape, with two long ends in the wind
    n = V(*X(0, .048, .158)); up = V(0, -.22, 1)
    for h, w, l, p, col in ((0, .050, .002, .016, sun), (.030, .034, .000, .012, "C#b8641a")):
        K.band(n + V(0, h, 0) * k, up, w * k, l * k, col, puff=p * k, cap=.165 * k)
    a = K.out(n, up.normalized(), .016 * k); m.ball(a, (.030 * k, .024 * k, .024 * k), "chest", sun, n=16, m=11)
    for q, L, z in ((1, .30, .15), (-1, .23, .07)):
        K.ribbon([(a + V(q * (.03 * t + .035 * math.sin(t * 5.2)), -.015 - L * t, .010 + z * math.sin(t * 1.9) + .026 * math.sin(t * 7.5 + q)) * k, (.014 + .030 * smooth(t * 1.8) - .010 * max(0, t - .85) / .15) * k, V(1, 0, .35 * math.sin(t * 6 + q))) for t in (i / 14 for i in range(15))], "chest", sun)
    # wrapped wrists, and a sickle in the right hand
    for sd in "LR":
        p, t = b.bones["armB" + sd][1:]; ax = (t - p).normalized(); u = Vector((1, 0, 0)).cross(ax).normalized()
        for j in range(3):
            K.band(p.lerp(t, .25 + .24 * j), u, .017 * k, .003 * k, "C#d9cdb4" if j % 2 else "C#bfb08e")
    h = V(*X(-.146, .140, .030)); w = "armBR"; ax = V(-.30, .95, .10).normalized(); up2 = V(-.35, 0, 1).normalized(); up2 = (up2 - ax * ax.dot(up2)).normalized()
    m.loft([(h - ax * .075 * k, .0085 * k, .0085 * k, w), (h + ax * .115 * k, .0085 * k, .0085 * k, w)], "D#4a2c1c", n=10, hint=up2)
    for i in range(5):
        m.loft([(h - ax * (.060 - i * .020) * k, .0102 * k, .0102 * k, w), (h - ax * (.050 - i * .020) * k, .0102 * k, .0102 * k, w)], "C#b8322a", n=10, hint=up2)
    o = h + ax * .110 * k; pts = [(o + ax * (.020 * math.sin(t * 2.6)) * k + up2 * .165 * t * k - ax * .080 * t * t * k, (.021 * (1 - t) ** .6 + .0005) * k) for t in (i / 10 for i in range(11))]
    m.loft([(p, r_, .0030 * k, w) for p, r_ in pts], ["M#3c4048"] * 1 + ["M#c3c9d2"] * 9, n=8, hint=ax)
    m.ball(o, (.014 * k, .014 * k, .014 * k), w, "M#b8924a", n=10, m=7)
    p = V(*X(-.060, -.120, .215)); gourd(m, K.out(V(*X(0, -.05, .12)), V(-.85, -.65, .35).normalized(), .022 * k) + V(0, 0, .035 * k), {"hips": 1.}, s=.95 * k, cord="C#e08a1e")


def hare_gear(K, b):
    k = K.k; X = b.X; m = K.m; night, brass, wrap = "L#1d2130", "M#c99a45", ("C#d9cdb4", "C#bfb08e"); fwd = V(0, 1, 0)
    K.glare(X(.046, .135, .664), (.62, .78, .08), .0350 * k, .0215 * k, "#f0321e", tilt=.48, ink="X#0d0a10", lid=.38, size=.80, brow="X#2a3350")
    # a sleeveless coat of dark leather, open at the throat, with a chain along its hem
    rows = [(V(*X(0, f, u)), e, r_) for f, u, e, r_ in ((.046, .528, .006, .074), (.038, .500, .006, .088), (.024, .455, .006, .098), (.000, .405, .006, .100), (-.025, .360, .007, .108), (-.050, .318, .012, .120), (-.064, .286, .020, .134))]
    G = K.coat([(c, .10 + .42 * (1 - j / 6) ** 2.4, e, V(0, -1, 0), r_) for j, (c, e, r_) in enumerate(rows)], night, "M#6a707c", lift=.008, thick=.0060, pattern=lambda u, v: brass if abs(abs(u) - .90) < .018 else "L#11131d" if int(v * 7 + abs(u) * 3) % 2 else night)
    for i in range(1, len(G[-1]) - 1, 3 if K.lite else 2):
        p, d, w = G[-1][i]; tube(m, [(p + V(0, 0, -.010 * k) + (V(0, 0, 1) * math.cos(a) * .0120 + d.cross(V(0, 0, 1)) * math.sin(a) * .0085) * k, w) for a in (math.tau * j / 10 for j in range(10))], .0026 * k, "M#aeb4be", n=5, closed=True)
    # the moon on its back, and a shoulder plate
    d = V(0, -1, .32).normalized(); c = K.out(V(*X(0, 0, .420)), d); arc = [(math.cos(a) * .9, math.sin(a) * .9, math.sin((a + .9) / (math.pi + 1.8) * math.pi) * 1.0 + .06) for a in (lerp(-.9, math.pi + .9, i / 22) for i in range(23))]
    K.paint(c, d, [[(y, -x, t) for x, y, t in arc]], .42, brass, lift=.002, size=.050 * k, tree=K.over(G)); K.paint(c, d, [[(-.02, 0), (.42, 0)], [(.2, -.22), (.2, .22)]], .20, "M#d8dde4", lift=.002, size=.050 * k, tree=K.over(G))
    K.band(V(*X(0, -.030, .345)), fwd, .034 * k, .020 * k, "C#a3281f", "C#7c1b16", cap=.125 * k); p = K.out(V(*X(0, -.03, .345)), V(.45, 1, 0).normalized(), .026 * k); m.ball(p, (.020 * k, .014 * k, .018 * k), K.wt(p), "C#a3281f", n=12, m=8)
    for s_, L in ((.012, .13), (-.010, .10)):
        m.strip([(p, V(0, 1, .1)), (p + V(s_, .012, -.05) * k, V(0, 1, .1)), (p + V(s_ * 2.4, .008, -L) * k, V(0, 1, 0))], .028 * k, "hips", "C#a3281f", thick=.004)
    a, t = b.bones["armAL"][1:]
    for j, (x, r_) in enumerate(((.16, .056), (.40, .051), (.62, .046))):  # three plates, one over the other
        ax = (t - a).normalized(); K.plate(a.lerp(t, x), V(1, 0, .9), 1.05, .052 * k, (.016 - .002 * j) * k, "M#434956", brass, bulge=.006 * k, nu=12, nv=5, side=tuple(ax.cross(V(1, 0, .9)).normalized()))
    for bn, lo, n in (("armBL", .20, 4), ("armBR", .20, 4), ("legBL", .30, 5), ("legBR", .30, 5)):
        a, t = b.bones[bn][1:]; ax = (t - a).normalized(); u = ax.orthogonal().normalized()
        for j in range(n):
            K.band(a.lerp(t, lo + .13 * j), u, .020 * k, .0036 * k, wrap[j % 2], side=tuple(ax.cross(u)))
    n0, n1 = b.bones["neck"][1:]; K.band(n0.lerp(n1, .35), V(0, 1, -.3), .036 * k, .006 * k, "C#a3281f", puff=.016 * k)
    for e0, e1 in ((.30, 0), (.52, 1)):  # rings in the left ear
        a, t = b.bones["earL"][1:]; p = a.lerp(t, e0 + .35) + V(.036, 0, 0) * k; tube(m, [(p + (V(1, 0, 0) * math.cos(q) + V(0, .5, .85) * math.sin(q)) * .017 * k, "earL") for q in (math.tau * i / 16 for i in range(16))], .0042 * k, brass, n=6, closed=True)
    # the blade: broad, dark, with one bright edge. It rests on the right shoulder
    h = V(*X(-.147, .150, .384)); w = "blade"; ax = V(-.10, -.52, .85).normalized(); wide = V(0, .85, .52); wide = (wide - ax * ax.dot(wide)).normalized(); flat = ax.cross(wide); b.bone("blade", "armBR", (h.x, -h.y, h.z), tuple((lambda q: (q.x, -q.y, q.z))(h + ax * .3)), .0001)
    m.loft([(h + ax * x * k, .0125 * k, .0105 * k, w) for x in (-.105, .075)], "L#2a1c18", n=12, hint=wide)
    for j in range(8):
        m.loft([(h + ax * (-.098 + j * .021) * k, .0145 * k, .0122 * k, w), (h + ax * (-.086 + j * .021) * k, .0145 * k, .0122 * k, w)], wrap[j % 2], n=12, hint=wide)
    m.loft([(h - ax * x * k, r_ * k, r_ * k, w) for x, r_ in ((.103, .010), (.108, .020), (.124, .020), (.130, .010))], brass, n=12, hint=wide)
    out = [(.078, .024, -.022), (.092, .052, -.030), (.130, .070, -.034), (.25, .080, -.036), (.40, .094, -.036), (.52, .108, -.034), (.62, .110, -.022), (.70, .092, .010), (.755, .058, .040)]  # along the blade: edge, back
    rows = []
    for x, e, bk in out:
        P = [(bk, .0), (bk + .003, .0075), (lerp(bk, e, .58), .0068), (lerp(bk, e, .80), .0040), (e, .0002), (lerp(bk, e, .80), -.0040), (lerp(bk, e, .58), -.0068), (bk + .003, -.0075)]; rows.append([m.vert(h + (ax * x + wide * y + flat * z) * k, w) for y, z in P])
    tone = ["M#23262e", "M#30343e", "M#8d949f", "M#e4e8ee", "M#e4e8ee", "M#8d949f", "M#30343e", "M#23262e"]
    for r0, r1 in zip(rows, rows[1:]):
        for i in range(8):
            m.face((r0[i], r0[(i + 1) % 8], r1[(i + 1) % 8], r1[i]), tone[i])
    m.face(tuple(rows[0][::-1]), "M#23262e"); m.face(tuple(rows[-1]), "M#8d949f")
    for x in (.16, .22, .28):  # three holes with rings
        for q in (1, -1):
            o = h + (ax * x - wide * .014 + flat * q * .0082) * k; m.loft([(o - flat * q * .002, .0095 * k, .0095 * k, w), (o + flat * q * .0006 * k, .0095 * k, .0095 * k, w)], brass, n=14, hint=wide)
    K.m.loft([(h + ax * x * k, r_ * k, r_ * .7 * k, w) for x, r_ in ((.070, .018), (.074, .032), (.084, .032), (.088, .018))], brass, n=16, hint=wide)


def lion_gear(K, b):
    k = K.k; gold, red = "M#d8a63e", "C#a81f1c"; n0, n1 = b.bones["neck"][1:]
    K.glare(b.H(.0420, .458, .636), (.56, .82, .06), .0440 * k, .0250 * k, "#12c4a6", tilt=.42, lid=.36, ink="X#0b0a10", size=.84, brow="X#d8a63e")
    G = K.coat([(V(*b.B(0, f, .40)), 1.45, e) for f, e in ((-.235, .006), (-.16, .002), (-.08, 0), (.00, 0), (.075, .004))], red, gold, lift=.012, thick=.0070, pattern=lambda u, v: "M#d8a63e" if abs(abs(u) - .78) < .03 or abs(math.hypot(u * 2.1, (v - .5) * 1.6) - .50) < .07 else "C#223a6e" if abs(u) > .81 else "C#c9402a" if math.hypot(u * 2.1, (v - .5) * 1.6) < .43 else red)
    for j in (0, -1):
        for i in (1, -2):
            p, d, w = G[j][i]; tassel(K.m, p + d * .005, w, "C#d8a63e", s=1.2 * k)
    for f in (-.17, .02):
        K.band(V(*b.B(0, f, .39)), V(0, 0, 1), .024 * k, .009 * k, "C#223a6e", "M#8a6426", a0=1.55, a1=math.tau - 1.55)
    # a rope as thick as an arm around the chest, with a bow and one great bell
    c = V(*b.B(0, .185, .420)); up = V(0, .80, -.62); K.rope(c, up, .012 * k, .0200 * k, red, "C#d8a63e"); p, d = K.ring(c, up, .036 * k, n=24)[0]; p = p + d * .010 * k
    for q in (1, -1):
        m = K.m; tube(m, [(p + V(q * (.012 + .040 * math.sin(a / 2) ** 2 * 1.6) , .006, .026 * math.sin(a)) * k, K.wt(p)) for a in (math.tau * i / 14 for i in range(14))], .0085 * k, red, n=7, closed=True); tassel(m, p + V(q * .030, .006, -.028) * k, K.wt(p), red, s=1.25 * k)
    K.bell(p + V(0, .012, -.012) * k, .036 * k)
    for sd in "LR":
        for bn, t0 in (("armB", .60), ("legC", .62)):
            a, t = b.bones[bn + sd][1:]; ax = (t - a).normalized(); u = Vector((1, 0, 0)).cross(ax).normalized(); K.band(a.lerp(t, t0), u, .026 * k, .006 * k, gold, "M#8a6426")
    for i in range(5):  # a gold ring at the root of every tail
        a, t = b.bones[f"fan{i}_0"][1:]; ax = (t - a).normalized(); u = ax.orthogonal().normalized(); K.band(a.lerp(t, .50), u, .020 * k, .003 * k, gold, "M#8a6426", side=tuple(ax.cross(u)), cap=.040 * k)


def turtle_gear(K, b):
    k = K.k; X = b.X; K.glare(X(.036, .312, .196), (.74, .62, .16), .0235 * k, .0125 * k, "#ffc83a", tilt=.40, lid=.36, ink="X#06100f", size=.90)
    for q in (1, -1):  # the brows and the beard of a very old man
        a = V(*X(.030 * q, .322, .212)); K.m.spike(a, a + V(q * .055, -.052, -.010) * k, .0085 * k, "head", "H#f2f0ea", bend=V(q * .012, 0, .022), thick=.6, n=7, segs=7)
    for i in range(7):
        x = (i - 3) / 3; a = V(*X(.022 * x, .322 - .010 * abs(x), .142)); K.m.spike(a, a + V(.022 * x, .010, -.082 + .026 * abs(x)) * k, .0085 * k, "jaw" if "jaw" in b.bones else "head", "H#f2f0ea", bend=V(.004 * x, .012, 0), thick=.7, n=6, segs=6)
    for i in range(9 if not K.lite else 5):  # jade grows out of the shell
        r_ = random.Random(i * 7 + 3); a = r_.uniform(1.0, math.tau - 1.0) if i else math.pi; d = V(math.sin(a) * .8, math.cos(a) * .9, .62).normalized(); o = K.out(V(*X(0, -.02, .12)), d, -.010 * k)
        for j in range(3):
            e = (d + V(r_.uniform(-.5, .5), r_.uniform(-.5, .5), r_.uniform(0, .4))).normalized(); L = r_.uniform(.040, .085) * k * (1 if j else 1.3); K.m.loft([(o + e * L * t, w_ * k, w_ * k, "chest") for t, w_ in ((0, .010), (.70, .0085), (1, .0006))], "E#1f9c86", n=5, hint=V(0, 0, 1) if abs(e.z) < .9 else V(1, 0, 0))
    w = {"chest": .5, "hips": .5}; m = K.m
    c = V(*X(0, -.02, .128)); fw = V(0, 1, 0); R = K.ring(c, fw, .010 * k, n=36, side=(1, 0, 0)); P = [(p, w) for p, _ in R]  # a rope around the rim of the shell
    tube(m, P, .0095 * k, "C#d8c69a", n=6, closed=True) if K.lite else rope(m, P, .0105 * k, "C#d8c69a", closed=True)
    for i, s in ((4, 1), (9, 2), (14, 3), (22, 4), (27, 5), (32, 6)):
        p, d = R[i]; charm(m, p + d * .008 * k, d, w, L=.066 * k, width=.026 * k, seed=s, curl=.004 * k)
    top = K.out(V(*X(0, -.03, .12)), V(0, 0, 1)); s = k * .92  # a stone lantern stands on the shell, and it is lit
    def slab(z0, z1, r0, r1, col, n=6):
        m.loft([(top + V(0, 0, z0 * s), r0 * s, r0 * s, w), (top + V(0, 0, z1 * s), r1 * s, r1 * s, w)], col, n=n, caps=(True, True), hint=V(1, 0, 0))
    st, dk = "X#8b8f88", "X#6d726c"
    slab(-.012, .012, .052, .048, dk); slab(.012, .046, .020, .017, st, 10); slab(.046, .058, .040, .044, st); slab(.060, .100, .024, .024, "E#ffb84d")
    for i in range(6):
        a = math.tau * (i + .0) / 6; p = top + V(math.sin(a + math.pi / 2) * .030 * s, math.cos(a + math.pi / 2) * .030 * s, 0); m.loft([(p + V(0, 0, .058 * s), .0062 * s, .0062 * s, w), (p + V(0, 0, .102 * s), .0062 * s, .0062 * s, w)], st, n=5, hint=V(1, 0, 0))
    m.loft([(top + V(0, 0, z * s), r * s, r * s, w) for z, r in ((.100, .046), (.106, .062), (.112, .060), (.128, .034), (.142, .014))], dk, n=6, caps=(True, True), hint=V(1, 0, 0)); m.ball(top + V(0, 0, .152 * s), (.012 * s, .012 * s, .014 * s), w, st, n=10, m=7)


def crow_gear(K, b):
    k = K.k; X = b.X; H = b.H; m = K.m; K.glare(H(.0300, .094, .352), (.86, .48, .12), .0165 * k, .0092 * k, "#ff2a1e", tilt=.40, lid=.36, ink="X#050508", size=.90)
    t0 = V(*H(0, .066, .372)); up_ = V(0, .16, 1).normalized(); prof = ((.052, .001), (.050, .010), (.030, .040), (.010, .074), (-.004, .098), (-.010, .100), (.006, .072), (.024, .042))  # a wide hat of straw
    m.loft([(t0 + up_ * z * k, r_ * k, r_ * k, "head") for z, r_ in prof], ["W#c9a45c", "W#d8b46a", "W#c9a45c", "W#d8b46a", "W#8f6a34", "W#6a4c24", "W#5a3f1e"], n=18 if K.lite else 36, caps=(True, False)); tube(m, [(t0 + (up_ * .016 + V(math.cos(a), math.sin(a), 0) * .056) * k, "head") for a in (math.tau * i / 24 for i in range(24))], .0050 * k, "C#b3201a", n=6, closed=True)
    for a, sd_ in ((1.9, 1), (-1.9, 2), (2.7, 3), (-2.7, 4)):
        d = V(math.sin(a), math.cos(a), 0); charm(m, t0 + (d * .098 - up_ * .004) * k, d, "head", L=.058 * k, width=.018 * k, seed=sd_, curl=.003 * k)
    for q in (1, -1):  # a hanging cord
        tube(m, [(t0 + V(q * .062, .006, -.002 - .062 * t + 0) * k + V(-q * .040 * t * t, .004 * t, 0) * k, "head") for t in (i / 6 for i in range(7))], .0028 * k, "C#b3201a", n=5)
    c = V(*X(0, .057, .285)); up = V(0, 1, -.28)
    K.band(c, up, .030 * k, .009 * k, "C#6e1a2a", puff=.013 * k); K.band(c - V(0, .002, .020) * k, up, .024 * k, .013 * k, "C#551320", puff=.010 * k)
    for i, (p, d) in enumerate(K.ring(c - V(0, 0, .030) * k, up, .016 * k, n=20)):
        if i in (0, 1, 2, 18, 19):  # a string of old coins
            w = K.wt(p); q = p - V(0, 0, .010 * k); m = K.m; s = V(0, 0, 1).cross(d).normalized(); m.loft([(q - d * .0012, .0095 * k, .0095 * k, w), (q + d * .0014, .0095 * k, .0095 * k, w)], "M#c99a45", n=14, caps=(True, True), hint=s); stud(m, q + d * .0014, d, w, r=.0034 * k, col="X#1a120a")
    for sd, q in (("L", 1), ("R", -1)):
        for j in range(3):
            K.m.loft([(V(*X(.040 * q, .001, .046 + .011 * j)), .0074 * k, .0074 * k, "leg" + sd), (V(*X(.040 * q, .001, .055 + .011 * j)), .0074 * k, .0074 * k, "leg" + sd)], "C#d9cdb4" if j % 2 else "C#b9ab8e", n=8)


def owl_gear(K, b):
    k = K.k; X = b.X; H = b.H; m = K.m; K.glare(H(.0215, .100, .347), (.36, .93, .02), .0265 * k, .0225 * k, "#ffb01e", tilt=.26, lid=.40, pupil="round", ink="X#140a14", size=.98)
    G = K.coat([(V(*X(0, f, u)), o, e, V(0, -1, 0)) for f, u, o, e in ((.050, .268, .62, .010), (.038, .244, .50, .008), (.020, .215, .42, .008), (.000, .186, .40, .010), (-.014, .165, .42, .014))], "C#1f4e5a", "M#d8a63e", lift=.008, thick=.0042, pattern=lambda u, v: "M#d8a63e" if abs(abs(u) - .86) < .02 else "C#2f7078" if tri(u * 6) + tri(v * 2.5) > 1.62 else "C#1f4e5a")
    for q in (1, -1):  # round glasses pushed down the beak
        c0 = K.out(V(*H(.022 * q, .06, .340)), V(.10 * q, 1, 0).normalized(), .012 * k) ; tube(m, [(c0 + V(math.cos(a) * .0215, .002 - .006 * abs(math.cos(a)), math.sin(a) * .0195 - .004) * k, "head") for a in (math.tau * i / 22 for i in range(22))], .0021 * k, "M#d8a63e", n=6, closed=True)
    c = V(*X(0, .052, .272)); up = V(0, 1, -.35); R = K.ring(c, up, .012 * k, n=26)
    for i, (p, d) in enumerate(R):  # a scholar's beads
        big = i in (0, 7, 19); K.m.ball(p, [(.0125 if big else .0090) * k] * 3, K.wt(p), "M#b8924a" if big else "D#5b2d1c", n=10, m=7)
    p, d = R[0]; tassel(K.m, p + d * .003 - V(0, 0, .010 * k), K.wt(p), "C#2f5d62", s=1.15 * k)
    p = K.out(V(*X(0, .0, .215)), V(0, -1, .35).normalized(), .024 * k); K.scroll(p, .050 * k, .017 * k, {"chest": 1.}, "W#e6d6ab", tie="C#2f5d62")


GEAR = dict(hare=hare_gear, lion=lion_gear, cat=cat_gear, fox=fox_gear, wolf=wolf_gear, dragon=dragon_gear, toad=toad_gear, turtle=turtle_gear, crow=crow_gear, owl=owl_gear)
SIZE = dict(hare=1.22, lion=1.34, cat=.98, fox=1.16, wolf=1.55, dragon=.92, toad=1.45, turtle=1.35, crow=1.35, owl=1.45)


ALL = dict(hare=hare, lion=lion, cat=cat, fox=fox, wolf=wolf, dragon=dragon, toad=toad, turtle=turtle, crow=crow, owl=owl)

if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    out, names = args[0], args[1:] or list(ALL)
    os.makedirs(os.path.join(out, "lite"), exist_ok=True)
    for n in names:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        for lite in (False, True):
            parts, head = ALL[n]().finish(lite)
            size = write(os.path.join(out, *(["lite"] if lite else []), f"pet_{n}.bin"), parts, head)
            print("PET", n, "lite" if lite else "full", {p["name"]: len(p["idx"]) // 3 for p in parts}, len(head["bones"]), "bones", size // 1024, "KB", flush=True)
