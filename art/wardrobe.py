"""Outfits, headgear, back pieces and weapons on the shared skeleton. Faces come from faces.py, hair from hair.py.
blender -b -P art/wardrobe.py -- <out dir> [part ...]"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Matrix, Vector
from pieces import *
from arms import *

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
def collar(a, z=1.484):
    """What a mask would push down into the neck is tucked inside instead, so its lower edge is a clean line."""
    h = (z - HC[2]) / HR[2]
    return a if a[2] > h else (a[0] * .45, a[1] * .45, h)


def mask_shape(k=1.05, low=-1.1, high=-.16):
    def f(x, y, z):
        a = head_shape(x, y, z)
        return collar(tuple(v * k for v in a)) if low < z < high and y > -.55 else tuple(v * .50 for v in a)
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
    m.loft([(V(0, .006, 1.477), .066, .066, "neck"), (V(0, .006, 1.478), .070, .070, "neck"), (V(0, .006, 1.486), .0705, .0705, "neck"), (V(0, .006, 1.50), .062, .068, {"neck": 1}), (V(0, .004, 1.535), .064, .070, "head")], "B:.85", n=36, caps=(False, False))
    return m


def carved(m, col, shape, wrap=True):
    def f(x, y, z):
        a = shape(*head_shape(x, y, z, .8))
        return collar(a) if y > -.05 else tuple(v * .5 for v in a)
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
    carved(m, "X#7c1613", s); eyeholes(m, .012, .9, "G#ff9a3c")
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


def cowl(m, n=72, rows=15):
    """The foot of a hood: it slides over the shoulders and ends in soft waves, a little longer in front and behind."""
    E = np.load(os.path.join(CACHE, "cloth.npy"))  # art/hair.py measures it from the outfits
    def deep(x, z, back):
        u, v = min(47.99, max(0, (x + .24) / .01)), min(45.99, max(0, (z - 1.10) / .01)); i, j = int(u), int(v); a, b = u - i, v - j; G = E[0 if back else 1]; return (G[j, i] * (1 - a) + G[j, i + 1] * a) * (1 - b) + (G[j + 1, i] * (1 - a) + G[j + 1, i + 1] * a) * b
    out, inn = [], []
    for k in range(n):
        a = math.tau * k / n; sx, cy = math.sin(a), math.cos(a); line = [(.106, 1.565), (.103, 1.520)]
        for q in range(34):  # down the shoulder and the chest, as far as the cloth beneath stands out
            z, r = 1.495 - .008 * q, line[-1][0]
            while r < .235 and deep(sx * r, z, cy < 0) > abs(cy) * r - .002: r += .002
            line.append((r + (.010 if q > 3 else .004), z))
        for _ in range(3): line = [line[0]] + [((line[t - 1][0] + 2 * line[t][0] + line[t + 1][0]) / 4, line[t][1]) for t in range(1, len(line) - 1)] + [line[-1]]
        L = .205 + .040 * cy * cy + .007 * math.sin(a * 9 + .7); step = [0]
        for t in range(1, len(line)): step.append(step[-1] + math.dist(line[t], line[t - 1]))
        R, Q = [], []
        for h in range(rows):
            t = h / (rows - 1); d = min(L * t, step[-1] - 1e-4); g = max(i for i in range(len(step) - 1) if step[i] <= d); f = (d - step[g]) / (step[g + 1] - step[g]); r, z = lerp(line[g][0], line[g + 1][0], f), lerp(line[g][1], line[g + 1][1], f); r += .0045 * t * math.sin(a * 9 + .7)
            x = sx * r; side = smooth((abs(x) - .13) / .10) * .40; w = {"head": 1.} if h == 0 else {"neck": 1.} if h < 3 else {"chest": 1 - side, "armL" if x > 0 else "armR": side} if side > .01 else {"chest": 1.}
            R.append(m.vert(V(x, cy * r - .016, z), w)); Q.append(m.vert(V(sx * (r - .005), cy * (r - .005) - .016, z - .002), w))
        out.append(R); inn.append(Q)
    for k in range(n):
        A, B, C, D = out[k], out[(k + 1) % n], inn[k], inn[(k + 1) % n]
        for h in range(rows - 1): col = "A:.55" if h == rows - 2 else "A:.75"; m.face((A[h], A[h + 1], B[h + 1], B[h]), col); m.face((C[h], D[h], D[h + 1], C[h + 1]), "A:.40")
        m.face((A[-1], C[-1], D[-1], B[-1]), "A:.55")


def gear_hood():
    m = Mesh()
    def f(x, y, z):
        a = head_shape(x, y, z, .3); k = 1.24
        if y > .25:
            k = lerp(1.24, .84, smooth((y - .25) / .25) * smooth((1.0 - abs(x)) / .28) * smooth((.88 - z) / .2))
        zz = a[2] * k + (.16 * smooth((z - .4) / .5) if y < .4 else 0)
        return a[0] * k, a[1] * k - .07, zz
    m.ball(HC, HR, "head", "A", n=48, m=36, shape=f)
    cowl(m)
    return m


def gear_kabuto():
    m = Mesh()
    def f(x, y, z):
        a = head_shape(x, y, z, .3); k = 1.17 if z > .20 else .50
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


# ---------- porcelain animal masks: a shell over the face, painted by hand ----------
def G2(x, z, cx, cz, sx, sz):
    return math.exp(-((x - cx) / sx) ** 2 - ((z - cz) / sz) ** 2)


_PROFILE = {}


def skull_at(a, z):
    """How far the face reaches from the head's axis, at angle a and height z."""
    k = a / .02; i = math.floor(k); f = k - i
    def col(i):
        if i not in _PROFILE:
            out = [0.0] * 121; last = None  # heights from -1.4 to 1.0
            for j in range(181):
                b, _ = scalp(i * .02, .05 + 2.95 * j / 180); q = b - HC; h, r = q.z / HR[2], math.hypot(q.x, q.y)
                if last:
                    lo, hi = sorted((h, last[0]))
                    for n in range(max(0, math.ceil((lo + 1.4) * 50)), min(120, math.floor((hi + 1.4) * 50)) + 1):
                        t = ((n / 50 - 1.4) - last[0]) / ((h - last[0]) or 1e-9); out[n] = max(out[n], lerp(last[1], r, t))
                last = (h, r)
            _PROFILE[i] = out
        return _PROFILE[i]
    t = max(0, min(119.999, (z + 1.4) * 50)); n = int(t); g = lambda c: lerp(c[n], c[n + 1], t - n)
    return lerp(g(col(i)), g(col(i + 1)), f)


