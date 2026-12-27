"""The eight outfits, cut and draped for a man (m) and a woman (f)."""
import random

from tailor import *

PI = math.pi
BOOT, SOLE, STRAP = "L#1d1916", "L#0f0c0a", "L#3b2a1e"


class Kit:
    def __init__(self, sex):
        self.b, self.m = Body(sex), Mesh()
        self.t, self.sex = Tape(self.b), sex
        self.skin = ["head", "neck", "hand"]

    def sew(self, piece, col, **k):
        D, F, W, R = piece
        lay(self.m, D, F, W, R, col, **k)
        return D, F


def on(tape, a, u, key="trunk"):
    """Point and outward direction on the clothes at angle a (0 = front) and height u."""
    d = V(math.sin(a), math.cos(a), 0); o = V(0, .0, u)
    h = tape.tree(key).ray_cast(o + d * .6, -d, .62)
    return (h[0] if h[0] else o + d * .13), d


def pouch(m, tape, a, u=.995, s=1.0, col="L#3b2a1e", flap="L#523a28"):
    p, n = on(tape, a, u)
    side = V(math.cos(a), -math.sin(a), 0); up = Vector((0, 0, 1)); w = trunk_w(p)
    if u < 1.0:
        w = {"hips": 1}
    p = p - n * .004
    def box(o, hw, hh, d0, d1, c, e=.5):
        m.loft([(o + n * d0, hw * .96, hh * .96, w, e), (o + n * (d0 + .003), hw, hh, w, e), (o + n * (d1 - .004), hw, hh, w, e), (o + n * d1, hw * .90, hh * .90, w, e)], c, n=24, hint=side)
    box(p, .034 * s, .038 * s, 0, .032 * s, col); box(p + up * .016 * s, .036 * s, .024 * s, .004, .037 * s, flap)
    m.ball(p + n * (.037 * s + .001) + up * .002, (.0045, .0045, .0045), w, "M#b99b5a", n=10, m=7)


def tails(m, col, n=2, off=.10, width=.045):
    for i in range(n):
        cloth_tail(m, "tailB", 4, width, col, V(i * .034, .010 + .005 * i, 0), taper=.8)


def cloth_tail(m, chain, n, width, col, off=None, taper=.7, edge=None):
    """A strip with a few folds, hanging along a chain of bones."""
    off = off or V(0, 0, 0)
    pts = [BONES["%s%d" % (chain, i + 1)][1] for i in range(n)] + [BONES["%s%d" % (chain, n)][2]]
    sub, cols, fr, bk, rows = 5, 8, [], [], n * 5
    for i in range(rows + 1):
        t = i / sub; k = min(int(t), n - 1)
        p = pts[k].lerp(pts[k + 1], t - k) + off
        a, b = max(0, min(n - 1, int(t - .5))), max(0, min(n - 1, int(t - .5) + 1)); q = max(0, min(1, t - .5 - a))
        w = {"%s%d" % (chain, a + 1): 1 - q, "%s%d" % (chain, b + 1): q} if a != b else {"%s%d" % (chain, a + 1): 1}
        wd = width * lerp(1, taper, t / n) * (.62 + .38 * smooth(t * 1.2)); r0, r1 = [], []
        for c in range(cols + 1):
            x = c / cols * 2 - 1
            z = .008 * math.sin(x * 4.2 + i * .10) * (1 - .4 * t / n) + .003 * math.sin(x * 9 + i * .35)
            r0.append(m.vert(p + V(x * wd / 2, z + .0018, 0), w)); r1.append(m.vert(p + V(x * wd / 2, z - .0018, 0), w))
        fr.append(r0); bk.append(r1)
    for i in range(rows):
        cc = edge if edge and rows - 4 <= i < rows - 1 else col
        for c in range(cols):
            m.face((fr[i][c], fr[i][c + 1], fr[i + 1][c + 1], fr[i + 1][c]), cc); m.face((bk[i][c + 1], bk[i][c], bk[i + 1][c], bk[i + 1][c + 1]), cc)
        for c in (0, cols):
            m.face((fr[i][c], bk[i][c], bk[i + 1][c], fr[i + 1][c]), cc)
    for i in (0, rows):
        for c in range(cols):
            m.face((fr[i][c], fr[i][c + 1], bk[i][c + 1], bk[i][c]), col)


