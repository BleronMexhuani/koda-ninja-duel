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
        out, uv, order = [], [], list(self.bones)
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
            for e, r, _, sunk, *_ in self.eyes:  # dark skin around the eye, and no fur in front of it
                g = (Vector(p) - e).length / r
                c = mixc((.012, .010, .009), c, smooth((g - .95) / .5))
                if sunk is not None:
                    bare = min(bare, smooth((g - 1.25) / 1.5))
            if len(self.hard.v) > first:  # hair lies flat under what they wear
                bare = min(bare, .10 + .90 * smooth((worn.find(Vector(p))[2] - .016 * self.kk) / (.045 * self.kk)))
            shade = lerp(.42, 1, 1 - hit / max(tot, 1e-6))
            out.append((i, {"S": 1, "V": 17, "K": 11, "X": 13, "E": 8, "F": 14, "C": 0}[slot], np.array(c) * shade))
            uv.append((max(0., min(1., self.fur(q, nn) * bare)), 0))
        wt = [sorted(((float(w), ix[j]) for j, w in enumerate(r) if w > .004), reverse=True)[:4] for r in W]
        parts = [dict(name="body", co=P, no=no, wt=wt, out=out, idx=[i for t in T for i in t], uv=np.array(uv))]
        for nm, m in (("hard", self.hard), ("wings", self.wings), ("folded", self.folded)):
            if not m.v:
                continue
            b = bake(m, nm, skinned=False, ao=False)
            b["wt"] = [sorted(((x, order.index(k)) for k, x in w.items()), reverse=True)[:4] for w in m.w]
            parts.append(b)
        up = lambda v: [round(v.x, 4), round(v.z, 4), round(-v.y, 4)]
        return parts, {"bones": [[b, p, *up(a)] for b, (p, a, t) in self.bones.items()]}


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
    k, legs, body, neck, hs = 1.20, .76, .92, .66, 1.24  # low on its legs, short in the neck, long in the tail
    b = quad("fox", k, body=body, legs=legs, girth=.90, head=hs, muzzle=.80, snout=.92, neck=neck, ears=(.044, .368, .682, .064, .352, .815, .038),
             tail=[((0, -.33, .42), .028), ((0, -.43, .425), .054), ((0, -.54, .405), .078), ((0, -.65, .385), .085), ((0, -.75, .40), .062), ((0, -.83, .435), .013)])
    H = b.H; dl = .37 * (legs - 1); hx, hu = .20 * body + .16 * neck, .42 + dl + .20 * neck
    b.eye(H(.036, .452, .635), .0205 * k, (.60, .78, .16), "#4db4d6", squash=.52, big=.6, sunk=.55, lid="S#c9d3de", frown=.38, cover=58)
    white, tip, inner = C("#eef2f7"), C("#8fb0cc"), C("#d79a9a")

    def places(p):
        q = [v / k for v in p]
        return q, (abs(q[0]) / hs, (q[1] - hx) / hs + .36, (q[2] - hu) / hs + .62), q[2] - dl  # body, head and height above shorter legs

    def colour(p, n):
        c = mixc(white, C("#cfdbe8"), .5 + .7 * N(p, 9))
        q, h, up = places(p)
        if q[1] < -.70:
            c = mixc(c, tip, (-.70 - q[1]) / .07)
        if h[1] > .28 and h[2] > .72 and n[1] > .35:
            c = mixc(c, inner, .8)
        elif h[1] > .28 and h[2] > .775:
            c = mixc(c, tip, (h[2] - .775) / .03)
        if q[2] < .10 and q[1] > -.45:
            c = mixc(c, tip, .85 * (1 - q[2] / .10))
        return c, "V"

    def fur(p, n):
        q, h, up = places(p)
        l = .34 + .62 * smooth((-q[1] - .38) / .15) + .42 * smooth((q[1] - .14) / .1) * smooth((.56 - up) / .06) * smooth((up - .33) / .06)
        if h[1] > .33 and h[2] > .54:
            l = .13 + .58 * smooth((h[0] - .035) / .03) * smooth((.645 - h[2]) / .04) * smooth((.46 - h[1]) / .05)
        if h[1] > .47 and h[2] > .54:
            l = .05
        if q[2] < .13 and q[1] > -.40:
            l = .10
        return l
    b.colour, b.fur = colour, fur
    return b


