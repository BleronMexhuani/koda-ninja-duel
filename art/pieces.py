"""Ten more cuts, and the pieces that are sewn or strapped onto any of them (art/robes.py says which outfit wears what)."""
from outfits import *

IRON, INK = "M#4a4e57", "L#15110f"


# ---------- cuts ----------
def haori(k):
    """An open coat to the knee over a plain tunic and loose trousers."""
    m, t, b = k.m, k.t, k.b; k.skin.append("vee")
    boots(m, t, b, top=.24, col="C#d9d2c3", sole="D#5a3d2a", strap="C#b7ae9c"); k.sew(trousers(b, t, wide=.034), "B")
    D, F = k.sew(top(b, t, sleeve=.40, wide=.062, droop=.10, vee=1.18, grow=.07), cuffed(.384), lining="B:.8"); collar(m, t, D, F, vee=1.18, width=.042)
    k.sew(skirt(b, t, length=.52, gaps=[(0, .26)], full=1.35, flare=.06, follow=True), lambda c: "T" if c[2] < .542 else "A", lining="B:.8", hang=1)
    sash(k, "Q", "T", 1.000, 1.050, a=PI * .75); bracers(m, t, .40, .492, col="L#2a211c")


def tunic(k):
    """Short sleeves, bare forearms with wraps, a short split skirt."""
    m, t, b = k.m, k.t, k.b; k.skin += ["vee", "fore", "arm"]
    boots(m, t, b, top=.30); k.sew(trousers(b, t, wide=.020), "B")
    D, F = k.sew(top(b, t, sleeve=.17, wide=.018, vee=1.27), cuffed(.156), lining="A:.5"); collar(m, t, D, F)
    k.sew(skirt(b, t, length=.24, gaps=[(PI / 2, .14), (PI * 1.5, .14)], follow=True), lambda c: "T" if c[2] < .822 else "A", lining="A:.5", hang=1)
    sash(k, "B", "T", 1.000, 1.056, a=PI * .75); wraps(m, t, "arm", .30, .49, "C#c9bda4", "C#b0a288"); wraps(m, t, "leg", .60, .70, "C#c9bda4", "C#b0a288")


def scout(k):
    """A close-fitting night suit with a high neck and crossed belts."""
    m, t, b = k.m, k.t, k.b
    boots(m, t, b, top=.36, col="L#17151a"); k.sew(trousers(b, t, wide=.004, ease=.009), "A:.8")
    k.sew(top(b, t, sleeve=.475, wide=0, vee=None, ease=.008, neck=.062, grow=.07), lambda c: "B" if abs(c[0]) > .045 + .5 * max(0, c[2] - 1.15) and c[2] > 1.10 and abs(c[0]) < .20 else "A", lining="A:.5")
    m.loft([(V(0, .004, z), r, r * .98, {"chest": .6, "neck": .4} if z > 1.44 else "chest") for z, r in ((1.410, .084), (1.430, .080), (1.462, .069), (1.500, .064), (1.504, .056))], "B:.9", n=40, caps=(False, False))
    for u, tl in ((1.022, .020), (1.000, -.022)):
        belt(m, t, [(u - .012, .009), (u - .011, .0140), (u + .011, .0140), (u + .012, .009)], INK, tilt=tl, taut=2, w={"hips": 1}); p, n = k.at(.12 if tl > 0 else -.5, u + tl, .017); buckle(m, p, n, {"hips": 1}, (.022, .018), SILVER)
    wraps(m, t, "leg", .30, .42, "B:.7", "B:.55"); bracers(m, t, .36, .492, col="L#17151a", rim="T"); pouch(m, t, 2.1, .985, s=.9, col=INK, flap="L#26201d")


def tabard(k):
    """A quilted vest over the tunic, one long cloth in front and one behind."""
    m, t, b = k.m, k.t, k.b
    boots(m, t, b, top=.32); k.sew(trousers(b, t, wide=.016), "B:.8")
    k.sew(top(b, t, sleeve=.44, wide=.012, vee=None, neck=.066, grow=.09), cuffed(.424, "B"), lining="B:.5")
    D, F, W, R = vest(b, t, quilt=.0030); lay(m, D, F, W, R, "A", thick=.009)
    m.loft([(V(0, .004, z), r, r, "chest" if z < 1.44 else {"chest": .6, "neck": .4}) for z, r in ((1.405, .088), (1.430, .083), (1.468, .072), (1.473, .062))], "T", n=40, caps=(False, False))
    k.sew(skirt(b, t, length=.60, waist=1.03, gaps=[(PI / 2, .86), (PI * 1.5, .86)], full=1.05, flare=.03, follow=True), lambda c: "T" if c[2] < .458 else "A", lining="B:.6", hang=1)
    sash(k, "Q", "T", 1.000, 1.056, a=PI * .7); bracers(m, t)


