"""Turns the people from people.py into face parts: mesh with skin zones, expressions, and one texture atlas each.
Plain Python with numpy and Pillow: python art/faces.py <out dir> [face ...]"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pack import write

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cache")
JOINTS = "hips spine chest neck head armL foreL handL fingL thighL shinL footL armR foreR handR fingR thighR shinR footR staff tailA1 tailA2 tailA3 tailA4 tailA5 tailB1 tailB2 tailB3 tailB4 f2L f3L thL f2R f3R thR".split()
DIGITS = [f + n for f in "imrpt" for n in "123"]
JOINTS += [d + s for s in "LR" for d in DIGITS]
IX = {n: i for i, n in enumerate(JOINTS)}
SLOT = {"C": 0, "S": 1, "H": 2, "E": 8, "W": 9}
SEX = {"calm": "m", "young": "m", "worn": "m", "stern": "m", "sharp": "f", "gentle": "f", "bold": "f",
       "refined": "m", "fierce": "m", "elder": "m", "steady": "m", "fair": "f", "soft": "f", "wise": "f", "fiery": "f"}
DARK = ("stern", "bold", "steady", "fiery")
AW, AH = 1024, 2048
IRIS = 67.  # its radius in the 250 pixel eye picture
# source box in the 2048 skin photo -> place in the atlas
SKIN = {"head": ((1294, 358, 2048, 1772), (0, 0, 754, 1414)), "chest": ((0, 40, 1567, 810), (0, 1420, 784, 1805)), "hand": ((727, 1640, 1577, 2033), (0, 1812, 510, 2048)),
        "mouth": ((1540, 1755, 1910, 2032), (764, 1040, 1014, 1227)), "socket": ((10, 738, 318, 940), (764, 1240, 1014, 1404))}


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def lin(a):
    return np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4)


def enc(a):
    a = np.clip(a, 0, 1)
    return np.where(a <= .0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - .055)


def rgba(path, box=None, size=None):
    i = Image.open(path).convert("RGBA")
    if box:
        i = i.crop(box)
    if size:
        i = i.resize(size, Image.LANCZOS)
    return np.asarray(i, float) / 255


def blur(a, r):
    return np.asarray(Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r)), float) / 255


def lipstick(c, she, dark):
    """Lips as a painter sees them: one soft colour that deepens towards the line between them and carries light in the middle of the lower one.
    In the picture the mouth stands upright: x runs from the nose to the chin with the seam at 568, y from one corner to the other."""
    yy, xx = np.mgrid[0:c.shape[0], 0:c.shape[1]]; t = (yy - 700.) / 43; u = xx - 568.
    top = 27 * (1 - np.abs(t) ** 2.1) - 3.4 * np.exp(-(t / .13) ** 2) + 1.6 * np.exp(-((np.abs(t) - .26) / .16) ** 2)  # the bow
    low = 37 * np.clip(1 - np.abs(t) ** 2.3, 0, 1) ** .80
    edge = np.where(u < 0, u + top, low - u); on = smooth((edge + 2.2) / (6.0 if she else 9.0)) * smooth((1.03 - np.abs(t)) / .10)
    tone = np.array([.90, .43, .62] if she else [.86, .64, .72]) * (1.10 if dark else 1)
    g = c.mean(-1); fine = np.clip(g / np.maximum(blur(g * .5, 5) * 2, 1e-3), .90, 1.08)  # the small creases stay
    k = fine * (1 - .10 * (u < 0) * smooth(-u / 8)) * (1 - .38 * np.exp(-(u / 3.4) ** 2)) * (1 + .16 * np.exp(-((u - 17) / 9) ** 2 - (t / .48) ** 2)) * (1 - .14 * smooth((np.abs(t) - .55) / .45))
    m = (on * np.maximum(.88 if she else .58, np.exp(-(u / 6) ** 4)))[..., None]
    rim = np.exp(-((edge + 3.5) / 2.2) ** 2) * smooth((1.0 - np.abs(t)) / .2) * (1 - on)  # a breath of light around them
    return (c * (1 - m) + tone * k[..., None] * m) * (1 + .05 * rim[..., None])


def blood(c, she, dark, old):
    """The colours a painter lays over even skin: warmth where the blood is near, light on the high places, shade under the cheekbones."""
    sk = Skin(); x0, y0, x1, y1 = SKIN["head"][1]; kx, ky = c.shape[1] / (x1 - x0), c.shape[0] / (y1 - y0); yy, xx = np.mgrid[0:c.shape[0], 0:c.shape[1]]
    def spot(x, z, rx, rz, turn=0.):
        g = np.zeros(c.shape[:2])
        for q in (1, -1) if x else (1,):
            p, a, b = sk.uv(q * x, z), sk.uv(q * x + .004, z), sk.uv(q * x, z + .004)
            if p is None or a is None or b is None:
                continue
            M = np.array([a - p, b - p]).T / .004; I = np.linalg.inv(M); dx, dy = xx / kx + x0 - p[0], yy / ky + y0 - p[1]; u, v = I[0, 0] * dx + I[0, 1] * dy, I[1, 0] * dx + I[1, 1] * dy
            u = u * q; u, v = u * math.cos(turn) + v * math.sin(turn), v * math.cos(turn) - u * math.sin(turn); g = np.maximum(g, np.exp(-(u / rx) ** 2 - (v / rz) ** 2))
        return g[..., None]
    k = (.62 if dark else 1.) * (.7 if old else 1.); red = np.array([1.10, .80, .80]); cool = np.array([.80, .74, .78]); light = np.array([1.10, 1.09, 1.06])
    tint = lambda c, g, col, a: c * (1 + (col - 1) * g * a)
    c = tint(c, spot(.040, 1.578, .021, .014, .45), red, (.78 if she else .42) * k)
    c = tint(c, spot(0, 1.578, .012, .012), red, (.50 if she else .40) * k)
    c = tint(c, spot(0, 1.512, .014, .010), red, .30 * k)
    c = tint(c, spot(.047, 1.553, .024, .009, .60), cool, .42 if she else .52)
    c = tint(c, spot(.045, 1.598, .017, .006, .30), light, .85)
    c = tint(c, spot(0, 1.605, .0045, .022), light, .70)
    c = tint(c, spot(.032, 1.630, .020, .007), np.array([.86, .74, .76]), (.60 if she else .26))
    return c


def atlas(name, r, data):
    """Everything is stored at half brightness so the skin's highlights fit; the shader doubles it."""
    A = np.zeros((AH, AW, 4)); A[..., 3] = 1
    photo = Image.open(str(r["skin"])).convert("RGB")
    full = lin(np.asarray(photo, float) / 255)
    face = full[900:1100, 1560:1690].reshape(-1, 3)  # forehead and cheeks give the reference tone
    ref = np.median(face, 0)
    A[..., :3] = .5
    for k, (s, d) in SKIN.items():
        crop = Image.fromarray((np.asarray(photo)[s[1]:s[3], s[0]:s[2]])).resize((d[2] - d[0], d[3] - d[1]), Image.LANCZOS)
        if k == "head":
            crop = crop.filter(ImageFilter.UnsharpMask(2.2, 60, 0))
        c = lin(np.asarray(crop, float) / 255)
        if k in ("mouth", "socket"):
            c = c / .55
        else:
            c = c / ref
            g = c.mean(-1, keepdims=True); dark = name in DARK
            c = g ** .62 * (1 + (c / np.maximum(g, 1e-3) - 1) * .22) if dark else g + (c - g) * .80  # an even complexion: no red nose, no blotches
        if k == "head":  # painted skin: the photo only gives a breath of life
            keep = {"elder": .85, "worn": .7, "wise": .6}.get(name, .30); g = c.mean(-1, keepdims=True); w = (1 - keep) * smooth((g - .62) / .16); c = c * (1 - w) + np.dstack([blur(c[..., q] * .5, 9) * 2 for q in range(3)]) * w
        if k == "head":  # lips keep their own colour on every skin tone
            c = lipstick(blood(c, SEX[name] == "f", name in DARK, name in ("elder", "worn", "wise")), SEX[name] == "f", name in DARK)
        A[d[1]:d[3], d[0]:d[2], :3] = c * .5
    eye = rgba(os.path.join(data, "eyes", "materials", "brown_eye.png"))
    for n, (bx, at) in enumerate((((16, 420, 592, 996), (764, 0)), ((420, 20, 996, 596), (764, 256)))):
        e = np.asarray(Image.fromarray((eye[bx[1]:bx[3], bx[0]:bx[2]] * 255).astype(np.uint8)).resize((250, 250), Image.LANCZOS), float) / 255
        c = lin(e[..., :3])
        yy, xx = np.mgrid[0:250, 0:250]
        sat = (e[..., 0] - e[..., 2]) + (e[..., :3].sum(-1) < .5) * .5
        m = sat > .3; cy, cx = yy[m].mean(), xx[m].mean()
        q = np.hypot(xx - cx, yy - cy) / IRIS  # 1 = edge of the iris
        iris = 1 - smooth((q - .94) / .10)
        a = np.arctan2(yy - cy, xx - cx); rnd = np.random.default_rng(4)
        fib = sum(np.sin(a * f + p) * w for f, p, w in zip((37, 61, 97, 23), rnd.uniform(0, 6, 4), (.42, .36, .30, .30)))
        g = np.clip(.52 + .42 * fib * smooth((q - .3) / .2), .08, 1.4) * (1.35 - .85 * smooth((q - .60) / .34)) + .38 * np.exp(-((q - .50) / .07) ** 2) * (1 + .5 * fib)
        g *= smooth((q - .36) / .07) * (1 - .62 * smooth((q - .84) / .12))  # pupil, and the dark ring around the iris
        c = c / np.median(c[q > 1.3], 0) * .80 * np.array([1.05, .985, .93]) * (1 - .42 * smooth((q - 1.05) / .85))[..., None]  # a warm white, never blue
        c = c * (1 - iris[..., None]) + g[..., None] * iris[..., None]
        y, x = at[1], at[0]
        A[y:y + 250, x:x + 250, :3] = c * .5; A[y:y + 250, x:x + 250, 3] = 1 - .5 * iris
    A[1812:2046, 600:1010] = np.dstack([np.full((234, 410, 3), .5), brows(name)])
    ld = os.path.join(data, "eyelashes", "eyelashes02" if SEX[name] == "f" else "eyelashes01"); l = rgba(os.path.join(ld, next(f for f in os.listdir(ld) if f.endswith(".png"))), None, (250, 250))
    A[520:770, 764:1014] = np.dstack([np.full((250, 250, 3), .5), np.ones((250, 250))])
    t = rgba(os.path.join(data, "teeth", "teeth_base", "teeth.png"), None, (250, 250)); A[780:1030, 764:1014, :3] = lin(t[..., :3]) * .5
    out = np.dstack([enc(A[..., :3]), A[..., 3]])
    return Image.fromarray((out * 255 + .5).astype(np.uint8), "RGBA")


