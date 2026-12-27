"""The eight outfits, cut and draped for a man (m) and a woman (f)."""
import random

from tailor import *
from trim import *

PI = math.pi
BOOT, SOLE, STRAP = "L#1d1916", "L#0f0c0a", "L#3b2a1e"


class Kit:
    def __init__(self, sex):
        self.b, self.m = Body(sex), Mesh()
        self.t, self.sex = Tape(self.b), sex
        self.skin = ["head", "neck", "hand"]

    def sew(self, piece, col, hang=0, **k):
        D, F, W, R = piece
        self.m.hang = hang; lay(self.m, D, F, W, R, col, **k); self.m.hang = 0
        return D, F

    def at(self, a, u, lift=.0, key="trunk"):
        p, n = on(self.t, a, u, key); return p + n * lift, n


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
    k.sew(skirt(b, t, length=.27, gaps=[(0, .11), (PI / 2, .09), (PI * 1.5, .09)], follow=True), lambda c: "T" if c[2] < .795 else "A", lining="A:.5", hang=1)
    sash(k, cord=None, a=PI * .75); wraps(m, t, "leg", .60, .70, "C#b9ab90", "C#a39478"); bracers(m, t)
    for u in (1.022, 1.034):
        rope(m, around(t, u, .0125), .0062, "T", closed=True)
    H = {"hips": 1}; m.hang = 1; p, n = k.at(.34, 1.028, .018); bow(m, p, n, H, "T", s=.78, r=.0062, tail=.19)
    p, n = k.at(-1.15, .985, .040); gourd(m, p, LOOSE[2], .95); rope(m, [(p, H), (p + V(0, 0, .045) - n * .018, H)], .003, "T"); m.hang = 0
    pouch(m, t, 2.2); pouch(m, t, 2.8, s=.85, col="L#33261c")
    pauldron(m, "L", lambda j: "L#3d2a1c" if j % 2 else "L#4a3324", "M#9a8250", plates=4, r=.074, wide=1.30, up=.0035)
    for q in (-1, 0, 1):
        a, d = AXIS["armL"]; o = V(1, 0, .60).normalized(); x = q * .85; v = o * math.cos(x) + V(0, 1, 0) * math.sin(x); stud(m, a - d * .022 + o * .012 + v * .0885, v, {"armL": .62, "chest": .38}, .0062)
    for s in "LR":
        guard(m, t, "leg", s, .515, .690, .82, "M#5c6068", "M#9a8250", mid=0, key="trunk", lift=.013, up=.0028, shape=lambda v: .72 + .28 * math.sin(PI * (v * .7 + .25)), pattern=lambda u, v: .0035 * max(0, 1 - abs(u) * 5))
        guard(m, t, "arm", s, .515, .584, .86, "M#5c6068", "M#9a8250", lift=.0030, up=.0018, nv=6, thick=.004)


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
    k.sew(skirt(b, t, length=.40, waist=1.02, gaps=[(PI / 2, 1.13), (PI * 1.5, 1.13)], full=1.1, flare=.03, follow=True), lambda c: "T" if c[2] < .642 else "B:.8", lining="B:.4", hang=1)
    p, n = k.at(0, 1.005, .010); buckle(m, p, n, "hips", (.027, .021), STEEL, r=.0032)
    for s in "LR":
        pauldron(m, s, lambda j: "B:.62" if j % 2 else "B:.75", "M#8a9099", plates=3, r=.070, wide=1.25, step=.036, up=.0035, size=.050)
        guard(m, t, "arm", s, .345, .488, 1.0, DARK, "M#8a9099", lift=.011, up=.0026, pattern=lambda u, v: .0022 * (1 if int(v * 9) % 2 else 0)); guard(m, t, "arm", s, .515, .584, .86, STEEL, "M#aab0b8", lift=.0030, up=.0018, nv=6, thick=.004, pattern=lambda u, v: .0014 * math.exp(-((math.hypot(u, (v - .5) * 1.2) - .42) / .09) ** 2))
        guard(m, t, "leg", s, .358, .462, .98, "B:.55", "M#8a9099", mid=0, key="trunk", lift=.012, bulge=.012, up=.003, wt={"thigh" + s: .45, "shin" + s: .55}, shape=lambda v: .74 + .26 * math.sin(PI * v))
        for d in (.372, .444):
            cuff(m, t, "leg", s, [(d, .001), (d + .001, .0085), (d + .013, .0085), (d + .014, .001)], "L#1d1712", n=36, key="trunk")
    H = {"hips": 1}; m.hang = 0; p, n = k.at(PI, 1.045, .034)  # the big scroll across the small of the back
    m.loft([(p + V(x, 0, 0), r, r, {"hips": .7, "spine": .3}) for x, r in ((-.150, .010), (-.149, .016), (-.136, .017), (-.134, .011), (-.118, .011), (-.117, .0285), (-.108, .0300), (.108, .0300), (.117, .0285), (.118, .011), (.134, .011), (.136, .017), (.149, .016), (.150, .010))], ["D#5a3420"] * 4 + ["T"] * 2 + ["C#d8c8a0"] + ["T"] * 2 + ["D#5a3420"] * 4, n=26, hint=V(0, 1, 0))
    for x in (-.058, .058):
        rope(m, [(p + V(x, math.cos(q) * .0325, math.sin(q) * .0325), {"hips": .7, "spine": .3}) for q in [math.tau * i / 14 for i in range(14)]], .0042, "B", closed=True)
    m.hang = 1; cord_end(m, p + V(.058, -.030, -.020), LOOSE[2], "B", L=.10, r=.0036, s=.8); m.hang = 0
    p, n = on(t, -1.5, .80)
    m.loft([(p + V(0, 0, -.060), .013, .032, "thighR", .5), (p + V(0, 0, -.056), .016, .036, "thighR", .5), (p + V(0, 0, .035), .019, .040, "thighR", .5), (p + V(0, 0, .036), .022, .043, "thighR", .5), (p + V(0, 0, .058), .022, .043, "thighR", .5), (p + V(0, 0, .061), .018, .038, "thighR", .5)], ["L#3b2a1e"] * 3 + ["L#523a28"] * 2, n=24)
    pouch(m, t, 1.75, .975); pouch(m, t, 2.25, .975, s=.85)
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
    k.sew(skirt(b, t, length=.20, gaps=[(0, .20), (PI / 2, .16), (PI * 1.5, .16)], full=1.1, bend=8), lambda c: "L#6b4c33" if c[2] < .860 else "L#4b3424", lining="L#2f2017", thick=.004, hang=1)
    pts = []
    for i in range(18):  # baldric across the chest
        f = i / 17; u = lerp(1.405, 1.05, f); x = lerp(.105, -.125, f)
        h = t.tree("trunk").ray_cast(Vector((x, -.5, u)), Vector((0, 1, 0)), .8)
        if h[0]:
            n = h[1] if h[1].y < 0 else -h[1]; pts.append((h[0] + n * .004, n, .036, trunk_w(h[0])))
    m.strip(pts, .036, "chest", "L#2b1d14", thick=.005)
    for i in range(1, len(pts) - 1, 2):
        s_ = (pts[i + 1][0] - pts[i - 1][0]).cross(pts[i][1]).normalized()
        for q in (1, -1):
            stud(m, pts[i][0] + pts[i][1] * .005 + s_ * q * .0125, pts[i][1], pts[i][3], .0034)
    i = 10; buckle(m, pts[i][0] + pts[i][1] * .008, pts[i][1], pts[i][3], (.026, .023), GOLD, side=(pts[i + 1][0] - pts[i - 1][0]).cross(pts[i][1]))
    knives(m, [(pts[i][0] + pts[i][1] * .004, pts[i][1], (pts[i + 1][0] - pts[i - 1][0]).cross(pts[i][1]) * 1.0 + Vector((0, 0, .012))) for i in (3, 5, 7)], pts[5][3])
    sash(k, "A", None, .995, 1.050, a=PI * .7)
    for u, tl in ((1.024, .010), (.996, -.016)):  # two crossed belts
        belt(m, t, [(u - .013, .009), (u - .012, .0145), (u + .012, .0145), (u + .013, .009)], "L#2b1d14", tilt=tl, taut=2, w={"hips": 1}); p, n = k.at(.10 if tl > 0 else -.55, u + tl, .017); buckle(m, p, n, {"hips": 1}, (.022, .018), GOLD)
        for i in range(9):
            q = .45 + i * .17; p, n = k.at(q, u + tl * math.cos(q), .0145); stud(m, p, n, trunk_w(p), .0034)
    fur(m, t, n=1300, r0=.076, r1=.150)
    pauldron(m, "R", lambda j: "L#4b3424" if j % 2 else "L#5c4029", "L#2b1d14", plates=3, r=.066, wide=1.2, up=.0030)
    for s in "LR":
        guard(m, t, "leg", s, .350, .470, 1.0, "L#4b3424", "M#a98a4c", mid=0, key="trunk", lift=.010, bulge=.010, up=.003, wt={"thigh" + s: .45, "shin" + s: .55}, shape=lambda v: .70 + .30 * math.sin(PI * v))
        guard(m, t, "arm", s, .515, .584, .86, "L#4b3424", "M#a98a4c", lift=.0030, up=.0018, nv=6, thick=.004)
        guard(m, t, "leg", s, .560, .720, .85, "M#5c6068", "M#a98a4c", mid=0, key="trunk", lift=.010, up=.0028, shape=lambda v: .72 + .28 * math.sin(PI * (v * .7 + .25)), pattern=lambda u, v: .004 * max(0, 1 - abs(u) * 5))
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
    sash(k, "Q", "T", .998, 1.060, a=PI * .75)
    W = {"chest": .8, "spine": .2}; A = [k.at(q * .42, 1.205, .010) for q in (1, -1)]  # the cord that holds the coat, tied on the chest
    rope(m, [(A[0][0], W), (A[0][0].lerp(A[1][0], .28) + V(0, .012, -.018), W), (A[0][0].lerp(A[1][0], .5) + V(0, .016, -.026), W), (A[0][0].lerp(A[1][0], .72) + V(0, .012, -.018), W), (A[1][0], W)], .0052, "T")
    p = A[0][0].lerp(A[1][0], .5) + V(0, .018, -.026); m.ball(p, (.012, .010, .012), W, "T", n=14, m=10)
    for q in (1, -1):
        cord_end(m, p + V(q * .008, .003, -.004), W, "T", L=.055, r=.0040, s=.95, swing=(q * .012, .004))
    H = {"hips": 1}; m.hang = 1; p, n = k.at(-.95, 1.0, .022); rope(m, [(p + V(0, 0, .045), H), (p, H), (p + V(0, .004, -.060), H)], .0034, "T"); m.ball(p + V(0, .004, -.076), (.018, .009, .018), H, "W#d8c39a", n=20, m=12); tassel(m, p + V(0, .004, -.098), H, "T", .85); m.hang = 0