def cat():
    k = .86
    b = quad("cat", k, body=.82, legs=.82, girth=.98, head=1.26, muzzle=.28, snout=1.05, neck=.86, ears=(.047, .385, .682, .066, .388, .765, .036),
             tail=[((0, -.33, .42), .022), ((0, -.43, .43), .024), ((0, -.53, .46), .024), ((0, -.60, .52), .024), ((0, -.63, .60), .023), ((0, -.60, .67), .010)])
    H = b.H
    b.blob(H(.018, .497, .594), [.021 * k, .020 * k, .018 * k])  # whisker pads
    b.blob(H(0, .490, .578), [.020 * k, .022 * k, .014 * k])
    b.eye(H(.036, .447, .630), .0250 * k, (.46, .88, .10), "#d8a52c", squash=.42, big=.6, sunk=.62, lid="S#3c3e45", frown=.30, cover=56)
    ash, dark, pale = C("#5c5e66"), C("#25262b"), C("#b9babf")

    def colour(p, n):
        q = [v / k for v in p]
        stripe = math.sin(q[1] * 62 + 2.4 * N(q, 7) + abs(q[0]) * 9) if q[2] < .52 else math.sin(q[0] * 130)
        c = mixc(ash, dark, smooth((stripe - .15) * 1.7) * .85)
        if q[1] < -.32:
            c = mixc(ash, dark, .5 + .5 * math.sin((q[2] + q[1] * .8) * 70))
        belly = smooth((-n[2] - .1) * 1.6) * smooth((.42 - q[2]) / .1)
        c = mixc(c, pale, max(belly, smooth((q[1] - .325) / .05) * smooth((.52 - q[2]) / .06)))
        if q[2] < .045:
            c = pale
        h = Vector(H(0, .497, .588)); g = (Vector(p) - h).length / k
        c = mixc(pale, c, (g - .022) / .02)
        if q[2] > .60 and abs(q[0]) > .035 and n[1] > .45 and q[1] < .36:
            c = mixc(c, C("#c98d88"), .8)
        return mixc(c, C("#8a8b92"), .18 + .3 * N(q, 24)), "V"

    def fur(p, n):
        q = [v / k for v in p]
        l = .22 + .12 * smooth((q[1] - .2) / .1)
        if q[1] > .27 and q[2] > .47:
            l = .10 + .16 * smooth((abs(q[0]) - .05) / .03)
        if q[1] > .385 and q[2] > .47:
            l = .05
        return .09 if q[2] < .12 and q[1] > -.33 else l
    b.colour, b.fur = colour, fur
    for q in (1, -1):  # whiskers
        for j in range(3):
            a = V(*H(.026 * q, .502, .598 - j * .007))
            b.hard.spike(a, a + V(q * .085 * k, .004, (.012 - j * .013) * k), .0009, "head", "W#e8e8ea", bend=V(0, .012, .004), n=4, segs=4)
    return b


