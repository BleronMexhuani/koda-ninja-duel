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
IRIS = 57.  # its radius in the 250 pixel eye picture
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
            c = g ** .62 * (1 + (c / np.maximum(g, 1e-3) - 1) * .22) if dark else g + (c - g) * 1.15
        if k == "head":  # lips keep their own colour on every skin tone
            yy, xx = np.mgrid[0:c.shape[0], 0:c.shape[1]]; lips = smooth((1.08 - np.hypot((xx - 572) / 34, (yy - 700) / 44)) / .30)[..., None]
            if SEX[name] == "m":  # a man's lips are barely darker than his skin
                c = c + lips * .72 * (c.mean(-1, keepdims=True) * [1.10, .97, .93] - c)
            c = c * (1 - lips * (1 - np.array([.98, .74, .72] if SEX[name] == "f" else [.92, .87, .86])))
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
        c = c / np.median(c[q > 1.3], 0) * .74 * (1 - .30 * smooth((q - 1.6) / .9))[..., None]
        c = c * (1 - iris[..., None]) + g[..., None] * iris[..., None]
        y, x = at[1], at[0]
        A[y:y + 250, x:x + 250, :3] = c * .5; A[y:y + 250, x:x + 250, 3] = 1 - .5 * iris
    A[1812:2046, 600:1010] = np.dstack([np.full((234, 410, 3), .5), brows(name)])
    ld = os.path.join(data, "eyelashes", "eyelashes02" if SEX[name] == "f" else "eyelashes01"); l = rgba(os.path.join(ld, next(f for f in os.listdir(ld) if f.endswith(".png"))), None, (250, 250))
    A[520:770, 764:1014] = np.dstack([np.full((250, 250, 3), .5), l[..., 3]])
    t = rgba(os.path.join(data, "teeth", "teeth_base", "teeth.png"), None, (250, 250)); A[780:1030, 764:1014, :3] = lin(t[..., :3]) * .5
    out = np.dstack([enc(A[..., :3]), A[..., 3]])
    return Image.fromarray((out * 255 + .5).astype(np.uint8), "RGBA")


# Eyebrows, hair by hair: thickness, how high the arch goes, how far the inner end sits up, how long the tail is
BROW = {"calm": (1.0, .30, .02, .88), "young": (.95, .34, .03, .84), "worn": (1.25, .22, .0, .90), "stern": (1.2, .28, .0, .90), "sharp": (.82, .42, .02, .93), "gentle": (.74, .40, .05, .88), "bold": (.86, .44, .03, .92), "refined": (.86, .36, .02, .95), "fierce": (1.25, .34, .0, .92),
        "elder": (1.35, .24, .04, .94), "steady": (1.2, .26, .02, .88), "fair": (.78, .40, .04, .90), "soft": (.72, .34, .06, .86), "wise": (.78, .36, .04, .92), "fiery": (.92, .46, .02, .94)}


MILD = ("gentle", "soft", "wise", "elder")


def brows(name):
    w0, arch, lift, end = BROW[name]; k = .35 if name in MILD else 1; w0 *= 1 + (.62 if SEX[name] == "m" else .40) * k; gap = 46 * k; arch *= 1 - .25 * k; lift -= .15 * k; S = 4;  # the inner ends come down
    im = Image.new("L", (410 * S, 234 * S), 0); d = ImageDraw.Draw(im); rnd = np.random.default_rng(sum(map(ord, name)))
    for row, flip in ((0, False), (1, True)):
        y0 = (98 if row == 0 else 163) * S; mid = lambda t: -arch * 62 * S * (math.sin(math.pi * min(1, t * .80 + .02)) ** 1.3) + 26 * S * t ** 3 - lift * 60 * S * (1 - t) + 6 * S
        wid = lambda t: 15.5 * S * w0 * (min(1, .55 + t * 3.2) * (1 - max(0, (t - .30) / .70) ** 1.25) + .07)
        for i in range(1050):
            t = rnd.random() ** .92; v = rnd.uniform(-1, 1); x = (24 + gap + (362 - gap) * end * t) * S; y = y0 + mid(t) + v * wid(t); a = (-1.15 + 1.25 * min(1, t * 2.6)) if v > -.2 else (-.75 + .95 * min(1, t * 2.4)); a += .30 * t + rnd.normal(0, .10) - .10 * v; L = S * rnd.uniform(16, 30) * (1 - .35 * t); q = []
            for j in range(7):
                f = j / 6; q.append((x + math.cos(a) * L * f, y + math.sin(a) * L * f)); a += .055
            q = [((410 * S - px) if flip else px, py) for px, py in q]
            for j in range(6):
                d.line([q[j], q[j + 1]], fill=int(rnd.uniform(150, 255)), width=max(1, round(S * 1.5 * (1 - j / 7))))
    a = np.asarray(im.resize((410, 234), Image.LANCZOS), float) / 255; soft = np.asarray(im.resize((410, 234), Image.LANCZOS).filter(ImageFilter.GaussianBlur(3)), float) / 255
    return np.clip(np.maximum(a, soft * 1.15), 0, 1)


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