class Mask:
    """x and z are in head radii (x: -1..1 across, z: -1 chin .. 1 crown); relief(x, z) pushes the face outward in millimetres."""
    TOP, BOT, WIDE = .60, -1.13, 1.30

    def __init__(self, relief, eyes=(.40, -.060, .150, .062, .30), base="P#f1ebe0", paint="T", top=None, bot=None):
        self.m, self.relief, self.e, self.base, self.paint = Mesh(), relief, eyes, base, paint
        self.top, self.bot = top or self.TOP, bot or self.BOT

    def at(self, a, z, lift=0.0):
        """a: angle around the head, z: height; returns the point on the outer surface and its normal."""
        def q(a, z):
            sx, cx = math.sin(a), math.cos(a); jaw = smooth((-.30 - z) / .85); ex, ey = lerp(.0800, .0590, jaw), lerp(.1060, .1020, jaw) * (1 - .13 * smooth((z - .05) / .75))   # an even oval, narrower at the chin
            rs, re = skull_at(a, max(z, -1.02)) * (1 - .16 * smooth((-1.0 - z) / .16)) + .0045, 1 / math.sqrt((sx / ex) ** 2 + (cx / ey) ** 2); d = rs - re; r = re + (d + math.sqrt(d * d + 1.4e-5)) / 2
            x = math.sin(a); r += self.relief(x, z) * .001 * max(0, math.cos(a * .8)) + self.socket(x, z)
            return HC + V(sx * r, cx * r, z * HR[2])
        p = q(a, z); du, dv = q(a + .02, z) - q(a - .02, z), q(a, z + .02) - q(a, z - .02); n = dv.cross(du).normalized()
        n = n if n.dot(p - HC) > 0 else -n
        return p + n * lift, n

    def socket(self, x, z):
        cx, cz, w, h, tilt = self.e; u = (abs(x) - cx) / w; v = (z - cz - (abs(x) - cx) * tilt) / h; d = math.hypot(u, v)
        return .0016 * math.exp(-((d - 1.35) / .35) ** 2) - .0034 * smooth((1.35 - d) / .6)

    def shell(self, n=68, k=54):
        rows, back, m = [], [], self.m
        for j in range(k + 1):
            z = lerp(self.bot, self.top, j / k); t = j / k
            half = self.WIDE * math.sqrt(max(.02, 1 - (max(0, .40 - t) / .408) ** 2.1)) * math.sqrt(max(.05, 1 - (max(0, t - .74) / .285) ** 2.4))
            A = [half * math.sin(PI / 2 * (2 * i / n - 1) * .999) * .5 + half * (2 * i / n - 1) * .5 for i in range(n + 1)]
            rows.append([m.vert(self.at(a, z)[0], "head") for a in A]); back.append([m.vert(self.at(a, z, -.0036)[0], "head") for a in A])
        for a, b in zip(rows, rows[1:]):
            for i in range(n):
                m.face((a[i], a[i + 1], b[i + 1], b[i]), self.base)
        for a, b in zip(back, back[1:]):
            for i in range(n):
                m.face((b[i], b[i + 1], a[i + 1], a[i]), "C#1a1614")
        rim = [r[0] for r in rows] + rows[-1][1:] + [r[-1] for r in reversed(rows[:-1])] + list(reversed(rows[0][1:-1]))
        rin = [r[0] for r in back] + back[-1][1:] + [r[-1] for r in reversed(back[:-1])] + list(reversed(back[0][1:-1]))
        for i in range(len(rim)):
            j = (i + 1) % len(rim); m.face((rim[j], rim[i], rin[i], rin[j]), self.base)
        return self

    def ang(self, x):
        return math.asin(max(-.98, min(.98, x)))

    def stroke(self, pts, w, col=None, n=12, both=True, taper=1.0):
        """A brush stroke through pts (x, z): thick in the middle, thin where the brush lifts."""
        col = col or self.paint
        for q in ((1, -1) if both else (1,)):
            row = []
            for i in range(n + 1):
                t = i / n * (len(pts) - 1); k = min(int(t), len(pts) - 2); f = t - k; P0, P1, P2, P3 = pts[max(0, k - 1)], pts[k], pts[k + 1], pts[min(len(pts) - 1, k + 2)]
                x, z = [.5 * (2 * P1[c] + (P2[c] - P0[c]) * f + (2 * P0[c] - 5 * P1[c] + 4 * P2[c] - P3[c]) * f * f + (3 * P1[c] - P0[c] - 3 * P2[c] + P3[c]) * f ** 3) for c in (0, 1)]
                p, nn = self.at(self.ang(q * x), z, .0006); u = i / n; row.append((p, nn, max(.0006, w * lerp(1, math.sin(PI * min(1, u * .86 + .10)) ** .7, taper))))
            self.m.strip(row, w, "head", col, thick=.0007)
        return self

    def dot(self, x, z, r, col=None, both=True, squash=1.0):
        for q in ((1, -1) if both else (1,)):
            p, nn = self.at(self.ang(q * x), z, .0002); s = nn.cross(V(0, 0, 1)).normalized(); u = s.cross(nn); c = self.m.vert(p + nn * .0010, "head")
            ring = [self.m.vert(p + s * r * math.cos(b) + u * r * squash * math.sin(b) + nn * .0004, "head") for b in [math.tau * i / 16 for i in range(16)]]
            for i in range(16):
                self.m.face((c, ring[i], ring[(i + 1) % 16]), col or self.paint)
        return self

    def eyes(self, shape="almond", glow=None):
        cx, cz, w, h, tilt = self.e
        for q in (1, -1):
            pts = []
            for i in range(28):
                b = math.tau * i / 28; u, v = math.cos(b), math.sin(b)
                if shape == "almond":
                    v *= (1 - .55 * abs(u) ** 1.5) * (1.0 if v > 0 else .80); v += .20 * u
                elif shape == "round":
                    pass
                elif shape == "slit":
                    v *= .55 * (1 - .8 * u * u)
                pts.append((cx + u * w * .92, cz + v * h * .95 + u * w * tilt))
            def lay(pts, lift, col):
                c = self.at(self.ang(q * cx), cz, lift)[0]; mid = self.m.vert(c, "head"); ring = [self.m.vert(self.at(self.ang(q * x), z, lift)[0], "head") for x, z in pts]
                for i in range(len(ring)):
                    self.m.face((mid, ring[i], ring[(i + 1) % len(ring)]), col)
            lay(pts, .0009, "W#030303")
            if glow:
                lay([(cx + math.cos(b) * w * .30, cz + math.sin(b) * h * .55) for b in [math.tau * i / 16 for i in range(16)]], .0014, glow)
        return self

    def ear(self, x, z, dx, dz, dy, w, inner=None, thick=.40, col=None):
        for q in (1, -1):
            b, nn = self.at(self.ang(q * x), z, -.006); t = b + V(q * dx, dy, dz)
            self.m.spike(b, t, w, "head", col or self.base, thick=thick, n=14, segs=9, hint=V(1, 0, 0))
            if inner:
                self.m.spike(b.lerp(t, .10) + V(0, .0055, 0), b.lerp(t, .80) + V(0, .0035, 0), w * .62, "head", inner, thick=.26, n=12, segs=7, hint=V(1, 0, 0))
        return self

    def cord(self):
        a = len(self.m.v)
        self.m.loft([(P(0, -.02, u), HR[0] * r, HR[1] * r, "head") for u, r in ((.045, 1.03), (.055, 1.075), (.105, 1.075), (.115, 1.03))], "T:.8", n=40, caps=(False, False)); self.m.cord = set(range(a, len(self.m.v)))
        for q in (1, -1):
            self.m.ball(self.at(q * 1.17, .08)[0], (.0045, .0045, .0045), "head", "M#b99b5a", n=10, m=7)
        return self


