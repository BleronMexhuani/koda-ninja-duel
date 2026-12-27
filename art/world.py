"""The storm-shrine arena and technique props.
blender -b -P art/world.py -- <out dir> [props]"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Matrix, Vector, noise
from rig import *

# In this file f points AWAY from the camera, so scenery sits at positive f.
def W(s, f, u):
    return Vector((s, f, u))


def mix(a, b, t):
    """Blends two colours and keeps the first one's material."""
    slot = "C"
    for c in (b, a):
        if isinstance(c, str) and c[0] != "#":
            slot = c[0]
        elif not isinstance(c, str) and len(c) > 3 and isinstance(c[3], str):
            slot = c[3]
    a, b = (paint(c)[0] for c in (a, b))
    return tuple(lerp(x, y, t) for x, y in zip(a, b)) + (slot,)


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
            v = Vector((x, y, z)); k = 1 + .45 * noise.noise(v * 1.3 + rnd) + .16 * noise.noise(v * 3.4 + rnd) + .06 * noise.noise(v * 8 + rnd)
            return x * k, y * k, z * k * squash
        self.ball(c, (r, r, r), "x", lambda j, k: mix(col, "N#5f6238", .45 * max(0, .5 - j / m)), n=n, m=m, shape=shape)


STONE, STONE2, DARK, RED, RED2, GOLD, WOOD = "K#77736f", "K#96918a", "K#3f3c3c", "D#7d1e0e", "D#50150c", "M#c99a48", "D#4a3224"


def platform(m):
    rnd = random.Random(7)
    # Bevelled paving slabs in rings
    rings = [0, .92, 1.62, 1.80, 2.7, 3.6, 4.5, 5.4, 5.62, 6.5, 7.45, 8.42]
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        thin = r1 - r0 < .3
        n = 40 if thin else max(6, int(r1 * 5.2))
        for k in range(n):
            tone = rnd.random()
            col = mix(GOLD, "#6a5230", rnd.random() * .5) if thin else mix(mix(STONE, STONE2, tone), "#5c6660", rnd.random() * .35)
            if i < 2:  # polished slate carries the golden mark
                col = mix("K#23262d", "K#30343c", tone)
            elif r0 in (2.7, 6.5):  # darker basalt in two of the rings, with a pale slab here and there
                col = mix("K#494a4e", "K#5e5d5e", tone) if rnd.random() > .12 else mix(STONE, STONE2, tone)
            elif not thin and rnd.random() < .16:
                col = mix("K#5a5650", "K#a59d90", rnd.random())
            a0, a1 = math.tau * k / n + i * .13, math.tau * (k + 1) / n + i * .13
            z, tx, ty = rnd.uniform(-.014, 0), rnd.uniform(-.004, .004), rnd.uniform(-.004, .004)
            seg, prev = 4, None

            def edge(inset, dz):
                g = inset / max(r1 * .8, .4)
                row = []
                for r in (r0 + inset, r1 - inset):
                    for j in range(seg + 1):
                        b = lerp(a0 + g, a1 - g, j / seg)
                        row.append(m.vert(W(math.cos(b) * max(r, .001), math.sin(b) * max(r, .001), z + dz + (tx * j if dz == 0 else 0)), "x"))
                return row
            low, top = edge(.008, -.035), edge(.030 if not thin else .012, 0)
            for q in top:
                m.nrm[q] = (tx * 12, ty * 12, 1)
            L = seg + 1
            loop = lambda e: [e[L + j] for j in range(L)] + [e[L - 1 - j] for j in range(L)]
            for j in range(seg):
                m.face((top[j], top[L + j], top[L + j + 1], top[j + 1]), col)
            a, b = loop(low), loop(top)
            for q in range(len(a)):
                q2 = (q + 1) % len(a)
                m.face((a[q], a[q2], b[q2], b[q]), col)
    m.loft([(W(0, 0, -.14), 8.46, 8.46, "x"), (W(0, 0, -.07), 8.46, 8.46, "x")], DARK, n=72)
    # The mark of the arena: the gate before two peaks, and the sun in it
    for quad in gate_mark():
        area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(quad, quad[1:] + quad[:1])); ids = [m.vert(W(x * 1.28, z * 1.28, .010), "x") for x, z in (quad if area > 0 else quad[::-1])]
        for q in ids:
            m.nrm[q] = (0, 0, 1)
        m.face(ids, "M#d8a84e")
    # Kerb and steps
    m.lathe([(9.1, -.5), (9.1, .05), (9.0, .16), (8.55, .16), (8.45, .06), (8.45, -.09)], [DARK, STONE, STONE2, STONE, DARK])
    m.lathe([(10.1, -.9), (10.1, -.42), (10.0, -.36), (9.05, -.36)], [DARK, STONE, STONE])