def ranger(k):
    """A riding coat: short in front, long behind."""
    m, t, b = k.m, k.t, k.b; k.skin.append("vee")
    boots(m, t, b, top=.38, col="L#2c1e15"); k.sew(trousers(b, t, wide=.010), "B")
    D, F = k.sew(top(b, t, sleeve=.45, wide=.012, vee=1.30, grow=.08), cuffed(.430), lining="B:.7"); collar(m, t, D, F, vee=1.30, col="B:.8", width=.040)
    k.sew(skirt(b, t, length=.62, gaps=[(0, .80)], full=1.3, flare=.07, follow=True), lambda c: "T" if c[2] < .440 else "A", lining="B:.7", hang=1)
    belt(m, t, [(1.000, .0), (1.001, .010), (1.044, .010), (1.045, 0)], "L#2b1d14"); p, n = k.at(0, 1.022, .012); buckle(m, p, n, {"hips": 1}, (.032, .026), GOLD, r=.0036)
    pouch(m, t, 1.9, .985); pouch(m, t, -1.9, .985)


def pilgrim(k):
    """Very wide sleeves over pleated trousers."""
    m, t, b = k.m, k.t, k.b; k.skin.append("vee")
    boots(m, t, b, top=.22, col="C#e8e2d6", sole="D#5a3d2a", straps=())
    D, F = k.sew(top(b, t, sleeve=.42, wide=.075, droop=.24, vee=1.25, grow=.06), cuffed(.402, "A", "B"), lining="B:.7"); collar(m, t, D, F, vee=1.25, col="B")
    k.sew(hakama(b, t), lambda c: "T" if c[2] < .150 else "B", lining="B:.5")
    k.sew(skirt(b, t, length=.22, gaps=[(0, .10)], full=1.1, flare=.02, follow=True), "A", lining="A:.5", hang=1)
    sash(k, "Q", None, 1.000, 1.056, a=PI * .75)
    for u in (1.020, 1.036):
        rope(m, around(t, u, .0125), .0062, "T", closed=True)


def dancer(k):
    """No sleeves, wide pleated trousers, bands on the arms."""
    m, t, b = k.m, k.t, k.b; k.skin += ["vee", "arm", "fore"]
    boots(m, t, b, top=.22, col="C#d9d2c3", sole="D#5a3d2a", straps=())
    D, F = k.sew(top(b, t, sleeve=.085, wide=.006, vee=1.24), cuffed(.070), lining="A:.5"); collar(m, t, D, F, vee=1.24)
    k.sew(hakama(b, t, width=.135), lambda c: "T" if c[2] < .150 else "B", lining="B:.5"); sash(k, "Q", "T", .998, 1.064, a=PI * .75)
    for s in "LR":
        for d in (.205, .470):
            cuff(m, t, "arm", s, [(d, .001), (d + .001, .0065), (d + .017, .0065), (d + .018, .001)], "T", n=32)


def courtier(k):
    """Two layers of skirt under a broad sash."""
    m, t, b = k.m, k.t, k.b; k.skin.append("vee")
    boots(m, t, b, top=.22, col="C#e8e2d6", sole="D#5a3d2a", straps=())
    k.sew(trousers(b, t, wide=.0, ease=.006, to=.74), "B:.3")
    D, F = k.sew(top(b, t, sleeve=.43, wide=.058, droop=.22, vee=1.27, grow=.06, hem=1.03), cuffed(.410, "A", "T"), lining="B:.7"); collar(m, t, D, F, col="B", vee=1.27, width=.040)
    k.sew(skirt(b, t, length=.90, gaps=[(0, .05)], full=1.25, flare=.05, legs=.9, follow=True), lambda c: "T" if c[2] < .160 else "B", lining="B:.7", hang=1)
    k.sew(skirt(b, t, length=.46, gaps=[(0, .34)], full=1.3, flare=.055, lift=.010, follow=True), lambda c: "T" if c[2] < .600 else "A", lining="A:.5", hang=1)
    belt(m, t, [(.990, .002), (.992, .016), (1.03, .019), (1.09, .015), (1.110, .010), (1.112, 0)], ["T"] + ["Q"] * 3 + ["T"]); knot(m, t, PI, 1.055, "T", 1.4)


