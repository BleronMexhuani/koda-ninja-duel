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
HD = LITE = False  # LITE: for phones, the same locks from half as many rings


def radius(d):
    global SK
    if SK is None:
        SK = skull()
    d = unit(d); a = math.atan2(d[0], -d[1]) % TAU; p = math.acos(max(-1, min(1, d[2])))
    m, n = SK.shape; y, x = max(0, min(m - 1.001, p / PI * m - .5)), a / TAU * n
    j, i = int(y), int(x); fy, fx = y - j, x - i
    g = lambda q, w: SK[min(m - 1, q), w % n]
    return (g(j, i) * (1 - fx) + g(j, i + 1) * fx) * (1 - fy) + (g(j + 1, i) * (1 - fx) + g(j + 1, i + 1) * fx) * fy


# ---------- the clothes hair lies on: how far they stand off the back and the front ----------
CX, CZ = np.linspace(-.24, .24, 49), np.linspace(1.10, 1.56, 47)


def cloth():
    """Most of the outfits fit under this surface. It leans out above the shoulders, so hair slides onto them instead of stepping over an edge."""
    f = os.path.join(CACHE, "cloth.npy")
    if os.path.exists(f):
        return np.load(f)
    import glob, json, struct
    A = []
    for name in sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "web", "static", "parts", "outfit_*.bin"))):
        b = open(name, "rb").read(); h = struct.unpack("<I", b[:4])[0]; H_ = json.loads(b[4:4 + h]); at_ = 4 + h; B = np.full((2, 47, 49), -9.)
        for q in H_["meshes"]:
            P = np.frombuffer(b, np.float32, q["n"] * 3, at_ + q["pos"]).reshape(-1, 3); T = P[np.frombuffer(b, np.uint32 if q["big"] else np.uint16, q["i"], at_ + q["idx"]).reshape(-1, 3)]
            for w in ((1 / 3, 1 / 3, 1 / 3), (.6, .2, .2), (.2, .6, .2), (.2, .2, .6), (1, 0, 0)):
                C = (T * np.array(w)[None, :, None]).sum(1); i, j = np.rint((C[:, 0] + .24) / .01).astype(int), np.rint((C[:, 1] - 1.10) / .01).astype(int); ok = (i >= 0) & (i < 49) & (j >= 0) & (j < 47)
                np.maximum.at(B[0], (j[ok], i[ok]), -C[ok, 2]); np.maximum.at(B[1], (j[ok], i[ok]), C[ok, 2])
        A.append(np.maximum(B, B[:, :, ::-1]))
    B = np.percentile(np.stack(A), 72, axis=0); E = B.copy(); g = np.arange(49)
    for j in range(47):
        for i in range(49):
            dz = (j - np.arange(j + 1))[:, None] * .01; E[:, j, i] = (B[:, :j + 1] - .75 * dz[None] - 1.2 * np.abs(g - i)[None, None] * .01).max((1, 2))
    np.save(f, E.astype(np.float32)); return E


CL = None


def off_cloth(x, z, back):
    global CL
    if CL is None:
        CL = cloth()
    u, v = (min(.2399, max(-.24, x)) + .24) / .01, (min(1.5599, max(1.10, z)) - 1.10) / .01; i, j = min(47, int(u)), min(45, int(v)); a, b = u - i, v - j; G = CL[0 if back else 1]
    return (G[j, i] * (1 - a) + G[j, i + 1] * a) * (1 - b) + (G[j + 1, i] * (1 - a) + G[j + 1, i + 1] * a) * b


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
COLS = {"lock": (8, 504), "wispy": (520, 760), "cap": (776, 936), "solid": (960, 1016)}


def strands(k=2, fine=1.):
    im = Image.new("L", (W * k, H * k), 0); sh = Image.new("L", (W * k, H * k), 110); d, e = ImageDraw.Draw(im), ImageDraw.Draw(sh); r = np.random.default_rng(3)
    x0, x1 = COLS["lock"]; d.rectangle([(x0 - 8) * k, 0, (x1 + 8) * k, H * k], fill=255); e.rectangle([(x0 - 8) * k, 0, (x1 + 8) * k, H * k], fill=165)
    for i in range(int(900 / fine)):  # hair by hair, bundles lighter and darker
        x = r.uniform(x0 - 8, x1 + 8); a, b, c = r.uniform(-5, 5), r.uniform(1, 4), r.uniform(0, 6); v = 168 + 46 * math.sin(x * .11 + 1) * math.sin(x * .037) + r.normal(0, 34); t0, t1 = sorted(r.uniform(-.2, 1.2, 2)); t1 = max(t1, t0 + .35)
        pts = [((x + a * math.sin(b * t + c)) * k, t * H * k) for t in np.linspace(t0, t1, 26)]; e.line(pts, fill=int(max(60, min(255, v))), width=max(1, round(r.uniform(1.0, 2.6) * k * fine)))
    g = np.random.default_rng(11); n = x1 - x0 + 16; xs = np.arange(n * k) / k; knots = np.interp(xs, np.linspace(0, n, 34), g.uniform(0, 1, 34)); hair = np.interp(xs, np.linspace(0, n, 150), g.uniform(0, 1, 150))   # a lock ends hair by hair, not as if cut with a knife
    end = (1 - .005 - .11 * knots ** 1.3 - .06 * hair) * H * k; ys = np.arange(H * k)[:, None]; A = np.array(im); q = A[:, int((x0 - 8) * k):int((x0 - 8) * k) + n * k]; q[:] = np.minimum(q, np.clip((end[None] - ys) / (H * k * .020) + .5, 0, 1) * 255); im = Image.fromarray(A); d = ImageDraw.Draw(im)
    x0, x1 = COLS["wispy"]; w = x1 - x0
    for i in range(int(34 / fine)):
        u = r.beta(1.25, 1.25); x = x0 + 8 + u * (w - 16); L = r.uniform(.6, 1.0); a, b, c = r.uniform(-15, 15), r.uniform(2, 7), r.uniform(0, 6); cv = (x0 + w / 2 - x) * r.uniform(.10, .45); v = int(r.uniform(110, 235))
        pts = [((min(x1 - 3, max(x0 + 3, x + cv * (t / 40) ** 1.6 + a * math.sin(b * t / 40 + c) * (t / 40)))) * k, t / 40 * L * H * k) for t in range(41)]
        for q in range(40):
            f = 3.4 * fine * k * (1 - (q / 40) ** 3 * .75); d.line([pts[q], pts[q + 1]], fill=255, width=max(1, round(f))); e.line([pts[q], pts[q + 1]], fill=v, width=max(1, round(f)))
    x0, x1 = COLS["cap"]; r2 = np.random.default_rng(5)   # short roots fading out toward the hairline (top = crown)
    d.rectangle([(x0 - 8) * k, 0, (x1 + 8) * k, int(H * k * .70)], fill=255); e.rectangle([(x0 - 10) * k, 0, (x1 + 10) * k, H * k], fill=80)
    for i in range(3000):
        x, y = r2.uniform(x0 - 9, x1 + 9), H * (.55 + .45 * r2.random() ** 1.25); L = r2.uniform(20, 60)
        p = [x * k, (y - L) * k, (x + r2.uniform(-6, 6)) * k, y * k]; d.line(p, fill=255, width=3); e.line(p, fill=int(r2.uniform(50, 170)), width=3)
    x0, x1 = COLS["solid"]; d.rectangle([(x0 - 12) * k, 0, W * k, H * k], fill=255); e.rectangle([(x0 - 12) * k, 0, W * k, H * k], fill=166)
    z = (W * k // 2, H * k // 2); a = im.filter(ImageFilter.GaussianBlur(1.6)).resize(z, Image.LANCZOS); s = sh.filter(ImageFilter.GaussianBlur(.7)).resize(z, Image.LANCZOS)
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

    def path(self, p, d, length, segs=8, grav=0., stiff=.5, flow=None, curl=0., clear=.006, wave=0., to=None, hug=9., aside=0):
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
                if l < rr or p[2] > hug:  # combed flat as long as it is above this height
                    p = HC + o / l * rr
            if aside and p[1] < -.03 and 1.52 < p[2] < 1.705:   # drawn aside before it reaches the eye, and laid around the cheek
                lim = lerp(-.022, .060, S((1.705 - p[2]) / .080)); x = p[0] * aside
                if x < lim:
                    p[0] = aside * (x + (lim - x) * .8); o = p - HC; l = np.linalg.norm(o); rr = radius(o) + clear; p = HC + o / l * max(l, rr)
            if p[2] < 1.50:   # shoulders and back, with room for clothes
                k = S((1.50 - p[2]) / .09); ax, ay = lerp(.066, .110, k), lerp(.072, .100, k); q = math.hypot(p[0] / ax, (p[1] - .005) / ay)
                if q < 1:
                    p[0] /= max(q, .3); p[1] = .005 + (p[1] - .005) / max(q, .3)
            if p[2] < 1.555 and abs(p[0]) < .235:   # over the shoulder, in front or behind, never into it
                back = p[1] > -.012; y = off_cloth(p[0], p[2], back) + .006 + clear * .55
                if (p[1] if back else -p[1]) < y:
                    p[1] = y if back else -y
            d = unit(p - pts[-1]); pts.append(p.copy())
        return pts

    @staticmethod
    def finer(pts, k=2):
        q = [2 * pts[0] - pts[1], *pts, 2 * pts[-1] - pts[-2]]; out = []
        for a, b, c, d in zip(q, q[1:], q[2:], q[3:]):
            out += [.5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f ** 2 + (3 * b - a - 3 * c + d) * f ** 3) for f in np.arange(k) / k]
        return out + [pts[-1]]

    def card(self, pts, width, kind="wispy", col=1.0, tip=.45, roll=0., bow=.18, root=.45, v0=0., soft=.85):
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

    def shape(self, pts, width, thick=.42, tip=0., belly=.28, point=1.7, col=1., root=.45, soft=.45, roll=0., ridges=4, deep=.20, top=11, neck=.30, turn=0., v0=0., under=3):
        """One sculpted lock along pts: a lens with grooves, wide at the belly, running out into a clean point."""
        P = np.array(pts); n = len(P); t = np.linspace(0, 1, n); T = np.gradient(P, axis=0); T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
        O = np.where((P[:, 2] > 1.50)[:, None], P - HC, P * [1, 1, 0]); O = O / np.maximum(np.linalg.norm(O, axis=1, keepdims=True), 1e-9); S_ = np.cross(T, O); l = np.linalg.norm(S_, axis=1)
        last = None
        for i in range(n):  # the frame never flips and never twists suddenly
            v = S_[i] / l[i] if l[i] > .12 else last if last is not None else unit(np.cross(T[i], V(1, .2, .1))); v = -v if last is not None and v @ last < 0 else v; v = unit(v * .55 + last * .45) if last is not None else v; v = unit(v - T[i] * (v @ T[i])); S_[i] = last = v
        U_ = np.cross(S_, T); f = np.sign((U_ * O).sum()) or 1; U_ *= f; S_ = S_
        ang = roll + turn * t; ca, sa = np.cos(ang)[:, None], np.sin(ang)[:, None]; S_, U_ = S_ * ca + U_ * sa, U_ * ca - S_ * sa
        w = width / 2 * np.where(t < belly, neck + (1 - neck) * np.sin(np.minimum(1, t / belly) * PI / 2), 1 - (1 - tip) * np.maximum(0, (t - belly) / (1 - belly)) ** point); w = np.maximum(w, .0010); full_, all_ = (S_, U_), n
        if LITE and n > 4:
            i = np.unique(np.r_[np.arange(0, n - 2, 2), n - 2, n - 1]); P, t, T, O, S_, U_, w, n = P[i], t[i], T[i], O[i], S_[i], U_[i], w[i], len(i)
            top = {5: 3, 7: 5, 9: 5, 11: 7}.get(top, top); under = 1
        x = np.sin(np.linspace(-1, 1, top) * PI / 2); u = np.linspace(0, 1, top); ph = self.r.uniform(0, 1); g = 1 - np.abs(np.sin(PI * (u * ridges + ph))) ** .55; g = g * np.sqrt(np.maximum(0, 1 - x ** 2)); under_ = np.array([.55, 0, -.55]) if under == 3 else np.array([0.])
        X = np.concatenate([x, under_]); Zt = np.sqrt(np.maximum(0, 1 - x ** 2)); fade = np.minimum(1, t / .15) * np.minimum(1, (1 - t) / .10); Z = np.concatenate([np.repeat(Zt[None], n, 0) - deep * 1.6 * g[None] * fade[:, None], np.repeat([np.array([-.30, -.42, -.30] if under == 3 else [-.36]) * lerp(1, 2.1, S((thick - .40) / .15))], n, 0)], 1)
        G = P[:, None] + S_[:, None] * (X[None] * w[:, None])[..., None] + U_[:, None] * (Z * (w * thick * 2 * .5 * 1.0)[:, None])[..., None] * 1.0
        A = np.roll(G, -1, 1) - np.roll(G, 1, 1); B = np.gradient(G, axis=0); N = np.cross(A, B); N /= np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-12); C = G - P[:, None]; N *= np.where((N * C).sum(2, keepdims=True).sum() < 0, -1, 1)
        N = N * (1 - soft) + O[:, None] * soft * np.concatenate([np.ones(top), -np.ones(under) * .3])[None, :, None]; N /= np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-9)
        x0, x1 = COLS["lock"]; span = min(1, max(.25, width / .055)); a0 = x0 + 8 + self.r.uniform(0, 1 - span) * (x1 - x0 - 16); a1 = a0 + span * (x1 - x0 - 16); a0, a1 = (a1, a0) if self.r.random() < .5 else (a0, a1); uu = np.concatenate([a0 + (a1 - a0) * u, a0 + (a1 - a0) * np.array([.8, .5, .2] if under == 3 else [.5])]); y0 = self.r.uniform(0, .2)
        sh = col * (root + (1 - root) * np.minimum(1, t * 1.7) ** .8)[:, None] * np.concatenate([1 - .55 * g, [lerp(.42, .80, S((thick - .36) / .18))] * under])[None]; rows = []; m = top + under
        for i in range(n):
            y = min(.985, y0 + (1 - y0) * (v0 + (1 - v0) * t[i])) * H; rows.append([self.vert(G[i, j], N[i, j], (uu[j], y), float(sh[i, j]), tan=T[i]) for j in range(m)])
        for a, b in zip(rows, rows[1:]):
            for j in range(m):
                self.quad(a[j], a[(j + 1) % m], b[(j + 1) % m], b[j])
        return full_

    def lock(self, p, d, length, width, thick=.42, tip=0., belly=.28, point=1.7, col=1., root=.45, soft=.45, roll=0., kids=2, segs=9, deep=.20, ridges=None, spread=1., neck=.30, turn=0., loose=0, **k):
        """A lock with thinner ones riding on it, each ending a little differently."""
        pts = self.path(p, d, length, segs=segs, **k); pts = self.finer(pts, 2) if HD and segs < 13 else pts; flat = not kids and thick < .3
        R = self.r.uniform; S_, U_ = self.shape(pts, width, thick, tip, belly, point, col, root, soft, roll, ridges or max(2, round(width / .013)), deep, (7 if flat else 11) if HD else (5 if flat else 7), neck, turn, 0., 1 if flat or not HD else 3); n = len(pts); t = np.linspace(0, 1, n)[:, None]; Q = np.array(pts)
        for i in range(kids):
            a = ((i + .5) / kids * 2 - 1) * .62 + R(-.15, .15) if kids > 1 else R(-.4, .4); go = (a * .55 + R(-.35, .35)) * spread; e = R(.80, 1.0) if i % 2 else R(.94, 1.06); wd = width * R(.34, .50); prof = np.sin(np.minimum(1, t / .3) * PI / 2)
            q = Q + S_ * width * .5 * (a * prof * (1 - .5 * t) + go * t ** 2.2) + U_ * width * thick * .5 * (.55 * (1 - a * a) * prof * (1 - t) ** .5 + .42 * prof + R(.0, .5) * t ** 2 * spread)
            m = max(5, int(round(n * min(1, e)))); q = q[:m]
            if e > 1:  # reaches a little further, all along its way: one long last step would be a loose thread
                q = q + (q[-1] - q[0]) * (e - 1) * t ** 2
            self.shape(list(q), wd, .55, tip, belly, point, col * R(.90, 1.14), root * 1.05, soft, roll, 2, deep, 5, .3, 0., 0., 1)
        for i in range(loose if HD else 0):  # single hairs
            a, y = R(-.6, .6), R(-1, 1); out = [q + S_[j] * width * (a + y * (j / n) ** 2 * .6) + U_[j] * width * thick * .7 for j, q in enumerate(pts)]; self.card(out, width * .5, "wispy", col * 1.05, .3, roll=R(-.6, .6), root=root, bow=.05)
        return pts

    spike = lock

    def cap(self, col=.55, lift=.0022, line=0.0, fade=.16):
        """The roots: a thin skin of short hair that fades out at the hairline."""
        x0, x1 = COLS["cap"]; n, m = (192, 40) if HD else (56, 12) if LITE else (96, 22); rows = []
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
                kw.setdefault("clear", .004 + .016 * (1 - p / L) + self.r.uniform(0, .004)); self.lock(q - nn * .003, **kw)

    def rows(self, spec, fn, a0=-PI, a1=PI, jit=.25):
        """Locks set in staggered rows like tiles. spec: [(share of the way from crown to hairline, how many)]."""
        for j, (p, n) in enumerate(spec):
            for i in range(n):
                a = lerp(a0, a1, (i + .5 * (j % 2) + .25 + self.r.uniform(-jit, jit)) / n); q, nn = scalp(a, max(.02, p * hairline(a) + self.r.uniform(-.03, .03))); kw = fn(a, p, nn)
                if kw:
                    kw.setdefault("clear", .006 + .014 * (1 - p)); self.lock(q - nn * .004, **kw)

    def coat(self, n, fn, col=.50, p0=.04, p1=.97, a0=-PI, a1=PI, width=.040, length=.07):
        """A dark undercoat, so no scalp shows between the big locks."""
        R = self.r.uniform; self.grow(n, a0, a1, p0, p1, lambda a, p, nn: None if p > .70 and math.cos(a) > .45 else dict(d=tan(nn, fn(a, p, nn)), length=length * R(.85, 1.15), width=width, thick=.16, kids=0, segs=5, col=col, clear=.0030, root=.8, deep=.14, hug=1.47))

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
def at(h, a, p, d, length, width, sink=.004, **k):
    """One lock set by hand. a: around the head, p: share of the way from crown to hairline, d: V(...) added to the way out of the skull, first number how much of that."""
    b, n = scalp(a, p * hairline(a)); k.setdefault("clear", .009); return h.lock(b - n * sink, unit(tan(n, d[1]) * d[2] + n * d[0]), length, width, **k)


