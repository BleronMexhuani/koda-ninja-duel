"""Hair made of thin cards with painted strands, grown on the real skull.
python art/hair.py <out dir> [style ...]   (plain Python: numpy, Pillow)
With "hd" among the styles the dense set for strong graphics cards is made instead, in <out dir>/hd."""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from faces import CACHE, IX, SEX, smooth
from pack import write

PI, TAU = math.pi, math.tau
HC = np.array([0, -.020, 1.608])                # middle of the skull, Blender space (front is -y)
HR = np.array([.0745, .098, .110])
S = lambda t: float(smooth(np.array(t)))
lerp = lambda a, b, t: a + (b - a) * t
V = lambda s, f, u: np.array([s, -f, u], float)
unit = lambda v: v / max(1e-9, np.linalg.norm(v))


# ---------- the skull: distance from HC for every direction ----------
def skull():
    f = os.path.join(CACHE, "skull.npy")
    if os.path.exists(f):
        return np.load(f)
    import struct, json
    n, m = 96, 64
    R = np.zeros((m, n))
    for name in list(SEX)[:7]:
        b = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "web", "static", "parts", "face_%s.bin" % name), "rb").read()
        h = struct.unpack("<I", b[:4])[0]; H = json.loads(b[4:4 + h]); q = H["meshes"][0]; at = 4 + h
        P = np.frombuffer(b, np.float32, q["n"] * 3, at + q["pos"]).reshape(-1, 3); slot = np.frombuffer(b, np.uint8, q["n"] * 4, at + q["col"]).reshape(-1, 4)[:, 3]
        P = np.stack([P[:, 0], -P[:, 2], P[:, 1]], 1); T = np.frombuffer(b, np.uint32 if q["big"] else np.uint16, q["i"], at + q["idx"]).reshape(-1, 3)
        T = T[(slot[T[:, 0]] == 1) & (P[T][:, :, 2].min(1) > 1.43)]
        A, B, C = P[T[:, 0]] - HC, P[T[:, 1]] - HC, P[T[:, 2]] - HC; e1, e2 = B - A, C - A
        for j in range(m):
            for i in range(n):
                a, p = TAU * i / n, PI * (j + .5) / m
                d = V(math.sin(p) * math.sin(a), math.sin(p) * math.cos(a), math.cos(p))
                pv = np.cross(d, e2); det = (e1 * pv).sum(1); ok = np.abs(det) > 1e-12; inv = np.where(ok, 1 / np.where(ok, det, 1), 0)
                tv = -A; u = (tv * pv).sum(1) * inv; qv = np.cross(tv, e1); v = (qv @ d) * inv; t = (e2 * qv).sum(1) * inv
                hit = t[ok & (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1.000001) & (t > .02)]
                if len(hit):
                    R[j, i] = max(R[j, i], hit.max())
    R[R == 0] = R[R > 0].mean(); np.save(f, R)
    return R


SK = None
HD = False


def radius(d):
    global SK
    if SK is None:
        SK = skull()
    d = unit(d); a = math.atan2(d[0], -d[1]) % TAU; p = math.acos(max(-1, min(1, d[2])))
    m, n = SK.shape; y, x = max(0, min(m - 1.001, p / PI * m - .5)), a / TAU * n
    j, i = int(y), int(x); fy, fx = y - j, x - i
    g = lambda q, w: SK[min(m - 1, q), w % n]
    return (g(j, i) * (1 - fx) + g(j, i + 1) * fx) * (1 - fy) + (g(j + 1, i) * (1 - fx) + g(j + 1, i + 1) * fx) * fy


def scalp(a, p):
    """a: angle around (0 = front, + = left), p: angle from the crown."""
    d = V(math.sin(p) * math.sin(a) * HR[0], math.sin(p) * math.cos(a) * HR[1], math.cos(p) * HR[2])
    d = unit(d); r = radius(d); return HC + d * r, unit(d / HR * HR.mean())


def hairline(a):
    """How far from the crown hair grows, by direction."""
    c = math.cos(a); x = abs(math.sin(a))
    front = 1.02 + .05 * math.exp(-(x / .25) ** 2) + .06 * math.exp(-((x - .62) / .12) ** 2)   # small widow's peak, corners
    side = 1.62; back = 2.10
    if c > 0:
        return lerp(front, side, S((x - .70) / .28))
    return lerp(side, back, S((-c) / .55))


# ---------- strands ----------
W, H = 1024, 1024
COLS = {"dense": (8, 248), "medium": (264, 504), "wispy": (520, 760), "cap": (776, 936), "solid": (960, 1016)}