def brigand(k):
    """An open leather vest, bare arms, rolled trousers."""
    m, t, b = k.m, k.t, k.b; k.skin += ["arm", "fore", "chest", "vee"]
    boots(m, t, b, top=.28, col="L#2f2219"); k.sew(trousers(b, t, wide=.040, to=.62), "B")
    D, F, W, R = vest(b, t, ease=.011, low=.99, neck=.072, arm_r=.078, relax=5, room=.010); lay(m, D, F, W, R, lambda c: "T" if c[1] < 0 and abs(c[0]) < .013 else "A", thick=.005)
    k.sew(skirt(b, t, length=.16, gaps=[(0, .20), (PI, .14)], full=1.1, bend=8), "A:.8", lining="A:.5", hang=1)
    sash(k, "T", None, .995, 1.056, a=PI * .3); belt(m, t, [(1.012, .009), (1.013, .0145), (1.035, .0145), (1.036, .009)], "L#2b1d14", w={"hips": 1}); p, n = k.at(-.1, 1.024, .017); buckle(m, p, n, {"hips": 1}, (.026, .022), GOLD)
    wraps(m, t, "arm", .28, .49, "C#8d8472", "C#7a725f"); wraps(m, t, "leg", .60, .72, "C#8d8472", "C#7a725f")


def marshal(k):
    """A long officer's coat with side vents and broad cuffs."""
    m, t, b = k.m, k.t, k.b; k.skin.append("vee")
    boots(m, t, b, top=.38, col="L#141110"); k.sew(trousers(b, t, wide=.004, ease=.009), "B:.7")
    D, F = k.sew(top(b, t, sleeve=.46, wide=.022, vee=1.31, neck=.072, grow=.08), cuffed(.400, "A", "B"), lining="B:.8"); collar(m, t, D, F, vee=1.31, neck=.072, col="B", width=.044)
    k.sew(skirt(b, t, length=.76, gaps=[(0, .07), (PI / 2, .07), (PI * 1.5, .07)], full=1.4, flare=.07, follow=True), lambda c: "T" if c[2] < .300 else "A", lining="B:.8", hang=1)
    belt(m, t, [(1.004, .0), (1.005, .010), (1.050, .010), (1.051, 0)], "B:.6"); p, n = k.at(0, 1.028, .012); buckle(m, p, n, {"hips": 1}, (.034, .026), GOLD, r=.0036)
    for q in (1, -1):
        for u in (1.13, 1.19, 1.25):
            p, n = k.at(q * .42, u, .006); m.ball(p, (.0085, .006, .0085), trunk_w(p), GOLD, n=14, m=8)


CUTS = {f.__name__: f for f in (haori, tunic, scout, tabard, ranger, pilgrim, dancer, courtier, brigand, marshal)}


# ---------- pieces ----------
def sheet(m, at, wt, nu, nv, col, rim=None, thick=.005, edge=1):
    """A stiff or soft cloth given by a function (u, v in 0..1) -> point, with an inside and a border."""
    P = [[Vector(at(i / nu, j / nv)) for i in range(nu + 1)] for j in range(nv + 1)]; f, g = [], []
    for j in range(nv + 1):
        f.append([]); g.append([])
        for i in range(nu + 1):
            du = P[j][min(nu, i + 1)] - P[j][max(0, i - 1)]; dv = P[min(nv, j + 1)][i] - P[max(0, j - 1)][i]; n = du.cross(dv).normalized(); w = wt(P[j][i], i / nu, j / nv) if callable(wt) else wt
            f[-1].append(m.vert(P[j][i] + n * thick / 2, w)); g[-1].append(m.vert(P[j][i] - n * thick / 2, w))
    for j in range(nv):
        for i in range(nu):
            c = rim if rim and (j >= nv - edge or i < edge or i >= nu - edge) else col
            m.face((f[j][i], f[j][i + 1], f[j + 1][i + 1], f[j + 1][i]), c); m.face((g[j][i + 1], g[j][i], g[j + 1][i], g[j + 1][i + 1]), c)
    for j in range(nv):
        for i in (0, nu):
            m.face((f[j][i], g[j][i], g[j + 1][i], f[j + 1][i]), rim or col)
    for i in range(nu):
        for j in (0, nv):
            m.face((f[j][i], f[j][i + 1], g[j][i + 1], g[j][i]), rim or col)