def fringe(h, n, length, part=None, width=.030, drop=2.0, tip=0., point=1.7, w=.92, rise=.45, p=(.62, .80), **k):
    """Hair falling into the forehead in two rows, or to both sides of a parting."""
    R = h.r.uniform
    for row in (0, 1):
        m = n - row
        for i in range(m):
            a = lerp(-w, w, (i + .5) / m) + R(-.03, .03); s = a * .45 if part is None else (1 if a > part else -1) * lerp(.95, .55, min(1, abs(a - part)))
            at(h, a, p[row] + R(-.03, .03), (rise, V(s, .9, .0), .8), length * (1.16 if not row else .94) * R(.93, 1.07), width * R(.9, 1.12), **{**dict(tip=tip, point=point, grav=drop, stiff=.48, segs=9, thick=.34, kids=2, clear=.010 - .003 * row, col=1 if row == 0 else .9, soft=.5, aside=0 if part is None else 1 if a > part else -1), **k})


def sidelocks(h, length, n=2, width=.026, out=.30, **k):
    """In front of the ears."""
    for q in (1, -1):
        for i in range(n):
            at(h, q * (.86 + .17 * i), .84 - .05 * i, (.30, V(q * .35, .35, -1), 1), length * (1 - .16 * i) * h.r.uniform(.93, 1.07), width * h.r.uniform(.9, 1.1), **{**dict(grav=2.2, stiff=.52, segs=10, thick=.38, kids=1, clear=.009, flow=V(q * .05, .06, 0)), **k})


def pulled(h, to, rows=((.97, 30), (.74, 24), (.50, 16), (.28, 9)), width=.036, a0=-PI, a1=PI, lift=.0045, puff=.10, neck=.70):
    """Combed flat toward a knot."""
    R = h.r.uniform; h.coat(70, lambda a, p, n: to - (HC + n * .1), .45, a0=a0, a1=a1, width=.034)
    for j, (p, n) in enumerate(rows):
        for i in range(n):
            a = lerp(a0, a1, (i + .5 * (j % 2) + .25 + R(-.15, .15)) / n); b, nn = scalp(a, p * hairline(a)); L = np.linalg.norm(to - b)
            h.lock(b - nn * .003, unit(to - b) + nn * puff, L * 1.12, width * R(.9, 1.1), thick=.30, tip=.42, belly=.35, point=2.2, segs=9, to=to, clear=lift + .0022 * j + R(0, .0015), col=R(.86, 1.02), root=.72, kids=1, soft=.6, neck=neck, deep=.24)


def tail(h, at_, d, n, length, width=.046, spread=.013, grav=1.5, wave=.03, fan=12, **k):
    R = h.r.uniform
    for i in range(n):
        q = TAU * i * .381966; f = math.sqrt((i + .5) / n); x = unit(np.cross(d, V(.2, .1, 1) if abs(d[2]) < .8 else V(1, 0, 0))); y = np.cross(unit(d), x); o = (x * math.cos(q) + y * math.sin(q)) * f * spread
        h.lock(at_ + o * .6, unit(d) + o * fan, length * lerp(1.0, .74, f) * R(.94, 1.04), width * R(.85, 1.1), **{**dict(segs=14, grav=grav, stiff=.5, clear=.018, wave=wave, thick=.46, kids=2, belly=.40, point=1.5, root=.7, neck=.42, col=R(.88, 1.04)), **k})


def fall(h, length, part=0., layers=((.93, 26, .70), (.70, 24, .86), (.44, 18, 1.0), (.18, 9, 1.0)), a0=.66, width=.052, tip=0., point=1.5, wave=.02, crown=.03, front=1., **k):
    """Long hair hanging from the parting, inner layers first."""
    R = h.r.uniform; h.coat(80, lambda a, p, n: comb(a, n, part), .42, width=.040)
    for j, (p, n, c) in enumerate(layers):
        for i in range(n):
            a = lerp(a0 if j < 2 else .30, TAU - (a0 if j < 2 else .30), (i + .5 * (j % 2) + .25 + R(-.2, .2)) / n); b, nn = scalp(a, p * hairline(a)); L = length * lerp(1, .82, j / 3) * R(.92, 1.05) * lerp(1, front, S((math.cos(a) + .05) / .40))
            top = max(0, j - 1)   # the upper layers stand off the skull, so the crown is round and not flat
            h.lock(b - nn * .003, comb(a, nn, part) + nn * (.02 + crown * top), L, width * R(.88, 1.12), **{**dict(segs=15, hug=1.60, grav=3.2, stiff=.68, clear=.005 + .0045 * j + .002 * top, thick=.26 + .04 * top, col=c * R(.93, 1.05), tip=tip, point=point, belly=.42, kids=2, wave=wave, root=.62, soft=.62, neck=.7), **k})


def whorl(h, length, n=12, width=.046, p=.07, **k):
    """The top of the head without a parting: locks that spread from one point and close the crown."""
    R = h.r.uniform
    for j, q in enumerate((p * 2.6, p)):
        for i in range(n):
            a = TAU * (i + .5 * j + R(-.15, .15)) / n
            at(h, a, q, (0, V(math.sin(a), math.cos(a), -.4), 1), (.150 if math.cos(a) > .30 else length * (.6 if math.cos(a) > -.1 else 1)) * R(.95, 1.05), width * R(.9, 1.1), **{**dict(segs=15, hug=1.56, grav=3.4, stiff=.45, clear=.007 + .003 * j, thick=.34, kids=2, belly=.42, soft=.6, root=.75, neck=.7, col=R(.95, 1.05)), **k})


def parting(h, length, width=.034, rows=13, front=.98, slant=.12, **k):
    """Both sides of a middle parting, from the forehead to the crown: closed, with one fine line between them."""
    R = h.r.uniform
    for q in (1, -1):
        for i in range(rows):
            t = i / (rows - 1); p = lerp(front, .10, t); a = .06 + q * lerp(.030, .12, t ** 2)
            at(h, a, p, (.24 - .16 * t, V(q, lerp(slant, -.20, t), -.35 * t), 1), length * lerp(.62, 1, min(1, t * 1.6)) * R(.94, 1.05), width * R(.92, 1.1), **{**dict(sink=-.0045, segs=15, hug=1.56, grav=3.4, stiff=.50, clear=.010 + .003 * t, thick=.30, kids=2, belly=.36, soft=.55, root=.72, neck=.7, col=R(.95, 1.05)), **k})


def spiky(h):
    """Thick wild hair: it grows up and back off the forehead, breaks into points, and the front falls to both sides."""
    h.cap(line=-.02); R = h.r.uniform; h.coat(120, lambda a, p, n: V(.4 * math.sin(a), -.6, -.35), .42, width=.046)
    def f(a, p, n):
        c, x = math.cos(a), math.sin(a)
        if c > .52 and p > .50:
            return None
        return dict(d=n * lerp(.62, .50, p) + V(.50 * x, -.62 + .30 * max(0, c), .62 - 1.12 * p), length=lerp(.138, .112, p) * R(.84, 1.16), width=lerp(.060, .044, p) * R(.92, 1.10), root=lerp(.72, .58, p), grav=lerp(.10, 1.0, p), stiff=.42, flow=V(R(-.14, .14) + .16 * x, -.10, 0), clear=.010 + .006 * (1 - p), thick=.54, kids=2, segs=8, point=1.32, belly=.30)
    h.rows([(.94, 16), (.75, 14), (.56, 12), (.37, 10), (.19, 7), (.05, 4)], f)
    for a, p, l, w, s in ((-.98, .60, .150, .036, -1), (-.74, .54, .158, .040, -1), (-.48, .48, .160, .042, -1), (-.24, .45, .150, .038, -.7), (-.02, .43, .168, .040, .35), (.24, .45, .160, .042, .8), (.50, .49, .165, .042, 1), (.76, .55, .158, .040, 1), (.98, .62, .145, .036, 1)):
        at(h, a, p, (.80, V(.48 * s, .80, .22), .85), l * R(.95, 1.05), w, grav=2.05, stiff=.47, flow=V(.05 * s, .02, 0), segs=11, clear=.013, thick=.44, kids=2, belly=.36, point=1.38, root=.62)
    for a, l in ((-.36, .098), (.10, .092), (.38, .100)):  # shorter ones between them
        at(h, a, .66, (.70, V(.40 * (1 if a > -.1 else -1), .85, .05), .8), l, .028, grav=2.0, stiff=.47, segs=8, clear=.008, thick=.38, kids=1, point=1.4)
    sidelocks(h, .112, 1, .022, grav=1.5)


