"""Draws the woven patterns and the embroidery that the outfits wear. No Blender needed: python art/motifs.py web/static/parts
Two pictures come out, each a column of square tiles. Red: gold thread. Green: the second thread. Blue: how high the thread stands."""
import math
import os
import random
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

TAU, PI = math.tau, math.pi


def curve(pts, n=16, closed=False):
    """Catmull-Rom through the points."""
    p = [np.array(q, float) for q in pts]; out = []; m = len(p)
    for i in range(m if closed else m - 1):
        a, b, c, d = (p[(i + k) % m] if closed else p[min(m - 1, max(0, i + k))] for k in (-1, 0, 1, 2))
        for j in range(n):
            t = j / n; out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    if not closed:
        out.append(p[-1])
    return [tuple(q) for q in out]


def spiral(cx, cy, r0, r1, a0, turns, n=60):
    return [(cx + math.cos(a0 + turns * TAU * t) * (r0 + (r1 - r0) * t), cy + math.sin(a0 + turns * TAU * t) * (r0 + (r1 - r0) * t)) for t in [i / n for i in range(n + 1)]]


class Sheet:
    """A square tile, units 0..1, y down. wrap: 'x' or 'xy' repeats what leaves on one side on the other."""

    def __init__(self, px, wrap="", ss=3):
        self.px, self.s, self.wrap = px, px * ss, wrap
        self.L = {k: Image.new("L", (self.s, self.s), 0) for k in "RG"}; self.D = {k: ImageDraw.Draw(v) for k, v in self.L.items()}

    def _each(self):
        r = (-1, 0, 1)
        return [(x, y) for x in (r if "x" in self.wrap else (0,)) for y in (r if "y" in self.wrap else (0,))]

    def poly(self, pts, ch="R", v=255, only=False):
        """Fills a shape on one thread and clears it on the other."""
        for ox, oy in self._each():
            q = [((x + ox) * self.s, (y + oy) * self.s) for x, y in pts]
            if max(a for a, _ in q) < 0 or min(a for a, _ in q) > self.s:
                continue
            for k in "RG":
                if k in ch:
                    self.D[k].polygon(q, fill=v)
                elif not only:
                    self.D[k].polygon(q, fill=0)

    def cut(self, pts, w):
        """A line of bare cloth between two pieces."""
        self.ribbon(pts, w, "")

    def ribbon(self, pts, w, ch="R", v=255):
        """A stroke along points. w: a width, or a function of 0..1."""
        w = w if callable(w) else (lambda t, k=w: k); P = [np.array(p, float) for p in pts]; n = len(P); L, R = [], []
        for i, p in enumerate(P):
            d = P[min(n - 1, i + 1)] - P[max(0, i - 1)]; l = np.linalg.norm(d) or 1; o = np.array([-d[1], d[0]]) / l * w(i / (n - 1)) / 2
            L.append(tuple(p + o)); R.append(tuple(p - o))
        for i in range(n - 1):  # piece by piece, so tight bends stay full
            self.poly([L[i], L[i + 1], R[i + 1], R[i]], ch, v)
        for i in range(1, n - 1):
            self.disc(*P[i], w(i / (n - 1)) / 2, ch, v)

    def disc(self, x, y, r, ch="R", v=255):
        if r <= 0:
            return
        for ox, oy in self._each():
            b = [(x + ox - r) * self.s, (y + oy - r) * self.s, (x + ox + r) * self.s, (y + oy + r) * self.s]
            if b[2] < 0 or b[0] > self.s:
                continue
            for k in "RG":
                self.D[k].ellipse(b, fill=v if k in ch else 0)

    def ring(self, x, y, r, w, ch="R"):
        self.ribbon([(x + math.cos(a) * r, y + math.sin(a) * r) for a in [TAU * i / 90 for i in range(92)]], w, ch)

    def done(self, pillow=.006, stitch=0.0):
        """Shrinks the drawing and works out how the thread stands up from the cloth."""
        r, g = (self.L[k].resize((self.px, self.px), Image.LANCZOS) for k in "RG")
        m = ImageChops.lighter(r, g); pad = Image.new("L", (self.px * 3, self.px * 3)); [pad.paste(m, (self.px * i, self.px * j)) for i in range(3) for j in range(3)]
        h = np.asarray(pad.filter(ImageFilter.GaussianBlur(pillow * self.px)).crop((self.px, self.px, self.px * 2, self.px * 2)), float) / 255
        h = np.clip((h - .35) / .65, 0, 1) ** .6 * (np.asarray(m, float) / 255)
        if stitch:  # satin stitch: fine slanting threads
            y, x = np.mgrid[0:self.px, 0:self.px]; h = h * (1 - stitch + stitch * (.5 + .5 * np.sin((x * .8 + y) * TAU / 5.0)))
        return Image.merge("RGB", (r, g, Image.fromarray((h * 255).astype("uint8"))))


# ---------- woven patterns: tile in both directions ----------
def seigaiha():  # waves of the blue sea
    s = Sheet(512, "x"); n = 4; r = .5 / n
    for row in range(-3, n * 4 + 3):
        for i in range(-1, n + 1):
            x, y = (i + .5 * (row % 2)) * 2 * r, row * r / 2 + r
            s.disc(x, y, r, "")
            for k in (.95, .74, .53, .32):
                s.ring(x, y, r * k, r * .085)
    return s.done(.004)


def lines(n, m, segs, w):
    s = Sheet(512, "xy")
    for i in range(n):
        for j in range(m):
            for a, b in segs:
                s.ribbon([((i + a[0]) / n, (j + a[1]) / m), ((i + b[0]) / n, (j + b[1]) / m)], w)
                for p in (a, b):
                    s.disc((i + p[0]) / n, (j + p[1]) / m, w / 2)
    return s.done(.003)


def asanoha():  # hemp leaf
    segs = []
    for cx, cy in ((0, 0), (.5, .5)):  # hexagon centres in a cell of 1 by 1.732
        c = np.array([cx, cy * 1.732]); H = [c + np.array([math.sin(k * PI / 3), math.cos(k * PI / 3)]) / 1.732 * 1.0 for k in range(6)]
        for k in range(6):
            a, b = H[k], H[(k + 1) % 6]; g = (a + b + c) / 3
            segs += [(c, a), (c, g), (a, g), (b, g), (a, b)]
    return lines(7, 4, [((a[0], a[1] / 1.732), (b[0], b[1] / 1.732)) for a, b in segs], .0065)