def gate_mark(n=20):
    """The sign as flat four-sided pieces; x to the right, z up, inside a circle of radius 1."""
    out = []; line = lambda p, q: out.extend([[a, b, d, c] for (a, c), (b, d) in zip(zip(p, q), zip(p[1:], q[1:]))])
    for r0, r1 in ((.94, 1.0), (.885, .90)):
        a = [math.tau * i / 72 for i in range(73)]; line([(math.cos(q) * r0, math.sin(q) * r0) for q in a], [(math.cos(q) * r1, math.sin(q) * r1) for q in a])
    u = [lerp(-1, 1, i / n) for i in range(n + 1)]
    line([(x * .62, .36 + .10 * x * x) for x in u], [(x * .69, .47 + .12 * x * x) for x in u])  # the upper beam bends up at its ends
    out.append([(-.50, .17), (.50, .17), (.50, .25), (-.50, .25)]); out.append([(-.04, .25), (.04, .25), (.04, .37), (-.04, .37)])
    for q in (1, -1):
        out.append([(q * a, b) for a, b in ((.42, -.62), (.54, -.62), (.42, .17), (.32, .17))][::q]); out.append([(q * a, b) for a, b in ((.32, .25), (.41, .25), (.40, .37), (.32, .37))][::q])
        out.append([(q * a, b) for a, b in ((.58, -.30), (.76, -.30), (.54, .14), (.50, .02))][::q])
    k = 24; out.extend([[(0, -.24), (.15 * math.cos(math.tau * i / k), -.24 + .15 * math.sin(math.tau * i / k)), (.15 * math.cos(math.tau * (i + .5) / k), -.24 + .15 * math.sin(math.tau * (i + .5) / k)), (.15 * math.cos(math.tau * (i + 1) / k), -.24 + .15 * math.sin(math.tau * (i + 1) / k))] for i in range(k)])
    for x, z, w in ((0, -.55, .11), (-.20, -.62, .09), (.20, -.62, .09)):  # steps to the gate
        out.append([(x - w, z - .025), (x + w, z - .025), (x + w * .8, z + .025), (x - w * .8, z + .025)])
    return out