def crop(h):
    """Short and textured: pushed forward on top, close at the sides."""
    h.cap(.62); R = h.r.uniform
    h.rows([(.97, 34), (.88, 34), (.78, 32), (.67, 28), (.55, 24), (.43, 18), (.31, 12)], lambda a, p, n: None if math.cos(a) > .55 else dict(d=tan(n, V(.10 * math.sin(a), -.30, -1)) + n * .16, length=(.040 if math.cos(a) > -.35 or p < .8 else .024) * R(.9, 1.15), width=.024, segs=4, thick=.26, kids=1, col=.80, clear=.002, hug=1.47, root=.6))
    h.rows([(.90, 20), (.72, 26), (.55, 22), (.36, 16), (.18, 9), (.05, 4)], lambda a, p, n: None if p > (.6 if math.cos(a) > .1 else .42) and math.cos(a) < .45 else dict(d=tan(n, V(.35 + R(-.35, .35), .95 if math.cos(a) > -.5 else .25, 0)) + n * lerp(.95, .55, p), length=R(.046, .062), width=R(.024, .030), segs=5, grav=.8, stiff=.42, clear=.004, thick=.60, kids=1, col=R(.9, 1.05)))


def swept(h):
    """Combed back off the forehead in long strands that flick out in the neck."""
    h.cap(line=-.03); R = h.r.uniform; h.coat(80, lambda a, p, n: V(.15 * math.sin(a), -1, .05), width=.036)
    def f(a, p, n):
        c, x = math.cos(a), math.sin(a)
        return dict(d=tan(n, V(.22 * x, -1, .16 if c > 0 else -.6)) + n * (.40 if p > .85 and c > .3 else .05), length=lerp(.17, .30, p) * R(.92, 1.08) if c > -.2 else .135 * R(.9, 1.15), width=R(.036, .046), thick=.40, segs=12, hug=1.60 if c > -.2 else 1.52, grav=1.5, stiff=.42, flow=V(.10 * x, -.10, 0), clear=.007 + .010 * (1 - p) + (.012 if p > .85 and c > .3 else 0), kids=2, belly=.36, point=1.5, root=.55)
    h.rows([(.95, 26), (.72, 20), (.48, 14), (.24, 8)], f, .62, TAU - .62)
    for j, (p, l) in enumerate(((.90, .165), (.70, .200), (.48, .230), (.24, .250))):  # the front rises off the forehead and rolls back in one wave
        for i in range(9 - j):
            a = lerp(-.74, .74, (i + .5) / (9 - j)) + R(-.03, .03); at(h, a, p, (1.05 - .20 * j, V(.42 * math.sin(a) + .10, -.55 - .12 * j, .85 - .15 * j), 1), l * R(.94, 1.08), .046 * R(.92, 1.08), grav=.95, stiff=.46, flow=V(.10 * math.sin(a), -.42, -.05), segs=12, clear=.010 + .004 * j, thick=.44, kids=2, belly=.34, point=1.45, root=.60)
    for a, l in ((.30, .185), (.46, .150)):
        at(h, a, .86, (.95, V(.55, .75, .35), .8), l, .022, grav=2.6, stiff=.46, segs=11, clear=.014, thick=.42, kids=1)


def veil(h):
    """A heavy bang falls over one eye, everything else is thrown back in short sharp points."""
    h.cap(line=-.02); R = h.r.uniform; h.coat(100, lambda a, p, n: V(.45 if math.cos(a) > .2 else .15 * math.sin(a), -.7 if math.cos(a) < .4 else .2, -.4), .36, width=.042)
    def back(a, p, n):
        x = math.sin(a); return dict(d=n * lerp(.62, .50, p) + V(.30 * x, -.85, .52 - 1.05 * p), length=lerp(.165, .118, p) * R(.86, 1.14), width=lerp(.054, .040, p) * R(.92, 1.08), grav=lerp(.15, 1.05, p), stiff=.42, flow=V(.10 * x + R(-.12, .12), -.12, 0), segs=8, clear=.010 + .006 * (1 - p), thick=.50, kids=2, belly=.28, point=1.3, loose=1 if R(0, 1) < .25 else 0)
    h.rows([(.94, 15), (.74, 13), (.54, 11), (.34, 8), (.14, 5)], back, .98, TAU - .98)
    for a, p, l, w in ((-.50, .52, .200, .044), (-.34, .44, .222, .050), (-.16, .38, .240, .052), (.02, .36, .252, .054), (.20, .40, .255, .052), (.38, .46, .250, .050), (.58, .52, .235, .046), (.80, .60, .215, .040)):  # the veil, all from one parting
        at(h, a, p, (.52, V(.62 - .50 * a, .95, .05), .95), l * R(.96, 1.04), w, grav=2.7, stiff=.52, flow=V(.035 - .05 * a, .10, 0), segs=14, clear=.013 + .003 * (a > 0), thick=.40, kids=2, belly=.40, point=1.7, soft=.5)
    for a, p, l, w in ((-.34, .74, .140, .032), (-.14, .76, .160, .034), (.08, .74, .175, .036), (.30, .76, .165, .034)):
        at(h, a, p, (.55, V(.50, .85, .0), .9), l, w, grav=2.4, stiff=.48, segs=11, clear=.009, thick=.36, kids=2)
    for a, p, l, w in ((-.62, .46, .125, .040), (-.70, .64, .120, .036), (-.62, .84, .100, .030), (-.84, .52, .140, .040), (-.92, .72, .135, .036), (-.84, .90, .115, .030), (-1.08, .62, .140, .038), (-1.12, .84, .125, .032)):  # and the short side
        at(h, a, p, (.62, V(-.70, -.15, .10), .9), l, w, grav=1.7, stiff=.46, segs=9, clear=.012, thick=.44, kids=2)
    for a, p, l, w in ((-.44, .58, .150, .040), (-.50, .70, .140, .038), (-.40, .82, .120, .032), (-.54, .84, .110, .030)):  # closes the forehead between the veil and the short side
        at(h, a, p, (.50, V(-.35, .55, .05), .9), l, w, grav=2.2, stiff=.48, segs=10, clear=.010, thick=.38, kids=2)
    sidelocks(h, .150, 1, .026, grav=2.0); temples(h)


def thorn(h):
    """Jagged layers down to the collar, one long point between the eyes."""
    h.cap(line=-.02); R = h.r.uniform; h.coat(110, lambda a, p, n: comb(a, n, 0, -.45, -.5), .38, width=.044)
    def f(a, p, n):
        c, x = math.cos(a), math.sin(a)
        if c > .50 and p > .55:
            return None
        return dict(d=n * lerp(.95, .42, p) + V(.62 * x, -.42 - .10 * p, .42 - 1.10 * p), length=lerp(.150, .195, p) * R(.82, 1.16), width=lerp(.062, .044, p) * R(.92, 1.08), grav=lerp(.55, 1.05, p), stiff=.42, flow=V(.26 * x + R(-.12, .12), -.10, .10 * p), segs=10, clear=.012 + .008 * (1 - p), thick=.54, kids=2, belly=.27, point=1.28, col=lerp(1.02, .82, p), loose=1 if R(0, 1) < .3 else 0)
    h.rows([(.95, 17), (.76, 15), (.56, 13), (.36, 10), (.16, 6)], f)
    for a, l, w in ((-.88, .190, .036), (-.62, .150, .040), (-.36, .120, .038), (-.03, .172, .036), (.30, .118, .038), (.58, .155, .040), (.86, .195, .036)):
        at(h, a, .64, (.78, V(.62 * a, .85, .15), .8), l, w, grav=2.0, stiff=.47, segs=10, clear=.013, thick=.46, kids=2, point=1.35)
    sidelocks(h, .185, 1, .028, grav=1.7)


def ronin(h):
    """Long, tied low in the neck, and the front has already come loose."""
    h.cap(line=-.03); R = h.r.uniform; k = HC + V(0, -.112, -.060); pulled(h, k, puff=.20, lift=.007); ax = V(0, -.55, -1); h.tie(k + V(0, -.010, -.008), ax, .0165, .012); tail(h, k + V(0, -.014, -.020), ax, 13, .46, .050, .012, 1.6, .05)
    for a, l, w in ((-.52, .110, .032), (-.26, .125, .034), (.02, .140, .034), (.30, .120, .034), (.56, .110, .032)):  # short ones across the forehead
        at(h, a, .80, (.72, V(.55 * a + .12, .95, .15), .8), l, w, grav=2.2, stiff=.47, segs=9, clear=.010, thick=.42, kids=2, point=1.4)
    for a, l, w in ((-.92, .270, .036), (-.72, .245, .040), (-.50, .215, .040), (-.26, .175, .034), (.24, .180, .034), (.48, .225, .040), (.70, .255, .040), (.92, .275, .036)):
        at(h, a, .62, (.80, V(.95 * (1 if a > -.0 else -1), .55, .30), .8), l, w, grav=2.35, stiff=.47, segs=13, clear=.013, thick=.42, kids=2, wave=.035, point=1.5)
    for q in (1, -1):
        at(h, q * 1.02, .82, (.45, V(q * .4, .25, -.8), 1), .30, .026, grav=2.2, stiff=.50, segs=14, clear=.012, thick=.38, kids=1, wave=.05)
    h.rows([(.30, 7), (.12, 5)], lambda a, p, n: dict(d=n * .55 + V(.3 * math.sin(a), -.9, .5), length=R(.07, .10), width=R(.026, .034), grav=.5, stiff=.42, segs=6, clear=.012, thick=.5, kids=1))


def long(h):
    """Parted in the middle, smooth and heavy down to the waist."""
    h.cap(line=.01); fall(h, .54, .06, a0=.13); parting(h, .50)
    for q in (1, -1):
        for i, (a, l) in enumerate(((.20, .30), (.42, .34), (.64, .38))):
            at(h, .06 + q * a, .50 + .12 * i, (.36, V(q, .55, .0), .9), l, .036, grav=3.0, stiff=.56, segs=14, hug=1.57, clear=.014, thick=.32, kids=2, belly=.4, soft=.55)


def ponytail(h):
    h.cap(line=-.05); k = HC + V(0, -.106, .078); pulled(h, k); ax = V(0, -1, .62); h.tie(k + V(0, -.010, .006), ax, .0185, .009); tail(h, k + V(0, -.014, .008), ax, 15, .50, .050, .015, 1.45)
    for a, l, w in ((-.62, .205, .030), (-.34, .175, .034), (-.06, .150, .032), (.22, .120, .026)):  # bangs to one side
        at(h, a, .82, (.75, V(-.9 if a < .1 else .8, .8, .2), .8), l, w, grav=2.2, stiff=.50, segs=10, clear=.011, thick=.38, kids=2)
    sidelocks(h, .17, 1, .024)


def topknot(h):
    h.cap(line=-.05); k = HC + V(0, -.052, .110); pulled(h, k); ax = V(0, -.45, 1); h.tie(k + V(0, -.003, .008), ax, .0165, .011); tail(h, k + V(0, -.007, .016), ax, 13, .165, .046, .011, .9, .0, 15, segs=8, point=1.3)
    sidelocks(h, .17, 1, .022); at(h, .10, .90, (.9, V(.8, .5, .2), .7), .125, .017, grav=2.2, stiff=.48, segs=9, kids=1)


def bob(h):
    """Rounded, ending on one line at the jaw, turned in at the tips."""
    h.cap(line=-.02); R = h.r.uniform; h.coat(80, lambda a, p, n: comb(a, n, 0), .42, width=.040)
    for j, (p, n, c) in enumerate(((.92, 26, .66), (.70, 26, .82), (.46, 22, 1.0), (.20, 11, 1.0))):
        for i in range(n):
            a0 = .74 if j < 2 else .40; a = lerp(a0, TAU - a0, (i + .5 * (j % 2) + .25 + R(-.15, .15)) / n); b, nn = scalp(a, p * hairline(a)); L = (b[2] - 1.478) * 1.02 + .050 * (1 - p) + .012 * j
            h.lock(b - nn * .003, comb(a, nn, 0, side=.6) + nn * .03, max(.05, L) * R(.97, 1.03), .046 * R(.9, 1.1), segs=11, hug=1.63, grav=2.3, stiff=.56, clear=.006 + .0055 * j, thick=.30, col=c * R(.94, 1.05), tip=.42, point=3.2, belly=.5, kids=2, root=.6, soft=.62, neck=.7, spread=.5)
    fringe(h, 7, .100, None, .032, 2.1, tip=.20, point=2.6); sidelocks(h, .150, 2, .030, tip=.3, point=3)


def twintails(h):
    h.cap(line=-.03); R = h.r.uniform
    for q in (1, -1):
        k = HC + V(q * .084, -.048, .052); lo, hi = (.03, PI) if q > 0 else (-PI, -.03); pulled(h, k, ((.97, 17), (.74, 14), (.50, 10), (.28, 6)), .036, lo, hi, .005, .22)
        ax = V(q, -.40, .30); h.tie(k + V(q * .009, -.005, .003), ax, .0165, .008); tail(h, k + V(q * .015, -.009, .005), ax, 12, .48, .050, .013, 2.9)
    fringe(h, 6, .108, None, .033, 2.0); sidelocks(h, .20, 2, .026)


