"""Hair made of thin cards with painted strands, grown on the real skull.
python art/hair.py <out dir> [style ...]   (plain Python: numpy, Pillow)"""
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


def strands():
    k = 2; im = Image.new("L", (W * k, H * k), 0); sh = Image.new("L", (W * k, H * k), 110); d, e = ImageDraw.Draw(im), ImageDraw.Draw(sh); r = np.random.default_rng(3)
    for name, n, wob in (("dense", 230, 7), ("medium", 105, 10), ("wispy", 46, 15)):
        x0, x1 = COLS[name]; w = x1 - x0
        for i in range(n):
            u = r.beta(1.25, 1.25); x = x0 + 8 + u * (w - 16); L = r.uniform(.60, 1.0) if name != "dense" else r.uniform(.74, 1.0); L *= 1 - .22 * abs(u - .5) * 2
            a, b, c = r.uniform(-wob, wob), r.uniform(2, 7), r.uniform(0, 6); cv = (x0 + w / 2 - x) * r.uniform(.10, .45)
            pts = [((min(x1 - 3, max(x0 + 3, x + cv * (t / 40) ** 1.6 + a * math.sin(b * t / 40 + c) * (t / 40)))) * k, t / 40 * L * H * k) for t in range(41)]
            s0 = 0 if name == "x" else r.beta(1.2, 2.2) * 5.0
            v = int(r.uniform(95, 230)); th = r.uniform(2.6, 5.2)
            for q in range(40):
                if q < s0:
                    continue
                f = th * k * (1 - (q / 40) ** 3 * .75)
                d.line([pts[q], pts[q + 1]], fill=255, width=max(1, round(f))); e.line([pts[q], pts[q + 1]], fill=v, width=max(1, round(f)))
    x0, x1 = COLS["cap"]; r2 = np.random.default_rng(5)   # short roots fading out toward the hairline (top = crown)
    d.rectangle([x0 * k, 0, x1 * k, int(H * k * .70)], fill=255); e.rectangle([x0 * k, 0, x1 * k, H * k], fill=80)
    for i in range(2600):
        x, y = r2.uniform(x0, x1), H * (.55 + .45 * r2.random() ** 1.25); L = r2.uniform(20, 60)
        p = [x * k, (y - L) * k, (x + r2.uniform(-6, 6)) * k, y * k]; d.line(p, fill=255, width=3); e.line(p, fill=int(r2.uniform(50, 170)), width=3)
    x0, x1 = COLS["solid"]; d.rectangle([(x0 - 12) * k, 0, W * k, H * k], fill=255); e.rectangle([(x0 - 12) * k, 0, W * k, H * k], fill=166)
    im = im.filter(ImageFilter.GaussianBlur(1.6)); a = im.resize((W, H), Image.LANCZOS); s = sh.resize((W, H), Image.LANCZOS)
    return Image.merge("RGBA", (s, s, s, a))


class Hair:
    def __init__(self, seed=1):
        self.co, self.no, self.wt, self.out, self.uv, self.idx = [], [], [], [], [], []
        self.r = np.random.default_rng(seed); self.n = 0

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
                k = S((1.50 - p[2]) / .09); ax, ay = lerp(.066, .118, k), lerp(.072, .122, k); q = math.hypot(p[0] / ax, (p[1] - .005) / ay)
                if q < 1:
                    p[0] /= max(q, .3); p[1] = .005 + (p[1] - .005) / max(q, .3)
            d = unit(p - pts[-1]); pts.append(p.copy())
        return pts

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
        return pts

    def cap(self, col=.55, lift=.0022, line=0.0, fade=.16):
        """The roots: a thin skin of short hair that fades out at the hairline."""
        x0, x1 = COLS["cap"]; n, m = 96, 22; rows = []
        for j in range(m + 1):
            row = []
            for i in range(n + 1):
                a = TAU * i / n; L = hairline(a) + line; p = L * j / m; q, nn = scalp(a, p); ear = 0
                row.append(self.vert(q + nn * lift, nn, (lerp(x0, x1, abs((i * 5 / n) % 2 - 1)), lerp(0, H * .995, S(max(0, (j / m - .45) / .55)) if j else 0)), col, tan=unit(np.array([nn[0], nn[1], -.6]))) )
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
                kw.setdefault("clear", .004 + .016 * (1 - p / L) + self.r.uniform(0, .004)); self.lock(q - nn * .001, **kw)

    def save(self, out, name):
        i = np.array(self.idx).reshape(-1, 3)
        part = dict(name="hair_" + name, co=np.array(self.co), no=np.array(self.no), wt=self.wt, out=self.out, idx=list(i.ravel()), uv=np.array(self.uv))
        size = write(os.path.join(out, "hair_%s.bin" % name), [part])
        return len(i), size