def wolf():
    k = 1.55
    b = quad("wolf", k, body=.90, legs=.90, girth=1.20, head=1.20, muzzle=.98, snout=1.32, neck=.86, ears=(.043, .372, .684, .055, .362, .765, .029),
             tail=[((0, -.33, .42), .028), ((0, -.40, .40), .042), ((0, -.46, .345), .052), ((0, -.505, .28), .052), ((0, -.53, .215), .036), ((0, -.54, .165), .010)])
    H = b.H
    b.eye(H(.034, .455, .634), .0172 * k, (.56, .81, .16), "#e8b63c", squash=.85, big=.45, sunk=.46, lid="S#2f3238", frown=.80, cover=74)
    legs, body, neck, hs = .90, .90, .86, 1.20; dl = .37 * (legs - 1); hx, hu = .20 * body + .16 * neck, .42 + dl + .20 * neck

    def rest(p):  # the same spot on a wolf of plain proportions
        q = [v / k for v in p]; h = (q[0] / hs, (q[1] - hx) / hs + .342, (q[2] - hu) / hs + .600)
        return h if h[1] > .29 and h[2] > .50 else (q[0], q[1] / body if q[1] > -.33 * body else q[1] - .33 * (body - 1), q[2] / legs if q[2] < .3 else q[2] - dl)
    grey, dark, pale = C("#777b80"), C("#2f3238"), C("#d9d6cf")

    def colour(p, n):
        q = rest(p)
        saddle = smooth((n[2] + .15) * 1.2) * (1 if q[2] < .60 else .5)
        c = mixc(grey, dark, saddle * (.65 + .5 * N(q, 8)))
        c = mixc(c, pale, smooth((-n[2] - .05) * 1.5) * .9)
        if q[2] < .27:
            c = mixc(c, C("#b3aea4"), .8)
        if q[1] < -.47 and q[2] < .25:
            c = mixc(c, dark, .85)
        if q[1] > .34 and q[2] > .50:  # pale cheeks and brows, dark bridge
            c = mixc(c, pale, smooth((abs(q[0]) - .030) / .02) * smooth((.625 - q[2]) / .02) * .95)
            c = mixc(c, dark, .55 * smooth((.020 - abs(q[0])) / .012) * smooth((n[2] - .3) * 3))
        if q[2] > .675 and n[1] > .4:
            c = mixc(c, C("#c8a59a"), .6)
        return mixc(c, C("#a4a5a4"), .15 + .3 * N(q, 26)), "V"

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
    b = quad("dragon", k, body=.94, legs=.86, girth=.92, head=1.0, muzzle=.80, snout=1.42, neck=1.25, ears=(.040, .345, .665, .060, .27, .720, .014), tris=7000, lite=2600,
             tail=[((0, -.33, .41), .052), ((0, -.46, .36), .038), ((0, -.59, .31), .029), ((0, -.72, .29), .021), ((0, -.85, .33), .013), ((0, -.94, .40), .005)])
    H, B, X = b.H, b.B, b.X
    b.blob(H(.034, .452, .652), [.018 * k, .024 * k, .014 * k])  # brow ridge
    b.eye(H(.040, .455, .632), .0165 * k, (.74, .64, .16), "#ffb52e", squash=.32, big=.62, sunk=.42, lid="S#5c1a12", frown=.80, cover=64)
    red, deep, gold = C("#a8321c"), C("#3a100d"), C("#e0a040")

    def colour(p, n):
        q = [v / k for v in p]
        c = mixc(red, deep, smooth((n[2] + .1) * 1.1) * .8 + .35 * N(q, 14))
        belly = smooth((-n[2] - .25) * 2.2) + smooth((n[1] - .45) * 2.5) * smooth((.62 - q[2]) / .06) * (q[1] > .15)
        return mixc(c, mixc(gold, C("#9a5a22"), .5 + .5 * math.sin(q[1] * 150 + q[2] * 150)), belly), "V"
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
    b.eye(X(.076, .108, .240), .0275 * k, (.80, .56, .20), "#e0a92e", big=.6, squash=1.6)
    moss, dark, pale = C("#5d6a2e"), C("#23291a"), C("#cfc58e")
    warts = [Vector((random.Random(i).uniform(-.13, .13), random.Random(i + 99).uniform(-.15, .10), 0)) for i in range(46)]

    def wart(q):
        return max((smooth(1 - math.hypot(q[0] - w.x, q[1] - w.y) / (.010 + .006 * (i % 3))) for i, w in enumerate(warts)), default=0) if q[2] > .11 else 0

    def colour(p, n):
        q = [v / k for v in p]
        c = mixc(moss, dark, smooth((N(q, 11) - .05) * 5) * .85)
        c = mixc(c, C("#a07a3a"), wart(q) * .75)
        return mixc(c, pale, smooth((-n[2] - .05) * 1.8) * smooth((.19 - q[2]) / .05)), "V"
    b.colour, b.bump = colour, lambda p, n: (.0055 * k * wart((p[0] / k, -p[1] / k, p[2] / k)) + .0022 * k * N(p, 42)) * smooth(n[2] * 2 + .6)
    b.hard.tint = {}
    pts = []
    for i in range(17):  # the line of the mouth
        a = lerp(-1.25, 1.25, i / 16); pts.append((V(*X(math.sin(a) * .100, .098 + math.cos(a) * .112, .163 - .010 * math.cos(a * 1.6))), V(math.sin(a), math.cos(a), 0)))
    b.hard.strip(pts, .0045 * k, "head", "X#1c160c", thick=.0012)
    return b