def build(name, out):
    r = np.load(os.path.join(CACHE, name + ".npz")); ref = np.load(os.path.join(CACHE, "body_" + SEX[name] + ".npz")); std = np.load(os.path.join(CACHE, "body_m.npz"))
    data = os.path.dirname(os.path.dirname(os.path.dirname(str(r["skin"]))))
    W = r["wei"]; hw = W[:, IX["head"]:IX["head"] + 1]
    # one skull size, so every hairstyle and mask fits everybody
    up = lambda q: q["pos"][(q["wei"][:, IX["head"]] > .95) & q["body"] & (q["pos"][:, 2] > q["pos"][q["body"], 2].max() - .085)]
    a, b = up(r), up(std); s = min(1.07, (b.max(0) - b.min(0))[:2].mean() / (a.max(0) - a.min(0))[:2].mean())
    J = np.array([0, -.005, 1.50]); off = np.array([0, (b[:, 1].max() + b[:, 1].min()) / 2 - (J[1] + ((a[:, 1].max() + a[:, 1].min()) / 2 - J[1]) * s), b[:, 2].max() - (J[2] + (a[:, 2].max() - J[2]) * s)])
    H = lambda p: J + (p - J) * s + off
    P = r["pos"] * (1 - hw) + H(r["pos"]) * hw
    slim = {"m": .07, "f": .05}[SEX[name]] * (.35 if name in ("worn", "steady") else 1)  # the jaw runs in towards the chin
    P[:, :1] *= 1 - slim * smooth((1.600 - P[:, 2:3]) / .060) * smooth((P[:, 2:3] - 1.455) / .05)
    t = smooth((r["pos"][:, 2:3] - 1.40) / .06) * (1 - W[:, [IX[x + q] for q in "LR" for x in ["arm", "fore", "hand"] + DIGITS]].sum(1, keepdims=True))
    P = ref["pos"] * (1 - t) + P * t
    F, UV = r["faces"], r["uv"]
    dom = np.array([[W[f][:, IX[k]].sum() if isinstance(k, str) else 0 for k in ()] for f in F[:0]])
    zw = {"head": ["head"], "neck": ["neck"], "chest": ["chest"], "vee": [], "arm": ["armL", "armR"], "fore": ["foreL", "foreR"], "hand": [x + q for q in "LR" for x in ["hand"] + DIGITS]}
    score = np.stack([W[:, [IX[x] for x in v]].sum(1)[F].mean(1) if v else np.zeros(len(F)) for v in zw.values()], 1); low = W[:, [IX[x] for x in ("hips", "spine", "thighL", "thighR", "shinL", "shinR", "footL", "footR")]].sum(1)[F].mean(1)
    zone = np.where((score.max(1) > .35) & (low < .4), score.argmax(1), -1); zone[(zone == 2) & (P[F][:, :, 2].min(1) < 1.14)] = -1
    zone[(zone == 2) & (np.abs(P[F][:, :, 0]).max(1) < np.where(P[F][:, :, 2].min(1) > 1.34, .118, .082)) & (P[F][:, :, 1].max(1) < np.where(P[F][:, :, 2].min(1) > 1.34, .05, .01)) & (P[F][:, :, 2].min(1) > 1.20)] = 3  # what an open collar shows
    # the hands bring half a forearm along, so no sleeve or bracer opens onto nothing
    ad = np.array([.6428, 0, -.7660]); c = P[F].mean(1); along = (np.abs(c[:, 0]) - .170) * ad[0] + (c[:, 2] - 1.375) * ad[2]
    zone[(zone == 5) & (along > .39)] = 6
    N = vnormals(P, F)
    px = UV.mean(1) * [2048, -2048] + [0, 2048]
    reg = np.full(len(F), -1); names = list(SKIN)
    for i, k in enumerate(names):
        x0, y0, x1, y1 = SKIN[k][0]; reg[(reg < 0) & (px[:, 0] > x0) & (px[:, 0] < x1) & (px[:, 1] > y0) & (px[:, 1] < y1)] = i
    if ((zone >= 0) & (reg < 0)).any():
        print("  faces without skin:", ((zone >= 0) & (reg < 0)).sum())
    zone[reg < 0] = -1
    co, no, wt, mor = [P], [N], [W], {k: [r[k] * (1 + (s - 1) * hw)] for k in ("blink", "shout")}
    lid = H(r["lash_pos"]); near = np.nonzero((P[:, 2] > 1.58) & (P[:, 2] < 1.65) & (P[:, 1] < -.05))[0]  # the dark line where the lashes grow
    edge = np.min(np.linalg.norm(P[near][:, None] - lid[None], axis=2), 1); lash = np.ones(len(P)); lash[near] = 1 - (.62 if SEX[name] == "f" else .42) * np.exp(-(edge / .0022) ** 2)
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
        p = H(r[kind + "_pos"]); f, uv = r[kind + "_faces"], r[kind + "_uv"]
        n = vnormals(p, f)
        if kind == "eye":
            ep = p.copy()
            for q in (1, -1):
                m = p[:, 0] * q > 0; c = (p[m].min(0) + p[m].max(0)) / 2; d = (p[m] - c) / np.maximum(np.linalg.norm(p[m] - c, axis=1, keepdims=True), 1e-9); n[m] = d
        co.append(p); no.append(n); w = np.zeros((len(p), len(JOINTS))); w[:, IX["head"]] = 1; wt.append(w)
        for sh in mor:
            mor[sh].append(np.zeros_like(p) if kind == "eye" else r[kind + "_" + sh] * s)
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
                U = place(u, 512, (0, 0, 512, 512), (764, 520, 1014, 770)); c = c * .015; sl = "C"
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