def torii(m, c, s=1.0):
    c = Vector(c)
    for q in (-1, 1):
        x = q * 2.5 * s
        m.loft([(c + W(x * 1.08, 0, -.4), .30 * s, .30 * s, "x"), (c + W(x * 1.07, 0, .35 * s), .30 * s, .30 * s, "x"), (c + W(x * 1.065, 0, .36 * s), .235 * s, .235 * s, "x"), (c + W(x * .96, 0, 4.9 * s), .20 * s, .20 * s, "x")], [DARK, DARK, RED], n=16)
        m.box(c + W(x * .985, 0, 3.72 * s), (.62 * s, .56 * s, .16 * s), GOLD)
    m.box(c + W(0, 0, 3.72 * s), (6.3 * s, .24 * s, .36 * s), RED)
    m.box(c + W(0, -.02, 4.32 * s), (.62 * s, .18 * s, .86 * s), "X#17161b")
    m.box(c + W(0, -.12, 4.32 * s), (.48 * s, .04 * s, .70 * s), GOLD)
    # Curved top beams
    for z, wd, h, d, col in ((4.95, 3.55, .30, .40, RED), (5.25, 3.95, .24, .62, "X#17161b")):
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
    n, turns, col = 150, 13, ("C#d8c088", "C#c4a868", "C#cdb476")
    at = lambda t: c + W((t * 2 - 1) * 2.3 * s, -.18, 3.45 * s - .42 * s * (1 - (t * 2 - 1) ** 2))
    for k in range(3):  # three strands of straw laid around each other, thickest in the middle
        row = []
        for i in range(n + 1):
            t = i / n; a, g = math.tau * (t * turns + k / 3), (.062 + .050 * math.sin(math.pi * t)) * s
            row.append((at(t) + W(0, math.cos(a) * g * .62, math.sin(a) * g * .62), g * .72, g * .72, "x"))
        m.loft(row, col[k], n=8, hint=W(0, 1, 0))
    for t in (.15, .38, .62, .85):  # folded paper: every fold steps aside and turns away
        p = at(t) - W(0, .02, .07 * s); w, h = .125 * s, .235 * s
        for j in range(4):
            x, z, y = (j * .062 - .10) * s, -j * h * .80, (.030 if j % 2 else -.030) * s
            q = [W(x - w, -y, z), W(x + w, -y, z + .05 * s), W(x + w, y, z - h + .05 * s), W(x - w, y, z - h)]
            m.face([m.vert(p + v, "x") for v in q], "C#fbf7ec" if j % 2 else "C#e6e0d2")
    for t in (.27, .50, .73):  # straw tassels
        p = at(t) - W(0, 0, .06 * s); m.loft([(p, .035 * s, .035 * s, "x"), (p - W(0, 0, .09 * s), .055 * s, .055 * s, "x"), (p - W(0, 0, .12 * s), .040 * s, .040 * s, "x"), (p - W(0, 0, .50 * s), .105 * s, .105 * s, "x")], ["C#c4a868", "D#8e2418", "C#d8c088"], n=12)
        for a in range(16):
            d = W(math.cos(a * math.tau / 16), math.sin(a * math.tau / 16), 0); m.spike(p + d * .092 * s - W(0, 0, .46 * s), p + d * .12 * s - W(0, 0, .60 * s), .017 * s, "x", "C#c4a868", thick=1, n=4, segs=1)


def guardian(m, c, q, s=1.0):
    """A temple lion of weathered stone, seated on its plinth and looking at the arena."""
    c, G, G2 = Vector(c), "K#8d897f", "K#a5a096"; P = lambda x, y, z: c + W(x * q * s, y * s, (z + .78) * s)
    m.box(c + W(0, 0, .02), (1.02 * s, 1.16 * s, .84), "K#5d5955", taper=.95); m.box(c + W(0, 0, .50 * s), (.86 * s, 1.0 * s, .26 * s), "K#77736c"); m.box(c + W(0, 0, .70 * s), (1.0 * s, 1.12 * s, .14 * s), G)
    m.ball(P(0, .16, .26), (.28 * s, .33 * s, .29 * s), "x", G, n=20, m=14); m.ball(P(0, -.03, .52), (.235 * s, .24 * s, .36 * s), "x", G2, n=20, m=14)
    for e in (1, -1):
        m.ball(P(e * .22, .16, .17), (.13 * s, .23 * s, .20 * s), "x", G, n=16, m=10); m.ball(P(e * .23, -.13, .05), (.085 * s, .15 * s, .065 * s), "x", G2, n=12, m=8)
        m.loft([(P(e * .15, -.16, .55), .095 * s, .10 * s, "x"), (P(e * .165, -.23, .28), .075 * s, .080 * s, "x"), (P(e * .165, -.25, .08), .078 * s, .085 * s, "x")], G2, n=12)
        m.ball(P(e * .165, -.30, .045), (.095 * s, .125 * s, .060 * s), "x", G2, n=12, m=8)
        for k in (-1, 0, 1):
            m.spike(P(e * .165 + k * .05, -.40, .05), P(e * .165 + k * .055, -.46, .01), .020 * s, "x", "K#5d5955", thick=1, n=5, segs=2)
        m.spike(P(e * .17, -.10, 1.10), P(e * .27, -.06, 1.27), .075 * s, "x", G, thick=.5, n=7, segs=4)
        m.ball(P(e * .085, -.355, .97), (.040 * s, .030 * s, .034 * s), "x", "K#4b4845", n=10, m=6); m.spike(P(e * .03, -.37, 1.00), P(e * .17, -.29, 1.075), .034 * s, "x", G2, thick=1, n=6, segs=4)
    m.ball(P(0, -.14, .93), (.215 * s, .225 * s, .205 * s), "x", G2, n=20, m=14); m.ball(P(0, -.35, .87), (.120 * s, .105 * s, .080 * s), "x", G2, n=14, m=9); m.ball(P(0, -.32, .765), (.095 * s, .090 * s, .035 * s), "x", G, n=12, m=7); m.ball(P(0, -.445, .905), (.045 * s, .030 * s, .030 * s), "x", "K#6b6761", n=10, m=6)
    m.box(P(0, -.36, .805), (.15 * s, .10 * s, .035 * s), "K#3a3836")
    for k in range(34):  # the mane in stone curls
        a = k * 2.39996; h = k / 33; y, r = .02 + .12 * h, (.17 + .13 * math.sin(math.pi * min(1, h * 1.1))) * s; z = 1.10 - .56 * h; x = math.cos(a) * r / s
        if math.sin(a) > -.35:
            m.ball(P(x, y + math.sin(a) * r / s * .55 - .06, z), (.068 * s, .068 * s, .068 * s), "x", G if k % 2 else "K#7c776e", n=9, m=6)
    for k in range(5):
        a = (k - 2) * .34; m.spike(P(math.sin(a) * .06, .44, .22), P(math.sin(a) * .34, .56, .62 + .22 * math.cos(a * 2)), .085 * s, "x", G if k % 2 else G2, bend=W(0, .10, 0), thick=.6, n=7, segs=6)