# Eyebrows: half their thickness in millimetres, then how far over the middle of the eye the inner end, the arch and the tail lie, how far from the middle of the face they begin, and how long they are
BROW = {"calm": (3.5, 7.2, 13.6, 11.8, 9.7, 44), "young": (3.3, 8.2, 14.4, 12.6, 10.2, 42), "worn": (4.1, 7.7, 12.8, 10.2, 8.7, 46), "stern": (4.0, 6.4, 13.4, 12.2, 8.7, 45), "refined": (3.0, 7.4, 14.6, 13.6, 10.2, 46), "fierce": (4.2, 5.8, 14.2, 13.0, 8.2, 47), "elder": (4.3, 11.0, 13.6, 8.8, 10.0, 45), "steady": (4.0, 7.6, 13.4, 11.4, 9.2, 45),
        "sharp": (2.5, 7.6, 15.8, 14.4, 10.2, 45), "gentle": (2.3, 11.8, 15.8, 12.6, 12.0, 42), "bold": (2.8, 8.2, 16.6, 14.2, 10.2, 45), "fair": (2.4, 9.0, 15.6, 13.2, 11.2, 43), "soft": (2.3, 12.2, 15.4, 12.6, 12.0, 40), "wise": (2.5, 11.0, 15.4, 12.2, 11.5, 43), "fiery": (2.9, 7.4, 16.4, 15.2, 9.7, 46)}
# Calm and sure, never worried: nearly straight, rising outwards, with the highest point far out.
BROW = {n: (w * 1.06, a - (1.2 if SEX[n] == "m" else .8), a + (b - a) * (.62 if SEX[n] == "m" else .60) - (.9 if SEX[n] == "m" else .2), a + (b - a) * .62 + (c - b) * .55 - (.6 if SEX[n] == "m" else 0), x, l * .93) for n, (w, a, b, c, x, l) in BROW.items()}
TILE = (56., 28.)  # what the picture of one brow covers, in millimetres; it starts 5 mm before the inner end


def brows(name):
    """One brow, hair by hair, lying straight: the strip it is painted on gives it its curve. Both sides show the same picture."""
    w0, *_, long = BROW[name]; S = 4; k = 410 / TILE[0] * S; m = SEX[name] == "m"
    im = Image.new("L", (410 * S, 234 * S), 0); d = ImageDraw.Draw(im); rnd = np.random.default_rng(sum(map(ord, name)))
    wid = lambda t: w0 * (.80 if m else .95) * (.46 + .54 * min(1, t / .26) ** .8) * (1 - .90 * max(0, (t - .42) / .58) ** 1.35)
    for i in range(1050 if m else 800):
        t = rnd.random() ** .95; v = rnd.uniform(-1, 1); v = math.copysign(abs(v) ** .85, v)
        if t < .16 and rnd.random() > .22 + 4.9 * t:
            continue  # the inner end begins thin
        x, y = 5 + long * t, v * wid(t) * .88; up = max(0, 1 - t / .30)
        a = 1.12 * up ** .8 + (1 - up) * (.40 * (1 - t) * (1 if v < 0 else -.75) - .05) + rnd.normal(0, .10); L = rnd.uniform(3.6, 6.4) * (1 - .30 * t) * (1 if m else .82); q = []
        for j in range(8):
            q.append((x * k, (TILE[1] / 2 - y) * k)); x += math.cos(a) * L / 7; y += math.sin(a) * L / 7; a -= (.10 + .16 * up) if a > -.10 else 0
        for j in range(7):
            d.line([q[j], q[j + 1]], fill=int(rnd.uniform(120, 255)), width=max(1, round(S * (1.7 if m else 1.45) * (1 - j / 8.5))))
    im = im.resize((410, 234), Image.LANCZOS); a = np.asarray(im, float) / 255; soft = np.asarray(im.filter(ImageFilter.GaussianBlur(2.6)), float) / 255
    along = np.arange(410) / 410 * TILE[0] - 5
    return np.clip(np.maximum(a, soft * .80), 0, 1) * (.12 + .88 * smooth((along + 1) / 11))  # it grows out of nothing beside the nose