def turtle():
    k = 1.35
    b = low("turtle", k, tris=7000, lite=2800); X = b.X; r = lambda a, c=None: (a * k, (c or a) * k)
    b.vol.ball(V(*X(0, -.02, .115)), (.165 * k, .205 * k, .125 * k), "x", "#888888", n=26, m=16, shape=lambda x, y, z: (x, y, z if z > 0 else z * .42))
    b.tube([(X(0, .13, .105), *r(.050, .040)), (X(0, .20, .125), *r(.040, .036)), (X(0, .255, .160), *r(.036, .036))])
    b.tube([(X(0, .232, .172), *r(.022, .022)), (X(0, .255, .180), *r(.045, .040)), (X(0, .295, .182), *r(.046, .040)), (X(0, .335, .172), *r(.034, .030)), (X(0, .357, .166), *r(.014, .014))])
    b.tubes([(X(.100, .095, .080), *r(.042, .040)), (X(.165, .125, .060), *r(.034, .034)), (X(.180, .150, .028), *r(.032, .028)), (X(.182, .170, .014), *r(.030, .013))])
    b.tubes([(X(.100, -.130, .080), *r(.042, .040)), (X(.155, -.170, .060), *r(.034, .034)), (X(.165, -.180, .028), *r(.031, .028)), (X(.168, -.160, .014), *r(.030, .013))])
    b.tube([(X(0, -.20, .080), *r(.024, .020)), (X(0, -.26, .066), *r(.012, .011)), (X(0, -.30, .060), *r(.003, .003))])
    b.bone("hips", None, X(0, -.02, .09), X(0, -.14, .10), .20 * k); b.bone("chest", "hips", X(0, -.10, .13), X(0, .08, .13), .20 * k); b.bone("neck", "chest", X(0, .155, .115), X(0, .245, .160), .050 * k); b.bone("head", "neck", X(0, .245, .172), X(0, .345, .174), .052 * k)
    b.pair("armA", "hips", X(.105, .100, .080), X(.170, .135, .050), .040 * k); b.pair("armB", "armA", X(.170, .135, .050), X(.182, .165, .012), .036 * k); b.pair("legA", "hips", X(.105, -.135, .080), X(.158, -.172, .050), .040 * k); b.pair("legB", "legA", X(.158, -.172, .050), X(.168, -.165, .012), .036 * k); b.bone("tail1", "hips", X(0, -.20, .080), X(0, -.30, .060), .022 * k)
    b.eye(X(.037, .312, .194), .0118 * k, (.86, .42, .25), "#c98b2a", big=.6)
    centres = [Vector((0, f, .24)) for f in (-.155, -.075, .01, .095)] + [Vector((s * .085, f, .205)) for s in (1, -1) for f in (-.125, -.035, .055)] + [Vector((math.sin(a) * .160, -.02 + math.cos(a) * .200, .115)) for a in (math.tau * (i + .5) / 20 for i in range(20))]

    def scute(q):
        d = sorted((Vector((q[0], q[1], q[2])) - c).length * (1 if c.z > .15 else 1.35) for c in centres)
        return d[1] - d[0], d[0]
    shell = lambda q: ((q[0] / .160) ** 2 + ((q[1] + .02) / .200) ** 2 + (max(0, q[2] - .115) / .120) ** 2) > .86 and q[2] > .088 and abs(q[0]) < .172 and -.232 < q[1] < .192
    skin, spot = C("#4d5f41"), C("#a9a35e")

    def colour(p, n):
        q = [v / k for v in p]
        if shell(q):
            e, d = scute(q)
            c = mixc(C("#5a4022"), C("#a8792f"), .5 + .5 * math.sin(d * 210))
            c = mixc(C("#17110a"), c, smooth((e - .004) / .016))
            moss = smooth((N(q, 13) + n[2] * .55 - .42) * 3.2)
            return mixc(c, mixc(C("#48602a"), C("#83973a"), .5 + N(q, 60)), moss), "V"
        c = mixc(skin, C("#2c3a29"), .5 + .9 * N(q, 26))
        return mixc(c, spot, smooth((N(q, 34, 3) - .12) * 6) * .7 + smooth(-n[2] * 1.4) * .5), "V"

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
    b = bird("crow", k); H = b.H
    b.eye(H(.0285, .093, .352), .0068 * k, (.90, .40, .12), "#b01414", big=.55)
    black, sheen = C("#121318"), C("#2a3350")
    b.colour = lambda p, n: (mixc(black, sheen, .35 + .8 * N(p, 16) + .35 * n[2]), "V")
    b.fur = lambda p, n: .20 + .22 * smooth((p[1] / k - .02) / .05) * smooth((.33 - p[2] / k) / .05) if p[1] / k < .10 or p[2] / k < .30 else .07
    b.hard.loft([(V(*H(0, .108, .343)), .0130 * k, .0135 * k, "head"), (V(*H(0, .130, .342)), .0105 * k, .0115 * k, "head"), (V(*H(0, .152, .337)), .0068 * k, .0080 * k, "head"), (V(*H(0, .172, .327)), .0012 * k, .0016 * k, "head")], "X#1b1c20", n=10)
    b.hard.loft([(V(*H(0, .108, .333)), .0110 * k, .0060 * k, "head"), (V(*H(0, .135, .329)), .0080 * k, .0045 * k, "head"), (V(*H(0, .160, .326)), .0014 * k, .0012 * k, "head")], "X#121215", n=9)
    plumes(b, k, C("#15161c"), C("#07070a"), C("#1f2330"), 1.)
    return b