def kimono(k):
    m, t, b = k.m, k.t, k.b
    k.skin.append("vee")
    boots(m, t, b, top=.22, col="C#e8e2d6", sole="D#5a3d2a", straps=())
    D, F = k.sew(top(b, t, sleeve=.43, wide=.050, droop=.20, vee=1.27, grow=.06, hem=1.03), cuffed(.414, "A", "B"), lining="A:.55"); collar(m, t, D, F, col="B", vee=1.27)
    S = skirt(b, t, length=.92, gaps=[(.32, .025)], full=1.2, flare=.045, legs=.9); k.sew(S, lambda c: "B" if c[2] < .148 else "T" if c[2] < .160 else "A", lining="B:.8", hang=1)
    base = belt(m, t, [(.974, .002), (.976, .013), (1.00, .017), (1.03, .015), (1.09, .013), (1.128, .008), (1.130, 0)], ["T"] + ["Q"] * 4 + ["T"]); belt(m, t, [(1.040, .012), (1.042, .0185), (1.074, .0185), (1.076, .012)], "A:.7", base=base)
    ring = [(V(math.sin(a) * r, math.cos(a) * r - .005, 1.058), trunk_w(V(0, 0, 1.058))) for i in range(64) for a in [math.tau * i / 64] for r in [base[i] + .0225]]; rope(m, ring, .0062, "T", closed=True)
    p, n = ring[0][0], V(0, 1, 0); m.ball(p + n * .005, (.017, .010, .013), trunk_w(p), "T", n=18, m=12); m.ball(p + n * .014, (.0075, .005, .0075), trunk_w(p), "M#d9d2c0", n=14, m=10)
    for q in (1, -1):
        cord_end(m, p + n * .008 + V(q * .010, 0, -.004), {"hips": .8, "spine": .2}, "T", L=.085, r=.0042, s=1.0, swing=(q * .020, .006))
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
    k.sew(skirt(b, t, length=.66, gaps=[(0, .13)], full=1.5, flare=.06, follow=True), lambda c: "T" if c[2] < .405 else "A", lining="A:.5", hang=1)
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
    sash(k, "Q", None, .998, 1.050, a=PI * .75)
    for u in (1.018, 1.032):
        rope(m, around(t, u, .0135), .0070, "C#d9c9a2", closed=True, col2="T")
    H = {"hips": 1}; m.hang = 1; p, n = k.at(.42, 1.025, .020); bow(m, p, n, H, "C#d9c9a2", s=.95, r=.0066, tail=.24)
    for i, a in enumerate((-.62, -.98, 1.28, 1.62)):
        p, n = k.at(a, .985, .034); charm(m, p, n, lambda f: {"hips": 1 - .45 * f, ("thighL" if a > 0 else "thighR"): .45 * f}, L=.20 + .03 * (i % 2), width=.040, seed=i + 2)
    m.hang = 0
    prev = None
    for i in range(27):  # prayer beads
        a = math.tau * i / 27; c = max(0, math.cos(a)); d = V(math.sin(a), math.cos(a), 0)
        r = lerp(.086, .112, c); u = 1.435 - .15 * c ** 1.5
        h = t.tree("all").ray_cast(V(d.x * r, 0, u) + d * .5, -d, .5)
        p = V(math.sin(a) * r, math.cos(a) * r, u)
        if h[0] and (h[0] - V(0, 0, u)).length > r:
            p = h[0] + d * .017
        m.ball(p, (.0165,) * 3 if i % 9 else (.0195,) * 3, "chest", "D#4a2814" if i % 9 else "T", n=18, m=12)
        if i == 0:
            cord_end(m, p + d * .006 + V(0, 0, -.012), {"chest": .7, "spine": .3}, "T", L=.040, r=.0042, s=1.25)