def shippo():  # seven treasures
    s = Sheet(512, "xy"); n = 4; r = .5 / n
    for i in range(2 * n):
        for j in range(2 * n):
            if (i + j) % 2 == 0:
                s.ring(i * r, j * r, r, r * .10)
    for i in range(2 * n):
        for j in range(2 * n):
            if (i + j) % 2 == 1:
                s.poly([(i * r + math.cos(a) * r * .16, j * r + math.sin(a) * r * .16) for a in (0, PI / 2, PI, -PI / 2)], "G")
    return s.done(.004)


def kikko():  # tortoise shell, a flower in every cell
    s = Sheet(512, "xy"); n, m = 5, 3; h = 1 / m
    for i in range(n):
        for j in range(m):
            for ox, oy in ((0, 0), (.5, .5)):
                cx, cy = (i + ox) / n, (j + oy) / m
                X = lambda k, q: (cx + math.sin(q * PI / 3) / 1.732 / n * k, cy + math.cos(q * PI / 3) / 1.732 / n * k * (h * n / 1.732))
                s.ribbon([X(.96, q) for q in range(7)], .0075); s.ribbon([X(.70, q) for q in range(7)], .004)
                for q in range(6):
                    p = X(.32, q + .5); s.disc(p[0], p[1], .0135, "G")
                s.disc(cx, cy, .008, "R")
    return s.done(.004)


def karakusa():  # winding vines
    s = Sheet(512, "xy"); w = lambda k: (lambda t: k * (1 - .55 * t))
    for row in range(3):
        y0 = (row + .5) / 3; sx = row / 12
        s.ribbon([(sx + t, y0 + .085 * math.sin(t * TAU * 2)) for t in [i / 80 for i in range(81)]], .014)
        for k in range(4):
            q = 1 if k % 2 else -1; x = sx + (k + .5) * .25; y = y0 - .085 * q * -1
            s.ribbon(spiral(x + .01, y - q * .092, .092, .014, q * PI / 2, q * 1.6, 70), w(.014)); s.disc(x + .01, y - q * .092, .019)
            for a in (.5, 1.25, 2.0):
                b = q * (PI / 2) + a * 1.1; c = np.array([x + .01, y - q * .092]); o = np.array([math.cos(b), math.sin(b)]); p = c + o * .10; t = np.array([-o[1], o[0]])
                s.poly(curve([p, p + o * .022 + t * .017, p + o * .056, p + o * .022 - t * .017], 6, True), "G")
    return s.done(.004)


def kumo():  # drifting clouds
    s = Sheet(512, "xy"); rnd = random.Random(3)
    for cx, cy, k, q in ((.25, .22, 1, 1), (.75, .47, 1.1, -1), (.24, .74, .95, -1), (.74, .97, 1, 1)):
        r = .072 * k
        for dx, dy, z, t in ((-.95, .1, .75, 1), (.0, -.42, 1.05, 1), (1.0, .05, .8, -1)):
            x, y = cx + dx * r * 1.3 * q, cy + dy * r; s.ribbon(spiral(x, y, r * z, r * .14, PI * .5 * t + PI / 2, 1.35 * t * q, 60), lambda t_, k=k: .013 * k * (1 - .4 * t_))
        s.ribbon(curve([(cx - q * r * 2.6, cy + r * .95), (cx - q * r, cy + r * .78), (cx + q * r, cy + r * .98), (cx + q * r * 3.6, cy + r * .70)]), lambda t_: .018 * math.sin(PI * min(1, t_ * .9 + .1)) ** .6)
        s.ribbon(curve([(cx - q * r * 1.4, cy + r * 1.30), (cx + q * r * .6, cy + r * 1.22), (cx + q * r * 2.4, cy + r * 1.30)]), lambda t_: .011 * math.sin(PI * min(1, t_ * .9 + .1)) ** .6, "G")
    return s.done(.004)


def lacing():  # silk cords that hold an armour together
    s = Sheet(512, "xy"); n, m = 10, 10
    for i in range(n):
        for j in range(m):
            x, y, a, b = (i + .5) / n, (j + .5) / m, .42 / n, .5 / m
            for q in (1, -1):
                s.poly([(x, y + b * .95), (x + q * a, y + b * .15), (x + q * a, y - b * .75), (x, y + b * .05)], "R" if j % 5 else "G")
    return s.done(.006)


def plume():  # small overlapping feathers
    s = Sheet(512, "x"); n = 5; w = 1 / n
    for row in range(-4, n * 2 + 2):
        for i in range(n):
            x, y = (i + .5 * (row % 2)) * w, row * w / 2; tip = [(x - w * .46, y), (x - w * .40, y + w * .55), (x, y + w * 1.02), (x + w * .40, y + w * .55), (x + w * .46, y)]
            s.poly(curve(tip, 8), ""); s.ribbon(curve(tip, 8), w * .055); s.ribbon([(x, y + w * .1), (x, y + w * .92)], w * .045)
            for k in range(4):
                for q in (1, -1):
                    s.ribbon([(x, y + w * (.42 + k * .13)), (x + q * w * (.30 - k * .05), y + w * (.28 + k * .13))], w * .022, "G")
    return s.done(.004)


def net():  # a ninja's mesh shirt
    return lines(12, 12, [((0, 0), (1, 1)), ((1, 0), (0, 1))], .020)


# ---------- embroidery: bands repeat sideways (one tile is twice as wide as high), emblems stand alone ----------
class Band(Sheet):
    def __init__(self):
        super().__init__(1024, "x", 2)

    def _q(self, p):  # drawn in units where the band is 2 wide and 1 high
        return [(x / 2, y) for x, y in p]

    def poly(self, pts, ch="R", v=255, only=False):
        super().poly(self._q(pts), ch, v, only)

    def disc(self, x, y, r, ch="R", v=255):
        if r > 0:
            super().poly(self._q([(x + math.cos(a) * r, y + math.sin(a) * r) for a in [TAU * i / 24 for i in range(24)]]), ch, v)


