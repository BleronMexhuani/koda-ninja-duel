"""Turns the people from people.py into face parts: mesh with skin zones, expressions, and one texture atlas each.
Plain Python with numpy and Pillow: python art/faces.py <out dir> [face ...]"""
import os
import sys

import numpy as np
from PIL import Image, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pack import write

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cache")
JOINTS = "hips spine chest neck head armL foreL handL fingL thighL shinL footL armR foreR handR fingR thighR shinR footR staff tailA1 tailA2 tailA3 tailA4 tailA5 tailB1 tailB2 tailB3 tailB4 f2L f3L thL f2R f3R thR".split()
DIGITS = [f + n for f in "imrpt" for n in "123"]
JOINTS += [d + s for s in "LR" for d in DIGITS]
IX = {n: i for i, n in enumerate(JOINTS)}
SLOT = {"C": 0, "S": 1, "H": 2, "E": 8, "W": 9}
SEX = {"calm": "m", "young": "m", "worn": "m", "stern": "m", "sharp": "f", "gentle": "f", "bold": "f"}
AW, AH = 1024, 2048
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
            g = c.mean(-1, keepdims=True); dark = name in ("stern", "bold")
            c = g ** .62 * (1 + (c / np.maximum(g, 1e-3) - 1) * .22) if dark else g + (c - g) * 1.15
        A[d[1]:d[3], d[0]:d[2], :3] = c * .5
    eye = rgba(os.path.join(data, "eyes", "materials", "brown_eye.png"))
    for n, (bx, at) in enumerate((((16, 420, 592, 996), (764, 0)), ((420, 20, 996, 596), (764, 256)))):
        e = np.asarray(Image.fromarray((eye[bx[1]:bx[3], bx[0]:bx[2]] * 255).astype(np.uint8)).resize((250, 250), Image.LANCZOS), float) / 255
        c = lin(e[..., :3])
        yy, xx = np.mgrid[0:250, 0:250]
        sat = (e[..., 0] - e[..., 2]) + (e[..., :3].sum(-1) < .5) * .5
        m = sat > .3; cy, cx = yy[m].mean(), xx[m].mean()
        q = np.hypot(xx - cx, yy - cy) / 50.5  # 1 = edge of the iris
        iris = 1 - smooth((q - .94) / .10)
        a = np.arctan2(yy - cy, xx - cx); rnd = np.random.default_rng(4)
        fib = sum(np.sin(a * f + p) * w for f, p, w in zip((37, 61, 97, 23), rnd.uniform(0, 6, 4), (.25, .2, .2, .2)))
        g = (.55 + .30 * fib * smooth((q - .3) / .2)) * (1.25 - .75 * smooth((q - .62) / .36)) + .35 * np.exp(-((q - .48) / .08) ** 2)
        g *= smooth((q - .30) / .07)
        c = c / np.median(c[q > 1.3], 0) * .74 * (1 - .30 * smooth((q - 1.6) / .9))[..., None]
        c = c * (1 - iris[..., None]) + g[..., None] * iris[..., None]
        y, x = at[1], at[0]
        A[y:y + 250, x:x + 250, :3] = c * .5; A[y:y + 250, x:x + 250, 3] = 1 - .5 * iris
    b = rgba(str(r["brow"]), None, (410, 234)); A[1812:2046, 600:1010] = np.dstack([np.full((234, 410, 3), .5), np.clip(b[..., 3] * 1.9, 0, 1)])
    ld = os.path.join(data, "eyelashes", "eyelashes02" if SEX[name] == "f" else "eyelashes01"); l = rgba(os.path.join(ld, next(f for f in os.listdir(ld) if f.endswith(".png"))), None, (250, 250))
    A[520:770, 764:1014] = np.dstack([np.full((250, 250, 3), .5), l[..., 3]])
    t = rgba(os.path.join(data, "teeth", "teeth_base", "teeth.png"), None, (250, 250)); A[780:1030, 764:1014, :3] = lin(t[..., :3]) * .5
    out = np.dstack([enc(A[..., :3]), A[..., 3]])
    return Image.fromarray((out * 255 + .5).astype(np.uint8), "RGBA")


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
    r = np.load(os.path.join(CACHE, name + ".npz")); ref = np.load(os.path.join(CACHE, {"m": "calm", "f": "sharp"}[SEX[name]] + ".npz")); std = np.load(os.path.join(CACHE, "calm.npz"))
    data = os.path.dirname(os.path.dirname(os.path.dirname(str(r["skin"]))))
    W = r["wei"]; hw = W[:, IX["head"]:IX["head"] + 1]
    # one skull size, so every hairstyle and mask fits everybody
    up = lambda q: q["pos"][(q["wei"][:, IX["head"]] > .95) & q["body"] & (q["pos"][:, 2] > q["pos"][q["body"], 2].max() - .085)]
    a, b = up(r), up(std); s = min(1.07, (b.max(0) - b.min(0))[:2].mean() / (a.max(0) - a.min(0))[:2].mean())
    J = np.array([0, -.005, 1.50]); off = np.array([0, (b[:, 1].max() + b[:, 1].min()) / 2 - (J[1] + ((a[:, 1].max() + a[:, 1].min()) / 2 - J[1]) * s), b[:, 2].max() - (J[2] + (a[:, 2].max() - J[2]) * s)])
    H = lambda p: J + (p - J) * s + off
    P = r["pos"] * (1 - hw) + H(r["pos"]) * hw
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
    items = []  # (zone, slot, face vertices, uv, vertex shade)
    down = smooth((-N[:, 2] - .1) / .7) * smooth((1.56 - P[:, 2]) / .05) * smooth((P[:, 2] - 1.40) / .04)
    shade = 1 - .42 * down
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
                U = place(u, 2048, (0, 0, 2048, 2048), (764, 780, 1014, 1030)); c = c * .8; sl = "W"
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
    im = atlas(name, r, data); im.save(os.path.join(out, "face_%s.webp" % name), quality=86, alpha_quality=90, method=6)
    im.resize((AW // 2, AH // 2), Image.LANCZOS).save(os.path.join(out, "lite", "face_%s.webp" % name), quality=84, alpha_quality=90, method=6)
    print("FACE", name, len(verts), "vertices", len(idx) // 3, "triangles", size // 1024, "KB, texture", os.path.getsize(os.path.join(out, "face_%s.webp" % name)) // 1024, "KB, skull x%.3f" % s, {k: v[1] // 3 for k, v in zones.items()})


if __name__ == "__main__":
    out = os.path.abspath(sys.argv[1]); os.makedirs(os.path.join(out, "lite"), exist_ok=True)
    for n in sys.argv[2:] or SEX:
        build(n, out)