def drape(name, P, F, eye, mor):
    """A strip for each brow that lies on the forehead of this very face and moves with it."""
    _, z0, z1, z2, x0, long = BROW[name]; ez = eye[:, 2].mean(); nx, ny = 34, 11; mm = .001
    near = F[(P[F][:, :, 2].min(1) > ez - .015) & (P[F][:, :, 2].max(1) < ez + .055) & (P[F][:, :, 1].max(1) < -.02) & (np.abs(P[F][:, :, 0]).max(1) < .085)]
    T = np.concatenate([near[:, [0, 1, 2]], near[near[:, 2] != near[:, 3]][:, [0, 2, 3]]]); A, B, C = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]
    det = (B[:, 0] - A[:, 0]) * (C[:, 2] - A[:, 2]) - (C[:, 0] - A[:, 0]) * (B[:, 2] - A[:, 2]); ok = np.abs(det) > 1e-10; T, A, B, C, det = T[ok], A[ok], B[ok], C[ok], det[ok]; N = vnormals(P, F)
    mid = lambda t: (1 - t) * (1 - t / .66) * z0 + t * (1 - t) / (.66 * .34) * z1 + t * (t - .66) / .34 * z2
    pos, nor, uv, mv, faces = [], [], [], {k: [] for k in mor}, []
    for q in (1, -1):
        base = len(pos)
        for i in range(nx):
            t = (i / (nx - 1) * TILE[0] - 5) / long; c = max(-.1, min(1.12, t)); sl = (mid(c + .02) - mid(c - .02)) / (.04 * long); n = math.hypot(1, sl)
            for j in range(ny):
                v = (j / (ny - 1) - .5) * TILE[1]; x = q * (x0 + long * t * .97 - v * sl / n) * mm; z = ez + (mid(c) + v / n) * mm
                x = q * max(q * x, .0006); b = ((x - A[:, 0]) * (C[:, 2] - A[:, 2]) - (C[:, 0] - A[:, 0]) * (z - A[:, 2])) / det; g = ((B[:, 0] - A[:, 0]) * (z - A[:, 2]) - (x - A[:, 0]) * (B[:, 2] - A[:, 2])) / det
                hit = np.nonzero((b > -1e-4) & (g > -1e-4) & (b + g < 1.0001))[0]
                if len(hit):
                    y = A[hit, 1] + b[hit] * (B[hit, 1] - A[hit, 1]) + g[hit] * (C[hit, 1] - A[hit, 1]); h = hit[y.argmin()]; w = np.array([1 - b[h] - g[h], b[h], g[h]]); p = w @ P[T[h]]; nn = w @ N[T[h]]; nn /= np.linalg.norm(nn)
                    pos.append(p + nn * .0008); nor.append(nn); [mv[k].append(w @ mor[k][T[h]]) for k in mor]
                else:
                    pos.append(None); nor.append(None); [mv[k].append(np.zeros(3)) for k in mor]
                uv.append((.012 + .976 * i / (nx - 1), .02 + .96 * j / (ny - 1)))  # not quite to the edge, where the next picture begins
        for i in range(nx - 1):
            for j in range(ny - 1):
                f = [base + i * ny + j, base + (i + 1) * ny + j, base + (i + 1) * ny + j + 1, base + i * ny + j + 1]
                if all(pos[k] is not None for k in f):
                    faces.append(f if q > 0 else f[::-1])
    o = np.zeros(3); return np.array([o if p is None else p for p in pos]), np.array([o if p is None else p for p in nor]), np.array(uv), np.array(faces), {k: np.array(v) for k, v in mv.items()}


def place(uv, size, src, dst):
    """uv (v up) in a source picture -> uv (v up) in the atlas."""
    x, y = uv[..., 0] * size, (1 - uv[..., 1]) * size
    X = dst[0] + (x - src[0]) / (src[2] - src[0]) * (dst[2] - dst[0]); Y = dst[1] + (y - src[1]) / (src[3] - src[1]) * (dst[3] - dst[1])
    return np.stack([X / AW, 1 - Y / AH], -1)


def vnormals(P, F):
    N = np.zeros_like(P)
    n = np.cross(P[F[:, 2]] - P[F[:, 0]], P[F[:, 3]] - P[F[:, 1]])
    for k in range(4):
        np.add.at(N, F[:, k], n)
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)


