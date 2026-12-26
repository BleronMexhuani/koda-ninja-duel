"""Models Koda's six fighters. Run: blender -b -P art/characters.py -- <out dir>"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from rig import *

HC = V(0, .008, 1.635)      # head centre
HR = (.108, .122, .142)     # head radii
SKIN = "#e0a67c"


def torso_w(u):
    if u < 1.0:
        return {"hips": 1}
    if u < 1.08:
        t = smooth((u - 1.0) / .08); return {"hips": 1 - t, "spine": t}
    if u < 1.24:
        t = smooth((u - 1.14) / .10); return {"spine": 1 - t, "chest": t}
    return {"chest": 1}


def limb(m, side, pts, col, chain, n=12, hint=None, caps=(True, True), exps=None):
    """Loft along a two-bone limb. pts: (distance along limb, rx, ry). Weights
    blend around the middle joint so elbows and knees bend smoothly."""
    parent, a, b, end = chain
    ha, ta = BONES[a][1], BONES[a][2]
    hb, tb = BONES[b][1], BONES[b][2]
    la, lb = (ta - ha).length, (tb - hb).length
    rings = []
    for i, (d, rx, ry) in enumerate(pts):
        p = ha + (ta - ha) * (d / la) if d <= la else hb + (tb - hb) * ((d - la) / lb)
        k = smooth((d - la + .055) / .11)
        w = {a: 1 - k, b: k}
        if parent and d < .05:
            q = smooth((.05 - d) / .09) ; w = {parent: q, a: 1 - q}
        if end and d > la + lb - .02:
            q = smooth((d - la - lb + .02) / .04); w = {b: 1 - q, end: q}
        rings.append((p, rx, ry, w))
    return m.loft(rings, col, n=n, hint=hint or V(0, 1, 0), caps=caps)


def head_shape(x, y, z, jaw=1.0):
    if z < 0:
        t = -z
        x *= 1 - .47 * t ** 1.7 * jaw
        y = y * (1 - .30 * t ** 2) + .16 * t ** 2
        z = z * 1.03
    if y > 0:
        y *= 1 - .10 * (1 - abs(x)) * max(0, 1 - abs(z) * 1.2)
    if y < 0 and z < 0:
        y *= 1 - .25 * (-z)
    return x, y, z


class Face:
    """Paints flat features onto the head by projecting them along -forward."""

    def __init__(self, m, first_face, last_face):
        self.m = m
        vs = [v.copy() for v in m.v]
        self.bvh = BVHTree.FromPolygons(vs, m.f[first_face:last_face])

    def at(self, s, u, lift):
        o = HC + V(s, .5, u)
        hit = self.bvh.ray_cast(o, V(0, -1, 0))
        if not hit[0]:
            return HC + V(s, HR[1], u)
        nrm = hit[1] if hit[1].dot(V(0, 1, 0)) > 0 else -hit[1]
        return hit[0] + nrm * lift * 1.6 + V(0, lift, 0)

    def poly(self, pts, col, lift=.0015):
        c = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
        ids = [self.m.vert(self.at(*p, lift), "head") for p in pts]
        mid = [self.m.vert(self.at((p[0] + c[0]) / 2, (p[1] + c[1]) / 2, lift), "head") for p in pts]
        cid = self.m.vert(self.at(*c, lift), "head")
        for i in range(len(ids)):
            j = (i + 1) % len(ids)
            self.m.face((ids[i], ids[j], mid[j], mid[i]), col)
            self.m.face((cid, mid[i], mid[j]), col)


def oval(cx, cy, rx, ry, n=14, tilt=0):
    out = []
    for i in range(n):
        a = math.tau * i / n
        x, y = rx * math.cos(a), ry * math.sin(a)
        out.append((cx + x * math.cos(tilt) - y * math.sin(tilt), cy + x * math.sin(tilt) + y * math.cos(tilt)))
    return out


def head(m, c, eye="#7a4a22", brow="#2a1d18", stern=.3, fem=False, mask=None, paint=None):
    a = len(m.f)
    m.ball(HC, HR, "head", c["skin"], n=24, m=16, shape=head_shape)
    b = len(m.f)
    face = Face(m, a, b)
    for q in (1, -1):
        cx, cy = q * .043, -.012
        w, h = (.0285, .0275) if fem else (.0275, .0220)
        lid = []
        for i in range(9):  # almond-shaped white
            t = i / 8
            lid.append((cx + q * lerp(-w, w, t), cy + h * math.sin(math.pi * t) ** .7 * (1 - stern * .35 * (1 - t)) + (t - .5) * .008))
        low = [(cx + q * lerp(w, -w, i / 6), cy - h * .62 * math.sin(math.pi * i / 6) + (.5 - i / 6) * .008) for i in range(1, 6)]
        face.poly(lid + low, "#fbf6ee", .0012)
        ir = h * .86
        face.poly(oval(cx - q * .002, cy + .001, ir * .82, ir), eye, .0022)
        face.poly(oval(cx - q * .002, cy + .0005, ir * .42, ir * .55), "#140c0a", .0030)
        face.poly(oval(cx - q * .002 + .005, cy + ir * .42, ir * .26, ir * .26, 8), "#ffffff", .0038)
        lash = lid + [(p[0], p[1] + .0055 + (.004 if fem else 0) * (i / 8)) for i, p in reversed(list(enumerate(lid)))]
        face.poly(lash, "#1a1110", .0034)
        if fem:
            face.poly([(cx + q * w, cy + .004), (cx + q * (w + .010), cy + .014), (cx + q * (w - .004), cy + .011)], "#1a1110", .0034)
        br = [(cx + q * lerp(-.026, .030, t), cy + .036 + stern * .016 * t + .006 * math.sin(math.pi * t)) for t in (0, .33, .66, 1)]
        th = .0045 if fem else .0085
        face.poly(br + [(p[0], p[1] + th * (1 - .55 * i / 3)) for i, p in reversed(list(enumerate(br)))], brow, .0030)
        ear = HC + V(q * (HR[0] * .985), -.012, -.012)
        m.ball(ear, (.012, .021, .030), "head", c["skin"], n=8, m=6)
    if mask is None:
        m.spike(HC + V(0, HR[1] * .90, -.008), HC + V(0, HR[1] * 1.13, -.046), .0085, "head", c["skin"], n=6, segs=3, thick=1)
        mo = [(-.017, -.076), (0, -.0785), (.017, -.074)]
        face.poly(mo + [(p[0], p[1] - .0035) for p in reversed(mo)], "#7a3b30" if not fem else "#a8433f", .0018)
    if paint:
        paint(face)
    m.loft([(V(0, -.012, 1.40), .062, .058, {"chest": 1}), (V(0, -.006, 1.46), .048, .048, {"neck": 1}), (V(0, .002, 1.54), .047, .050, {"head": 1})], c["skin"], n=14, caps=(False, False))
    return face


def hand(m, side, c, glove=None):
    col = glove or c["skin"]
    q = 1 if side == "L" else -1
    h = BONES["hand" + side]
    d = (h[2] - h[1]).normalized()
    fwd, w = V(0, 1, 0), "hand" + side
    out = d.cross(fwd).normalized() * q  # palm axis
    m.loft([(h[1] - d * .012, .024, .021, w), (h[1] + d * .02, .034, .019, w), (h[1] + d * .065, .040, .017, w), (h[2], .036, .014, w)], col, n=10, hint=fwd)
    for i in range(4):
        o = h[2] - d * .004 + fwd * lerp(.027, -.027, i / 3)
        ln = (.066, .074, .070, .055)[i]
        m.loft([(o, .0098, .0098, w), (o + d * ln * .5, .0096, .0096, "fing" + side), (o + d * ln, .0070, .0070, "fing" + side)], c["skin"], n=6, hint=fwd)
    t0 = h[1] + d * .022 + fwd * .030
    m.loft([(t0, .0125, .0125, w), (t0 + d * .030 + fwd * .022, .0115, .0115, w), (t0 + d * .058 + fwd * .026, .0080, .0080, w)], c["skin"], n=6, hint=out)


def foot(m, side, col, sole):
    q = 1 if side == "L" else -1
    w, x = "foot" + side, q * .102
    m.loft([(V(x, -.075, .045), .026, .030, w), (V(x, -.055, .050), .036, .046, w), (V(x, .0, .058), .040, .054, w), (V(x, .055, .043), .045, .037, w),
            (V(x, .115, .032), .049, .026, w), (V(x, .155, .026), .038, .019, w), (V(x, .172, .022), .018, .010, w)], col, n=14, hint=V(1, 0, 0))
    m.loft([(V(x, -.085, .008), .030, .010, w), (V(x, -.05, .008), .040, .011, w), (V(x, .10, .008), .053, .011, w), (V(x, .165, .008), .036, .010, w)], sole, n=12, hint=V(1, 0, 0))


def legs(m, c, baggy=1.0, wrap=True):
    for side in "LR":
        ch = ("hips", "thigh" + side, "shin" + side, "foot" + side)
        b = baggy
        limb(m, side, [(-.03, .088, .085), (.05, .094 * b, .090 * b), (.16, .092 * b, .088 * b), (.28, .082 * b, .080 * b), (.40, .074 * b, .076 * b), (.50, .080 * b, .078 * b), (.58, .080 * b, .076 * b), (.635, .056, .054)],
             [c["pants"]] * 7, ch, n=16)
        shin = c.get("wrap", "#d9cdb8") if wrap else c["boot"]
        limb(m, side, [(.61, .052, .050), (.66, .053, .051), (.70, .050, .048), (.76, .044, .043), (.80, .042, .043)], shin, ch, n=14)
        if wrap:
            for k, d in enumerate((.635, .672, .710, .748)):
                limb(m, side, [(d, .0565 - k * .003, .0545 - k * .003), (d + .006, .0590 - k * .003, .0570 - k * .003), (d + .024, .0580 - k * .003, .0560 - k * .003), (d + .030, .0550 - k * .003, .0530 - k * .003)], c.get("wrap2", "#c3b59c"), ch, n=14, caps=(False, False))
        foot(m, side, c["boot"], c["sole"])


def arms(m, c, sleeve=.40, wide=1.0, guard=True, bare=False, glove=None):
    for side in "LR":
        ch = ("chest", "arm" + side, "fore" + side, "hand" + side)
        limb(m, side, [(.0, .050, .046), (.08, .049, .046), (.18, .043, .041), (.265, .037, .037), (.32, .041, .039), (.40, .036, .034), (.50, .026, .025), (.515, .025, .023)], c["skin"], ch, n=12)
        if not bare:
            e = sleeve
            limb(m, side, [(-.045, .050, .050), (-.01, .066, .062), (.05, .064 * wide, .060 * wide), (e * .5, .057 * wide, .055 * wide), (e - .03, .056 * wide ** 1.6, .054 * wide ** 1.6), (e, .060 * wide ** 1.8, .058 * wide ** 1.8), (e + .002, .045, .043)],
                 [c["tunic"]] * 4 + [c["trim"]] * 2, ch, n=14)
        else:
            limb(m, side, [(-.05, .052, .050), (-.01, .070, .064), (.045, .068, .062), (.06, .058, .054)], [c["tunic"], c["tunic"], c["trim"]], ch, n=14)
        if guard:
            limb(m, side, [(.345, .039, .037), (.352, .046, .044), (.43, .041, .039), (.495, .034, .032), (.503, .027, .026)], [c["guard"], c["guard"], c["guard"], c["trim"]], ch, n=12)
            limb(m, side, [(.36, .049, .047), (.375, .050, .048)], c["trim"], ch, n=12, caps=(False, False))
        hand(m, side, c, glove)


def torso(m, c, bulk=1.0, chest=0.0, skirt=.20, flare=1.0, split=True):
    b = bulk
    prof = [(.86, .138, .100), (.93, .142, .104), (1.00, .130, .096), (1.07, .124, .092), (1.15, .136, .100), (1.24, .158 * b, .112 * b + chest * .6), (1.31, .172 * b, .116 * b + chest),
            (1.37, .172 * b, .106 * b + chest * .3), (1.415, .130 * b, .088), (1.445, .082, .070)]
    m.loft([(V(0, -.004 + (.010 if 1.2 < u < 1.35 else 0), u), rx, ry, torso_w(u), .92) for u, rx, ry in prof], c["tunic"], n=22, caps=(True, False))

    def surf(ang, u, lift=.004):
        for i in range(len(prof) - 1):
            if prof[i][0] <= u <= prof[i + 1][0]:
                t = (u - prof[i][0]) / (prof[i + 1][0] - prof[i][0])
                rx, ry = lerp(prof[i][1], prof[i + 1][1], t), lerp(prof[i][2], prof[i + 1][2], t)
                break
        n = V(math.sin(ang) / rx, math.cos(ang) / ry, 0).normalized()
        return V(math.sin(ang) * rx, math.cos(ang) * ry + .004, u) + n * lift, n
    # Crossed collar
    for q in (-1, 1):
        pts = []
        for i in range(9):
            t = i / 8
            u = lerp(1.443, 1.06, t)
            p, n = surf(q * lerp(1.15, -.42, t ** .8), u, .006 if q > 0 else .003)
            pts.append((p, n, .040, torso_w(u)))
        m.strip(pts, .04, "chest", c["trim"], thick=.007)
    pts = []
    for i in range(9):
        p, n = surf(lerp(1.15, math.tau - 1.15, i / 8), 1.440, .006)
        pts.append((p, n, .040, {"chest": 1}))
    m.strip(pts, .04, "chest", c["trim"], thick=.007)
    # Skirt panels follow the thighs
    if skirt:
        def sw(ang, t):
            left = .5 + .5 * math.sin(ang)
            k = .85 * smooth(t * 1.3)
            return {"hips": 1 - k, "thighL": k * smooth(left * 1.4 - .2), "thighR": k * smooth((1 - left) * 1.4 - .2)}
        gaps = [(.16, math.pi - .16), (math.pi + .16, math.tau - .16)] if split else [(0, math.tau)]
        for a0, a1 in gaps:
            rows, cols = [], 12
            for j in range(6):
                t = j / 5
                u = lerp(1.0, 1.0 - skirt - .06, t)
                rx, ry = lerp(.146, .150 + .098 * flare * (skirt / .2) ** .5, t ** .8), lerp(.110, .114 + .092 * flare * (skirt / .2) ** .5, t ** .8)
                row = []
                for k in range(cols + 1):
                    a = lerp(a0, a1, k / cols)
                    fold = 1 + .035 * t * math.sin(a * 9)
                    row.append((V(math.sin(a) * rx * fold, math.cos(a) * ry * fold, u), sw(a, t)))
                rows.append(row)
            for lift, inner in ((0, False), (.010, True)):
                ids = [[m.vert(p - (p - V(0, 0, p.z)).normalized() * lift, w) for p, w in row] for row in rows]
                if not inner:
                    outer = ids
                for j in range(5):
                    col = c["trim"] if j == 4 else c["tunicB"] if inner else c["tunic"]
                    for k in range(cols):
                        f = (ids[j][k], ids[j + 1][k], ids[j + 1][k + 1], ids[j][k + 1])
                        m.face(f if not inner else tuple(reversed(f)), col)
            rim = [(j, 0) for j in range(6)] + [(5, k) for k in range(1, cols + 1)] + [(j, cols) for j in range(4, -1, -1)]
            for (j, k), (j2, k2) in zip(rim, rim[1:]):
                m.face((outer[j][k], ids[j][k], ids[j2][k2], outer[j2][k2]), c["trim"])
    # Sash
    m.loft([(V(0, 0, u), rx, ry, torso_w(u)) for u, rx, ry in ((.985, .134, .100), (.990, .147, .113), (1.02, .150, .116), (1.05, .146, .112), (1.075, .143, .109), (1.08, .128, .095))], c["sash"], n=22, caps=(False, False))
    m.loft([(V(0, 0, u), rx, ry, torso_w(u)) for u, rx, ry in ((1.022, .151, .117), (1.026, .156, .122), (1.036, .156, .122), (1.040, .150, .116))], c["cord"], n=22, caps=(False, False))
    m.ball(V(.10, -.095, 1.03), (.032, .026, .028), "hips", c["sash"], n=10, m=7)
    for off in (0, .035):
        chain_cloth(m, "tailB", 4, .045, c["sash"], V(off, .004 * off, 0), taper=.75)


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
    n = 22
    for lvl, (u, r, h) in enumerate(((1.435, .092, .030), (1.470, .080, .028))):
        ids = []
        for i in range(n):
            a = math.tau * i / n
            wob = .006 * math.sin(a * 5 + lvl)
            c = V(math.sin(a) * (r + wob), math.cos(a) * (r + wob) - .004, u + .010 * math.cos(a) * (1 if lvl else -1) - (.012 * math.cos(a) if not lvl else 0))
            ax = V(math.sin(a), math.cos(a), 0)
            ring = []
            for k in range(8):
                b = math.tau * k / 8
                ring.append(m.vert(c + ax * math.cos(b) * .020 + V(0, 0, math.sin(b) * h * .75), {"chest": .7, "neck": .3}))
            ids.append(ring)
        for i in range(n):
            for k in range(8):
                m.face((ids[i][k], ids[(i + 1) % n][k], ids[(i + 1) % n][(k + 1) % 8], ids[i][(k + 1) % 8]), col if lvl else dark)
    m.ball(V(.02, -.098, 1.45), (.030, .024, .026), "chest", col, n=10, m=7)
    chain_cloth(m, "tailA", 5, .080, col, V(.030, 0, 0), taper=.85, edge=dark)
    chain_cloth(m, "tailA", 4, .070, dark, V(-.022, .012, .01), taper=.85, edge=col)


def hair_cap(m, col, back=1.0, front=.35):
    def shape(x, y, z):
        x, y, z = head_shape(x, y, z, .4)
        k = 1.075
        if y > 0 and z < front:      # leave the face open
            k = lerp(1.075, .86, smooth((front - z) / .30) * smooth(y / .35))
        if z < -.35 * back:
            k = lerp(k, .90, smooth((-.35 * back - z) / .3))
        return x * k, y * k, z * k
    m.ball(HC, HR, "head", col, n=24, m=14, shape=shape)


def P(s, f, u):  # point relative to head, in head radii
    return HC + V(s * HR[0], f * HR[1], u * HR[2])


def koda():
    c = dict(tunic="#2e6270", tunicB="#1d434d", trim="#f0e4cb", pants="#3d3a44", boot="#2a2430", sole="#8a6a48", sash="#e0a53a", cord="#b4392b", guard="#8b5a34", skin=SKIN)
    m = Mesh()
    torso(m, c); arms(m, c, sleeve=.30); legs(m, c, 1.10)
    head(m, c, eye="#c8781e", brow="#3a2219", stern=.55, paint=lambda f: (f.poly([(-.066, -.036), (-.040, -.041), (-.041, -.046), (-.068, -.041)], "#b4392b", .002), f.poly([(-.066, -.048), (-.042, -.052), (-.043, -.057), (-.067, -.053)], "#b4392b", .002)))
    hair, tip = "#4a2b1e", "#e9dcc4"
    hair_cap(m, hair)
    H = [((.0, .55, .80), (.10, .95, 1.75), .42, (0, .2, .1)), ((.45, .45, .72), (.95, .75, 1.55), .40, (.1, .1, .1)), ((-.45, .45, .72), (-.95, .85, 1.50), .40, (-.1, .1, .1)),
         ((.0, .0, .95), (.20, -.35, 2.0), .46, (0, 0, .1)), ((.55, -.1, .75), (1.40, -.45, 1.50), .42, (0, 0, .15)), ((-.55, -.1, .75), (-1.40, -.35, 1.60), .42, (0, 0, .15)),
         ((.0, -.55, .75), (.05, -1.45, 1.55), .48, (0, 0, .2)), ((.55, -.60, .45), (1.35, -1.45, .75), .42, (0, 0, .15)), ((-.55, -.60, .45), (-1.35, -1.45, .85), .42, (0, 0, .15)),
         ((.0, -.85, .20), (-.05, -1.85, .35), .46, (0, 0, .15)), ((.45, -.75, -.10), (.95, -1.55, -.35), .38, (0, 0, .1)), ((-.45, -.75, -.10), (-.95, -1.55, -.30), .38, (0, 0, .1)), ((0, -.80, -.35), (0, -1.25, -.85), .36, (0, -.1, 0)),
         ((.88, .25, .35), (1.18, .55, -.48), .24, (.1, .1, 0)), ((-.88, .25, .35), (-1.18, .55, -.48), .24, (-.1, .1, 0)),
         ((.30, .80, .72), (.52, 1.22, .08), .25, (.05, .25, .1)), ((-.05, .85, .74), (.12, 1.28, .02), .26, (0, .25, .1)), ((-.40, .78, .70), (-.35, 1.20, .02), .26, (-.05, .25, .1)), ((-.66, .60, .62), (-.86, 1.00, -.05), .25, (-.1, .2, .1))]
    for i, (a, b, w, bend) in enumerate(H):
        m.spike(P(*a), P(*b), w * .108, "head", tip if i == 16 else hair, bend=V(bend[0] * .1, bend[1] * .1, bend[2] * .1), thick=.60)
    # Headband
    m.loft([(P(0, 0, u), HR[0] * r, HR[1] * r, "head") for u, r in ((.36, 1.03), (.37, 1.13), (.60, 1.08), (.61, .98))], c["cord"], n=24, caps=(False, False))
    m.spike(P(0, 1.12, .485), P(0, 1.20, .485), .020, "head", "#e0a53a", thick=1, n=8, segs=2)
    scarf(m, "#c8402c", "#8f2a20")
    # Straw hat carried on the back
    hc, ax = V(0, -.185, 1.27), V(0, -.80, .60).normalized()
    m.loft([(hc - ax * .012, .235, .235, "chest"), (hc, .240, .240, "chest"), (hc + ax * .030, .165, .165, "chest"), (hc + ax * .062, .085, .085, "chest"), (hc + ax * .092, .012, .012, "chest")], ["#a87c3e", "#d9b066", "#caa055", "#d9b066"], n=26)
    m.loft([(hc + ax * .036, .158, .158, "chest"), (hc + ax * .046, .140, .140, "chest")], "#b4392b", n=26, caps=(False, False))
    return m, None, 1.0


def bandit():
    c = dict(tunic="#7a5630", tunicB="#4d3620", trim="#d8b98a", pants="#4c4a3c", boot="#2c2119", sole="#1c1410", sash="#9c3024", cord="#e0c070", guard="#5a5f66", skin="#b97a50", wrap="#8a7a60", wrap2="#6f6049")
    m = Mesh()
    torso(m, c, bulk=1.16, skirt=.16); arms(m, c, bare=True); legs(m, c, 1.15)
    head(m, c, eye="#4d6b2e", brow="#1d1512", stern=1.0, paint=lambda f: f.poly([(.020, .052), (.026, .052), (.062, -.050), (.056, -.052)], "#e3a586", .0035))
    hair = "#2a201c"
    hair_cap(m, hair, front=.45)
    m.loft([(P(0, 0, u), HR[0] * r, HR[1] * r, "head") for u, r in ((.30, 1.02), (.31, 1.11), (.80, .92), (.95, .60), (1.12, .1))], "#9c3024", n=22, caps=(False, True))
    m.ball(P(.1, -1.10, .45), (.022, .022, .020), "head", "#9c3024", n=8, m=6)
    for s in (-.10, .12):
        m.spike(P(s, -1.12, .42), P(s * 5, -1.9, -.25), .024, "head", "#7d251c", thick=.3)
    for i in range(9):  # beard
        a = lerp(-1.25, 1.25, i / 8)
        k = 1 - .35 * abs(a) / 1.25
        m.spike(P(math.sin(a) * .80, math.cos(a) * .72 + .10, -.62 + .30 * abs(a) / 1.25), P(math.sin(a) * .95, math.cos(a) * .98 + .10, -1.02 - .42 * k), .030, "head", hair, thick=.7)
    for i in range(7):
        a = lerp(1.9, math.tau - 1.9, i / 6)
        m.spike(P(math.sin(a) * .8, math.cos(a) * .85, .05), P(math.sin(a) * 1.35, math.cos(a) * 1.45, -.75), .036, "head", hair, thick=.6)
    # Shoulder plate and fur collar
    for k in range(3):
        a = BONES["armL"]
        d = (a[2] - a[1]).normalized()
        m.loft([(a[1] + d * (-.03 + k * .045), .078 - k * .004, .074 - k * .004, {"armL": .8, "chest": .2}), (a[1] + d * (.018 + k * .045), .088 - k * .004, .084 - k * .004, {"armL": .8, "chest": .2}), (a[1] + d * (.026 + k * .045), .078 - k * .004, .074 - k * .004, {"armL": .8, "chest": .2})], ["#6a7078", "#b08a4a"], n=14, hint=V(0, 1, 0), caps=(False, False))
    rnd = random.Random(4)
    for i in range(26):
        a = math.tau * i / 26
        r = .115
        m.spike(V(math.sin(a) * r, math.cos(a) * r * .85 - .01, 1.425), V(math.sin(a) * (r + .075), math.cos(a) * (r + .065) - .01, 1.40 + rnd.uniform(-.03, .03)), .026, "chest", rnd.choice(["#5d5348", "#786b5b", "#94866f"]), thick=.8)
    chain_cloth(m, "tailA", 3, .30, "#5d5348", V(0, .01, 0), taper=1.1, edge="#94866f")
    return m, None, 1.07


def kunoichi():
    c = dict(tunic="#176a68", tunicB="#0f4544", trim="#c9f0e6", pants="#23283a", boot="#1a1d29", sole="#3a3f52", sash="#e8ecef", cord="#e0567a", guard="#2d3348", skin="#f0c3a2", wrap="#2d3348", wrap2="#454d68")
    m = Mesh()
    torso(m, c, bulk=.90, chest=.012, skirt=.15, flare=1.1); arms(m, c, sleeve=.16, wide=1.05); legs(m, c, .86)
    head(m, c, eye="#1fa39a", brow="#241a35", stern=.35, fem=True, mask=True)
    # Half mask
    def shape(x, y, z):
        x, y, z = head_shape(x, y, z)
        k = 1.045 if z < -.22 and y > -.45 else .90
        return x * k, y * k, z * k
    m.ball(HC, HR, "head", "#1d2436", n=24, m=18, shape=shape)
    hair, hi = "#2c2145", "#57408a"
    hair_cap(m, hair, front=.30)
    for a, b, w in [((.12, .86, .70), (.42, 1.20, -.25), .030), ((.42, .74, .66), (.86, 1.02, -.30), .032), ((-.20, .86, .70), (-.36, 1.20, .02), .030), ((-.50, .70, .64), (-.88, 1.00, -.20), .032),
                    ((.90, .22, .35), (1.10, .45, -1.05), .026), ((-.90, .22, .35), (-1.10, .45, -1.05), .026)]:
        m.spike(P(*a), P(*b), w, "head", hair, bend=V(0, .016, .006), thick=.5)
    m.ball(P(0, -.95, .72), (.040, .038, .036), "head", "#e0567a", n=12, m=8)
    for i, (ds, w) in enumerate(((0, .056), (.42, .040), (-.42, .040), (.2, .036), (-.2, .036))):
        m.spike(P(ds * .3, -1.05, .75), P(ds * 2.0, -2.75 + abs(ds), -1.55 + abs(ds) * .9), w, "head", hi if i in (3, 4) else hair, bend=V(ds * .05, -.10, .13), thick=.75, segs=8)
    m.spike(P(.75, -.75, 1.05), P(-1.0, -1.05, .55), .007, "head", "#f0d58a", thick=1, segs=2)
    scarf(m, "#3fb8ae", "#1d7a75")
    return m, None, .96


def robe(m, c, length=.50, wide=1.7):
    torso(m, c, bulk=1.05, skirt=length, flare=1.0, split=True)
    arms(m, c, sleeve=.42, wide=wide, guard=False, glove=c["glove"])
    legs(m, c, 1.0, wrap=False)
    # Shoulder mantle
    n = 24
    m.loft([(V(0, -.006, u), rx, ry, {"chest": 1}) for u, rx, ry in ((1.30, .262, .165), (1.315, .262, .166), (1.36, .230, .150), (1.41, .165, .118), (1.45, .098, .088))], [c["trim"], c["mantle"], c["mantle"], c["mantle"]], n=n, caps=(False, False))
    m.loft([(V(0, -.006, u), rx, ry, {"chest": 1}) for u, rx, ry in ((1.302, .256, .160), (1.36, .222, .144))], c["tunicB"], n=n, caps=(False, False))
    for i in range(16):  # prayer beads
        a = math.tau * i / 16
        k = max(0, math.cos(a))
        m.ball(V(math.sin(a) * .172, math.cos(a) * lerp(.125, .170, k), 1.412 - .070 * k), (.019,) * 3, "chest", c["bead"], n=8, m=6)


def hood(m, col, dark, mask, line, horns=None, eyes="#ffe28a", gold=None):
    def shape(x, y, z):
        x, y, z = head_shape(x, y, z, .3)
        k = 1.20
        if y > .30:
            k = lerp(1.20, .84, smooth((y - .30) / .28) * smooth((.98 - abs(x)) / .25) * smooth((.86 - z) / .22))
        if z > .6 and y < 0:
            y -= .25 * (z - .6)
        return x * k, y * k - .06, z * k
    m.ball(HC, HR, "head", col, n=28, m=18, shape=shape)
    m.loft([(V(0, -.02, 1.43), .120, .112, "chest"), (V(0, -.015, 1.50), .098, .095, {"neck": 1}), (V(0, -.012, 1.56), .100, .098, "head")], dark, n=18, caps=(False, False))
    a = len(m.f)
    def ms(x, y, z):
        x, y, z = head_shape(x, y, z, .9)
        return (x * .93, y * 1.06, z * .93) if y > 0 else (x * .9, y * .2, z * .9)
    m.ball(HC, HR, "head", mask, n=24, m=16, shape=ms)
    face = Face(m, a, len(m.f))
    for q in (1, -1):
        cx = q * .040
        slit = [(cx - q * .025, -.016), (cx - q * .008, -.004), (cx + q * .026, .012), (cx + q * .012, -.012), (cx - q * .006, -.022)]
        face.poly([(p[0] + (p[0] - cx) * .35, p[1] + (p[1] + .006) * .5) for p in slit], line, .0018)
        face.poly(slit, "#120c14", .0028)
        face.poly(oval(cx + q * .001, -.0065, .0075, .0062, 10, q * .35), eyes, .0040)
        face.poly([(cx - q * .022, .022), (cx + q * .030, .048), (cx + q * .034, .040), (cx - q * .016, .012)], line, .0025)
        face.poly([(q * .030, -.045), (q * .066, -.030), (q * .062, -.038), (q * .034, -.054)], line, .0025)
    face.poly([(-.006, .085), (.006, .085), (.010, .045), (0, .022), (-.010, .045)], gold or line, .0028)
    face.poly([(-.030, -.078), (0, -.070), (.030, -.078), (.018, -.088), (0, -.084), (-.018, -.088)], line, .0028)
    m.spike(HC + V(0, HR[1] * .98, .004), HC + V(0, HR[1] * 1.16, -.044), .011, "head", mask, n=6, segs=3, thick=1)
    for q in (1, -1) if horns else ():
        m.spike(P(q * .48, .82, .66), P(q * 1.10, .95, 1.95), .026, "head", horns, bend=V(q * .035, .030, -.01), thick=1, n=8, segs=7)
        m.loft([(P(q * .46, .78, .60), .029, .029, "head"), (P(q * .52, .84, .76), .027, .027, "head")], gold or line, n=10)


def staff_mesh(wood, metal, orb, kind):
    m = Mesh()
    g = BONES["staff"][1]
    d = V(0, 1, 0)
    W = "staff"
    m.loft([(g + d * t, r, r, W) for t, r in ((-.72, .010), (-.70, .017), (-.2, .0145), (.3, .0145), (.80, .016))], wood, n=10)
    for t in (-.66, .12, .72):
        m.loft([(g + d * t, .015, .015, W), (g + d * (t + .004), .021, .021, W), (g + d * (t + .034), .021, .021, W), (g + d * (t + .038), .015, .015, W)], metal, n=10, caps=(False, False))
    top = g + d * .92
    if kind == "ring":
        n = 24
        ids = []
        for i in range(n):
            a = math.tau * i / n
            ax = V(0, math.cos(a), math.sin(a))
            ids.append([m.vert(top + ax * (.105 + .013 * math.cos(b)) + V(1, 0, 0) * .013 * math.sin(b), W) for b in [math.tau * k / 8 for k in range(8)]])
        for i in range(n):
            for k in range(8):
                m.face((ids[i][k], ids[(i + 1) % n][k], ids[(i + 1) % n][(k + 1) % 8], ids[i][(k + 1) % 8]), metal)
        m.spike(top + d * .10, top + d * .20, .016, W, metal, thick=1, n=8)
        for q in (1, -1):
            for j in range(2):
                p = top + V(0, -.02 + j * .05, q * .115)
                m.ball(p + V(0, 0, q * .015), (.006, .024, .024), W, orb, n=10, m=6)
    else:
        m.ball(top - d * .02, (.050, .050, .050), W, orb, n=14, m=10)
        for i in range(4):
            a = math.tau * i / 4 + .4
            ax = V(math.cos(a), 0, math.sin(a))
            m.spike(top - d * .12 + ax * .012, top + d * .10 + ax * .022, .013, W, metal, bend=ax * .075, thick=1, segs=8)
    return m


def acolyte():
    c = dict(tunic="#5d6472", tunicB="#3c414c", trim="#c9c2ae", pants="#363a44", boot="#24262e", sole="#15161b", sash="#7b98b8", cord="#e8e2d0", glove="#3a3d47", mantle="#4a5060", bead="#a8b8cc", guard="#333", skin="#d2a27c")
    m = Mesh()
    robe(m, c, .44, 1.45)
    hood(m, "#4a5060", "#30343f", "#e8e4d8", "#5f7fa8", eyes="#a8d8ff")
    chain_cloth(m, "tailA", 5, .34, "#4a5060", V(0, -.03, -.02), taper=1.25, edge="#c9c2ae")
    return m, staff_mesh("#6d5236", "#b9c2cc", "#dfe6ee", "ring"), 1.0


def varga():
    c = dict(tunic="#4b2f73", tunicB="#2c1b47", trim="#d8b968", pants="#2a2036", boot="#1c1524", sole="#0f0b14", sash="#a8322d", cord="#f0d58a", glove="#221a2c", mantle="#35204f", bead="#a8322d", guard="#333", skin="#c99a78")
    m = Mesh()
    robe(m, c, .50, 1.65)
    hood(m, "#35204f", "#1d122c", "#f2ecdf", "#8a2f7a", horns="#2a1c22", eyes="#d9a8ff", gold="#d8b968")
    chain_cloth(m, "tailA", 5, .44, "#35204f", V(0, -.03, -.02), taper=1.35, edge="#d8b968")
    return m, staff_mesh("#33232b", "#d8b968", "#b98cff", "orb"), 1.08


def ikaru():
    c = dict(tunic="#efe8d8", tunicB="#b9ae98", trim="#d9a531", pants="#5b5142", boot="#33291d", sole="#1c160f", sash="#2b62a8", cord="#ffd968", glove="#3a3224", mantle="#2b62a8", bead="#ffd968", guard="#333", skin="#d2a27c")
    m = Mesh()
    robe(m, c, .52, 1.75)
    hood(m, "#2b62a8", "#173a68", "#efc75a", "#7a3b12", horns="#fff3cf", eyes="#bdf0ff", gold="#2b62a8")
    # White beard
    for i in range(7):
        a = lerp(-.9, .9, i / 6)
        m.spike(P(math.sin(a) * .55, math.cos(a) * .70 + .15, -.80), P(math.sin(a) * .55, math.cos(a) * .85 + .35, -2.30 + abs(a) * .8), .032, "head", "#fbf8f0", bend=V(0, .02, 0), thick=.7)
    chain_cloth(m, "tailA", 5, .46, "#2b62a8", V(0, -.03, -.02), taper=1.35, edge="#d9a531")
    # Halo of thunder drums
    n, R, hc = 40, .42, V(0, -.33, 1.44)
    ids = []
    for i in range(n):
        a = math.tau * i / n
        ax = V(math.sin(a), 0, math.cos(a))
        ids.append([m.vert(hc + ax * (R + .012 * math.cos(b)) + V(0, 1, 0) * .012 * math.sin(b), "chest") for b in [math.tau * k / 6 for k in range(6)]])
    for i in range(n):
        for k in range(6):
            m.face((ids[i][k], ids[(i + 1) % n][k], ids[(i + 1) % n][(k + 1) % 6], ids[i][(k + 1) % 6]), "#d9a531")
    for i in range(7):
        a = math.radians(-120 + i * 40)
        p = hc + V(math.sin(a) * R, 0, math.cos(a) * R)
        y = V(0, 1, 0)
        m.loft([(p - y * .045, .046, .046, "chest"), (p - y * .040, .054, .054, "chest"), (p, .062, .062, "chest"), (p + y * .040, .054, .054, "chest"), (p + y * .045, .046, .046, "chest")], ["#d9a531", "#a8322d", "#a8322d", "#d9a531"], n=16)
        m.loft([(p + y * .045, .046, .046, "chest"), (p + y * .049, .030, .030, "chest")], "#fff3cf", n=16)
    return m, staff_mesh("#efe8d8", "#d9a531", "#8fe0ff", "orb"), 1.12


CAST = {"koda": koda, "bandit": bandit, "acolyte": acolyte, "kunoichi": kunoichi, "varga": varga, "ikaru": ikaru}


def big_head(m, k=1.17):
    """Heroic proportions: enlarge whatever belongs to the head, about the neck."""
    piv = V(0, 0, 1.50)
    for i, w in enumerate(m.w):
        h = w.get("head", 0) / (sum(w.values()) or 1)
        if h:
            m.v[i] = piv + (m.v[i] - piv) * lerp(1, k, h)


def build(name):
    clear()
    rig = make_armature()
    body, staff, scale = CAST[name]()
    big_head(body)
    mat = material()
    obs = [body.build("Body", rig, mat)]
    if staff:
        obs.append(staff.build("Staff", rig, mat))
    rig["heightScale"] = scale
    return rig, obs


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    out = os.path.abspath(args[0])
    os.makedirs(out, exist_ok=True)
    for name in args[1:] or CAST:
        rig, obs = build(name)
        bpy.ops.export_scene.gltf(filepath=os.path.join(out, name + ".glb"), export_format="GLB", export_animations=False, export_extras=True, export_yup=True,
                                  export_vertex_color="ACTIVE", export_all_vertex_colors=False, export_materials="EXPORT", export_def_bones=False)
        print("BUILT", name, sum(len(o.data.polygons) for o in obs), "faces", os.path.getsize(os.path.join(out, name + ".glb")) // 1024, "KB")