def crow(k):
    """Long dark coat: high collar, feathered shoulders, torn hem, red lining."""
    m, t, b = k.m, k.t, k.b
    boots(m, t, b, top=.33, col="L#141110"); k.sew(trousers(b, t, wide=.004, ease=.009), "C#17161a")
    D, F = k.sew(top(b, t, sleeve=.475, wide=.030, droop=.03, vee=1.29, neck=.074, grow=.09), cuffed(.455, "A", "A:.55"), lining="B"); collar(m, t, D, F, col="A:.55", under="B", vee=1.29, neck=.074, stand=.004)
    k.sew(skirt(b, t, length=.82, gaps=[(0, .10)], full=1.6, flare=.08, legs=1.0, follow=True), "A", lining="B:.8", hang=1)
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
    lo = D; m.hang = 1  # ragged hem
    P_, F_ = t.sets["trunk"][-1]; low = [l for l in borders(F_)]
    edge_ = [i for l in low for i in l if P_[i][2] < .30]
    for i in edge_[::2]:
        p = Vector(P_[i]); d = Vector((p.x, p.y, 0)).normalized(); left = .5 + .5 * p.x / max(.01, math.hypot(p.x, p.y)); l = smooth(left * 1.5 - .25)
        w = {"hips": .15, "thighL": .5 * l, "thighR": .5 * (1 - l), "shinL": .35 * l, "shinR": .35 * (1 - l)}
        m.spike(p + Vector((0, 0, .02)), p + d * rnd.uniform(-.004, .012) + Vector((rnd.uniform(-.01, .01), 0, -rnd.uniform(.03, .11))), .014, w, "A:.8", thick=.10, n=5, segs=4, hint=Vector((-d.y, d.x, 0)))
    m.hang = 0; sash(k, "L#17130f", None, 1.004, 1.052, a=PI * .75); p, n = k.at(0, 1.028, .013); buckle(m, p, n, {"hips": 1}, (.032, .024), SILVER, r=.0036)
    for i in range(7):
        for q in (1, -1):
            p, n = k.at(q * (.36 + i * .17), 1.028, .0095); stud(m, p, n, trunk_w(p), .0040, SILVER)
    m.hang = 1; H = {"hips": 1}
    for u0, sag, a0 in ((1.010, .055, .50), (1.006, .100, .42)):  # chains on the hip
        q = around(t, u0, .020, 26, a0=a0, a1=a0 + 1.45, sag=sag); chain(m, [(p, H) for p, _ in q], .0062, SILVER)
    m.hang = 0; W = "chest"  # a clasp with chains across the chest
    A = [k.at(q * .60, 1.345, .016, "all") for q in (1, -1)]
    for q, (p, n) in zip((1, -1), A):
        m.loft([(p - n * .004, .021, .021, W), (p + n * .003, .021, .021, W), (p + n * .006, .015, .015, W), (p + n * .005, .012, .012, W), (p + n * .010, .006, .006, W)], [SILVER, SILVER, DARK, DARK], n=24, hint=V(1, 0, 0))
        for i in range(8):
            a = math.tau * i / 8; s_ = n.orthogonal().normalized(); d_ = s_ * math.cos(a) + n.cross(s_) * math.sin(a); m.spike(p + d_ * .018, p + d_ * .031, .0042, W, SILVER, thick=.5, n=6, segs=3)
    for sag in (.030, .062):
        q = []
        for i in range(15):
            f = i / 14; x = lerp(A[0][0].x, A[1][0].x, f); z = A[0][0].z - sag * math.sin(PI * f); h = t.tree("trunk").ray_cast(Vector((x, -.5, z)), Vector((0, 1, 0)), .8); y = min((h[0].y if h[0] else 0) - .010, lerp(A[0][0].y, A[1][0].y, f)); q.append((Vector((x, y, z)), W))
        chain(m, q, .0058, SILVER)
    for s in "LR":
        guard(m, t, "arm", s, .515, .586, .90, DARK, SILVER, lift=.0030, up=.0020, nv=6, thick=.004, pattern=lambda u, v: .003 * max(0, 1 - abs(u) * 4))
        guard(m, t, "leg", s, .520, .740, .88, DARK, SILVER, mid=0, key="trunk", lift=.011, up=.0028, shape=lambda v: .66 + .34 * math.sin(PI * (v * .7 + .25)), pattern=lambda u, v: .005 * max(0, 1 - abs(u) * 4))
    k.skin.append("vee")


