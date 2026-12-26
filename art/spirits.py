"""Giants that a technique can call: armour for the violet warlord and the ash colossus, the golden guardian's
crown, a golem of river stones, and an hourglass. All but the last hang on the fighters' own skeleton.
blender -b --factory-startup -P art/spirits.py -- <out dir> [part ...]"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wardrobe import *
from mathutils import noise

ARMS = {s: (BONES["arm" + s][1], (BONES["arm" + s][2] - BONES["arm" + s][1]).normalized()) for s in "LR"}


def horn(m, pts, r, w, col, n=12, tip=.10, rings=0, ring_col="M:1.2"):
    """A horn along a smooth curve through pts, thick at the root and sharp at the end."""
    N, out = 22, []
    def at(t):
        q = list(pts)
        while len(q) > 1:
            q = [a.lerp(b, t) for a, b in zip(q, q[1:])]
        return q[0]
    for i in range(N + 1):
        t = i / N; k = r * ((1 - t) ** .75 * (1 - tip) + tip * (1 - t)) + .0006
        if rings and t < .55:
            k *= 1 + .10 * (.5 + .5 * math.sin(t * rings * math.tau))
        out.append((at(t), k, k, w))
    m.loft(out, col, n=n)


# ---------- violet warlord ----------
def ribs():
    """A cage of light: spine and seven pairs of ribs, open in front like two hands about to close."""
    m = Mesh(); W = lambda u: {"chest": smooth((u - 1.10) / .12), "spine": 1 - smooth((u - 1.10) / .12)}
    for i in range(13):
        u = 1.00 + i * .040; f = -.175 - .025 * math.sin((u - 1.0) / .5 * PI)
        m.ball(V(0, f, u), (.030, .026, .017), W(u), "P#ffffff", n=12, m=8)
        m.spike(V(0, f - .01, u), V(0, f - .085, u - .020), .012, W(u), "P#ffffff", thick=.6, n=7, segs=4)
    for i in range(7):
        u = 1.445 - i * .058; wide = (.205, .245, .262, .262, .250, .230, .205)[i]; deep = (.150, .185, .205, .208, .195, .175, .150)[i]; end = (2.80, 2.85, 2.86, 2.80, 2.66, 2.45, 2.15)[i]
        for q in (1, -1):
            rows = []
            for k in range(25):
                t = k / 24; a = t * end
                p = V(q * math.sin(a) * wide, -math.cos(a) * deep - .015, u + .030 * math.sin(a) - .055 * t * t)
                r = lerp(.0150, .0085, t) * (1 + .25 * math.exp(-((t - .06) / .05) ** 2)) * (1 if t < .97 else .6)
                rows.append((p, r * 1.35, r, W(u)))
            m.loft(rows, "P#ffffff", n=9, hint=V(0, 0, 1))
    m.loft([(V(0, .172 - .03 * i, 1.415 - .055 * i), .020 - .002 * i, .010, W(1.4)) for i in range(4)], "P#ffffff", n=10)
    for q in (1, -1):  # collar bones and shoulder blades
        horn(m, [V(q * .015, .165, 1.435), V(q * .10, .16, 1.475), V(q * .20, .06, 1.475), V(q * .265, -.03, 1.450)], .016, "chest", "P#ffffff", n=9, tip=.5)
        plate(m, q * PI - q * .95, q * PI - q * .28, [(1.27, .19, .205), (1.34, .21, .222), (1.43, .20, .210)], "P#ffffff", "chest", cols=8, thick=.010)
    return m


def helm(kind="titan"):
    m = Mesh(); titan = kind == "titan"
    def s(x, y, z):  # a heavy demon mask under the helmet
        k = 1.10
        if y > .15:
            brow = math.exp(-((abs(x) - .34) / .24) ** 2 - ((z - .10) / .09) ** 2); cheek = math.exp(-((abs(x) - .52) / .16) ** 2 - ((z + .30) / .13) ** 2)
            jaw = math.exp(-((abs(x)) / .42) ** 2 - ((z + 1.02) / .20) ** 2); nose = math.exp(-(x / .13) ** 2 - ((z + .28) / .14) ** 2)
            k += .15 * brow + .10 * cheek + .16 * jaw + .13 * nose - .10 * math.exp(-((abs(x) - .38) / .13) ** 2 - ((z + .08) / .07) ** 2)
        return x * k, y * k, z * k
    carved(m, "A", s, wrap=False)
    for q in (1, -1):  # burning slits under heavy brows
        c = surface(q * .40, -.075) + V(0, .0150, .008)
        for grow, off, col in ((1.55, 0, "W#050205"), (1.0, .0022, "G#ffffff")):
            pts = [(-.024, -.007), (-.010, .001), (.010, .009), (.029, .017), (.018, .000), (-.004, -.009)]
            ids = [m.vert(c + V(q * a * (.6 + .4 * grow), off - 3.0 * a * a, b * grow + a * .16), "head") for a, b in pts]; mid = m.vert(c + V(0, off + .001, 0), "head")
            for i in range(6):
                m.face((mid, ids[i], ids[(i + 1) % 6]), col)
        horn(m, [P(q * .10, 1.16, .02), P(q * .36, 1.36, .12), P(q * .66, 1.18, .30), P(q * .92, .80, .52)], .0135, "head", "T", n=9, tip=.2)
    for q in (1, -1):  # fangs up and down, moustache of metal
        m.spike(P(q * .26, 1.14, -.72), P(q * .31, 1.30, -.34), .0085, "head", "P#ffffff", thick=1, n=8)
        for x in (.09, .17):
            m.spike(P(q * x, 1.18, -.44), P(q * x, 1.21, -.62), .0050, "head", "P#ffffff", thick=1, n=6)
        horn(m, [P(q * .14, 1.24, -.36), P(q * .62, 1.34, -.30), P(q * .95, 1.05, -.62), P(q * 1.45, .85, -.42)], .0085, "head", "T", n=8)
    xs = [lerp(-.46, .46, i / 18) for i in range(19)]; lip = lambda x: -.62 + .20 * x * x * 2.2
    m.loft([(P(x, 1.205 - .34 * x * x, lip(x)), .0035, .019 * math.sqrt(max(0, 1 - (x / .48) ** 2)) + .0015, "head") for x in xs], "G#ffffff", n=10, hint=V(0, 1, 0))
    for i in range(9):  # a grin full of teeth in front of the fire
        x = (i - 4) * .098; h = .150 if i % 2 else .115
        for up in (1, -1):
            b = P(x + .02 * up, 1.235 - .34 * x * x, lip(x) + up * .185); m.spike(b, b - V(0, 0, up * h * HR[2] * .98), .0052, "head", "P#ffffff", thick=.8, n=6, segs=3)
    def bowl(x, y, z):
        a = head_shape(x, y, z, .3); k = 1.24 if z > .16 else .92
        return tuple(v * k for v in a)
    m.ball(HC, HR, "head", "B", n=48, m=36, shape=bowl)
    for i in range(18):
        a = math.tau * i / 18
        m.loft([(P(math.sin(a) * math.sin(p) * 1.25, math.cos(a) * math.sin(p) * 1.25, math.cos(p) * 1.26), .0045, .0045, "head") for p in [lerp(.10, 1.36, k / 8) for k in range(9)]], "T", n=6, hint=V(math.cos(a), -math.sin(a), 0))
    m.strip([(P(math.sin(a) * 1.40, math.cos(a) * 1.62, .27 - .09 * a * a + .10 * math.exp(-(a / .18) ** 2)), V(math.sin(a) * .4, math.cos(a) * .4, 1), .060) for a in [lerp(-1.35, 1.35, i / 20) for i in range(21)]], .06, "head", "A:.8", thick=.008)
    for j in range(5):
        plate(m, .95, math.tau - .95, [(HC.z + .020 - j * .036, .138 + j * .026, .156 + j * .026), (HC.z - .022 - j * .036, .152 + j * .027, .170 + j * .027)], "A", "head", cols=28, thick=.006, rim="T")
    for q in (1, -1):  # turned-back wings beside the face
        m.strip([(P(q * 1.62, .75 - .9 * t, .16 + .75 * t), V(q * .9, .5, .4), .075 * (1 - .45 * t)) for t in [i / 6 for i in range(7)]], .07, "head", "A", thick=.008)
    if titan:
        for q in (1, -1):
            horn(m, [P(q * .55, 1.02, .86), P(q * 1.65, 1.35, .95), P(q * 2.45, .95, 2.10), P(q * 1.70, .55, 3.75)], .034, "head", "P#ffffff", rings=9)
            horn(m, [P(q * .95, .30, .95), P(q * 1.95, .05, 1.20), P(q * 2.60, -.60, 1.75), P(q * 2.55, -1.15, 2.60)], .021, "head", "P#ffffff")
        for i in range(7):  # flame crest
            x = (i - 3) / 3
            horn(m, [P(x * .26, 1.40 - .25 * abs(x), .62), P(x * .52, 1.55 - .4 * abs(x), 1.15), P(x * .85 + .06, 1.10, 1.70), P(x * .70 + .10, .92, 2.45 - .95 * abs(x))], .016, "head", "T", n=8)
    else:
        for i in range(9):  # a crown of broken rock
            a = lerp(-1.9, 1.9, i / 8); h = 1.55 + .55 * math.cos(a) + .25 * math.sin(i * 5.1)
            b = P(math.sin(a) * 1.18, math.cos(a) * 1.18, .55); m.spike(b, P(math.sin(a) * 1.55, math.cos(a) * 1.45, h), .030, "head", "N#8a8078", bend=V(0, 0, 0), thick=.8, n=6, segs=5)
        for q in (1, -1):
            horn(m, [P(q * .95, .40, .55), P(q * 2.20, .75, .25), P(q * 2.65, 1.35, 1.15), P(q * 2.05, 1.70, 2.05)], .042, "head", "N#b0a598", rings=12)
        for q in (1, -1):
            for j in range(4):  # a beard of cinders
                horn(m, [P(q * (.10 + .15 * j), 1.12 - .06 * j, -1.02), P(q * (.12 + .18 * j), 1.42, -1.50), P(q * (.10 + .16 * j), 1.30, -2.00 + .18 * j), P(q * (.05 + .14 * j), 1.50, -2.55 + .25 * j)], .017, "head", "T", n=7)
    return m


def mantle(kind="titan"):
    """Shoulder guards as wide as doors, a high collar, gauntlets, and tongues of flame down the back."""
    m = Mesh()
    for s, q in (("L", 1), ("R", -1)):
        a, d = ARMS[s]; out = V(q, 0, .62).normalized(); f = V(0, 1, 0); w = {"arm" + s: .55, "chest": .45}
        for j in range(5):
            z0, z1 = -.075 + j * .060, .000 + j * .060; r0, r1 = .098 + .016 * j, .118 + .018 * j; wide = .150 + .012 * j
            grid = [[m.vert(a + d * lerp(z0, z1, t) + out * (lerp(r0, r1, t) + l - .060 * x * x) + f * x * lerp(wide, wide * 1.06, t), w) for x in [i / 14 * 2 - 1 for i in range(15)]] for t, l in ((0, -.010), (0, 0), (.80, 0), (.82, .008), (1, .008), (1, -.010))]
            for k, (g0, g1) in enumerate(zip(grid, grid[1:])):
                for i in range(14):
                    m.face((g0[i], g0[i + 1], g1[i + 1], g1[i]), "T" if k >= 2 else "A")
            if j < 4:
                for i in range(3):
                    x = (i - 1) * .62; b = a + d * lerp(z0, z1, .5) + out * (lerp(r0, r1, .5) - .060 * x * x) + f * x * wide
                    m.ball(b, (.011, .011, .011), w, "T", n=8, m=6)
        for i, x in enumerate((-.8, -.3, .25, .75)):  # spikes along the top edge
            b = a - d * .070 + out * (.100 - .060 * x * x) + f * x * .150
            horn(m, [b, b + out * .07 - d * .05, b + out * .10 - d * .14, b + out * .07 - d * (.22 + .05 * (i % 2))], .021, w, "P#ffffff" if kind == "titan" else "N#b0a598", n=9)
        a2, d2 = BONES["fore" + s][1], ARMS[s][1]; side = Vector((0, 1, 0)); up = d2.cross(side).normalized()
        rings = [(.02, .055), (.05, .066), (.14, .060), (.20, .062), (.235, .074), (.240, .060)]
        m.loft([(a2 + d2 * t, r, r, "fore" + s) for t, r in rings], ["A", "A", "A", "T", "T"], n=22, hint=up)
        for t in (.07, .12, .17):  # fins on the forearm
            b = a2 + d2 * t + V(q * .052, 0, .040); horn(m, [b, b + V(q * .05, 0, .04), b + V(q * .06, -.02, .075) - d2 * .06, b + V(q * .045, -.04, .085) - d2 * .13], .013, "fore" + s, "P#ffffff" if kind == "titan" else "N#b0a598", n=7)
    for j in range(3):
        plate(m, .55, math.tau - .55, [(1.415 + j * .030, .150 + j * .018, .140 + j * .020), (1.470 + j * .034, .178 + j * .022, .172 + j * .024)], "A" if j % 2 == 0 else "B", "chest", cols=26, thick=.008, rim="T")
    rnd = random.Random(5)
    for i in range(26):  # tongues of flame from the back and shoulders
        t = i / 25 * 2 - 1; h = rnd.uniform(.32, .62) * (1.25 - .55 * abs(t)); b = V(t * .30, -.150 - .035 * math.cos(t * 1.5) + rnd.uniform(-.02, .02), 1.44 - .20 * t * t - .18 * rnd.random())
        horn(m, [b, b + V(t * .10, -.16, h * .25), b + V(t * .22 + rnd.uniform(-.06, .06), -.20, h * .70), b + V(t * .16 + rnd.uniform(-.10, .10), -.10, h * 1.15)], rnd.uniform(.022, .042), "chest", "G#ffffff" if rnd.random() < .25 else "T", n=7, tip=.05)
    return m


def flameblade():
    m = Mesh(); blade(m, GRIP, FWD, V(0, 0, -1), "staff", 1.30, .052, .085, .010, .36, .085)
    b = GRIP + FWD * .36 * .40
    for i in range(15):  # fire along the back of the blade
        t = .06 + i / 15 * .88; c = b + FWD * (1.30 * t) + V(0, 0, 1) * (.085 * t * t * 1.30 + .040 * (1 - .22 * t)); h = (.085 + .05 * math.sin(i * 2.1)) * (1 - .45 * t)
        horn(m, [c - V(0, 0, .012), c + V(0, .03, h * .5), c + V(.006 * (-1) ** i, .02, h), c + V(0, -.05, h * 1.35)], .018, "staff", "T", n=7)
    for q in (1, -1):
        horn(m, [b, b + V(0, .03, q * .08), b + V(0, .00, q * .13), b + V(0, .07, q * .155)], .016, "staff", "P#ffffff", n=8)
    return m


def cleaver():
    """The colossus carries a slab that was once a mountain ledge."""
    m = Mesh(); d, up = FWD, V(0, 0, -1); g = GRIP; rnd = random.Random(2)
    m.loft([(g + d * t, .019, .017, "staff") for t in (-.34, -.2, 0, .14)], "L#241a14", n=12); m.ball(g - d * .36, (.032, .032, .032), "staff", "N#8a8078", n=10, m=8)
    m.loft([(g + d * .14, .05, .15, "staff"), (g + d * .17, .058, .19, "staff"), (g + d * .21, .045, .14, "staff")], "N#6e655e", n=12, hint=V(1, 0, 0))
    prev, N = None, 22
    for i in range(N + 1):
        t = i / N; c = g + d * (.20 + 1.45 * t); w = (.115 + .030 * t) * (1 if t < .82 else max(.06, 1 - (t - .82) / .18)) ; jag = rnd.uniform(-.016, .016)
        q = [m.vert(c + up * (w + jag), "staff"), m.vert(c + V(.026, 0, 0) + up * w * .30, "staff"), m.vert(c + V(.030, 0, 0) - up * w * .55, "staff"), m.vert(c - up * (w * .85 - jag), "staff"), m.vert(c - V(.030, 0, 0) - up * w * .55, "staff"), m.vert(c - V(.026, 0, 0) + up * w * .30, "staff")]
        if prev:
            for k in range(6):
                m.face((prev[k], q[k], q[(k + 1) % 6], prev[(k + 1) % 6]), "N#5b534d")
        prev = q
    m.face(prev, "N#5b534d")
    return m


# ---------- golden guardian ----------
def aureole():
    m = Mesh(); c = P(0, -1.30, .15)
    def ring(r, k, n=72, wave=0):
        ids = []
        for i in range(n):
            a = math.tau * i / n; ax = V(math.sin(a), 0, math.cos(a)); R = r * (1 + wave * math.cos(a * 12))
            ids.append([m.vert(c + ax * (R + k * math.cos(b)) + V(0, 1, 0) * k * math.sin(b), "head") for b in [math.tau * j / 8 for j in range(8)]])
        for i in range(n):
            for j in range(8):
                m.face((ids[i][j], ids[(i + 1) % n][j], ids[(i + 1) % n][(j + 1) % 8], ids[i][(j + 1) % 8]), "M#f0c668")
    ring(.255, .010); ring(.285, .0045); ring(.375, .008, 144, .045)
    for i in range(24):  # rays, long and short, each a flame
        a = math.tau * i / 24; ax = V(math.sin(a), 0, math.cos(a)); r1 = .60 if i % 2 == 0 else .48; sd = V(math.cos(a), 0, -math.sin(a))
        horn(m, [c + ax * .265, c + ax * .34 + sd * .030, c + ax * .44 - sd * .026, c + ax * r1], .017 if i % 2 == 0 else .012, "head", "M#ffe0a0", n=7)
        m.ball(c + ax * .33, (.011, .009, .011), "head", "G#fff0c8", n=8, m=6)
    for i in range(9):  # crown: lotus petals round the brow
        a = lerp(-1.75, 1.75, i / 8); b = P(math.sin(a) * 1.12, math.cos(a) * 1.14, .42); h = .115 - .020 * abs(a)
        m.loft([(b + V(math.sin(a), math.cos(a), 0) * (.012 + .030 * math.sin(t * 2.4)) + V(0, 0, h * t), .024 * math.sin(PI * (.18 + .82 * t)) ** .7 + .001, .005, "head") for t in [k / 8 for k in range(9)]], "M#f0c668", n=10, hint=V(math.cos(a), -math.sin(a), 0))
    m.loft([(P(0, 0, .30), HR[0] * 1.13, HR[1] * 1.13, "head"), (P(0, 0, .34), HR[0] * 1.19, HR[1] * 1.19, "head"), (P(0, 0, .44), HR[0] * 1.18, HR[1] * 1.18, "head"), (P(0, 0, .48), HR[0] * 1.10, HR[1] * 1.10, "head")], "M#d9a640", n=40, caps=(False, False))
    m.ball(P(0, 1.20, .52), (.013, .008, .016), "head", "G#bfe8ff", n=14, m=10); m.ball(P(0, 1.10, .13), (.0045, .003, .0045), "head", "G#fff0c8", n=10, m=8)
    for q in (1, -1):  # long tassels beside the face
        for j in range(9):
            m.ball(P(q * 1.10, .30, -.05 - j * .16), (.0065, .0065, .008), "head", "M#f0c668", n=8, m=6)
    return m


def ribbon():
    """The heavenly scarf: it floats in a great loop behind the shoulders and falls over both arms."""
    m = Mesh(); pts = []
    for i in range(61):
        t = i / 60 * 2 - 1; a = t * 2.35
        p = V(math.sin(a) * (.40 + .16 * abs(t)), -.16 - .12 * math.cos(a) + .30 * max(0, abs(t) - .72), 1.62 + .34 * math.cos(a) - .55 * max(0, abs(t) - .62) + .03 * math.sin(t * 17))
        pts.append((p, V(math.cos(a) * .3, .8, .5), .075 * (1 - .4 * abs(t) ** 6), "chest"))
    m.strip(pts, .075, "chest", "B", thick=.004)
    for q in (1, -1):
        m.strip([(V(q * (.52 + .05 * math.sin(t * 7)), .05 + .06 * math.sin(t * 5 + 1), 1.17 - .75 * t), V(q * .7, .7, 0), .070 * (1 - .5 * t)) for t in [i / 24 for i in range(25)]], .07, "chest", "B", thick=.004)
    return m


# ---------- golem of river stones ----------
def golem():
    m = Mesh(); rnd = random.Random(11); m.slot = "N"
    def rock(c, r, w, tone=1., seed=None):
        s = rnd.random() * 40 if seed is None else seed; k0 = len(m.f); g = Vector((s, s * 1.7, s * .6))
        def shape(x, y, z):
            d = Vector((x, y, z)); e = 1 + .26 * noise.noise(d * 1.15 + g) + .09 * noise.noise(d * 3.1 + g)
            for ax in ((.7, .4, .59), (-.5, .75, -.43), (.1, -.86, .5), (-.8, -.3, .52)):  # a few flat, worn faces
                t = d.dot(Vector(ax)); e = min(e, .84 / t) if t > .84 / max(e, .1) else e
            return x * e, y * e, z * e
        m.ball(c, r, w, "N:1", n=30, m=21, shape=shape); col = rnd.choice(((.300, .285, .262), (.232, .236, .238), (.352, .322, .284), (.205, .195, .188)))
        for i in range(k0, len(m.f)):
            m.c[i] = (tuple(x * tone for x in col), SLOTS["N"])
    rock(V(0, -.01, 1.33), (.270, .205, .185), "chest", 1.05, 3.3); rock(V(.095, .105, 1.27), (.120, .080, .095), "chest"); rock(V(-.095, .105, 1.29), (.118, .080, .090), "chest", .9); rock(V(0, .02, 1.10), (.205, .175, .145), "spine"); rock(V(.10, .05, 1.02), (.095, .10, .08), "spine", 1.1); rock(V(0, 0, .940), (.205, .165, .115), "hips"); rock(V(0, -.14, 1.45), (.200, .110, .115), "chest")
    rock(V(0, .085, 1.535), (.112, .115, .100), "head", 1.05, 8.1); rock(V(0, .150, 1.590), (.108, .062, .032), "head", .85); rock(V(0, .150, 1.462), (.082, .066, .036), "head", .9); rock(V(0, -.02, 1.47), (.13, .11, .07), {"head": .4, "chest": .6})
    for q in (1, -1):  # deep sockets with a light inside, a heavy stone brow above
        m.ball(V(q * .046, .190, 1.546), (.0245, .0110, .0185), "head", "W#070809", n=14, m=10); m.ball(V(q * .045, .199, 1.546), (.0150, .0075, .0110), "head", "G#a8f0ff", n=14, m=10)
    m.loft([(V(x, .206 - 2.4 * x * x, 1.478 + .008 * math.sin(x * 60)), .004, .0055 * (1 - abs(x) / .075) + .001, "head") for x in [lerp(-.066, .066, i / 12) for i in range(13)]], "W#070809", n=8, hint=V(0, 1, 0))
    for s, q in (("L", 1), ("R", -1)):
        a, d = ARMS[s]; f = V(0, 1, 0)
        rock(a + V(q * .040, 0, .030), (.140, .140, .130), {"arm" + s: .8, "chest": .2}); rock(a + d * .165, (.088, .088, .090), "arm" + s, .85); e = a + d * UP
        rock(e + d * .040, (.108, .110, .100), "fore" + s); rock(e + d * .180, (.128, .134, .118), "fore" + s, 1.05); h = e + d * (FORE + .045)
        rock(h, (.096, .104, .074), "hand" + s, .95)
        for j in (-1, 0, 1):
            b = h + d * .072 + f * j * .056; rock(b, (.042, .036, .040), "hand" + s); rock(b + d * .062 - V(q * .010, 0, .012), (.036, .032, .038), "fing" + s, 1.05)
        rock(h + f * .085 + d * .010, (.034, .036, .030), "hand" + s)
        H, K, A = BONES["thigh" + s][1], BONES["shin" + s][1], BONES["foot" + s][1]
        rock(H.lerp(K, .30), (.105, .108, .135), "thigh" + s); rock(H.lerp(K, .86), (.080, .084, .085), "thigh" + s, .9); rock(K.lerp(A, .45), (.095, .100, .130), "shin" + s, 1.05); rock(A + V(q * .01, .045, -.030), (.090, .140, .055), "foot" + s)
    from mathutils.bvhtree import BVHTree
    tree = BVHTree.FromPolygons([tuple(v) for v in m.v], [tuple(f) for f in m.f])
    def rune(at, r, w, turns=2.1, back=False):  # a glowing spiral cut into the stone, laid on its surface
        pts, d = [], -1 if back else 1
        for i in range(57):
            t = i / 56; a = t * turns * math.tau; p = at + V(math.cos(a) * r * (1 - t * .86), 0, math.sin(a) * r * (1 - t * .86)); hit = tree.ray_cast(p + V(0, d * .6, 0), V(0, -d, 0))
            if hit[0]:
                pts.append((hit[0] + V(0, d * .0012, 0), .0052 * (1 - .4 * t), .0052 * (1 - .4 * t), w))
        if len(pts) > 6:
            m.loft(pts, "G#a8f0ff", n=6)
    rune(V(0, 0, 1.33), .085, "chest"); rune(V(0, 0, 1.36), .110, "chest", back=True)
    for s_, q in (("L", 1), ("R", -1)):
        a, d = ARMS[s_]; rune(a + V(q * .045, 0, .035), .050, {"arm" + s_: .8, "chest": .2}, 1.7); rune(a + d * (UP + .180), .050, "fore" + s_, 1.7); rune(BONES["thigh" + s_][1].lerp(BONES["shin" + s_][1], .3), .042, "thigh" + s_, 1.5)
    for i in range(9):  # grass and a sapling on its shoulders
        b = V(rnd.uniform(-.20, .20), rnd.uniform(-.16, .02), 1.50 - .02 * i % .03)
        for j in range(4):
            m.spike(b, b + V(rnd.uniform(-.04, .04), rnd.uniform(-.04, .04), rnd.uniform(.05, .10)), .005, "chest", "C#5f8a35", bend=V(rnd.uniform(-.01, .01), 0, 0), n=4, segs=3)
    return m


# ---------- hourglass ----------
def hourglass():
    m = Mesh(); W = "head"; G, D = "M#c9973e", "D#3a2218"
    for q in (1, -1):
        for u, r, h, c in ((1.00, .60, .06, D), (1.06, .66, .05, G), (1.11, .56, .07, D), (1.18, .42, .03, G)):
            m.loft([(V(0, 0, q * u), r * .96, r * .96, W), (V(0, 0, q * (u + .008)), r, r, W), (V(0, 0, q * (u + h - .008)), r, r, W), (V(0, 0, q * (u + h)), r * .96, r * .96, W)], c, n=56)
        for i in range(12):
            a = math.tau * i / 12; m.ball(V(math.sin(a) * .665, math.cos(a) * .665, q * 1.085), (.022,) * 3, W, G, n=10, m=8)
        m.loft([(V(0, 0, q * u), r, r, W) for u, r in ((.955, .47), (.97, .50), (1.0, .50))], G, n=48)
    for i in range(4):  # turned pillars with a vine
        a = math.tau * (i + .5) / 4; c = V(math.sin(a) * .555, math.cos(a) * .555, 0)
        prof = [(-1.0, .040), (-.93, .050), (-.90, .030), (-.70, .034), (-.45, .046), (-.40, .030), (-.12, .028), (-.07, .052), (0, .060)]; prof += [(-u, r) for u, r in reversed(prof[:-1])]
        m.loft([(c + V(0, 0, u), r, r, W) for u, r in prof], [G if abs(prof[j][0]) > .88 or abs(prof[j][0]) < .1 else D for j in range(len(prof) - 1)], n=16)
        m.loft([(c + V(math.cos(t * 5 * PI + i) * .044, math.sin(t * 5 * PI + i) * .044, t * .88), .0075, .0075, W) for t in [k / 40 * 2 - 1 for k in range(41)]], G, n=6)
    m.loft([(V(0, 0, u), r, r, W) for u, r in ((-.030, .085), (-.022, .105), (.022, .105), (.030, .085))], G, n=32)
    return m


FIGURE = {"back_ribs": ribs, "gear_titan": lambda: helm("titan"), "back_titan": lambda: mantle("titan"), "hold_titan": flameblade, "gear_colossus": lambda: helm("colossus"), "hold_colossus": cleaver,
          "gear_aureole": aureole, "back_ribbon": ribbon, "outfit_golem_m": golem}

if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    out = os.path.abspath(args[0]); os.makedirs(os.path.join(out, "lite"), exist_ok=True); clear()
    for name in args[1:] or [*FIGURE, "relics"]:
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        for sub, lite in (("", 0.), ("lite", .4)):
            if name == "relics":
                b = [bake(hourglass(), "Hourglass", skinned=False, rays=14, reach=.5, lite=lite)]
            else:
                b = [bake(FIGURE[name](), name, rays=16, reach=.10, lite=lite)]
            size = write(os.path.join(out, sub, name + ".bin"), b, {})
            print("PART", name, sub or "full", len(b[0]["idx"]) // 3, "triangles", size // 1024, "KB", flush=True)