def tan(n, v):
    v = np.array(v, float); return unit(v - n * (v @ n))


def comb(a, nn, part=0., back=-.30, down=-.65, side=.8):
    s = 1 if math.sin(a) > part else -1
    return tan(nn, V(s * side, back, down))


# ---------- styles ----------
def spiky(h):
    h.cap(); R = h.r.uniform
    # an underlayer hugs the head, tufts stand up from it
    h.grow(110, -PI, PI, .1, .97, lambda a, p, n: dict(d=tan(n, V(.1, -.5 if math.cos(a) < .3 else .7, -.4)) + n * .35, length=R(.045, .065), width=.030, segs=4, col=.6, tip=.5))
    def f(a, p, n):
        fr = max(0, math.cos(a)); up = 1 - p
        d = n * .85 + V(.25 * math.sin(a), -.35 + fr * .55 * p, .55 - .35 * p * fr)
        return dict(d=d, length=R(.070, .115) * (1 - .12 * p), width=R(.034, .046), tip=.10, fan=3, segs=6, grav=.55 + .5 * p * fr, kind="dense" if R(0, 1) < .7 else "medium", root=.40)
    h.grow(105, -PI, PI, 0, .86, f)
    h.grow(46, 1.0, TAU - 1.0, .70, .98, lambda a, p, n: dict(d=tan(n, V(.1 * math.sin(a), -.9, -.55)) + n * .45, length=R(.050, .075), width=.030, tip=.12, fan=2, segs=5, grav=.3), )
    h.grow(20, -.75, .75, .80, .97, lambda a, p, n: dict(d=n * .7 + V(.5 * math.sin(a) + R(-.2, .2), .4, .05), length=R(.055, .085), width=.026, tip=.08, fan=2, segs=6, grav=1.5, kind="medium"))


def crop(h):
    h.cap(.60); R = h.r.uniform
    h.grow(330, -PI, PI, 0, .97, lambda a, p, n: dict(d=tan(n, V(.25 + R(-.35, .35), .85 if math.cos(a) > -.2 else -.4, -.1 - .5 * p)) + n * lerp(.75, .22, p), length=R(.028, .042) * lerp(1.1, .75, p), width=R(.018, .026), tip=.55, segs=3, col=lerp(1, .8, p), kind="medium" if R(0, 1) < .5 else "dense", clear=.002))


def swept(h):
    h.cap(line=-.02); R = h.r.uniform
    h.grow(210, -PI, PI, 0, .96, lambda a, p, n: dict(d=n * .42 + V(.55 + R(-.15, .15), -.70, .30 * (1 - p)), length=R(.095, .150) * (1 if math.cos(a) > -.4 else .6), width=R(.026, .036), tip=.30, segs=8, grav=.85, stiff=.45, flow=V(.25, -.45, 0), clear=.010 + .016 * (1 - p) + R(0, .008)))
    h.grow(80, 1.05, TAU - 1.05, .62, .98, lambda a, p, n: dict(d=tan(n, V(0, -.9, -.5)) + n * .10, length=.050, width=.026, segs=4, col=.75, clear=.002))
    h.grow(12, -.75, .15, .84, .97, lambda a, p, n: dict(d=n * .8 + V(.75, .25, .30), length=R(.10, .14), width=.018, tip=.15, segs=9, grav=1.25, stiff=.4, flow=V(.4, .15, 0), kind="wispy"))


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
    for lay in range(3):
        h.grow(62, .78, TAU - .78, (.45, .22, .02)[lay], (.98, .80, .55)[lay], lambda a, p, n: dict(d=comb(a, n, 0) + n * (.04 + .04 * lay), length=(.235 - p * .075) * R(.96, 1.04), width=R(.034, .044), tip=.85, segs=9, grav=2.4, stiff=.58, col=(.62, .85, 1)[lay], clear=.006 + .008 * lay + R(0, .005)))
    fringe(h, 44, .100, drop=2.1); sidelocks(h, .150, 9)