def samurai(k):
    m, t, b = k.m, k.t, k.b
    k.skin.append("vee")
    boots(m, t, b, top=.34); k.sew(trousers(b, t, wide=.012), "B:.6")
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
    sash(k, "Q", None, 1.010, 1.058, a=PI * .75)
    for u in (1.026, 1.040):
        rope(m, around(t, u, .0135), .0066, "T", closed=True)
    p, n = k.at(0, 1.245, .024); W = {"chest": .75, "spine": .25}  # a crest on the breast plate
    m.loft([(p - n * .004, .030, .030, W), (p + n * .002, .030, .030, W), (p + n * .005, .024, .024, W), (p + n * .0035, .022, .022, W)], GOLD, n=32, caps=(False, True), hint=V(1, 0, 0))
    for i in range(3):
        a = math.tau * i / 3; m.ball(p + n * .0055 + V(math.sin(a) * .0105, 0, math.cos(a) * .0105), (.0072, .0036, .0072), W, "M#d8b468", n=14, m=8)
    p, n = k.at(PI, 1.300, .030); bow(m, p, n, W, "T", s=1.25, r=.0066, tail=.17)
    for q in (1, -1):
        p, n = k.at(q * .52, 1.318, .022); m.ball(p, (.010, .008, .010), W, GOLD, n=14, m=9); cord_end(m, p + n * .006, W, "T", L=.050, r=.0036, s=.85)
    m.hang = 1; p, n = k.at(.40, 1.033, .020); bow(m, p, n, {"hips": 1}, "T", s=.9, r=.0066, tail=.20); m.hang = 0
    for s in "LR":
        guard(m, t, "leg", s, .200, .345, .95, lambda u, v: "T" if int(v * 5.0 + .02) != int(v * 5.0 - .10) else "A", GOLD, mid=(-.35 if s == "L" else .35), key="trunk", lift=.027, up=.003, nv=20, wt={"thigh" + s: 1}, pattern=lambda u, v: .0022 * (int(u * 9 + 20) % 2))
        guard(m, t, "leg", s, .362, .466, 1.0, "X#1c1a1e", GOLD, mid=0, key="trunk", lift=.011, bulge=.014, up=.0032, wt={"thigh" + s: .45, "shin" + s: .55}, shape=lambda v: .72 + .28 * math.sin(PI * v))
        guard(m, t, "arm", s, .515, .586, .90, "X#1c1a1e", GOLD, lift=.0030, up=.0022, nv=6, thick=.004)
        guard(m, t, "arm", s, .195, .275, .95, "X#1c1a1e", GOLD, lift=.010, up=.0026, bulge=.006, wt={"arm" + s: .5, "fore" + s: .5})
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