def b_waves():
    s = Band()
    for k, (x0, y0, z, ch) in enumerate(((.55, .55, .72, "G"), (1.55, .50, .78, "G"), (.10, .72, 1.0, "R"), (1.05, .74, 1.05, "R"))):
        X = lambda x, y: (x0 + x * z, y0 + y * z)
        s.poly(curve([X(-.75, .55), X(-.45, .10), X(-.10, -.32), X(.28, -.42), X(.52, -.20), X(.46, .04), X(.30, .0), X(.34, -.14), X(.20, -.20), X(.08, -.02), X(.16, .28), X(.55, .55)], 14) , ch)
        for i in range(5):  # the swell, line by line
            f = i / 5; s.cut(curve([X(-.62 + f * .20, .62), X(-.36 + f * .15, .16 + f * .06), X(-.08 + f * .06, -.18 + f * .10), X(.13 - f * .02, -.27 + f * .10)], 14), lambda t: .014 * z * (1 - .5 * t))
        for a in range(6):  # foam claws
            q = -1.2 + a * .52; c = X(.46, -.18); p = (c[0] + math.cos(q) * .10 * z, c[1] + math.sin(q) * .13 * z); s.disc(*p, .050 * z, "R" if ch == "G" else "G")
        for i in range(7):
            a = i * 1.7; s.disc(*X(.50 + .20 * math.cos(a) + .05 * i % .1, -.42 + .13 * math.sin(a * 1.3)), .014 + .008 * (i % 3), "R")
    s.poly([(0, .94), (2, .94), (2, 1.0), (0, 1.0)], "R")
    return s.done(.005, .30)


def b_flames():
    s = Band(); rnd = random.Random(5)
    def tongue(x, h, w, q, ch, z=0):
        P = curve([(x - w, 1.02), (x - w * .95, 1 - h * .30), (x - w * .15 * q, 1 - h * .58), (x + q * w * .15, 1 - h * .80), (x + q * w * .75, 1 - h), (x + q * w * .62, 1 - h * .74), (x + w * .72, 1 - h * .48), (x + w * 1.02, 1 - h * .22), (x + w, 1.02)], 14); s.poly(P, ch)
    for i in range(6):
        tongue(i / 3 + .16, .62 + .20 * (i % 2), .17, 1 if i % 3 else -1, "G")
    for i in range(6):
        tongue(i / 3, .74 + .20 * ((i + 1) % 3) / 2, .150, -1 if i % 2 else 1, "R"); tongue(i / 3 + .006, .44 + .10 * (i % 2), .092, -1 if i % 2 else 1, ""); tongue(i / 3 + .008, .30 + .06 * (i % 2), .056, 1 if i % 2 else -1, "R")
    for i in range(12):
        x = rnd.uniform(0, 2); y = rnd.uniform(.04, .30); s.poly(curve([(x, y - .035), (x + .014, y), (x, y + .02), (x - .014, y)], 5, True), "R" if i % 3 else "G")
    return s.done(.005, .30)


def b_clouds():
    s = Band()
    for x, y, z, q, ch in ((.35, .30, .75, 1, "G"), (1.30, .26, .8, -1, "G"), (.85, .56, 1.05, -1, "R"), (1.82, .60, 1.0, 1, "R"), (.20, .80, .9, 1, "R"), (1.25, .86, .9, -1, "G")):
        r = .125 * z
        for dx, dy, k in ((-1.5, .15, .8), (-.55, -.35, 1.05), (.6, -.12, 1.15), (1.6, .22, .78)):
            s.disc(x + dx * r * q, y + dy * r, r * k, ch)
        s.poly(curve([(x - q * r * 3.4, y + r * .72), (x - q * r * 1.2, y - r * .1), (x + q * r * 1.2, y - r * .1), (x + q * r * 4.2, y + r * .66), (x + q * r * 1.5, y + r * 1.05), (x - q * r * 1.4, y + r * 1.0)], 10, True), ch)
        for dx, dy, k, t in ((-1.5, .15, .8, 1), (-.55, -.35, 1.05, 1), (.6, -.12, 1.15, -1), (1.6, .22, .78, -1)):
            s.cut(spiral(x + dx * r * q, y + dy * r, r * k * .74, r * .12, PI * .8, 1.15 * t * q, 50), lambda u: .020 * z * (1 - .45 * u))
    return s.done(.005, .30)


def bird(s, x, y, z, a, flap, ch, two=None):
    """A crow in flight, seen from the side: wings, fingers of the wing, fan tail, beak."""
    c, q = math.cos(a), math.sin(a); X = lambda u, v: (x + (u * c - v * q) * z, y + (u * q + v * c) * z)
    for side, k in ((1, 1), (-1, .82)):
        root, up = (.10, -.02), -flap * k
        W = [X(.20, .0), X(.10 + .18 * side * .3, up * .55), X(-.05 + .25 * side, up * 1.0)]
        fingers = []
        for i in range(6):
            f = i / 5; tip = (-.05 + .25 * side - (.10 + .34 * f), up * (1.12 - .72 * f)); base = (-.02 + .20 * side - .12 * f, up * (.80 - .62 * f)); fingers += [X(*tip), X(base[0] - .10 * f - .05, base[1] * .9)]
        s.poly(W + fingers[:-1] + [X(-.16, .04)], two if two and side < 0 else ch)
    s.poly(curve([X(.58, -.03), X(.44, -.09), X(.32, -.085), X(.10, -.07), X(-.20, -.02), X(-.32, .02), X(-.20, .055), X(.10, .085), X(.32, .05), X(.44, .015)], 8, True), ch)
    for i in range(4):
        v = (i - 1.5) * .06; s.poly([X(-.24, .015), X(-.60 + abs(v) * .5, v * 1.7 + .015 - .018), X(-.62 + abs(v) * .5, v * 1.7 + .035), X(-.24, .045)], ch)
    s.cut([X(.40, -.045), X(.415, -.045)], .018 * z)


def b_flock():
    s = Band(); rnd = random.Random(12)
    for i, (x, y, z, a, f) in enumerate(((.24, .66, .46, -.25, .62), (.92, .72, .52, -.10, .70), (1.62, .60, .48, -.35, .60), (.58, .33, .30, -.45, .60), (1.28, .28, .32, -.30, .66), (1.92, .22, .22, -.5, .55), (.10, .20, .20, -.55, .6), (.80, .10, .16, -.6, .6))):
        bird(s, x, y, z, a, f * (1 if i % 3 else -.55), "R" if i % 4 else "G")
    for i in range(9):  # falling feathers
        x, y, a = rnd.uniform(0, 2), rnd.uniform(.45, .95), rnd.uniform(-1, 1); d = np.array([math.cos(a), math.sin(a)]) * .06; o = np.array([-d[1], d[0]]) * .28; p = np.array([x, y]); s.poly(curve([p - d, p + o, p + d, p - o], 6, True), "G"); s.cut([p - d * .9, p + d * .8], .006)
    return s.done(.005, .22)