def mask_cat():
    k = Mask(lambda x, z: 13 * G2(x, z, 0, -.40, .22, .15) + 7 * G2(abs(x), z, .15, -.47, .14, .11) + 3 * G2(abs(x), z, .62, -.24, .22, .20) + 4 * G2(abs(x), z, .34, .16, .24, .08), eyes=(.41, -.060, .165, .078, .42)).shell()
    k.eyes(); k.ear(.60, .50, .014, .070, .004, .031, "T"); k.cord(); k.dot(0, -.33, .0062, "C#141012", False, .75)
    for i in range(3):
        k.stroke([(.40, -.36 - i * .095), (.60, -.34 - i * .11), (.86, -.27 - i * .13)], .0066)
    k.stroke([(.18, .10), (.38, .20), (.62, .30), (.80, .28)], .0110).stroke([(.0, .54), (.01, .36), (0, .16)], .0110, both=False).stroke([(.17, .52), (.15, .40), (.10, .28)], .0080)
    return k.stroke([(0, -.42), (.07, -.52), (.17, -.52)], .0034, "C#1c1214").stroke([(.24, -.13), (.42, -.17), (.60, -.09)], .0040, "C#1c1214")


def mask_fox():
    k = Mask(lambda x, z: 33 * G2(x, z, 0, -.40, .19, .155) + 9 * G2(x, z, 0, -.16, .16, .16) + 3 * G2(abs(x), z, .60, -.16, .20, .16) + 4 * G2(abs(x), z, .32, .15, .22, .08) - 5 * G2(abs(x), z, .50, -.62, .22, .22), eyes=(.41, -.045, .175, .058, .62)).shell(72, 58)
    k.eyes("slit"); k.ear(.52, .50, .020, .092, .002, .033, "T"); k.cord(); k.dot(0, -.335, .0068, "C#141012", False, .75)
    for i in range(3):
        k.stroke([(.38, -.30 - i * .105), (.60, -.26 - i * .125), (.88, -.16 - i * .15)], .0068 - i * .0006)
    k.stroke([(.16, .06), (.36, .15), (.60, .31), (.74, .46)], .0125).stroke([(.24, -.14), (.44, -.13), (.66, .06), (.78, .15)], .0062)
    k.stroke([(0, .55), (.055, .42), (0, .28)], .0080, both=False).stroke([(0, .55), (-.055, .42), (0, .28)], .0080, both=False)
    return k.stroke([(0, -.46), (.10, -.60), (.26, -.56), (.34, -.47)], .0050, "T")


def mask_wolf():
    k = Mask(lambda x, z: 27 * G2(x, z, 0, -.42, .25, .17) + 8 * G2(x, z, 0, -.14, .18, .18) + 5 * G2(abs(x), z, .34, .14, .24, .09) + 4 * G2(abs(x), z, .66, -.20, .18, .22), eyes=(.42, -.050, .150, .056, .50), base="P#dfe1e4").shell(72, 58)
    k.eyes(); k.ear(.58, .50, .018, .068, -.004, .034, "C#3b3f48"); k.cord(); k.dot(0, -.33, .0088, "C#111013", False, .8)
    k.stroke([(.12, .02), (.32, .12), (.56, .24), (.78, .24)], .0150, "C#3b3f48").stroke([(0, .58), (0, .38), (0, .02)], .0150, "C#3b3f48", both=False).stroke([(.24, .56), (.22, .42), (.16, .30)], .0090, "C#3b3f48")
    k.stroke([(.42, -.17), (.44, -.42), (.38, -.78)], .0110).stroke([(.66, -.12), (.70, -.34), (.60, -.60)], .0080)
    k.stroke([(0, -.44), (.10, -.60), (.30, -.62), (.42, -.50)], .0040, "C#141012")
    for q in (1, -1):
        for x, z in ((.13, -.605), (.28, -.62)):
            p, n = k.at(k.ang(q * x), z, .0006); k.m.spike(p, p + n * .004 + V(0, 0, -.0125), .0042, "head", "P#fbf6ea", thick=.8, n=8)
    return k