def mane(h):
    """A wild mane: heavy strands thrown back from the face and down to the shoulder blades."""
    h.cap(line=-.02); R = h.r.uniform; h.coat(90, lambda a, p, n: comb(a, n, 0, -.6, -.5), .42, width=.042)
    def f(a, p, n):
        c, x = math.cos(a), math.sin(a)
        if c > .45 and p > .62:
            return None
        return dict(d=comb(a, n, 0, -.95, -.10) * .9 + n * lerp(.55, .30, p) + V(.22 * x, 0, .05), length=lerp(.44, .30, p) * R(.84, 1.10), width=R(.056, .070), grav=lerp(2.1, 2.2, p), stiff=.46, flow=V(.20 * x + R(-.14, .14), -.22, 0), wave=.05, segs=12, clear=.012 + .010 * (1 - p), thick=.52, kids=3, belly=.30, point=1.35, col=lerp(1.0, .82, p), loose=1 if R(0, 1) < .3 else 0)
    h.rows([(.94, 15), (.72, 14), (.50, 12), (.28, 8), (.09, 5)], f)
    for a, l, w in ((-.80, .23, .038), (-.50, .20, .042), (-.20, .17, .040), (.12, .19, .042), (.44, .22, .040), (.76, .25, .038)):
        at(h, a, .72, (.62, V(.9 * (1 if a > 0 else -1), .45, .25), .8), l, w, grav=2.4, stiff=.47, segs=11, clear=.014, thick=.46, kids=2, wave=.03)
    sidelocks(h, .23, 2, .030, wave=.04)


def braid(h):
    h.cap(line=-.04); k = HC + V(0, -.100, -.018); pulled(h, k); n = 17
    for i in range(n):  # three strands plaited down the back
        t = i / n; c = k + V(0, -.024 - .040 * math.sin(min(1, t * 2) * PI / 2), -.028 * i); w = .033 * (1 - .42 * t)
        for q in (1, -1):
            a, b = c + V(q * w * .98, .002, .026), c + V(-q * w * .22, -.012, -.024); pts = [a, lerp(a, b, .25) + V(q * w * .26, -.008, .001), lerp(a, b, .5) + V(q * w * .22, -.014, 0), lerp(a, b, .75) + V(q * w * .05, -.012, -.001), b]
            h.shape(h.finer(pts, 3 if HD else 2), w * 1.18, .78, .30, .45, 2.2, h.r.uniform(.88, 1.06), .62, .30, 0, 3, .24, 13 if HD else 7, .35)
    e = k + V(0, -.064, -.028 * n); h.tie(e, V(0, 0, 1), .013, .009); tail(h, e + V(0, 0, -.006), V(0, -.1, -1), 5, .105, .030, .005, 1, segs=6)
    fringe(h, 5, .165, .22, .032, 2.1, w=.80); sidelocks(h, .21, 1, .026)


def shaved(h):
    h.cap(.42, .0014, .02)


def raven(h):
    """Spikes swept up and back behind the crown, two long bangs that frame the face."""
    h.cap(line=-.02); R = h.r.uniform; h.coat(90, lambda a, p, n: V(.15 * math.sin(a), -.8 if math.cos(a) < .5 else .3, -.35))
    def f(a, p, n):
        x = math.sin(a); return dict(d=n * .62 + V(.38 * x, -.80, .80 - .95 * p), length=lerp(.190, .100, p ** 1.2) * R(.90, 1.08), width=lerp(.062, .044, p) * R(.92, 1.08), grav=lerp(-.35, .35, p), stiff=.40, flow=V(.10 * x, -.05, .10), clear=.010, thick=.58, kids=2, segs=7, point=1.35, belly=.28)
    h.rows([(.93, 11), (.72, 10), (.50, 9), (.28, 7), (.10, 4)], f, 1.12, TAU - 1.12)
    h.rows([(.55, 6), (.32, 5)], lambda a, p, n: dict(d=tan(n, V(.9 * (1 if a > 0 else -1), -.20, .1)) + n * .45, length=R(.115, .140), width=R(.042, .050), grav=1.1, stiff=.42, clear=.014, thick=.42, kids=2, segs=8, soft=.55), -1.25, 1.25)
    for q in (1, -1):
        for i, (a, p, l, w) in enumerate(((.10, .60, .165, .032), (.24, .52, .205, .038), (.42, .58, .225, .040), (.62, .56, .225, .040), (.84, .64, .200, .036), (1.05, .74, .165, .032))):
            at(h, q * a, p, (.55, V(q * .66, .80, .05), .85), l, w, grav=2.1, stiff=.50, flow=V(-q * .10, .10, 0), segs=12, clear=.013 + .002 * (i % 2), thick=.42, point=1.6, kids=2, belly=.34, soft=.55, aside=q)


def undercut(h):
    """Shaved sides, a thick top thrown to one side."""
    h.cap(.42, .0014, .01); R = h.r.uniform; h.grow(60, -1.25, 1.25, .04, .74, lambda a, p, n: dict(d=tan(n, V(.95, -.25, 0)) + n * .16, length=R(.060, .080), width=.036, thick=.22, kids=0, segs=5, col=.5, clear=.004, root=.8))
    h.rows([(.80, 9), (.58, 9), (.34, 7), (.12, 5)], lambda a, p, n: dict(d=n * .72 + V(.90, -.18 + .45 * p, .35), length=lerp(.135, .185, p) * R(.92, 1.08), width=R(.044, .054), grav=1.75, stiff=.44, flow=V(.30, -.10 + .15 * p, 0), segs=10, clear=.014 + .016 * (1 - p), thick=.50, soft=.5, kids=2, point=1.5, belly=.36), -1.15, 1.05)
    h.rows([(.42, 9), (.22, 6)], lambda a, p, n: dict(d=tan(n, V(.45, -.8, 0)) + n * .30, length=R(.080, .105), width=.042, segs=8, grav=1.5, stiff=.45, clear=.012, thick=.42, kids=1), 1.3, TAU - 1.3)


def flame(h):
    """Everything rises like a fire."""
    h.cap(line=-.02); R = h.r.uniform; h.coat(90, lambda a, p, n: V(.05, -.2, 1))
    h.rows([(.96, 19), (.76, 17), (.54, 13), (.32, 9), (.12, 5)], lambda a, p, n: dict(d=n * (1.0 if p > .4 else .60) + V(.12 * math.sin(a), -.16, .45), length=lerp(.230, .115, p) * R(.88, 1.12), width=lerp(.062, .044, p) * R(.92, 1.08), grav=-1.35, stiff=.44, flow=V(R(-.25, .25) - .12 * math.sin(a), -.14, 0), segs=9, clear=.010, thick=.56, wave=.07, point=1.25, belly=.26, kids=2, loose=1 if R(0, 1) < .25 else 0))
    for a, l in ((-.55, .100), (-.16, .118), (.24, .100), (.60, .094)):
        at(h, a, .92, (.80, V(.7 * a, .10, 1.4), .9), l * .8, .028, grav=-.6, stiff=.44, segs=7, clear=.008, thick=.46, kids=1)


def ringlet(h, p, d, length, turns, r, w, col=1., tip=.12, fine=5, **k):
    """A corkscrew curl around a falling line."""
    pts = h.finer(h.path(p, d, length, segs=8, **k), fine if HD else min(3, fine)); n = len(pts); ph = h.r.uniform(0, TAU); s = 1 if h.r.random() < .5 else -1; out = []
    for i, q in enumerate(pts):
        t = i / (n - 1); T = unit(pts[min(n - 1, i + 1)] - pts[max(0, i - 1)]); x = unit(np.cross(T, V(1, .2, .1))); y = np.cross(T, x); a = ph + s * turns * TAU * t; g = r * min(1, t * 5) * (1 - .35 * t); out.append(q + (x * math.cos(a) + y * math.sin(a)) * g)
    h.shape(out, w, .72, tip, .3, 1.8, col, .55, .30, 0, 2, .18, 7 if HD else 5, .6)


def curly(h, rows, length, width, grav, front=.7, out=.85):
    """Locks that leave the head and wind themselves up, neighbours in opposite directions."""
    R = h.r.uniform
    for j, (p, n) in enumerate(rows):
        for i in range(n):
            a = TAU * (i + .5 * (j % 2) + R(-.22, .22)) / n; near = math.cos(a) > .5 and p > .78
            at(h, a, max(.02, p), (out * lerp(.30, 1, min(1, p * 1.5)), V(lerp(.9, .25, p) * math.sin(a) + R(-.3, .3), lerp(.8, .1, p) * math.cos(a) - .12, .05 - .3 * p), .8), length * R(.86, 1.14) * (front if near else .62 if math.cos(a) < -.3 and p > .75 else 1), width * R(.88, 1.12), curl=R(.30, .52) * (1 if (i + j) % 2 else -1), wave=.16, grav=(grav + .7 * max(0, 1 - 1.6 * p)) * R(.8, 1.25), stiff=.42, segs=11, clear=.010 + .003 * (j % 2), thick=.58, kids=2, point=1.2, belly=.34, root=.62, soft=.5, col=R(.86, 1.06))


def temples(h, length=.070, width=.030, up=.0, back=1.0):
    """Short hair combed back over the ears, where the big locks leave the skin bare."""
    R = h.r.uniform
    for q in (1, -1):
        for a, p in ((.72, .90), (.84, .78), (.90, .93), (1.02, .82), (1.08, .95), (1.20, .86), (1.26, .72), (1.36, .92), (1.44, .78)):
            at(h, q * a, p, (.22, V(q * .15, -back, up - .15), 1), length * R(.88, 1.14), width * R(.9, 1.1), grav=.6, stiff=.42, segs=7, clear=.006, thick=.36, kids=2, point=1.4, col=.92, root=.6)


def curls(h):
    """Loose curls, each one turning its own way."""
    h.cap(.62); R = h.r.uniform; h.coat(110, lambda a, p, n: V(.4 * math.sin(a), -.4, -.6), .46, width=.042); curly(h, ((.95, 26), (.80, 25), (.62, 21), (.44, 16), (.26, 11), (.09, 6)), .118, .031, 1.15, front=.62)
    for i, a in enumerate((-.66, -.38, -.10, .20, .50)):
        at(h, a, .80, (.85, V(.7 * a, .8, .15), .8), R(.095, .125), .027, curl=(.42, -.46)[i % 2], grav=1.7, stiff=.46, segs=11, clear=.012, thick=.56, kids=1, point=1.25, belly=.32)
    sidelocks(h, .115, 2, .023, curl=.34)


def halfup(h):
    """The upper half tied behind the crown, the rest long."""
    h.cap(line=-.03); k = HC + V(0, -.094, .092); fall(h, .50, 0., ((.93, 26, .72), (.72, 22, .92)), .95)
    pulled(h, k, ((.97, 13), (.76, 13)), .036, -1.10, 1.10, .008); pulled(h, k, ((.60, 30), (.40, 18), (.20, 8)), .038, -PI, PI, .006, .10, .10)
    ax = V(0, -1, .35); h.tie(k + V(0, -.008, .004), ax, .0175, .008); tail(h, k + V(0, -.014, .004), V(0, -.7, .10), 11, .40, .044, .011, 2.6)
    for q in (1, -1):
        for a, p, l, w in ((.18, .86, .20, .026), (.42, .84, .27, .030), (.80, .84, .33, .030)):
            at(h, q * a, p, (.30, V(q * .9, .50, .1), .9), l, w, grav=2.8, stiff=.50, segs=12, clear=.012, thick=.38, kids=1)


def princess(h):
    """Straight-cut bangs and cheek locks over long, smooth hair."""
    h.cap(line=-.02); fall(h, .60, 0., wave=.008, tip=.30, point=3.0, a0=.90, front=.42); whorl(h, .60, tip=.30, point=3.0)
    fringe(h, 9, .094, None, .028, 1.9, tip=.55, point=5.0, w=.86, rise=.26, p=(.56, .74), spread=.35, thick=.28)
    for q in (1, -1):
        for a, p in ((.86, .66), (1.04, .74), (1.20, .82)):
            at(h, q * a, p, (.24, V(q * .30, .30, -1), 1), .172 - .012 * (a - .86) * 5, .032, tip=.60, point=6.0, grav=2.6, stiff=.6, segs=10, clear=.013, thick=.30, kids=2, spread=.3)


def wolfcut(h):
    """Shaggy layers, short on top and long in the neck."""
    h.cap(line=-.02); R = h.r.uniform; h.coat(90, lambda a, p, n: comb(a, n, 0, -.45, -.7), .42, width=.040)
    def f(a, p, n):
        x, c = math.sin(a), math.cos(a)
        if c > .35 and p > .6:
            return None
        return dict(d=comb(a, n, 0, -.45, -.55) * .9 + n * lerp(.85, .22, p) + V(.30 * x, 0, .10), length=lerp(.150, .235, p) * R(.88, 1.12), width=lerp(.056, .042, p) * R(.9, 1.1), grav=lerp(2.0, 2.4, p), stiff=.48, flow=V(.40 * x, -.16, 0), segs=10, clear=.008 + .012 * (1 - p), thick=.48, kids=2, point=1.4, belly=.32, col=lerp(1.02, .78, p))
    h.rows([(.95, 22), (.76, 20), (.54, 15), (.32, 10), (.11, 5)], f)
    for i, (a, l) in enumerate(((-.92, .185), (-.68, .158), (-.42, .135), (-.16, .122), (.10, .122), (.36, .135), (.64, .160), (.90, .188))):
        at(h, a, .56 + .10 * (i % 2), (.60, V(.85 * a + .15 * (1 if a > 0 else -1), .85, .05), .8), l, .033, grav=2.1, stiff=.48, segs=10, clear=.012, thick=.42, kids=2, flow=V(.10 * a, 0, 0))
    sidelocks(h, .20, 2, .028, flow=V(0, .02, 0))