def slant(k, lift, mid=1.215, rise=.175, n=60):
    """A closed line from the left shoulder to the right hip, on top of the clothes."""
    tr = k.t.tree("trunk"); out = []
    for i in range(n):
        a = math.tau * i / n; d = V(math.sin(a), math.cos(a), 0); u = mid + rise * math.sin(a); h = tr.ray_cast(V(0, 0, u) + d * .6, -d, .62); out.append((a, u, (h[0] - V(0, 0, u)).length if h[0] else .14))
    r = np.array([x[2] for x in out])
    for _ in range(10):
        r = np.maximum(r, (np.roll(r, 1) + np.roll(r, -1)) / 2)
    return [(V(math.sin(a) * (q + lift), math.cos(a) * (q + lift), u), trunk_w(V(0, 0, u))) for (a, u, _), q in zip(out, r)]


def add_plates(k):
    for s in "LR":
        pauldron(k.m, s, lambda j: "A" if j % 2 else "A:.8", GOLD, plates=5, r=.082, wide=1.40, up=.0040, size=.050)


def add_lacquer(k):
    for s in "LR":
        pauldron(k.m, s, lambda j: "X#1c1a1e", "T", plates=6, r=.086, wide=1.5, step=.032, up=.0046, size=.050, pattern=lambda u, v: .0022 * (int(u * 9 + 20) % 2))


def add_onepad(k):
    pauldron(k.m, "L", lambda j: IRON if j % 2 else STEEL, GOLD, plates=6, r=.088, wide=1.5, step=.036, up=.0044, size=.054)
    a, d = AXIS["armL"]; o = V(1, 0, .60).normalized()
    for j in range(3):
        c = a + d * (-.020 + j * .042) + o * .090; k.m.spike(c, c + o * .055 + V(0, 0, .012), .012, {"armL": .7, "chest": .3}, GOLD, thick=.9, n=10, segs=5)
    p = slant(k, .010); k.m.strip([(q, Vector((q.x, q.y, 0)).normalized(), .030, w) for q, w in p + p[:1]], .03, "chest", "L#2b1d14", thick=.005)


def add_wings(k):
    """Stiff pointed shoulders of a court vest."""
    m = k.m; tr = k.t.tree("trunk")
    for q in (1, -1):
        def at(u, v, q=q):
            y = lerp(-.115, .115, u) * (1 - .30 * v); x = q * lerp(.062, .300, v); h = tr.ray_cast(V(x if abs(x) < .15 else q * .15, y, 1.62), V(0, 0, -1), .5); z = min(h[0].z if h[0] else 1.36, 1.425 - .9 * max(0, abs(y) - .05))
            return V(x, y, max(z, 1.33) + .014 + .050 * v ** 1.6 - .30 * y * y * 8 * (1 - v))
        sheet(m, at, lambda p, u, v, q=q: {"chest": 1 - .25 * v, "arm" + "LR"[q < 0]: .25 * v}, 20, 18, "A", "T", thick=.006)
        for f in (-1, 1):  # the band that runs down into the sash
            pts = []
            for i in range(14):
                u = lerp(1.41, 1.05, i / 13); a = q * lerp(.55, .22, i / 13) if f < 0 else PI - q * lerp(.60, .26, i / 13); p, n = k.at(a, u, .010); pts.append((p, n, lerp(.085, .045, i / 13), trunk_w(p)))
            m.strip(pts, .06, "chest", "A", thick=.005)


def pelt(k, n, seed, cols, r1=.165):
    """A thick fur collar: long soft tufts in rows, the lower ones first."""
    rnd = random.Random(seed); tr = k.t.tree("all")
    for i in range(n):
        f = 1 - i / n; a = rnd.uniform(0, math.tau); d = Vector((math.sin(a), -math.cos(a), 0)); r = lerp(.074, r1 * (1 if abs(d.x) > .5 else lerp(1, .84, 1 - abs(d.x) * 2)), f ** .8); h = tr.ray_cast(Vector((d.x * r, d.y * r + NECKY, 1.47)), Vector((0, 0, -1)), .4)
        if not h[0]:
            continue
        q = h[1] if h[1].z > 0 else -h[1]; L = rnd.uniform(.040, .064); dn = (d + Vector((rnd.uniform(-.35, .35), rnd.uniform(-.35, .35), -.35))).normalized(); dn = (dn - q * dn.dot(q) * .8).normalized()
        k.m.spike(h[0] - q * .002, h[0] + dn * L + q * rnd.uniform(.010, .024), .0085, k.b.weights(h[0]) if abs(d.x) > .6 and r > .13 else "chest", rnd.choice(cols), bend=q * .016, thick=.45, n=4, segs=4)