def knot(m, tape, a, u, col, s=1.0):
    p, n = on(tape, a, u); w = trunk_w(p)
    m.ball(p + n * .006, (.024 * s, .018 * s, .021 * s), w, col, n=18, m=12, shape=lambda x, y, z: (x, y, z * (1 + .18 * math.sin(x * 5))))


def sash(k, col="B", cord="T", lo=1.000, hi=1.058, a=.62):
    belt(k.m, k.t, [(lo, 0), (lo + .001, .007), (lerp(lo, hi, .35), .0092), (lerp(lo, hi, .52), .0078), (lerp(lo, hi, .70), .0094), (hi - .001, .007), (hi, 0)], col)
    if cord:
        c = (lo + hi) / 2
        belt(k.m, k.t, [(c - .006, .007), (c - .004, .0125), (c + .004, .0125), (c + .006, .007)], cord)
    knot(k.m, k.t, a, (lo + hi) / 2, col)
    tails(k.m, col)


def cuffed(cut, main="A", rim="T"):
    return lambda c: rim if arm_d(c)[1] > cut and c[2] < 1.40 and abs(c[0]) > .27 else main


def wanderer(k):
    m, t, b = k.m, k.t, k.b
    k.skin.append("vee")
    boots(m, t, b, top=.27); k.sew(trousers(b, t), "C#2b2a2e")
    D, F = k.sew(top(b, t, sleeve=.335, wide=.013), cuffed(.319), lining="A:.5"); collar(m, t, D, F)
    k.sew(skirt(b, t, length=.27, gaps=[(0, .11), (PI / 2, .09), (PI * 1.5, .09)], follow=True), lambda c: "T" if c[2] < .795 else "A", lining="A:.5")
    sash(k); wraps(m, t, "leg", .60, .70, "C#b9ab90", "C#a39478"); bracers(m, t)
    pouch(m, t, 2.2); pouch(m, t, 2.8, s=.85, col="L#33261c")


def shinobi(k):
    m, t, b = k.m, k.t, k.b
    boots(m, t, b, top=.24, col="A:.35"); k.sew(trousers(b, t, wide=.022), "A:.72")
    k.sew(top(b, t, sleeve=.475, wide=0, vee=None, ease=.008, neck=.062, grow=.10), "A")
    D, F, W, R = vest(b, t, quilt=.0042); lay(m, D, F, W, R, lambda c: "B:.62" if c[1] < 0 and abs(c[0]) < .010 else "B", thick=.011)
    ring = []
    for i in range(5):  # padded stand-up collar
        ring.append((V(0, .004, (1.405, 1.425, 1.455, 1.478, 1.482)[i]), (.086, .082, .073, .071, .062)[i], (.086, .080, .072, .070, .061)[i], {"chest": .6, "neck": .4} if i > 1 else "chest"))
    m.loft(ring, "B:.9", n=40, caps=(False, False)); belt(m, t, [(.985, 0), (.986, .006), (1.024, .006), (1.025, 0)], "L#2c211a")
    for q in (1, -1):
        for u in (1.285, 1.180):
            p, n = on(t, q * .56, u); w = trunk_w(p); up = Vector((0, 0, 1)); o = p - n * .006
            for x in (-.0155, .0155):
                c = o + V(math.cos(.56 * q), -math.sin(.56 * q), 0) * x
                m.loft([(c - up * .040, .010, .009, w), (c - up * .038, .0145, .0135, w), (c + up * .030, .0145, .0135, w), (c + up * .031, .0165, .0155, w), (c + up * .044, .0165, .0155, w), (c + up * .047, .012, .011, w)], ["B:.8", "B:.8", "T", "B:.6", "B:.6"], n=18)
    wraps(m, t, "leg", .60, .67, "C#8d8472", "C#7a725f")
    p, n = on(t, -1.5, .80)
    m.loft([(p + V(0, 0, -.060), .013, .032, "thighR", .5), (p + V(0, 0, -.056), .016, .036, "thighR", .5), (p + V(0, 0, .035), .019, .040, "thighR", .5), (p + V(0, 0, .036), .022, .043, "thighR", .5), (p + V(0, 0, .058), .022, .043, "thighR", .5), (p + V(0, 0, .061), .018, .038, "thighR", .5)], ["L#3b2a1e"] * 3 + ["L#523a28"] * 2, n=24)
    pouch(m, t, PI + .5, .985); pouch(m, t, PI - .5, .985)
    bracers(m, t, .40, .492, col="L#1b1817", rim="M#6d727a", lace="L#0f0d0c")