def dreads(h):
    """Thick ropes gathered at the back, a few hanging free."""
    h.cap(.62, line=-.01); R = h.r.uniform; k = HC + V(0, -.112, .040)
    def rope(p, d, L, w, **q):
        pts = h.finer(h.path(p, d, L, segs=12, **q), 3 if HD else 2); h.shape(pts, w, 1.0, .62, .12, 5, R(.80, 1.08), .75, .25, 0, 3, .30, 9 if HD else 5, .85, turn=L * 95)
    for j, (p, n) in enumerate(((.96, 24), (.76, 20), (.55, 15), (.34, 10), (.14, 5))):
        for i in range(n):
            a = TAU * (i + .5 * (j % 2)) / n; b, nn = scalp(a, p * hairline(a)); rope(b - nn * .002, unit(k - b) + nn * .30, np.linalg.norm(k - b) * 1.10, .0195, to=k, clear=.008 + .002 * j)
    h.tie(k + V(0, -.014, 0), V(0, -1, .1), .030, .013)
    for i in range(20):
        q, f = i * 2.39996, math.sqrt((i + .5) / 20); rope(k + V(math.cos(q) * f * .018, -.018, math.sin(q) * f * .018), V(math.cos(q) * f * .6, -1, math.sin(q) * f * .6 + .1), R(.27, .38), .0205, grav=2.0, stiff=.5, clear=.022, wave=.02)
    for q in (1, -1):
        for i in range(3):
            b, n = scalp(q * (.62 + .16 * i), .93 * hairline(q * (.62 + .16 * i))); rope(b, n * .5 + V(q * .3, .2, -.4), R(.17, .23), .0165, grav=2.4, stiff=.55, clear=.011)


def buns(h):
    h.cap(line=-.03); R = h.r.uniform
    for q in (1, -1):
        k = HC + V(q * .066, -.036, .094); pulled(h, k, ((.97, 17), (.74, 14), (.50, 10), (.28, 5)), .036, *((.03, PI) if q > 0 else (-PI, -.03)))
        ax = unit(V(q * .55, -.25, .85)); x = unit(np.cross(ax, [0, 1, .2])); y = np.cross(ax, x); c = k + ax * .020
        for i in range(13):  # hair wound into a ball
            b0 = i * 2.39996; z0 = lerp(-.70, .45, (i % 7) / 6); r = .034 if i < 7 else .036; m = 14 if HD else 9
            pts = [c + (x * math.cos(b0 + t * 3.4) + y * math.sin(b0 + t * 3.4)) * r * math.sqrt(max(.03, 1 - min(.97, abs(z0 + .30 * t)) ** 2)) + ax * r * (z0 + .30 * t) for t in [j / m for j in range(m + 1)]]
            h.shape(pts, .027, .40, .45, .4, 2.5, R(.86, 1.05), .80, .15, 0, 3, .24, 9 if HD else 5, .5, 0., 0., 1)
        h.shape([c + ax * z * .036 for z in np.linspace(-1, 1, 11)], .074, 1.05, 0., .5, 2., .62, .9, .2, 0, 7, .10, 13, .02)
        h.tie(k + ax * .003, ax, .0275, .0065)
        at(h, q * .10, .80, (.4, V(q * .2, -1, .2), 1), .05, .02, kids=0, to=None)
    fringe(h, 7, .108, .05, .030, 2.0); sidelocks(h, .22, 1, .026)


def spikytail(h):
    """Pulled up tight into a high tail that fans out like a brush."""
    h.cap(line=-.05); k = HC + V(0, -.074, .104); pulled(h, k); ax = unit(V(0, -.75, 1)); h.tie(k + V(0, -.007, .008), ax, .0185, .011); R = h.r.uniform; x, y = V(1, 0, 0), unit(np.cross(ax, V(1, 0, 0)))
    for i in range(19):
        q, f = i * 2.39996, math.sqrt((i + .5) / 19); o = x * math.cos(q) + y * math.sin(q); h.lock(k + ax * .016 + o * f * .008, ax + o * f * 1.15, lerp(.180, .125, f) * R(.92, 1.08), R(.044, .054), segs=8, grav=.60, stiff=.4, clear=.018, thick=.56, belly=.36, point=1.3, kids=2, root=.6, neck=.40)
    for a, l in ((-.40, .120), (.05, .100), (.46, .115)):
        at(h, a, .88, (.95, V(1.0 * a, .5, .3), .7), l, .020, grav=2.0, stiff=.46, segs=9, kids=1)
    sidelocks(h, .12, 1, .022)


def gust(h):
    """Thick hair that stands up and leans to one side, as if the wind never stopped."""
    h.cap(line=-.02); R = h.r.uniform; h.coat(90, lambda a, p, n: V(.7, -.35, .35))
    h.rows([(.95, 18), (.75, 16), (.53, 12), (.31, 9), (.11, 5)], lambda a, p, n: dict(d=n * lerp(.60, .55, p) + V(.78, -.24, lerp(.95, .35, p) if math.cos(a) > -.6 else .05), length=lerp(.200, .105, p) * R(.90, 1.10), width=lerp(.062, .044, p) * R(.92, 1.08), grav=lerp(-.1, .25, p), stiff=.42, flow=V(.32, -.06, 0), clear=.010, thick=.58, kids=2, segs=8, point=1.35, belly=.28, loose=1 if R(0, 1) < .25 else 0))
    for a, l in ((-.70, .115), (-.42, .130), (-.12, .128), (.20, .112)):
        at(h, a, .84, (.85, V(1.0, .45, .35), .8), l, .032, grav=1.6, stiff=.44, segs=9, clear=.012, thick=.46, kids=2)
    sidelocks(h, .085, 1, .024); temples(h, .078, .032, .35)


def mohawk(h):
    """A tall crest from the forehead to the neck, shaved at the sides."""
    h.cap(.42, .0014, .01); R = h.r.uniform
    for lay, N in ((0, 17), (1, 15), (2, 15)):
        for i in range(N):
            t = (i + .5) / N; a, p = (0, lerp(.90, 0, t * 2.4)) if t < .4167 else (PI, lerp(0, 1.72, (t - .4167) / .5833)); b, n = scalp(a, p); x = (0, .017, -.017)[lay]; mid = 1 - abs(t - .36) * 1.10
            h.lock(b + V(x, 0, 0) - n * .004, n + V(x * 9, -.34, .12), .165 * max(.46, mid) * R(.92, 1.08) * (1 if not lay else .80), .054 * max(.62, mid), grav=.05, stiff=.4, segs=7, clear=.004, thick=.55, col=1 if not lay else .84, point=1.3, kids=2, belly=.28)



# ---------- the second book of cuts ----------
def curtain(h, a0, a1, n, length, p=(.55, .80), side=1, width=.036, rise=.24, drop=3.0, tip=0., point=1.6, open=True, **k):
    """Hair thrown from one parting across the forehead: the first lock short, the last one long."""
    R = h.r.uniform; L = length if isinstance(length, tuple) else (length, length)
    for row in (0, 1):
        m = n - row
        for i in range(m):
            t = (i + .5) / m; a = lerp(a0, a1, t); at(h, a, p[row] + R(-.03, .03), (rise, V(side * lerp(.85, .35, t), .95, .05 - .5 * max(0, .5 - rise)), .85), lerp(L[0], L[1], t) * (1.1 if not row else .95) * R(.94, 1.06), width * R(.9, 1.1), **{**dict(grav=drop, stiff=.50, segs=13, clear=.013 - .004 * row, thick=.38, kids=2, tip=tip, point=point, soft=.52, aside=side if open else 0, col=1 if not row else .9), **k})


def dome(h, length, n=13, width=.050, **k):
    """The top of the head, standing a little off the skull so that it is round."""
    whorl(h, length, n, width, **{**dict(clear=.021, thick=.42), **k})


def shell(h, end=1.478, layers=((.92, 26, .66), (.70, 26, .82), (.46, 22, 1.0), (.20, 11, 1.0)), flare=0., out=.0, a0=(.74, .40), width=.046, tip=.42, point=3.2, part=0., fall_=2.3, wave=0., jag=.03, **k):
    """A closed helmet of hair that ends on one line. flare: how far the tips turn outward."""
    R = h.r.uniform; h.coat(80, lambda a, p, n: comb(a, n, part), .42, width=.040, p1=.78)
    for j, (p, n, c) in enumerate(layers):
        for i in range(n):
            q = a0[0] if j < 2 else a0[1]; a = lerp(q, TAU - q, (i + .5 * (j % 2) + .25 + R(-.15, .15)) / n); b, nn = scalp(a, p * hairline(a)); L = (b[2] - end) * 1.02 + .050 * (1 - p) + .012 * j + abs(flare) * .05
            if L < .035:
                continue
            h.lock(b - nn * .003, comb(a, nn, part, side=.6) + nn * (.03 + out), L * R(1 - jag, 1 + jag), width * R(.9, 1.1), **{**dict(segs=13, hug=1.63, grav=fall_, stiff=.56, clear=.007 + .0065 * j, thick=.30, col=c * R(.94, 1.05), tip=tip, point=point, belly=.5, kids=2, root=.6, soft=.62, neck=.7, spread=.5, wave=wave, flow=V(math.sin(a), -math.cos(a) * -1 if math.cos(a) < 0 else 0, 0) * flare if flare else None), **k})


def flick(h, n, z, length, width=.036, a0=.95, up=.55, **k):
    """Points that stand away from the neck all around."""
    R = h.r.uniform
    for i in range(n):
        a = lerp(a0, TAU - a0, (i + .5) / n); b, nn = scalp(a, z * hairline(a)); h.lock(b, V(math.sin(a), math.cos(a) * -1 if False else (-abs(math.cos(a)) if math.cos(a) < 0 else math.cos(a) * .3), up - .9) + nn * .4, length * R(.85, 1.15), width * R(.9, 1.1), **{**dict(segs=8, grav=.25, stiff=.42, clear=.016, thick=.48, kids=2, belly=.30, point=1.35, col=.92), **k})


def bow(h, c, x, y, size, col=(1, 1, 1)):
    """A ribbon tied into a bow; x along it, y up."""
    x, y = unit(x), unit(y); z = np.cross(x, y); u = ((COLS["solid"][0] + COLS["solid"][1]) / 2, 200)
    def cloth(P, w, up):  # a strip of cloth along P, both sides
        for s in (1, -1):
            rows = []
            for i, p in enumerate(P):
                T = unit(P[min(len(P) - 1, i + 1)] - P[max(0, i - 1)]); S_ = unit(up - T * (up @ T)); N = unit(np.cross(T, S_)) * s; rows.append([h.vert(p + S_ * w[i] * e + N * .0008 + N * .10 * w[i] * (1 - e * e), unit(N + S_ * e * .3), u, col, 0) for e in (-1, -.4, .4, 1)])
            for a, b in zip(rows, rows[1:]):
                for j in range(3):
                    h.quad(a[j], a[j + 1], b[j + 1], b[j]) if s > 0 else h.quad(a[j], b[j], b[j + 1], a[j + 1])
    for q in (1, -1):
        T = np.linspace(0, 1, 13); cloth([c + x * q * size * (.95 * math.sin(t * PI)) + z * size * .28 * math.cos(t * PI) + y * size * .30 * math.sin(t * PI) for t in T], [size * (.10 + .34 * math.sin(t * PI) ** .8) for t in T], y)
        cloth([c + x * q * size * (.12 + .50 * t) - y * size * 1.15 * t + z * size * .14 * math.sin(t * 3) for t in np.linspace(0, 1, 8)], [size * (.07 + .16 * t) for t in np.linspace(0, 1, 8)], x)
    h.tie(c, x, size * .17, size * .13, col, 0)


def blossom(h, c, n, size, petals=((6, 1.0, .20), (6, .74, .55), (5, .46, .95)), col=(1, 1, 1)):
    """A flower: rings of cupped petals."""
    n = unit(n); x = unit(np.cross(n, V(.2, .3, 1))); y = np.cross(n, x); u = ((COLS["solid"][0] + COLS["solid"][1]) / 2, 200)
    for j, (m, r, cup) in enumerate(petals):
        for i in range(m):
            q = TAU * (i + .5 * (j % 2)) / m; d = x * math.cos(q) + y * math.sin(q); s = np.cross(n, d)
            for f in (1, -1):
                rows = []
                for a in np.linspace(0, 1, 7):
                    w = size * r * .56 * math.sin(PI * min(1, .10 + a * .86)) ** .6; p = c + d * size * r * a * (1 - cup * .35 * a) + n * size * (cup * a ** 1.6 * .8 + .05 * j) ; N = unit(n * (1 - cup * a) - d * cup * a * f * .2 + n * .3) * f
                    rows.append([h.vert(p + s * w * e + n * size * .16 * e * e * r + N * .0005, unit(N + s * e * .35 * -f), u, tuple(v * lerp(.55, 1, a) for v in col), 0) for e in (-1, -.5, 0, .5, 1)])
                for a, b in zip(rows, rows[1:]):
                    for k in range(4):
                        h.quad(a[k], b[k], b[k + 1], a[k + 1]) if f > 0 else h.quad(a[k], a[k + 1], b[k + 1], b[k])