def add_fur(k):
    pelt(k, 2100, 3, ("C#d8d0c0", "C#c4b9a4", "C#e6dfd0", "C#b3a78f"))


def add_darkfur(k):
    pelt(k, 2100, 7, ("C#2b2622", "C#3a332d", "C#1d1a18", "C#4a4038"), .172)


def add_mantle(k):
    """A short cape around both shoulders."""
    m, b = k.m, k.b; tr = k.t.tree("all")
    def at(u, v):
        a = lerp(.30, math.tau - .30, u); d = V(math.sin(a), math.cos(a) , 0); side = abs(math.sin(a)); r = lerp(.082, lerp(.150, .255, side ** 1.2), v ** .8); h = tr.ray_cast(Vector((d.x * r, d.y * r + NECKY, 1.60)), V(0, 0, -1), .5)
        base = h[0].z if h[0] and h[0].z > 1.20 else 1.24; z = min(max(base, 1.30 - .06 * v) + .021 + .017 * max(0, -math.cos(a)) * smooth(v * 3), 1.452 - .030 * max(0, math.cos(a)) - .02 * v) - (.10 * smooth((v - .62) / .38)); f = 1 + .045 * math.sin(a * 13) * v * v
        return Vector((d.x * r * f, d.y * r * f + NECKY, z))
    def wt(p, u, v):
        x = smooth((abs(p.x) - .13) / .12) * .55; return {"chest": 1 - x, "arm" + ("L" if p.x > 0 else "R"): x} if x > .01 else "chest"
    sheet(m, at, wt, 90, 16, "A", "T", thick=.004, edge=2)
    for q in (1, -1):
        p = Vector(at(0 if q < 0 else 1, .12)); m.ball(p + V(0, .010, 0), (.013, .008, .013), "chest", GOLD, n=16, m=10)
    a, c = Vector(at(0, .12)), Vector(at(1, .12)); rope(m, [(a + V(0, .012, 0), "chest"), ((a + c) / 2 + V(0, .024, -.016), "chest"), (c + V(0, .012, 0), "chest")], .0042, "T")


def add_feathers(k):
    m, b = k.m, k.b; rnd = random.Random(11); tr = k.t.tree("all")
    for row in range(7):
        cnt = 38 + row * 4
        for i in range(cnt):
            a = math.tau * (i + .5 * (row % 2)) / cnt
            if math.cos(a) > .88 - row * .03:
                continue
            r = lerp(.088, .200, row / 6) * (1 if abs(math.sin(a)) > .5 else lerp(1, .74, row / 6)); d = V(math.sin(a), math.cos(a), 0); h = tr.ray_cast(Vector((d.x * r, d.y * r, 1.47)), V(0, 0, -1), .5)
            if not h[0]:
                continue
            q = h[1] if h[1].z > 0 else -h[1]; dn = Vector((d.x, d.y, -.9)); dn = (dn - q * dn.dot(q)).normalized(); L = rnd.uniform(.066, .096)
            m.spike(h[0] + q * .005, h[0] + dn * L + q * .010, .0125, b.weights(h[0]), ("T:%.2f" if row > 4 else "A:%.2f") % rnd.uniform(.6, 1.15), bend=q * .010, thick=.16, n=6, segs=6, hint=V(math.cos(a), -math.sin(a), 0))


def add_shimenawa(k):
    """The thick straw rope of a shrine, worn across the body."""
    p = slant(k, .022); rope(k.m, p, .0185, "C#d9c59a", closed=True, col2="C#bfa877"); k.m.hang = 1
    for i in (3, 9, 51):
        q, w = p[i % 60]; n = Vector((q.x, q.y, 0)).normalized(); charm(k.m, q + n * .018 - V(0, 0, .012), n, lambda f, w=w: w, L=.10, width=.030, seed=i, paper="W#f2ede0", ink="C#f2ede0", seal="C#f2ede0")
    k.m.hang = 0


def add_stole(k):
    """A brocade band over one shoulder."""
    p = slant(k, .010); m = k.m
    def at(u, v):
        i = u * 60; a, b_ = p[int(i) % 60][0], p[(int(i) + 1) % 60][0]; q = a.lerp(b_, i % 1); return q + V(0, 0, lerp(.050, -.050, v)) + Vector((q.x, q.y, 0)).normalized() * .003 * math.sin(v * 9 + u * 12)
    sheet(m, at, lambda q, u, v: trunk_w(q), 60, 10, "Q", "T", thick=.005)