def fur(m, tape, n=900, r0=.078, r1=.135, seed=4, cols=("C#5a4a3b", "C#6e5c49", "C#473a2e", "C#8a765f")):
    rnd = random.Random(seed); tr = tape.tree("all")
    for i in range(n):
        a = rnd.uniform(0, math.tau); r = lerp(r0, r1, rnd.random() ** .8)
        d = V(math.sin(a), math.cos(a), 0)
        h = tr.ray_cast(Vector((d.x * r, d.y * r + NECKY, 1.47)), Vector((0, 0, -1)), .4)
        if not h[0]:
            continue
        p = h[0]; out = (d + Vector((0, 0, .75))).normalized(); L = rnd.uniform(.026, .044)
        m.spike(p - out * .004, p + d * L * .9 + Vector((rnd.uniform(-.008, .008), rnd.uniform(-.008, .008), L * rnd.uniform(-.2, .30))), .0040, "chest", rnd.choice(cols), bend=out * .010, thick=.5, n=4, segs=3)


def rogue(k):
    m, t, b = k.m, k.t, k.b
    k.skin += ["arm", "fore", "chest", "vee"]
    boots(m, t, b, top=.33, col="L#2f2219"); k.sew(trousers(b, t, wide=.034), "B")
    D, F, W, R = vest(b, t, ease=.011, low=.99, neck=.072, arm_r=.078, relax=5, room=.010)
    lay(m, D, F, W, R, "L#4b3424", thick=.005)
    k.sew(skirt(b, t, length=.20, gaps=[(0, .20), (PI / 2, .16), (PI * 1.5, .16)], full=1.1, bend=8), lambda c: "L#6b4c33" if c[2] < .860 else "L#4b3424", lining="L#2f2017", thick=.004)
    pts = []
    for i in range(18):  # baldric across the chest
        f = i / 17; u = lerp(1.405, 1.05, f); x = lerp(.105, -.125, f)
        h = t.tree("trunk").ray_cast(Vector((x, -.5, u)), Vector((0, 1, 0)), .8)
        if h[0]:
            n = h[1] if h[1].y < 0 else -h[1]; pts.append((h[0] + n * .004, n, .036, trunk_w(h[0])))
    m.strip(pts, .036, "chest", "L#2b1d14", thick=.005)
    for i in (4, 8, 12):
        m.ball(pts[i][0] + pts[i][1] * .007, (.008, .006, .008), pts[i][3], "M#a98a4c", n=12, m=8)
    sash(k, "A", "M#a98a4c", .995, 1.050)
    fur(m, t)
    for side in "L":  # one armoured shoulder
        a, d = AXIS["arm" + side]; out = V(1, 0, .62).normalized(); f = V(0, 1, 0)
        for j in range(5):
            c = a + d * (-.030 + j * .036) + out * (.012 - .004 * j)
            w = {"arm" + side: .75, "chest": .25}; rows = []
            for z, lift in ((-.008, .000), (.0, .004), (.040, .0), (.046, -.004)):
                rows.append([m.vert(c + d * z + (out * math.cos(q) + f * math.sin(q)) * (.074 - j * .002 + lift), w) for q in [lerp(-1.45, 1.45, i / 20) for i in range(21)]])
            for r0, r1, col in zip(rows, rows[1:], ("M#a98a4c", "M#5c6068", "M#a98a4c")):
                for i in range(20):
                    m.face((r0[i], r0[i + 1], r1[i + 1], r1[i]), col)
    bracers(m, t, .30, .492, col="L#3a281c", rim="M#6a6d74"); wraps(m, t, "leg", .57, .64, "C#6f604b", "C#5b4e3c")
    pouch(m, t, 1.95, .985); pouch(m, t, -1.95, .985, s=1.1)