def strands(k=2, more=1, fine=1.):
    im = Image.new("L", (W * k, H * k), 0); sh = Image.new("L", (W * k, H * k), 110); d, e = ImageDraw.Draw(im), ImageDraw.Draw(sh); r = np.random.default_rng(3)
    for name, n, wob in (("dense", 230, 7), ("medium", 105, 10), ("wispy", 46, 15)):
        x0, x1 = COLS[name]; w = x1 - x0
        for i in range(int(n * more)):
            u = r.beta(1.25, 1.25); x = x0 + 8 + u * (w - 16); L = r.uniform(.60, 1.0) if name != "dense" else r.uniform(.74, 1.0); L *= 1 - .22 * abs(u - .5) * 2
            a, b, c = r.uniform(-wob, wob), r.uniform(2, 7), r.uniform(0, 6); cv = (x0 + w / 2 - x) * r.uniform(.10, .45)
            pts = [((min(x1 - 3, max(x0 + 3, x + cv * (t / 40) ** 1.6 + a * math.sin(b * t / 40 + c) * (t / 40)))) * k, t / 40 * L * H * k) for t in range(41)]
            s0 = 0 if name == "x" else r.beta(1.2, 2.2) * 5.0
            v = int(r.uniform(95, 230)); th = r.uniform(2.6, 5.2) * fine
            for q in range(40):
                if q < s0:
                    continue
                f = th * k * (1 - (q / 40) ** 3 * .75)
                d.line([pts[q], pts[q + 1]], fill=255, width=max(1, round(f))); e.line([pts[q], pts[q + 1]], fill=v, width=max(1, round(f)))
    x0, x1 = COLS["cap"]; r2 = np.random.default_rng(5)   # short roots fading out toward the hairline (top = crown)
    d.rectangle([(x0 - 8) * k, 0, (x1 + 8) * k, int(H * k * .70)], fill=255); e.rectangle([(x0 - 10) * k, 0, (x1 + 10) * k, H * k], fill=80)
    for i in range(3000):
        x, y = r2.uniform(x0 - 9, x1 + 9), H * (.55 + .45 * r2.random() ** 1.25); L = r2.uniform(20, 60)
        p = [x * k, (y - L) * k, (x + r2.uniform(-6, 6)) * k, y * k]; d.line(p, fill=255, width=3); e.line(p, fill=int(r2.uniform(50, 170)), width=3)
    x0, x1 = COLS["solid"]; d.rectangle([(x0 - 12) * k, 0, W * k, H * k], fill=255); e.rectangle([(x0 - 12) * k, 0, W * k, H * k], fill=166)
    im = im.filter(ImageFilter.GaussianBlur(1.6)); z = (W * k // 2, H * k // 2); a = im.resize(z, Image.LANCZOS); s = sh.resize(z, Image.LANCZOS)
    return Image.merge("RGBA", (s, s, s, a))


class Hair:
    def __init__(self, seed=1):
        self.co, self.no, self.wt, self.out, self.uv, self.idx = [], [], [], [], [], []
        self.r = np.random.default_rng(seed); self.x = np.random.default_rng(seed + 50); self.n = 0

    def vert(self, p, n, uv, col, slot=2, w=None, tan=(0, 0, -1)):
        if slot == 2:  # shade in red, strand direction (octahedral) in green and blue
            t = np.array([tan[0], tan[2], -tan[1]], float); t /= np.abs(t).sum() + 1e-9; o = t[:2] if t[2] >= 0 else (1 - np.abs(t[[1, 0]])) * np.where(t[:2] >= 0, 1, -1)
            col = (min(1, col), *((o * .5 + .5) ** 2))
        self.co.append(p); self.no.append(n); self.out.append((len(self.co) - 1, slot, (col,) * 3 if np.isscalar(col) else col)); self.uv.append((uv[0] / W, 1 - uv[1] / H))
        if w is None:
            k = S((1.49 - p[2]) / .13); w = [(1 - k, IX["head"]), (k, IX["chest"])]
        self.wt.append(sorted([x for x in w if x[0] > .004], reverse=True)); return len(self.co) - 1

    def quad(self, a, b, c, d):
        self.idx += [a, b, c, a, c, d]

    def path(self, p, d, length, segs=8, grav=0., stiff=.5, flow=None, curl=0., clear=.006, wave=0., to=None):
        p, d = np.array(p, float), unit(np.array(d, float)); pts = [p.copy()]; step = length / segs; ph = self.r.uniform(0, 6)
        for i in range(segs):
            d = d + np.array([0, 0, -grav * (i + 1) / segs]) * stiff + (flow if flow is not None else 0) * stiff * .5
            if curl:
                c, s = math.cos(curl), math.sin(curl); d = np.array([c * d[0] - s * d[1], s * d[0] + c * d[1], d[2]])
            if wave:
                d = unit(d) + np.array([math.sin(i * 1.5 + ph), math.cos(i * 1.7 + ph), 0]) * wave
            if to is not None:  # combed along the skull toward a knot
                o = unit(p - HC); g = to - p; f = min(1, np.linalg.norm(g) / .05); d = unit(unit(g) - o * (unit(g) @ o) * f) if np.linalg.norm(g) > .004 else d; step = max(.002, np.linalg.norm(g) / max(1, segs - i) * 1.02)
            d = unit(d); p = p + d * step
            o = p - HC; l = np.linalg.norm(o)
            if p[2] > 1.47:
                rr = radius(o) + clear * min(1, (i + 1) / 2)
                if l < rr:
                    p = HC + o / l * rr
            if p[2] < 1.50:   # shoulders and back, with room for clothes
                k = S((1.50 - p[2]) / .09); ax, ay = lerp(.066, .118, k), lerp(.072, .129, k); q = math.hypot(p[0] / ax, (p[1] - .005) / ay)
                if q < 1:
                    p[0] /= max(q, .3); p[1] = .005 + (p[1] - .005) / max(q, .3)
                x = abs(p[0]); k = S((1.470 - .42 * max(0, x - .05) - p[2]) / .10) * S((x - .035) / .06)   # falls over the shoulder in front or behind, never into it
                if k and x < .225:
                    y = (.134 if p[1] > -.02 else .124) * math.sqrt(1 - (x / .235) ** 2) * k
                    if abs(p[1]) < y:
                        p[1] = y if p[1] > -.02 else -y
            d = unit(p - pts[-1]); pts.append(p.copy())
        return self.finer(pts) if HD else pts

    @staticmethod
    def finer(pts, k=2):
        q = [2 * pts[0] - pts[1], *pts, 2 * pts[-1] - pts[-2]]; out = []
        for a, b, c, d in zip(q, q[1:], q[2:], q[3:]):
            out += [.5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f ** 2 + (3 * b - a - 3 * c + d) * f ** 3) for f in np.arange(k) / k]
        return out + [pts[-1]]

    def card(self, pts, width, kind="dense", col=1.0, tip=.45, roll=0., bow=.18, root=.45, v0=0., soft=.85):
        """A ribbon of strands along pts, facing away from the head."""
        x0, x1 = COLS[kind]; n = len(pts); rows = []; flip = self.r.random() < .5; off = self.r.uniform(0, .25)
        a0, a1 = (x0 + off * (x1 - x0) * .3, x1 - (.3 - off) * (x1 - x0) * .3); a0, a1 = (a1, a0) if flip else (a0, a1)
        for i, p in enumerate(pts):
            t = i / (n - 1); T = unit(pts[min(n - 1, i + 1)] - pts[max(0, i - 1)])
            o = unit(p - HC) if p[2] > 1.50 else unit(np.array([p[0], p[1], .25 * 0]))
            side = np.cross(T, o); side = unit(side) if np.linalg.norm(side) > 1e-3 else np.array([1., 0, 0])
            nn = unit(np.cross(side, T)); nn = nn if nn @ o > 0 else -nn
            if roll:
                side = unit(side * math.cos(roll) + nn * math.sin(roll)); nn = unit(np.cross(side, T)); nn = nn if nn @ o > 0 else -nn
            w = width * lerp(1, tip, t ** 1.6) / 2; shade = col * lerp(root, 1, min(1, t * 1.7) ** .7)
            N = unit(nn * (1 - soft) + o * soft); y = (v0 + (1 - v0) * t) * (H - 4)
            rows.append([self.vert(p - side * w, unit(N - side * .35), (a0, y), shade, tan=T), self.vert(p + nn * width * bow, N, ((a0 + a1) / 2, y), shade, tan=T), self.vert(p + side * w, unit(N + side * .35), (a1, y), shade, tan=T)])
        for a, b in zip(rows, rows[1:]):
            self.quad(a[0], a[1], b[1], b[0]); self.quad(a[1], a[2], b[2], b[1])

    def lock(self, p, d, length, width, kind="dense", tip=.45, fan=0, col=1.0, root=.45, bow=.18, roll=0., v0=0., **k):
        """A card, or with fan a tuft of crossing cards."""
        pts = self.path(p, d, length, **k)
        for q in ([0] if not fan else [(i - (fan - 1) / 2) * 1.05 for i in range(fan)]):
            self.card(pts, width, kind, col * self.r.uniform(.80, 1.0), tip, roll=q + roll + self.r.uniform(-.12, .12), root=root, bow=bow if not q else 0, v0=v0)
        if HD:  # a thinner strand on top that goes its own way a little
            u = self.x.uniform; a, b, n = u(-.45, .45), u(-.9, .9), len(pts); out = []
            for i, q in enumerate(pts):
                t = i / (n - 1); o = unit(q - HC) if q[2] > 1.50 else unit(np.array([q[0], q[1], 0])); s = np.cross(pts[min(n - 1, i + 1)] - pts[max(0, i - 1)], o); s = unit(s) if np.linalg.norm(s) > 1e-6 else s; out.append(q + s * width * (a + (b - a) * t * .5) + o * (.0016 + .0030 * math.sin(t * PI) * u(.8, 1.2)))
            self.card(out, width * .46, "medium" if kind != "wispy" else kind, col * u(.92, 1.14), min(tip, .3), roll=u(-.35, .35), root=root, bow=.12, v0=v0)
        return pts

    def spike(self, p, d, length, width, thick=.50, kind="dense", segs=7, col=1.0, root=.45, point=1.35, belly=.28, vmax=.80, soft=.35, roll=0., fray=0, **k):
        """A full strand of hair: round, widest near the root, running out into a point."""
        pts = self.path(p, d, length, segs=segs, **k); x0, x1 = COLS[kind]; m = self.r.uniform(.0, .45) * (x1 - x0); a0, a1 = x0 + 8 + m, x0 + 8 + m + (x1 - x0 - 16) * .52; n = len(pts); rows = []
        if self.r.random() < .5:
            a0, a1 = a1, a0
        ring = ((-1, 0, 0), (-.62, .66, .19), (0, 1, .5), (.62, .66, .81), (1, 0, 1), (0, -.62, .5))
        if HD:  # grooves between the bundles, so it reads as hair and not as a leaf
            ring = ((-1, 0, 0), (-.80, .46, .10), (-.58, .54, .20), (-.36, .90, .32), (-.10, .84, .45), (.14, 1.0, .57), (.40, .74, .69), (.62, .72, .81), (.84, .36, .92), (1, 0, 1), (0, -.62, .5))
        for i, q in enumerate(pts):
            t = i / (n - 1); T = unit(pts[min(n - 1, i + 1)] - pts[max(0, i - 1)]); o = unit(q - HC) if q[2] > 1.50 else unit(np.array([q[0], q[1], 0]))
            side = np.cross(T, o); side = unit(side) if np.linalg.norm(side) > .05 else unit(np.cross(T, V(1, 0, .1))); up = unit(np.cross(side, T)); up = up if up @ o > 0 else -up
            if roll:
                side, up = unit(side * math.cos(roll) + up * math.sin(roll)), unit(up * math.cos(roll) - side * math.sin(roll))
            w = width / 2 * lerp(.66, 1, math.sin(min(1, t / belly) * PI / 2)) * max(.025, 1 - max(0, (t - belly) / (1 - belly)) ** point); y = vmax * t * (H - 4); base = col * lerp(root, 1, min(1, t * 1.6) ** .8); row = []
            for x, z, u in ring:
                nn = unit(side * x * (.55 if z else 1) + up * (z if z else .25)); row.append(self.vert(q + side * x * w + up * z * w * thick, unit(nn * (1 - soft) + o * soft), (lerp(a0, a1, u), y), base * (.62 if z < 0 else .90 if not z else 1.), tan=T))
            rows.append(row)
        for a, b in zip(rows, rows[1:]):
            for i in range(len(ring)):
                self.quad(a[i], a[(i + 1) % len(ring)], b[(i + 1) % len(ring)], b[i])
        if HD:  # loose hairs along it, and a second, thinner point
            u = self.x.uniform
            for j in range(3):
                z, y, lift = u(-1, 1), u(-1, 1), u(.2, 1.1); out = []
                for i, q in enumerate(pts):
                    t = i / (n - 1); T = pts[min(n - 1, i + 1)] - pts[max(0, i - 1)]; o = unit(q - HC) if q[2] > 1.50 else unit(np.array([q[0], q[1], 0])); s = np.cross(T, o); s = unit(s) if np.linalg.norm(s) > 1e-6 else s
                    k = width * math.sin(min(1, t * 1.25 + .1) * PI * .72); out.append(q + s * z * k * .46 + o * lift * k * .34 * thick * 2 + (pts[-1] - pts[-2]) * t * u(.2, .5) + s * y * t * t * width * .30)
                self.card(out, width * (.62 if j else .85), "wispy" if j else "medium", col * u(.95, 1.18), .22, roll=u(-.6, .6), root=root, bow=.06)
        for i in range(fray):  # single hairs beside it
            z = self.r.uniform(-.4, .4); self.card([q + np.array([self.r.uniform(-1, 1), self.r.uniform(-1, 1), 0]) * .002 + (pts[-1] - pts[0]) * z * .12 * j / n for j, q in enumerate(pts)], width * .75, "wispy", col, .30, roll=self.r.uniform(-.7, .7), root=root, bow=.05)
        return pts

    def cap(self, col=.55, lift=.0022, line=0.0, fade=.16):
        """The roots: a thin skin of short hair that fades out at the hairline."""
        x0, x1 = COLS["cap"]; n, m = (96, 22) if not HD else (192, 40); rows = []
        for j in range(m + 1):
            row = []
            for i in range(n + 1):
                a = TAU * i / n; L = hairline(a) + line; p = L * j / m; q, nn = scalp(a, p); ear = 0
                row.append(self.vert(q + nn * lift, nn, (lerp(x0 + 14, x1 - 14, abs((i * 6 / n) % 2 - 1)), lerp(0, H * .995, S(max(0, (j / m - .45) / .55)) if j else 0)), col, tan=unit(np.array([nn[0], nn[1], -.6]))) )
            rows.append(row)
        for a, b in zip(rows, rows[1:]):
            for i in range(n):
                self.quad(a[i], b[i], b[i + 1], a[i + 1])

    def tie(self, at, axis, r, h=.010, col=(1, 1, 1), slot=5):
        axis = unit(axis); x = unit(np.cross(axis, [0.3, .1, 1])); y = np.cross(axis, x); u = ((COLS["solid"][0] + COLS["solid"][1]) / 2, 200); rows = []
        w = None
        for z, q in ((-h, .75), (-h * .8, 1), (h * .8, 1), (h, .75)):
            rows.append([self.vert(at + axis * z + (x * math.cos(b) + y * math.sin(b)) * r * q, unit(x * math.cos(b) + y * math.sin(b)), u, col, slot) for b in [TAU * i / 18 for i in range(19)]])
        for a, b in zip(rows, rows[1:]):
            for i in range(18):
                self.quad(a[i], a[i + 1], b[i + 1], b[i])

    def grow(self, n, a0, a1, p0, p1, fn, edge_=True):
        """n locks spread evenly; p0 and p1 are shares of the way from crown to hairline."""
        for i in range(n):
            g = (i * .61803) % 1; a = lerp(a0, a1, g) + self.r.uniform(-.05, .05); L = hairline(a)
            c = lerp(math.cos(p0 * L), math.cos(p1 * L), (i + .5) / n); p = math.acos(max(-1, min(1, c))) + self.r.uniform(-.02, .02)
            q, nn = scalp(a, max(0.01, p)); kw = fn(a, p / L, nn)
            if kw:
                kw.setdefault("clear", .004 + .016 * (1 - p / L) + self.r.uniform(0, .004)); (self.spike if kw.pop("full", False) else self.lock)(q - nn * .001, **kw)

    def save(self, out, name):
        i = np.array(self.idx).reshape(-1, 3)
        part = dict(name="hair_" + name, co=np.array(self.co), no=np.array(self.no), wt=self.wt, out=self.out, idx=list(i.ravel()), uv=np.array(self.uv))
        size = write(os.path.join(out, "hair_%s.bin" % name), [part])
        return len(i), size