def add_beads(k):
    """Big prayer beads that lie on the shoulders and hang on the breast."""
    m, tr = k.m, k.t.tree("all"); path = []
    for i in range(240):
        a = math.tau * i / 240; d = V(math.sin(a), math.cos(a), 0); c = max(0, math.cos(a)); f = smooth((c - .15) / .5)
        h = tr.ray_cast(Vector((d.x * .104, d.y * .092 + NECKY, 1.47)), Vector((0, 0, -1)), .5); top_ = (h[0] + Vector((0, 0, .015))) if h[0] else Vector((d.x * .104, d.y * .1, 1.40)); top_.z = min(top_.z, 1.445)
        u = 1.425 - .185 * c ** 1.4; x = d.x * .135; h = tr.ray_cast(Vector((x, -.6, u)), Vector((0, 1, 0)), .9); front = (h[0] + Vector((0, -.019, 0))) if h[0] else top_
        path.append(top_.lerp(front, f))
    for _ in range(12):
        path = [(path[i - 1] + path[i] * 2 + path[(i + 1) % 240]) / 4 for i in range(240)]
    L = [0]
    for i in range(240):
        L.append(L[-1] + (path[(i + 1) % 240] - path[i]).length)
    n = int(L[-1] / .0345)
    for j in range(n):
        g = L[-1] * j / n; i = max(q for q in range(240) if L[q] <= g); p = path[i].lerp(path[(i + 1) % 240], (g - L[i]) / max(1e-6, L[i + 1] - L[i])); m.ball(p, (.0172,) * 3 if j % 5 else (.0205,) * 3, "chest", "D#20140e" if j % 5 else "T", n=18, m=12)


def add_breast(k):
    trunk_plate(k, 0, .95, 1.120, 1.355, IRON, GOLD, lift=.018, bulge=.016, edge=.07, up=.0044, shape=lambda v: .78 + .22 * math.sin(PI * min(1, v * .9 + .1)), pattern=lambda u, v: .006 * max(0, 1 - abs(u) * 5))
    trunk_plate(k, PI, .92, 1.120, 1.360, IRON, GOLD, lift=.015, edge=.06, up=.0040)
    for q in (1, -1):
        p = [k.at(q * a, u, .016) for a, u in ((.98, 1.18), (1.57, 1.18), (2.18, 1.18))]; k.m.strip([(x, n, .024, trunk_w(x)) for x, n in p], .024, "chest", "L#2b1d14", thick=.005)


def add_lames(k):
    """Laced rows of small plates around the chest."""
    for j in range(7):
        for a in (0, PI):
            trunk_plate(k, a, 1.10, 1.085 + j * .036, 1.130 + j * .036, "A" if j % 2 else "A:.75", "T", lift=.0150 + .0004 * (6 - j), edge=.05, up=.0026, nv=4, pattern=lambda u, v: .0022 * (int(u * 14 + 30) % 2))


def add_mirror(k):
    """A polished bronze mirror on the breast, held by cords."""
    m = k.m; p, n = k.at(0, 1.245, .018); W = {"chest": .75, "spine": .25}
    m.loft([(p - n * .006, .052, .052, W), (p + n * .002, .052, .052, W), (p + n * .006, .044, .044, W), (p + n * .003, .041, .041, W), (p + n * .007, .012, .012, W)], [GOLD, GOLD, GOLD, "M#e2d3a0"], n=40, hint=V(1, 0, 0))
    for i in range(8):
        a = math.tau * i / 8; m.ball(p + n * .005 + V(math.sin(a) * .047, 0, math.cos(a) * .047), (.004,) * 3, W, "T", n=10, m=6)
    for q in (1, -1):
        rope(m, [(k.at(q * a, u, .012)[0], trunk_w(V(0, 0, u))) for a, u in ((.24, 1.265), (.50, 1.31), (.80, 1.35), (1.05, 1.385))], .0055, "T"); rope(m, [(k.at(q * a, u, .012)[0], trunk_w(V(0, 0, u))) for a, u in ((.24, 1.225), (.75, 1.20), (1.57, 1.18), (2.4, 1.17), (PI, 1.17))], .0055, "T")
    k.m.hang = 1; cord_end(m, p + V(0, .010, -.052), W, "T", L=.070, r=.0042, s=1.1); k.m.hang = 0