def lantern(m, g, c, s=1.0):
    c = Vector(c)
    m.cyl(c + W(0, 0, -.45), .36 * s, .55, "K#5d5955", n=6)
    m.cyl(c + W(0, 0, .1 * s), .15 * s, .85 * s, "K#7d7872", n=10, top=.13 * s)
    m.cyl(c + W(0, 0, .93 * s), .20 * s, .10 * s, "K#7d7872", n=6, top=.34 * s)
    for k in range(6):
        a = math.tau * (k + .5) / 6
        m.box(c + W(math.cos(a) * .25 * s, math.sin(a) * .25 * s, 1.21 * s), (.07 * s, .07 * s, .38 * s), "K#6d6964", yaw=a)
    g.cyl(c + W(0, 0, 1.03 * s), .19 * s, .36 * s, "G#ffb45a", n=10)
    m.loft([(c + W(0, 0, 1.40 * s), .54 * s, .54 * s, "x"), (c + W(0, 0, 1.46 * s), .52 * s, .52 * s, "x"), (c + W(0, 0, 1.70 * s), .16 * s, .16 * s, "x"), (c + W(0, 0, 1.76 * s), .10 * s, .10 * s, "x"), (c + W(0, 0, 1.90 * s), .02 * s, .02 * s, "x")], ["K#5d5955", "K#7d7872", "K#7d7872", GOLD], n=6)


def leaf(m, p, d, n, size, col, shade, wide=.42):
    """One leaf: a small pointed card. n is the shading normal, taken from the crown's shape."""
    d = d.normalized()
    side = d.cross(n)
    side = (side if side.length > 1e-4 else d.orthogonal()).normalized()
    ids = [m.vert(q, "x") for q in (p, p + d * size * .45 + side * size * wide, p + d * size, p + d * size * .45 - side * size * wide)]
    for i in ids:
        m.nrm[i], m.tint[i] = tuple(n), (shade,) * 3
    m.face(ids, col)


def crown(m, c, r, rnd, cols, count, size=.185, flat=.72):
    c = Vector(c)
    sd = Vector((rnd.random() * 50, 0, 0))
    for _ in range(count):
        d = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1) + .25)).normalized()
        k = rnd.random() ** .38
        q = d * r * k * (1 + .45 * noise.noise(d * 2.1 + sd))
        q.z *= flat
        n = (d + W(0, 0, .55)).normalized()
        grow = (d + Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1.2, .5))) * .9).normalized()
        shade = lerp(.30, 1, k ** 2) * lerp(.62, 1.05, smooth(d.z * .5 + .5))
        leaf(m, c + q, grow, n, size * rnd.uniform(.7, 1.25), mix(rnd.choice(cols), rnd.choice(cols), rnd.random()), shade)