def twintails(h):
    h.cap()
    for q in (1, -1):
        at = HC + V(q * .078, -.062, .066); R = h.r.uniform
        def f(a, p, nn, at=at):
            b, _ = scalp(a, p * hairline(a)); L = np.linalg.norm(at - b)
            return dict(d=unit(at - b) + nn * .12, length=L * 1.12, width=.030, tip=.5, segs=7, to=at, clear=.0035 + R(0, .003), root=.6)
        h.grow(92, *((.04, PI) if q > 0 else (-PI, -.04)), .06, .98, f)
        h.tie(at + V(q * .005, -.004, .002), V(q, -.5, .3), .014, .008); tail(h, at + V(q * .010, -.007, .004), V(q, -.55, .45), 30, .40, .032, .010, 1.7)
    fringe(h, 34, .098, drop=2.1); sidelocks(h, .19, 4)


def mane(h):
    h.cap(); R = h.r.uniform
    for lay in range(3):
        h.grow(62, .70, TAU - .70, (.40, .20, 0)[lay], (.98, .85, .60)[lay], lambda a, p, n: dict(d=comb(a, n, 0, -.6, -.2) + n * (.35 + .2 * lay), length=R(.20, .33), width=R(.034, .048), tip=.22, segs=9, grav=1.4, stiff=.5, curl=R(-.12, .12), wave=.10, fan=2 if lay == 2 else 0, col=(.6, .85, 1)[lay], clear=.008 + .010 * lay))
    h.grow(38, -1.0, 1.0, .35, .95, lambda a, p, n: dict(d=tan(n, V(1.1 if a > 0 else -1.1, .2, .3)) + n * .8, length=R(.13, .19), width=.032, tip=.2, segs=8, grav=1.5, stiff=.5, wave=.09, clear=.012))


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
    h.grow(120, -PI, PI, .1, .97, lambda a, p, n: dict(d=tan(n, V(.1 * math.sin(a), -.7 if math.cos(a) < .5 else .3, -.35)) + n * .20, length=R(.050, .070), width=.030, segs=5, col=.62, tip=.45))
    h.grow(74, 1.15, TAU - 1.15, .05, .80, lambda a, p, n: dict(d=n * .55 + V(.18 * math.sin(a) + R(-.12, .12), -.85, .62 - .55 * p), length=R(.095, .150) * (1 - .25 * p), width=R(.032, .044), tip=.07, fan=3, segs=7, grav=-.25 + .5 * p, stiff=.4, root=.42))
    h.grow(34, -1.3, 1.3, .10, .52, lambda a, p, n: dict(d=tan(n, V(.9 * math.sin(a), -.65, .1)) + n * .38, length=R(.080, .115), width=.034, tip=.14, fan=2, segs=7, grav=.7, clear=.012))
    for q in (1, -1):
        h.grow(17, q * .16, q * .92, .60, .96, lambda a, p, n: dict(d=tan(n, V(q * .75, .75, .05)) + n * .42, length=R(.150, .195), width=R(.024, .032), tip=.12, fan=2, segs=11, grav=2.1, stiff=.52, flow=V(-q * .10, .10, 0), clear=.012, kind="medium" if R(0, 1) < .5 else "dense"))