def mask_bear():
    k = Mask(lambda x, z: 21 * G2(x, z, 0, -.44, .29, .20) + 5 * G2(abs(x), z, .36, .15, .26, .10) + 5 * G2(abs(x), z, .66, -.30, .22, .25), eyes=(.39, -.040, .110, .072, .20)).shell()
    k.eyes("round"); k.cord(); k.dot(0, -.33, .0110, "C#171214", False, .72)
    for q in (1, -1):
        c = k.at(q * .82, .55, .004)[0] + V(q * .004, -.004, .016); k.m.ball(c, (.027, .013, .026), "head", "P#f1ebe0", n=22, m=14); k.m.ball(c + V(0, .0075, -.001), (.017, .009, .016), "head", "T", n=18, m=12)
    k.stroke([(.40, .24), (.24, .10), (.20, -.10), (.34, -.24), (.56, -.20), (.66, -.02), (.58, .16), (.40, .24)], .0100, n=30, taper=0).stroke([(0, .58), (0, .44), (0, .28)], .0180, both=False)
    k.stroke([(.52, -.42), (.66, -.48), (.80, -.46)], .0090).stroke([(.48, -.58), (.60, -.66), (.70, -.66)], .0080)
    return k.stroke([(0, -.44), (0, -.55), (.14, -.66), (.26, -.62)], .0040, "C#1c1214")


def mask_hawk():
    k = Mask(lambda x, z: (52 * G2(x, z, 0, -.32, .135, .17) + 14 * G2(x, z, 0, -.08, .17, .16)) * (1 if z > -.52 else .6) + 7 * G2(abs(x), z, .34, .12, .26, .085) - 4 * G2(abs(x), z, .45, -.60, .25, .20), eyes=(.42, -.070, .145, .066, .55)).shell(76, 60)
    k.eyes(glow="G#ffb23c"); k.cord()
    p, n = k.at(0, -.36, -.003); k.m.spike(p + V(0, -.010, .010), p + V(0, .014, -.040), .0135, "head", "C#1c1a1e", bend=V(0, .012, .004), thick=.9, n=14, segs=10)
    k.stroke([(.10, .06), (.32, .13), (.60, .30), (.86, .34)], .0140).stroke([(.46, -.18), (.52, -.40), (.44, -.72)], .0100, "C#2a2730").stroke([(.62, -.10), (.74, -.30), (.70, -.50)], .0070, "C#2a2730")
    k.stroke([(0, .56), (0, .36), (0, .14)], .0085, both=False).stroke([(.13, .54), (.12, .42), (.08, .28)], .0070)
    for q in (1, -1):  # a crest of feathers
        for i in range(5):
            b = k.at(q * (.10 + .20 * i), .55 - .02 * i, -.002)[0]; k.m.spike(b, b + V(q * (.006 + .012 * i), -.022 - .004 * i, .056 - .007 * i), .0105, "head", ("V" if i % 2 else "T"), thick=.25, n=8, segs=6, hint=V(1, 0, 0))
    return k


def mask_rabbit():
    k = Mask(lambda x, z: 11 * G2(x, z, 0, -.42, .20, .13) + 6 * G2(abs(x), z, .13, -.48, .12, .10) + 4 * G2(abs(x), z, .60, -.32, .24, .22), eyes=(.41, -.050, .118, .088, .22)).shell()
    k.eyes("round"); k.cord(); k.dot(0, -.36, .0050, "T", False, .7)
    for q in (1, -1):
        b = k.at(q * .40, .56, -.004)[0]; t = b + V(q * .020, -.018, .165)
        k.m.loft([(b.lerp(t, u) + V(q * .010 * math.sin(PI * u), .010 * math.sin(PI * u), 0), .0205 * w, .0085 * w, "head") for u, w in ((0, .62), (.18, .88), (.42, 1), (.66, .92), (.86, .60), (.97, .22), (1, .04))], k.base, n=18, hint=V(1, 0, 0))
        k.m.loft([(b.lerp(t, u) + V(q * .010 * math.sin(PI * u), .010 * math.sin(PI * u) + .0058, 0), .0118 * w, .0050 * w, "head") for u, w in ((.10, .5), (.24, .9), (.45, 1), (.68, .9), (.86, .3))], "T", n=14, hint=V(1, 0, 0))
    k.dot(.66, -.34, .0135).stroke([(.24, .12), (.40, .19), (.58, .17)], .0070).stroke([(0, .52), (0, .40), (0, .30)], .0080, both=False)
    return k.stroke([(0, -.40), (0, -.49), (.09, -.55), (.18, -.52)], .0032, "C#1c1214")


def mask_monkey():
    k = Mask(lambda x, z: 19 * G2(x, z, 0, -.56, .36, .20) + 8 * G2(abs(x), z, .30, .13, .30, .075) + 6 * G2(abs(x), z, .58, -.16, .16, .15), eyes=(.36, -.055, .120, .070, .05)).shell()
    k.eyes("round"); k.cord()
    face = "C#b5473a"; k.stroke([(0, .16), (.34, .19), (.62, .06), (.64, -.20), (.46, -.32), (.20, -.26), (0, -.24)], .0090, face, 34, taper=0).stroke([(.06, -.05), (.16, -.20), (.12, -.30)], .0085, face)
    for x in (.045,):
        k.dot(x, -.36, .0036, "C#141012", True, .8)
    for i in range(3):
        k.stroke([(.10, .28 + i * .10), (.30, .30 + i * .10), (.48, .24 + i * .10)], .0070)
    k.stroke([(0, -.64), (.24, -.66), (.44, -.54)], .0055, "C#1c1214").stroke([(.60, -.44), (.72, -.52), (.74, -.66)], .0085)
    for q in (1, -1):
        c = k.at(q * 1.22, -.05, .004)[0]; k.m.ball(c, (.008, .017, .022), "head", k.base, n=18, m=12); k.m.ball(c + V(q * .005, .003, 0), (.005, .010, .014), "head", face, n=14, m=10)
    return k


def mask_hollow():
    """No face at all: smooth white, one tear of paint."""
    k = Mask(lambda x, z: 5 * G2(x, z, 0, -.24, .13, .26), eyes=(.40, -.045, .160, .040, .10)).shell()
    k.eyes("slit"); k.cord(); k.stroke([(.40, -.15), (.41, -.46), (.38, -.92)], .0090, both=False).stroke([(.40, .06), (.42, .24), (.40, .50)], .0070, both=False)
    for i in range(4):
        k.stroke([(-.20 + .13 * i, -.60), (-.195 + .13 * i, -.66), (-.20 + .13 * i, -.72)], .0036, "C#1c1214", 6, False)
    return k.stroke([(-.26, -.66), (0, -.668), (.26, -.66)], .0032, "C#1c1214", 10, False)