def liner(name, lid, move):
    """The lash line of a drawn eye: one clean dark shape that swells towards the outer corner and ends in a point."""
    she = SEX[name] == "f"; pos, nor, mv, faces = [], [], {k: [] for k in move}, []; n, m = 25, 5
    for q in (1, -1):
        own = lid[:, 0] * q > 0; p = lid[own]; x = np.abs(p[:, 0]); lo, hi = np.percentile(x, 2), np.percentile(x, 90 if she else 96); X, Y, Z, D = [], [], [], {k: [] for k in move}
        for a in np.linspace(lo, hi, 15):  # the roots of the lashes sit lowest and deepest
            i = np.nonzero(np.abs(x - a) < .0016)[0]
            if len(i) < 3:
                continue
            i = i[np.argsort(p[i, 2])[:max(2, len(i) // 5)]]; X.append(a); Y.append(p[i, 1].mean()); Z.append(p[i, 2].mean()); [D[k].append(move[k][own][i].mean(0)) for k in move]
        c = (lo + hi) / 2; h = (hi - lo) / 2; X = (np.array(X) - c) / h; fy, fz = np.polyfit(X, Y, 3), np.polyfit(X, Z, 4); fd = {k: [np.polyfit(X, np.array(D[k])[:, j], 3) for j in range(3)] for k in move}; base = len(pos)
        for i in range(n):
            t = i / (n - 1); u = -1 + 2 * t; w = (.0021 if she else .0013) * smooth(np.array(t / .45)) ** .8 * (1 - smooth(np.array((t - .80) / .20)) * .92) + .0002; wing = smooth(np.array((t - .66) / .34)); out = np.array([q * wing * (.0026 if she else .0014), wing * .0012, wing * (.0004 if she else .0002)])
            r = np.array([q * (c + h * u), np.polyval(fy, u) - .0004, np.polyval(fz, u) - .0002]) + out
            for j in range(m):
                v = j / (m - 1); pos.append(r + np.array([0, -.55 * math.sin(v * math.pi) - .18 * v, v]) * w); nor.append([0, -.8, .6]); [mv[k].append([np.polyval(f, u) for f in fd[k]]) for k in move]
        for i in range(n - 1):
            for j in range(m - 1):
                f = [base + i * m + j, base + (i + 1) * m + j, base + (i + 1) * m + j + 1, base + i * m + j + 1]; faces.append(f if q > 0 else f[::-1])
    return np.array(pos), np.array(nor, float), np.array(faces), {k: np.array(v) for k, v in mv.items()}


def lower(P, F):
    """Which of the lash points belong to the lower lids."""
    own = np.arange(len(P))
    while True:
        was = own.copy()
        for k in range(4):
            np.minimum.at(own, F[:, k], own[F].min(1))
        if (own == was).all():
            break
        own = own[own]
    side = P[:, 0] > 0; mid = {s: P[side == s, 2].mean() for s in (True, False)}; out = np.zeros(len(P), bool)
    for c in np.unique(own):
        m = own == c; out[m] = P[m, 2].mean() < mid[bool(side[m][0])]
    return out


# How much of the sculptor's hand a face takes: the old keep their folds.
HAND = {"elder": .35, "worn": .55, "wise": .6, "steady": .8, "stern": .85}


def shape(P, she, k=1.):
    """The proportions of a drawn hero: a short middle of the face, a small fine nose, a narrower mouth, a jaw that runs into a clear chin.
    Works on any points of the head, so teeth, lashes and skin move together. Above the lids nothing changes."""
    P = P.copy(); x, y, z = P[:, 0].copy(), P[:, 1].copy(), P[:, 2].copy()
    front = smooth((-.030 - y) / .05); ax = np.abs(x)
    nose = np.exp(-(ax / .017) ** 4) * smooth((1.612 - z) / .02) * smooth((z - 1.556) / .008) * front
    root = -.112 if she else -.114  # where the face would be without a nose
    P[:, 1] += np.where(y < root, (root - y) * nose * (.30 if she else .20) * k, 0)
    P[:, 0] *= 1 - nose * (.20 if she else .16) * k
    mouth = np.exp(-(ax / .040) ** 4) * smooth((1.566 - z) / .010) * smooth((z - 1.518) / .012) * front
    P[:, 0] *= 1 - mouth * (.17 if she else .13) * k
    low = smooth((1.560 - z) / .055) * smooth((z - 1.462) / .035)
    P[:, 0] *= 1 - low * (.055 if she else .035) * k * smooth((ax - .004) / .02)
    t = np.clip((1.600 - z) / .10, 0, 1); lift = (.0062 if she else .0048) * k * smooth(t) * smooth((z - 1.440) / .055) * smooth((.02 - y) / .04)
    P[:, 2] += lift
    return P


def relax(P, F, skin, hold, k=1.):
    """Smooths folds out of the skin without shrinking it. hold: 1 keeps a point where it is."""
    F = F[skin]; E = np.unique(np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 3]], F[:, [3, 0]]]), 1), axis=0); E = E[E[:, 0] != E[:, 1]]
    n = np.zeros(len(P)); np.add.at(n, E.ravel(), 1); n = np.maximum(n, 1)[:, None]; free = (1 - hold)[:, None]
    def pull(Q, a, steps):
        for i in range(steps):
            for f in a:
                M = np.zeros_like(Q); np.add.at(M, E[:, 0], Q[E[:, 1]]); np.add.at(M, E[:, 1], Q[E[:, 0]]); Q = Q + (M / n - Q) * f * free * (n > 1)
        return Q
    return pull(P, (.55 * k, -.40 * k), 16), pull(P, (.6,), 26)