def tree(m, L, c, h, seed, cols, lean=.2, count=440):
    rnd = random.Random(seed)
    c = Vector(c)
    pts = [c + W(0, 0, -.6), c + W(0, 0, -.1)]
    for i in range(1, 9):
        t = i / 8
        pts.append(c + W(lean * h * t ** 1.6 + .16 * math.sin(i * 1.9 + seed), .14 * math.cos(i * 1.7 + seed), h * .86 * t))
    m.loft([(p, (.060 * h) * (1.55 if i == 0 else 1.15 if i == 1 else 1) * (1 - i / 11), (.056 * h) * (1.45 if i == 0 else 1.1 if i == 1 else 1) * (1 - i / 11), "x") for i, p in enumerate(pts)], "D#3b2b22", n=14, hint=W(0, 1, 0))
    for b in range(5):  # roots
        a = math.tau * b / 5 + seed
        m.spike(c + W(math.cos(a) * .04 * h, math.sin(a) * .04 * h, .16), c + W(math.cos(a) * .19 * h, math.sin(a) * .19 * h, -.22), .024 * h, "x", "D#3b2b22", bend=W(0, 0, .10), thick=1, n=7, segs=5)
    for b in range(8):
        st = pts[4 + b % 6]
        a = b * 2.4 + rnd.uniform(-.3, .3)
        en = st + W(math.cos(a) * h * rnd.uniform(.26, .40), math.sin(a) * h * rnd.uniform(.20, .32), h * rnd.uniform(.06, .22))
        m.spike(st, en, .020 * h, "x", "D#3b2b22", bend=W(0, 0, -.12), thick=1, n=7, segs=6)
        crown(L, en, h * rnd.uniform(.15, .22), rnd, cols, count)
    crown(L, pts[-1] + W(0, 0, .15), h * .25, rnd, cols, int(count * 1.5))


def pine(m, L, c, h, seed):
    rnd = random.Random(seed)
    c = Vector(c)
    m.cyl(c + W(0, 0, -.7), .034 * h, h * .98, "D#352821", n=8, top=.004 * h)
    for i in range(15):
        t = i / 15
        z, r = h * (.12 + .87 * t), h * .235 * (1 - t) ** .85 * rnd.uniform(.88, 1.10) + .05
        for k in range(9):
            a = math.tau * (k + rnd.random() * .7) / 9 + i
            d = W(math.cos(a), math.sin(a), 0)
            for q in range(4):
                u = (q + 1) / 4
                p = c + d * r * u + W(0, 0, z - .30 * r * u * u)
                for s in (-1, 1):
                    side = W(-d.y, d.x, 0) * s
                    leaf(L, p, d * .7 + side * .7 + W(0, 0, -.22), (d * .6 + W(0, 0, 1)).normalized(), r * .60 * (1.15 - u * .6), mix("F#1b3a28", "F#4b7040", u * .7 + rnd.random() * .3), lerp(.34, 1, u) * lerp(.7, 1.1, t), wide=.16)