def tan(n, v):
    v = np.array(v, float); return unit(v - n * (v @ n))


def comb(a, nn, part=0., back=-.30, down=-.65, side=.8):
    """Away from the parting in front; behind the crown straight down, so the neck stays covered."""
    s = 1 if math.sin(a) > part else -1; k = S((math.cos(a) + .55) / .85)
    return tan(nn, V(lerp(.55 * nn[0], s * side, k), back, down))


# ---------- styles ----------
def spiky(h):
    """Big strands that stand up from the crown and fall into the forehead."""
    h.cap(); R = h.r.uniform
    h.grow(120, -PI, PI, .1, .97, lambda a, p, n: dict(d=tan(n, V(.2 * math.sin(a), -.5 if math.cos(a) < .3 else .7, -.4)) + n * .22, length=R(.045, .065), width=.030, segs=4, col=.55, tip=.5, clear=.004))
    def f(a, p, n):
        c = math.cos(a); fr = max(0, c); x = math.sin(a)
        d = n * .62 + V(.42 * x + R(-.14, .14), -.42 + .62 * fr * p, .62 - .52 * p)
        return dict(full=1, d=d, length=R(.095, .140) * lerp(1.12, .80, p), width=R(.040, .054), grav=lerp(.30, 1.0, p), stiff=.42, clear=.010, thick=.55, fray=1 if R(0, 1) < .4 else 0)
    h.grow(62, -PI, PI, 0, .74, f)
    h.grow(30, 1.15, TAU - 1.15, .68, .97, lambda a, p, n: dict(full=1, d=tan(n, V(.35 * math.sin(a), -.75, -.45)) + n * .42, length=R(.060, .090), width=R(.030, .040), grav=.5, stiff=.4, clear=.006, col=.85))
    for q in (1, -1):  # in front of the ears
        h.grow(4, q * .95, q * 1.22, .72, .94, lambda a, p, n: dict(full=1, d=tan(n, V(q * .25, .45, -1)) + n * .30, length=R(.075, .105), width=.026, grav=1.2, stiff=.45, clear=.006))
    for i, a in enumerate((-.86, -.60, -.36, -.12, .10, .34, .60, .86)):  # forehead
        b, n = scalp(a, (.72 + .10 * (i % 2)) * hairline(a)); h.spike(b, n * .85 + V(.55 * a + R(-.12, .12), .55, .10), R(.100, .128), R(.028, .036), grav=2.3, stiff=.46, clear=.010, segs=8, thick=.40, fray=1)