def owl():
    k = 1.45
    b = bird("owl", k, girth=1.16, head=1.38, neck=1.35); H = b.H
    b.eye(H(.0215, .100, .347), .0128 * k, (.38, .92, .02), "#f0a81e", big=.62)
    cream, tan, dark = C("#efe3cc"), C("#b98a52"), C("#4a3320")
    fc = Vector(H(.020, .098, .346))

    def colour(p, n):
        q = [v / k for v in p]
        c = mixc(tan, dark, smooth((N(q, 30) - .02) * 5) * .7)
        front = smooth((n[1] - .05) * 1.8) * (q[2] < .335)
        bars = smooth((math.sin(q[2] * 260 + 2 * N(q, 20)) - .35) * 3)
        c = mixc(c, mixc(cream, tan, bars * .8), front)
        g = (Vector((abs(p[0]), p[1], p[2])) - fc).length / k  # pale discs around the eyes with a dark rim
        if q[1] > .070 and q[2] > .27:
            c = mixc(cream, mixc(dark, c, (g - .040) / .012), smooth((g - .033) / .006))
        return c, "V"
    b.colour = colour
    b.fur = lambda p, n: .30 if p[2] / k < .30 else .10
    b.hard.loft([(V(*H(0, .112, .345)), .0055 * k, .0065 * k, "head"), (V(*H(0, .128, .338)), .0055 * k, .0070 * k, "head"), (V(*H(0, .131, .322)), .0012 * k, .0016 * k, "head")], "X#3a3228", n=9)
    for q in (1, -1):  # ear tufts
        for j in range(3):
            feather(b.hard, H((.022 + j * .005) * q, .070 - j * .006, .372), H((.036 + j * .008) * q, .050 - j * .012, .412 - j * .008), .0065 * k, tan, dark, "head", n=(q * .4, 1, .2))
    plumes(b, k, C("#a5784a"), C("#5b3f28"), C("#c69c66"), 1.16, span=.92, broad=1.22, spots=.55)
    return b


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
    k = K.k; n0, n1 = b.bones["neck"][1:]; c = n0.lerp(n1, .52); up = V(0, .9, -.55)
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
    k = K.k; n0, n1 = b.bones["neck"][1:]; c = n0.lerp(n1, .30); up = V(0, .85, -.65)
    K.rope(c, up, .012 * k, .0135 * k, "C#d8c69a", "C#b8322a"); R = K.ring(c, up, .020 * k, n=24)
    for i, i2 in ((2, 1), (5, 2), (19, 3), (22, 4)):
        p, d = R[i]; K.charm(p, (d + V(0, .3, 0)).normalized(), .92 * k, seed=i2)
    p, d = R[0]; tassel(K.m, p + d * .004, K.wt(p), "C#b8322a", s=1.35 * k)
    brow(K, b.H, "C#b8322a", "M#c9ced6", "M#b8924a", studs=1, half=.50)
    a, t = b.bones["tail2"][1:]; ax = (t - a).normalized(); u = Vector((1, 0, 0)).cross(ax).normalized(); K.rope(a.lerp(t, .5), u, .006 * k, .0085 * k, "C#d8c69a", "C#b8322a")