def duelist(k):
    m, t, b = k.m, k.t, k.b
    k.skin.append("vee")
    boots(m, t, b, top=.22, col="C#d9d2c3", sole="D#5a3d2a", strap="C#b7ae9c", straps=())
    D, F = k.sew(top(b, t, sleeve=.40, wide=.050, droop=.05, vee=1.25), cuffed(.384), lining="A:.55"); collar(m, t, D, F, vee=1.25)
    k.sew(hakama(b, t), lambda c: "B:.7" if c[2] < .155 else "B", lining="B:.5")
    sash(k, "C#1c1a1d", "T", .998, 1.060, a=0)


def kimono(k):
    m, t, b = k.m, k.t, k.b
    k.skin.append("vee")
    boots(m, t, b, top=.22, col="C#e8e2d6", sole="D#5a3d2a", straps=())
    D, F = k.sew(top(b, t, sleeve=.43, wide=.050, droop=.20, vee=1.27, grow=.06, hem=1.03), cuffed(.414, "A", "B"), lining="A:.55"); collar(m, t, D, F, col="B", vee=1.27)
    S = skirt(b, t, length=.92, gaps=[(.32, .025)], full=1.2, flare=.045, legs=.9); k.sew(S, lambda c: "B" if c[2] < .155 else "A", lining="A:.55")
    base = belt(m, t, [(.974, .002), (.976, .013), (1.00, .017), (1.03, .015), (1.09, .013), (1.128, .008), (1.130, 0)], "B"); belt(m, t, [(1.050, .012), (1.052, .0185), (1.066, .0185), (1.068, .012)], "T", base=base)
    p, n = on(t, PI, 1.085); W = {"spine": .7, "hips": .3}
    for q in (1, -1):
        m.ball(p + n * .018 + V(q * .058, 0, .010), (.060, .026, .046), W, "B", n=30, m=20, shape=lambda x, y, z: (x, y * (.5 + .5 * abs(x)), z * (.42 + .58 * abs(x)) * (1 + .06 * math.sin(x * 14))))
        tail = []
        for i in range(12):  # the ends of the bow lie on the skirt and move with it
            u, x = p.z - .012 - i * .030, q * (.020 + .0035 * i)
            h = t.tree("trunk").ray_cast(V(x, 0, u) + n * .6, -n, .6)[0] or p
            far = max((h - p).dot(n), 0) + lerp(.022, .009, smooth(i / 4)); j = int(((S[0] - np.array(h)) ** 2).sum(1).argmin())
            tail.append([V(x, 0, u) + n * (p.dot(n) + far), n, .044 + .001 * i, "hips" if u > .97 else pack(S[2][j])])
        for _ in range(4):
            for i in range(1, 11):
                tail[i][0] = (tail[i - 1][0] + tail[i][0] * 2 + tail[i + 1][0]) / 4
        m.strip(tail, .05, "hips", "B:.85", thick=.004)
    k.sew(trousers(b, t, wide=.0, ease=.006, to=.74), "B:.26")  # seen when a leg kicks out of the skirt
    m.ball(p + n * .024, (.019, .020, .027), W, "T", n=18, m=12)