def curls(k=1.0, n=3.0):
    """Beaten scrollwork for a plate: a pair of spirals, mirrored in the middle."""
    def f(u, v):
        x, y = abs(u) - .46, (v - .52) * 1.15; r = math.hypot(x, y); a = math.atan2(y, x)
        return .0030 * k * max(0, math.sin(a * 2 - r * 6.0 * n)) ** 1.5 * smooth((r - .06) / .08) * smooth((.62 - r) / .12) + .0032 * k * max(0, 1 - abs(u) * 9)
    return f


def trunk_plate(k, a0, half, u0, u1, col, rim, lift=.016, bulge=.0, w=None, **o):
    """A plate on the chest or the hips. half: half its width as an angle; v runs upwards."""
    def at(u, v):
        p, d = on(k.t, a0 + u * half, lerp(u0, u1, v)); return p + d * (lift + bulge * math.sin(PI * min(1, v * 1.05)) * (1 - u * u)), d
    at.fn = at; shield(k.m, at, w or (lambda p, u, v: trunk_w(p)), col, rim, **o); return at


def hip_plate(k, a0, half, top, low, col, rim, lift=.026, flare=.030, leg=None, **o):
    """Hangs from the belt and swings a little with the leg."""
    base = [on(k.t, a0 + x * half, 1.000)[0] for x in (-1, -.5, 0, .5, 1)]
    def at(u, v):
        a = a0 + u * half; d = V(math.sin(a), math.cos(a), 0); x = (u + 1) * 2; i = min(3, int(x)); r = base[i].lerp(base[i + 1], x - i); z = lerp(low, top, v)
        q = on(k.t, a, max(.86, z))[0]; e = max((r - V(0, 0, r.z)).length, (q - V(0, 0, q.z)).length); return V(d.x * e, -d.y * e, z) + d * (lift + flare * (1 - v) ** 1.3), (d + V(0, 0, .25 * (1 - v))).normalized()
    def w(p, u, v):
        s = leg or ("L" if math.sin(a0) > 0 else "R"); x = .58 * smooth((1 - v) * 1.3)
        return {"hips": 1 - x, "thigh" + s: x} if leg != "" else {"hips": 1 - .5 * x, "thighL": .25 * x, "thighR": .25 * x}
    shield(k.m, at, w, col, rim, **o); return at


