"""What the hundred arts throw, drop, swing and call: weapons for giants, things from the village, beasts and plants.
Every one is a part file of its own, so a fight only loads what its techniques use. Front is +f, up is +u, size about one metre.
blender -b --factory-startup -P art/arsenal.py -- <out dir> [name ...]"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Matrix, Vector, noise
from rig import *

W, TAU = "head", math.tau
IRON, IRON2, STEEL, EDGE = "M#a9b2c0", "M#bcc4d0", "M#e2e8f0", "M#e8eef6"
GOLD, BRONZE = "M#cf9a44", "M#7d6a3e"
WOOD, WOOD2, BARK = "D#6b4427", "D#8a5c36", "D#4a3222"
ROCK, ROCK2, ROCK3 = "K#77736f", "K#96918a", "K#55514f"
RED, CREAM, INK, WHITE = "X#a8261a", "X#efe0bd", "X#17100f", "X#f4f1ea"


def ring(r, a, u, f=0.0):
    return V(math.cos(a) * r, math.sin(a) * r + f, u)


def blend(a, b, t):
    p, q = paint(a), paint(b)
    return tuple(p[0][i] * (1 - t) + q[0][i] * t for i in range(3)) + (a[0],)


class Thing(Mesh):
    def box(self, c, size, col, taper=1.0, rot=None, bevel=.12):
        """A block with broken edges. rot: a matrix in V space."""
        x, y, z = (k / 2 for k in size); b = min(x, y, z) * bevel; rows = []
        for u, k, i in ((-z, taper if taper > 1 else 1, b), (-z + b, taper if taper > 1 else 1, 0), (z - b, taper if taper < 1 else 1, 0), (z, taper if taper < 1 else 1, b)):
            X, Y = x * k - i, y * k - i; row = []
            for s, f in ((-X + b, -Y), (X - b, -Y), (X, -Y + b), (X, Y - b), (X - b, Y), (-X + b, Y), (-X, Y - b), (-X, -Y + b)):
                p = V(s, f, u); row.append(self.vert(V(*c) + (rot @ p if rot else p), W))
            rows.append(row)
        for a, d in zip(rows, rows[1:]):
            for k in range(8):
                self.face((a[k], a[(k + 1) % 8], d[(k + 1) % 8], d[k]), col)
        self.face(rows[0][::-1], col); self.face(rows[-1], col)

    def lathe(self, prof, cols, n=40, c=(0, 0, 0), axis="u", close=False, wob=None, caps=True):
        """Turns (radius, height) around an axis: "u" up, "f" forward, "s" sideways."""
        put = {"u": lambda a, r, h: V(math.cos(a) * r, math.sin(a) * r, h), "f": lambda a, r, h: V(math.cos(a) * r, h, math.sin(a) * r), "s": lambda a, r, h: V(h, math.cos(a) * r, math.sin(a) * r)}[axis]
        rows = [[self.vert(V(*c) + put(TAU * k / n, r * (wob(TAU * k / n, h) if wob else 1), h), W) for k in range(n)] for r, h in prof]
        seq = list(zip(rows, rows[1:])) + ([(rows[-1], rows[0])] if close else [])
        for i, (a, b) in enumerate(seq):
            col = cols[i % len(cols)] if isinstance(cols, (list, tuple)) and not (len(cols) == 4 and isinstance(cols[3], str) and not isinstance(cols[0], str)) else cols
            for k in range(n):
                self.face((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]), col)
        for row, flip in ((rows[0], True), (rows[-1], False)):
            if not close and caps:
                self.face(row[::-1] if flip else row, cols[0 if flip else -1] if isinstance(cols, (list, tuple)) and isinstance(cols[0], str) else cols)

    def tube(self, pts, r, col, n=10, caps=(True, True), hint=None, steps=18):
        """A round cord or horn through control points; r: a number or a function of 0..1."""
        def at(t):
            q = [Vector(p) for p in pts]
            while len(q) > 1:
                q = [a.lerp(b, t) for a, b in zip(q, q[1:])]
            return q[0]
        R = r if callable(r) else (lambda t: r)
        self.loft([(at(i / steps), R(i / steps), R(i / steps), W) for i in range(steps + 1)], col, n=n, caps=caps, hint=hint or V(1, .01, 0))

    def rock(self, c, r, col, seed=0, n=14, m=10, sq=1.0, cut=.45):
        o = Vector((seed * 7.3, seed * 1.7, seed * 3.1))
        def shape(x, y, z):
            v = Vector((x, y, z)); k = 1 + cut * noise.noise(v * 1.25 + o) + .16 * noise.noise(v * 3.2 + o) + .05 * noise.noise(v * 8 + o); return x * k, y * k, z * k * sq
        self.ball(V(*c), (r, r, r) if not isinstance(r, tuple) else r, W, lambda j, k: blend(col, ROCK3, .5 * max(0, j / m - .45)), n=n, m=m, shape=shape)

    def eye(self, c, r, col="G#ffe9a0", pupil="W#0a0608", out=(0, 1, 0)):
        o = V(*out).normalized(); self.ball(c, (r, r, r), W, col, n=12, m=8); self.ball(c + o * r * .55, (r * .55, r * .55, r * .62), W, pupil, n=10, m=6)


# ---------- weapons for hands nobody can see: grip below, business end up, middle of the weight at the origin ----------
def club():
    m = Thing(); m.lathe([(.030, -1.25), (.050, -1.22), (.050, -1.17), (.036, -1.14), (.034, -.62), (.055, -.56), (.060, -.50), (.13, .10), (.165, .52), (.170, .66), (.13, .74), (.02, .77)], [GOLD, GOLD, GOLD, "L#5a1a14", GOLD, GOLD, IRON, IRON, IRON, IRON2, IRON2], n=24)
    for j in range(6):
        u = -.30 + j * .175; r = lerp(.075, .165, (u + .5) / 1.05)
        for i in range(8):
            a = TAU * (i + .5 * (j % 2)) / 8; m.spike(ring(r * .85, a, u), ring(r + .085, a, u), .034, W, [IRON2, STEEL, STEEL], thick=1, n=6, segs=3)
    for u in (-.42, .58):
        r = lerp(.066, .172, (u + .5) / 1.08); m.lathe([(r, u - .03), (r + .022, u - .02), (r + .022, u + .02), (r, u + .03)], GOLD, n=24)
    return [("Club", m)]


def axe():
    m = Thing(); m.tube([V(0, 0, -1.2), V(0, .03, -.4), V(0, -.03, .3), V(0, 0, .85)], .034, WOOD2, n=10)
    for u in (-1.2, .84):
        m.ball(V(0, 0, u), (.055, .055, .055), W, GOLD, n=12, m=8)
    for q in (1, -1):
        rows = []
        for i in range(13):
            t = i / 12; a = lerp(-.95, .95, t); wide = .62 if q > 0 else .34; f0, u0 = .03, .45 + .13 * (t - .5) * 2
            f1, u1 = wide * (math.cos(a) * .55 + .45), .45 + math.sin(a) * (.58 if q > 0 else .34)
            rows.append([m.vert(V(s, q * f, u), W) for f, u, s in ((f0, u0, .040), (lerp(f0, f1, .55), lerp(u0, u1, .72), .026), (lerp(f0, f1, .86), lerp(u0, u1, .93), .016), (f1, u1, 0), (lerp(f0, f1, .86), lerp(u0, u1, .93), -.016), (lerp(f0, f1, .55), lerp(u0, u1, .72), -.026), (f0, u0, -.040))])
        for a, b in zip(rows, rows[1:]):
            for k in range(6):
                m.face((a[k], b[k], b[k + 1], a[k + 1]), (IRON, STEEL, EDGE, EDGE, STEEL, IRON)[k])
        for r in (rows[0], rows[-1]):
            m.face(r, IRON2)
    for u in (.25, .66):
        m.lathe([(.040, u - .04), (.060, u - .03), (.060, u + .03), (.040, u + .04)], GOLD, n=16)
    m.spike(V(0, 0, .86), V(0, 0, 1.18), .045, W, EDGE, thick=.6)
    return [("Axe", m)]


def trident():
    m = Thing(); m.tube([V(0, 0, -1.5), V(0, 0, .35)], .028, "D#24465a", n=10)
    for u in (-1.48, -.2, .30):
        m.lathe([(.030, u - .05), (.052, u - .02), (.052, u + .02), (.030, u + .05)], GOLD, n=16)
    m.tube([V(-.30, 0, .52), V(-.26, 0, .30), V(.26, 0, .30), V(.30, 0, .52)], .036, STEEL)
    for s, h in ((-.30, 1.0), (0, 1.25), (.30, 1.0)):
        m.loft([(V(s, 0, .42), .034, .026, W), (V(s, 0, h - .30), .030, .020, W), (V(s, 0, h - .26), .075, .020, W), (V(s, 0, h), .002, .002, W)], [STEEL, EDGE, EDGE], n=8)
    return [("Trident", m)]


def anchor():
    m = Thing(); m.loft([(V(0, 0, -.72), .075, .060, W, .7), (V(0, 0, .62), .050, .045, W, .7)], IRON2, n=12)
    m.lathe([(.115, -.03), (.145, 0), (.115, .03), (.085, 0)], IRON, n=28, c=(0, 0, .76), axis="f", close=True)
    m.tube([V(-.44, 0, .46), V(0, 0, .52), V(.44, 0, .46)], lambda t: .038 + .018 * math.sin(t * PI_), IRON2)
    for q in (1, -1):
        m.ball(V(q * .45, 0, .46), (.060, .060, .060), W, IRON, n=12, m=8)
        m.tube([V(0, 0, -.78), V(q * .34, 0, -.80), V(q * .66, 0, -.52), V(q * .68, 0, -.16)], lambda t: .078 - .030 * t, IRON2)
        for f in (1, -1):
            m.face([m.vert(p, W) for p in (V(q * .86, f * .02, -.34), V(q * .67, f * .05, .10), V(q * .50, f * .02, -.30), V(q * .67, f * .06, -.36))][:: f * q], STEEL)
        m.spike(V(q * .67, 0, -.34), V(q * .67, 0, .12), .15, W, [IRON2, STEEL, STEEL, EDGE, EDGE], thick=.22, n=8)
    for i in range(9):  # a little weed and the rope
        a = i * .7; m.ball(V(math.cos(a) * .085, math.sin(a) * .075, -.10 + i * .035), (.030, .030, .022), W, "D#b59a6a", n=8, m=5)
    return [("Anchor", m)]


PI_ = math.pi


def nail():
    m = Thing(); m.lathe([(.004, -.95), (.045, -.70), (.062, .42), (.17, .46), (.19, .52), (.17, .59), (.05, .61)], [EDGE, STEEL, IRON2, IRON, IRON2, IRON], n=8)
    for i in range(3):
        m.lathe([(.056, .10 + i * .11), (.072, .12 + i * .11), (.056, .14 + i * .11)], RED, n=8)
    return [("Nail", m)]


def arrow():
    m = Thing(); m.tube([V(0, 0, -.85), V(0, 0, .70)], .014, WOOD2, n=8)
    m.loft([(V(0, 0, .66), .020, .018, W), (V(0, 0, .72), .070, .014, W), (V(0, 0, 1.02), .001, .001, W)], [STEEL, EDGE], n=8)
    for i in range(3):
        a = TAU * i / 3
        for j in range(8):
            u = -.82 + j * .045; m.spike(ring(.012, a, u), ring(.105 - .004 * j, a, u - .06), .020, W, WHITE if j % 3 else RED, thick=.15, n=4, segs=2)
    return [("Arrow", m)]


def cleaver():
    m = Thing(); m.tube([V(0, 0, -1.0), V(0, 0, -.35)], .040, "L#3c2018", n=10); m.lathe([(.05, -1.06), (.075, -1.03), (.05, -.98)], GOLD, n=16)
    prof = [(-.10, -.34), (-.10, .95), (.16, 1.12), (.34, .92), (.36, .10), (.24, -.30)]; back, front = [], []
    for s, row in ((.030, back), (-.030, front)):
        row += [m.vert(V(s * (.1 if i in (2, 3, 4, 5) else 1), f, u), W) for i, (f, u) in enumerate(prof)]
        inner = [m.vert(V(s, f * .78 - .01, u * .96 + .012), W) for f, u in prof]
        for i in range(6):
            j = (i + 1) % 6; m.face((row[i], row[j], inner[j], inner[i]), EDGE if 1 <= i <= 4 else STEEL)
        m.face(inner, STEEL)
    for i in range(3):
        m.lathe([(.055, -.012), (.085, 0), (.055, .012)], IRON, n=16, c=(0, -.0, .10 + i * .27), axis="s")
    return [("Cleaver", m)]


def shears():
    out = []
    for q, name in ((1, "ShearA"), (-1, "ShearB")):
        m = Thing(); m.loft([(V(q * .02, 0, 0), .075, .022, W), (V(q * .06, 0, .45), .070, .020, W), (V(q * .03, 0, .95), .042, .014, W), (V(-q * .01, 0, 1.22), .002, .002, W)], [STEEL, EDGE, EDGE], n=8)
        m.tube([V(0, 0, 0), V(-q * .10, 0, -.25), V(-q * .16, 0, -.42)], .040, IRON2); m.lathe([(.15, -.035), (.20, 0), (.15, .035), (.105, 0)], RED, n=28, c=(-q * .26, 0, -.58), axis="f", close=True)
        m.lathe([(.02, -.05), (.05, -.04), (.05, .04), (.02, .05)], GOLD, n=16, axis="f"); out.append((name, m))
    return out


# ---------- things ----------
def mill():
    m = Thing(); m.lathe([(.16, -.20), (.94, -.20), (1.0, -.14), (1.0, .14), (.94, .20), (.16, .20)], [ROCK, ROCK2, ROCK, ROCK2, ROCK], n=44, axis="f", close=True, wob=lambda a, h: 1 + .012 * math.sin(a * 9) + .008 * math.sin(a * 23))
    for q in (1, -1):
        for i in range(16):
            a = TAU * i / 16; p, r = ring(.24, a, 0), ring(.90, a + .32, 0); m.spike(V(p.x, q * .200, -p.y), V(r.x, q * .200, -r.y), .030, W, ROCK3, thick=.5, n=4, segs=3, hint=V(0, 1, 0))
    m.lathe([(.96, -.09), (1.025, -.07), (1.025, .07), (.96, .09)], IRON, n=44, axis="f", caps=False)
    return [("Mill", m)]


def wheel():
    m = Thing(); m.lathe([(.80, -.085), (.98, -.085), (.98, .085), (.80, .085)], [WOOD, WOOD2, WOOD, WOOD], n=40, axis="f", close=True); m.lathe([(.975, -.075), (1.02, -.065), (1.02, .065), (.975, .075)], IRON2, n=40, axis="f", caps=False)
    m.lathe([(.05, -.20), (.15, -.17), (.19, -.06), (.19, .06), (.15, .17), (.05, .20)], [GOLD, GOLD, WOOD, GOLD, GOLD], n=24, axis="f")
    for i in range(8):
        a = TAU * i / 8; d = V(math.cos(a), 0, math.sin(a)); m.loft([(d * .15, .050, .035, W), (d * .50, .036, .028, W), (d * .82, .055, .035, W)], WOOD2, n=8, hint=V(0, 1, 0)); m.ball(d * .89 + V(0, .09, 0), (.030, .020, .030), W, GOLD, n=8, m=5); m.ball(d * .89 - V(0, .09, 0), (.030, .020, .030), W, GOLD, n=8, m=5)
    return [("Wheel", m)]


def lamp():
    m = Thing(); m.lathe([(.16, -.52), (.20, -.50), (.20, -.44), (.17, -.42)], INK, n=28); prof = [(.17, -.42)]
    for i in range(9):
        t = (i + .5) / 9; r = .17 + .24 * math.sin(t * PI_) ** .6; prof += [(r + .012, -.42 + .84 * (t - .02)), (r - .012, -.42 + .84 * (t + .045))]
    prof.append((.17, .42)); m.lathe(prof, ["G#ffb45a", "G#ff8a3a"], n=28); m.lathe([(.17, .42), (.20, .44), (.20, .50), (.16, .52)], INK, n=28)
    m.tube([V(-.16, 0, .52), V(-.14, 0, .74), V(.14, 0, .74), V(.16, 0, .52)], .012, IRON)
    for i in range(12):
        a = TAU * i / 12; m.tube([ring(.05, a, -.52), ring(.06, a, -.66), ring(.05, a, -.80 - .04 * (i % 2))], .010, RED, n=5, steps=4)
    return [("Lamp", m)]


def coin():
    m = Thing(); m.lathe([(.86, -.07), (.98, -.07), (1.0, 0), (.98, .07), (.86, .07), (.84, .035), (.34, .035), (.30, .06), (.24, .06), (.24, -.06), (.30, -.06), (.34, -.035), (.84, -.035)], GOLD, n=48, axis="f", close=True)
    for i in range(8):
        a = TAU * i / 8
        for q in (1, -1):
            for k in (.5, .68):
                m.ball(V(math.cos(a) * k, q * .035, math.sin(a) * k), (.050, .022, .050) if k > .6 else (.030, .020, .030), W, "M#e9bd66", n=8, m=5)
    return [("Coin", m)]


def top():
    m = Thing(); m.lathe([(.006, -.62), (.030, -.50), (.055, -.44), (.30, -.18), (.52, .02), (.55, .10), (.50, .17), (.20, .22), (.07, .25), (.05, .46), (.07, .52), (.02, .54)], [EDGE, STEEL, RED, CREAM, GOLD, GOLD, RED, "X#22405a", WOOD2, WOOD2, GOLD], n=36)
    for i in range(10):
        a = TAU * i / 10; m.loft([(ring(.50, a, .09), .030, .012, W), (ring(.68, a + .16, .09), .030, .008, W), (ring(.80, a + .36, .09), .002, .002, W)], [STEEL, EDGE], n=6, hint=V(0, 0, 1))
    return [("Top", m)]


def tower():
    m = Thing(); u = 0; m.box((0, 0, .06), (1.5, 1.5, .16), ROCK2)
    for i in range(4):
        w = 1.05 - i * .17; m.box((0, 0, u + .36), (w, w, .46), CREAM, bevel=.04)
        for s in (-1, 1):
            for f in (-1, 1):
                m.box((s * w * .48, f * w * .48, u + .36), (.07, .07, .48), RED)
            m.box((0, s * w * .505, u + .32), (w * .30, .02, .34), INK); m.box((s * w * .505, 0, u + .32), (.02, w * .30, .34), INK)
        rows = []
        for r, h in ((w * .52, .60), (w * .80, .52), (w * 1.02, .55), (w * 1.00, .60), (w * .40, .80)):
            row = []
            for k in range(32):
                a = TAU * (k + .5) / 32; c, s_ = math.cos(a), math.sin(a); q = 1 / max(abs(c), abs(s_)); corner = (q - 1) / .414; row.append(m.vert(V(c * r * q, s_ * r * q, u + h + (.12 * corner ** 3 if h < .7 else 0)), W))
            rows.append(row)
        for j, (a, b) in enumerate(zip(rows, rows[1:])):
            for k in range(32):
                m.face((a[k], a[(k + 1) % 32], b[(k + 1) % 32], b[k]), (WOOD, WOOD, GOLD, "K#3c4a5a")[j])
        u += .74
    m.lathe([(.10, u + .02), (.10, u + .10), (.03, u + .12), (.03, u + .22), (.09, u + .24), (.03, u + .27), (.03, u + .36), (.075, u + .38), (.03, u + .41), (.03, u + .50), (.055, u + .54), (.001, u + .66)], GOLD, n=16)
    return [("Tower", m)]


def coffin():
    out = []
    for name, lid in (("Coffin", 0), ("CoffinLid", 1)):
        m = Thing(); prof = [(-.30, -1.05), (.30, -1.05), (.46, .55), (.28, 1.05), (-.28, 1.05), (-.46, .55)]; d = .10 if lid else .40
        A = [m.vert(V(s, 0, u), W) for s, u in prof]; B = [m.vert(V(s, -d if not lid else d, u), W) for s, u in prof]; C = [m.vert(V(s * .84, 0 if not lid else d + .03, u * .90), W) for s, u in prof]
        for i in range(6):
            j = (i + 1) % 6; m.face((A[i], A[j], B[j], B[i]), WOOD); m.face((A[i], A[j], C[j], C[i]) if not lid else (B[i], B[j], C[j], C[i]), GOLD if not lid else WOOD2)
        m.face(B if not lid else A, WOOD); D = C
        if not lid:
            D = [m.vert(V(s * .84, -.32, u * .90), W) for s, u in prof]
            for i in range(6):
                j = (i + 1) % 6; m.face((C[i], C[j], D[j], D[i]), "X#2a0d10")
        m.face(D, "X#120608" if not lid else WOOD)
        if lid:
            for u in (-.6, .0, .55):
                m.box((0, .13, u), (.70, .035, .09), IRON2)
            m.lathe([(.10, .13), (.16, .16), (.10, .19)], GOLD, n=20, c=(0, 0, .28), axis="f")
        out.append((name, m))
    return out


def link():
    m = Thing(); N, pts = 28, []
    for i in range(N):
        a = TAU * i / N; pts.append(V(math.cos(a) * .10, 0, math.sin(a) * .10 + math.copysign(.10, math.sin(a)) * (abs(math.sin(a)) > .01)))
    rows = []
    for i, p in enumerate(pts):
        t = (pts[(i + 1) % N] - pts[i - 1]).normalized(); x = V(0, 1, 0); y = t.cross(x); rows.append([m.vert(p + (x * math.cos(TAU * k / 8) + y * math.sin(TAU * k / 8)) * .036, W) for k in range(8)])
    for i in range(N):
        a, b = rows[i], rows[(i + 1) % N]
        for k in range(8):
            m.face((a[k], a[(k + 1) % 8], b[(k + 1) % 8], b[k]), IRON2)
    return [("Link", m)]


def kettle():
    m = Thing(); m.lathe([(.24, -.42), (.40, -.36), (.52, -.12), (.52, .08), (.40, .26), (.24, .33), (.24, .37), (.06, .42), (.05, .46), (.075, .50), (.01, .54)], [IRON, IRON, IRON2, IRON, IRON, GOLD, IRON2, GOLD, GOLD, GOLD], n=36)
    m.tube([V(.45, 0, -.02), V(.72, 0, .02), V(.70, 0, .30), V(.90, 0, .38)], lambda t: .10 - .055 * t, IRON); m.tube([V(-.36, 0, .28), V(-.40, 0, .86), V(.40, 0, .86), V(.36, 0, .28)], .030, BRONZE)
    for i in range(22):
        for j in range(3):
            a = TAU * (i + .5 * j) / 22; r = (.515, .525, .49)[j]; m.ball(ring(r, a, -.12 + j * .10), (.020, .020, .020), W, IRON2, n=6, m=4)
    return [("Kettle", m)]


def stamp():
    m = Thing(); m.box((0, 0, -.62), (1.10, 1.10, .20), RED, bevel=.2); m.box((0, 0, -.32), (1.20, 1.20, .44), "K#8fb8a0", bevel=.12); m.lathe([(.52, -.10), (.44, 0), (.46, .06), (.30, .12)], "K#a7cdb6", n=32)
    m.ball(V(0, 0, .46), (.21, .21, .30), W, "K#b9dcc6", n=20, m=14)  # a lotus bud to hold it by
    for row, (n, r, up, w) in enumerate(((9, .40, .42, .17), (7, .30, .66, .15))):
        for i in range(n):
            q = i / n * TAU + row * .4; m.spike(ring(.14, q, .10), ring(r, q, up), w, W, "K#9ac2aa" if row else "K#86b096", bend=ring(.12, q, -.06), thick=.35)
    return [("Stamp", m)]


def palm():
    """An open hand, palm down, fingers to the front"""
    m = Thing(); C = "K#d8b25a"; m.ball(V(0, -.05, .02), (.42, .46, .17), W, C, n=20, m=12); m.ball(V(-.20, -.18, -.06), (.20, .30, .14), W, C, n=16, m=10); m.ball(V(.22, -.22, -.05), (.17, .28, .12), W, C, n=16, m=10)
    for i, (s0, l, r, sp) in enumerate(((-.31, .62, .100, -.12), (-.105, .74, .108, -.03), (.10, .69, .104, .05), (.29, .54, .090, .14))):
        pts = [V(s0 + sp * t * l, .28 + t * l, .05 + .06 * math.sin(t * math.pi) - .05 * t) for t in (0, .33, .45, .70, .80, 1)]
        for a, b in zip(pts, pts[1:]):
            m.tube([a, b], r * .93, C, n=10)
        for j, q in enumerate(pts):
            m.ball(q, (r * (.97 if j in (1, 2, 3, 4) else .93),) * 3, W, C, n=10, m=7)
        m.ball(pts[-1] + V(0, .035, .055), (r * .62, .075, .045), W, "K#ffe9b0", n=8, m=6)
    th = [V(-.34, -.22, 0), V(-.58, .02, -.02), V(-.70, .26, -.04)]
    for a, b in zip(th, th[1:]):
        m.tube([a, b], .115, C, n=10)
    for q in th:
        m.ball(q, (.122, .122, .118), W, C, n=10, m=7)
    m.tube([V(0, -.42, .03), V(0, -.95, .08)], .27, C, n=24)
    for i in range(12):
        a = i / 12 * TAU; m.ball(V(math.cos(a) * .32, -.72, .06 + math.sin(a) * .30), (.085, .085, .085), W, "K#8fd4b0", n=8, m=6)
    return [("Palm", m)]


def rocket():
    m = Thing(); m.tube([V(.07, 0, -1.15), V(.07, 0, .10)], .014, WOOD2, n=6); m.lathe([(.075, -.36), (.10, -.35), (.10, .22), (.13, .24), (.001, .52)], [INK, RED, GOLD, "X#22405a"], n=20)
    for u in (-.28, -.10, .10):
        m.lathe([(.100, u - .02), (.108, u), (.100, u + .02)], GOLD, n=20)
    return [("Rocket", m)]


def pillar():
    m = Thing(); m.box((0, 0, .10), (.86, .86, .24), ROCK2); m.box((0, 0, 3.10), (.90, .90, .22), ROCK2)
    m.lathe([(.36, .20), (.31, .34), (.28, 1.6), (.31, 2.88), (.38, 3.02)], [ROCK, ROCK, ROCK, ROCK], n=36, wob=lambda a, h: 1 - .06 * abs(math.sin(a * 9)))
    for i in range(46):  # something with scales has wound itself around it
        t = i / 45; a = t * TAU * 2.4; m.ball(ring(.36, a, .45 + t * 2.25), (.075, .075, .060), W, blend("K#6f8a78", GOLD, .35 * (i % 2)), n=8, m=6)
    return [("Pillar", m)]


def boat():
    m = Thing(); rows = []; N = 18
    for i in range(N + 1):
        t = i / N * 2 - 1; w = .36 * (1 - abs(t) ** 2.6) + .008; k = .12 + .34 * abs(t) ** 2.4; b = -.20 + .20 * abs(t) ** 3
        rows.append([m.vert(V(s * w, t * 1.45, u), W) for s, u in ((-1, k), (-.78, lerp(b, k, .35)), (-.35, b), (.35, b), (.78, lerp(b, k, .35)), (1, k), (.88, k), (.62, lerp(b, k, .45)), (.28, b + .06), (-.28, b + .06), (-.62, lerp(b, k, .45)), (-.88, k))])
    for a, b in zip(rows, rows[1:]):
        for j in range(12):
            m.face((a[j], a[(j + 1) % 12], b[(j + 1) % 12], b[j]), (WOOD, BARK, BARK, BARK, WOOD, GOLD, WOOD2, WOOD2, WOOD2, WOOD2, WOOD2, GOLD)[j])
    for f in (-.6, 0, .6):
        m.box((0, f, .06), (.60, .13, .035), WOOD2)
    m.tube([V(0, 1.40, .42), V(0, 1.62, .95), V(0, 1.45, 1.10)], .020, WOOD); m.lathe([(.07, -.13), (.11, -.08), (.11, .08), (.07, .13)], ["G#9ff0d0"], n=16, c=(0, 1.44, .92))
    return [("Boat", m)]


# ---------- beasts: hinge of the jaw at the origin, looking along +f ----------
def skull(m, prof, cols, n=24, hint=None):
    """A head as rings from the neck to the nose: (f, u, half width, half height, squareness)."""
    m.loft([(V(0, f, u), w, h, W, e) for f, u, w, h, e in prof], cols, n=n, hint=hint or V(1, 0, 0))


def teeth(m, pts, r, down, col="X#f6efdc"):
    for (s, f, u), l in pts:
        m.spike(V(s, f, u), V(s * .96, f + .01, u + (-l if down else l)), r, W, col, bend=V(0, .02, 0), thick=.9, n=7, segs=4)


def tiger():
    U, J = Thing(), Thing(); O, D, K_ = "H#d9822e", "H#8a4312", "H#17110f"
    skull(U, [(-.55, .22, .30, .30, 1), (-.25, .28, .43, .36, .95), (.02, .30, .45, .36, .92), (.25, .25, .38, .29, .9), (.45, .17, .27, .20, .85), (.68, .13, .23, .16, .82), (.80, .12, .15, .11, .85)], [D, O, O, O, "H#f0d8b0", "H#f6ead2"])
    skull(J, [(-.25, -.12, .30, .12, .9), (.10, -.15, .26, .10, .85), (.45, -.13, .19, .08, .8), (.68, -.10, .11, .06, .85)], ["H#f0d8b0"] * 3)
    U.ball(V(0, .80, .20), (.085, .060, .055), W, "L#5a2620", n=12, m=8); J.ball(V(0, .28, -.07), (.13, .30, .045), W, "S#b8443c", n=14, m=8); U.ball(V(0, .30, .02), (.20, .40, .07), W, "S#5a1518", n=14, m=8)
    for q in (1, -1):
        U.eye(V(q * .215, .32, .385), .062, "G#ffd23a", out=(q * .5, 1, .1)); U.spike(V(q * .09, .36, .50), V(q * .34, .16, .60), .038, W, K_, thick=.5)
        U.ball(V(q * .34, -.12, .62), (.13, .07, .14), W, O, n=12, m=8); U.ball(V(q * .34, -.06, .62), (.085, .05, .10), W, "H#f3e2c6", n=10, m=7)
        U.ball(V(q * .13, .66, .10), (.13, .16, .11), W, "H#f6ead2", n=12, m=8)
        for i in range(5):  # stripes
            U.spike(V(q * .06, -.32 + i * .13, .655 - .01 * i * i), V(q * .43, -.24 + i * .13, .36), .036, W, K_, bend=V(q * .10, 0, .10), thick=.35, n=6)
        for i in range(8):  # ruff
            a = -.9 + i * .28; b = V(q * (.40 * math.cos(a) + .03), -.22, .20 + .40 * math.sin(a)); U.spike(b, b + V(q * .22 * math.cos(a), -.26, .20 * math.sin(a)), .11, W, "H#f3e2c6" if i % 2 else O, thick=.5)
        for i in range(3):
            U.spike(V(q * .18, .70, .10 - i * .03), V(q * .62, .55 - i * .05, .16 - i * .10), .006, W, WHITE, bend=V(q * .05, .05, .04), thick=1, n=4)
        J.spike(V(q * .18, -.05, -.18), V(q * .24, .02, -.42), .11, W, "H#f3e2c6", thick=.6)
    teeth(U, [((q * .125, .68, .05), .26) for q in (1, -1)] + [((s * .042, .76, .04), .07) for s in (-1, 0, 1)] + [((q * .20, .42 - i * .11, .04), .09) for q in (1, -1) for i in range(3)], .034, True)
    teeth(J, [((q * .10, .60, -.07), .20) for q in (1, -1)] + [((q * .17, .36 - i * .11, -.06), .08) for q in (1, -1) for i in range(3)], .030, False)
    return [("TigerTop", U), ("TigerJaw", J)]


def bull():
    U = Thing(); H1, H2 = "H#3a2a26", "H#241916"
    skull(U, [(-.55, .25, .36, .36, 1), (-.20, .24, .38, .34, .9), (.10, .16, .33, .30, .85), (.45, .00, .24, .23, .8), (.72, -.10, .21, .20, .8), (.86, -.12, .15, .14, .85)], [H2, H1, H1, H1, "H#6a5148"])
    for q in (1, -1):
        U.eye(V(q * .285, .20, .30), .052, "G#ff5a2a", out=(q, .8, 0)); U.ball(V(q * .085, .86, -.09), (.045, .03, .04), W, "W#0a0606", n=10, m=6)
        U.tube([V(q * .24, -.18, .48), V(q * .72, -.22, .56), V(q * .98, .16, .62), V(q * .86, .52, .98)], lambda t: .115 * (1 - t) ** .7 + .004, [ "X#efe0c0"] * 12 + ["X#5a4030"] * 6, n=14); U.lathe([(.12, -.03), (.14, 0), (.12, .03)], GOLD, n=20, c=(q * .33, -.19, .49), axis="s")
        U.spike(V(q * .32, -.25, .36), V(q * .68, -.30, .22), .10, W, H1, thick=.4)
    U.lathe([(.075, -.02), (.10, 0), (.075, .02), (.055, 0)], GOLD, n=24, c=(0, .92, -.24), axis="f", close=True)
    for i in range(14):
        a = random.Random(i); U.spike(V(a.uniform(-.2, .2), -.25 + a.uniform(-.1, .2), .55), V(a.uniform(-.25, .25), .22 + a.uniform(-.1, .1), .52 + a.uniform(-.1, .1)), .055, W, H2, bend=V(0, 0, .14), thick=.6)
    return [("Bull", U)]


def shark():
    U, J = Thing(), Thing(); A, B = "X#4a6478", "X#dfe6e8"
    N = 26; prof = [(-2.3, .05, .02, .06), (-2.0, .03, .06, .11), (-1.5, .02, .16, .22), (-.9, .02, .31, .38), (-.3, .05, .40, .43), (.15, .10, .37, .34), (.50, .14, .27, .22), (.80, .17, .15, .12), (.98, .18, .04, .04)]; rows = []
    for f, u, w, h in prof:
        rows.append([U.vert(V(math.cos(TAU * k / N) * w, f, u + math.sin(TAU * k / N) * h * (1 if math.sin(TAU * k / N) > 0 or f < -.2 else .45)), W) for k in range(N)])
    for a, b in zip(rows, rows[1:]):
        for k in range(N):
            U.face((a[k], a[(k + 1) % N], b[(k + 1) % N], b[k]), A if k < N / 2 + 1 or k > N - 2 else B)
    U.spike(V(0, -.55, .36), V(0, -1.15, .98), .34, W, A, bend=V(0, .10, .06), thick=.12, n=8, segs=7, hint=V(0, 1, 0))
    for q in (1, -1):
        U.spike(V(q * .28, -.35, -.08), V(q * 1.15, -.95, -.32), .26, W, A, bend=V(q * .05, .12, .05), thick=.14, n=8, segs=7, hint=V(0, 1, 0)); U.eye(V(q * .275, .40, .20), .035, "W#050608", "W#050608", out=(q, .3, 0))
        for i in range(4):
            U.spike(V(q * .385, -.22 - i * .09, .20), V(q * .385, -.26 - i * .09, -.10), .020, W, "X#22303c", thick=.6, n=5)
    for q in (1, -1):
        U.spike(V(0, -2.15, .05), V(0, -2.75, .05 + q * (.72 if q > 0 else .42)), .20, W, A, bend=V(0, .12, 0), thick=.12, n=8, segs=7, hint=V(0, 1, 0))
    J.loft([(V(0, -.20, -.16), .30, .10, W), (V(0, .15, -.17), .25, .08, W), (V(0, .45, -.13), .14, .05, W), (V(0, .60, -.10), .03, .02, W)], B, n=18); J.ball(V(0, .14, -.09), (.18, .28, .03), W, "S#8a2a30", n=12, m=7); U.ball(V(0, .22, .02), (.23, .34, .05), W, "S#5a1518", n=12, m=7)
    for q in (1, -1):
        teeth(U, [((q * (.27 - .055 * i), .08 + i * .125, .02), .12) for i in range(5)], .038, True); teeth(J, [((q * (.23 - .045 * i), .05 + i * .115, -.10), .10) for i in range(5)], .034, False)
    return [("SharkTop", U), ("SharkJaw", J)]


def boar():
    U = Thing(); H1, H2 = "H#6a4a34", "H#3a261a"
    skull(U, [(-.60, .20, .34, .38, 1), (-.20, .20, .36, .36, .95), (.15, .10, .28, .27, .9), (.50, -.02, .18, .18, .85), (.84, -.06, .14, .14, .8), (.90, -.06, .15, .15, .8)], [H2, H1, H1, H1, "S#b07a68"])
    for q in (1, -1):
        U.ball(V(q * .055, .91, -.05), (.030, .02, .045), W, "W#0a0606", n=8, m=6); U.eye(V(q * .24, .24, .26), .036, "G#ff7a3a", out=(q, .6, 0)); U.spike(V(q * .22, -.22, .46), V(q * .40, -.34, .80), .12, W, H1, thick=.4)
        U.tube([V(q * .16, .56, -.14), V(q * .42, .72, -.16), V(q * .44, .84, .16), V(q * .30, .82, .40)], lambda t: .055 * (1 - t) ** .6 + .003, "X#f3e8cc", n=10); U.tube([V(q * .17, .42, -.12), V(q * .30, .50, -.12), V(q * .31, .56, .06)], lambda t: .038 * (1 - t) ** .6 + .002, "X#f3e8cc", n=8)
    for i in range(26):
        t = i / 25; U.spike(V(.03 * math.sin(i * 5), .20 - t * .95, .40 + .14 * math.sin(t * 2.2)), V(.06 * math.sin(i * 3), -.05 - t * 1.05, .80 + .12 * math.sin(t * 2.5)), .06, W, H2 if i % 3 else H1, thick=.5)
    return [("Boar", U)]


def stag():
    U = Thing(); H1 = "H#a87848"
    skull(U, [(-.75, -.10, .20, .26, 1), (-.35, .16, .24, .28, 1), (-.05, .20, .23, .24, .95), (.28, .10, .16, .17, .9), (.60, -.02, .10, .11, .85), (.76, -.05, .075, .08, .85)], ["H#8a5c34", H1, H1, H1, "H#e8d2b0"]); U.ball(V(0, .78, -.02), (.05, .035, .04), W, "W#0c0808", n=10, m=6)
    for q in (1, -1):
        U.eye(V(q * .19, .16, .25), .040, "W#140a08", "W#140a08", out=(q, .5, 0)); U.spike(V(q * .18, -.20, .34), V(q * .52, -.24, .50), .10, W, H1, thick=.4)
        main = [V(q * .10, -.12, .42), V(q * .40, -.42, .78), V(q * .86, -.20, 1.10), V(q * .74, .26, 1.62)]; U.tube(main, lambda t: .046 * (1 - t) ** .5 + .006, "X#d8c09a", n=9)
        for a, b in ((V(q * .20, -.20, .58), V(q * .30, .28, .84)), (V(q * .42, -.27, .84), V(q * .46, .18, 1.22)), (V(q * .62, -.20, 1.04), V(q * .98, -.16, 1.42)), (V(q * .70, -.06, 1.26), V(q * 1.02, .14, 1.60))):
            U.spike(a, b, .032, W, "X#e8d8b8", bend=V(0, .04, -.04), thick=1, n=8)
    return [("Stag", U)]


def rooster():
    U, J = Thing(), Thing(); A, B = "F#e8e2d4", "F#c9682a"
    skull(U, [(-.60, -.10, .30, .34, 1), (-.25, .16, .25, .28, 1), (.02, .24, .21, .22, 1), (.22, .22, .12, .12, 1), (.30, .20, .07, .07, 1)], [B, A, A, A]); U.spike(V(0, .20, .21), V(0, .66, .04), .10, W, "X#e0a030", bend=V(0, .02, .05), thick=1, n=9, segs=6); J.spike(V(0, .16, .05), V(0, .50, -.02), .075, W, "X#c98a22", thick=.6, n=8)
    for i in range(6):
        t = i / 5; U.spike(V(0, .28 - t * .56, .36 + .10 * math.sin(t * PI_)), V(0, .26 - t * .74, .60 + .22 * math.sin(t * PI_ * .9)), .085, W, "S#c2201c", thick=.3, n=7, hint=V(0, 1, 0))
    for q in (1, -1):
        U.eye(V(q * .165, .10, .28), .045, "G#ffb03a", out=(q, .5, 0)); J.ball(V(q * .045, .16, -.10), (.045, .04, .13), W, "S#c2201c", n=10, m=7)
        for i in range(9):
            a = i * .33; b = V(q * .24 * math.sin(a + .3), -.30, .06 + .26 * math.cos(a)); U.spike(b, b + V(q * .20 * math.sin(a + .3), -.45, .10 * math.cos(a) - .16), .10, W, B if i % 2 else "F#8a3a1c", thick=.25)
    return [("RoosterTop", U), ("RoosterJaw", J)]


def whale():
    m = Thing(); A, B = "X#3a5a78", "X#d8e2e6"; N = 30; rows = []
    for f, u, w, h in ((-2.4, .30, .05, .04), (-2.0, .22, .12, .12), (-1.4, .10, .28, .28), (-.7, .02, .50, .48), (0, 0, .62, .58), (.7, .02, .60, .56), (1.15, .04, .51, .47), (1.42, .04, .39, .36), (1.60, .04, .26, .24), (1.70, .04, .12, .11), (1.72, .04, .012, .011)):
        rows.append([m.vert(V(math.cos(TAU * k / N) * w, f, u + math.sin(TAU * k / N) * h), W) for k in range(N)])
    for a, b in zip(rows, rows[1:]):
        for k in range(N):
            m.face((a[k], a[(k + 1) % N], b[(k + 1) % N], b[k]), A if k < N / 2 + 2 or k > N - 3 else (B if k % 2 else "X#a8bcc8"))
    for q in (1, -1):
        m.eye(V(q * .57, .82, -.02), .045, "W#0a0c10", "W#0a0c10", out=(q, 0, 0)); m.spike(V(q * .50, .15, -.20), V(q * 1.35, -.55, -.42), .24, W, A, bend=V(q * .1, .1, -.1), thick=.18, n=8, segs=7, hint=V(0, 1, 0)); m.spike(V(0, -2.30, .30), V(q * .95, -2.75, .40), .26, W, A, bend=V(0, .18, .02), thick=.16, n=8, segs=7, hint=V(0, 1, 0))
    return [("Whale", m)]


def claw():
    out = []
    for name, q in (("ClawTop", 1), ("ClawJaw", -1)):
        m = Thing(); C1, C2 = "X#b8371f", "X#e8a27a"; r = .30 if q > 0 else .20
        m.tube([V(0, 0, 0), V(0, .35, q * .42), V(0, 1.0, q * .52), V(0, 1.42, q * .04)], lambda t: r * (1 - t) ** .6 + .006, [C1] * 13 + [C2] * 5, n=16, steps=18)
        for i in range(6):
            t = .22 + i * .11; m.ball(V(0, .10 + t * 1.32, q * (.36 * math.sin(t * PI_) - .16 * (1 - t) - .02)), (.045, .055, .045), W, C2, n=8, m=6)
        if q > 0:
            m.ball(V(0, -.18, 0), (.30, .36, .32), W, C1, n=18, m=12)
            for i in range(9):
                a = i * 2.4; m.ball(V(.20 * math.cos(a), -.10 + i * .07, .20 + .10 * math.sin(a)), (.035, .035, .035), W, C2, n=7, m=5)
        out.append((name, m))
    return out


def talon():
    m = Thing(); m.tube([V(0, -.10, .10), V(0, -.05, 1.3)], .13, "X#d8a040", n=14); m.ball(V(0, -.08, 1.35), (.30, .30, .40), W, "F#e8dcc4", n=16, m=10)
    for s, f in ((0, 1), (.62, .75), (-.62, .75), (0, -1)):
        d = V(s, f, 0).normalized(); m.tube([V(0, 0, .08), d * .32 + V(0, 0, .30), d * .62 + V(0, 0, .10), d * .66 + V(0, 0, -.12)], lambda t: .105 - .035 * t, "X#d8a040", n=12); m.spike(d * .66 + V(0, 0, -.08), d * .46 + V(0, 0, -.52), .070, W, "X#1c1614", bend=d * .16, thick=1, n=9, segs=6)
    for i in range(12):
        a = TAU * i / 12; b = ring(.22, a, 1.25); m.spike(b, b + ring(.10, a, 0) + V(0, 0, -.62), .10, W, "F#e8dcc4" if i % 2 else "F#a8845c", thick=.3)
    return [("Talon", m)]


def shell():
    m = Thing(); N, M = 36, 12; rows = []
    for j in range(M + 1):
        t = j / M; rows.append([m.vert(ring(1.0 * math.cos(t * 1.5) ** .75 + .001, TAU * k / N, .62 * math.sin(t * 1.5) ** .9), W) for k in range(N)])
    for j in range(M):
        for k in range(N):
            m.face((rows[j][k], rows[j][(k + 1) % N], rows[j + 1][(k + 1) % N], rows[j + 1][k]), "K#5a6a3c" if j > 1 else "K#8a7a48")
    for r, n in ((0, 1), (.46, 6), (.82, 12)):
        for i in range(n):
            a = TAU * (i + .5) / n; t = math.acos(min(1, (r + .001) ** (1 / .75))) / 1.5 if r else 1; h = .62 * math.sin(t * 1.5) ** .9; w = .24 if r < .8 else .17; c = ring(r, a, h * .93)
            m.ball(c, (w, w, .12), W, lambda j, k: ("K#93a05a", "K#7a8a48", "K#5f7038", "K#48562c")[min(3, j)], n=6, m=6)
    return [("Shell", m)]


def bee():
    b, w = Thing(), Thing(); b.ball(V(0, -.24, -.02), (.18, .32, .17), W, lambda j, k: "X#1c1410" if k % 1 == 0 and j % 1 == 0 and (int((k + 1) / 2) % 2 == 0 and False) else "X#e8a82a", n=16, m=10)
    for i in range(3):
        b.lathe([(.155 - .02 * i, -.045), (.182 - .025 * i, 0), (.155 - .02 * i, .045)], "X#1c1410", n=18, c=(0, -.16 - i * .13, -.02), axis="f")
    b.ball(V(0, .12, .02), (.15, .15, .15), W, "H#c98a22", n=14, m=9); b.ball(V(0, .30, 0), (.10, .09, .10), W, "X#1c1410", n=12, m=8); b.spike(V(0, -.52, -.02), V(0, -.78, -.06), .035, W, STEEL, thick=1)
    for q in (1, -1):
        b.ball(V(q * .07, .34, .03), (.045, .05, .06), W, "X#5a1a12", n=8, m=6); b.spike(V(q * .04, .36, .08), V(q * .12, .58, .16), .010, W, INK, thick=1, n=4)
        w.loft([(V(q * .08, .10, .12), .05, .006, W), (V(q * .42, .02, .20), .13, .005, W), (V(q * .74, -.08, .22), .02, .003, W)], "X#e8f2f6", n=8, hint=V(0, 1, 0))
        for i in range(3):
            b.tube([V(q * .08, .16 - i * .09, -.08), V(q * .24, .16 - i * .10, -.12), V(q * .22, .12 - i * .11, -.30)], .012, INK, n=5, steps=5)
    return [("Bee", b), ("BeeWing", w)]


def bat():
    m = Thing(); m.ball(V(0, 0, 0), (.11, .20, .10), W, "H#2c2024", n=12, m=8); m.ball(V(0, .20, .05), (.085, .08, .08), W, "H#3a2a2e", n=12, m=8)
    for q in (1, -1):
        m.spike(V(q * .05, .18, .10), V(q * .10, .16, .26), .045, W, "H#3a2a2e", thick=.4); m.ball(V(q * .035, .27, .07), (.014, .012, .014), W, "G#ff4a3a", n=6, m=4)
        P = [V(q * .08, .10, .04), V(q * .52, .26, .12), V(q * 1.05, .02, .04), V(q * .88, -.20, .02), V(q * .70, -.10, .06), V(q * .56, -.30, .02), V(q * .38, -.14, .05), V(q * .24, -.28, .02), V(q * .08, -.12, .02)]; c = m.vert(V(q * .45, .02, .10), W); I = [m.vert(p, W) for p in P]
        for i in range(9):
            m.face((c, I[i], I[(i + 1) % 9]), "L#4a2a30")
        for k in (2, 3, 5, 7):
            m.tube([P[1], P[k]], lambda t: .012 - .008 * t, "H#1c1416", n=4, steps=2)
    return [("Bat", m)]


def ray():
    m = Thing(); N = 25; rows = []
    for i in range(N):
        t = i / (N - 1) * 2 - 1; a = abs(t); lead = .52 - .95 * a ** 1.25; trail = -.55 + .18 * a - .10 * math.sin(a * PI_); th = .13 * (1 - a) ** 1.3 + .004; u = .10 * a * a
        rows.append([m.vert(V(t * 1.25, lerp(lead, trail, k), u + th * h), W) for k, h in ((0, 0), (.25, .8), (.55, 1), (1, 0), (.55, -.6), (.25, -.5))])
    for a, b in zip(rows, rows[1:]):
        for k in range(6):
            m.face((a[k], b[k], b[(k + 1) % 6], a[(k + 1) % 6]), "X#24364e" if k < 3 else "X#c8d8e4")
    m.tube([V(0, -.52, .03), V(0, -1.0, .04), V(.05, -1.7, .10)], lambda t: .035 * (1 - t) + .003, "X#1a2738", n=6)
    for q in (1, -1):
        m.spike(V(q * .15, .45, .02), V(q * .17, .72, .0), .06, W, "X#24364e", thick=.5); m.ball(V(q * .23, .40, .07), (.03, .03, .03), W, "G#9fe8ff", n=8, m=5)
        for i in range(5):
            m.ball(V(q * (.30 + i * .15), .02 - i * .04, .135 - i * .012), (.035, .035, .010), W, "G#7fd0ff", n=8, m=4)
    return [("Ray", m)]


def beetle():
    m = Thing(); m.ball(V(0, -.12, 0), (.27, .40, .22), W, "M#2f6a3a", n=18, m=12, shape=lambda x, y, z: (x, y, z if z > 0 else z * .35)); m.ball(V(0, .30, .01), (.20, .13, .14), W, "M#1f4a2c", n=14, m=9); m.spike(V(0, .22, .20), V(0, -.52, .16), .012, W, GOLD, bend=V(0, 0, .055), thick=1, n=5)
    m.tube([V(0, .40, .06), V(0, .62, .02), V(0, .80, .22), V(0, .74, .42)], lambda t: .045 - .015 * t, "M#17301f", n=9)
    for q in (1, -1):
        m.tube([V(0, .75, .36), V(q * .05, .76, .44), V(q * .12, .74, .50)], lambda t: .025 - .018 * t, "M#17301f", n=6, steps=5); m.ball(V(q * .12, .40, .06), (.035, .03, .035), W, "G#ffd23a", n=8, m=5)
        for i in range(3):
            f = .20 - i * .20; m.tube([V(q * .20, f, -.02), V(q * .44, f + .04 - i * .05, .10), V(q * .50, f + .02 - i * .10, -.12)], .018, "M#17301f", n=6, steps=6)
    return [("Beetle", m)]


def jelly():
    m = Thing(); N = 32; m.lathe([(.001, .42), (.20, .40), (.36, .30), (.45, .12), (.46, 0), (.40, -.05), (.34, .02), (.20, .16)], ["X#cfe6ff", "X#b8c8ff", "X#c79bff", "X#ff9ae0", "X#ffd0f0", "X#a87ad8", "X#a87ad8"], n=N, wob=lambda a, h: 1 + (.05 * math.cos(a * 8) if h < .1 else 0))
    for i in range(12):
        a = TAU * i / 12; r = .34; m.tube([ring(r, a, -.02), ring(r * 1.15, a + .2, -.35), ring(r * .8, a - .2, -.70), ring(r, a + .1, -1.05 - .15 * (i % 3))], lambda t: .016 * (1 - t) + .003, "X#ffb8ec", n=5, steps=12)
    for i in range(5):
        a = TAU * i / 5; m.tube([ring(.08, a, .10), ring(.16, a + .5, -.25), ring(.06, a, -.60)], lambda t: .045 * (1 - t) + .008, "X#e8d0ff", n=7, steps=12)
    return [("Jelly", m)]


# ---------- what grows ----------
def cedar():
    m = Thing(); m.tube([V(0, 0, -.2), V(.06, 0, .9), V(-.05, .03, 1.8), V(0, 0, 2.7)], lambda t: .24 * (1 - t) ** .8 + .02, BARK, n=14)
    for i in range(7):
        a = TAU * i / 7; m.spike(ring(.16, a, .12), ring(.58, a + .2, -.16), .12, W, BARK, bend=V(0, 0, .05), thick=.8)
    r_ = random.Random(3)
    for j in range(7):
        u = .85 + j * .28; r = .92 * (1 - j / 7.6)
        for i in range(11):
            a = TAU * (i + .5 * (j % 2)) / 11 + r_.uniform(-.1, .1); m.spike(ring(.06, a, u + .10), ring(r * r_.uniform(.88, 1.08), a, u - .18), .17 * (1 - j / 11), W, blend("N#2c4a30", "N#5a7a3c", r_.random()), bend=V(0, 0, .10), thick=.35, n=6)
    m.spike(V(0, 0, 2.55), V(0, 0, 3.05), .13, W, "N#4a6a38", thick=1)
    return [("Cedar", m)]


def shroom():
    m = Thing(); m.tube([V(0, 0, -.15), V(.06, .02, .3), V(0, 0, .72)], lambda t: .19 - .07 * math.sin(t * PI_ * .8), CREAM, n=16)
    m.lathe([(.10, .62), (.52, .58), (.62, .62), (.60, .72), (.46, .94), (.24, 1.06), (.001, 1.10)], ["X#e8c8a8", "X#d89a6a", "X#7a2a8a", "X#9a3aa8", "X#a848b8", "X#b85ac8"], n=36, wob=lambda a, h: 1 + .02 * math.sin(a * 5)); m.lathe([(.14, .44), (.27, .38), (.25, .41), (.13, .48)], CREAM, n=24)
    for i in range(15):
        a = i * 2.4; r = .12 + .40 * (i / 15) ** .6; m.ball(ring(r, a, 1.07 - .62 * r * r - .10 * r), (.055 + .02 * math.sin(i), .055, .026), W, "G#ffe9ff", n=9, m=5)
    for i in range(26):
        a = TAU * i / 26; m.loft([(ring(.12, a, .615), .004, .02, W), (ring(.50, a, .60), .004, .03, W)], "X#f3dcc0", n=4)
    return [("Shroom", m)]


def coral():
    m = Thing(); r_ = random.Random(8)
    def grow(p, d, r, k, col):
        q = p + d * (.34 * r / .10 + .10); m.tube([p, p.lerp(q, .5) + V(r_.uniform(-.05, .05), r_.uniform(-.05, .05), .02), q], lambda t: r * (1 - .28 * t), col, n=9, steps=5); m.ball(q, (r * .80, r * .80, r * .80), W, "X#ffd8c8" if k == 0 else col, n=9, m=6)
        if k:
            for i in range(3):
                a = TAU * i / 3 + r_.uniform(0, 2); grow(q, (d + V(math.cos(a) * .75, math.sin(a) * .75, .25)).normalized(), r * .68, k - 1, col)
    for i in range(5):
        a = TAU * i / 5; grow(ring(.16, a, -.1), (ring(.45, a, 1)).normalized(), .12 if i else .15, 2, ("X#e0503c", "X#e8765a", "X#d83a5a")[i % 3])
    return [("Coral", m)]


def crystal():
    m = Thing(); r_ = random.Random(4)
    for i in range(9):
        a = TAU * i / 8; big = i == 8; b = ring(0 if big else .20, a, -.1); d = (V(0, 0, 1) if big else (ring(.55, a, 1.0)).normalized()); L = 1.55 if big else r_.uniform(.65, 1.15); r = .19 if big else r_.uniform(.09, .14)
        m.loft([(b, r * .8, r * .8, W), (b + d * L * .78, r, r, W), (b + d * L, .004, .004, W)], ["X#9ab8ff", "X#eef4ff"], n=6)
    return [("Crystal", m)]


def flower():
    m = Thing(); m.tube([V(0, 0, 0), V(.06, 0, .5), V(0, 0, 1.0)], .040, "N#4a7a30", n=8); c = V(0, .06, 1.02)
    for r, n, l, col in ((.20, 17, .40, "F#ffb82a"), (.17, 14, .33, "F#ffd65a")):
        for i in range(n):
            a = TAU * (i + (.5 if l < .4 else 0)) / n; d = V(math.cos(a), .0, math.sin(a)); m.spike(c + d * r, c + d * (r + l) + V(0, .04 if l < .4 else -.02, 0), .075, W, col, bend=V(0, .05, 0), thick=.2, n=6, hint=V(0, 1, 0).cross(d))
    m.ball(c, (.23, .07, .23), W, lambda j, k: "D#3a2210" if (j + k) % 2 else "D#6a4218", n=24, m=12)
    for q in (1, -1):
        m.spike(V(0, 0, .40), V(q * .48, .06, .62), .13, W, "N#5a8a3a", bend=V(0, 0, -.05), thick=.15, n=7)
    return [("Flower", m)]


def root():
    m = Thing(); m.tube([V(0, 0, -.3), V(.05, -.10, .6), V(-.08, .10, 1.2), V(.05, .55, 1.75)], lambda t: .20 * (1 - t) ** .75 + .012, BARK, n=12)
    for i in range(7):
        t = .15 + i * .11; a = i * 2.2; b = V(.03 * math.sin(i), -.03 + .30 * t * t, -.3 + 1.9 * t); m.spike(b, b + V(math.cos(a) * .34, math.sin(a) * .24, .16), .055, W, WOOD, bend=V(0, 0, -.04), thick=1, n=6)
    return [("Root", m)]


ALL = dict(palm=palm, club=club, axe=axe, trident=trident, anchor=anchor, nail=nail, arrow=arrow, cleaver=cleaver, shears=shears, mill=mill, wheel=wheel, lamp=lamp, coin=coin, top=top, tower=tower, coffin=coffin, link=link, kettle=kettle, stamp=stamp, rocket=rocket, pillar=pillar, boat=boat,
           tiger=tiger, bull=bull, shark=shark, boar=boar, stag=stag, rooster=rooster, whale=whale, claw=claw, talon=talon, shell=shell, bee=bee, bat=bat, ray=ray, beetle=beetle, jelly=jelly, cedar=cedar, shroom=shroom, coral=coral, crystal=crystal, flower=flower, root=root)

if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]; out = os.path.abspath(args[0]); os.makedirs(out, exist_ok=True); clear(); total = 0
    for name in args[1:] or ALL:
        parts = [bake(m, n, skinned=False, rays=14, reach=.45) for n, m in ALL[name]()]
        total += write(os.path.join(out, "a_" + name + ".bin"), parts); print("PART", name, sum(len(p["idx"]) // 3 for p in parts), "triangles", flush=True)
    print("ALL", total // 1024, "KB")