def monk(k):
    m, t, b = k.m, k.t, k.b
    k.skin.append("vee")
    boots(m, t, b, top=.34, col="L#241d18"); k.sew(trousers(b, t, wide=.004, ease=.009), "A:.4")
    D, F = k.sew(top(b, t, sleeve=.42, wide=.055, droop=.13, vee=1.26, grow=.07), cuffed(.404), lining="A:.5"); collar(m, t, D, F, vee=1.26)
    k.sew(skirt(b, t, length=.66, gaps=[(0, .13)], full=1.5, flare=.06, follow=True), lambda c: "T" if c[2] < .405 else "A", lining="A:.5")
    # the kesa: a wide cloth from the left shoulder to the right hip
    tr, rows = t.tree("trunk"), []
    for i in range(61):
        a = math.tau * i / 60; d = V(math.sin(a), math.cos(a), 0); row = []
        for j in range(13):
            u = lerp(-.075, .075, j / 12) + 1.215 + .175 * math.sin(a) * 1.0
            h = tr.ray_cast(V(0, 0, u) + d * .6, -d, .62); r = (h[0] - V(0, 0, u)).length if h[0] else .14
            row.append((a, u, r))
        rows.append(row)
    R = np.array([[x[2] for x in r] for r in rows])
    for _ in range(5):
        Q = np.pad(R, 1, mode="edge"); Q[0], Q[-1] = Q[-3], Q[2]; R = np.maximum(R, (Q[:-2, 1:-1] + Q[2:, 1:-1] + Q[1:-1, :-2] + Q[1:-1, 2:]) / 4)
    ids = [[m.vert(V(math.sin(a) * (R[i][j] + .008 + .0030 * math.sin(j * 1.9 + math.sin(a * 2) * 2)), math.cos(a) * (R[i][j] + .008 + .0030 * math.sin(j * 1.9 + math.sin(a * 2) * 2)), u), trunk_w(V(0, 0, u))) for j, (a, u, _) in enumerate(r)] for i, r in enumerate(rows)]
    for i in range(60):
        for j in range(12):
            m.face((ids[i][j], ids[i + 1][j], ids[i + 1][j + 1], ids[i][j + 1]), "T" if j in (0, 11) else "B")
    sash(k, "B:.7", "T", .998, 1.050)
    prev = None
    for i in range(27):  # prayer beads
        a = math.tau * i / 27; c = max(0, math.cos(a)); d = V(math.sin(a), math.cos(a), 0)
        r = lerp(.086, .112, c); u = 1.435 - .15 * c ** 1.5
        h = t.tree("all").ray_cast(V(d.x * r, 0, u) + d * .5, -d, .5)
        p = V(math.sin(a) * r, math.cos(a) * r, u)
        if h[0] and (h[0] - V(0, 0, u)).length > r:
            p = h[0] + d * .010
        m.ball(p, (.0125,) * 3, "chest", "D#3a2113" if i % 9 else "T", n=16, m=10)