def refine(r, sel, keys):
    """Splits the chosen faces in four and rounds them (Catmull and Clark), with everything that hangs on the points."""
    F, UV = r["faces"], r["uv"]; G = F[sel]; n0 = r["pos"].shape[0]; m = len(G); a, b = G, np.roll(G, -1, 1); key = np.minimum(a, b).astype(np.int64) * n0 + np.maximum(a, b); ue, inv = np.unique(key, return_inverse=True); inv = inv.reshape(-1, 4)
    ends = np.stack([ue // n0, ue % n0], 1); count = np.bincount(inv.ravel(), minlength=len(ue)); loop = ends[:, 0] == ends[:, 1]; open_ = (count < 2) & ~loop
    rim = np.zeros(n0, bool); rim[ends[open_].ravel()] = True; used = np.zeros(n0, bool); used[G.ravel()] = True; free = used & ~rim
    def lift(X, soft=True):
        X = np.asarray(X, float); c = X[G].mean(1); e = X[ends].mean(1); Y = X.copy()
        if soft:
            fs = np.zeros((len(ue), X.shape[1])); np.add.at(fs, inv.ravel(), np.repeat(c, 4, 0)); s = count >= 2; mid = e.copy(); e[s] = (mid[s] + fs[s] / count[s, None]) / 2; e[loop] = X[ends[loop, 0]]
            val = np.zeros(n0); real = ~loop; np.add.at(val, ends[real].ravel(), 1); R = np.zeros_like(X); np.add.at(R, ends[real].ravel(), np.repeat(mid[real], 2, 0)); Q = np.zeros_like(X); nf = np.zeros(n0); np.add.at(Q, G.ravel(), np.repeat(c, 4, 0)); np.add.at(nf, G.ravel(), 1)
            k = free & (val > 2); v = val[k, None]; Y[k] = (Q[k] / nf[k, None] + 2 * R[k] / v + (v - 3) * X[k]) / v
        return np.concatenate([Y, e, c])
    out = {k: lift(r[k], k != "wei") for k in keys}; o = np.nonzero(open_)[0]; out["weld"] = np.stack([n0 + o, ends[o, 0], ends[o, 1]], 1); E = n0 + inv; C = n0 + len(ue) + np.arange(m); u = UV[sel]; ue_ = (u + np.roll(u, -1, 1)) / 2; uc = u.mean(1); nf_, nu = [], []
    for i in range(4):
        nf_.append(np.stack([G[:, i], E[:, i], C, E[:, i - 1]], 1)); nu.append(np.stack([u[:, i], ue_[:, i], uc, ue_[:, i - 1]], 1))
    out["faces"] = np.concatenate([F[~sel]] + nf_); out["uv"] = np.concatenate([UV[~sel]] + nu); out["body"] = np.concatenate([r["body"], np.ones(len(ue) + m, bool)]); return out


def build(name, out):
    r = dict(np.load(os.path.join(CACHE, name + ".npz"))); ref = dict(np.load(os.path.join(CACHE, "body_" + SEX[name] + ".npz"))); q = r["pos"][r["faces"]]
    sel = (r["wei"][:, IX["head"]][r["faces"]].min(1) > .6) & (q[:, :, 1].max(1) < -.030) & (q[:, :, 2].min(1) > 1.490) & (q[:, :, 2].max(1) < 1.665)
    if (r["faces"] != ref["faces"]).any():
        raise SystemExit("the bodies don't share their points")
    whole = {k: r[k] for k in ("pos", "wei", "body")}; r.update(refine(r, sel, ("pos", "wei", "blink", "shout"))); ref.update(refine(ref, sel, ("pos",))); std = np.load(os.path.join(CACHE, "body_m.npz"))
    data = os.path.dirname(os.path.dirname(os.path.dirname(str(r["skin"]))))
    W = r["wei"]; hw = W[:, IX["head"]:IX["head"] + 1]
    # one skull size, so every hairstyle and mask fits everybody
    up = lambda q: q["pos"][(q["wei"][:, IX["head"]] > .95) & q["body"] & (q["pos"][:, 2] > q["pos"][q["body"], 2].max() - .085)]
    a, b = up(whole), up(std); s = min(1.07, (b.max(0) - b.min(0))[:2].mean() / (a.max(0) - a.min(0))[:2].mean())
    J = np.array([0, -.005, 1.50]); off = np.array([0, (b[:, 1].max() + b[:, 1].min()) / 2 - (J[1] + ((a[:, 1].max() + a[:, 1].min()) / 2 - J[1]) * s), b[:, 2].max() - (J[2] + (a[:, 2].max() - J[2]) * s)])
    H = lambda p: J + (p - J) * s + off
    P = r["pos"] * (1 - hw) + H(r["pos"]) * hw
    slim = {"m": .115, "f": .080}[SEX[name]] * (.35 if name in ("worn", "steady") else 1)  # the jaw runs in towards the chin
    P[:, :1] *= 1 - slim * smooth((1.612 - P[:, 2:3]) / .066) * smooth((P[:, 2:3] - 1.455) / .05)
    t = smooth((r["pos"][:, 2:3] - 1.40) / .06) * (1 - W[:, [IX[x + q] for q in "LR" for x in ["arm", "fore", "hand"] + DIGITS]].sum(1, keepdims=True))
    P = ref["pos"] * (1 - t) + P * t
    she, hand = SEX[name] == "f", HAND.get(name, 1.); Hs = H; H = lambda p: shape(Hs(p), she, hand); P = shape(P, she, hand)
    F, UV = r["faces"], r["uv"]
    dom = np.array([[W[f][:, IX[k]].sum() if isinstance(k, str) else 0 for k in ()] for f in F[:0]])
    zw = {"head": ["head"], "neck": ["neck"], "chest": ["chest"], "vee": [], "arm": ["armL", "armR"], "fore": ["foreL", "foreR"], "hand": [x + q for q in "LR" for x in ["hand"] + DIGITS]}
    score = np.stack([W[:, [IX[x] for x in v]].sum(1)[F].mean(1) if v else np.zeros(len(F)) for v in zw.values()], 1); low = W[:, [IX[x] for x in ("hips", "spine", "thighL", "thighR", "shinL", "shinR", "footL", "footR")]].sum(1)[F].mean(1)
    zone = np.where((score.max(1) > .35) & (low < .4), score.argmax(1), -1); zone[(zone == 2) & (P[F][:, :, 2].min(1) < 1.14)] = -1
    zone[(zone == 2) & (np.abs(P[F][:, :, 0]).max(1) < np.where(P[F][:, :, 2].min(1) > 1.34, .118, .082)) & (P[F][:, :, 1].max(1) < np.where(P[F][:, :, 2].min(1) > 1.34, .05, .01)) & (P[F][:, :, 2].min(1) > 1.20)] = 3  # what an open collar shows
    # the hands bring half a forearm along, so no sleeve or bracer opens onto nothing
    ad = np.array([.6428, 0, -.7660]); c = P[F].mean(1); along = (np.abs(c[:, 0]) - .170) * ad[0] + (c[:, 2] - 1.375) * ad[2]
    zone[(zone == 5) & (along > .39)] = 6
    px = UV.mean(1) * [2048, -2048] + [0, 2048]
    reg = np.full(len(F), -1); names = list(SKIN)
    for i, k in enumerate(names):
        x0, y0, x1, y1 = SKIN[k][0]; reg[(reg < 0) & (px[:, 0] > x0) & (px[:, 0] < x1) & (px[:, 1] > y0) & (px[:, 1] < y1)] = i
    if ((zone >= 0) & (reg < 0)).any():
        print("  faces without skin:", ((zone >= 0) & (reg < 0)).sum())
    zone[reg < 0] = -1
    # the inside of the mouth and the sockets must never come through the skin: what no skin holds on to lies a little deeper
    inner = np.isin(reg, [names.index("mouth"), names.index("socket")]); deep = np.zeros(len(P), bool); deep[F[inner].ravel()] = True; deep[F[~inner].ravel()] = False; P[deep, 1] += .005
    co, no, wt, mor = [P], [None], [W], {k: [r[k] * (1 + (s - 1) * hw)] for k in ("blink", "shout")}
    lashes = H(r["lash_pos"]); LF = r["lash_faces"]; under = lower(r["lash_pos"], LF); lid = lashes[~under]; near = np.nonzero((P[:, 2] > 1.58) & (P[:, 2] < 1.65) & (P[:, 1] < -.05))[0]  # the dark line where the lashes grow
    edge = np.min(np.linalg.norm(P[near][:, None] - lid[None], axis=2), 1); lash = np.ones(len(P)); lash[near] = 1 - (.62 if SEX[name] == "f" else .42) * np.exp(-(edge / (.0025 if SEX[name] == "f" else .0020)) ** 2)
    edge = np.min(np.linalg.norm(P[near][:, None] - lashes[under][None], axis=2), 1); lash[near] = np.minimum(lash[near], 1 - .30 * np.exp(-(edge / .0018) ** 2))
    # folds go, and light falls on the face as on a painted one: lids, lips and nostrils keep their edges
    inside = np.zeros(len(P), bool); inside[F[inner].ravel()] = True; hd = hw[:, 0] > .5; q = P * [1, 1, 1]; ax = np.abs(q[:, 0]); near = lambda c, r: np.exp(-(((np.stack([ax, q[:, 1], q[:, 2]], 1) - c) / r) ** 2).sum(1) ** 1.5)
    lidc = np.abs(lid).mean(0) * [1, -1, 1]; mouth = np.zeros(len(P), bool); mouth[F[reg == names.index("mouth")].ravel()] = True; mouth &= np.isin(np.arange(len(P)), F[reg == names.index("head")]); at = np.nonzero(mouth)[0]
    line = np.polyfit(ax[at] ** 2, P[at, 2], 2); seam = lambda x: np.polyval(line, np.minimum(np.abs(x), ax[at].max()) ** 2); mc = [0, P[at, 1].min(), seam(0)]; up = P[:, 2] > seam(P[:, 0])  # where the lips meet
    keep = np.maximum.reduce([near(lidc, (.026, .04, .0145)), near(mc, (.027, .03, .0125)), .80 * near((.009, -.128, 1.574), (.010, .03, .007)), 1. * inside, 1. * ~hd, smooth((1.50 - q[:, 2]) / .03), smooth((q[:, 1] + .02) / .03)])
    P, calm = relax(P, F, reg == names.index("head"), keep, hand)
    for A in (P, calm):  # the mouth is closed
        d = A[at, 2] - seam(A[at, 0]); A[at, 2] -= d * .94; A[at, 1] = np.minimum(A[at, 1], mc[1] + ax[at] ** 2 * 11.5 + .0004)
    tongue = inside & ~mouth & (P[:, 2] < 1.57) & (P[:, 1] < mc[1] + .030); P[tongue, 1] = np.maximum(P[tongue, 1], mc[1] + ax[tongue] ** 2 * 11.5 + .0075)  # nothing of it between the lips
    N = vnormals(P, F); soft = hand * hd * (1 - np.maximum.reduce([.75 * near(lidc, (.022, .04, .012)), .8 * near(mc, (.024, .03, .011)), 1. * inside, smooth((1.49 - q[:, 2]) / .03), smooth((q[:, 1] + .01) / .03)])) * .78
    N = N * (1 - soft[:, None]) + vnormals(calm, F) * soft[:, None]; N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9); co[0], no[0] = P, N
    e, a, b = r["weld"].T  # where fine skin meets coarse skin no crack may open
    for X in (P, N, mor["blink"][0], mor["shout"][0]):
        X[e] = (X[a] + X[b]) / 2
    items = []  # (zone, slot, face vertices, uv, vertex shade)
    down = smooth((-N[:, 2] - .1) / .7) * smooth((1.56 - P[:, 2]) / .05) * smooth((P[:, 2] - 1.40) / .04)
    shade = (1 - .42 * down) * lash
    for z in range(7):
        for i in np.nonzero(zone == z)[0]:
            k = names[reg[i]]
            wet = k in ("mouth", "socket")
            items.append((z, SLOT["W"] if wet else SLOT["S"], F[i], place(UV[i], 2048, *SKIN[k]), np.repeat((shade[F[i]] * (.45 if k == "mouth" else 1))[:, None], 3, 1)))
    base = len(P)
    for kind in ("eye", "teeth", "brow", "lash"):
        if kind == "lash":
            p, n, f, lm = liner(name, lid, {k: r["lash_" + k][~under] * s for k in mor}); uv = np.full((len(f), 4, 2), .5)
        elif kind == "brow":
            p, n, bu, f, bm = drape(name, P, F, H(r["eye_pos"]), {k: mor[k][0] for k in mor}); uv = bu[f]
        else:
            p = H(r[kind + "_pos"]); f, uv = r[kind + "_faces"], r[kind + "_uv"]; n = vnormals(p, f)
        if kind == "eye":
            ep = p.copy()
            for q in (1, -1):
                m = p[:, 0] * q > 0; c = (p[m].min(0) + p[m].max(0)) / 2; d = (p[m] - c) / np.maximum(np.linalg.norm(p[m] - c, axis=1, keepdims=True), 1e-9); n[m] = d
            side = np.abs(p[:, 0]) < np.abs(r["lash_pos"][:, 0]).min() - .0005; p[side, 1] += .006  # a large eye must not come through the side of the nose
        co.append(p); no.append(n); w = np.zeros((len(p), len(JOINTS))); w[:, IX["head"]] = 1; wt.append(w)
        for sh in mor:
            mor[sh].append(np.array([0, .004 if sh == "blink" else 0, 0]) + np.zeros_like(p) if kind == "eye" else bm[sh] if kind == "brow" else lm[sh] if kind == "lash" else r[kind + "_" + sh] * s)
        for g, u in zip(f, uv):
            c = np.ones((4, 3))
            if kind == "eye":
                if u[:, 0].min() > .86 and u[:, 1].max() < .14:
                    continue  # the clear cornea shell
                left = u[:, 1].mean() < u[:, 0].mean() * 0 + .5
                U = place(u, 1024, (16, 420, 592, 996), (764, 0, 1014, 250)) if u[:, 0].mean() + (1 - u[:, 1].mean()) * -1 < 0 else place(u, 1024, (420, 20, 996, 596), (764, 256, 1014, 506))
                d = n[g]; c = np.repeat((1 - .55 * smooth((d[:, 2] - .05) / .55) - .25 * smooth((np.abs(d[:, 0]) - .35) / .4))[:, None], 3, 1); sl = "E"
            elif kind == "teeth":
                U = place(u, 2048, (0, 0, 2048, 2048), (764, 780, 1014, 1030)); c = c * .36; sl = "W"
            elif kind == "brow":
                U = place(u, 512, (0, 0, 512, 512), (600, 1812, 1010, 2046)); c = c * .42 * [1, .93, .86]; sl = "H"
            else:
                U = place(u, 512, (0, 0, 512, 512), (764, 520, 1014, 770)); c = c * .03; sl = "C"
            items.append((0, SLOT[sl], g + base, U, c))
        base += len(p)
    items.sort(key=lambda x: x[0])
    co, no, wt = np.concatenate(co), np.concatenate(no), np.concatenate(wt); mor = {k: np.concatenate(v) for k, v in mor.items()}
    seen, verts, uvs, idx, zones = {}, [], [], [], {}
    for z, sl, f, u, c in items:
        zn = list(zw)[z]; zones.setdefault(zn, [len(idx), 0]); q = []
        for k in range(4):
            key = (int(f[k]), int(u[k, 0] * 8192), int(u[k, 1] * 8192), sl)
            if key not in seen:
                seen[key] = len(verts); verts.append((int(f[k]), sl, c[k])); uvs.append(u[k])
            q.append(seen[key])
        t3 = [q[0], q[1], q[2]] + ([q[0], q[2], q[3]] if q[2] != q[3] else [])
        idx += t3; zones[zn][1] += len(t3)
    top = [sorted(((w[i], i) for i in np.nonzero(w > .004)[0]), reverse=True)[:4] for w in wt]
    jn = {n: [round(float(v), 5) for v in (p[0], p[2], -p[1])] for n, p in zip(ref["joint_names"], ref["joints"])}
    size = write(os.path.join(out, "face_%s.bin" % name), [dict(name="face_" + name, co=co, no=no, wt=top, out=verts, idx=idx, uv=np.array(uvs), morph=mor)], dict(zones=zones, sex=SEX[name], joints=jn, tex=1))
    im = atlas(name, r, data); im.save(os.path.join(out, "face_%s.webp" % name), quality=92, alpha_quality=94, method=6)
    im.resize((AW // 2, AH // 2), Image.LANCZOS).save(os.path.join(out, "lite", "face_%s.webp" % name), quality=84, alpha_quality=90, method=6)
    print("FACE", name, len(verts), "vertices", len(idx) // 3, "triangles", size // 1024, "KB, texture", os.path.getsize(os.path.join(out, "face_%s.webp" % name)) // 1024, "KB, skull x%.3f" % s, {k: v[1] // 3 for k, v in zones.items()})


# ---------- marks on the skin and patterns in the eye: masks that the client paints onto any face ----------
def curve(pts, n=60):
    p = np.array(pts, float); p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]]); t = np.linspace(0, len(pts) - 1 - 1e-6, n); k = t.astype(int); f = (t - k)[:, None]; a, b, c, d = p[k], p[k + 1], p[k + 2], p[k + 3]
    return .5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f ** 2 + (3 * b - a - 3 * c + d) * f ** 3)