def turned(f):
    """The same mask pushed off the face, to the side of the head and a little up."""
    def g():
        k = f(); m = k.m; a, t = math.radians(82), math.radians(-24); R = Matrix.Rotation(a, 3, "Z") @ Matrix.Rotation(t, 3, "X"); push = R @ V(0, 1, 0) * .012 + V(0, -.012, .050)
        ring = m.cord
        for i, p in enumerate(m.v):
            if i not in ring:
                m.v[i] = HC + R @ (Vector(p) - HC) * .97 + push
            else:  # the cord runs under the hairline in front and low around the back of the head
                d = Vector(p) - HC; c = d.dot(V(0, 1, 0)) / HR[1]; u = .27 + .30 * c; up = V(0, 0, 1); z = d.dot(up); m.v[i] = HC + (d - up * z) * (1.015 - .10 * u * u) + up * (z + HR[2] * u)
        return m
    return g


MASKS = {"fox": mask_fox, "cat": mask_cat, "wolf": mask_wolf, "bear": mask_bear, "hawk": mask_hawk, "rabbit": mask_rabbit, "monkey": mask_monkey, "hollow": mask_hollow}


# ---------- more headgear ----------
def gear_goggles():
    m = Mesh()
    m.loft([(P(0, -.02, u), HR[0] * r, HR[1] * r, "head") for u, r in ((.50, 1.00), (.51, 1.09), (.70, 1.03), (.71, .94))], "L#4a3322", n=44, caps=(False, False))
    for q in (1, -1):
        d = Vector(V(q * .36, .86, .36)).normalized(); c = P(q * .40, .90, .58); s = d.cross(V(0, 0, 1)).normalized(); u = s.cross(d)
        ring = lambda r, h: (c + d * h, r, r, "head")
        m.loft([ring(.0260, -.010), ring(.0285, .002), ring(.0285, .013), ring(.0250, .016), ring(.0225, .013)], ["M#8e6b3a", "M#b58a48", "M#caa05a", "M#8e6b3a"], n=26, hint=s)
        m.loft([(c + d * .0125, .0228, .0228, "head"), (c + d * .0150, .0160, .0160, "head"), (c + d * .0160, .0020, .0020, "head")], "W#1d5a66", n=26, hint=s)
        for i in range(6):
            b = math.tau * i / 6; m.ball(c + d * .0145 + (s * math.cos(b) + u * math.sin(b)) * .0262, (.0017,) * 3, "head", "M#6b4d28", n=6, m=5)
    m.loft([(P(-.10, 1.02, .58), .0048, .0048, "head"), (P(.10, 1.02, .58), .0048, .0048, "head")], "M#b58a48", n=10)
    return m


def gear_bandana():
    m = Mesh()
    def f(x, y, z):
        a = head_shape(x, y, z, .3); line = .30 if y > 0 else lerp(.30, -.12, smooth(-y / .8)); k = 1.105 + .012 * math.sin(x * 21 + z * 9) * smooth((z - .2) / .3) if z > line else .50  # far inside: any nearer and it shows through the cheeks
        return tuple(v * k for v in a)
    m.ball(HC, HR, "head", "A", n=64, m=48, shape=f)
    m.strip([(P(math.sin(a) * 1.125, math.cos(a) * 1.125, .345 - .20 * smooth((abs(a) - 1.4) / 1.6)), V(math.sin(a), math.cos(a), .15), .017) for a in [lerp(-PI, PI, i / 44) for i in range(45)]], .017, "head", "T", thick=.003)
    k = P(0, -1.10, .10); m.ball(k, (.016, .012, .014), "head", "A:.85", n=14, m=10)
    for q in (1, -1):
        m.strip([(k + V(q * (.008 + .020 * t), -.006 - .016 * math.sin(t * 2.4), -.115 * t), V(q * .4, -1, .1), .022 + .012 * t, "head" if t < .4 else {"head": 1 - (t - .4), "chest": t - .4}) for t in [i / 9 for i in range(10)]], .03, "head", "A:.9", thick=.0025)
    for i in range(9):  # printed diamonds along the front
        a = lerp(-1.0, 1.0, i / 8); d = V(math.sin(a), math.cos(a), 0); m.ball(P(d.x * 1.128, -d.y * 1.128, .47), (.0052, .0022, .0052), "head", "T", n=4, m=4)
    return m


def gear_wrap():
    """Cloth wound around head and face; only the eyes stay free."""
    m = Mesh()
    def f(x, y, z):
        a = head_shape(x, y, z, .3); open_ = y > .10 and -.20 < z < .20 and abs(x) < .92; k = .88 if open_ else 1.10 + .014 * math.sin(z * 34 + x * 5) + (.03 * smooth(-z - .3) if y > 0 else 0)
        return tuple(v * k for v in a)
    m.ball(HC, HR, "head", "B", n=72, m=60, shape=f)
    for z0, tilt, w in ((.30, .10, .030), (.50, -.12, .032), (-.30, .08, .034), (-.52, -.10, .036)):
        m.strip([(P(math.sin(a) * 1.13 * math.sqrt(max(.2, 1 - (z0 * .7) ** 2)), math.cos(a) * 1.13 * math.sqrt(max(.2, 1 - (z0 * .7) ** 2)), z0 + tilt * math.sin(a)), V(math.sin(a), math.cos(a), z0 * .6), w) for a in [lerp(-PI, PI, i / 40) for i in range(41)]], w, "head", "B:.82", thick=.0032)
    m.loft([(V(0, -.012, 1.40), .080, .076, {"chest": 1}), (V(0, -.008, 1.455), .066, .066, {"neck": 1}), (V(0, -.004, 1.52), .062, .068, {"head": 1})], "B:.9", n=28, caps=(False, False))
    k = P(-.75, -.86, .30); m.ball(k, (.013, .011, .012), "head", "B:.85", n=12, m=9)
    for q in (0, 1):
        m.strip([(k + V(-.004 - .018 * t - q * .012 * t, -.010 - .030 * t, -.150 * t - .012 * q), V(-.5, -1, .1), .020 + .008 * t, "head" if t < .35 else {"head": 1.35 - t, "chest": t - .35}) for t in [i / 9 for i in range(10)]], .025, "head", "B:.85", thick=.0025)
    m.strip([(P(math.sin(a) * 1.150, math.cos(a) * 1.150, .33), V(math.sin(a), math.cos(a), .15), .024) for a in [lerp(-.50, .50, i / 10) for i in range(11)]], .024, "head", "M#a7adb6", thick=.0035)
    return m