def wolf_gear(K, b):
    k = K.k; up = V(0, 0, 1)
    lace = lambda u, v: .0024 * k * (1 if int((u + 1) * 7) % 2 else -.4)
    for j in range(5):  # rows of laced plates over the back, the front ones on top
        K.plate(V(*b.B(0, -.155 + .070 * j, .40)), up, 1.18 - .03 * abs(j - 2), .088 * k, (.010 + .0036 * j) * k, "A#7a2b22" if j % 2 else "A#8c3527", "M#b8924a", nu=26, nv=4, pattern=lace)
    for f in (-.10, .085):
        K.band(V(*b.B(0, f, .39)), up, .026 * k, .009 * k, "L#33231a", "L#1f1510", a0=1.0, a1=math.tau - 1.0)
    c = V(*b.B(0, .245, .415)); K.plate(c, V(0, 1, .10), .95, .095 * k, .016 * k, "M#4a4e57", "M#b8924a", bulge=.010 * k, nu=18, nv=8)  # breast plate
    p, d = K.ring(c, V(0, 1, .10), .032 * k, n=16)[0]; stud(K.m, p, d, K.wt(p), r=.014 * k, col="M#b8924a")
    brow(K, b.H, "C#2a3247", "M#7c828c", "M#b8924a", studs=3, half=.60)
    for sd in "LR":  # greaves
        a, t = b.bones["armB" + sd][1:]; ax = (t - a).normalized(); s = Vector((1, 0, 0)); K.plate(a.lerp(t, .42), s.cross(ax) * (1 if s.cross(ax).y < 0 else -1), 1.15, .085 * k, .005 * k, "M#4a4e57", "M#b8924a", nu=10, nv=6)