class Skin:
    """Finds the place in the atlas for a point on the front of the face (x to the left, z up, metres)."""
    def __init__(self):
        r = np.load(os.path.join(CACHE, "body_m.npz")); std = r["pos"]; W = r["wei"][:, IX["head"]]; F, UV = r["faces"], r["uv"]; px = UV.mean(1) * [2048, -2048] + [0, 2048]; x0, y0, x1, y1 = SKIN["head"][0]
        c = std[F].mean(1); n = np.cross(std[F[:, 2]] - std[F[:, 0]], std[F[:, 3]] - std[F[:, 1]]); ok = (px[:, 0] > x0) & (px[:, 0] < x1) & (px[:, 1] > y0) & (px[:, 1] < y1) & (c[:, 1] < .02) & (n[:, 1] < 0) & (W[F].mean(1) > .5)
        F, UV = F[ok], place(UV[ok], 2048, *SKIN["head"]) * [AW, -AH] + [0, AH]; self.T = np.concatenate([std[F[:, [0, 1, 2]]], std[F[:, [0, 2, 3]]]]); self.U = np.concatenate([UV[:, [0, 1, 2]], UV[:, [0, 2, 3]]])

    def uv(self, x, z):
        A, B, C = self.T[:, 0], self.T[:, 1], self.T[:, 2]; d = (B[:, 2] - C[:, 2]) * (A[:, 0] - C[:, 0]) + (C[:, 0] - B[:, 0]) * (A[:, 2] - C[:, 2]); d = np.where(np.abs(d) < 1e-14, 1e-14, d)
        u = ((B[:, 2] - C[:, 2]) * (x - C[:, 0]) + (C[:, 0] - B[:, 0]) * (z - C[:, 2])) / d; v = ((C[:, 2] - A[:, 2]) * (x - C[:, 0]) + (A[:, 0] - C[:, 0]) * (z - C[:, 2])) / d; w = 1 - u - v; hit = np.nonzero((u > -1e-3) & (v > -1e-3) & (w > -1e-3))[0]
        if not len(hit):
            return None
        y = u[hit] * A[hit, 1] + v[hit] * B[hit, 1] + w[hit] * C[hit, 1]; i = hit[y.argmin()]; return self.U[i].T @ [u[i], v[i], w[i]]