def grass(L, n=4400):
    rnd = random.Random(21)
    for _ in range(n):
        a, r = rnd.uniform(0, math.tau), 10.15 + 6.2 * rnd.random() ** 1.6
        v = noise.noise(Vector((math.cos(a) * r * .35, math.sin(a) * r * .35, 4)))
        if v < -.12:
            continue
        p = W(math.cos(a) * r, math.sin(a) * r, ground(a, r) - .02)
        if abs(p.x) < 2.3 and p.y > 0:
            continue
        leaf(L, p, W(rnd.uniform(-.5, .5), rnd.uniform(-.5, .5), 1), W(0, 0, 1), rnd.uniform(.12, .30) * (1 + v), mix("F#4d6a2a", "F#9a9a48", rnd.random()), rnd.uniform(.55, 1), wide=.075)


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
    m.box(c + W(0, 0, -.6 * s), (4.6 * s, 4.6 * s, 1.6 * s), "K#5a5652")
    z = .2 * s
    for i in range(floors):
        k = 1 - i * .15
        w = 3.2 * s * k
        m.box(c + W(0, 0, z + .7 * s), (w, w, 1.4 * s), "C#cfc0a2")
        for sx in (-1, -.33, .33, 1):
            m.box(c + W(sx * w * .48, -w / 2 - .02, z + .7 * s), (.14 * s, .10 * s, 1.4 * s), RED)
        for sx in (-.65, 0, .65):
            g.box(c + W(sx * w * .48, -w / 2 - .03, z + .72 * s), (w * .19, .05 * s, .62 * s), "G#ffb050")
        m.box(c + W(0, 0, z + 1.38 * s), (w * 1.12, w * 1.12, .12 * s), RED2)
        roof(m, c + W(0, 0, z + 1.42 * s), w * 1.75, w * 1.75, .85 * s, "X#27323a", lift=.42 * s)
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
    for quad in gate_mark():
        m.face([m.vert(c + W(.45 + x * .27, -.17, h * .72 + z * .27), "x") for x, z in quad][::-1], sign)


def ground(a, r):
    """Height of the mountain top at angle a and distance r."""
    back = max(0, math.sin(a))
    t = (r - 9.9) / (5.6 + 8 * back)
    if t < 0:
        return -.62
    p = Vector((math.cos(a) * r, math.sin(a) * r, 0))
    return -.62 + .30 * noise.noise(p * .22) * min(1, t * 3) + .07 * noise.noise(p * .9) + (.3 * back * t if t < .7 else .21 * back) - max(0, t - .66) ** 1.5 * 38


def cliffs(m):
    """The mountain top the platform stands on."""
    N, J, grid = 200, 34, []
    for j in range(J):
        t = j / (J - 1)
        row = []
        for k in range(N):
            a = math.tau * k / N
            back = max(0, math.sin(a))
            r = 9.9 + (5.6 + 8 * back) * t ** .9
            z = ground(a, r)
            p = Vector((math.cos(a) * r, math.sin(a) * r, z))
            if t > .6:  # broken rock face
                d = 1.4 * noise.noise(p * .55) + .55 * noise.noise(p * 1.7) + .2 * noise.noise(p * 4)
                p += Vector((math.cos(a), math.sin(a), .15)) * d * smooth((t - .6) / .2)
            row.append(m.vert(p, "x"))
        grid.append(row)
    for j in range(J - 1):
        for k in range(N):
            t = j / (J - 2)
            v = noise.noise(Vector((k * .21, j * .5, 3))) * .5 + .5
            col = mix("N#46502c", "N#6b6e3c", v) if t < .60 else mix("K#55504b", "K#37332f", min(1, t * 1.1 - .2 + v * .3))
            m.face((grid[j][k], grid[j][(k + 1) % N], grid[j + 1][(k + 1) % N], grid[j + 1][k]), col)


MAPLE = (["F#a33a17", "F#c9641f", "F#7c2413"], ["F#b8481a", "F#d98a2b", "F#8f2c14"], ["F#c9641f", "F#e0a63a", "F#a33a17"])