def gear_blossom():
    """Festival hairpins: silk flowers over one ear, with a hanging string."""
    m = Mesh(); rnd = random.Random(4)
    def flower(c, d, r, col, n=5):
        d = Vector(d).normalized(); s = d.cross(V(0, 0, 1)).normalized(); u = s.cross(d)
        for ly, k in ((0, 1.0), (1, .66)):
            for i in range(n):
                b = math.tau * (i + ly * .5) / n; e = s * math.cos(b) + u * math.sin(b); p0 = c + d * (.003 * ly); m.spike(p0, p0 + e * r * k + d * (.004 + .005 * ly), r * .46 * k, "head", col if ly == 0 else col + ":1.2" if ":" not in col else col, thick=.20, n=10, segs=6, bend=d * .003, hint=s)
        m.ball(c + d * .006, (.0035,) * 3, "head", "M#e2bb5c", n=8, m=6)
    side = lambda a, z, k: P(math.sin(a) * k * math.sqrt(max(.1, 1 - z * z * .6)), math.cos(a) * k * math.sqrt(max(.1, 1 - z * z * .6)), z)
    flower(side(1.18, .52, 1.36), V(1, .35, .35), .030, "A"); flower(side(1.62, .36, 1.36), V(1, -.1, .2), .024, "T"); flower(side(1.42, .80, 1.34), V(.8, .1, .7), .021, "P#f5efe6")
    for j in range(3):
        c = side(1.36 + .13 * j, .22, 1.38)
        for i in range(8 - j):
            m.ball(c + V(.002 * i, 0, -.0115 * i), (.0036, .0036, .0048), "head", "P#f5efe6" if i % 3 else "A", n=8, m=6)
    for z, a in ((.70, 2.5), (.58, 2.75)):
        b = side(a, z, 1.0); t = b + V(.105, -.055, .040); m.loft([(b, .0016, .0016, "head"), (t, .0022, .0022, "head")], "M#d6ae58", n=8); m.ball(t, (.0065,) * 3, "head", "T", n=12, m=8)
    return m


def gear_horns():
    m = Mesh()
    m.loft([(P(0, 0, u), HR[0] * r, HR[1] * r, "head") for u, r in ((.36, 1.02), (.37, 1.085), (.50, 1.065), (.51, .99))], "B", n=44, caps=(False, False))
    for i in range(13):
        a = lerp(-1.25, 1.25, i / 12); m.ball(P(math.sin(a) * 1.095, math.cos(a) * 1.095, .43), (.0042, .0030, .0042), "head", "M#c9a052", n=10, m=7)
    for q in (1, -1):
        b = P(q * .48, .82, .52); m.loft([(b - V(0, .004, .004), .0160, .0160, "head"), (b + V(q * .003, .005, .012), .0135, .0135, "head")], "M#c9a052", n=16)
        c, r = b, .0125; rings = []
        for i in range(15):
            t = i / 14; rings.append((b + V(q * (.030 * math.sin(t * 1.9)), .012 * math.sin(t * 2.6) - .012 * t, .105 * t), lerp(.0125, .0012, t ** 1.2) * (1 + .06 * math.sin(i * 2.6)), lerp(.0125, .0012, t ** 1.2), "head"))
        m.loft(rings, ["X#2b2226" if i > 8 else "P#7d6a58" if i > 5 else "P#cdbb9d" for i in range(14)], n=14, hint=V(1, 0, 0))
    return m


# ---------- hats and hoods ----------
def crown(m, base, prof, col, pleat=0., folds=14, lean=(0, 0), n=72, rows=26, w="head"):
    """A hat body around the head. prof: [(height, radius factor)], from the brim to the top."""
    hs = [h for h, _ in prof]; rs = [r for _, r in prof]; H = hs[-1]
    def f(x, y, z):
        t = (z + 1) / 2; h = t * H; r = float(np.interp(h, hs, rs)); a = math.atan2(x, y); q = math.hypot(x, y); k = r / max(q, 1e-6) if q > .02 else 0
        k *= 1 + pleat * math.sin(a * folds + 1.3 * math.sin(a * 3)) * smooth(t / .3)
        return x * k * HR[0] + lean[0] * t * t, y * k * HR[1] + lean[1] * t * t, h
    m.ball(base, (1, 1, 1), w, col, n=n, m=rows, shape=f)


def gear_bowler():
    """A round felt hat with a curled brim and a wide ribbon."""
    m = Mesh(); b = P(0, -.06, .40)
    crown(m, b, [(0, 1.06), (.030, 1.10), (.060, 1.06), (.082, .92), (.094, .66), (.099, .30), (.100, .02)], "A")
    ring = lambda r, z, q=1.: (b + V(0, 0, z), HR[0] * r, HR[1] * r * q, "head")
    m.loft([ring(1.02, -.001), ring(1.30, -.006), ring(1.52, -.004), ring(1.66, .010), ring(1.685, .016), ring(1.66, .019), ring(1.50, .006), ring(1.28, .003), ring(1.08, .006)], ["A:.7", "A:.8", "A:.9", "A", "A:1.1", "A", "A", "A"], n=64, caps=(False, False))
    m.loft([ring(1.085, .003), ring(1.125, .005), ring(1.128, .026), ring(1.085, .028)], "B", n=56, caps=(False, False))
    k = P(1.14, -.06, .40) + V(0, 0, .015); m.ball(k, (.006, .010, .011), "head", "B:.85", n=12, m=8)
    for q in (1, -1):
        m.strip([(k + V(.004, q * (.004 + .020 * t), .004 * math.sin(t * 5)), V(1, 0, 0), .006 + .008 * t) for t in (0, .35, .7, 1)], .012, "head", "B", thick=.003)
    return m


def gear_chef():
    """Tall, white and starched: whoever wears it does not take orders."""
    m = Mesh(); b = P(0, -.05, .36)
    crown(m, b, [(0, 1.08), (.050, 1.09), (.062, 1.13), (.110, 1.34), (.150, 1.52), (.178, 1.46), (.192, 1.10), (.196, .60), (.194, .02)], "C#d9d7d0", .045, 15, (.010, -.012), 96, 34)
    m.loft([(b + V(0, 0, z), HR[0] * r, HR[1] * r, "head") for z, r in ((-.004, 1.06), (-.003, 1.125), (.052, 1.130), (.055, 1.08))], "C#e6e4dd", n=60, caps=(False, False))
    return m


