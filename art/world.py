"""The storm-shrine arena and technique props.
blender -b -P art/world.py -- <out dir> [preview.png]"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Matrix, Vector, noise
from mathutils.bvhtree import BVHTree
from rig import *

# In this file f points AWAY from the camera, so scenery sits at positive f.
def W(s, f, u):
    return Vector((s, f, u))


def mix(a, b, t):
    a = srgb(a) if isinstance(a, str) else a
    b = srgb(b) if isinstance(b, str) else b
    return tuple(lerp(x, y, t) for x, y in zip(a, b))


class Set(Mesh):
    def box(self, c, size, col, yaw=0, taper=1.0, bevel=.0):
        c = Vector(c)
        M = Matrix.Rotation(yaw, 3, "Z")
        x, y, z = (v / 2 for v in size)
        vs = []
        for sz, k in ((-1, 1), (1, taper)):
            for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                vs.append(self.vert(c + M @ Vector((sx * x * k, sy * y * k, sz * z)), "x"))
        for f in ((0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7), (3, 2, 1, 0)):
            self.face([vs[i] for i in f], col)

    def cyl(self, c, r, h, col, n=16, top=None, hint=None):
        top = r if top is None else top
        self.loft([(Vector(c), r, r, "x"), (Vector(c) + Vector((0, 0, h)), top, top, "x")], col, n=n)

    def lathe(self, prof, cols, n=72):
        """Turns (radius, height) points around the vertical axis. Profiles may fold back."""
        rows = [[self.vert(W(math.cos(math.tau * k / n) * r, math.sin(math.tau * k / n) * r, z), "x") for k in range(n)] for r, z in prof]
        for a, b, col in zip(rows, rows[1:], cols):
            for k in range(n):
                self.face([a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]], col)

    def rock(self, c, r, col, seed=0, squash=.8, n=10, m=7):
        rnd = Vector((seed * 7.3, seed * 1.7, seed * 3.1))
        def shape(x, y, z):
            k = 1 + .45 * noise.noise(Vector((x, y, z)) * 1.3 + rnd)
            return x * k, y * k, z * k * squash
        self.ball(c, (r, r, r), "x", lambda j, k: mix(col, "#ffffff", .10 if j < 2 else 0), n=n, m=m, shape=shape)

    def finish(self, name, mat, flat=False, ao=None):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        ca = me.color_attributes.new("Color", "FLOAT_COLOR", "CORNER")
        shade = ao or [1] * len(self.v)
        for poly, c in zip(me.polygons, self.c):
            poly.use_smooth = not flat
            rgba = srgb(c) if isinstance(c, str) else c
            for li, vi in zip(poly.loop_indices, poly.vertices):
                k = shade[vi]
                ca.data[li].color = (rgba[0] * k, rgba[1] * k, rgba[2] * lerp(k, 1, .12), 1)
        me.materials.append(mat)
        bpy.context.view_layer.objects.active = ob
        for o in bpy.context.selected_objects:
            o.select_set(False)
        ob.select_set(True)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.normals_make_consistent(inside=False)
        bpy.ops.object.mode_set(mode="OBJECT")
        for poly in me.polygons:  # loose paving slabs have no inside: point them up
            c = poly.center
            if -.05 < c.z < .012 and poly.normal.z < -.9 and c.xy.length < 8.44:
                poly.flip()
        return ob


def occlusion(mesh, extra=(), rays=28, dist=2.6):
    """Bakes ambient occlusion into one value per vertex by casting rays."""
    vs, fs = list(mesh.v), list(mesh.f)
    for o in extra:
        base = len(vs)
        vs += o.v
        fs += [tuple(i + base for i in f) for f in o.f]
    tree = BVHTree.FromPolygons(vs, fs)
    nrm = [Vector() for _ in mesh.v]
    for f in mesh.f:
        a, b, c = (mesh.v[i] for i in f[:3])
        n = (b - a).cross(c - a)
        for i in f:
            nrm[i] += n
    rnd = random.Random(1)
    dirs = []
    while len(dirs) < rays:
        d = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-.15, 1)))
        if .1 < d.length < 1:
            dirs.append(d.normalized())
    out = []
    for p, n in zip(mesh.v, nrm):
        n = n.normalized() if n.length > 1e-9 else Vector((0, 0, 1))
        best = 0
        for sgn in (1, -1):  # winding is not reliable yet, so take the more open side
            hit = tot = 0
            o = p + n * sgn * .012
            for d in dirs:
                if d.dot(n * sgn) < .05:
                    continue
                tot += 1
                h = tree.ray_cast(o, d, dist)
                if h[0]:
                    hit += 1 - .6 * h[3] / dist
            best = max(best, 1 - hit / tot if tot else 0)
        out.append(lerp(.42, 1.0, best ** 1.1))
    return out


STONE, STONE2, DARK, RED, RED2, GOLD, WOOD = "#8f8a94", "#a7a1a6", "#5b5665", "#c23b2c", "#8a261f", "#dca63c", "#5a3d2c"


def platform(m):
    rnd = random.Random(7)
    # Paving in rings of slightly different stones
    rings = [0, 1.5, 1.72, 3.1, 4.4, 5.7, 5.95, 7.2, 8.4]
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        thin = r1 - r0 < .3
        n = 48 if thin else max(12, int(r1 * 6))
        for k in range(n):
            g = 0 if thin else .018 / max(r1, .6)
            a0, a1 = math.tau * k / n + g + i * .13, math.tau * (k + 1) / n - g + i * .13
            col = GOLD if thin else mix(mix(STONE, STONE2, rnd.random()), "#6f7f8f", rnd.random() * .25)
            z = -.004 if thin else rnd.uniform(-.012, 0)
            ro, ri = r1 - (0 if thin else .018), r0 + (0 if thin else .018)
            seg = 3
            for j in range(seg):
                b0, b1 = lerp(a0, a1, j / seg), lerp(a0, a1, (j + 1) / seg)
                q = [m.vert(W(math.cos(b) * r, math.sin(b) * r, z), "x") for b, r in ((b0, ri), (b0, ro), (b1, ro), (b1, ri))]
                m.face(q if ri > .02 else (q[0], q[1], q[2]), col)
    m.loft([(W(0, 0, -.14), 8.46, 8.46, "x"), (W(0, 0, -.07), 8.46, 8.46, "x")], DARK, n=72)
    # Storm emblem: three commas
    for t in range(3):
        a0 = math.tau * t / 3
        pts = []
        for i in range(22):
            u = i / 21
            a, r = a0 + u * 3.4, .16 + 1.02 * u
            w = .22 * math.sin(math.pi * min(1, u * 1.05 + .08)) ** .7 * (1 - .55 * u) + .015
            pts.append((W(math.cos(a) * r, math.sin(a) * r, .010), w))
        for (p, w0), (q, w1) in zip(pts, pts[1:]):
            n0, n1 = Vector((p.x, p.y, 0)).normalized(), Vector((q.x, q.y, 0)).normalized()
            m.face([m.vert(v, "x") for v in (p - n0 * w0, p + n0 * w0, q + n1 * w1, q - n1 * w1)], "#3c4a63")
    # Kerb and steps
    m.lathe([(9.1, -.5), (9.1, .05), (9.0, .16), (8.55, .16), (8.45, .06), (8.45, -.09)], [DARK, "#77727f", "#8b8692", "#77727f", DARK])
    m.lathe([(10.1, -.9), (10.1, -.42), (10.0, -.36), (9.05, -.36)], ["#625d6c", "#77727f", "#77727f"])


def torii(m, c, s=1.0):
    c = Vector(c)
    for q in (-1, 1):
        x = q * 2.5 * s
        m.loft([(c + W(x * 1.08, 0, -.4), .30 * s, .30 * s, "x"), (c + W(x * 1.07, 0, .35 * s), .30 * s, .30 * s, "x"), (c + W(x * 1.065, 0, .36 * s), .235 * s, .235 * s, "x"), (c + W(x * .96, 0, 4.9 * s), .20 * s, .20 * s, "x")], [DARK, DARK, RED], n=16)
        m.box(c + W(x * .985, 0, 3.72 * s), (.62 * s, .56 * s, .16 * s), GOLD)
    m.box(c + W(0, 0, 3.72 * s), (6.3 * s, .24 * s, .36 * s), RED)
    m.box(c + W(0, -.02, 4.32 * s), (.62 * s, .18 * s, .86 * s), "#2b2b38")
    m.box(c + W(0, -.12, 4.32 * s), (.48 * s, .04 * s, .70 * s), GOLD)
    # Curved top beams
    for z, wd, h, d, col in ((4.95, 3.55, .30, .40, RED), (5.25, 3.95, .24, .62, "#2b2b38")):
        n = 14
        rows = []
        for i in range(n + 1):
            t = i / n * 2 - 1
            lift = .34 * abs(t) ** 2.6 * s
            rows.append([m.vert(c + W(t * wd * s, y * d / 2 * s, (z + zz * h / 2) * s + lift), "x") for y, zz in ((-1, -1), (1, -1), (1.1, 1), (-1.1, 1))])
        for a, b in zip(rows, rows[1:]):
            for k in range(4):
                m.face((a[k], b[k], b[(k + 1) % 4], a[(k + 1) % 4]), col)
        m.face(rows[0], GOLD); m.face(tuple(reversed(rows[-1])), GOLD)


def rope(m, c, s):
    """Sacred rope with paper streamers under the gate."""
    c = Vector(c)
    pts = [c + W(t * 2.3 * s, -.18, 3.45 * s - .42 * s * (1 - t * t)) for t in [i / 12 * 2 - 1 for i in range(13)]]
    m.loft([(p, .075 * s * (1 + .3 * (i % 2)), .075 * s * (1 + .3 * (i % 2)), "x") for i, p in enumerate(pts)], "#e6d3a0", n=8, hint=W(0, 1, 0))
    for i in (2, 5, 7, 10):
        p = pts[i] - W(0, 0, .06)
        for j in range(4):
            o = p + W((-.05, .06, -.03, .05)[j] * s, -.01 * j, -(.10 + j * .17) * s)
            m.box(o, (.17 * s, .012, .17 * s), "#fbf7ec")


def lantern(m, g, c, s=1.0):
    c = Vector(c)
    m.cyl(c + W(0, 0, -.45), .36 * s, .55, "#6f6a78", n=6)
    m.cyl(c + W(0, 0, .1 * s), .15 * s, .85 * s, "#8b8693", n=10, top=.13 * s)
    m.cyl(c + W(0, 0, .93 * s), .20 * s, .10 * s, "#8b8693", n=6, top=.34 * s)
    for k in range(6):
        a = math.tau * (k + .5) / 6
        m.box(c + W(math.cos(a) * .25 * s, math.sin(a) * .25 * s, 1.21 * s), (.07 * s, .07 * s, .38 * s), "#77727f", yaw=a)
    g.cyl(c + W(0, 0, 1.03 * s), .19 * s, .36 * s, "#ffc36a", n=10)
    m.loft([(c + W(0, 0, 1.40 * s), .54 * s, .54 * s, "x"), (c + W(0, 0, 1.46 * s), .52 * s, .52 * s, "x"), (c + W(0, 0, 1.70 * s), .16 * s, .16 * s, "x"), (c + W(0, 0, 1.76 * s), .10 * s, .10 * s, "x"), (c + W(0, 0, 1.90 * s), .02 * s, .02 * s, "x")], ["#6f6a78", "#8b8693", "#8b8693", GOLD], n=6)


def tree(m, c, h, seed, leaf, leaf2, lean=0.2):
    rnd = random.Random(seed)
    c = Vector(c)
    pts = [c + W(0, 0, -.5)]
    for i in range(1, 7):
        pts.append(c + W(lean * h * (i / 6) ** 1.6 + rnd.uniform(-.12, .12), rnd.uniform(-.12, .12), h * i / 6))
    m.loft([(p, .26 * h / 4 * (1 - i / 8.5), .26 * h / 4 * (1 - i / 8.5), "x") for i, p in enumerate(pts)], "#4b3428", n=9, hint=W(0, 1, 0))
    for b in range(5):
        st = pts[3 + b % 4]
        a = rnd.uniform(0, math.tau)
        en = st + W(math.cos(a) * h * .34, math.sin(a) * h * .26, h * rnd.uniform(.12, .30))
        m.spike(st, en, .09 * h / 4, "x", "#4b3428", bend=W(0, 0, -.15), thick=1, n=6)
        clump(m, en, h * rnd.uniform(.17, .24), rnd, leaf, leaf2)
    clump(m, pts[-1] + W(0, 0, .1), h * .30, rnd, leaf, leaf2)


def clump(m, c, r, rnd, leaf, leaf2):
    for _ in range(4):
        o = Vector(c) + W(rnd.uniform(-1, 1) * r, rnd.uniform(-1, 1) * r * .8, rnd.uniform(-.25, .4) * r)
        rr = r * rnd.uniform(.55, .85)
        sd = Vector((rnd.random() * 50, 0, 0))
        def shape(x, y, z):
            k = 1 + .35 * noise.noise(Vector((x, y, z)) * 2.2 + sd)
            return x * k, y * k, z * k * .68
        m.ball(o, (rr, rr, rr), "x", lambda j, k: mix(leaf2, leaf, min(1, j / 4 + rnd.random() * .25)), n=9, m=6, shape=shape)


def pine(m, c, h, seed):
    rnd = random.Random(seed)
    c = Vector(c)
    m.cyl(c + W(0, 0, -.6), .10 * h / 4, h * .6, "#43302a", n=7, top=.05 * h / 4)
    for i in range(5):
        t = i / 5
        r = h * .27 * (1 - t * .78)
        z = h * (.22 + t * .70)
        n = 9
        off = rnd.random()
        top = m.vert(c + W(0, 0, z + h * .24), "x")
        rim = [m.vert(c + W(math.cos(math.tau * (k + off) / n) * r * (1 if k % 2 else .78), math.sin(math.tau * (k + off) / n) * r * (1 if k % 2 else .78), z - (.05 if k % 2 else 0) * h), "x") for k in range(n - 1)]
        for k in range(len(rim)):
            m.face((rim[k], rim[(k + 1) % len(rim)], top), mix("#24483f", "#5e8a63", t * .8 + rnd.random() * .15))


def roof(m, c, w, d, h, col, lift=.35):
    """A hipped roof with swept-up corners."""
    c = Vector(c)
    n = 8
    rings = []
    for j, (k, z) in enumerate(((1.0, 0), (.72, .30), (.46, .62), (.30, 1.0))):
        ring = []
        for sx, sy, ex, ey in ((-1, -1, 1, -1), (1, -1, 1, 1), (1, 1, -1, 1), (-1, 1, -1, -1)):
            for i in range(n):
                t = i / n
                x, y = lerp(sx, ex, t), lerp(sy, ey, t)
                corner = abs(2 * t - 1) ** 3
                ring.append(m.vert(c + W(x * w / 2 * k, y * d / 2 * k, z * h + lift * corner * (1 - j / 3) ** 2), "x"))
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        N = len(a)
        for i in range(N):
            m.face((a[i], a[(i + 1) % N], b[(i + 1) % N], b[i]), col if (i // 1) % 2 else mix(col, "#000000", .14))
    m.face(tuple(rings[-1]), col)
    m.face(tuple(reversed(rings[0])), mix(col, "#000000", .45))


def pagoda(m, g, c, s, floors=4):
    c = Vector(c)
    m.box(c + W(0, 0, -.6 * s), (4.6 * s, 4.6 * s, 1.6 * s), "#6a6573")
    z = .2 * s
    for i in range(floors):
        k = 1 - i * .15
        w = 3.2 * s * k
        m.box(c + W(0, 0, z + .7 * s), (w, w, 1.4 * s), "#e2d3b5")
        for sx in (-1, -.33, .33, 1):
            m.box(c + W(sx * w * .48, -w / 2 - .02, z + .7 * s), (.14 * s, .10 * s, 1.4 * s), RED)
        for sx in (-.65, 0, .65):
            g.box(c + W(sx * w * .48, -w / 2 - .03, z + .72 * s), (w * .19, .05 * s, .62 * s), "#ffbe62")
        m.box(c + W(0, 0, z + 1.38 * s), (w * 1.12, w * 1.12, .12 * s), RED2)
        roof(m, c + W(0, 0, z + 1.42 * s), w * 1.75, w * 1.75, .85 * s, "#34485a", lift=.42 * s)
        z += 1.95 * s * (1 - i * .03)
    m.loft([(c + W(0, 0, z), .10 * s, .10 * s, "x"), (c + W(0, 0, z + 1.9 * s), .03 * s, .03 * s, "x")], GOLD, n=8)
    for j in range(5):
        m.loft([(c + W(0, 0, z + (.35 + j * .26) * s), (.30 - j * .035) * s, (.30 - j * .035) * s, "x"), (c + W(0, 0, z + (.42 + j * .26) * s), (.30 - j * .035) * s, (.30 - j * .035) * s, "x")], GOLD, n=12)


def banner(m, c, h, col, sign):
    c = Vector(c)
    m.cyl(c + W(0, 0, -.4), .055, h + .5, WOOD, n=8)
    m.ball(c + W(0, 0, h + .16), (.09, .09, .11), "x", GOLD, n=8, m=6)
    m.box(c + W(.42, 0, h - .08), (.95, .05, .05), WOOD)
    rows, n = [], 9
    for i in range(n + 1):
        t = i / n
        rows.append([m.vert(c + W(.08 + .74 * k, -.05 * math.sin(t * 6 + k * 2) * (1 + t), h - .12 - t * (h * .62) - (.14 * abs(k - .5) * -2 + .14 if i == n else 0)), "x") for k in (0, .25, .5, .75, 1)])
    for i in range(n):
        for k in range(4):
            edge = i in (0, n - 1)
            m.face((rows[i][k], rows[i][k + 1], rows[i + 1][k + 1], rows[i + 1][k]), GOLD if edge else col)
    r = .22
    for t in range(3):
        a = math.tau * t / 3 + .5
        m.loft([(c + W(.45 + math.cos(a) * r * .5, -.16, h * .72 + math.sin(a) * r * .5), .085, .085, "x"), (c + W(.45 + math.cos(a) * r * .5, -.175, h * .72 + math.sin(a) * r * .5), .085, .085, "x")], sign, n=12)


def cliffs(m):
    """The mountain top the platform stands on."""
    N, J = 72, 9
    grid = []
    for j in range(J):
        t = j / (J - 1)
        row = []
        for k in range(N):
            a = math.tau * k / N
            nz = noise.noise(Vector((math.cos(a) * 1.7, math.sin(a) * 1.7, t * 2.4)))
            back = max(0, math.sin(a))
            r = lerp(9.9, 15.5 + 7 * back, t ** .8) + nz * 2.2 * t
            z = -.62 + .28 * nz * min(1, t * 3) - max(0, t - .62) ** 1.5 * 34 + (.25 * back * t if t < .7 else 0)
            row.append(m.vert(W(math.cos(a) * r, math.sin(a) * r, z), "x"))
        grid.append(row)
    for j in range(J - 1):
        for k in range(N):
            t = j / (J - 2)
            col = mix("#6e7a58", "#8a8a62", noise.noise(Vector((k * .5, j * .8, 3))) * .5 + .5) if t < .62 else mix("#5e5868", "#4a4557", t)
            m.face((grid[j][k], grid[j][(k + 1) % N], grid[j + 1][(k + 1) % N], grid[j + 1][k]), col)


def mountains(m):
    rnd = random.Random(3)
    for layer, (dist, h, col, snow) in enumerate(((46, 11, "#5a6684", .72), (74, 22, "#6f7da0", .60), (112, 40, "#8c9abd", .55))):
        n = 90
        base, top, mid = [], [], []
        for i in range(n + 1):
            a = lerp(-.55, math.pi + .55, i / n)
            v = Vector((i * .16 + layer * 9, layer * 3.3, 0))
            k = .50 + .75 * abs(noise.noise(v)) * 1.7 + .22 * noise.noise(v * 3.1) + .07 * noise.noise(v * 9)
            k *= .45 + .55 * abs(math.cos(a)) ** .6 + (.25 if layer == 2 else 0)
            z = h * max(.18, k)
            p = W(math.cos(a) * dist, math.sin(a) * dist, 0)
            base.append(m.vert(p + W(0, 0, -26), "x"))
            mid.append(m.vert(p * .985 + W(0, 0, z * (snow + .10 * noise.noise(v * 6))), "x"))
            top.append(m.vert(p + W(0, 0, z), "x"))
        for i in range(n):
            m.face((base[i], base[i + 1], mid[i + 1], mid[i]), mix(col, "#cdd6e8", .10 * layer))
            m.face((mid[i], mid[i + 1], top[i + 1], top[i]), mix(col, "#f4f6ff", .30 + .12 * layer))


def arena():
    m, g, far = Set(), Set(), Set()
    platform(m)
    torii(m, W(0, 11.6, -.45), 1.25)
    rope(m, W(0, 11.6, -.45), 1.25)
    for a in (28, 62, 118, 152, 200, 340):
        r = math.radians(a)
        lantern(m, g, W(math.cos(r) * 9.55, math.sin(r) * 9.55, -.36), 1.15)
    for i in range(7):  # stair up to the gate
        m.box(W(0, 9.6 + i * .38, -.55 + i * .012), (4.4, .40, .5), mix(STONE, DARK, .2 + .1 * (i % 2)))
    pagoda(m, g, W(15.5, 21, 0), 1.35)
    pagoda(m, g, W(-20, 27, -.4), 1.0, 3)
    tree(m, W(-8.6, 9.2, -.5), 5.4, 1, "#e0632f", "#f7b34a", .24)
    tree(m, W(9.4, 9.0, -.5), 4.6, 2, "#d3492f", "#f09a3e", -.22)
    tree(m, W(-13.4, 4.6, -.7), 5.0, 5, "#d9552c", "#f4a642", .15)
    tree(m, W(13.6, 4.0, -.7), 5.6, 8, "#e87a33", "#fbc65c", -.12)
    rnd = random.Random(11)
    for i in range(22):
        a = rnd.uniform(.15, math.pi - .15)
        r = rnd.uniform(14.5, 21)
        p = W(math.cos(a) * r, math.sin(a) * r, -.7)
        if abs(p.x) < 3.4 or (p - W(15.5, 21, 0)).length < 6 or (p - W(-20, 27, 0)).length < 5:
            continue
        pine(m, p, rnd.uniform(3.2, 6.2), i)
    for i in range(30):
        a = rnd.uniform(0, math.tau)
        r = rnd.uniform(10.6, 15)
        m.rock(W(math.cos(a) * r, math.sin(a) * r, -.62), rnd.uniform(.18, .85), mix("#767083", "#8d8794", rnd.random()), i)
    for x, col, sg in ((-6.1, "#2f5f78", "#f0e4cb"), (5.2, "#a8322d", "#f3d58c")):
        banner(m, W(x, 9.9, -.36), 4.4, col, sg)
    for x, col, sg in ((-10.3, "#a8322d", "#f3d58c"), (9.4, "#2f5f78", "#f0e4cb")):
        banner(m, W(x, 3.6, -.5), 4.0, col, sg)
    cliffs(m)
    mountains(far)
    return m, g, far


def props():
    out = {}
    m = Set()  # shuriken, flat in the X-Z plane
    pts = []
    for i in range(16):
        a = math.tau * i / 16
        r = (.17, .050, .040, .062)[i % 4]
        pts.append((math.cos(a) * r, math.sin(a) * r))
    for q in (1, -1):
        c = m.vert(W(0, q * .012, 0), "x")
        ring = [m.vert(W(x, q * .0015, z), "x") for x, z in pts]
        for i in range(16):
            m.face((c, ring[i], ring[(i + 1) % 16]), "#dfe6ee" if (i // 2) % 2 else "#8c97a6")
    m.loft([(W(0, -.015, 0), .024, .024, "x"), (W(0, .015, 0), .024, .024, "x")], "#39404c", n=10)
    out["Shuriken"] = m
    m = Set()  # ice lance pointing up
    m.loft([(W(0, 0, -.62), .004, .004, "x"), (W(0, 0, -.35), .055, .055, "x"), (W(0, 0, .25), .090, .090, "x"), (W(0, 0, .82), .003, .003, "x")], ["#7fc4ee", "#b8ecff", "#f2fdff"], n=6)
    for i in range(4):
        a = math.tau * i / 4
        d = W(math.cos(a), math.sin(a), 0)
        m.loft([(d * .06 + W(0, 0, -.2), .030, .030, "x"), (d * .13 + W(0, 0, .02), .034, .034, "x"), (d * .19 + W(0, 0, .30), .002, .002, "x")], ["#9bd8f7", "#e6faff"], n=5)
    out["IceLance"] = m
    m = Set()  # stone fang rising from the ground
    rnd = random.Random(5)
    def rough(x, y, z):
        return x, y, z
    rings = []
    for i in range(7):
        t = i / 6
        rings.append((W(.10 * math.sin(t * 2.2), .16 * t * t, -.35 + 2.1 * t), .34 * (1 - t) ** .8 + .006, .28 * (1 - t) ** .8 + .006, "x"))
    m.loft(rings, ["#5d4a3c", "#6d5747", "#7c6450", "#8c725c", "#a08569", "#c0a585"], n=7)
    for i in range(5):
        a = math.tau * i / 5 + .3
        b = W(math.cos(a) * .27, math.sin(a) * .23, -.25)
        m.spike(b, b * 1.75 + W(0, 0, 1.0 + rnd.uniform(-.25, .3)), .13, "x", mix("#5d4a3c", "#8c725c", rnd.random()), thick=.9, n=5, segs=3)
    out["StoneFang"] = m
    m = Set()  # wyrm head, looking along -Y
    A, B, C2 = "#1f86c9", "#5cc3ee", "#e9fbff"
    def head(x, y, z):
        s = 1 - .42 * max(0, -y) ** 1.2
        return x * s, y * (1.45 if y < 0 else .9), z * (.72 if y > 0 else .52)
    m.ball(W(0, 0, .04), (.34, .40, .36), "x", lambda j, k: mix(B, A, min(1, j / 6)), n=18, m=12, shape=head)
    m.loft([(W(0, .10, -.18), .26, .07, "x"), (W(0, -.25, -.26), .20, .06, "x"), (W(0, -.55, -.26), .10, .04, "x"), (W(0, -.62, -.24), .03, .015, "x")], B, n=12, hint=W(1, 0, 0))
    m.loft([(W(0, .02, -.10), .20, .05, "x"), (W(0, -.40, -.13), .13, .05, "x")], "#0c3a63", n=10, hint=W(1, 0, 0))
    for q in (1, -1):
        m.spike(W(q * .16, .18, .22), W(q * .42, .85, .62), .055, "x", C2, bend=W(q * .05, 0, .12), thick=1, n=7, segs=7)
        m.spike(W(q * .14, -.50, -.02), W(q * .75, .10, .10), .018, "x", C2, bend=W(q * .16, -.05, .16), thick=1, n=5, segs=7)
        m.ball(W(q * .185, -.20, .135), (.050, .055, .050), "x", "#fff3b0", n=9, m=6)
        m.ball(W(q * .205, -.225, .140), (.028, .036, .034), "x", "#0c2038", n=8, m=5)
        for j in range(4):
            y = -.55 + j * .12
            m.spike(W(q * (.075 + j * .028), y, -.10), W(q * (.07 + j * .028), y - .01, -.225), .024, "x", "#ffffff", thick=1, n=5, segs=2)
        for j in range(5):
            b = W(q * .27, .06 + j * .05, .14 - j * .07)
            m.spike(b, b + W(q * (.26 - j * .02), .34, .06 - j * .05), .062, "x", mix(C2, B, j / 6), thick=.3, n=6)
    for j in range(5):
        b = W(0, -.12 + j * .11, .26)
        m.spike(b, b + W(0, .26, .22), .055, "x", C2, thick=.4, n=5)
    out["WyrmHead"] = m
    m = Set()  # lotus petal, base at origin, opening toward -Y
    rows = []
    for i in range(9):
        t = i / 8
        w = .40 * math.sin(math.pi * (t * .86 + .06)) ** .8 * (1 - .15 * t)
        row = []
        for k in range(7):
            x = k / 3 - 1
            row.append(W(x * w, -.95 * math.sin(t * 1.25) + .16 * x * x * (1 - .3 * t), 1.45 * t ** 1.15 - .10 * x * x))
        rows.append(row)
    for off in (0, .025):
        ids = [[m.vert(p + W(0, off, 0), "x") for p in r] for r in rows]
        for i in range(8):
            for k in range(6):
                f = (ids[i][k], ids[i][k + 1], ids[i + 1][k + 1], ids[i + 1][k])
                m.face(f if not off else tuple(reversed(f)), mix("#2a0f3d", "#c24fd6", (i / 8) ** 1.5) if not off else mix("#150722", "#5a1c78", i / 8))
    out["Petal"] = m
    return out


def export(path):
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_animations=False, export_yup=True, export_vertex_color="ACTIVE", export_all_vertex_colors=False)
    print("WROTE", os.path.basename(path), os.path.getsize(path) // 1024, "KB")


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    out = os.path.abspath(args[0])
    os.makedirs(out, exist_ok=True)
    clear()
    m, g, far = arena()
    m.finish("Set", material("Paint"), ao=occlusion(m))
    g.finish("Glow", material("Glow"))
    far.finish("Far", material("Far"))
    print("ARENA", len(m.f), "faces")
    export(os.path.join(out, "arena.glb"))
    if len(args) > 1:
        sc = bpy.context.scene
        sc.render.engine = "BLENDER_WORKBENCH"
        sh = sc.display.shading
        sh.light, sh.color_type = "STUDIO", "VERTEX"
        sc.view_settings.view_transform = "Standard"
        w = bpy.data.worlds.new("w"); w.color = (.55, .62, .75); sc.world = w
        cam = bpy.data.cameras.new("c"); cam.lens = 32; cam.clip_end = 400
        co = bpy.data.objects.new("c", cam); sc.collection.objects.link(co); sc.camera = co
        co.location = (0, -10.5, 2.5)
        co.rotation_euler = (Vector((0, 6, 2.4)) - co.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.resolution_x, sc.render.resolution_y = 1280, 620
        sc.render.filepath = os.path.abspath(args[1])
        bpy.ops.render.render(write_still=True)
    clear()
    for name, p in props().items():
        p.finish(name, material("Paint"), flat=name in ("IceLance", "StoneFang", "Shuriken"))
    export(os.path.join(out, "props.glb"))