def arena():
    m, L = Set(), Set()
    platform(m)
    torii(m, W(0, 11.6, -.45), 1.25)
    rope(m, W(0, 11.6, -.45), 1.25)
    for a in (28, 62, 118, 152, 200, 340):
        r = math.radians(a)
        lantern(m, m, W(math.cos(r) * 9.55, math.sin(r) * 9.55, -.36), 1.15)
    for q in (-1, 1):
        guardian(m, W(q * 2.62, 9.95, -.45), q, 1.05)
    for i in range(7):  # stair up to the gate
        m.box(W(0, 9.6 + i * .38, -.55 + i * .012), (4.4, .40, .5), mix(STONE, DARK, .2 + .1 * (i % 2)))
    pagoda(m, m, W(15.5, 21, 0), 1.35)
    pagoda(m, m, W(-20, 27, -.4), 1.0, 3)
    for i, (x, f, h, lean) in enumerate(((-8.6, 9.6, 5.6, .24), (9.6, 9.4, 4.8, -.22), (-13.4, 4.6, 5.2, .15), (13.6, 4.0, 5.8, -.12))):
        tree(m, L, W(x, f, -.55), h, i * 3 + 1, MAPLE[i % 3], lean)
    rnd = random.Random(11)
    for i in range(24):
        a, r = rnd.uniform(.12, math.pi - .12), rnd.uniform(14.5, 20.5)
        p = W(math.cos(a) * r, math.sin(a) * r, 0)
        if abs(p.x) < 3.4 or (p - W(15.5, 21, 0)).length < 6 or (p - W(-20, 27, 0)).length < 5:
            continue
        p.z = ground(a, r)
        pine(m, L, p, rnd.uniform(3.4, 6.8), i)
    for i in range(46):
        a, r = rnd.uniform(0, math.tau), rnd.uniform(10.5, 15)
        if abs(math.cos(a) * r) < 2.6 and math.sin(a) > 0:
            continue
        m.rock(W(math.cos(a) * r, math.sin(a) * r, ground(a, r) + .02), rnd.uniform(.14, .80), mix("K#5f5a55", "K#7c766f", rnd.random()), i, n=18, m=12)
    for x, f, h, col, sg in ((-6.1, 9.9, 4.4, "C#23404f", "C#d9ccb0"), (5.2, 9.9, 4.4, "C#7a221c", "C#d8b878"), (-10.3, 3.6, 4.0, "C#7a221c", "C#d8b878"), (9.4, 3.6, 4.0, "C#23404f", "C#d9ccb0")):
        banner(m, W(x, f, -.45), h, col, sg)
    cliffs(m)
    grass(L)
    order = list(range(len(L.f)))  # shuffled, so that phones can draw only the first part
    rnd.shuffle(order)
    L.f, L.c = [L.f[i] for i in order], [L.c[i] for i in order]
    return m, L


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
            m.face((c, ring[i], ring[(i + 1) % 16]), "M#dfe6ee" if (i // 2) % 2 else "M#8c97a6")
    m.loft([(W(0, -.015, 0), .024, .024, "x"), (W(0, .015, 0), .024, .024, "x")], "M#39404c", n=10)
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
    m.loft(rings, ["K#5d4a3c", "K#6d5747", "K#7c6450", "K#8c725c", "K#a08569", "K#c0a585"], n=7)
    for i in range(5):
        a = math.tau * i / 5 + .3
        b = W(math.cos(a) * .27, math.sin(a) * .23, -.25)
        m.spike(b, b * 1.75 + W(0, 0, 1.0 + rnd.uniform(-.25, .3)), .13, "x", mix("K#5d4a3c", "K#8c725c", rnd.random()), thick=.9, n=5, segs=3)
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
    m = Set()  # sword pointing up, grip at the origin
    m.loft([(W(0, .10 * (i / 8) ** 2, .03 + 1.0 * i / 8), .010 if i < 8 else .002, (.042 - .008 * i / 8) if i < 8 else .003, "x") for i in range(9)], ["M#c9d4e2"] * 6 + ["M#f4f8ff"] * 2, n=6)
    m.loft([(W(0, 0, 0), .075, .085, "x"), (W(0, 0, .03), .075, .085, "x")], GOLD, n=12)
    m.loft([(W(0, 0, -.30), .024, .030, "x"), (W(0, 0, 0), .022, .028, "x")], "L#5a1a14", n=8)
    m.loft([(W(0, 0, -.33), .028, .034, "x"), (W(0, 0, -.30), .028, .034, "x")], GOLD, n=8)
    out["Blade"] = m
    m = Set()
    m.rock(W(0, 0, 0), .5, "K#4a332a", 4, squash=.95, n=14, m=10)
    out["Meteor"] = m
    m = Set()  # stone fist on a forearm that stands on the origin, fingers toward +X
    R1, R2 = "K#6f6a64", "K#918a82"
    for i in range(6):
        m.rock(W(.05 * math.sin(i * 2.1), .05 * math.cos(i * 1.7), -.3 + i * .55), .62 + .05 * math.sin(i * 3), mix(R1, "K#4b4744", .2 * (i % 3)), 20 + i, squash=.75, n=9, m=6)
    m.lathe([(.80, 2.55), (.86, 2.66), (.86, 2.84), (.80, 2.95)], [GOLD, GOLD, GOLD], n=20)
    m.box(W(-.05, 0, 3.55), (1.05, 1.50, 1.20), R1, taper=.92)
    for i in range(4):
        f = -.555 + i * .37
        h = (.04, .10, .08, .0)[i]
        m.box(W(.36, f, 4.20 + h), (.95, .33, .40), R2, taper=.86)
        m.box(W(.78, f, 3.68 + h), (.42, .33, .92), mix(R1, R2, .6), taper=.95)
        m.box(W(.45, f, 3.18), (.62, .31, .26), R1)
    m.box(W(1.02, -.10, 3.22), (.30, 1.15, .36), R2, yaw=.14, taper=.9)
    out["Fist"] = m
    m = Set()  # hawk body, looking along -Y; the wing is separate so it can flap
    H1, H2, H3 = "#4f86ff", "#a9cbff", "#ffffff"
    m.ball(W(0, 0, 0), (.24, .62, .22), "x", lambda j, k: H2 if j < 5 else H1, n=14, m=10)
    m.ball(W(0, -.62, .12), (.17, .22, .165), "x", H3, n=12, m=8)
    m.spike(W(0, -.78, .13), W(0, -1.10, -.02), .085, "x", "#ffd25e", bend=W(0, -.02, .08), thick=1, n=7, segs=5)
    for q in (1, -1):
        m.ball(W(q * .115, -.72, .175), (.03, .04, .03), "x", "#10204a", n=7, m=5)
        m.spike(W(q * .06, -.55, .26), W(q * .16, -.05, .40), .06, "x", H2, thick=.4, n=5)
        m.spike(W(q * .10, .05, -.16), W(q * .14, .10, -.52), .045, "x", "#ffd25e", thick=1, n=5, segs=3)
    for i in range(7):
        a = (i - 3) * .17
        m.spike(W(a * .25, .45, .02), W(math.sin(a) * 1.25, .55 + math.cos(a) * 1.05, .02 - abs(a) * .1), .10, "x", H3 if i % 2 else H2, thick=.18, n=5, segs=4)
    out["Hawk"] = m
    m = Set()
    m.loft([(W(.08, -.10, .06), .12, .10, "x"), (W(.80, -.34, .16), .10, .08, "x"), (W(1.70, -.22, .12), .06, .05, "x"), (W(2.05, -.05, .08), .02, .02, "x")], H3, n=8, hint=W(0, 0, 1))
    for r, n, ln, col, w in ((0, 15, 1.25, H1, .115), (1, 12, .78, H2, .11), (2, 10, .42, H3, .10)):
        for i in range(n):
            t = i / (n - 1)
            b = W(lerp(.12, 1.95, t), -.10 - .22 * math.sin(t * math.pi * .8) , .06 + .10 * math.sin(t * 2.6) + r * .025)
            m.spike(b, b + W(lerp(.02, 1.05, t ** 2) * ln, lerp(.80, .62, t) * ln * (1 + .25 * math.sin(t * 3)), -.04), w, "x", col, thick=.14, n=5, segs=4)
    out["HawkWing"] = m
    return out


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    out = os.path.abspath(args[0])
    os.makedirs(out, exist_ok=True)
    if "props" not in args:
        clear()
        m, L = arena()
        parts = [bake(m, "Set", rays=26, reach=2.4, skinned=False), bake(L, "Leaves", skinned=False, ao=False)]
        print("ARENA", [len(p["idx"]) // 3 for p in parts], write(os.path.join(out, "arena.bin"), parts) // 1024, "KB")
    clear()
    parts = [bake(p, name, skinned=False, ao=False) for name, p in props().items()]
    print("PROPS", write(os.path.join(out, "props.bin"), parts) // 1024, "KB")