def add_belts(k):
    """Two crossed straps with throwing knives."""
    m = k.m
    for q in (1, -1):
        pts = []
        for i in range(18):
            f = i / 17; u, x = lerp(1.405, 1.06, f), q * lerp(.105, -.120, f); h = k.t.tree("trunk").ray_cast(V(x, .5, u), V(0, -1, 0), .8)
            if h[0]:
                n = h[1] if h[1].y < 0 else -h[1]; pts.append((h[0] + n * (.005 + .005 * (q > 0)), n, .030, trunk_w(h[0])))
        m.strip(pts, .03, "chest", "L#2b1d14", thick=.005)
        for i in range(1, len(pts) - 1, 3):
            stud(m, pts[i][0] + pts[i][1] * .005, pts[i][1], pts[i][3], .0042)
        if q > 0:
            knives(m, [(pts[i][0] + pts[i][1] * .004, pts[i][1], (pts[i + 1][0] - pts[i - 1][0]).cross(pts[i][1]) + V(0, 0, .012)) for i in (3, 5, 7)], pts[5][3])
    p, n = k.at(0, 1.235, .018); m.loft([(p - n * .004, .020, .020, "chest"), (p + n * .004, .020, .020, "chest"), (p + n * .006, .013, .013, "chest")], GOLD, n=24, hint=V(1, 0, 0))


def add_tassets(k):
    for q in (1, -1):
        hip_plate(k, q * 1.25, .60, .990, .740, "A", GOLD, lift=.036, flare=.050, edge=.08, up=.0046, shape=lambda v: .60 + .40 * smooth(v * 1.9))
        hip_plate(k, q * 2.30, .42, .985, .800, "A:.8", GOLD, lift=.032, flare=.036, edge=.09, up=.0040, shape=lambda v: .62 + .38 * smooth(v * 1.9))


def add_apron(k):
    """One long embroidered cloth in front."""
    k.sew(skirt(k.b, k.t, length=.62, waist=1.01, gaps=[(PI, PI - .46)], full=1.0, flare=.045, lift=.014, follow=True), lambda c: "T" if c[2] < .425 or abs(c[0]) > .098 else "Q", lining="B:.6", hang=1)


def add_train(k):
    """A half coat that hangs from the belt behind."""
    k.sew(skirt(k.b, k.t, length=.74, waist=1.02, gaps=[(0, 1.18)], full=1.35, flare=.085, lift=.014, follow=True), lambda c: "T" if c[2] < .312 else "A", lining="B:.8", hang=1)


def add_bigbow(k):
    m = k.m; p, n = k.at(PI, 1.075, .016); W = {"spine": .6, "hips": .4}
    for q in (1, -1):
        m.ball(p + n * .024 + V(q * .092, 0, .022), (.092, .032, .066), W, "Q", n=36, m=24, shape=lambda x, y, z: (x, y * (.45 + .55 * abs(x)), z * (.36 + .64 * abs(x)) * (1 + .07 * math.sin(x * 14))))
    m.ball(p + n * .034, (.026, .026, .036), W, "T", n=20, m=14); m.hang = 1
    for q in (1, -1):
        m.strip([(p + V(q * (.022 + .014 * f), 0, -.020 - .34 * f) + n * (.026 + .052 * f), n, .058 + .012 * f, {"hips": 1 - .3 * f, "thigh" + "LR"[q < 0]: .3 * f}) for f in [i / 12 for i in range(13)]], .06, "hips", "Q", thick=.004)
    m.hang = 0


def add_hiprope(k):
    m, t = k.m, k.t; rope(m, around(t, 1.026, .024), .0150, "C#d9c59a", closed=True, col2="C#bfa877"); m.hang = 1; H = {"hips": 1}
    for i, a in enumerate((-.75, -.25, .25, .75)):
        p, n = k.at(a, .998, .036); charm(m, p, n, lambda f, a=a: {"hips": 1 - .45 * f, ("thighL" if a > 0 else "thighR"): .45 * f}, L=.17 + .03 * (i % 2), width=.036, seed=i + 5, paper="W#f2ede0", seal="T")
    p, n = k.at(1.5, 1.02, .030); bow(m, p, n, H, "C#d9c59a", s=1.1, r=.0080, tail=.22); m.hang = 0