def band(h, p=.44, w=.019, tilt=.0, lift=.014, a1=1.75, col=(1, 1, 1), puff=.0):
    """A ribbon worn over the hair, from ear to ear."""
    u = ((COLS["solid"][0] + COLS["solid"][1]) / 2, 200); rows = []; n = 44
    for i in range(n + 1):
        t = lerp(-1, 1, i / n); th = t * a1; c = unit(V(math.sin(th), lerp(.30, -.10, abs(t)) + tilt, math.cos(th) + .10)); r = radius(c) + lift + puff * math.cos(th * .8); ctr = HC + c * r; T = unit(V(math.cos(th), 0, -math.sin(th))); S_ = unit(np.cross(c, T)); W_ = w * lerp(1, .55, abs(t) ** 3)
        rows.append([h.vert(ctr + S_ * W_ * e + c * .004 * (1 - e ** 4) , unit(c + S_ * e * .5), u, tuple(v * (.66 if abs(e) >= 1 else 1) for v in col), 0) for e in (-1.05, -1, -.5, 0, .5, 1, 1.05)])
    for a, b in zip(rows, rows[1:]):
        for j in range(6):
            h.quad(a[j], b[j], b[j + 1], a[j + 1])


def rose(h):
    """Long and wavy, swept to one side, with a flower over the ear."""
    h.cap(line=-.01); fall(h, .52, -.25, a0=.30, wave=.05); dome(h, .50, wave=.04)
    curtain(h, .30, -.86, 8, (.155, .265), side=-1, width=.040, wave=.03); curtain(h, .42, .86, 4, (.150, .250), side=1, width=.036, wave=.03); sidelocks(h, .34, 1, .032, wave=.05)
    b, n = scalp(.84, .80 * hairline(.84)); blossom(h, b + n * .036, n + V(.25, .55, .05), .036, col=(.90, .30, .38))


def hime(h):
    """A straight heavy fringe, and sides that grow longer and wider toward the front."""
    h.cap(line=-.02); shell(h, 1.500, out=.05, tip=.55, point=5, spread=.3, jag=.015); dome(h, .20, tip=.55, point=5, spread=.3)
    fringe(h, 9, .092, None, .029, 1.7, tip=.60, point=6, w=.92, rise=.34, p=(.52, .72), spread=.25, thick=.30)
    for q in (1, -1):
        for a, p, l in ((.92, .56, .205), (1.10, .62, .200), (1.28, .70, .185), (1.02, .80, .185)):
            at(h, q * a, p, (.34, V(q * .62, .30, -.75), 1), l, .038, grav=2.0, stiff=.50, segs=11, clear=.018, thick=.34, kids=2, tip=.45, point=3.5, flow=V(q * .22, .05, 0), spread=.4)


def ribbon(h):
    """A wide band, soft bangs, and a full tail high at the back."""
    h.cap(line=-.04); k = HC + V(0, -.082, .098); pulled(h, k, puff=.22, lift=.009); ax = V(0, -.85, .80); h.tie(k + V(0, -.008, .008), ax, .020, .010); tail(h, k + V(0, -.012, .012), ax, 27, .40, .058, .017, 1.7, .05, thick=.54)
    band(h, w=.021, lift=.0225, col=(.34, .085, .36)); fringe(h, 8, .098, .16, .030, 2.1, w=.86, p=(.66, .82)); sidelocks(h, .205, 2, .028)


def crest(h):
    """All of it combed back under a red band and let loose behind."""
    h.cap(line=-.03); fall(h, .50, 0., a0=.52); R = h.r.uniform
    for j, (p, l) in enumerate(((.95, .30), (.74, .34), (.50, .38), (.26, .42))):
        for i in range(10 - j):
            a = lerp(-.86, .86, (i + .5) / (10 - j)); at(h, a, p, (.52 - .1 * j, V(.42 * math.sin(a), -1, .42), 1), l * R(.94, 1.05), .048, grav=2.1, stiff=.44, segs=15, hug=1.58, clear=.009 + .0045 * j, thick=.36, kids=2, belly=.4, soft=.6, root=.68, neck=.65, flow=V(.12 * math.sin(a), -.16, 0))
    for q in (1, -1):
        for a, p, l in ((.60, .86, .30), (.78, .82, .34), (.96, .84, .36)):
            at(h, q * a, p, (.42, V(q * .9, .20, -.1), 1), l, .036, grav=2.6, stiff=.5, segs=13, clear=.014, thick=.38, kids=2)
    band(h, w=.023, lift=.0295, a1=1.62, col=(.62, .06, .07))


def ripple(h):
    """Big soft waves around the face, and a pale ribbon to hold them."""
    h.cap(line=-.02); fall(h, .46, 0., a0=.40, wave=.13, width=.056); dome(h, .44, wave=.10, width=.052); R = h.r.uniform
    for q in (1, -1):
        for a, p, l, w in ((.10, .62, .20, .038), (.28, .66, .25, .042), (.48, .70, .29, .044), (.70, .74, .32, .042), (.92, .78, .34, .040)):
            at(h, q * a, p, (.24, V(q * .95, .55, -.15), .9), l * R(.95, 1.05), w, grav=2.9, stiff=.46, segs=15, clear=.016, thick=.44, kids=2, wave=.16, point=1.5)
    band(h, w=.021, lift=.0335, a1=1.62, col=(.86, .74, .50))


def plume(h):
    """White hair for quiet people: smooth, one side over the eye, and a feather in the knot."""
    h.cap(line=-.03); k = HC + V(.012, -.086, .086); h.coat(80, lambda a, p, n: comb(a, n, 0), .40, width=.040); pulled(h, k, ((.66, 24), (.44, 16), (.24, 8)), .038, puff=.14, lift=.007); h.rows([(.94, 24), (.80, 22)], lambda a, p, n: dict(d=comb(a, n, 0) + n * .06, length=.150, width=.038, grav=2.2, stiff=.5, segs=10, clear=.008, thick=.34, kids=2, point=1.6, soft=.6), .66, TAU - .66)
    ax = unit(V(.12, -.55, 1)); h.tie(k + ax * .008, ax, .0175, .011); tail(h, k + ax * .014, ax, 8, .13, .036, .010, 1.0, .0, 14, segs=8, point=1.3); curtain(h, .44, -.80, 8, (.120, .200), side=-1, width=.036); curtain(h, .50, .92, 4, (.110, .190), side=1, width=.032); sidelocks(h, .21, 1, .028)
    u = ((COLS["solid"][0] + COLS["solid"][1]) / 2, 200); x = unit(np.cross(ax, V(0, 1, .3)))
    for f, L, tw in ((.12, .185, .1), (-.35, .150, -.2)):
        d = unit(ax + x * f); s = unit(np.cross(d, V(0, 1, 0) + x * tw)); nn = np.cross(s, d); rows = []
        for t in np.linspace(0, 1, 13):
            w = .017 * math.sin(PI * min(1, .06 + t * .94)) ** .55 * (1 - .15 * t); c = k + ax * .012 + d * L * t + nn * .03 * t * t; g = (.42, .03, .03) if t > .70 else (.86, .84, .78)
            rows.append([h.vert(c + s * w * e + nn * (.0035 * (1 - abs(e))), unit(nn + s * e * .4), u, g, 0) for e in (-1, -.08, .08, 1)])
        for a, b in zip(rows, rows[1:]):
            for j in range(3):
                h.quad(a[j], b[j], b[j + 1], a[j + 1]); h.quad(a[j], a[j + 1], b[j + 1], b[j])


def flip(h):
    """Round on top with a thick fringe, and every tip kicked outward."""
    h.cap(line=-.02); shell(h, 1.545, tip=.2, point=2, out=.05); dome(h, .16, tip=.2, point=2); flick(h, 20, 1.0, .080, .034, 1.10, .45); flick(h, 16, .82, .095, .036, 1.20, .30, clear=.020)
    fringe(h, 10, .092, None, .026, 1.9, tip=.1, point=2.2, w=.95, rise=.40, p=(.56, .76))
    for q in (1, -1):
        for a, p, l in ((.92, .74, .135), (1.08, .82, .130), (1.0, .60, .150)):
            at(h, q * a, p, (.40, V(q * .60, .20, -.8), 1), l, .030, grav=1.0, stiff=.44, segs=9, clear=.014, thick=.44, kids=2, flow=V(q * .34, 0, .08), point=1.35)


def slant(h):
    """Short in the neck, long in front, and cut on a slope."""
    h.cap(line=-.02); shell(h, 1.545, tip=.35, point=2.6); dome(h, .17, tip=.3, point=2.6); curtain(h, .40, -.95, 9, (.120, .240), side=-1, width=.038, tip=.12, point=2.2); curtain(h, .50, .98, 4, (.120, .165), side=1, width=.034, tip=.12, point=2.2)
    for a, l in ((-1.0, .235), (-1.18, .215), (-1.36, .185), (1.05, .165), (1.22, .150)):
        at(h, a, .72, (.32, V(math.sin(a) * .5, .25, -.9), 1), l, .036, grav=2.4, stiff=.54, segs=11, clear=.014, thick=.36, kids=2, tip=.2, point=2.4)


def wildtail(h):
    """A thick tail that bursts from the crown, and long bangs crossing over the face."""
    h.cap(line=-.04); k = HC + V(0, -.090, .090); pulled(h, k, puff=.18, lift=.007); ax = V(0, -.95, .72); h.tie(k + V(0, -.008, .006), ax, .0205, .011); tail(h, k + V(0, -.012, .010), ax, 29, .44, .060, .019, 1.6, .06, 20, point=1.3, thick=.54)
    for a, p, l, w, s in ((.30, .60, .225, .042, -1), (.16, .66, .205, .040, -1), (.02, .72, .175, .036, -1), (-.16, .70, .190, .036, -1), (-.40, .72, .205, .034, -1), (.40, .62, .165, .036, 1), (.58, .70, .185, .034, 1), (.78, .76, .200, .032, 1)):
        at(h, a, p, (.46, V(s * .85, .80, .05), .85), l, w, grav=2.6, stiff=.48, segs=12, clear=.014, thick=.44, kids=2, point=1.4)
    sidelocks(h, .22, 1, .028)


def lowtails(h):
    """A straight fringe and two tails tied low behind the ears."""
    h.cap(line=-.02); R = h.r.uniform
    for q in (1, -1):
        k = HC + V(q * .070, -.058, -.066); lo, hi = (.03, PI) if q > 0 else (-PI, -.03); pulled(h, k, ((.97, 18), (.74, 15), (.50, 11), (.28, 7)), .038, lo, hi, .007, .16); ax = V(q * .35, -.2, -1); h.tie(k + ax * .010, ax, .0150, .009); tail(h, k + ax * .018, ax, 9, .30, .044, .010, 1.5, .03)
    fringe(h, 9, .096, None, .029, 1.9, tip=.40, point=4.0, w=.90, rise=.30, p=(.54, .74), spread=.35); sidelocks(h, .190, 2, .030, tip=.25, point=2.5)


def bows(h):
    """Two high tails, each held by a ribbon."""
    h.cap(line=-.03)
    for q in (1, -1):
        k = HC + V(q * .078, -.030, .080); lo, hi = (.03, PI) if q > 0 else (-PI, -.03); pulled(h, k, ((.97, 17), (.74, 14), (.50, 10), (.28, 6)), .036, lo, hi, .006, .20); ax = unit(V(q, -.35, .45)); h.tie(k + ax * .009, ax, .0165, .008); tail(h, k + ax * .015, ax, 13, .56, .050, .014, 2.7, .03); bow(h, k + ax * .012 + V(0, .014, .020), V(q * .55, .25, -.45), V(q * .4, .15, .9), .050, (.86, .86, .90))
    fringe(h, 9, .104, None, .029, 2.0, w=.90, tip=.08, point=2.); sidelocks(h, .22, 2, .027)


def pinned(h):
    """A smooth bob pinned up on one side into a round knot."""
    h.cap(line=-.02); shell(h, 1.500, tip=.40, point=3.0, part=.3); dome(h, .19, tip=.4, point=3); curtain(h, .46, -.92, 9, (.110, .215), side=-1, width=.038, tip=.15, point=2.4); curtain(h, .56, .96, 4, (.110, .180), side=1, width=.034, tip=.15, point=2.4); sidelocks(h, .190, 1, .030, tip=.2, point=2.5)
    ax = unit(V(.72, -.45, .62)); k = HC + ax * .108; x = unit(np.cross(ax, [0, 1, .2])); y = np.cross(ax, x); R = h.r.uniform; c = k + ax * .020
    for i in range(12):
        b0 = i * 2.39996; z0 = lerp(-.70, .45, (i % 6) / 5); r = .033; m = 14 if HD else 9; pts = [c + (x * math.cos(b0 + t * 3.4) + y * math.sin(b0 + t * 3.4)) * r * math.sqrt(max(.03, 1 - min(.97, abs(z0 + .30 * t)) ** 2)) + ax * r * (z0 + .30 * t) for t in [j / m for j in range(m + 1)]]
        h.shape(pts, .027, .40, .45, .4, 2.5, R(.86, 1.05), .80, .15, 0, 3, .24, 9 if HD else 5, .5, 0., 0., 1)
    h.shape([c + ax * z * .034 for z in np.linspace(-1, 1, 11)], .070, 1.05, 0., .5, 2., .62, .9, .2, 0, 7, .10, 13, .02); blossom(h, k + ax * .012 + y * .034, ax + y * .8, .028, col=(.50, .78, .90))


def feathered(h):
    """Fine layers to the collar with a full, broken fringe."""
    h.cap(line=-.02); shell(h, 1.440, tip=.05, point=1.6, width=.036, jag=.10, wave=.02); dome(h, .26, 14, .036, tip=.05, point=1.6); fringe(h, 11, .100, None, .024, 1.9, tip=.05, point=1.8, w=.95, rise=.42, p=(.50, .72))
    for q in (1, -1):
        for a, l in ((.86, .200), (.98, .225), (1.10, .215), (1.22, .205)):
            at(h, q * a, .70, (.36, V(q * .55, .35, -.7), 1), l, .028, grav=2.2, stiff=.52, segs=12, clear=.015, thick=.38, kids=2)