def gear_fleece():
    """A hood of thick wool with two long ears."""
    m = Mesh(); rng = random.Random(4)
    def f(x, y, z):
        a = head_shape(x, y, z, .3); k = 1.20
        if y > .30:
            k = lerp(1.20, .84, smooth((y - .30) / .22) * smooth((.86 - abs(x)) / .22) * smooth((.66 - z) / .18))
        return a[0] * k, a[1] * k, a[2] * k
    m.ball(HC, HR, "head", "C#b9b2a4", n=56, m=44, shape=f)
    N = 330
    for i in range(N):  # tufts, evenly over the hood
        z = 1 - 2 * (i + .5) / N; r = math.sqrt(1 - z * z); a = i * 2.39996; x, y = r * math.sin(a), r * math.cos(a)
        if y > .18 and abs(x) < .86 and z < .64 and z > -.97 or z < -.80 and y < .2:
            continue
        p = f(x, y, z); c = P(*[v * 1.03 for v in p]); s = rng.uniform(.0135, .0185); t = rng.uniform(.86, 1.08)
        m.ball(c, (s, s, s * .92), "head", "C#%02x%02x%02x" % tuple(int(v * t) for v in (222, 215, 200)), n=9, m=6, shape=lambda x, y, z, q=rng.uniform(0, 6): (x * (1 + .16 * math.sin(5 * y + q)), y * (1 + .16 * math.sin(5 * z + q)), z * (1 + .16 * math.sin(5 * x + q))))
    for i in range(34):  # a collar of wool
        a = math.tau * i / 34; m.ball(V(.098 * math.sin(a), -.010 + .100 * math.cos(a), 1.468 + .012 * math.sin(i * 2.1) - .012 * abs(math.sin(a))), (.021, .021, .023), {"neck": .6, "chest": .4}, "C#d2ccbf", n=9, m=6, shape=lambda x, y, z, q=i: (x * (1 + .15 * math.sin(5 * y + q)), y, z * (1 + .15 * math.sin(5 * x + q))))
    for q in (1, -1):
        e = [(P(q * .46, -.10, 1.10), .014, .020), (P(q * .56, -.12, 1.42), .021, .013), (P(q * .60, -.10, 1.80), .019, .010), (P(q * .55, -.06, 2.10), .009, .006), (P(q * .53, -.05, 2.20), .002, .002)]
        m.loft([(c, a, b, "head") for c, a, b in e], "C#d8d1c2", n=18); m.loft([(c + V(0, .0085 if j < 2 else .006, 0), a * .55, b * .5, "head") for j, (c, a, b) in enumerate(e[:4])], "C#b98a84", n=12)
    return m


def gear_plumed():
    """A hunter's visor: a dark beak over the brow, a brass disc at each ear, and striped feathers."""
    m = Mesh()
    def f(x, y, z):
        y = abs(y) if y < 0 else y; a = math.atan2(x, max(1e-4, y)); r = math.sin(math.acos(max(-1, min(1, z)))); ext = 1.06 + .62 * r * math.cos(a) ** 2.2 * (1 - abs(z)) ** .3
        return math.sin(a) * 1.12 * max(.55, r) * (1 - .06 * math.cos(a)), math.cos(a) * ext, .40 + .30 * z - .34 * max(0, ext - 1.06) * 1.3 - .10 * abs(math.sin(a))
    m.ball(HC, HR, "head", "V#1d3a2c", n=60, m=22, shape=f)
    m.strip([(P(math.sin(a) * 1.13, math.cos(a) * 1.13, .40 - .06 * abs(math.sin(a))), V(math.sin(a), math.cos(a), .1), .014) for a in [lerp(1.3, math.tau - 1.3, i / 34) for i in range(35)]], .014, "head", "L#33241a", thick=.004)
    for q in (1, -1):
        c = P(q * 1.12, -.04, .28); x = V(q, 0, 0)
        for r, h, col in ((.030, .004, "M#6b4a22"), (.026, .009, "M#b58a48"), (.017, .012, "M#4a3218"), (.009, .016, "M#d8b060")):
            m.loft([(c - x * .004, r, r, "head"), (c + x * h, r, r, "head"), (c + x * (h + .0015), r * .9, r * .9, "head")], col, n=30, hint=V(0, 1, 0))
        for i, (up, back, L) in enumerate(((.95, -.55, .150), (.55, -.85, .165), (.12, -1.0, .150), (-.30, -.95, .125))):
            d = V(q * .28, back, up).normalized(); s = d.cross(x).normalized(); n = 9
            for j in range(n):  # one stripe after the other
                t0, t1 = j / n, (j + 1.04) / n; w = lambda t: .0042 + .0150 * math.sin(PI * min(1, .10 + t * .88)) ** .7; pt = lambda t: c + x * (.010 + .012 * t) + d * (L * t) + V(0, 0, -.030 * t * t)
                m.strip([(pt(t), x, w(t)) for t in (t0, (t0 + t1) / 2, t1)], .01, "head", ("C#e2d6bc", "C#4a2f1e")[j % 2] if j < n - 1 else "C#8f1c18", thick=.0022)
    return m


def gear_desert():
    """Linen wound over the head, with two long ends that keep sun and sand off the cheeks."""
    m = Mesh()
    def f(x, y, z):
        a = head_shape(x, y, z, .3); line = .26 if y > 0 else lerp(.26, -.45, smooth(-y / .7)); k = 1.13 + .020 * math.sin(z * 24 + x * 7) if z > line else .50
        return a[0] * k, a[1] * k, a[2] * k + (.10 * smooth((z - .3) / .7) if z > line else 0)
    m.ball(HC, HR, "head", "B", n=72, m=60, shape=f)
    for z0, tilt, w, k in ((.36, .02, .030, 1.17), (.52, -.12, .030, 1.17), (.62, .16, .030, 1.13), (.80, -.16, .028, 1.02)):
        r = k * math.sqrt(max(.2, 1 - (z0 * .62) ** 2)) + .05; m.strip([(P(math.sin(a) * r, math.cos(a) * r, z0 + tilt * math.sin(a) + .02 * math.sin(a * 5)), V(math.sin(a), math.cos(a), z0 * .5), w * (1 + .12 * math.sin(a * 4 + z0 * 9))) for a in [lerp(-PI, PI, i / 48) for i in range(49)]], w, "head", "B:%.2f" % (.84 + .2 * z0), thick=.005)
    for q in (1, -1):
        for j in range(2):
            m.strip([(P(q * (1.13 + .05 * j + .10 * math.sin(t * 2.4)), .34 - .42 * j + .10 * t, .34) + V(q * .012 * t, .004 * math.sin(t * 9 + j), -.190 * t * (1 - .12 * j)), V(q, .35 - .3 * j, .05), .026 + .010 * t, "head" if t < .45 else {"head": 1.45 - t, "chest": t - .45}) for t in [i / 12 for i in range(13)]], .03, "head", ("B", "B:.82")[j], thick=.003)
    k = P(-.30, 1.02, .72); m.ball(k, (.016, .010, .013), "head", "B:.95", n=14, m=10)
    return m