def dragon_gear(K, b):
    k = K.k; n0, n1 = b.bones["neck"][1:]; c = n0.lerp(n1, .32); up = V(0, .9, -.4)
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
    k = K.k; X = b.X; c = V(*X(0, -.035, .125)); up = V(0, 0, 1)
    K.band(c, up, .050 * k, .006 * k, "C#33506b", "C#d8c69a"); K.rope(c + V(0, .030, 0) * k, up, .008 * k, .0075 * k, "C#d8c69a")
    p = K.out(c, up, .030 * k); K.scroll(p + V(0, -.004, 0), .092 * k, .026 * k, {"chest": 1.}, "W#e6d6ab")
    K.scroll(p + V(0, -.052, -.010) * k, .070 * k, .019 * k, {"hips": .5, "chest": .5}, "C#4c6b4a")
    d = V(1, .10, .42).normalized(); q = K.out(c, d, .020 * k); gourd(K.m, q + V(.012, .0, .025) * k, K.wt(q), s=.86 * k, cord="C#b8322a")
    d = V(-1, .10, .42).normalized(); q = K.out(c, d, .018 * k); K.charm(q, V(-1, .1, .3), .9 * k, seed=5)


def turtle_gear(K, b):
    k = K.k; X = b.X; w = {"chest": .5, "hips": .5}; m = K.m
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
    k = K.k; X = b.X; c = V(*X(0, .057, .285)); up = V(0, 1, -.28)
    K.band(c, up, .030 * k, .009 * k, "C#6e1a2a", puff=.013 * k); K.band(c - V(0, .002, .020) * k, up, .024 * k, .013 * k, "C#551320", puff=.010 * k)
    for i, (p, d) in enumerate(K.ring(c - V(0, 0, .030) * k, up, .016 * k, n=20)):
        if i in (0, 1, 2, 18, 19):  # a string of old coins
            w = K.wt(p); q = p - V(0, 0, .010 * k); m = K.m; s = V(0, 0, 1).cross(d).normalized(); m.loft([(q - d * .0012, .0095 * k, .0095 * k, w), (q + d * .0014, .0095 * k, .0095 * k, w)], "M#c99a45", n=14, caps=(True, True), hint=s); stud(m, q + d * .0014, d, w, r=.0034 * k, col="X#1a120a")
    for sd, q in (("L", 1), ("R", -1)):
        for j in range(3):
            K.m.loft([(V(*X(.040 * q, .001, .046 + .011 * j)), .0074 * k, .0074 * k, "leg" + sd), (V(*X(.040 * q, .001, .055 + .011 * j)), .0074 * k, .0074 * k, "leg" + sd)], "C#d9cdb4" if j % 2 else "C#b9ab8e", n=8)


def owl_gear(K, b):
    k = K.k; X = b.X; c = V(*X(0, .052, .272)); up = V(0, 1, -.35); R = K.ring(c, up, .012 * k, n=26)
    for i, (p, d) in enumerate(R):  # a scholar's beads
        big = i in (0, 7, 19); K.m.ball(p, [(.0125 if big else .0090) * k] * 3, K.wt(p), "M#b8924a" if big else "D#5b2d1c", n=10, m=7)
    p, d = R[0]; tassel(K.m, p + d * .003 - V(0, 0, .010 * k), K.wt(p), "C#2f5d62", s=1.15 * k)
    p = K.out(V(*X(0, .0, .215)), V(0, -1, .35).normalized(), .024 * k); K.scroll(p, .050 * k, .017 * k, {"chest": 1.}, "W#e6d6ab", tie="C#2f5d62")


GEAR = dict(cat=cat_gear, fox=fox_gear, wolf=wolf_gear, dragon=dragon_gear, toad=toad_gear, turtle=turtle_gear, crow=crow_gear, owl=owl_gear)
SIZE = dict(cat=.86, fox=1.20, wolf=1.55, dragon=.92, toad=1.45, turtle=1.35, crow=1.35, owl=1.45)


ALL = dict(cat=cat, fox=fox, wolf=wolf, dragon=dragon, toad=toad, turtle=turtle, crow=crow, owl=owl)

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