def b_ridges():  # mountains in mist, a moon and pines
    s = Band(); rnd = random.Random(9); s.disc(1.45, .24, .17, "R"); s.disc(1.51, .21, .15, "")
    for k, (base, amp, ch, f) in enumerate(((.46, .20, "G", 2), (.64, .17, "R", 3), (.80, .13, "G", 4))):
        P = [(x, base + amp * (.5 * math.sin(x * PI * f + k * 1.9) + .28 * math.sin(x * PI * (f * 2 + 1) + k) + .16 * math.sin(x * PI * (f * 5) + k * 3))) for x in [i / 100 * 2 for i in range(101)]]
        s.poly(P + [(2, 1.05), (0, 1.05)], ""); s.ribbon(P, .034, ch)
        for i in range(0, 100, 2):
            x, y = P[i]; l = rnd.uniform(.03, .13); s.ribbon([(x, y), (x + rnd.uniform(-.03, .04), y + l)], lambda t: .011 * (1 - t), ch)
    for i in range(9):
        x = (i + rnd.uniform(.2, .8)) * 2 / 9; h = rnd.uniform(.20, .34); s.ribbon([(x, 1.02), (x, 1 - h)], .012, "R")
        for j in range(5):
            y = 1 - h * (.98 - j * .17); w = .022 + j * .017; s.poly([(x, y - .05), (x + w, y + .025), (x, y + .008), (x - w, y + .025)], "R")
    return s.done(.004, .22)


def b_petals():  # lotus petals, as on a temple bell
    s = Band(); n = 6
    for row, (y, h, w, ch) in enumerate(((.98, .80, .17, "G"), (.98, .66, .150, "R"))):
        for i in range(n):
            x = (i + .5 * row) * 2 / n; P = [(x - w, y), (x - w * 1.02, y - h * .42), (x - w * .45, y - h * .80), (x, y - h), (x + w * .45, y - h * .80), (x + w * 1.02, y - h * .42), (x + w, y)]
            s.poly(curve(P, 10), ""); s.poly([(x + (a - x) * .93, y + (b - y) * .965) for a, b in curve(P, 10)], ch)
            for k in (-.52, -.26, 0, .26, .52):
                s.cut(curve([(x + k * w * 1.2, y - .02), (x + k * w * 1.35, y - h * .40), (x + k * w * .5, y - h * .78)], 10), lambda t: .012 * (1 - .8 * t))
    for i in range(24):
        s.disc(i / 12, .045, .018, "R")
    return s.done(.005, .30)


def gate():  # the mark of the arena: the red gate before the two peaks, and the sun in it
    s = Sheet(1024, ss=2); s.ring(.5, .5, .455, .026); s.ring(.5, .5, .405, .008)
    s.poly([(.145, .640), (.300, .395), (.365, .480), (.415, .420), (.475, .505), (.475, .560), (.415, .490), (.365, .545), (.300, .465), (.200, .640)], "R"); s.poly([(1 - x, y) for x, y in ((.145, .640), (.300, .395), (.365, .480), (.415, .420), (.475, .505), (.475, .560), (.415, .490), (.365, .545), (.300, .465), (.200, .640))], "R")
    s.poly(curve([(.185, .250), (.340, .292), (.5, .300), (.660, .292), (.815, .250), (.800, .318), (.660, .348), (.5, .354), (.340, .348), (.200, .318)], 10, True), "R"); s.poly([(.250, .392), (.750, .392), (.750, .432), (.250, .432)], "R")
    for q in (1, -1):
        s.poly([(.5 + q * x, y) for x, y in ((.158, .350), (.200, .350), (.226, .800), (.170, .800))], "R")
    s.poly([(.480, .350), (.520, .350), (.520, .395), (.480, .395)], "R"); s.disc(.5, .610, .072, "R")
    for k in (-1, 0, 1):
        s.poly([(.5 + k * .095 - .040, .735 + .02 * abs(k)), (.5 + k * .095 + .040, .735 + .02 * abs(k)), (.5 + k * .095 + .030, .755 + .02 * abs(k)), (.5 + k * .095 - .030, .755 + .02 * abs(k))], "R")
    return s.done(.007, .28)


def a_crow():
    s = Sheet(1024, ss=2); s.disc(.5, .40, .33, "G"); X = lambda u, v: (.5 + u, .50 + v)
    for q in (1, -1):
        for row, (n, l0, l1, a0, a1, w) in enumerate(((11, .47, .30, -.62, 1.18, .046), (9, .33, .20, -.62, 1.02, .040), (7, .20, .13, -.60, .85, .036))):
            for i in range(n):  # long feathers first, shorter ones over them
                f = i / (n - 1); a = a0 + (a1 - a0) * f; l = l0 + (l1 - l0) * f; b = np.array([.05 + .13 * (1 - f) * (1 - row * .2), -.10 - .07 * (1 - f)]); d = np.array([math.cos(a), math.sin(a)]); o = np.array([-d[1], d[0]])
                P = [b + d * l * t + o * w * k for t, k in ((0, -.35), (.35, -.5), (.80, -.45), (1.0, .10), (.86, .45), (.4, .5), (0, .35))]; P = curve([(q * p[0], p[1]) for p in P], 8, True); P = [X(*p) for p in P]
                s.poly([(.5 + (x - .5) * 1.0, y) for x, y in P], ""); c = np.mean(P, 0); s.poly([tuple(c + (np.array(p) - c) * .93) for p in P], "R" if row != 1 else "R")
                s.cut([X(q * (b + d * l * .06)[0], (b + d * l * .06)[1]), X(q * (b + d * l * .92)[0], (b + d * l * .92)[1])], .0045)
    for i in range(7):
        v = (i - 3) * .17; d = np.array([math.sin(v), math.cos(v)]); o = np.array([d[1], -d[0]]); b = np.array([0, .14]); P = [tuple(np.array(X(0, 0)) + b + d * .30 * t * (1 - abs(v) * .25) + o * .024 * k) for t, k in ((0, -.5), (.8, -1), (1, 0), (.8, 1), (0, .5))]; s.poly(P, ""); c = np.mean(P, 0); s.poly([tuple(c + (np.array(p) - c) * .93) for p in P], "R")
    s.poly(curve([X(0, -.30), X(.060, -.26), X(.066, -.19), X(.085, -.06), X(.062, .10), X(0, .20), X(-.062, .10), X(-.085, -.06), X(-.066, -.19), X(-.060, -.26)], 10, True), ""); s.poly(curve([X(0, -.288), X(.052, -.255), X(.058, -.19), X(.076, -.06), X(.054, .095), X(0, .19), X(-.054, .095), X(-.076, -.06), X(-.058, -.19), X(-.052, -.255)], 10, True), "R")
    s.poly([X(-.018, -.27), X(-.125, -.245), X(-.02, -.225)], "G"); s.disc(*X(-.018, -.245), .010, "")
    for j in range(5):
        for i in range(4):
            x, y = (i - 1.5) * .034 + .017 * (j % 2), -.13 + j * .055; s.cut(curve([X(x - .016, y), X(x, y + .024), X(x + .016, y)], 6), .005)
    return s.done(.005, .24)