def crossed(h):
    """Everything thrown to one side, short, with a few points in the neck."""
    h.cap(line=-.02); R = h.r.uniform; h.coat(90, lambda a, p, n: V(-.6, .1 if math.cos(a) > 0 else -.4, -.4), .38, width=.042); h.rows([(.94, 22), (.76, 20), (.56, 15), (.34, 10), (.14, 6)], lambda a, p, n: None if math.cos(a) > .45 and p > .5 else dict(d=comb(a, n, 0, -.40, -.7) + n * .10 + V(-.35 * max(0, math.cos(a) + .4), 0, 0), length=lerp(.170, .115, p) * R(.9, 1.1), width=R(.036, .046), grav=1.9, stiff=.48, segs=10, clear=.008 + .010 * (1 - p), thick=.40, kids=2, point=1.5, soft=.55), )
    curtain(h, .70, -.95, 12, (.110, .205), side=-1, width=.038, rise=.62, p=(.50, .78)); flick(h, 11, 1.0, .090, .032, 1.75, .30)
    for a, l in ((.86, .110), (1.0, .120), (1.14, .110)):
        at(h, a, .82, (.40, V(.3, .2, -.9), 1), l, .026, grav=1.8, stiff=.5, segs=8, clear=.010, thick=.4, kids=1)


def cloud(h):
    """As wide as the shoulders and as soft as it looks."""
    h.cap(.70, line=.02); h.coat(120, lambda a, p, n: n + V(0, -.1, .2), .60, width=.052, length=.09)
    curly(h, ((.98, 34), (.84, 34), (.68, 30), (.52, 25), (.36, 18), (.20, 12), (.06, 6)), .165, .043, .55, front=.60, out=1.15)


def drift(h):
    """Parted high, laid to both sides, with dry tips over the collar."""
    h.cap(line=-.02); shell(h, 1.530, tip=.0, point=1.5, width=.040, jag=.08); dome(h, .18, tip=0, point=1.5); flick(h, 13, 1.0, .085, .030, 1.75, .25)
    for q, n, L in ((-1, 7, (.155, .185)), (1, 7, (.150, .180))):
        curtain(h, .14 * -q * -1 + q * .02, q * .95, n, L, side=q, width=.036, rise=.42, p=(.62, .84), drop=2.4)
    sidelocks(h, .165, 1, .024)


def cascade(h):
    """Longer than anybody has patience for, with a few strands that never stay back."""
    h.cap(line=-.01); fall(h, .74, .05, a0=.36, wave=.035, width=.058); dome(h, .66, wave=.03, width=.052); R = h.r.uniform
    for a, p, l, w, s in ((-.10, .52, .185, .034, -1), (-.24, .58, .250, .038, -1), (-.42, .62, .300, .042, -1), (-.62, .68, .350, .042, -1), (-.84, .74, .390, .040, -1), (.10, .52, .160, .032, 1), (.22, .58, .230, .038, 1), (.42, .62, .290, .042, 1), (.62, .68, .350, .042, 1), (.84, .74, .390, .040, 1), (.02, .60, .145, .024, 1)):
        at(h, a, p, (.46, V(s * .80, .70, .10), .8), l * R(.95, 1.05), w, grav=2.8, stiff=.46, segs=15, clear=.016, thick=.44, kids=2, wave=.05, point=1.4)


def onlooker(h):
    """A smooth, heavy bob: one half of the face is nobody's business."""
    h.cap(line=-.02); shell(h, 1.470, tip=.05, point=1.6, jag=.08, width=.042); dome(h, .24, tip=.05, point=1.6); curtain(h, .52, -.95, 12, (.215, .245), side=-1, width=.044, rise=.22, p=(.42, .66), open=False, drop=3.0); curtain(h, .58, 1.0, 5, (.160, .225), side=1, width=.036); flick(h, 11, 1.0, .080, .030, 1.9, .15); sidelocks(h, .225, 1, .030)


def quill(h):
    """Short and black as ink, every point going its own way."""
    h.cap(line=-.02); R = h.r.uniform; h.coat(110, lambda a, p, n: V(.4 * math.sin(a), -.5 if math.cos(a) < .3 else .5, -.3), .34, width=.040)
    h.rows([(.95, 22), (.80, 20), (.63, 18), (.46, 14), (.29, 10), (.12, 6)], lambda a, p, n: None if math.cos(a) > .55 and p > .6 else dict(d=n * .75 + V(.55 * math.sin(a) + R(-.25, .25), -.45 + .5 * max(0, math.cos(a)), .42 - .75 * p), length=lerp(.086, .074, p) * R(.85, 1.15), width=lerp(.044, .034, p) * R(.9, 1.1), grav=lerp(.1, 1.0, p), stiff=.42, segs=7, clear=.008, thick=.55, kids=2, point=1.3, belly=.28))
    for i, a in enumerate(np.linspace(-.95, .95, 11)):
        at(h, a, .66 + .08 * (i % 2), (.80, V(-.55 + .25 * a, .90, .15), .75), R(.092, .120), R(.026, .032), grav=1.9, stiff=.46, segs=8, clear=.010, thick=.46, kids=2, point=1.35)
    sidelocks(h, .095, 2, .022, grav=1.4)


def page(h):
    """Neat, glossy, parted at the side, and a little long at the ears."""
    h.cap(line=-.02); shell(h, 1.560, tip=.0, point=1.7, width=.040, jag=.07, part=.35); dome(h, .155, tip=0, point=1.7); curtain(h, .36, -.92, 9, (.105, .165), side=-1, width=.036, p=(.50, .76)); curtain(h, .44, .95, 5, (.110, .155), side=1, width=.032, p=(.52, .76)); sidelocks(h, .150, 2, .026)


def halfcut(h):
    """One side shaved to the skin, the other falls over the eye."""
    h.cap(.42, .0014, .01); R = h.r.uniform; h.grow(70, -2.6, .30, .04, .82, lambda a, p, n: dict(d=tan(n, V(-.95, -.05, 0)) + n * .16, length=R(.060, .080), width=.038, thick=.22, kids=0, segs=5, col=.5, clear=.004, root=.8))
    h.rows([(.10, 7), (.26, 9), (.44, 9), (.62, 9)], lambda a, p, n: dict(d=n * 1.0 + V(-.55, .35 * math.cos(a) - .1, .35), length=lerp(.150, .185, p) * R(.9, 1.1), width=R(.040, .050), grav=1.55, stiff=.44, flow=V(-.25, .12 * math.cos(a), 0), segs=11, clear=.014 + .012 * (1 - p), thick=.50, kids=2, point=1.4, belly=.34), -2.2, .28)
    curtain(h, .24, -.92, 9, (.185, .215), side=-1, width=.036, rise=.95, p=(.42, .66), open=False, drop=2.3)
    for i in range(9):
        t = i / 8; b, n = scalp(0 if t < .5 else PI, abs(t - .5) * 1.5); h.lock(b + V(.004, 0, 0), n + V(-.35, -.1, .2), .085 * R(.9, 1.15), .040, grav=.4, stiff=.4, segs=7, clear=.004, thick=.55, point=1.3, kids=2)


def tumble(h):
    """Loose dark waves that nobody combed this morning."""
    h.cap(line=-.02); R = h.r.uniform; h.coat(100, lambda a, p, n: comb(a, n, 0, -.3, -.6), .40, width=.042); h.rows([(.96, 24), (.80, 22), (.62, 18), (.44, 14), (.26, 9), (.09, 5)], lambda a, p, n: dict(d=comb(a, n, 0, -.35, -.5) * .8 + n * lerp(.62, .35, p) + V(R(-.3, .3), R(-.1, .3), 0), length=lerp(.130, .120, p) * R(.85, 1.2), width=R(.034, .044), grav=1.7, stiff=.44, wave=.26, segs=11, clear=.010 + .010 * (1 - p), thick=.52, kids=2, point=1.5, belly=.36))
    dome(h, .180, 11, .046, wave=.12, point=1.5)
    for i, a in enumerate(np.linspace(-.90, .90, 10)):
        at(h, a, .58 + .12 * (i % 2), (.72, V(R(-.5, .5), .9, .1), .8), R(.125, .160), R(.032, .040), grav=1.9, stiff=.46, segs=12, clear=.012, thick=.48, kids=2, wave=.24, point=1.5)
    sidelocks(h, .155, 2, .028, wave=.22)


def fuzz(h):
    """Tight little curls, close to the head."""
    h.cap(.70, line=.0); R = h.r.uniform; h.coat(120, lambda a, p, n: n, .55, width=.030, length=.03)
    for j, (p, n) in enumerate(((.98, 46), (.88, 46), (.77, 42), (.66, 38), (.55, 32), (.44, 27), (.33, 21), (.22, 14), (.11, 8), (.02, 3))):
        for i in range(n):
            a = TAU * (i + .5 * (j % 2) + R(-.25, .25)) / n; b, nn = scalp(a, max(.02, p * hairline(a))); ringlet(h, b - nn * .003, nn + V(.2 * math.sin(a), -.1, .1), R(.030, .040) * (.72 if p > .93 else 1), R(1.2, 1.8), R(.0050, .0070), R(.0125, .0160), R(.84, 1.08), grav=.0, stiff=.35, clear=.004, tip=.70, fine=2)


def quiff(h):
    """Short at the sides; the front climbs and then thinks better of it."""
    h.cap(.62); R = h.r.uniform; h.rows([(.97, 34), (.86, 34), (.74, 30), (.62, 26), (.50, 20)], lambda a, p, n: None if math.cos(a) > .45 else dict(d=tan(n, V(.10 * math.sin(a), -.45, -.9)) + n * .20, length=R(.042, .056), width=.026, segs=5, thick=.34, kids=1, col=.84, clear=.003, hug=1.47, root=.6))
    h.rows([(.44, 15), (.28, 11), (.11, 6)], lambda a, p, n: dict(d=n * .55 + V(.10, -.75, .45), length=R(.070, .088), width=R(.036, .044), grav=.9, stiff=.42, segs=8, clear=.010, thick=.52, kids=2, point=1.35))
    for j, (p, l) in enumerate(((.93, .078), (.76, .092), (.58, .096), (.40, .094))):
        for i in range(11 - j):
            a = lerp(-.90, .90, (i + .5) / (11 - j)) + R(-.03, .03); at(h, a, p, (.95, V(.35 * math.sin(a) - .34, .16 - .32 * j, .80), 1), l * R(.88, 1.14), R(.036, .044), grav=.35, stiff=.44, flow=V(-.22, -.10, .10), segs=8, clear=.008, thick=.54, kids=2, point=1.3, belly=.28)


def burr(h):
    """Long thin quills in all directions, like something that does not want to be touched."""
    h.cap(line=-.02); R = h.r.uniform; h.coat(120, lambda a, p, n: V(.4 * math.sin(a), -.4, .1), .36, width=.042)
    h.rows([(.95, 24), (.78, 22), (.60, 18), (.42, 14), (.24, 9), (.08, 5)], lambda a, p, n: dict(d=n * 1.05 + V(R(-.22, .22), -.12, .30 - .45 * p) if math.cos(a) < .5 or p < .6 else n * .8 + V(.5 * math.sin(a), .25, .85), length=lerp(.175, .120, p) * R(.80, 1.2), width=lerp(.034, .028, p) * R(.9, 1.1), grav=lerp(-.2, .3, p), stiff=.40, flow=V(R(-.35, .35), R(-.2, .2), 0), segs=8, clear=.010, thick=.60, kids=1, point=1.15, belly=.22, loose=1 if R(0, 1) < .2 else 0))
    for i, a in enumerate(np.linspace(-.80, .80, 9)):
        at(h, a, .82, (.75, V(.6 * a, .85, .3), .8), R(.070, .095), .022, grav=1.5, stiff=.45, segs=7, clear=.009, thick=.48, kids=1, point=1.3)
    sidelocks(h, .085, 2, .020, grav=1.0); temples(h, .066, .028, .25)


def bristle(h):
    """Combed back hard from the forehead, with whiskers down to the jaw."""
    h.cap(line=-.02); R = h.r.uniform; h.coat(110, lambda a, p, n: V(.15 * math.sin(a), -1, .1), .38, width=.040)
    h.rows([(.96, 24), (.80, 22), (.62, 17), (.44, 13), (.26, 9), (.09, 5)], lambda a, p, n: dict(d=n * lerp(.72, .52, p) + V(.22 * math.sin(a), -.90, .55 - .75 * p + (.35 if math.cos(a) > .4 else 0)), length=lerp(.135, .100, p) * R(.86, 1.14), width=lerp(.046, .036, p) * R(.9, 1.1), grav=lerp(-.1, .6, p), stiff=.42, segs=8, clear=.008, thick=.55, kids=2, point=1.3, belly=.28, loose=1 if R(0, 1) < .25 else 0))
    for q in (1, -1):
        for i in range(4):
            at(h, q * (1.02 + .09 * i), .92 - .03 * i, (.50, V(q * .25, -.25 + .14 * i, -1), 1), .105 - .008 * i, .026, grav=1.2, stiff=.5, segs=8, clear=.007, thick=.46, kids=2, point=1.3)