def gear_spectacles():
    """Dark glass in a square black frame."""
    m = Mesh()
    for q in (1, -1):
        x0, x1 = .10, .80; z0, z1 = -.17, .13; p = lambda x, z: P(q * x, 1.115 - .30 * max(0, x - .25) ** 1.7, z - .02)
        m.strip([(p(lerp(x0 + .04, x1 - .04, i / 8), (z0 + z1) / 2), V(q * .35 * i / 8, 1, 0), (z1 - z0) / 2 * HR[2] * .92) for i in range(9)], .015, "head", "W#0c0d12", thick=.0025)
        ring = [(lerp(x0, x1, i / 8), z1) for i in range(9)] + [(x1, lerp(z1, z0, i / 4)) for i in range(1, 5)] + [(lerp(x1, x0, i / 8), z0 + .02 * math.sin(PI * i / 8) * -1) for i in range(1, 9)] + [(x0, lerp(z0, z1, i / 4)) for i in range(1, 5)]
        m.strip([(p(x, z) + V(0, .0012, 0), (p(x, z) - p(.45, -.02)).normalized() + V(0, .2, 0), .0032) for x, z in ring], .003, "head", "X#101014", up=V(0, 1, 0), thick=.0042)
        m.strip([(P(q * lerp(.80, 1.08, min(1, t * 2.2)), lerp(.93, -.12, t), .08 - .10 * max(0, t - .8)), V(q, .1, 0), .0055 - .002 * t) for t in [i / 10 for i in range(11)]], .005, "head", "X#101014", thick=.0035)
    m.strip([(P(x, 1.125, .02 + .05 * (1 - (x / .12) ** 2)), V(0, 1, .2), .0032) for x in (-.12, -.06, 0, .06, .12)], .003, "head", "X#101014", thick=.0035)
    return m


def gear_roadscarf():
    """A cloth over nose and mouth, a band on the brow, and a feather that somebody gave away."""
    m = Mesh(); m.ball(HC, HR, "head", "L#3c241a", n=60, m=46, shape=mask_shape(1.075, -1.1, -.13))
    m.strip([(P(math.sin(a) * 1.10, math.cos(a) * 1.10, .40 + .05 * math.cos(a)), V(math.sin(a), math.cos(a), .15), .015) for a in [lerp(-PI, PI, i / 48) for i in range(49)]], .015, "head", "L#5a2a1c", thick=.0045)
    k = P(-1.10, -.20, .38); m.ball(k, (.008, .010, .010), "head", "M#a07a3c", n=12, m=8)
    for j, (dx, L) in enumerate(((-.010, .120), (-.022, .095))):
        for i in range(8):
            t0, t1 = i / 8, (i + 1.04) / 8; w = lambda t: .0035 + .0105 * math.sin(PI * min(1, .12 + t * .86)) ** .7; pt = lambda t: k + V(dx * (t + .4), -.012 * j + .010 * t, -.008 - L * t)
            m.strip([(pt(t), V(-1, .2, 0), w(t)) for t in (t0, (t0 + t1) / 2, t1)], .01, "head", ("C#ded2ba", "C#4a3020")[i % 2], thick=.002)
    return m


def gear_browband():
    """A broad cloth tied around the forehead, its ends over the shoulder."""
    m = Mesh()
    m.loft([(P(0, -.01, u), HR[0] * r, HR[1] * r, "head") for u, r in ((.17, 1.02), (.18, 1.125), (.30, 1.135), (.33, 1.120), (.45, 1.125), (.48, 1.105), (.62, 1.075), (.63, 1.00))], ["B:.7", "B", "B:.82", "B:.9", "B:1.05", "B:.82", "B:.9"], n=56, caps=(False, False))
    k = P(-.30, -1.14, .36); m.ball(k, (.015, .013, .016), "head", "B:.9", n=14, m=10)
    for q, L in ((1, .30), (-1, .24)):
        m.strip([(k + V(-.012 * q * t - .020 * t, -.012 - .050 * math.sin(t * 2.2), -L * t + .006 * q), V(-.2, -1, .1), .013 + .012 * t, "head" if t < .3 else {"head": max(0, 1.3 - t * 1.0), "chest": min(1, t - .3)}) for t in [i / 12 for i in range(13)]], .02, "head", "B:.88", thick=.0028)
    return m


GEAR = {"bowler": gear_bowler, "chef": gear_chef, "fleece": gear_fleece, "plumed": gear_plumed, "desert": gear_desert, "spectacles": gear_spectacles, "roadscarf": gear_roadscarf, "browband": gear_browband, "goggles": gear_goggles, "bandana": gear_bandana, "wrap": gear_wrap, "blossom": gear_blossom, "horns": gear_horns, "headband": gear_headband, "halfmask": gear_halfmask, "oni": gear_oni, "fox": gear_fox, "crow": gear_crow, "straw": gear_straw, "hood": gear_hood, "kabuto": gear_kabuto}
GEAR.update({k: (lambda f=f: f().m) for k, f in MASKS.items()}); GEAR.update({k + "_side": turned(f) for k, f in MASKS.items()})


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


def parts():
    """name -> (builder, subdivision, cloth folds)"""
    out = {}
    for k in {**OUTFITS, **CUTS}:
        for s in "mf":
            out["outfit_%s_%s" % (k, s)] = (lambda k=k, s=s: outfit(k, s), 0, 0)
    for k in ADDS:
        for s in "mf":
            out["add_%s_%s" % (k, s)] = (lambda k=k, s=s: add(k, s), 0, 0)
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