def a_dragon():
    """A long dragon wound into a ring, with scales, a mane of flames, four claws and a pearl."""
    s = Sheet(1024, ss=2); n = 260; C = []
    for i in range(n + 1):  # tail outside, head in the middle
        t = i / n; a = -2.2 + t * TAU * 1.62; r = .415 - .30 * t ** 1.25 + .030 * math.sin(t * 21); C.append(np.array([.5 + math.cos(a) * r, .5 + math.sin(a) * r]))
    W = lambda t: .012 + .084 * math.sin(PI * min(1, .06 + t * .80)) ** .9
    T = [(C[min(n, i + 2)] - C[max(0, i - 2)]) for i in range(n + 1)]; T = [d / np.linalg.norm(d) for d in T]; O = [np.array([d[1], -d[0]]) for d in T]  # O points away from the middle
    for i in range(6, n - 10, 7):  # flames of the mane along the back
        t = i / n; b = C[i] + O[i] * W(t) * .42; l = .030 + .030 * math.sin(PI * t); s.poly(curve([b - T[i] * .016, b + O[i] * l * .7 - T[i] * .026, b + O[i] * l * 1.15 - T[i] * .055, b + O[i] * l * .55 - T[i] * .004, b + T[i] * .014], 6), "G")
    for f, q in ((.30, 1), (.36, -1), (.66, 1), (.72, -1)):  # legs
        i = int(f * n); b = C[i] - O[i] * W(f) * .3 * (1 if q > 0 else -1); d = -O[i] * q; k = T[i]; e = b + d * .075 + k * .030; h = e + d * .030 + k * .055 * q
        s.ribbon(curve([b, e, h]), lambda t: .036 * (1 - .45 * t), ""); s.ribbon(curve([b, e, h]), lambda t: .028 * (1 - .45 * t), "R")
        for j in range(4):
            a = math.atan2(*(h - e)[::-1]) + (j - 1.5) * .55; s.ribbon(curve([h, h + np.array([math.cos(a), math.sin(a)]) * .022, h + np.array([math.cos(a + .35), math.sin(a + .35)]) * .044]), lambda t: .012 * (1 - t * .9), "R")
    s.ribbon(C, lambda t: W(t) + .012, ""); s.ribbon(C, W, "R")
    s.ribbon([c - o * W(i / n) * .33 for i, (c, o) in enumerate(zip(C, O))], lambda t: W(t) * .30, "G")
    for i in range(4, n - 4, 3):  # belly plates
        w = W(i / n); s.cut([C[i] - O[i] * w * .18, C[i] - O[i] * w * .50], .0035)
    s.cut([c - o * W(i / n) * .17 for i, (c, o) in enumerate(zip(C, O))], .004)
    for i in range(5, n - 6, 5):  # scales
        w = W(i / n)
        for j in range(3):
            u = -.02 + j * .17 + .085 * ((i // 5) % 2); c = C[i] + O[i] * w * u
            if u < .46:
                s.cut(curve([c - O[i] * w * .085 - T[i] * .006, c + T[i] * w * .11, c + O[i] * w * .085 - T[i] * .006], 6), .0042)
    h, d = C[-1], T[-1]; o = np.array([-d[1], d[0]]); H = lambda u, v, k=.155: h + (d * u + o * v) * k; flip = 1 if o[1] > 0 else -1; HH = lambda u, v: H(u, v * flip)
    for i in range(7):  # beard and mane
        v = -.55 + i * .18; s.poly(curve([HH(-.05, v * .5), HH(-.35, v * 1.1), HH(-.75 - .1 * (i % 2), v * 1.55 + .1), HH(-.40, v * 1.1 + .16), HH(0, v * .5 + .12)], 8), "G")
    for v0 in (-.18, -.34):  # antlers
        s.ribbon(curve([HH(.10, v0), HH(-.25, v0 - .32), HH(-.55, v0 - .36), HH(-.80, v0 - .60)]), lambda t: .017 * (1 - .75 * t), "R"); s.ribbon(curve([HH(-.36, v0 - .34), HH(-.46, v0 - .60)]), lambda t: .010 * (1 - .8 * t), "R")
    s.poly(curve([HH(-.10, -.24), HH(.25, -.34), HH(.50, -.20), HH(.82, -.24), HH(1.02, -.12), HH(.98, .04), HH(.62, .06), HH(.40, .12), HH(.30, .22), HH(-.05, .30)], 10, True), ""); s.poly(curve([HH(-.06, -.20), HH(.25, -.30), HH(.50, -.165), HH(.82, -.205), HH(.98, -.10), HH(.94, .015), HH(.62, .03), HH(.38, .09), HH(.27, .19), HH(-.02, .26)], 10, True), "R")
    s.poly(curve([HH(.20, .22), HH(.45, .16), HH(.80, .20), HH(.90, .32), HH(.62, .38), HH(.30, .42), HH(.05, .36)], 10, True), "R"); s.poly([HH(.45, .10), HH(.90, .06), HH(.88, .20), HH(.50, .16)], "")
    for u in (.55, .66, .77, .88):
        s.poly([HH(u - .035, .03), HH(u, .13), HH(u + .035, .03)], "R")
    s.disc(*HH(.36, -.12), .017, ""); s.disc(*HH(.37, -.12), .010, "G"); s.cut(curve([HH(.22, -.20), HH(.36, -.225), HH(.50, -.13)], 8), .006); s.disc(*HH(.90, -.10), .007, "")
    for v in (1, -1):  # whiskers
        s.ribbon(curve([HH(.90, -.02), HH(1.15, .18 * v - .05), HH(.95, .50 * v), HH(1.25, .72 * v)]), lambda t: .008 * (1 - .8 * t), "R")
    p = HH(1.55, .0); s.disc(*p, .036, "G"); s.ring(*p, .044, .006); return s.done(.004, .22)


def a_lotus():
    s = Sheet(1024, ss=2)
    for ring, (n, r0, r1, w, ch, off) in enumerate(((12, .16, .47, .078, "G", .5), (12, .14, .40, .070, "R", 0), (8, .06, .25, .066, "G", .5), (8, .04, .19, .052, "R", 0))):
        for i in range(n):
            a = (i + off) * TAU / n; d = np.array([math.cos(a), math.sin(a)]); o = np.array([-d[1], d[0]]); c = np.array([.5, .5]); P = [c + d * r0, c + d * (r0 * .5 + r1 * .5) + o * w, c + d * (r1 * .86) + o * w * .45, c + d * r1, c + d * (r1 * .86) - o * w * .45, c + d * (r0 * .5 + r1 * .5) - o * w]
            Q = curve(P, 8, True); s.poly(Q, ""); m = np.mean(Q, 0); s.poly([tuple(m + (np.array(p) - m) * .92) for p in Q], ch)
            for k in (-.4, 0, .4):
                s.cut(curve([c + d * (r0 + .03) + o * w * k * .5, c + d * (r0 * .45 + r1 * .55) + o * w * k, c + d * r1 * .93 + o * w * k * .15], 6), lambda t: .0055 * (1 - .7 * t))
    s.disc(.5, .5, .062, "R"); [s.disc(.5 + math.cos(i * TAU / 6) * .034, .5 + math.sin(i * TAU / 6) * .034, .009, "") for i in range(6)]; s.disc(.5, .5, .010, "")
    return s.done(.005, .26)


def a_cranes():
    """Two cranes under a sun, wings up."""
    s = Sheet(1024, ss=2); s.disc(.60, .34, .20, "G")
    def crane(x, y, z, q):
        X = lambda u, v: (x + u * z * q, y + v * z)
        for k, side in ((.80, -1), (1.0, 1)):
            for i in range(9):
                f = i / 8; a = -2.35 + f * 1.25 if side > 0 else -1.05 - f * .55; l = (.60 - .30 * f) * k; b = (.02 - .10 * f, -.03); t = (b[0] + math.cos(a) * l, b[1] + math.sin(a) * l); d = np.array([math.cos(a), math.sin(a)]); o = np.array([-d[1], d[0]]) * .032; P = curve([X(*b), X(*(np.array(b) + d * l * .6 + o)), X(*t), X(*(np.array(b) + d * l * .6 - o))], 7, True); s.poly(P, ""); m = np.mean(P, 0); s.poly([tuple(m + (np.array(p) - m) * .92) for p in P], "R" if f < .72 or side < 0 else "G")
        s.poly(curve([X(.16, -.03), X(.05, -.085), X(-.16, -.05), X(-.34, .03), X(-.16, .055), X(.05, .05)], 8, True), "R")
        s.ribbon(curve([X(.12, -.02), X(.27, -.055), X(.36, -.14), X(.47, -.17)]), lambda t: (.050 - .028 * t) * z, "R"); s.disc(*X(.475, -.172), .020 * z, "R"); s.disc(*X(.474, -.186), .010 * z, "G"); s.poly([X(.485, -.185), X(.60, -.165), X(.485, -.158)], "R")
        for v in (0, .022):
            s.ribbon([X(-.22, .02 + v), X(-.62, .10 + v)], .010 * z, "R")
        for i in range(4):
            s.poly(curve([X(-.22, .01), X(-.36, .02 + i * .022), X(-.42 + i * .02, .06 + i * .03), X(-.28, .04)], 6, True), "G")
    crane(.46, .52, .74, 1); crane(.62, .84, .42, -1)
    return s.done(.004, .22)


def b_maple():  # maple leaves on the wind over running water
    s = Band(); rnd = random.Random(21)
    for j in range(3):
        y = .84 + j * .07; s.ribbon([(x, y + .022 * math.sin(x * PI * 3 + j * 1.3)) for x in [i / 60 * 2 for i in range(61)]], .012, "G")
    def leaf(x, y, z, a, ch):
        P = []
        for i in range(7):  # seven fingers with deep cuts between them
            q = a + (i - 3) * .62; l = z * (1.0, .90, .74)[min(2, abs(i - 3))] * (1 if abs(i - 3) < 3 else .70); P += [(x + math.cos(q - .25) * l * .60, y + math.sin(q - .25) * l * .60), (x + math.cos(q) * l, y + math.sin(q) * l), (x + math.cos(q + .25) * l * .60, y + math.sin(q + .25) * l * .60), (x + math.cos(q + .31) * z * .40, y + math.sin(q + .31) * z * .40)]
        s.poly(P, ch)
        for i in range(1, 6):
            q = a + (i - 3) * .62; s.cut([(x, y), (x + math.cos(q) * z * .66, y + math.sin(q) * z * .66)], lambda t: .012 * (1 - .7 * t) * z * 6)
        s.ribbon(curve([(x, y), (x - math.cos(a) * z * .45, y - math.sin(a) * z * .5), (x - math.cos(a + .3) * z * .85, y - math.sin(a + .3) * z * .85)], 8), .014, ch)
    for x, y, z, a, ch in ((.22, .55, .21, -1.9, "R"), (.62, .70, .15, -.7, "G"), (.86, .34, .18, -2.4, "R"), (1.22, .62, .20, -1.2, "R"), (1.52, .30, .14, -.4, "G"), (1.76, .62, .19, -2.1, "R"), (.50, .22, .11, -1.0, "G"), (1.98, .24, .12, -1.6, "R"), (1.14, .16, .09, -2.8, "G")):
        leaf(x, y, z, a, ch)
    return s.done(.004, .28)


def b_bamboo():
    s = Band(); rnd = random.Random(4)
    for i in range(7):
        x = (i + rnd.uniform(.25, .75)) * 2 / 7; w = rnd.uniform(.040, .064); ch = "R" if i % 3 else "G"; y, lean = 1.04, rnd.uniform(-.05, .05); top = rnd.uniform(-.1, .12)
        while y > top:
            h = rnd.uniform(.16, .22); at = lambda v: x + lean * (1 - v); s.poly(curve([(at(y) - w / 2, y), (at(y - h / 2) - w * .43, y - h / 2), (at(y - h) - w / 2, y - h + .012), (at(y - h) + w / 2, y - h + .012), (at(y - h / 2) + w * .43, y - h / 2), (at(y) + w / 2, y)], 6, True), ch); y -= h
            if rnd.random() < .7:
                q = rnd.choice((-1, 1)); bx, by = at(y) + q * w * .5, y + .01
                for k in range(3):
                    a = q * (.35 + k * .42); d = np.array([math.sin(a) * 1.0 if q > 0 else math.sin(a), .35 + .5 * abs(math.cos(a))]); l = rnd.uniform(.13, .19); d = d / np.linalg.norm(d); o = np.array([-d[1], d[0]]) * .017; b = np.array([bx, by]); s.poly(curve([tuple(b), tuple(b + d * l * .35 + o), tuple(b + d * l), tuple(b + d * l * .35 - o)], 7, True), "G" if ch == "R" else "R")
    return s.done(.005, .28)


def b_bolts():
    s = Band(); rnd = random.Random(16)
    for i in range(5):
        x = i * .4 + .1; P = [(x, -.04)]; y = 0; q = 1
        while y < .92:
            y += rnd.uniform(.13, .20); P.append((x + q * rnd.uniform(.05, .10), y)); q = -q; P.append((x - q * .02, y - .045))
        s.ribbon(P, lambda t: .050 * (1 - t) + .010, "R" if i % 2 else "G")
        for k in (3, 5):
            a = P[k]; s.ribbon([a, (a[0] + .07 * (1 if k == 3 else -1), a[1] + .08), (a[0] + .05 * (1 if k == 3 else -1), a[1] + .10), (a[0] + .13 * (1 if k == 3 else -1), a[1] + .20)], lambda t: .020 * (1 - t) + .004, "R" if i % 2 else "G")
    for i in range(10):
        r = .075 + .02 * (i % 2); s.ribbon(spiral(i * .2 + .1, .97, r, .015, PI, .9 * (1 if i % 2 else -1), 30), .022, "R")
    return s.done(.004, .24)


def b_snow():
    s = Band(); rnd = random.Random(8)
    def flake(x, y, z, ch):
        for i in range(6):
            a = TAU * i / 6 + z; d = np.array([math.cos(a), math.sin(a)]); c = np.array([x, y]); s.ribbon([c, c + d * z], .016 * z * 7, ch)
            for t in (.45, .72):
                for q in (1, -1):
                    e = a + q * 1.0; s.ribbon([c + d * z * t, c + d * z * t + np.array([math.cos(e), math.sin(e)]) * z * (.36 - .2 * t)], .010 * z * 7, ch)
        s.disc(x, y, z * .13, ch)
    for x, y, z, ch in ((.20, .64, .17, "R"), (.60, .40, .12, "G"), (.98, .66, .16, "R"), (1.36, .34, .13, "G"), (1.70, .62, .17, "R"), (.94, .20, .09, "R"), (.34, .20, .09, "G"), (1.74, .20, .08, "G")):
        flake(x, y, z, ch)
    for i in range(26):
        s.disc(rnd.uniform(0, 2), rnd.uniform(.05, .85), rnd.uniform(.006, .014), "G" if i % 2 else "R")
    s.poly([(x, .92 + .025 * math.sin(x * PI * 2) + .012 * math.sin(x * PI * 5)) for x in [i / 50 * 2 for i in range(51)]] + [(2, 1.05), (0, 1.05)], "R"); return s.done(.004, .26)


def a_koi():  # two carp circling
    s = Sheet(1024, ss=2)
    for q, ch, o in ((1, "R", "G"), (-1, "G", "R")):
        X = lambda u, v: (.5 + q * u, .5 + q * v); L = [(.30 * math.cos(a), .30 * math.sin(a)) for a in [-1.55 + 2.5 * i / 30 for i in range(31)]]; W = lambda t: .014 + .150 * math.sin(PI * min(1, .16 + t * .80)) ** .8 * (1 - .35 * t)
        N = [np.array(p) / .30 for p in L]; out = [X(*(np.array(p) + n * W(i / 30) * .5)) for i, (p, n) in enumerate(zip(L, N))]; inn = [X(*(np.array(p) - n * W(i / 30) * .5)) for i, (p, n) in enumerate(zip(L, N))]
        e = np.array(L[-1]); d = np.array([-math.sin(.95), math.cos(.95)]); n = N[-1]
        for k in (1, -1):
            s.poly(curve([X(*(e - d * .04)), X(*(e + d * .08 + n * k * .06)), X(*(e + d * .20 + n * k * .11)), X(*(e + d * .15 + n * k * .02)), X(*(e + d * .03))], 8, True), o)
        for i, k, l in ((7, 1, .12), (7, -1, .10), (17, 1, .08), (17, -1, .07)):
            p = np.array(L[i]); t = np.array([-N[i][1], N[i][0]]); b = p + N[i] * k * W(i / 30) * .42; s.poly(curve([X(*(b - t * .03)), X(*(b + N[i] * k * l * .7 + t * .03)), X(*(b + N[i] * k * l + t * .10)), X(*(b + t * .05))], 8, True), o)
        s.poly(out + inn[::-1], ch)
        for i in range(6, 26, 2):  # scales
            for j in (-1, 0, 1):
                p = np.array(L[i + (j & 1)]) + N[i] * j * W(i / 30) * .27; t = np.array([-N[i][1], N[i][0]]); s.cut(curve([X(*(p - N[i] * .018)), X(*(p + t * .018)), X(*(p + N[i] * .018))], 6), .005)
        s.cut(curve([X(*(np.array(L[5]) + N[5] * .05)), X(*(np.array(L[4]))), X(*(np.array(L[5]) - N[5] * .05))], 8), .007); s.disc(*X(*(np.array(L[2]) + N[2] * .022)), .010, "")
        for k in (1, -1):
            p = np.array(L[0]); s.ribbon(curve([X(*(p + N[0] * k * .008)), X(*(p + N[0] * k * .05 - np.array([.05, 0]))), X(*(p + N[0] * k * .04 - np.array([.10, 0])))], 8), .007, ch)
    for a in range(3):
        s.ribbon([(.5 + math.cos(t) * (.44 + .02 * a), .5 + math.sin(t) * (.44 + .02 * a)) for t in [a * 2.1 + i * .05 for i in range(30)]], lambda t: .012 * math.sin(PI * t) + .002, "R")
    return s.done(.005, .24)


def a_phoenix():
    s = Sheet(1024, ss=2); X = lambda u, v: (.5 + u, .46 + v)
    for i in range(7):  # long tail feathers with an eye at the end
        k = i - 3; ch = "R" if i % 2 else "G"; P = curve([X(0, .10), X(k * .030, .22), X(k * .075, .33), X(k * .105 + .02 * (1 if k > 0 else -1 if k < 0 else 0), .44 - abs(k) * .028)], 12); s.ribbon(P, lambda t: .012 + .012 * t, ch); e = P[-1]; s.disc(e[0], e[1], .030, ch); s.disc(e[0], e[1], .019, ""); s.disc(e[0], e[1], .012, "R")
    for q in (1, -1):
        for row, (n, l0, l1, w) in enumerate(((10, .44, .20, .050), (8, .30, .15, .044), (6, .18, .10, .038))):
            for i in range(n):
                f = i / (n - 1); a = -1.05 + 1.65 * f; l = l0 + (l1 - l0) * f; b = np.array([.04 + .10 * (1 - f), -.06 - .05 * (1 - f)]); d = np.array([math.cos(a), math.sin(a)]); o = np.array([-d[1], d[0]])
                P = curve([b, b + d * l * .5 - o * w * .5, b + d * l * .9 - o * w * .5, b + d * l + o * w * .25, b + d * l * .8 + o * w * .5, b + d * l * .4 + o * w * .5], 7, True); P = [X(q * p[0], p[1]) for p in P]; c = np.mean(P, 0); s.poly(P, ""); s.poly([tuple(c + (np.array(p) - c) * .91) for p in P], "RGR"[row])
    s.poly(curve([X(0, -.26), X(.045, -.20), X(.070, -.06), X(.045, .09), X(0, .14), X(-.045, .09), X(-.070, -.06), X(-.045, -.20)], 10, True), "R"); s.disc(*X(0, -.27), .040, "R"); s.poly([X(.030, -.285), X(.098, -.262), X(.030, -.248)], "G"); s.disc(*X(.010, -.280), .008, "")
    for k in (-1, 0, 1):
        s.ribbon(curve([X(-.012 * k, -.30), X(-.03 - .03 * k, -.36), X(-.02 - .07 * k, -.41)], 8), lambda t: .006 + .012 * t, "G")
    for j in range(4):
        for i in range(3):
            x, y = (i - 1) * .036 + .018 * (j % 2), -.12 + j * .055; s.cut(curve([X(x - .016, y), X(x, y + .024), X(x + .016, y)], 6), .005)
    return s.done(.005, .24)


def a_moon():  # a crescent over drifting cloud and one branch
    s = Sheet(1024, ss=2); s.disc(.5, .46, .36, "R"); s.disc(.60, .40, .30, "")
    for x, y, r, q in ((.30, .70, .085, 1), (.46, .74, .100, 1), (.63, .71, .090, -1), (.77, .75, .062, -1)):
        s.disc(x, y, r, "G")
    s.poly([(.20, .74), (.86, .76), (.80, .83), (.26, .82)], "G")
    for x, y, r, q in ((.30, .70, .085, 1), (.46, .74, .100, 1), (.63, .71, .090, -1), (.77, .75, .062, -1)):
        s.cut(spiral(x, y, r * .74, r * .1, PI * .8, 1.2 * q, 40), lambda t: .013 * (1 - .4 * t))
    s.ribbon(curve([(.97, .16), (.82, .24), (.70, .23), (.56, .33)], 12), lambda t: .020 * (1 - .75 * t), "G")
    for x, y in ((.86, .19), (.79, .28), (.71, .19), (.66, .29), (.57, .31)):
        for i in range(5):
            a = TAU * i / 5 + x * 9; s.disc(x + math.cos(a) * .021, y + math.sin(a) * .021, .0155, "R")
        s.disc(x, y, .009, "G")
    return s.done(.006, .26)


def a_web():
    s = Sheet(1024, ss=2); c = np.array([.5, .47]); n = 12; A = [TAU * i / n + .13 for i in range(n)]; R = [.44 + .04 * math.sin(i * 2.4) for i in range(n)]
    for a, r in zip(A, R):
        s.ribbon([c, c + np.array([math.cos(a), math.sin(a)]) * r], .008, "R")
    for j in range(1, 8):
        for i in range(n):
            a, b = A[i], A[(i + 1) % n] + (TAU if i == n - 1 else 0); r0, r1 = R[i] * j / 7.6, R[(i + 1) % n] * j / 7.6; p, q = c + np.array([math.cos(a), math.sin(a)]) * r0, c + np.array([math.cos(b), math.sin(b)]) * r1; s.ribbon(curve([p, (p + q) / 2 * .88 + c * .12, q], 8), .007, "R")
    X = lambda u, v: (.60 + u, .60 + v)
    for q in (1, -1):
        for i in range(4):
            a = -.95 + i * .55; e = X(q * (.115 + .02 * (i in (0, 3))) * 1.1, -.02 + math.sin(a) * .15); k = X(q * .075, -.055 + math.sin(a) * .09); s.ribbon(curve([X(q * .012, -.01), k, e], 8), .012, "G")
    s.disc(*X(0, .045), .052, "G"); s.disc(*X(0, -.028), .030, "G"); s.poly([X(-.016, .022), X(.016, .022), X(0, .045), X(.016, .068), X(-.016, .068), X(0, .045)], "R"); return s.done(.004, .22)


PATTERNS = [seigaiha, asanoha, shippo, kikko, karakusa, kumo, lacing, plume, net]
ART = [b_waves, b_flames, b_clouds, b_flock, b_ridges, b_petals, gate, a_crow, a_dragon, a_lotus, a_cranes]
MORE = [b_maple, b_bamboo, b_bolts, b_snow, a_koi, a_phoenix, a_moon, a_web]


def column(fns, px):
    ims = [f() for f in fns]; o = Image.new("RGB", (px, px * len(ims)))
    for i, im in enumerate(ims):
        o.paste(im, (0, i * px))
    return o


if __name__ == "__main__":
    out = sys.argv[1]
    only = [a[7:] for a in sys.argv if a.startswith("--only=")]; sys.argv = [a for a in sys.argv if not a.startswith("--only=")]
    for name, fns, px in (("weave", PATTERNS, 512), ("thread", ART, 1024), ("stitch", MORE, 1024)):
        if only and name not in only:
            continue
        im = column(fns, px); im.save(os.path.join(out, name + ".webp"), lossless=False, quality=90, method=6); print(name, im.size, os.path.getsize(os.path.join(out, name + ".webp")) // 1024, "KB")
        if px > 512:  # phones show it at half the size
            im.resize((512, im.height * 512 // px), Image.LANCZOS).save(os.path.join(out, "lite", name + ".webp"), quality=90, method=6)
        if len(sys.argv) > 2:  # a look at all of them side by side
            k = 380; sh = Image.new("RGB", (k * 6, k * -(-len(fns) // 6)))
            for i in range(len(fns)):
                t = np.asarray(im.crop((0, i * px, px, (i + 1) * px)).resize((k - 6, k - 6), Image.LANCZOS), float) / 255; c = np.array([.10, .13, .22]) * (1 - np.maximum(t[..., :1], t[..., 1:2])) + np.array([.85, .66, .30]) * t[..., :1] * (.45 + .55 * t[..., 2:]) + np.array([.75, .16, .14]) * t[..., 1:2] * (.45 + .55 * t[..., 2:]); sh.paste(Image.fromarray((np.clip(c, 0, 1) ** .8 * 255).astype("uint8")), (i % 6 * k, i // 6 * k))
            sh.save(os.path.join(sys.argv[2], name + "-look.jpg"), quality=90)