STEELB, SILVER, GILT, BRIGHT = "M#8796ab", "M#dfe6ee", "M#b9812f", "M#f0cd80"


def vanguard(k):
    """Captain of the first line: blued plates over black, a rope as thick as a wrist, two ribbons that never hang still."""
    m, t, b = k.m, k.t, k.b; black = "C#17191f"
    boots(m, t, b, top=.22, col="A:.34"); k.sew(trousers(b, t, wide=.006), black)
    k.sew(top(b, t, sleeve=.475, wide=0, vee=None, ease=.007, neck=.062, grow=.10), black)
    D, F, W, R = vest(b, t, ease=.017, low=1.02); lay(m, D, F, W, R, "A", thick=.009)
    m.loft([(V(0, .004, (1.405, 1.428, 1.458, 1.486, 1.490)[i]), (.090, .086, .079, .078, .068)[i], (.090, .084, .077, .076, .066)[i], {"chest": .6, "neck": .4} if i > 1 else "chest") for i in range(5)], "A:.8", n=40, caps=(False, False))
    trunk_plate(k, 0, .98, 1.185, 1.365, STEELB, SILVER, lift=.015, bulge=.010, edge=.06, up=.0040, shape=lambda v: 1 - .30 * smooth((v - .45) / .55), pattern=lambda u, v: .0042 * max(0, 1 - abs(u) * 14) - .0030 * math.exp(-((abs(u) - .52 - .18 * v) / .035) ** 2))
    for j in range(3):  # the belly folds like the tail of a crayfish
        trunk_plate(k, 0, .92 - .05 * j, 1.140 - j * .038, 1.192 - j * .038, STEELB, SILVER, lift=.0165 - .0014 * j, edge=.05, up=.0030, nv=4)
    trunk_plate(k, PI, .95, 1.150, 1.350, STEELB, SILVER, lift=.014, edge=.06, up=.0036, pattern=lambda u, v: .0030 * max(0, 1 - abs(abs(u) - .4) * 10))
    p, n = k.at(0, 1.292, .030); W1 = {"chest": 1}  # his sign: a storm eye with three rays
    m.loft([(p - n * .004, .026, .026, W1), (p + n * .002, .026, .026, W1), (p + n * .005, .020, .020, W1), (p + n * .0036, .018, .018, W1)], BRIGHT, n=30, caps=(False, True), hint=V(1, 0, 0)); m.ball(p + n * .005, (.0095, .006, .0095), W1, "A", n=16, m=10)
    for q in (1, -1):
        for a, L in ((.10, .060), (.52, .046), (-.30, .046)):
            d = V(q * math.cos(a), 0, math.sin(a)); m.loft([(p + d * .029 - n * .001, .0075, .0036, W1), (p + d * (.029 + L * .45) - n * .002, .0050, .0030, W1), (p + d * (.029 + L) - n * .006, .0008, .0008, W1)], BRIGHT, n=8, hint=n)
    for q in (1, -1):  # straps over the shoulders with a buckle
        ps = [on(t, q * lerp(.50, .40, f), lerp(1.33, 1.405, f)) for f in (0, .33, .66, 1)]; m.strip([(x + d * .022, d + V(0, 0, .3 * f), .034, "chest") for f, (x, d) in zip((0, .33, .66, 1), ps)], .034, "chest", "L#231c18", thick=.006); buckle(m, ps[1][0] + ps[1][1] * .027, ps[1][1], "chest", (.021, .017), SILVER, r=.0026)
    for u in (1.012, 1.036, 1.060):
        rope(m, around(t, u, .0200), .0128, "D#b9853c", closed=True, col2="D#8f6126")
    H = {"hips": 1}; m.hang = 1; p, n = k.at(.20, 1.030, .036); bow(m, p, n, H, "D#b9853c", s=1.95, r=.0066, tail=.15); m.hang = 0
    for i, (x, w) in enumerate(((-.030, .125), (.052, .105))):
        cloth_tail(m, "tailB", 4, w, "C#eceff4", V(x, .012 + .010 * i, .010), taper=.92, edge="T")
    for s, q in (("L", 1), ("R", -1)):
        hip_plate(k, q * 1.22, .62, .985, .765, STEELB, SILVER, lift=.030, flare=.022, edge=.07, up=.0036, shape=lambda v: .82 + .18 * v, pattern=lambda u, v: .0030 * max(0, 1 - abs(v - .5) * 12))
        for z in (.905, .835):
            x, d = on(t, q * .82, z); buckle(m, x + d * .040, (d + V(0, 0, .1)), {"hips": .6, "thigh" + s: .4}, (.019, .015), SILVER, r=.0025)
        guard(m, t, "leg", s, .375, .480, 1.0, STEELB, SILVER, mid=0, key="trunk", lift=.012, bulge=.018, up=.0036, wt={"thigh" + s: .45, "shin" + s: .55}, shape=lambda v: .68 + .32 * math.sin(PI * v), pattern=lambda u, v: .0040 * max(0, 1 - abs(u) * 8))
        guard(m, t, "leg", s, .500, .735, 1.02, STEELB, SILVER, mid=0, key="trunk", lift=.013, up=.0036, shape=lambda v: 1 - .22 * v, pattern=lambda u, v: .0046 * max(0, 1 - abs(u) * 7))
        for d in (.535, .610, .690):
            cuff(m, t, "leg", s, [(d, .001), (d + .001, .0100), (d + .013, .0100), (d + .014, .001)], "L#231c18", n=36, key="trunk")
        guard(m, t, "arm", s, .318, .490, 1.15, STEELB, SILVER, lift=.012, up=.0036, flare=.010, pattern=lambda u, v: .0036 * max(0, 1 - abs(u) * 7))
        for d in (.350, .425):
            cuff(m, t, "arm", s, [(d, .001), (d + .001, .0100), (d + .011, .0100), (d + .012, .001)], "L#231c18", n=30)
        guard(m, t, "arm", s, .515, .586, .88, STEELB, SILVER, lift=.0030, up=.0020, nv=6, thick=.004)
    pauldron(m, "L", STEELB, SILVER, plates=4, r=.080, wide=1.45, step=.036, up=.0040, size=.052); pauldron(m, "R", STEELB, SILVER, plates=2, r=.074, wide=1.20, step=.034, up=.0036, size=.048)