def marks(out):
    sk = Skin(); K = 2; x0, y0, x1, y1 = SKIN["head"][1]; box = (x1 - x0, y1 - y0)
    def sheet():
        return np.zeros((box[1] * K, box[0] * K))
    def stamp(A, x, z, r, v=1.0, soft=1.4):
        p = sk.uv(x, z)
        if p is None:
            return
        q, q2 = sk.uv(x + .0015, z), sk.uv(x, z + .0015); s = np.mean([np.linalg.norm(o - p) / .0015 for o in (q, q2) if o is not None and np.linalg.norm(o - p) < 40] or [4200]); R = r * s * K; c = (p - [x0, y0]) * K
        a, b = int(max(0, c[1] - R - 3)), int(c[1] + R + 4); e, f = int(max(0, c[0] - R - 3)), int(c[0] + R + 4); yy, xx = np.mgrid[a:min(b, A.shape[0]), e:min(f, A.shape[1])]
        if yy.size:
            A[a:min(b, A.shape[0]), e:min(f, A.shape[1])] = np.maximum(A[a:min(b, A.shape[0]), e:min(f, A.shape[1])], v * np.clip((R - np.hypot(xx - c[0], yy - c[1])) / soft + .5, 0, 1))
    def stroke(A, pts, w, both=True, ends=(.15, .15), rough=0., seed=1, v=1.0):
        rnd = np.random.default_rng(seed); P = curve(pts, 220)
        for q in ((1, -1) if both else (1,)):
            for i, (x, z) in enumerate(P):
                t = i / (len(P) - 1); k = min(1, (t + .02) / max(ends[0], 1e-3), (1.02 - t) / max(ends[1], 1e-3)); stamp(A, q * x + rnd.normal(0, rough), z + rnd.normal(0, rough), max(.00025, w / 2 * k ** .7 * (1 + rnd.normal(0, rough * 120))), v)
    M = {}; rnd = np.random.default_rng(8)
    A = M["scar"] = sheet(); stroke(A, [(.026, 1.650), (.029, 1.628), (.033, 1.600), (.034, 1.568)], .0030, False, (.3, .4), .00012)
    for z in (1.640, 1.584, 1.574):
        stroke(A, [(.026, z), (.037, z + .002)], .0011, False)
    A = M["claws"] = sheet()
    for i in range(3):
        stroke(A, [(.024 + .011 * i, 1.596 - .003 * i), (.033 + .010 * i, 1.572 - .003 * i), (.036 + .009 * i, 1.545 - .001 * i)], .0030, False, (.2, .5), .00014, i)
    A = M["band"] = sheet()
    for i in range(26):
        z = 1.596 + .024 * i / 25; stroke(A, [(-.062, z), (-.03, z), (0, z - .001), (.03, z), (.062, z)], .0022, False, (.05 + .10 * rnd.random(), .05 + .10 * rnd.random()), .0002, i)
    A = M["kabuki"] = sheet(); stroke(A, [(.013, 1.622), (.028, 1.634), (.046, 1.642), (.060, 1.660)], .0066, True, (.35, .6)); stroke(A, [(.018, 1.594), (.034, 1.588), (.052, 1.596), (.064, 1.616)], .0056, True, (.4, .6)); stroke(A, [(.024, 1.572), (.040, 1.560), (.056, 1.566)], .0050, True, (.4, .7))
    A = M["tears"] = sheet(); stroke(A, [(.031, 1.592), (.033, 1.570), (.034, 1.545), (.033, 1.520)], .0040, True, (.1, .7))
    A = M["fang"] = sheet(); stroke(A, [(.046, 1.588), (.045, 1.572), (.042, 1.552)], .0098, True, (.05, .95))
    A = M["moon"] = sheet()
    for i in range(90):
        t = np.pi * (.10 + .80 * i / 89); stamp(A, .0105 * np.cos(t + np.pi), 1.664 + .0105 * -np.sin(t) + .004, .0032 * np.sin(np.pi * i / 89) ** .8 + .0003)
    stamp(A, 0, 1.6675, .0019)
    A = M["runes"] = sheet()
    for i, g in enumerate(([(-1, 1), (1, 1)], [(0, 1.4), (0, -1)], [(-1, .2), (1, -.6)])):
        for k in range(4):
            z = 1.594 - k * .0125; m = 1 if (i + k) % 2 else -1; stroke(A, [(.047 + m * g[0][0] * .0042, z + g[0][1] * .0038), (.047 + m * g[1][0] * .0042, z + g[1][1] * .0038)], .0017, False, (.1, .3), 0, k)
    A = M["flame"] = sheet()
    for a, w in (([(.060, 1.555), (.050, 1.575), (.056, 1.592), (.047, 1.612), (.054, 1.628)], .0062), ([(.055, 1.568), (.042, 1.580), (.040, 1.594), (.034, 1.602)], .0040), ([(.058, 1.600), (.062, 1.620), (.056, 1.640), (.060, 1.656)], .0046), ([(.052, 1.556), (.040, 1.562), (.034, 1.574)], .0034)):
        stroke(A, a, w, False, (.05, .8))
    A = M["freckles"] = sheet()
    for i in range(74):
        x = rnd.normal(0, .026); stamp(A, x, 1.583 - abs(x) * .10 + rnd.normal(0, .0058), rnd.uniform(.00045, .00105), rnd.uniform(.35, .75))
    A = M["plaster"] = sheet()
    for i in range(30):
        x = -.0165 + .033 * i / 29; stroke(A, [(x, 1.5915), (x, 1.6035)], .0020, False, (.0, .0))
    A = M["shade"] = sheet()
    stroke(A, [(.0135, 1.606), (.022, 1.615), (.033, 1.617), (.044, 1.612), (.053, 1.615)], .0048, True, (.4, .8))
    A = M["stubble"] = sheet()
    for i in range(3400):
        x = rnd.uniform(-.062, .062); z = rnd.uniform(1.490, 1.560); jaw = abs(x) / .062; edge = 1.512 + .042 * jaw ** 1.6
        if z < edge or (abs(x) < .021 and 1.551 < z < 1.5605):
            stamp(A, x, z, rnd.uniform(.00030, .00050), rnd.uniform(.35, .7), .9)
    A = M["mole"] = sheet(); stamp(A, .030, 1.5835, .00125)
    for k, A in M.items():
        a = Image.fromarray((np.clip(A, 0, 1) * 255).astype(np.uint8)).resize((box[0] // 2 if k not in ("stubble", "freckles") else box[0], box[1] // 2 if k not in ("stubble", "freckles") else box[1]), Image.LANCZOS)
        if k not in ("stubble", "freckles", "plaster", "band"):
            a = a.filter(ImageFilter.GaussianBlur(.5))
        Image.merge("RGBA", (Image.new("L", a.size, 255),) * 3 + (a,)).save(os.path.join(out, "mark_%s.webp" % k), quality=60, alpha_quality=88, method=6)
        print("MARK", k, a.size, os.path.getsize(os.path.join(out, "mark_%s.webp" % k)) // 1024, "KB", round(float(np.asarray(a).mean()), 2))
    data = os.path.dirname(os.path.dirname(os.path.dirname(str(np.load(os.path.join(CACHE, "body_m.npz"))["skin"])))); eye = rgba(os.path.join(data, "eyes", "materials", "brown_eye.png")); C = []
    for bx in ((16, 420, 592, 996), (420, 20, 996, 596)):
        e = np.asarray(Image.fromarray((eye[bx[1]:bx[3], bx[0]:bx[2]] * 255).astype(np.uint8)).resize((250, 250), Image.LANCZOS), float) / 255; m = (e[..., 0] - e[..., 2]) + (e[..., :3].sum(-1) < .5) * .5 > .3; yy, xx = np.mgrid[0:250, 0:250]; C.append((yy[m].mean(), xx[m].mean()))
    S = 4; yy, xx = np.mgrid[0:250 * S, 0:250 * S] / S; cl = lambda d: np.clip(d * IRIS * 1.2 + .5, 0, 1)
    def paint(name, dark, fill=.62):
        O = np.zeros((506, 250, 4))
        for (cy, cx), top in zip(C, (0, 256)):
            q, a = np.hypot(xx - cx, yy - cy) / IRIS, np.arctan2(xx - cx, cy - yy); base = cl(.40 - q) * (fill > 0); d = np.clip(dark(q, a, (xx - cx) / IRIS, (yy - cy) / IRIS), 0, 1) * cl(.93 - q); al = np.maximum(base, d); g = fill * .5 * (1 - .4 * q) * (1 - d) + .004 * d
            t = np.dstack([np.where(al > 0, g, 0)] * 3 + [al]).reshape(250, S, 250, S, 4).mean((1, 3)); t[..., :3] = enc(np.clip(t[..., :3], 0, 1)); O[top:top + 250] = t
        Image.fromarray((O * 255 + .5).astype(np.uint8), "RGBA").save(os.path.join(out, "iris_%s.webp" % name), quality=88, alpha_quality=95, method=6); print("IRIS", name, os.path.getsize(os.path.join(out, "iris_%s.webp" % name)) // 1024, "KB")
    paint("slit", lambda q, a, x, y: cl(.13 * np.sqrt(np.clip(1 - (y / .84) ** 2, 0, 1)) - np.abs(x)))
    paint("rings", lambda q, a, x, y: np.maximum.reduce([cl(.13 - q)] + [cl(.028 - np.abs(q - r)) for r in (.33, .53, .73, .90)]))
    paint("petals", lambda q, a, x, y: np.maximum(cl(.15 - q), cl(.115 * np.sin(np.clip((q - .22) / .62, 0, 1) * np.pi) ** .8 - np.abs(np.sin((a * 6) / 2)) * q / 3 * 1.0) * (q > .22)))
    paint("star", lambda q, a, x, y: np.maximum(cl(.78 * (1 - np.sqrt(np.clip(np.abs(np.sin(2 * a)), 0, 1)) * .86) - q), cl(.03 - np.abs(q - .84))))
    paint("moons", lambda q, a, x, y: np.maximum(cl(.17 - q), np.maximum(*[np.clip(cl(.27 - np.hypot(x - s * .36, y - s * .30)) - cl(.24 - np.hypot(x - s * .22, y - s * .20)), 0, 1) for s in (1, -1)])))
    paint("compass", lambda q, a, x, y: np.maximum.reduce([cl(.16 - q), cl(.045 - np.abs(q - .56)) * (np.abs(np.sin(2 * a)) > .30), cl(.09 * np.clip((.90 - q) / .4, 0, 1) - np.minimum(np.abs(x), np.abs(y))) * (q > .40)]))
    tri = lambda t: np.abs(((t / np.pi) % 2) - 1)  # a zigzag between 0 and 1
    paint("fire", lambda q, a, x, y: np.maximum(cl(.15 - q), cl(.13 * np.clip((.92 - q) / .66, 0, 1) - np.abs(np.sin((a * 7 + 2.6 * np.sin(q * 6.5)) / 2)) * q * .30) * (q > .24)))
    paint("wind", lambda q, a, x, y: np.maximum(cl(.11 - q), cl(.034 + .02 * q - np.abs(np.sin((a * 5 + 7.5 * np.log(np.clip(q, .05, 1))) / 2)) * q * .40) * (q > .20) * cl(.93 - q)))
    paint("storm", lambda q, a, x, y: np.maximum.reduce([cl(.10 - q), cl(.040 - np.abs(q - .42 - .22 * tri(a * 4)) * .72), cl(.030 - np.abs(q - .84))]))
    paint("earth", lambda q, a, x, y: np.maximum.reduce([cl(.040 - np.abs(np.maximum(np.abs(x) * .866 + np.abs(y) * .5, np.abs(y)) - r)) for r in (.30, .54, .78)] + [cl(.11 - np.maximum(np.abs(x) * .866 + np.abs(y) * .5, np.abs(y)))]))
    paint("water", lambda q, a, x, y: np.maximum.reduce([cl(.14 - q)] + [cl(.032 - np.abs(q - r - .055 * np.sin(6 * a + s))) for r, s in ((.36, 0), (.59, np.pi), (.82, 0))]))


if __name__ == "__main__":
    if sys.argv[2:] == ["marks"]:
        marks(os.path.abspath(sys.argv[1])); sys.exit()
    out = os.path.abspath(sys.argv[1]); os.makedirs(os.path.join(out, "lite"), exist_ok=True)
    for n in sys.argv[2:] or SEX:
        build(n, out)