def platform(h):
    """Flat on top as if cut with a ruler, square at the corners."""
    h.cap(.62); R = h.r.uniform; h.rows([(.97, 36), (.86, 36), (.75, 32), (.64, 28)], lambda a, p, n: None if math.cos(a) > .60 else dict(d=tan(n, V(.10 * math.sin(a), -.35, -1 if p > .8 else .8)) + n * .22, length=R(.034, .046), width=.024, segs=4, thick=.34, kids=1, col=.86, clear=.003, hug=1.47, root=.6))
    top = HC[2] + .172
    for j, (p, n) in enumerate(((.90, 22), (.74, 22), (.58, 20), (.42, 16), (.27, 11), (.12, 6))):
        for i in range(n):
            a = TAU * (i + .5 * (j % 2) + R(-.2, .2)) / n; c = math.cos(a)
            if p > .7 and c < .30:
                continue
            b, nn = scalp(a, p * hairline(a)); L = max(.030, (top + .012 * c - b[2]) * 1.03); out = lerp(.10, .42, p); h.lock(b - nn * .003, V(nn[0] * out, nn[1] * out - .05, 1), L * R(.97, 1.03), R(.034, .042), grav=-.5, stiff=.35, segs=7, clear=.003, thick=.62, kids=2, tip=.30, point=3.0, belly=.5, spread=.5)
    for i, a in enumerate(np.linspace(-.72, .72, 9)):
        b, nn = scalp(a, .93 * hairline(a)); h.lock(b - nn * .003, V(nn[0] * .35, .75, .75), .066 * R(.9, 1.1), .034, grav=-1.2, stiff=.42, segs=6, clear=.004, thick=.55, kids=2, point=1.8, tip=.1)


def shag(h):
    """Thick, heavy and swept across, with one thin tail in the neck."""
    h.cap(line=-.02); R = h.r.uniform; h.coat(100, lambda a, p, n: comb(a, n, 0, -.4, -.6), .40, width=.044)
    h.rows([(.94, 20), (.74, 18), (.54, 14), (.33, 10), (.13, 6)], lambda a, p, n: None if math.cos(a) > .5 and p > .55 else dict(d=comb(a, n, .2, -.55, -.25) * .85 + n * lerp(.75, .42, p), length=lerp(.165, .150, p) * R(.88, 1.14), width=lerp(.060, .046, p) * R(.92, 1.08), grav=1.25, stiff=.44, flow=V(.22 * math.sin(a), -.16, .06), segs=9, clear=.012 + .010 * (1 - p), thick=.54, kids=2, point=1.3, belly=.30))
    dome(h, .200, 11, .054, point=1.35); curtain(h, .62, -.95, 10, (.130, .190), side=-1, width=.044, rise=.55, p=(.48, .74), drop=2.0, point=1.35); curtain(h, .70, 1.0, 4, (.120, .165), side=1, width=.038, rise=.7, point=1.35)
    b, n = scalp(PI, 1.02 * hairline(PI)); tail(h, b, V(0, -.5, -1), 4, .24, .024, .004, 1.6, .03); h.tie(b + V(0, -.008, -.012), V(0, -.4, -1), .0085, .006)


def straw(h):
    """Sun-dried and ragged down to the chin, parted in the middle."""
    h.cap(line=-.02); R = h.r.uniform; h.coat(100, lambda a, p, n: comb(a, n, 0, -.3, -.7), .40, width=.040)
    h.rows([(.95, 26), (.78, 24), (.60, 19), (.42, 14), (.24, 9)], lambda a, p, n: None if math.cos(a) > .72 and p > .55 else dict(d=comb(a, n, 0, -.35, -.35) * .85 + n * lerp(.85, .42, p) + V(.20 * math.sin(a), 0, .12), length=lerp(.170, .150, p) * R(.82, 1.18), width=R(.030, .038), grav=1.8, stiff=.45, flow=V(.12 * math.sin(a) + R(-.2, .2), -.06, 0), segs=10, clear=.010 + .010 * (1 - p), thick=.50, kids=2, point=1.25, belly=.28, loose=1 if R(0, 1) < .3 else 0))
    for q in (1, -1):
        for a, p, l in ((.05, .60, .125), (.16, .68, .150), (.32, .62, .170), (.48, .70, .180), (.66, .66, .195), (.84, .74, .195)):
            at(h, q * a, p, (.95, V(q * .70, .75, .45), .8), l * R(.92, 1.08), .030, grav=2.15, stiff=.45, segs=11, clear=.013, thick=.48, kids=2, point=1.3)
    for a in (.1, 1.2, 2.6, 4.0, 5.2):
        at(h, a, .10, (1.2, V(math.sin(a), -.2, .8), .7), R(.070, .095), .022, grav=.5, stiff=.4, segs=7, thick=.5, kids=1, point=1.2)


def bowl(h):
    """Cut around a bowl, polished every morning."""
    h.cap(line=-.02); shell(h, 1.572, ((.92, 30, .70), (.70, 28, .85), (.46, 24, 1.0), (.20, 12, 1.0)), tip=.75, point=8, spread=.12, jag=.01, out=.04, width=.044); dome(h, .150, 13, tip=.75, point=8, spread=.12); fringe(h, 11, .098, None, .027, 1.6, tip=.75, point=8, w=1.02, rise=.42, p=(.44, .68), spread=.12, thick=.30)
    for q in (1, -1):
        for a, p, l in ((1.02, .58, .135), (1.16, .62, .130), (1.08, .80, .115)):
            at(h, q * a, p, (.36, V(q * .55, .25, -.7), 1), l, .034, grav=1.9, stiff=.5, segs=9, clear=.015, thick=.34, kids=2, tip=.7, point=7, spread=.15)


def breeze(h):
    """A soft wave over the forehead and whiskers at the ears."""
    h.cap(line=-.02); R = h.r.uniform; h.coat(100, lambda a, p, n: comb(a, n, 0, -.3, -.6), .40, width=.040); h.rows([(.95, 24), (.78, 22), (.60, 17), (.42, 13), (.24, 9), (.08, 5)], lambda a, p, n: None if math.cos(a) > .5 and p > .5 else dict(d=comb(a, n, .3, -.45, -.4) + n * lerp(.38, .16, p), length=lerp(.130, .100, p) * R(.88, 1.14), width=R(.036, .044), grav=1.4, stiff=.46, segs=9, clear=.008 + .010 * (1 - p), thick=.44, kids=2, point=1.4))
    for j, p in enumerate((.86, .66, .46)):
        for i in range(8 - j):
            a = lerp(.80, -.86, (i + .5) / (8 - j)); at(h, a, p, (1.0 - .15 * j, V(-1.0, .55 - .15 * j, .35), 1), lerp(.105, .150, i / 7) * R(.93, 1.08), .038, grav=1.25, stiff=.44, flow=V(-.28, 0, .06), segs=10, clear=.010 + .005 * j, thick=.48, kids=2, point=1.35, belly=.32)
    sidelocks(h, .150, 3, .024, grav=1.6); flick(h, 11, 1.0, .070, .028, 1.6, .45)


def drape(h):
    """Smooth and blue-black, longer on the side you cannot see."""
    h.cap(line=-.01); fall(h, .30, .35, a0=.34, tip=.0, point=1.6); dome(h, .30, point=1.6); curtain(h, .44, -.92, 11, (.235, .330), side=-1, width=.044, rise=.18, p=(.42, .66), open=False, drop=3.2); curtain(h, .50, .98, 5, (.190, .310), side=1, width=.036, rise=.18)


def horns(h):
    """Swept up at the temples into two tufts, like ears that listen."""
    h.cap(line=-.02); R = h.r.uniform; h.coat(110, lambda a, p, n: V(.3 * math.sin(a), -.5, .1), .38, width=.042)
    def f(a, p, n):
        c, x = math.cos(a), math.sin(a)
        if c > .5 and p > .6:
            return None
        return dict(d=n * .70 + V(.35 * x, -.55, .50 - .95 * p), length=lerp(.125, .110, p) * R(.88, 1.14), width=lerp(.050, .040, p) * R(.9, 1.1), grav=lerp(0, .9, p), stiff=.42, segs=8, clear=.010, thick=.54, kids=2, point=1.3, belly=.28)
    h.rows([(.94, 19), (.75, 17), (.55, 13), (.34, 9), (.14, 5)], f)
    for q in (1, -1):
        for a, p, l, w in ((.62, .42, .165, .052), (.82, .50, .150, .048), (1.05, .46, .140, .046), (.72, .60, .120, .040)):
            at(h, q * a, p, (.80, V(q * .42, -.10, 1.15), 1), l, w, grav=-.7, stiff=.42, flow=V(q * .16, -.05, .2), segs=8, clear=.008, thick=.60, kids=2, point=1.2, belly=.26)
    for a, l in ((-.72, .125), (-.46, .110), (-.22, .125), (0, .145), (.22, .125), (.46, .110), (.72, .125)):
        at(h, a, .74, (.78, V(.45 * a, .9, .2), .8), l, .032, grav=2.0, stiff=.46, segs=9, clear=.011, thick=.46, kids=2, point=1.3)
    sidelocks(h, .130, 2, .025, grav=1.5)


def scruff(h):
    """A thick fringe to one side and restless points everywhere else."""
    h.cap(line=-.02); R = h.r.uniform; h.coat(110, lambda a, p, n: V(-.3, -.4 if math.cos(a) < .3 else .3, -.3), .38, width=.042)
    h.rows([(.94, 20), (.76, 18), (.57, 14), (.37, 10), (.16, 6)], lambda a, p, n: None if math.cos(a) > .5 and p > .5 else dict(d=n * .78 + V(.42 * math.sin(a) + .18, -.42, .45 - .95 * p), length=lerp(.135, .125, p) * R(.82, 1.18), width=lerp(.050, .038, p) * R(.9, 1.1), grav=lerp(.25, 1.1, p), stiff=.42, flow=V(R(-.2, .2), -.1, 0), segs=8, clear=.010, thick=.54, kids=2, point=1.25, belly=.28, loose=1 if R(0, 1) < .3 else 0))
    curtain(h, .56, -.95, 11, (.125, .215), side=-1, width=.038, rise=.52, p=(.46, .72), drop=2.3, point=1.3); curtain(h, .64, 1.0, 4, (.110, .165), side=1, width=.032, rise=.7, point=1.3); sidelocks(h, .175, 1, .026, grav=1.7)


def moss(h):
    """Pale, light and full of air, with one long lock at the ear."""
    h.cap(line=-.02); R = h.r.uniform; h.coat(110, lambda a, p, n: V(.4 * math.sin(a), -.3, -.2), .40, width=.040)
    h.rows([(.95, 26), (.79, 24), (.62, 20), (.45, 16), (.28, 11), (.11, 6)], lambda a, p, n: None if math.cos(a) > .6 and p > .65 else dict(d=n * .85 + V(.45 * math.sin(a) + R(-.35, .35), R(-.45, .15), .35 - .6 * p), length=lerp(.110, .090, p) * R(.8, 1.2), width=R(.030, .038), grav=lerp(.3, .9, p), stiff=.42, wave=.10, segs=8, clear=.009, thick=.54, kids=2, point=1.25, belly=.28, loose=1 if R(0, 1) < .3 else 0))
    for i, a in enumerate(np.linspace(-.92, .92, 12)):
        at(h, a, .62 + .12 * (i % 2), (.85, V(.35 * a + R(-.35, .35), .9, .2), .8), R(.085, .125), R(.026, .032), grav=1.8, stiff=.45, segs=8, clear=.011, thick=.48, kids=2, point=1.3)
    sidelocks(h, .105, 1, .022, grav=1.5); at(h, .98, .90, (.4, V(.3, .15, -1), 1), .23, .020, grav=2.2, stiff=.5, segs=12, clear=.011, thick=.5, kids=1); at(h, 1.04, .88, (.4, V(.3, .10, -1), 1), .20, .018, grav=2.2, stiff=.5, segs=12, clear=.012, thick=.5, kids=1)


NEW = (rose, hime, ribbon, crest, ripple, plume, flip, slant, wildtail, lowtails, bows, pinned, feathered, crossed, cloud, drift, cascade, onlooker, quill, page, halfcut, tumble, fuzz, quiff, burr, bristle, platform, shag, straw, bowl, breeze, drape, horns, scruff, moss)


STYLES = {f.__name__: f for f in (spiky, crop, swept, veil, thorn, ronin, long, ponytail, topknot, bob, twintails, mane, braid, shaved,
                               raven, undercut, flame, curls, halfup, princess, wolfcut, dreads, buns, spikytail, gust, mohawk) + NEW}

if __name__ == "__main__":
    out = os.path.abspath(sys.argv[1]); os.makedirs(os.path.join(out, "lite"), exist_ok=True); todo = sys.argv[2:] or list(STYLES)
    if "strands" in todo:
        im = strands(); im.save(os.path.join(out, "strands.webp"), quality=80, alpha_quality=90, method=6, exact=True); im.resize((512, 512), Image.LANCZOS).save(os.path.join(out, "lite", "strands.webp"), quality=80, alpha_quality=90, method=6, exact=True); todo.remove("strands")
    if "hd" in todo:
        HD = True; todo.remove("hd"); out = os.path.join(out, "hd"); os.makedirs(out, exist_ok=True); strands(4, .62).save(os.path.join(out, "strands.webp"), quality=84, alpha_quality=92, method=6, exact=True); todo = todo or list(STYLES)
    for n in todo:
        h = Hair(3); STYLES[n](h); print("HAIR", n, h.save(out, n), flush=True)
        if not HD:
            LITE = True; h = Hair(3); STYLES[n](h); print("  lite", h.save(os.path.join(out, "lite"), n), flush=True); LITE = False