def crop(h):
    """Short and textured: pushed forward on top, close at the sides."""
    h.cap(.62); R = h.r.uniform
    h.grow(190, .95, TAU - .95, .42, .98, lambda a, p, n: dict(d=tan(n, V(0, -.35, -1)) + n * lerp(.34, .12, p), length=lerp(.036, .022, p), width=.022, tip=.6, segs=3, col=lerp(.95, .75, p), clear=.0015))
    h.grow(120, -PI, PI, 0, .62, lambda a, p, n: dict(full=1, d=tan(n, V(.30 + R(-.25, .25), .95 if math.cos(a) > -.5 else .2, 0)) + n * lerp(.85, .60, p), length=R(.034, .048), width=R(.017, .023), segs=4, grav=.5, stiff=.4, clear=.003, thick=.6, col=R(.85, 1)))
    h.grow(34, -.95, .95, .58, .93, lambda a, p, n: dict(full=1, d=tan(n, V(.35 + .3 * a, .9, 0)) + n * .62, length=R(.034, .046), width=R(.016, .021), segs=5, grav=1.1, stiff=.45, clear=.004))


def swept(h):
    """Combed back off the forehead in long smooth strands, loose in the neck."""
    h.cap(line=-.02); R = h.r.uniform
    for lay in range(3):
        h.grow((84, 70, 56)[lay], -1.9, 1.9, (.40, .20, .02)[lay], (.98, .80, .60)[lay], lambda a, p, n: dict(d=tan(n, V(.16 * math.sin(a), -1, .10)) + n * (.30 if p > .55 and math.cos(a) > .2 else .06), length=lerp(.10, .225, p) * R(.92, 1.05), width=R(.028, .036), tip=.40, segs=12, grav=2.0, stiff=.40, col=(.68, .86, 1)[lay], clear=.005 + .006 * lay + R(0, .003), root=.64))
    h.grow(80, 1.5, TAU - 1.5, .34, .98, lambda a, p, n: dict(d=tan(n, V(.12 * math.sin(a), -.4, -.9)) + n * .05, length=R(.075, .105), width=R(.028, .036), tip=.30, segs=7, grav=1.8, stiff=.45, col=.9, clear=.006 + R(0, .006)))
    h.grow(22, 1.75, TAU - 1.75, .58, .94, lambda a, p, n: dict(full=1, d=tan(n, V(.25 * math.sin(a), -.5, -.8)) + n * .16, length=R(.075, .110), width=.027, grav=.35, stiff=.4, clear=.010, thick=.36, soft=.6))
    for a, l in ((.20, .150), (-.26, .115), (.40, .125)):  # a few that would not stay
        b, n = scalp(a, .84 * hairline(a)); h.spike(b, n * .8 + V(.7 * (1 if a > 0 else -1), .45, .20), l, .016, grav=2.4, stiff=.46, segs=10, clear=.009, thick=.35, fray=1)