def crow(k):
    """Long dark coat: high collar, feathered shoulders, torn hem, red lining."""
    m, t, b = k.m, k.t, k.b
    boots(m, t, b, top=.33, col="L#141110"); k.sew(trousers(b, t, wide=.004, ease=.009), "C#17161a")
    D, F = k.sew(top(b, t, sleeve=.475, wide=.030, droop=.03, vee=1.29, neck=.074, grow=.09), cuffed(.455, "A", "A:.55"), lining="B"); collar(m, t, D, F, col="A:.55", under="B", vee=1.29, neck=.074, stand=.004)
    k.sew(skirt(b, t, length=.82, gaps=[(0, .10)], full=1.6, flare=.08, legs=1.0, follow=True), "A", lining="A:.45")
    N, rows = 44, []
    for z, r, w in ((1.415, .092, "chest"), (1.440, .080, "chest"), (1.480, .084, {"chest": .7, "neck": .3}), (1.530, .098, {"chest": .7, "neck": .3}), (1.560, .110, {"chest": .7, "neck": .3})):
        rows.append([(V(math.sin(a) * r, math.cos(a) * r * 1.02 - .002, z - .035 * max(0, math.cos(a)) * (z > 1.45)), w, V(math.sin(a), math.cos(a), 0)) for a in [lerp(.62, math.tau - .62, i / N) for i in range(N + 1)]])
    out = [[m.vert(p, w) for p, w, d in r] for r in rows]; inn = [[m.vert(p - d * .005, w) for p, w, d in r] for r in rows]
    for j in range(4):
        for i in range(N):
            m.face((out[j][i], out[j][i + 1], out[j + 1][i + 1], out[j + 1][i]), "A:.8"); m.face((inn[j][i + 1], inn[j][i], inn[j + 1][i], inn[j + 1][i + 1]), "B")
        for i in (0, N):
            m.face((out[j][i], inn[j][i], inn[j + 1][i], out[j + 1][i]), "A:.6")
    for i in range(N):
        m.face((out[4][i], out[4][i + 1], inn[4][i + 1], inn[4][i]), "A:.6")
    rnd = random.Random(8); tr = t.tree("all")
    for row in range(8):  # overlapping feathers across the shoulders
        cnt = 40 + row * 3
        for i in range(cnt):
            a = math.tau * (i + .5 * (row % 2)) / cnt
            if math.cos(a) > .90 - row * .03:
                continue
            r = lerp(.088, .205, row / 7) * (1 if abs(math.sin(a)) > .5 else lerp(1, .74, row / 7)); d = V(math.sin(a), math.cos(a), 0)
            h = tr.ray_cast(Vector((d.x * r, d.y * r, 1.47)), Vector((0, 0, -1)), .5)
            if not h[0]:
                continue
            q = h[1] if h[1].z > 0 else -h[1]
            dn = (Vector((d.x, d.y, -.9)) - q * Vector((d.x, d.y, -.9)).dot(q)).normalized(); s = V(math.cos(a), -math.sin(a), 0)
            w = b.weights(h[0]); L = rnd.uniform(.066, .092)
            m.spike(h[0] + q * .004, h[0] + dn * L + q * .008, .0125, w, "V:%.2f" % rnd.uniform(.5, 1.25), bend=q * .010, thick=.16, n=6, segs=6, hint=s)
    lo = D  # ragged hem
    P_, F_ = t.sets["trunk"][-1]; low = [l for l in borders(F_)]
    edge_ = [i for l in low for i in l if P_[i][2] < .30]
    for i in edge_[::2]:
        p = Vector(P_[i]); d = Vector((p.x, p.y, 0)).normalized(); left = .5 + .5 * p.x / max(.01, math.hypot(p.x, p.y)); l = smooth(left * 1.5 - .25)
        w = {"hips": .15, "thighL": .5 * l, "thighR": .5 * (1 - l), "shinL": .35 * l, "shinR": .35 * (1 - l)}
        m.spike(p + Vector((0, 0, .02)), p + d * rnd.uniform(-.004, .012) + Vector((rnd.uniform(-.01, .01), 0, -rnd.uniform(.03, .11))), .014, w, "A:.8", thick=.10, n=5, segs=4, hint=Vector((-d.y, d.x, 0)))
    sash(k, "L#17130f", "M#8f8a80", 1.004, 1.052)
    k.skin.append("vee")