def regent(k):
    """Armour nobody wears to hide: gilded plate over deep cloth, scrollwork beaten by hand, a collar like open wings."""
    m, t, b = k.m, k.t, k.b
    boots(m, t, b, top=.20, col="M#9a6a24", sole="L#1a120c", strap=BRIGHT, straps=(.115,)); k.sew(trousers(b, t, wide=.014), "B")
    k.sew(top(b, t, sleeve=.475, wide=.004, vee=None, ease=.008, neck=.062, grow=.10), "B:.8")
    D, F, W, R = vest(b, t, ease=.017, low=1.02); lay(m, D, F, W, R, "A", thick=.009)
    k.sew(skirt(b, t, length=.36, waist=1.03, gaps=[(.62, .30), (-.62, .30), (PI, .22)], full=1.2, flare=.035, follow=True), lambda c: "T" if c[2] < .690 else "A", lining="A:.45", hang=1)
    trunk_plate(k, 0, .80, 1.165, 1.350, GILT, BRIGHT, lift=.017, bulge=.014, edge=.07, up=.0046, shape=lambda v: .72 + .28 * math.sin(PI * min(1, v * .9 + .12)), pattern=curls(1.2, 1.0))
    for j in range(4):
        trunk_plate(k, 0, 1.02, 1.128 - j * .034, 1.176 - j * .034, GILT, BRIGHT, lift=.0165 - .0010 * j, edge=.045, up=.0032, nv=4)
        trunk_plate(k, PI, 1.02, 1.128 - j * .034, 1.176 - j * .034, GILT, BRIGHT, lift=.0155 - .0010 * j, edge=.045, up=.0032, nv=4)
    trunk_plate(k, PI, .92, 1.170, 1.360, GILT, BRIGHT, lift=.015, edge=.06, up=.0040, pattern=curls(1.0, 1.1))
    for q in (1, -1):  # cloth lapels that frame the plate and rise into the collar
        ps = [on(t, q * a, u) for a, u in ((.30, 1.035), (.52, 1.10), (.74, 1.18), (.78, 1.27), (.62, 1.35), (.46, 1.405))]
        m.strip([(x + d * .030, d + V(0, 0, .12 * i), .032, trunk_w(x)) for i, (x, d) in enumerate(ps)], .032, "chest", "T", thick=.008)
        def wing(u, v, q=q):
            a = q * lerp(.55, 2.55, (u + 1) / 2); r = .092 + .050 * v ** 1.4 + .006 * math.sin(a * 6) * v; h = lerp(1.405, 1.505 + .050 * math.sin(PI * min(1, (u + 1) / 2 * 1.15)), v); d = V(math.sin(a), math.cos(a), 0); return V(math.sin(a) * r, math.cos(a) * r - .004, h), (d * .9 - V(0, 0, .35)).normalized()
        shield(m, wing, {"chest": 1}, "A", BRIGHT, nu=22, nv=10, edge=.07, up=.0030, thick=.006)
    belt(m, t, [(.996, .010), (.998, .024), (1.030, .024), (1.032, .010)], "L#2a1a14")
    for i in range(20):
        a = math.tau * (i + .5) / 20
        if abs(math.sin(a / 2)) > .16:
            p, n = k.at(a, 1.014, .026); stud(m, p, n, {"hips": 1}, .0082, BRIGHT)
    p, n = k.at(0, 1.014, .030); H = {"hips": 1}
    m.loft([(p - n * .006, .036, .027, H, .6), (p + n * .003, .036, .027, H, .6), (p + n * .007, .030, .021, H, .6), (p + n * .0055, .027, .018, H, .6)], BRIGHT, n=28, hint=V(1, 0, 0)); m.ball(p + n * .007, (.014, .008, .010), H, "A", n=18, m=10)
    leaf = lambda v: math.sin(PI * min(1, .02 + v * .62)) ** .62 if v < .8 else 1 - .10 * (v - .8) / .2
    hip_plate(k, 0, .40, .985, .735, GILT, BRIGHT, lift=.036, flare=.018, leg="", edge=.09, up=.0046, shape=leaf, pattern=curls(1.2, .9))
    for s, q in (("L", 1), ("R", -1)):
        hip_plate(k, q * 1.20, .66, .990, .750, GILT, BRIGHT, lift=.030, flare=.042, edge=.075, up=.0050, shape=lambda v: .55 + .45 * smooth(v * 1.9), pattern=curls(1.5, 1.0))
        hip_plate(k, q * 2.25, .46, .985, .800, GILT, BRIGHT, lift=.028, flare=.030, edge=.09, up=.0042, shape=lambda v: .60 + .40 * smooth(v * 1.9), pattern=curls(1.0, 1.0))
        guard(m, t, "leg", s, .352, .478, 1.08, GILT, BRIGHT, mid=0, key="trunk", lift=.013, bulge=.024, up=.0046, wt={"thigh" + s: .45, "shin" + s: .55}, shape=lambda v: .60 + .40 * math.sin(PI * v), pattern=curls(1.1, .9))
        guard(m, t, "leg", s, .492, .760, 1.12, GILT, BRIGHT, mid=0, key="trunk", lift=.013, up=.0040, flare=.012, shape=lambda v: 1 - .18 * v, pattern=lambda u, v: .0040 * max(0, math.sin(v * 26 + abs(u) * 5)) ** 4 + .0050 * max(0, 1 - abs(u) * 8))
        cuff(m, t, "leg", s, [(.742, .002), (.743, .014), (.768, .014), (.769, .002)], BRIGHT, n=36, key="trunk")
        guard(m, t, "arm", s, .300, .488, 1.30, GILT, BRIGHT, lift=.012, up=.0042, flare=.022, pattern=curls(1.1, 1.1))
        guard(m, t, "arm", s, .180, .262, 1.0, GILT, BRIGHT, lift=.010, up=.0034, bulge=.010, wt={"arm" + s: .5, "fore" + s: .5}, shape=lambda v: .7 + .3 * math.sin(PI * v))
        guard(m, t, "arm", s, .515, .588, .92, GILT, BRIGHT, lift=.0032, up=.0024, nv=6, thick=.004)
        pauldron(m, s, lambda j: "A" if j == 0 else GILT, BRIGHT, plates=5, r=.082, wide=1.45, step=.034, up=.0044, size=.050, pattern=lambda u, v: .0020 * max(0, math.sin(abs(u) * 14)) ** 3)
        p, n = k.at(q * .62, 1.338, .030); m.ball(p, (.014, .010, .014), {"chest": 1}, BRIGHT, n=18, m=10); m.ball(p + n * .006, (.008, .007, .008), {"chest": 1}, "T", n=14, m=8)
    m.hang = 1; p, n = k.at(.52, .998, .030); cord_end(m, p, LOOSE[2], "T", L=.13, r=.0040, s=1.0); m.hang = 0


OUTFITS = {f.__name__: f for f in (wanderer, shinobi, rogue, duelist, kimono, monk, crow, samurai, vanguard, regent)}


def outfit(name, sex):
    k = Kit(sex); OUTFITS[name](k)
    return k