def undercut(h):
    """Shaved sides, a thick top combed over."""
    h.cap(.42, .0014, .01); R = h.r.uniform
    h.grow(150, -1.35, 1.35, .02, .78, lambda a, p, n: dict(d=n * .55 + V(.75 + R(-.12, .12), -.25 + .35 * p, .25), length=R(.085, .125), width=R(.026, .034), tip=.28, segs=9, grav=1.15, stiff=.46, flow=V(.35, -.20, 0), clear=.012 + .020 * (1 - p) + R(0, .008)))
    h.grow(60, 1.35, TAU - 1.35, .02, .46, lambda a, p, n: dict(d=tan(n, V(.35, -.8, 0)) + n * .28, length=R(.070, .095), width=.028, tip=.30, segs=7, grav=1.1, stiff=.45, clear=.010 + R(0, .006)))
    h.grow(9, -.10, .75, .80, .95, lambda a, p, n: dict(d=n * .8 + V(.8, .35, .30), length=R(.090, .125), width=.016, tip=.15, segs=9, grav=1.7, stiff=.45, kind="wispy"))


def flame(h):
    """Everything rises like a fire."""
    h.cap(); R = h.r.uniform
    h.grow(120, -PI, PI, .1, .97, lambda a, p, n: dict(d=tan(n, V(.05, -.2, 1)) + n * .18, length=R(.050, .075), width=.030, segs=5, col=.62, tip=.4, clear=.004))
    h.grow(88, -PI, PI, .05, .90, lambda a, p, n: dict(d=n * (.75 - .25 * (1 - p)) + V(-.25 * math.sin(a), -.18, 1.05), length=R(.120, .185) * (1 - .30 * p), width=R(.034, .048), tip=.06, fan=3, segs=8, grav=-.55, stiff=.5, flow=V(-.55 * math.sin(a), .25 * math.cos(a) - .15, 0), wave=.09, root=.38, clear=.010))
    h.grow(14, -.8, .8, .82, .97, lambda a, p, n: dict(d=n * .8 + V(.6 * math.sin(a), .4, .35), length=R(.060, .090), width=.022, tip=.08, fan=2, segs=6, grav=1.0, kind="medium"))


def curls(h):
    h.cap(.62); R = h.r.uniform
    for lay in range(3):
        h.grow((90, 90, 80)[lay], -PI, PI, (.30, .12, 0)[lay], (.98, .88, .70)[lay], lambda a, p, n: dict(d=n * lerp(.35, .9, p) + V(R(-.9, .9), R(-.9, .7), R(-.4, .1)), length=R(.075, .110) * lerp(.62, 1.05, p), width=R(.022, .030), tip=.45, segs=12, grav=.75, stiff=.45, curl=R(.75, 1.05) * (1 if R(0, 1) < .5 else -1), clear=.008 + .013 * lay + R(0, .010), col=(.55, .80, 1.0)[lay], fan=2 if lay == 2 else 0, bow=.25))
    h.grow(20, -.85, .85, .74, .95, lambda a, p, n: dict(d=n * .8 + V(.8 * math.sin(a), .5, .1), length=R(.070, .100), width=.022, tip=.4, segs=12, grav=1.6, stiff=.5, curl=R(.6, .9) * (1 if a > 0 else -1), clear=.010))