def samurai(k):
    m, t, b = k.m, k.t, k.b
    k.skin.append("vee")
    boots(m, t, b, top=.34); k.sew(trousers(b, t, wide=.040), "B:.6")
    D, F = k.sew(top(b, t, sleeve=.40, wide=.004, vee=1.32), "B", lining="B:.5"); collar(m, t, D, F, col="B:.6", vee=1.32)
    def plates(u0, h, lift, n=72, a0=0, a1=math.tau, w=None, col="A", rim="M#a98a4c", flare=.0, rows=1):
        c, r = t.ring(u0 + h / 2, 72, taut=6)
        for lo, hi, l0, l1, cc in ((0, h, lift + .004, lift, col), (h * .78, h * 1.02, lift + .006, lift + .005, "T")):
            R_ = []
            for z, l in ((lo, l0 - .005), (lo, l0), (hi, l1), (hi, l1 - .005)):
                R_.append([])
                for i in range(n + 1):
                    a = lerp(a0, a1, i / n); q = r[int((a % math.tau) / math.tau * 72) % 72]
                    rib = .0016 * (1 if i % 4 < 2 else -1) if cc == col else .0012 * math.sin(i * 1.57)
                    p = V(math.sin(a) * (q + l + rib + flare), math.cos(a) * (q + l + rib + flare) - .005, u0 + z)
                    R_[-1].append(m.vert(p, w(p, a) if w else trunk_w(p)))
            for j, c2 in ((0, rim if cc == col else cc), (1, cc), (2, cc)):
                for i in range(n):
                    m.face((R_[j][i], R_[j][i + 1], R_[j + 1][i + 1], R_[j + 1][i]), c2)
    for j in range(6):
        plates(1.060 + j * .043, .047, .017 - .0005 * j)
    pts = lambda q: [(on(t, q * lerp(.62, .50, f), lerp(1.30, 1.40, f))[0] + V(0, .012, 0), V(0, 1, .2), .042, "chest") for f in (0, .33, .66, 1)]
    for q in (1, -1):  # shoulder straps
        ps = []
        for i in range(13):
            f = i / 12; y = lerp(-.14, .13, f)
            h = t.tree("trunk").ray_cast(Vector((q * .098, y, 1.60)), Vector((0, 0, -1)), .34)
            if h[0]:
                ps.append((h[0] + Vector((0, 0, .008)), Vector((0, (y) * 6, 1)), .046, "chest"))
        m.strip(ps, .046, "chest", "A", thick=.008)
    sash(k, "T", "M#a98a4c", 1.010, 1.058)
    def hipw(p, a):
        l = smooth((.5 + .5 * math.sin(a)) * 1.6 - .3); k_ = .62 * smooth((.99 - p[2]) / .18)
        return {"hips": 1 - k_, "thighL": k_ * l, "thighR": k_ * (1 - l)}
    for i in range(6):  # hanging skirt panels
        a = math.tau * (i + .5) / 6
        for j in range(5):
            plates(.955 - j * .043, .048, .012, n=14, a0=a - .43, a1=a + .43, w=hipw, flare=.006 + j * .010)
    for side, q in (("L", 1), ("R", -1)):  # shoulder guards
        a, d = AXIS["arm" + side]; out = V(q, 0, .60).normalized(); f = V(0, 1, 0); w = {"arm" + side: .7, "chest": .3}
        for j in range(6):
            for z0, z1, l, c2 in ((0, .040, .0, "A" if j else "M#a98a4c"), (.030, .038, .003, "T")):
                R_ = [[m.vert(a + d * (-.038 + j * .034 + z) + out * (.066 + .003 * j + l + e) + f * x * .086 - out * .030 * x * x, w) for x in [i / 12 * 2 - 1 for i in range(13)]] for z, e in ((z0, -.004), (z0, 0), (z1, -.002), (z1, -.006))]
                for r0, r1 in zip(R_, R_[1:]):
                    for i in range(12):
                        m.face((r0[i], r0[i + 1], r1[i + 1], r1[i]), c2)
    bracers(m, t, .31, .495, col="X#1c1a1e", rim="M#a98a4c", lace="T")
    for s in "LR":
        L = (KNEE - HIP).length + (ANKLE - KNEE).length
        for x in range(7):  # splints down the shin
            q = lerp(-1.25, 1.25, x / 6); rows = []
            for i in range(8):
                d_ = lerp(.575, L - .030, i / 7); a, ax, h1, h2, r = t.limb("leg", s, d_, 28, key="trunk")
                v = h1 * math.cos(q) + h2 * math.sin(q); rows.append((a + v * (r[int(q % math.tau / math.tau * 28) % 28] + .0065), .0118, .0042, limb_w("leg", s, d_)))
            for i in range(5):
                rows = [rows[0]] + [((rows[c - 1][0] + rows[c][0] * 2 + rows[c + 1][0]) / 4, *rows[c][1:]) for c in range(1, 7)] + [rows[7]]
            m.loft(rows, "X#1c1a1e", n=10, hint=(h2 * math.cos(q) - h1 * math.sin(q)))
        for d_ in (.60, .72):
            cuff(m, t, "leg", s, [(d_, .004), (d_ + .001, .0145), (d_ + .012, .0145), (d_ + .013, .004)], "T", n=36, key="trunk")


OUTFITS = {f.__name__: f for f in (wanderer, shinobi, rogue, duelist, kimono, monk, crow, samurai)}


def outfit(name, sex):
    k = Kit(sex); OUTFITS[name](k)
    return k