def under(h, n, length, part=0., **k):
    """Long hair falling from a parting, inner layers first."""
    R = h.r.uniform
    for lay in range(3):
        h.grow(n // 3, .72, TAU - .72, (.45, .22, .02)[lay], (.98, .80, .55)[lay], lambda a, p, nn: dict(d=comb(a, nn, part) + nn * (.02 + .03 * lay), length=length * R(.88, 1.05) * (1 - .20 * p), width=R(.034, .048), tip=.62, segs=12, grav=3.4, stiff=.7, kind="dense" if lay < 2 or R(0, 1) < .6 else "medium", col=(.62, .85, 1.0)[lay], clear=.003 + .004 * lay + R(0, .003), **k))


def fringe(h, n, length, part=None, drop=1.9, kind=None):
    R = h.r.uniform
    def f(a, p, nn):
        s = (1 if math.sin(a) > part else -1) * 1.0 if part is not None else a * .35
        return dict(d=tan(nn, V(s, .8, -.1)) + nn * .12, length=length * lerp(1.45, 1.0, p) * R(.88, 1.06), width=R(.024, .032), tip=.35, segs=9, grav=drop, stiff=.5, kind=kind or ("medium" if R(0, 1) < .6 else "dense"), clear=.010 + R(0, .006))
    h.grow(n, -.95, .95, .22, .80, f)


def sidelocks(h, length, n=8):
    R = h.r.uniform
    for q in (1, -1):
        h.grow(n, q * .72, q * 1.20, .70, .97, lambda a, p, nn: dict(d=tan(nn, V(q * .35, .25, -1)) + nn * .22, length=length * R(.75, 1.1), width=.024, tip=.30, segs=10, grav=2.2, stiff=.55, kind="medium", clear=.007))


def long(h):
    h.cap(); under(h, 165, .52, .10); fringe(h, 30, .150, part=.12); sidelocks(h, .30)


def pulled(h, to, n=170, share=(.05, .98)):
    """Combed flat toward a knot."""
    R = h.r.uniform
    def f(a, p, nn):
        b, _ = scalp(a, p * hairline(a)); L = np.linalg.norm(to - b)
        return dict(d=unit(to - b) + nn * .12, length=L * 1.12, width=R(.026, .036), tip=.5, segs=8, to=to, clear=.0035 + R(0, .003), col=R(.8, 1), root=.6)
    h.grow(n, -PI, PI, *share, f)


def tail(h, at, d, n, length, width=.034, spread=.012, grav=1.5, segs=12, tip=.35, wave=.03):
    R = h.r.uniform
    for i in range(n):
        o = np.array([R(-1, 1), R(-1, 1), R(-1, 1)]) * spread
        h.lock(at + o * .6, unit(d) + o * 14, length * R(.72, 1.06), width * R(.8, 1.1), kind="dense" if i % 3 else "medium", tip=tip, segs=segs, grav=grav, stiff=.5, clear=.018, roll=R(-1.2, 1.2), root=.6, wave=wave)


def ponytail(h):
    h.cap(line=-.03); at = HC + V(0, -.112, .070); pulled(h, at); h.tie(at + V(0, -.008, .004), V(0, -1, .55), .018); tail(h, at + V(0, -.012, .006), V(0, -1, .55), 46, .46); fringe(h, 9, .150, part=-.1, kind="wispy"); sidelocks(h, .16, 3)


def topknot(h):
    h.cap(line=-.04); at = HC + V(0, -.058, .106); pulled(h, at, 190); h.tie(at + V(0, -.002, .004), V(0, -.5, 1), .0155, .012); tail(h, at + V(0, -.004, .012), V(0, -.45, 1), 26, .125, .030, .008, 1.3, 8, .25)
    sidelocks(h, .15, 2)


def bob(h):
    h.cap(); R = h.r.uniform
    def f(a, p, n, lay):
        b, _ = scalp(a, p * hairline(a)); L = (b[2] - 1.468) * 1.06 + .055 * (1 - p)   # everything ends on one line above the collar
        return dict(d=comb(a, n, 0, side=.6) + n * (.05 + .015 * lay), length=max(.045, L) * R(.97, 1.03), width=R(.034, .044), tip=.88, segs=9, grav=2.4, stiff=.58, col=(.62, .85, 1)[lay], clear=.006 + .009 * lay + R(0, .005))
    for lay in range(3):
        h.grow((62, 66, 70)[lay], .78, TAU - .78, (.45, .22, .02)[lay], (.96, .80, .55)[lay], lambda a, p, n: f(a, p, n, lay))
    fringe(h, 44, .100, drop=2.1); sidelocks(h, .150, 9)


def twintails(h):
    h.cap(line=-.02)
    for q in (1, -1):
        at = HC + V(q * .082, -.050, .046); R = h.r.uniform
        def f(a, p, nn, at=at):
            b, _ = scalp(a, p * hairline(a)); L = np.linalg.norm(at - b)
            return dict(d=unit(at - b) + nn * .30, length=L * 1.12, width=.030, tip=.5, segs=8, to=at, clear=.006 + .010 * (1 - p) + R(0, .003), root=.6)
        h.grow(104, *((.04, PI) if q > 0 else (-PI, -.04)), .04, .98, f)
        h.tie(at + V(q * .006, -.004, .001), V(q, -.4, .15), .0145, .008); tail(h, at + V(q * .012, -.007, .002), V(q, -.42, .30), 34, .46, .034, .010, 2.0)
    R = h.r.uniform; h.grow(46, -.95, .95, .14, .72, lambda a, p, n: dict(d=tan(n, V(a * .30, .85, .0)) + n * .20, length=.098 * lerp(1.62, .98, p) * R(.94, 1.05), width=R(.026, .032), tip=.55, segs=10, grav=2.0, stiff=.5, clear=.013 + .006 * (1 - p) + R(0, .004))); sidelocks(h, .20, 5)


def mane(h):
    """A wild mane: heavy strands swept back from the face and down to the shoulder blades."""
    h.cap(); R = h.r.uniform
    under(h, 90, .27, 0.)
    h.grow(52, .95, TAU - .95, .30, .97, lambda a, p, n: dict(full=1, d=comb(a, n, 0, -.75, -.25) + n * .42 + V(.25 * math.sin(a), 0, 0), length=R(.20, .32) * lerp(1.1, .72, p), width=R(.044, .060), grav=1.5, stiff=.42, wave=.05, segs=9, clear=.012, thick=.42, col=.9))
    h.grow(44, -PI, PI, 0, .45, lambda a, p, n: dict(full=1, d=n * .60 + V(.55 * math.sin(a) + R(-.15, .15), -.72, .42), length=R(.17, .27), width=R(.046, .062), grav=1.35, stiff=.42, segs=9, clear=.016, thick=.45, fray=1 if R(0, 1) < .4 else 0))
    h.grow(20, -1.15, 1.15, .42, .93, lambda a, p, n: dict(full=1, d=n * .80 + V(.75 * (1 if a > .1 else -1), -.10 * p, .40), length=R(.13, .19), width=R(.030, .042), grav=2.0, stiff=.45, segs=9, clear=.012, thick=.42))
    for q in (1, -1):
        h.grow(6, q * .72, q * 1.15, .74, .95, lambda a, p, n: dict(full=1, d=tan(n, V(q * .45, .30, -.8)) + n * .35, length=R(.16, .24), width=.030, grav=2.0, stiff=.5, segs=9, wave=.04, clear=.010, thick=.4))


def braid(h):
    h.cap(); at = HC + V(0, -.100, -.020); pulled(h, at, 190); fringe(h, 14, .150, part=.2); sidelocks(h, .20, 4)
    n = 17
    for i in range(n):  # three-strand plait down the back
        t = i / n; c = at + V(0, -.022 - .040 * math.sin(min(1, t * 2) * PI / 2), -.028 * i); w = .030 * (1 - .45 * t)
        for q in (1, -1):
            a, b = c + V(q * w * .95, .002, .024), c + V(-q * w * .25, -.010, -.022); pts = [a, lerp(a, b, .33) + V(q * w * .25, -.010, 0), lerp(a, b, .7) + V(0, -.009, 0), b]
            for r in (-.7, 0, .7):
                h.card(pts, w * 1.15, "dense", h.r.uniform(.8, 1.1), .7, roll=r, bow=.30, root=.7, v0=.1, soft=.25)
    e = at + V(0, -.062, -.028 * n); h.tie(e, V(0, 0, 1), .011, .008); tail(h, e + V(0, 0, -.004), V(0, -.1, -1), 10, .085, .024, .004, 1, 5)


def shaved(h):
    h.cap(.42, .0014, .02)


def raven(h):
    """Spikes swept up and back behind the crown, two long bangs that frame the face."""
    h.cap(); R = h.r.uniform
    h.grow(130, -PI, PI, .1, .97, lambda a, p, n: dict(d=tan(n, V(.1 * math.sin(a), -.7 if math.cos(a) < .5 else .3, -.35)) + n * .16, length=R(.050, .070), width=.030, segs=5, col=.60, tip=.45, clear=.004))
    h.grow(46, 1.25, TAU - 1.25, .02, .72, lambda a, p, n: dict(full=1, d=n * .58 + V(.30 * math.sin(a) + R(-.10, .10), -.80, .62 - .62 * p), length=R(.115, .170) * (1 - .30 * p), width=R(.042, .056), grav=-.20 + .6 * p, stiff=.38, clear=.010, thick=.50, fray=1 if R(0, 1) < .4 else 0))
    h.grow(20, 1.35, TAU - 1.35, .70, .97, lambda a, p, n: dict(full=1, d=tan(n, V(.3 * math.sin(a), -.85, -.3)) + n * .35, length=R(.060, .085), width=.030, grav=.2, stiff=.4, col=.85, clear=.006))
    h.grow(24, -1.35, 1.35, .04, .50, lambda a, p, n: dict(full=1, d=tan(n, V(.85 * (1 if a > 0 else -1), -.35, 0)) + n * .30, length=R(.085, .120), width=R(.036, .046), grav=1.1, stiff=.42, clear=.012, thick=.38, soft=.6))
    for q in (1, -1):
        for i in range(7):
            a = q * (.16 + .125 * i); b, n = scalp(a, (.50 + .06 * (i % 3)) * hairline(a)); h.spike(b, tan(n, V(q * .62, .75, .05)) + n * .40, R(.17, .20) + .012 * i, R(.032, .040), grav=2.1, stiff=.50, flow=V(-q * .12, .10, 0), segs=11, clear=.012, thick=.34, point=1.7, fray=1 if i % 2 else 0, soft=.6)


def undercut(h):
    """Shaved sides, a thick top combed over."""
    h.cap(.42, .0014, .01); R = h.r.uniform
    h.grow(90, -1.25, 1.25, .04, .74, lambda a, p, n: dict(d=tan(n, V(.95, -.25, 0)) + n * .30, length=R(.080, .110), width=R(.028, .036), tip=.35, segs=8, grav=1.7, stiff=.46, col=.72, clear=.008 + R(0, .006)))
    h.grow(54, -1.25, 1.05, .02, .74, lambda a, p, n: dict(full=1, d=n * .62 + V(.85 + R(-.10, .10), -.22 + .40 * p, .22), length=R(.105, .145), width=R(.034, .044), grav=1.75, stiff=.44, flow=V(.30, -.12, 0), segs=9, clear=.014 + .014 * (1 - p), thick=.40, soft=.55, fray=1 if R(0, 1) < .4 else 0))
    h.grow(46, 1.3, TAU - 1.3, .02, .44, lambda a, p, n: dict(d=tan(n, V(.30, -.8, 0)) + n * .20, length=R(.065, .090), width=.028, tip=.30, segs=7, grav=1.5, stiff=.45, clear=.010 + R(0, .006)))


def flame(h):
    """Everything rises like a fire."""
    h.cap(); R = h.r.uniform
    h.grow(130, -PI, PI, .1, .97, lambda a, p, n: dict(d=tan(n, V(.05, -.2, 1)) + n * .16, length=R(.050, .075), width=.030, segs=5, col=.58, tip=.4, clear=.004))
    def f(a, p, n):
        x = math.sin(a); return dict(full=1, d=n * (.95 if p > .4 else .55) + V(.10 * x, -.22, .55), length=R(.120, .180) * lerp(1.15, .72, p), width=R(.040, .056), grav=-1.25, stiff=.44, flow=V(R(-.22, .22) - .10 * x, -.16, 0), segs=8, clear=.010, thick=.48, wave=.05, point=1.15, fray=1 if R(0, 1) < .3 else 0)
    h.grow(66, -PI, PI, .02, .86, f)
    h.grow(20, 1.3, TAU - 1.3, .80, .98, lambda a, p, n: dict(full=1, d=n * .55 + V(.2 * math.sin(a), -.5, -.1), length=R(.050, .075), width=.028, grav=-.8, stiff=.4, col=.85, clear=.005))
    for a, l in ((-.55, .085), (-.20, .105), (.16, .095), (.50, .080)):
        b, n = scalp(a, .88 * hairline(a)); h.spike(b, n * .9 + V(.6 * a, .30, .35), l, .024, grav=1.7, stiff=.44, segs=8, clear=.010, thick=.38)


def curls(h):
    """Ringlets, each one turning its own way."""
    h.cap(.62); R = h.r.uniform
    h.grow(120, -PI, PI, .05, .98, lambda a, p, n: dict(d=n * .5 + V(R(-.9, .9), R(-.9, .7), R(-.4, .1)), length=R(.050, .075), width=.026, tip=.5, segs=7, grav=.7, stiff=.45, curl=R(.6, .9) * (1 if R(0, 1) < .5 else -1), clear=.005, col=.55))
    for lay in range(2):
        h.grow((84, 78)[lay], -PI, PI, (.20, 0)[lay], (.97, .74)[lay], lambda a, p, n: dict(full=1, d=n * lerp(.55, 1.0, p) + V(R(-.8, .8), R(-.8, .6), R(-.2, .3)), length=R(.085, .120) * lerp(.70, 1.05, p), width=R(.019, .026), segs=11, grav=.85, stiff=.42, curl=R(.72, 1.0) * (1 if R(0, 1) < .5 else -1), clear=.010 + .012 * lay + R(0, .010), col=(.78, 1.0)[lay], thick=.62, point=2.4, soft=.45, vmax=.6))
    h.grow(14, -.85, .85, .76, .94, lambda a, p, n: dict(full=1, d=n * .8 + V(.7 * math.sin(a), .5, .1), length=R(.075, .100), width=.019, segs=11, grav=1.6, stiff=.48, curl=R(.6, .9) * (1 if a > 0 else -1), clear=.010, thick=.6, point=2.2, vmax=.6))


def halfup(h):
    """The upper half tied behind the crown, the rest long."""
    h.cap(line=-.02); at = HC + V(0, -.096, .092); R = h.r.uniform
    def f(a, p, nn):
        b, _ = scalp(a, p * hairline(a)); L = np.linalg.norm(at - b)
        return dict(d=unit(at - b) + nn * .16, length=L * 1.12, width=R(.026, .036), tip=.5, segs=8, to=at, clear=.012 + R(0, .004), col=R(.85, 1), root=.6)
    for lay in range(2):
        h.grow(56, 1.0, TAU - 1.0, (.55, .40)[lay], (.98, .78)[lay], lambda a, p, nn: dict(d=comb(a, nn, 0) + nn * .03, length=.46 * R(.86, 1.05), width=R(.034, .046), tip=.6, segs=12, grav=3.4, stiff=.7, clear=.004 + .005 * lay, col=(.65, .9)[lay]))
    h.grow(120, -PI, PI, .04, .60, f); h.grow(64, -1.15, 1.15, .50, .98, lambda a, p, nn: {**f(a, p, nn), 'clear': .005 + R(0, .003), 'width': .028})
    h.tie(at + V(0, -.006, .003), V(0, -1, .4), .0165); tail(h, at + V(0, -.012, .000), V(0, -.55, -.25), 30, .36, .032, .008, 3.0)
    sidelocks(h, .26, 6); h.grow(8, -.7, .5, .72, .94, lambda a, p, n: dict(d=n * .7 + V(.9 * (1 if a > -.1 else -1), .5, .1), length=R(.13, .17), width=.018, tip=.2, segs=10, grav=2.0, stiff=.5, kind="wispy"))


def princess(h):
    """Straight-cut bangs and cheek locks over long, smooth hair."""
    h.cap(); under(h, 180, .60, 0.); R = h.r.uniform
    h.grow(70, -.92, .92, .30, .82, lambda a, p, n: dict(d=tan(n, V(a * .22, .85, -.05)) + n * .10, length=.088 * lerp(1.42, .96, p), width=R(.026, .032), tip=.92, segs=9, grav=2.0, stiff=.5, clear=.009 + R(0, .004)))
    for q in (1, -1):
        h.grow(16, q * .78, q * 1.28, .55, .97, lambda a, p, n: dict(d=tan(n, V(q * .30, .30, -1)) + n * .16, length=.170 * lerp(1.25, .95, p), width=.030, tip=.92, segs=9, grav=2.6, stiff=.6, clear=.012 + R(0, .003)))


def wolfcut(h):
    """Shaggy layers, short on top and long in the neck."""
    h.cap(); R = h.r.uniform
    for lay in range(2):
        h.grow(56, 1.15, TAU - 1.15, (.60, .42)[lay], (.99, .85)[lay], lambda a, p, n: dict(d=comb(a, n, 0, -.45, -.7) + n * .08, length=R(.19, .26), width=R(.030, .040), tip=.18, segs=9, grav=2.3, stiff=.52, flow=V(.22 * math.sin(a), -.10, 0), col=(.66, .82)[lay], clear=.004 + .005 * lay))
    h.grow(20, 1.2, TAU - 1.2, .55, .85, lambda a, p, n: dict(full=1, d=comb(a, n, 0, -.45, -.6) + n * .30, length=R(.15, .20), width=R(.034, .044), grav=1.5, stiff=.46, flow=V(.35 * math.sin(a), -.22, 0), segs=9, clear=.012, thick=.38))
    h.grow(38, -PI, PI, .02, .52, lambda a, p, n: dict(full=1, d=tan(n, V(.95 * math.sin(a) + R(-.2, .2), -.45 if math.cos(a) < .2 else .55, -.1)) + n * .55, length=R(.110, .155), width=R(.040, .052), grav=1.9, stiff=.46, segs=8, clear=.014, thick=.40, soft=.5, fray=1 if R(0, 1) < .4 else 0))
    for i, a in enumerate((-.92, -.68, -.44, -.20, .02, .24, .48, .72, .95)):  # a curtain that opens in the middle
        b, n = scalp(a, (.52 + .08 * (i % 2)) * hairline(a)); h.spike(b, tan(n, V(.9 * (1 if a > 0 else -1) * min(1, abs(a) + .35), .8, 0)) + n * .42, R(.115, .140) + .035 * abs(a), R(.028, .035), grav=2.1, stiff=.48, segs=9, clear=.011, thick=.34, fray=1, soft=.55)
    sidelocks(h, .19, 6)


def dreads(h):
    """Thick ropes gathered at the back, a few hanging free."""
    h.cap(.62, line=-.01); R = h.r.uniform; at = HC + V(0, -.112, .040)
    def rope(p, d, L, w, **k):
        pts = h.path(p, d, L, segs=12, **k)
        for r in (0, 1.05, -1.05):
            h.card(pts, w, "dense", R(.75, 1.05), .80, roll=r, bow=.42 if not r else .0, root=.75, v0=.05, soft=.30)
    for i in range(64):
        g = (i * .61803) % 1; a = lerp(-PI, PI, g); u = math.sqrt((i + .5) / 64) * .95; b, n = scalp(a, u * hairline(a)); L = np.linalg.norm(at - b)
        rope(b, unit(at - b) + n * .35, L * 1.10, .0150, to=at, clear=.007 + R(0, .004))
    h.tie(at + V(0, -.010, 0), V(0, -1, .1), .026, .012)
    for i in range(24):
        rope(at + V(R(-.014, .014), -.016, R(-.014, .014)), V(R(-.45, .45), -1, R(-.2, .5)), R(.24, .36), .0165, grav=2.0, stiff=.5, clear=.020, wave=.02)
    for q in (1, -1):
        for i in range(3):
            b, n = scalp(q * (.62 + .16 * i), .93 * hairline(q * (.62 + .16 * i))); rope(b, n * .5 + V(q * .3, .2, -.4), R(.15, .21), .0135, grav=2.4, stiff=.55, clear=.010)


def buns(h):
    h.cap(line=-.02); R = h.r.uniform
    for q in (1, -1):
        at = HC + V(q * .066, -.040, .092)
        def f(a, p, nn, at=at):
            b, _ = scalp(a, p * hairline(a)); L = np.linalg.norm(at - b)
            return dict(d=unit(at - b) + nn * .12, length=L * 1.12, width=.028, tip=.5, segs=7, to=at, clear=.0035 + R(0, .003), root=.6)
        h.grow(92, *((.04, PI) if q > 0 else (-PI, -.04)), .05, .98, f)
        ax = unit(V(q * .55, -.25, .85)); x = unit(np.cross(ax, [0, 1, .2])); y = np.cross(ax, x); c = at + ax * .016
        for i in range(64):  # hair wound into a ball
            b0 = R(0, TAU); z0 = R(-.8, .8); r = .031 if i >= 20 else .028
            pts = [c + (x * math.cos(b0 + t * 2.4) + y * math.sin(b0 + t * 2.4)) * r * math.sqrt(max(.05, 1 - (z0 + .25 * t) ** 2)) + ax * r * (z0 + .25 * t) for t in [j / 8 for j in range(9)]]
            h.card(pts, .026, "solid" if i < 20 else "dense", R(.62, 1.0) if i >= 20 else .6, .9, roll=0, bow=.15, root=.75, v0=.1, soft=.2)
        h.tie(at + ax * .002, ax, .0235, .006)
    fringe(h, 32, .100, part=.05, drop=2.0); sidelocks(h, .20, 4)


def spikytail(h):
    """Pulled up tight into a high tail that fans out like a brush."""
    h.cap(line=-.03); at = HC + V(0, -.078, .100); pulled(h, at, 180); ax = unit(V(0, -.75, 1)); h.tie(at + V(0, -.003, .004), ax, .0165, .010); R = h.r.uniform
    for i in range(34):
        o = V(R(-1, 1), R(-1, 1), R(-1, 1)); h.spike(at + ax * .010 + o * .005, ax + o * .72, R(.095, .150), R(.030, .042), segs=7, grav=.70, stiff=.4, clear=.018, thick=.5, belly=.4, fray=1 if i % 3 == 0 else 0)
    h.grow(7, -.7, .7, .82, .95, lambda a, p, n: dict(d=n * .8 + V(1.0 * math.sin(a), .4, .2), length=R(.08, .12), width=.016, tip=.15, segs=8, grav=1.6, kind="wispy"))


def gust(h):
    """Thick hair that stands up and leans to one side, as if the wind never stopped."""
    h.cap(); R = h.r.uniform
    h.grow(130, -PI, PI, .1, .98, lambda a, p, n: dict(d=tan(n, V(.7, -.35, .35)) + n * .20, length=R(.050, .072), width=.030, segs=5, col=.60, tip=.45, clear=.004))
    h.grow(70, -PI, PI, .0, .84, lambda a, p, n: dict(full=1, d=n * .55 + V(.80 + R(-.12, .12), -.30, .75 - .45 * p), length=R(.110, .160) * (1 - .26 * p), width=R(.040, .054), grav=.25, stiff=.42, flow=V(.35, -.1, 0), clear=.010, thick=.50, fray=1 if R(0, 1) < .35 else 0))
    h.grow(20, 1.3, TAU - 1.3, .78, .98, lambda a, p, n: dict(full=1, d=tan(n, V(.5, -.6, -.4)) + n * .34, length=R(.050, .075), width=.028, grav=.3, stiff=.4, col=.85, clear=.005))
    for a, l in ((-.72, .090), (-.45, .110), (-.18, .115), (.08, .105), (.34, .095)):
        b, n = scalp(a, .84 * hairline(a)); h.spike(b, n * .75 + V(.95, .40, .18), l, R(.026, .032), grav=1.5, stiff=.44, segs=8, clear=.010, thick=.38, fray=1)


def mohawk(h):
    """A tall crest from the forehead to the neck, shaved at the sides."""
    h.cap(.42, .0014, .01); R = h.r.uniform
    for lay in range(2):
        N = (40, 34)[lay]
        for i in range(N):
            t = (i + .5) / N; a, p = (0, lerp(.88, 0, t * 2.4)) if t < .4167 else (PI, lerp(0, 1.72, (t - .4167) / .5833)); b, n = scalp(a, p); x = R(-.020, .020); b = b + V(x, 0, 0); mid = 1 - abs(t - .36) * 1.15
            h.spike(b, n + V(x * 11, -.30, .10), R(.095, .125) * max(.42, mid) * (1, .80)[lay], R(.036, .046) * max(.6, mid), grav=.05, stiff=.4, segs=7, clear=.004, thick=.42, col=(1, .8)[lay], point=1.2, fray=1 if i % 4 == 0 else 0)


STYLES = {f.__name__: f for f in (spiky, crop, swept, long, ponytail, topknot, bob, twintails, mane, braid, shaved,
                               raven, undercut, flame, curls, halfup, princess, wolfcut, dreads, buns, spikytail, gust, mohawk)}

if __name__ == "__main__":
    out = os.path.abspath(sys.argv[1]); os.makedirs(os.path.join(out, "lite"), exist_ok=True); todo = sys.argv[2:] or list(STYLES)
    if "strands" in todo:
        im = strands(); im.save(os.path.join(out, "strands.webp"), quality=80, alpha_quality=90, method=6); im.resize((512, 512), Image.LANCZOS).save(os.path.join(out, "lite", "strands.webp"), quality=80, alpha_quality=90, method=6); todo.remove("strands")
    if "hd" in todo:
        HD = True; todo.remove("hd"); out = os.path.join(out, "hd"); os.makedirs(out, exist_ok=True); strands(4, 1.7, .62).save(os.path.join(out, "strands.webp"), quality=84, alpha_quality=92, method=6); todo = todo or list(STYLES)
    for n in todo:
        h = Hair(3); STYLES[n](h); print("HAIR", n, h.save(out, n), flush=True)