def halfup(h):
    """The upper half tied behind the crown, the rest long."""
    h.cap(line=-.02); at = HC + V(0, -.096, .092); R = h.r.uniform
    def f(a, p, nn):
        b, _ = scalp(a, p * hairline(a)); L = np.linalg.norm(at - b)
        return dict(d=unit(at - b) + nn * .16, length=L * 1.12, width=R(.026, .036), tip=.5, segs=8, to=at, clear=.012 + R(0, .004), col=R(.85, 1), root=.6)
    for lay in range(2):
        h.grow(56, 1.0, TAU - 1.0, (.55, .40)[lay], (.98, .78)[lay], lambda a, p, nn: dict(d=comb(a, nn, 0) + nn * .03, length=.46 * R(.86, 1.05), width=R(.034, .046), tip=.6, segs=12, grav=3.4, stiff=.7, clear=.004 + .005 * lay, col=(.65, .9)[lay]))
    h.grow(120, -PI, PI, .04, .60, f); h.grow(40, -1.05, 1.05, .55, .97, f)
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
    h.grow(86, 1.25, TAU - 1.25, .45, .99, lambda a, p, n: dict(d=comb(a, n, 0, -.5, -.6) + n * .10, length=R(.16, .24), width=R(.028, .040), tip=.16, segs=9, grav=2.1, stiff=.5, flow=V(.35 * math.sin(a), -.15, 0), col=.72, clear=.005))
    h.grow(90, -PI, PI, .06, .70, lambda a, p, n: dict(d=n * lerp(.18, .70, p) + V(.75 * math.sin(a) + R(-.25, .25), -.25 if math.cos(a) < .4 else .45, .25 * (1 - p)), length=R(.095, .145), width=R(.030, .040), tip=.12, fan=2, segs=8, grav=1.7, stiff=.46, wave=.07, clear=.014))
    h.grow(26, -.95, .95, .52, .92, lambda a, p, n: dict(d=tan(n, V(.7 * (1 if a > .05 else -1), .8, 0)) + n * .30, length=R(.095, .140), width=.024, tip=.14, segs=8, grav=1.9, stiff=.5, kind="medium", clear=.011))
    sidelocks(h, .17, 7)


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
        o = V(R(-1, 1), R(-1, 1), R(-1, 1)); h.lock(at + ax * .012 + o * .006, ax + o * .75, R(.085, .140), R(.028, .038), tip=.06, fan=3, segs=6, grav=.55, stiff=.4, clear=.018, root=.55)
    h.grow(7, -.7, .7, .82, .95, lambda a, p, n: dict(d=n * .8 + V(1.0 * math.sin(a), .4, .2), length=R(.08, .12), width=.016, tip=.15, segs=8, grav=1.6, kind="wispy"))


def gust(h):
    """Thick hair that stands up and leans to one side, as if the wind never stopped."""
    h.cap(); R = h.r.uniform
    h.grow(130, -PI, PI, .1, .98, lambda a, p, n: dict(d=tan(n, V(.7, -.35, .35)) + n * .20, length=R(.050, .072), width=.030, segs=5, col=.62, tip=.45, clear=.004))
    h.grow(98, -PI, PI, .0, .86, lambda a, p, n: dict(d=n * .60 + V(.85 + R(-.12, .12), -.35, .85 - .35 * p), length=R(.110, .165) * (1 - .22 * p), width=R(.034, .046), tip=.08, fan=3, segs=7, grav=.15, stiff=.45, flow=V(.35, -.1, 0), root=.40, clear=.010))
    h.grow(12, -.85, .35, .78, .96, lambda a, p, n: dict(d=n * .7 + V(.9, .35, .25), length=R(.080, .120), width=.022, tip=.1, fan=2, segs=7, grav=1.2, kind="medium"))


def mohawk(h):
    h.cap(.42, .0014, .01); R = h.r.uniform
    for i in range(74):
        t = (i + .5) / 74; a, p = (0, lerp(.80, 0, t * 2.4)) if t < .4167 else (PI, lerp(0, 1.55, (t - .4167) / .5833)); b, n = scalp(a, p); x = R(-.014, .014); b = b + V(x, 0, 0)
        h.lock(b, n + V(x * 9, -.25, .15), R(.085, .125) * (1 - .35 * abs(t - .42)), R(.032, .042), tip=.12, fan=3, segs=6, grav=.10, stiff=.4, root=.40, clear=.004)


STYLES = {f.__name__: f for f in (spiky, crop, swept, long, ponytail, topknot, bob, twintails, mane, braid, shaved,
                               raven, undercut, flame, curls, halfup, princess, wolfcut, dreads, buns, spikytail, gust, mohawk)}

if __name__ == "__main__":
    out = os.path.abspath(sys.argv[1]); os.makedirs(os.path.join(out, "lite"), exist_ok=True); todo = sys.argv[2:] or list(STYLES)
    if "strands" in todo:
        im = strands(); im.save(os.path.join(out, "strands.webp"), quality=80, alpha_quality=90, method=6); im.resize((512, 512), Image.LANCZOS).save(os.path.join(out, "lite", "strands.webp"), quality=80, alpha_quality=90, method=6); todo.remove("strands")
    for n in todo:
        h = Hair(3); STYLES[n](h); print("HAIR", n, h.save(out, n), flush=True)
