"""Outfits, headgear, back pieces and weapons on the shared skeleton. Faces come from faces.py, hair from hair.py.
blender -b -P art/wardrobe.py -- <out dir> [part ...]"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Matrix, Vector
from outfits import *

HC, HR = V(0, .020, 1.608), (.0745, .098, .110)   # skull centre and radii, as in hair.py
SKULL = np.load(os.path.join(CACHE, "skull.npy"))


def P(s, f, u):  # point relative to the head, in head radii
    return HC + V(s * HR[0], f * HR[1], u * HR[2])


def head_shape(x, y, z, k=1.0):
    """The real skull in units of the head radii: direction in, surface point out."""
    d = Vector((x * HR[0], -y * HR[1], z * HR[2]))
    if d.length < 1e-6:
        return x, y, z
    a = math.atan2(d.x, -d.y) % math.tau; p = math.acos(max(-1, min(1, d.z / d.length)))
    m, n = SKULL.shape; v, u = max(0, min(m - 1.001, p / PI * m - .5)), a / math.tau * n
    j, i = int(v), int(u); g = lambda q, w: float(SKULL[min(m - 1, q), w % n])
    r = lerp(lerp(g(j, i), g(j, i + 1), u - i), lerp(g(j + 1, i), g(j + 1, i + 1), u - i), v - j) / d.length
    return x * r, y * r, z * r


def surface(x, z, **k):
    p = head_shape(x, math.sqrt(max(0, 1 - x * x - z * z)), z)
    return HC + V(p[0] * HR[0], p[1] * HR[1], p[2] * HR[2])


def scalp(a, p):
    x, y, z = math.sin(p) * math.sin(a), math.sin(p) * math.cos(a), math.cos(p)
    q = head_shape(x, y, z); pt = HC + V(q[0] * HR[0], q[1] * HR[1], q[2] * HR[2])
    return pt, (pt - HC).normalized()


def chain_cloth(m, chain, n, width, col, off=None, taper=.6, edge=None, bulge=0):
    """A cloth strip that hangs along a tail chain."""
    off = off or V(0, 0, 0)
    pts = [BONES["%s%d" % (chain, i + 1)][1] for i in range(n)] + [BONES["%s%d" % (chain, n)][2]]
    rows, sub = [], 3
    for i in range(n * sub + 1):
        t = i / sub
        k = min(int(t), n - 1)
        p = pts[k].lerp(pts[k + 1], t - k) + off
        a, b = max(0, min(n - 1, int(t - .5))), max(0, min(n - 1, int(t - .5) + 1))
        fr = max(0, min(1, t - .5 - a))
        w = {"%s%d" % (chain, a + 1): 1 - fr, "%s%d" % (chain, b + 1): fr} if a != b else {"%s%d" % (chain, a + 1): 1}
        wd = width * lerp(1, taper, t / n) * (1 + bulge * math.sin(math.pi * min(1, t / n * .8)))
        rows.append((p, wd, w))
    cols = 6 if width > .2 else 2
    grid = []
    for p, wd, w in rows:
        row = []
        for k in range(cols + 1):
            x = (k / cols - .5) * 2
            row.append((p + V(x * wd / 2, -.012 * math.cos(x * 7) * (1 if cols > 2 else 0) + (.05 * abs(x) ** 2 if cols > 2 else 0), 0), w))
        grid.append(row)
    fr = [[m.vert(p + V(0, .004, 0), w) for p, w in row] for row in grid]
    bk = [[m.vert(p - V(0, .004, 0), w) for p, w in row] for row in grid]
    for i in range(len(grid) - 1):
        cc = edge if edge and i >= len(grid) - 3 else col
        for k in range(cols):
            m.face((fr[i][k], fr[i][k + 1], fr[i + 1][k + 1], fr[i + 1][k]), cc)
            m.face((bk[i][k + 1], bk[i][k], bk[i + 1][k], bk[i + 1][k + 1]), cc)
        for k in (0, cols):
            m.face((fr[i][k], bk[i][k], bk[i + 1][k], fr[i + 1][k]), cc)
    for i in (0, len(grid) - 1):
        for k in range(cols):
            m.face((fr[i][k], fr[i][k + 1], bk[i][k + 1], bk[i][k]), edge or col)


def scarf(m, col, dark):
    """Two loose turns of cloth around the neck with folds running along them, and two tails."""
    n, c = 72, 26
    for turn, (u, r, h, d) in enumerate(((1.418, .100, .036, .021), (1.462, .088, .034, .019))):
        ids = []
        for i in range(n):
            a = math.tau * i / n; ax = V(math.sin(a), math.cos(a), 0)
            r2 = r + .006 * math.sin(a * 2 + turn) + .010 * max(0, math.cos(a)); ctr = V(0, .008, u + (.012 if turn else -.010) * -math.cos(a) + .006 * math.sin(a * 3 + turn * 2)) + ax * r2
            ring = []
            for k in range(c):
                b = math.tau * k / c
                f = 1 + .13 * math.sin(b * 5 + a * 2.0 + turn) + .07 * math.sin(b * 9 - a * 3) + .05 * math.sin(a * 11 + b * 2)
                ring.append(m.vert(ctr + ax * math.cos(b) * d * f + Vector((0, 0, math.sin(b) * h * f * .72)), {"chest": .72, "neck": .28}))
            ids.append(ring)
        for i in range(n):
            for k in range(c):
                m.face((ids[i][k], ids[(i + 1) % n][k], ids[(i + 1) % n][(k + 1) % c], ids[i][(k + 1) % c]), col)
    cloth_tail(m, "tailA", 5, .105, col, V(.034, -.028, 0), taper=.9, edge=dark)
    cloth_tail(m, "tailA", 4, .090, col, V(-.026, -.018, .01), taper=.9, edge=dark)


def plate(m, a0, a1, rows, col, w, lift=.0, cols=10, thick=.008, rim=None):
    """Curved plate wrapped around the body: rows of (u, rx, ry)."""
    outer = [[m.vert(V(math.sin(lerp(a0, a1, k / cols)) * (rx + lift), math.cos(lerp(a0, a1, k / cols)) * (ry + lift), u), w) for k in range(cols + 1)] for u, rx, ry in rows]
    inner = [[m.vert(V(math.sin(lerp(a0, a1, k / cols)) * (rx + lift - thick), math.cos(lerp(a0, a1, k / cols)) * (ry + lift - thick), u), w) for k in range(cols + 1)] for u, rx, ry in rows]
    for j in range(len(rows) - 1):
        for k in range(cols):
            m.face((outer[j][k], outer[j + 1][k], outer[j + 1][k + 1], outer[j][k + 1]), col)
            m.face((inner[j][k + 1], inner[j + 1][k + 1], inner[j + 1][k], inner[j][k]), col)
        for k in (0, cols):
            m.face((outer[j][k], inner[j][k], inner[j + 1][k], outer[j + 1][k]), rim or col)
    for j in (0, len(rows) - 1):
        for k in range(cols):
            m.face((outer[j][k], outer[j][k + 1], inner[j][k + 1], inner[j][k]), rim or col)


# ---------- headgear ----------
def mask_shape(k=1.05, low=-1.1, high=-.16):
    def f(x, y, z):
        a = head_shape(x, y, z)
        q = k if low < z < high and y > -.55 else .90
        return tuple(v * q for v in a)
    return f


def gear_headband():
    m = Mesh()
    m.loft([(P(0, 0, u), HR[0] * r, HR[1] * r, "head") for u, r in ((.30, 1.02), (.31, 1.11), (.56, 1.07), (.57, .99))], "B", n=40, caps=(False, False))
    plate_pts = [(P(math.sin(a) * 1.115, math.cos(a) * 1.115, .44), V(math.sin(a), math.cos(a), .15), .030) for a in [lerp(-.62, .62, i / 10) for i in range(11)]]
    m.strip(plate_pts, .03, "head", "M#a7adb6", thick=.004)
    for a in (-.55, .55):
        m.ball(P(math.sin(a) * 1.16, math.cos(a) * 1.16, .44), (.003,) * 3, "head", "M#6d727a", n=8, m=6)
    m.ball(P(0, -1.08, .44), (.016, .014, .015), "head", "B", n=10, m=8)
    for q in (1, -1):
        m.strip([(P(q * (.08 + i * .05), -1.10 - .10 * math.sin(i * .8), .40 - i * .26), V(q * .3, -1, 0), .030 - i * .002) for i in range(8)], .03, "head", "B:.85", thick=.003)
    return m


def gear_halfmask():
    m = Mesh()
    m.ball(HC, HR, "head", "B", n=56, m=44, shape=mask_shape())
    m.loft([(V(0, -.010, 1.40), .078, .074, {"chest": 1}), (V(0, -.008, 1.46), .062, .062, {"neck": 1}), (V(0, -.004, 1.53), .060, .064, {"head": 1})], "B:.85", n=24, caps=(False, False))
    return m


def carved(m, col, shape, wrap=True):
    def f(x, y, z):
        a = shape(*head_shape(x, y, z, .8))
        return a if y > -.05 else tuple(v * .8 for v in a)
    m.ball(HC, HR, "head", col, n=64, m=48, shape=f)
    if wrap:
        m.loft([(P(0, -.02, u), HR[0] * r, HR[1] * r, "head") for u, r in ((.02, 1.02), (.03, 1.07), (.12, 1.07), (.13, 1.02))], "B", n=36, caps=(False, False))


def eyeholes(m, y=.0, tilt=.5, glow=None):
    for q in (1, -1):
        c = surface(q * .40, -.075) + V(0, .0105 + y, 0)
        pts = [(-.021, -.003), (-.008, .006), (.010, .009), (.024, .012), (.014, -.004), (-.004, -.008)]
        ids = [m.vert(c + V(q * a, -.10 * abs(a) * abs(a) * 30, b * 1.0 + a * tilt * .3), "head") for a, b in pts]
        mid = m.vert(c + V(0, .001, 0), "head")
        for i in range(len(ids)):
            m.face((mid, ids[i], ids[(i + 1) % len(ids)]), "W#050405")
        if glow:
            m.ball(c + V(q * .001, .0012, .001), (.0055, .0022, .0050), "head", glow, n=10, m=8)


def gear_oni():
    m = Mesh()
    def s(x, y, z):
        k = 1.085
        if y > .2:
            k += .10 * math.exp(-((abs(x) - .36) / .22) ** 2 - ((z - .16) / .10) ** 2) + .07 * math.exp(-((abs(x) - .50) / .16) ** 2 - ((z + .34) / .12) ** 2)
        return x * k, y * k, z * k
    carved(m, "A", s); eyeholes(m, .012, .9, "G#ff9a3c")
    for q in (1, -1):
        m.spike(P(q * .44, .80, .62), P(q * .92, .98, 1.72), .021, "head", "P#e9dcc2", bend=V(q * .030, .030, 0), thick=1, n=12, segs=9)
        m.loft([(P(q * .42, .76, .55), .026, .026, "head"), (P(q * .47, .82, .72), .023, .023, "head")], "M#b99b5a", n=14)
        m.spike(P(q * .24, 1.06, -.62), P(q * .27, 1.17, -.36), .0065, "head", "P#f3ead6", thick=1, n=8)
        for i in range(12):
            t = i / 11
            m.spike(P(q * lerp(.14, .74, t), 1.10 - .28 * t, .14 + .10 * t), P(q * lerp(.20, .92, t), 1.16 - .26 * t, .22 + .14 * t), .0032, "head", "C#141012", n=4, segs=2)
    m.loft([(P(x, 1.085 - .30 * x * x, -.62), .004, .013 * (1 - abs(x) * 1.4) + .002, "head") for x in [lerp(-.30, .30, i / 10) for i in range(11)]], "W#1a0506", n=8, hint=V(0, 1, 0))
    return m


def gear_fox():
    m = Mesh()
    def s(x, y, z):
        k = 1.085
        if y > .1:
            k += .34 * math.exp(-(x / .26) ** 2 - ((z + .38) / .17) ** 2)
        return x * k * (1 - .10 * smooth(-z * 1.2)), y * k, z * k
    carved(m, "P#f2ece1", s); eyeholes(m, .012, 1.3)
    for q in (1, -1):
        m.spike(P(q * .52, .42, .80), P(q * .74, .40, 1.62), .034, "head", "P#f2ece1", thick=.42, n=12, segs=7)
        m.spike(P(q * .53, .52, .84), P(q * .72, .47, 1.44), .021, "head", "T", thick=.35, n=10, segs=6)
        for i in range(3):  # painted whisker strokes
            m.strip([(surface(q * lerp(.44, .74, t), -.30 - i * .09 + t * .06) + V(0, .0135 - .005 * t, 0), V(q * .6, 1, 0), .006 * (1 - t * .6)) for t in (0, .33, .66, 1)], .006, "head", "T", thick=.0015)
        m.strip([(surface(q * lerp(.16, .60, t), .10 + .20 * t) + V(0, .0135, 0), V(q * .3, 1, .2), .010 * math.sin(PI * (t * .8 + .1))) for t in [i / 6 for i in range(7)]], .01, "head", "T", thick=.0015)
    m.ball(P(0, 1.475, -.36), (.009, .007, .007), "head", "C#141012", n=12, m=8)
    m.strip([(surface(0, z) + V(0, .014, 0), V(0, 1, .4), .016 * k) for z, k in ((.70, .2), (.56, 1), (.42, .8), (.26, .15))], .01, "head", "T", thick=.0015)
    return m


def gear_crow():
    m = Mesh()
    def s(x, y, z):
        k = 1.085
        if y > .1:
            k += .95 * math.exp(-(x / .20) ** 2 - ((z + .30) / .13) ** 2) * smooth(y)
        return x * k, y * k, z * k - (.18 * max(0, k - 1.5))
    carved(m, "X#17151a", s); eyeholes(m, .012, .4, "G#ff2a1c")
    rnd = random.Random(2)
    for i in range(60):
        q = 1 if i % 2 else -1
        a, p = rnd.uniform(.55, 1.6) * q, rnd.uniform(.35, 1.25)
        b, n = scalp(a, p)
        m.spike(b + n * .006, b + n * .016 + V(q * .020, -.070, .030 + rnd.uniform(-.01, .03)), .0125, "head", "V:%.2f" % rnd.uniform(.5, 1.2), thick=.22, n=6, segs=4)
    return m


def gear_straw():
    m = Mesh()
    top = P(0, -.05, 1.55)
    m.loft([(top + V(0, -.02, -.155), .300, .300, "head"), (top + V(0, -.02, -.150), .304, .304, "head"), (top + V(0, -.012, -.080), .175, .175, "head"), (top + V(0, -.004, -.020), .060, .060, "head"), (top, .008, .008, "head")], ["C#8a6a38", "C#b8935a", "C#a98450", "C#8a6a38"], n=64)
    m.loft([(top + V(0, -.015, -.112), .238, .238, "head"), (top + V(0, -.014, -.100), .216, .216, "head")], "B", n=64, caps=(False, False))
    for q in (1, -1):
        m.strip([(P(q * 1.10, -.05, .55), V(q, 0, 0), .012), (P(q * 1.10, .05, -.2), V(q, 0, 0), .010), (P(q * .75, .30, -1.0), V(q, .3, -.4), .010), (P(q * .05, .55, -1.22), V(0, .4, -1), .010)], .01, "head", "B", thick=.002)
    return m


def gear_hood():
    m = Mesh()
    def f(x, y, z):
        a = head_shape(x, y, z, .3); k = 1.24
        if y > .25:
            k = lerp(1.24, .84, smooth((y - .25) / .25) * smooth((1.0 - abs(x)) / .28) * smooth((.88 - z) / .2))
        zz = a[2] * k + (.16 * smooth((z - .4) / .5) if y < .4 else 0)
        return a[0] * k, a[1] * k - .07, zz
    m.ball(HC, HR, "head", "A", n=48, m=36, shape=f)
    m.loft([(V(0, -.018, 1.385), .150, .126, "chest"), (V(0, -.016, 1.44), .118, .110, "chest"), (V(0, -.016, 1.51), .104, .104, {"neck": 1}), (V(0, -.014, 1.57), .108, .110, "head")], "A:.75", n=30, caps=(False, False))
    return m


def gear_kabuto():
    m = Mesh()
    def f(x, y, z):
        a = head_shape(x, y, z, .3); k = 1.17 if z > .20 else .92
        return tuple(v * k for v in a)
    m.ball(HC, HR, "head", "A", n=48, m=36, shape=f)
    for i in range(14):  # ridges
        a = math.tau * i / 14
        m.loft([(P(math.sin(a) * math.sin(p) * 1.18, math.cos(a) * math.sin(p) * 1.18, math.cos(p) * 1.19), .0035, .0035, "head") for p in [lerp(.12, 1.33, k / 8) for k in range(9)]], "M#a98a4c", n=6, hint=V(math.cos(a), -math.sin(a), 0))
    m.strip([(P(math.sin(a) * 1.30, math.cos(a) * 1.42, .30 - .05 * abs(a)), V(math.sin(a) * .4, math.cos(a) * .4, 1), .050) for a in [lerp(-1.1, 1.1, i / 12) for i in range(13)]], .05, "head", "A:.7", thick=.006)
    for j in range(4):  # neck guard
        plate(m, 1.15, math.tau - 1.15, [(HC.z + .012 - j * .034, .128 + j * .020, .146 + j * .020), (HC.z - .024 - j * .034, .140 + j * .020, .158 + j * .020)], "A", "head", cols=24, thick=.005, rim="T")
    for q in (1, -1):  # crescent crest
        m.spike(P(0, 1.30, .56), P(q * 1.25, 1.22, 2.05), .022, "head", "M#d6ae58", bend=V(q * .050, .010, -.030), thick=.30, n=10, segs=12)
    m.ball(P(0, 1.33, .58), (.018, .008, .018), "head", "M#d6ae58", n=16, m=10)
    return m


GEAR = {"headband": gear_headband, "halfmask": gear_halfmask, "oni": gear_oni, "fox": gear_fox, "crow": gear_crow, "straw": gear_straw, "hood": gear_hood, "kabuto": gear_kabuto}


# ---------- back pieces ----------
def back_scarf():
    m = Mesh(); scarf(m, "B", "B:.6"); return m


def back_cape():
    m = Mesh()
    m.loft([(V(0, -.008, 1.375), .182, .122, "chest"), (V(0, -.008, 1.41), .160, .116, "chest"), (V(0, -.008, 1.455), .092, .086, "chest"), (V(0, -.008, 1.46), .082, .078, "chest")], "B", n=30, caps=(False, False))
    chain_cloth(m, "tailA", 5, .46, "B", V(0, -.030, -.02), taper=1.35, edge="T"); m.ball(V(0, .108, 1.42), (.020, .010, .020), "chest", "M#d6ae58", n=14, m=8)
    return m


def back_scroll():
    m = Mesh(); d = V(.82, 0, .57).normalized(); c = V(0, -.200, 1.22)
    m.loft([(c + d * t, r, r, "chest") for t, r in ((-.30, .020), (-.295, .078), (-.27, .080), (-.268, .066), (.268, .066), (.27, .080), (.295, .078), (.30, .020))], ["D#4a2d1b", "D#4a2d1b", "D#4a2d1b", "C#d8c9a4", "D#4a2d1b", "D#4a2d1b", "D#4a2d1b"], n=24, hint=V(0, 1, 0))
    for t in (-.12, .12):
        m.loft([(c + d * (t - .014), .070, .070, "chest"), (c + d * (t + .014), .070, .070, "chest")], "T", n=24, hint=V(0, 1, 0), caps=(False, False))
    m.strip([(V(lerp(.165, -.150, t), .128 + .016 * math.sin(PI * t), lerp(1.40, 1.05, t)), V(0, 1, .1), .026, {"chest": smooth((lerp(1.40, 1.05, t) - 1.14) / .1), "spine": 1 - smooth((lerp(1.40, 1.05, t) - 1.14) / .1)}) for t in [i / 9 for i in range(10)]], .026, "chest", "T", thick=.006)
    return m


def back_wings():
    m = Mesh(); rnd = random.Random(3)
    for q in (1, -1):
        for r, (n, ln, wd) in enumerate(((13, .62, .030), (12, .40, .028), (10, .22, .026))):
            for i in range(n):
                t = i / (n - 1)
                b = V(q * (.050 + .30 * t), -.135 - .055 * math.sin(PI * t), 1.33 + .20 * math.sin(t * 1.9) - r * .004)
                e = b + V(q * lerp(.05, .62, t ** 1.4) * ln * 1.3, -.05 - .03 * r, -lerp(1.0, .35, t ** 1.6) * ln)
                m.spike(b, e, wd, "chest", "V:%.2f" % (rnd.uniform(.55, 1.1) + r * .15), bend=V(q * .02, -.02, .03), thick=.13, n=6, segs=7, hint=V(1, 0, .4 * q))
        m.loft([(V(q * .03, -.120, 1.30), .020, .020, "chest"), (V(q * .16, -.165, 1.46), .022, .022, "chest"), (V(q * .36, -.150, 1.52), .012, .012, "chest")], "V:.7", n=10)
    return m


def back_drums():
    m = Mesh(); n, R, hc = 64, .40, V(0, -.31, 1.44)
    ids = []
    for i in range(n):
        a = math.tau * i / n; ax = V(math.sin(a), 0, math.cos(a))
        ids.append([m.vert(hc + ax * (R + .011 * math.cos(b)) + V(0, 1, 0) * .011 * math.sin(b), "chest") for b in [math.tau * k / 10 for k in range(10)]])
    for i in range(n):
        for k in range(10):
            m.face((ids[i][k], ids[(i + 1) % n][k], ids[(i + 1) % n][(k + 1) % 10], ids[i][(k + 1) % 10]), "M#d6ae58")
    for i in range(7):
        a = math.radians(-120 + i * 40); p = hc + V(math.sin(a) * R, 0, math.cos(a) * R); y = V(0, 1, 0)
        m.loft([(p - y * .045, .044, .044, "chest"), (p - y * .040, .054, .054, "chest"), (p, .062, .062, "chest"), (p + y * .040, .054, .054, "chest"), (p + y * .045, .044, .044, "chest")], ["M#d6ae58", "X#7a1712", "X#7a1712", "M#d6ae58"], n=26)
        m.loft([(p + y * .045, .044, .044, "chest"), (p + y * .048, .010, .010, "chest")], "C#e6dcc4", n=26)
    m.loft([(V(0, -.10, 1.30), .012, .012, "chest"), (V(0, -.31, 1.05), .012, .012, "chest")], "M#d6ae58", n=8)
    return m


BACK = {"scarf": back_scarf, "cape": back_cape, "scroll": back_scroll, "wings": back_wings, "drums": back_drums}


# ---------- weapons: "hold_*" sits in the hand along the grip bone, "worn_*" is how it is carried ----------
GRIP = BONES["staff"][1]


def blade(m, g, d, up, w, length, width=.016, curve=.05, thick=.0036, grip=.24, guard=.036, steel="M#c9d0d8", wrap="C#17151a"):
    """A curved blade along d from grip point g; up is the direction of the cutting edge."""
    d, up = Vector(d).normalized(), Vector(up).normalized()
    side = d.cross(up).normalized()
    m.loft([(g - d * grip * .62, .0125, .0100, w), (g - d * grip * .60, .0155, .0120, w), (g, .0145, .0112, w), (g + d * grip * .38, .0150, .0116, w)], wrap, n=12, hint=up)
    for i in range(7):  # cord crossings
        m.loft([(g + d * grip * (-.52 + i * .13), .0166, .0128, w), (g + d * grip * (-.49 + i * .13), .0166, .0128, w)], "T", n=12, hint=up, caps=(False, False))
    m.loft([(g - d * grip * .66, .0140, .0115, w), (g - d * grip * .60, .0165, .0130, w)], "M#a98a4c", n=12, hint=up)
    b = g + d * grip * .40
    m.loft([(b, guard * .9, guard * .8, w), (b + d * .003, guard, guard * .9, w), (b + d * .007, guard, guard * .9, w), (b + d * .010, guard * .9, guard * .8, w)], "M#4b463e", n=28, hint=up)
    N, prev = 16, None
    for i in range(N + 1):
        t = i / N
        c = b + d * (.010 + length * t) - up * curve * (t * t) * length
        wd = width * (1 - .22 * t) * (1 if t < .93 else max(.04, (1 - t) / .07))
        q = [m.vert(c + up * wd, w), m.vert(c + side * thick * (1 - .4 * t) - up * wd * .35, w), m.vert(c - up * wd, w), m.vert(c - side * thick * (1 - .4 * t) - up * wd * .35, w)]
        if prev:
            for k in range(4):
                m.face((prev[k], q[k], q[(k + 1) % 4], prev[(k + 1) % 4]), "M#eef3f8" if k in (0, 3) else steel)
        prev = q
    m.face(prev, steel)


def sheath(m, a, d, up, w, length, r=.021, col="X#141217", curve=.05):
    d, up = Vector(d).normalized(), Vector(up).normalized()
    N = 12
    m.loft([(a + d * length * i / N - up * curve * (i / N) ** 2 * length, r * (1 - .18 * i / N), r * .62 * (1 - .18 * i / N), w) for i in range(N + 1)], [("M#a98a4c" if i in (0, N - 1) else col) for i in range(N)], n=14, hint=up)
    for t in (.16, .24):
        m.loft([(a + d * length * t, r * 1.08, r * .72, w), (a + d * length * (t + .025), r * 1.08, r * .72, w)], "T", n=14, hint=up)


FWD, UPV = V(0, 1, 0), V(0, 0, 1)


def weapon(kind):
    h, b = Mesh(), Mesh()
    if kind == "katana":
        blade(h, GRIP, FWD, V(0, 0, -1), "staff", .68)
        a, d = V(.165, .085, 1.055), V(.10, -1, -.32); sheath(b, a, d, UPV, "hips", .66); blade(b, a - Vector(d).normalized() * .105, d, UPV, "hips", .02)
    elif kind == "odachi":
        blade(h, GRIP, FWD, V(0, 0, -1), "staff", 1.02, .022, .06, .0045, .34, .044)
        a, d = V(-.215, -.150, 1.52), V(.62, -.02, -.95); sheath(b, a, d, V(.8, 0, .5), "chest", .98, .026); blade(b, a - Vector(d).normalized() * .15, d, V(.8, 0, .5), "chest", .02, .022, 0, .0045, .34, .044)
    elif kind == "daggers":
        blade(h, GRIP, FWD, V(0, 0, -1), "staff", .27, .015, .10, .0036, .15, .020)
        g2 = SH + ARMDIR * (UP + FORE + HAND - .014) + Vector((-math.sin(ARM), 0, -math.cos(ARM))) * .021; blade(h, g2, -FWD, V(0, 0, -1), "handL", .27, .015, .10, .0036, .15, .020)
        for q in (1, -1):
            a, d = V(q * .075, -.150, 1.075), V(q * .9, 0, -.42); sheath(b, a, d, UPV, "hips", .24, .017); blade(b, a - Vector(d).normalized() * .065, d, UPV, "hips", .02, .015, 0, .0036, .15, .020)
    elif kind == "scythe":
        d = FWD
        h.loft([(GRIP + d * t + V(0, 0, .03 * math.sin(t * 3)), r, r, "staff") for t, r in [(lerp(-.70, .80, i / 12), .0145) for i in range(13)]], "D#2f1f17", n=12)
        for t in (-.3, .0, .25):
            h.loft([(GRIP + d * t, .0175, .0175, "staff"), (GRIP + d * (t + .09), .0175, .0175, "staff")], "T", n=12)
        top, prev, N = GRIP + d * .78 + V(0, 0, .02), None, 18
        for i in range(N + 1):
            t = i / N; ang = t * 1.55
            c = top + d * (.10 * math.sin(ang) + .02) + V(0, 0, -1) * (.60 * math.sin(ang * .98) * .92) + d * (-.32 * t * t)
            tan = V(0, -.4 * t, -1).normalized(); wd = .040 * (1 - t) ** .6 + .001; o = V(1, 0, 0).cross(tan).normalized()
            q = [h.vert(c + o * wd, "staff"), h.vert(c + V(.0045 * (1 - t), 0, 0), "staff"), h.vert(c - o * wd * .5, "staff"), h.vert(c - V(.0045 * (1 - t), 0, 0), "staff")]
            if prev:
                for k in range(4):
                    h.face((prev[k], q[k], q[(k + 1) % 4], prev[(k + 1) % 4]), "M#dfe5ec" if k in (0, 3) else "M#5a5f68")
            prev = q
        h.loft([(top - d * .05, .024, .024, "staff"), (top + d * .05, .026, .026, "staff")], "M#a98a4c", n=16)
        R = Matrix.Rotation(math.radians(58), 3, "Y") @ Matrix.Rotation(math.radians(-90), 3, "X")
        b.v = [V(0, -.175, 1.18) + R @ (v - GRIP) for v in h.v]; b.w = [{"chest": 1.0} for _ in h.w]; b.f, b.c = list(h.f), list(h.c)
    elif kind == "fan":
        N = 15
        for i in range(N):
            a0, a1 = lerp(-1.15, 1.15, i / N), lerp(-1.15, 1.15, (i + 1) / N)
            p = lambda a, r, o: GRIP + FWD * (.10 + math.cos(a) * r) + V(0, 0, math.sin(a) * r) + V(o, 0, 0)
            for r0, r1, col in ((.10, .27, "B"), (.27, .38, "A"), (.38, .405, "T")):
                o0, o1 = (.006, -.006) if i % 2 else (-.006, .006)
                q = [h.vert(p(a0, r0, o0), "staff"), h.vert(p(a0, r1, o0), "staff"), h.vert(p(a1, r1, o1), "staff"), h.vert(p(a1, r0, o1), "staff")]
                h.face(q, col); q2 = [h.vert(h.v[x] + V(.0015, 0, 0), "staff") for x in q]; h.face(tuple(reversed(q2)), col)
            h.loft([(GRIP + FWD * .02, .003, .003, "staff"), (p(a0, .40, 0), .0022, .0022, "staff")], "M#8d929a", n=6)
        h.loft([(GRIP - FWD * .06, .013, .010, "staff"), (GRIP + FWD * .10, .016, .012, "staff")], "L#241a14", n=12)
        b.loft([(V(-.155, -.03, 1.075), .022, .013, "hips"), (V(-.185, -.21, .93), .017, .011, "hips")], "B", n=12); b.loft([(V(-.150, .015, 1.11), .013, .010, "hips"), (V(-.155, -.03, 1.075), .016, .012, "hips")], "M#8d929a", n=12)
    elif kind in ("staff", "ringstaff"):
        d = FWD; W = "staff"
        h.loft([(GRIP + d * t, r, r, W) for t, r in ((-.72, .010), (-.70, .017), (-.2, .0145), (.3, .0145), (.80, .016))], "D#3b271c", n=14)
        for t in (-.66, .12, .72):
            h.loft([(GRIP + d * t, .015, .015, W), (GRIP + d * (t + .004), .021, .021, W), (GRIP + d * (t + .034), .021, .021, W), (GRIP + d * (t + .038), .015, .015, W)], "M#b99b5a", n=16, caps=(False, False))
        top = GRIP + d * .92
        if kind == "staff":
            h.ball(top - d * .02, (.046,) * 3, W, "G#8fc8ff", n=22, m=14)
            for i in range(5):
                a = math.tau * i / 5 + .4; ax = V(math.cos(a), 0, math.sin(a))
                h.spike(top - d * .12 + ax * .012, top + d * .10 + ax * .022, .011, W, "M#b99b5a", bend=ax * .075, thick=1, segs=9, n=8)
        else:
            n, ids = 40, []
            for i in range(n):
                a = math.tau * i / n; ax = V(0, math.cos(a), math.sin(a))
                ids.append([h.vert(top + ax * (.105 + .010 * math.cos(q)) + V(1, 0, 0) * .010 * math.sin(q), W) for q in [math.tau * k / 10 for k in range(10)]])
            for i in range(n):
                for k in range(10):
                    h.face((ids[i][k], ids[(i + 1) % n][k], ids[(i + 1) % n][(k + 1) % 10], ids[i][(k + 1) % 10]), "M#b99b5a")
            h.spike(top + d * .10, top + d * .20, .014, W, "M#b99b5a", thick=1, n=10)
            for q in (1, -1):
                for j in range(2):
                    h.ball(top + V(0, -.02 + j * .05, q * .130), (.005, .024, .024), W, "M#d6ae58", n=16, m=8)
    return h, b


WEAPONS = ("katana", "daggers", "odachi", "scythe", "fan", "staff", "ringstaff")


def parts():
    """name -> (builder, subdivision, cloth folds)"""
    out = {}
    for k in OUTFITS:
        for s in "mf":
            out["outfit_%s_%s" % (k, s)] = (lambda k=k, s=s: outfit(k, s), 0, 0)
    for k, f in GEAR.items():
        out["gear_" + k] = (f, 0, 0)
    for k, f in BACK.items():
        out["back_" + k] = (f, 1 if k in ("scarf", "cape") else 0, .002)
    for k in WEAPONS:
        out["hold_" + k] = (lambda k=k: weapon(k)[0], 0, 0); out["worn_" + k] = (lambda k=k: weapon(k)[1], 0, 0)
    return out


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    out = os.path.abspath(args[0]); os.makedirs(os.path.join(out, "lite"), exist_ok=True)
    clear()
    b = Body("m"); body = Mesh(); body.v = [Vector(p) for p in b.P]; body.f = [tuple(dict.fromkeys(int(i) for i in f)) for f in b.F]
    todo = parts()
    for name in args[1:] or todo:
        fn, sub, fold = todo[name]
        m = fn(); extra = {}; occ = () if name.startswith("hold_") else (body,)
        if isinstance(m, Kit):
            extra["skin"] = m.skin; kb = m.b; m = m.m
            o = Mesh(); o.v = [Vector(p) for p in kb.P]; o.f = body.f; occ = (o,)
        if not m.f:
            print("EMPTY", name); continue
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        size = write(os.path.join(out, name + ".bin"), [bake(m, name, subdiv=sub, fold=fold, occluders=occ, rays=24, reach=.14)], extra)
        n = len(m.f) * (2 if max(map(len, m.f)) > 3 else 1)  # a lighter copy for phones
        lite = min(1, max(1300, n * (.22 if n > 30000 else .34)) / n)
        write(os.path.join(out, "lite", name + ".bin"), [bake(m, name, occluders=occ, rays=14, reach=.14, lite=lite)], extra)
        print("PART", name, n, "triangles", size // 1024, "KB; lite", os.path.getsize(os.path.join(out, "lite", name + ".bin")) // 1024, "KB", flush=True)