def add_chains(k):
    m = k.m; m.hang = 1; H = {"hips": 1}
    for u0, sag, a0 in ((1.012, .060, .30), (1.008, .110, .22), (1.012, .060, -1.75)):
        chain(m, [(p, H) for p, _ in around(k.t, u0, .022, 26, a0=a0, a1=a0 + 1.45, sag=sag)], .0066, SILVER)
    m.hang = 0
    for a in (.26, 1.75, -.30, -1.75):
        p, n = k.at(a, 1.012, .018); m.ball(p, (.011, .008, .011), H, SILVER, n=14, m=8)


def add_gourds(k):
    m = k.m; m.hang = 1; H = {"hips": 1}; p, n = k.at(-1.2, .980, .046); gourd(m, p, LOOSE[2], 1.15); rope(m, [(p, H), (p + V(0, 0, .050) - n * .022, H)], .0034, "T"); m.hang = 0
    pouch(m, k.t, 1.5, .985); pouch(m, k.t, 2.05, .985, s=.9, col="L#33261c"); pouch(m, k.t, -1.9, .985, s=1.1)


def add_gauntlets(k):
    for s in "LR":
        guard(k.m, k.t, "arm", s, .300, .488, 1.30, IRON, GOLD, lift=.013, up=.0042, flare=.022, pattern=lambda u, v: .004 * max(0, 1 - abs(u) * 4)); guard(k.m, k.t, "arm", s, .180, .262, 1.0, IRON, GOLD, lift=.012, up=.0034, bulge=.010, wt={"arm" + s: .5, "fore" + s: .5}, shape=lambda v: .7 + .3 * math.sin(PI * v))
        guard(k.m, k.t, "arm", s, .515, .586, .90, IRON, GOLD, lift=.0036, up=.0022, nv=6, thick=.004)


def add_greaves(k):
    for s in "LR":
        guard(k.m, k.t, "leg", s, .352, .478, 1.08, IRON, GOLD, mid=0, key="trunk", lift=.013, bulge=.022, up=.0044, wt={"thigh" + s: .45, "shin" + s: .55}, shape=lambda v: .62 + .38 * math.sin(PI * v))
        guard(k.m, k.t, "leg", s, .492, .760, 1.12, IRON, GOLD, mid=0, key="trunk", lift=.014, up=.0040, flare=.012, shape=lambda v: 1 - .18 * v, pattern=lambda u, v: .006 * max(0, 1 - abs(u) * 4))


def add_scrolls(k):
    """Three scrolls across the small of the back."""
    m = k.m; W = {"hips": .6, "spine": .4}
    for j, (u, r, c) in enumerate(((1.030, .026, "C#d8c9a4"), (1.088, .023, "B"), (1.138, .020, "C#d8c9a4"))):
        p, n = k.at(PI, u, .030); L = .135 - .015 * j
        m.loft([(p + V(x * L, 0, 0), q, q, W) for x, q in ((-1.28, .008), (-1.27, .015), (-1.10, .015), (-1.09, .009), (-1, .009), (-.99, r), (.99, r), (1, .009), (1.09, .009), (1.10, .015), (1.27, .015), (1.28, .008))], ["D#4a2d1b"] * 5 + [c] + ["D#4a2d1b"] * 5, n=22, hint=V(0, 1, 0))
        rope(m, [(p + V(0, math.cos(q) * (r + .003), math.sin(q) * (r + .003)), W) for q in [math.tau * i / 14 for i in range(14)]], .0040, "T", closed=True)


ADDS = {f.__name__[4:]: f for f in (add_plates, add_lacquer, add_onepad, add_wings, add_fur, add_darkfur, add_mantle, add_feathers, add_shimenawa, add_stole, add_beads, add_breast, add_lames, add_mirror, add_belts, add_tassets, add_apron, add_train, add_bigbow, add_hiprope, add_chains, add_gourds, add_gauntlets, add_greaves, add_scrolls)}


def add(name, sex):
    """Fits a piece over ordinary clothes and keeps only the piece."""
    k = Kit(sex); b, t = k.b, k.t; k.sew(trousers(b, t, wide=.020), "B"); k.sew(top(b, t, sleeve=.42, wide=.012, vee=1.27), "A")
    if name in ("tassets", "apron", "train", "bigbow", "hiprope", "chains", "gourds", "scrolls"):
        k.sew(skirt(b, t, length=.30, flare=.05, follow=True), "A"); sash(k, a=PI * .75)
    k.m = Mesh(); ADDS[name](k)
    return k

OUTFITS.update(CUTS)
