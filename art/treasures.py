"""Things that techniques call: an oil-paper umbrella, thunder drums, a temple bell, a great bow, carp,
bamboo, and the jaws of something that lives in magma. None of them hangs on a skeleton.
blender -b --factory-startup -P art/treasures.py -- <out dir> [name ...]"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wardrobe import *
from mathutils import noise

W = "head"
GOLD, BRONZE, LACQ = "M#cf9a44", "M#7d6a3e", "X#7a1712"


def turn(a, r, u):
    return V(math.sin(a) * r, math.cos(a) * r, u)


def mixh(a, b, t):
    """Between two painted colours, kept in one slot."""
    p, q = paint(a), paint(b)
    return tuple(p[0][i] * (1 - t) + q[0][i] * t for i in range(3)) + (a[0],)


# ---------- umbrella: the tip looks up, the handle hangs down ----------
def umbrella():
    m = Mesh(); N, S = 24, 3; seg = N * S; prof = [(.045, .300), (.16, .278), (.32, .235), (.48, .180), (.64, .112), (.80, .030), (.92, -.045), (1.0, -.105)]
    rows = []
    for r, u in prof:
        row = []
        for i in range(seg):
            a = math.tau * i / seg; f = abs((i % S) / S - .5) * 2  # 1 on a rib, less between
            k = 1 - .045 * (1 - f) * r * r; row.append(m.vert(turn(a, r * k, u + .018 * (1 - f) * r), W))
        rows.append(row)
    RED, DEEP, CREAM, INK = "X#c2261a", "X#7d1210", "X#efe0bd", "X#17100f"
    for j in range(len(prof) - 1):
        for i in range(seg):
            c = (DEEP, RED, RED, CREAM, RED, DEEP, INK)[j]
            m.face((rows[j][i], rows[j][(i + 1) % seg], rows[j + 1][(i + 1) % seg], rows[j + 1][i]), c)
    for i in range(N):  # ribs above and below, struts to the slider
        a = math.tau * i / N
        m.loft([(turn(a, r, u + .006), .0052, .0045, W) for r, u in prof], "D#2a1710", n=6)
        m.loft([(turn(a, r, u - .012), .0060, .0060, W) for r, u in prof[:-1]], "D#8a6237", n=6)
        m.loft([(turn(a, .030, -.07), .0048, .0048, W), (turn(a, .50, .160), .0048, .0048, W)], "D#8a6237", n=5)
        p = turn(a, 1.0, -.110); m.ball(p, (.012, .012, .012), W, GOLD, n=8, m=6)
        m.loft([(p, .0032, .0032, W), (p - V(0, 0, .055), .0032, .0032, W)], "C#c22436", n=5); m.ball(p - V(0, 0, .070), (.010, .010, .020), W, "C#8c1322", n=8, m=6)
    m.loft([(V(0, 0, u), r, r, W) for u, r in ((.255, .060), (.300, .062), (.318, .040), (.340, .030), (.372, .034), (.398, .020), (.470, .004))], [INK, INK, GOLD, GOLD, GOLD, GOLD], n=24)
    m.loft([(V(0, 0, u), .0165, .0165, W) for u in (.29, -.60)], "D#3a2015", n=14)
    m.loft([(V(0, 0, u), r, r, W) for u, r in ((-.050, .030), (-.056, .036), (-.092, .036), (-.098, .030))], "D#2a1710", n=20)
    m.loft([(V(0, 0, u), r, r, W) for u, r in ((-.58, .0205), (-.60, .024), (-.80, .023), (-.97, .025), (-.985, .020))], "C#17100f", n=16)
    for i in range(14):
        u = -.62 - i * .025; m.loft([(turn(t * math.tau, .0245, u - .020 * t), .0042, .0042, W) for t in [k / 14 for k in range(15)]], "C#a3182a", n=5)
    m.ball(V(0, 0, -.99), (.026, .026, .012), W, GOLD, n=16, m=8)
    return m


# ---------- one of the eight drums: the skins look along +f and -f ----------
def drum():
    m = Mesh(); R, H = .44, .40; prof = [(-1, .90), (-.96, .955), (-.70, 1.03), (-.35, 1.085), (0, 1.10), (.35, 1.085), (.70, 1.03), (.96, .955), (1, .90)]; Y = V(0, 1, 0)
    m.loft([(Y * H * t, R * k, R * k, W) for t, k in prof], ["X#5a0f0c", LACQ, "X#8e1c14", "X#96201a", "X#96201a", "X#8e1c14", LACQ, "X#5a0f0c"], n=72, caps=(False, False), hint=V(1, 0, 0))
    for q in (1, -1):
        m.loft([(Y * q * (H + d), R * r, R * r, W) for r, d in ((.93, -.02), (.90, .012), (.60, .020), (.02, .024))], ["C#cdbf9c", "C#e8ddc2", "C#efe7d2"], n=72)
        for r, w in ((.66, .012), (.735, .006)):
            m.loft([(V(math.sin(a) * R * r, q * (H + .0205), math.cos(a) * R * r), w, .004, W) for a in [math.tau * i / 72 for i in range(73)]], "X#15100f", n=6, caps=(False, False), hint=V(0, 1, 0))
        # the mark: a forked bolt inside a ring
        z = [(-.10, .50), (.16, .16), (.02, .10), (.17, -.12), (.03, -.18), (.10, -.52), (-.17, -.06), (-.03, .0), (-.18, .20), (-.05, .26)]
        ids = [m.vert(V(x * R * 1.05, q * (H + .030), y * R * 1.05), W) for x, y in z]; c = m.vert(V(0, q * (H + .030), .02 * R), W)
        for i in range(len(ids)):
            m.face((ids[i], ids[(i + 1) % len(ids)], c), "X#1a1312")
        for i in range(36):  # studs that hold the skin
            a = math.tau * i / 36; m.ball(V(math.sin(a) * R * .985, q * H * .90, math.cos(a) * R * .985), (.017, .017, .017), W, GOLD, n=10, m=7)
        m.loft([(V(math.sin(a) * R * 1.005, q * H * .80, math.cos(a) * R * 1.005), .009, .009, W) for a in [math.tau * i / 72 for i in range(73)]], GOLD, n=6, caps=(False, False))
    for i in range(4):  # rings on lion plates
        a = math.tau * (i + .5) / 4; p = V(math.sin(a), 0, math.cos(a)); t = V(math.cos(a), 0, -math.sin(a)); m.ball(p * R * 1.10, (.060, .060, .060), W, GOLD, n=16, m=10); m.ball(p * R * 1.19, (.026, .026, .026), W, "M#e8c069", n=12, m=8)
        m.loft([(p * R * 1.20 + t * .062 * math.sin(b) - V(0, 0, 0) + p * .062 * (1 - math.cos(b)), .0095, .0095, W) for b in [math.tau * k / 24 for k in range(25)]], "M#a87a34", n=8, caps=(False, False))
    for i in range(10):  # flames of gold around it
        a = math.tau * i / 10; p = V(math.sin(a), 0, math.cos(a)); t = V(math.cos(a), 0, -math.sin(a))
        m.loft([(p * (R * 1.10 + .24 * s) + t * .060 * math.sin(s * 3.4), .034 * (1 - s) ** .7 + .001, .016 * (1 - s) ** .7 + .001, W) for s in [k / 10 for k in range(11)]], GOLD, n=7, hint=t)
    return m


# ---------- temple bell: the mouth is at u = 0 ----------
def bell():
    m = Mesh(); C1, C2, C3 = "M#6f6a48", "M#4f6a58", "M#8a7440"
    out = [(0, .665), (.02, .690), (.07, .700), (.12, .690), (.135, .668), (.30, .650), (.55, .628), (.80, .606), (.815, .620), (.850, .620), (.865, .600), (1.10, .570), (1.28, .530), (1.40, .455), (1.475, .330), (1.50, .19), (1.505, .02)]
    cols = [C3, C3, C3, C3, C1, C1, C2, C1, C3, C3, C1, C1, C2, C1, C1, C2]
    m.loft([(V(0, 0, u), r, r, W) for u, r in out], cols, n=96, caps=(False, True))
    m.loft([(V(0, 0, u), r, r, W) for u, r in ((0, .665), (.0, .600), (.10, .585), (.80, .530), (1.25, .440), (1.38, .20), (1.39, .01))], [C3, "M#2c2a20", "M#25241c", "M#1d1c16", "M#15140f", "M#0f0e0b"], n=72, caps=(False, True))
    for i in range(4):  # raised bands, and between them the bosses
        a = math.tau * i / 4
        for d in (-.055, .055):
            m.loft([(turn(a + d, r + .006, u), .010, .010, W) for u, r in ((.14, .667), (.30, .650), (.55, .628), (.80, .606), (.87, .600), (1.10, .570), (1.27, .532))], C3, n=6)
        for x in range(4):
            for y in range(4):
                b = a + math.tau / 8 + (x - 1.5) * .20; u = .925 + y * .092; r = .592 - .16 * max(0, u - .93); m.ball(turn(b, r + .010, u), (.024, .024, .024), W, C3, n=12, m=8)
        b = a + math.tau / 8; c = turn(b, .650, .47)  # a lotus where it is struck
        for k in range(12):
            q = math.tau * k / 12; s = V(math.cos(b), -math.sin(b), 0); e = s * math.cos(q) + V(0, 0, 1) * math.sin(q); m.loft([(c + e * (.045 + .085 * t) + turn(b, .012 * math.sin(t * PI), 0), .022 * math.sin(PI * (.18 + .82 * t)) + .002, .008, W) for t in [j / 8 for j in range(9)]], "M#a88b46", n=7, hint=s)
        m.ball(c, (.050, .050, .050), W, "M#a88b46", n=18, m=12)
    for i in range(40):  # characters nobody can read any more
        a = math.tau * i / 40
        if min(abs((a - math.tau * j / 4 + PI) % math.tau - PI) for j in range(5)) < .10:
            continue
        for y in range(3):
            u = .22 + y * .055 if abs(math.sin(a * 2)) < .9 else .19 + y * .03; r = .660 - .10 * (u - .14); m.loft([(turn(a - .018, r + .004, u), .005, .004, W), (turn(a + .018, r + .004, u + .012 * ((i * 7 + y * 3) % 3 - 1)), .005, .004, W)], C3, n=5)
    for q in (1, -1):  # two dragon necks carry it
        path = [V(0, q * (.17 - .12 * math.sin(t * PI * .5) + .05 * math.sin(t * PI)), 1.47 + .30 * math.sin(t * PI * .5)) for t in [k / 14 for k in range(15)]]
        m.loft([(p, .052 - .012 * k / 14, .046 - .010 * k / 14, W) for k, p in enumerate(path)], "M#7f7340", n=14); m.ball(V(0, q * .175, 1.51), (.062, .075, .055), W, "M#8a7440", n=16, m=10); m.ball(V(0, q * .235, 1.495), (.040, .050, .032), W, "M#8a7440", n=14, m=8)
        for s in (1, -1):
            m.ball(V(s * .045, q * .200, 1.545), (.014, .014, .014), W, "E#ffd98a", n=10, m=7); m.spike(V(s * .035, q * .150, 1.545), V(s * .085, q * .06, 1.640), .013, W, "M#a88b46", bend=V(s * .02, 0, .02))
    m.loft([(V(0, .10 * math.sin(a), 1.80 + .10 * math.cos(a)), .028, .028, W) for a in [math.tau * k / 28 for k in range(29)]], "M#5c4c22", n=10, caps=(False, False), hint=V(1, 0, 0))
    return m


# ---------- great bow: it stands along u and shoots along +f; the string is left to the game (ends at u = +-1.16, f = -.30) ----------
def bow():
    m = Mesh(); N = 30
    for q in (1, -1):
        def at(t):  # the limb leaves the grip forward and comes back, then curls away at the tip
            return V(0, .10 * math.sin(t * PI * .9) - .46 * t * t + .06 * t + .16 * max(0, t - .86) ** 1 * 7 * (t - .80), q * (.10 + 1.10 * t))
        rows = [(at(k / N), lerp(.026, .011, k / N), lerp(.044, .016, k / N) * (1 + .25 * math.sin(k / N * PI)), W) for k in range(N + 1)]
        m.loft(rows, ["M#f1dc9c" if (k // 3) % 5 == 0 else "M#e2b757" for k in range(N)], n=16, hint=V(1, 0, 0))
        for k in range(5):  # feathers of light along the back of each limb
            t = .12 + k * .155; p = at(t); L = .30 - .030 * k
            for s in (1, -1):
                tip = p + V(s * .045, .10 + .02 * k, q * L); m.spike(p + V(s * .010, .02, 0), tip, .030 - .003 * k, W, "M#f4e4b4" if k % 2 else "M#d9a441", bend=V(s * .03, .055, 0), thick=.35, n=8, segs=8)
        for a, b in ((.20, .30), (.52, .60)):
            m.loft([(at(lerp(a, b, j / 6)), .032 - .012 * a, .052 - .022 * a, W) for j in range(7)], "X#8e1c14", n=14)
        m.ball(at(.88), (.024, .030, .024), W, "E#fff0c0", n=14, m=10)
    m.loft([(V(0, .008 * math.cos(t * 7), -.13 + .26 * t), .024 + .006 * math.sin(t * PI), .034 + .006 * math.sin(t * PI), W) for t in [k / 12 for k in range(13)]], "C#5a1a14", n=16)
    for i in range(9):
        u = -.11 + i * .0275; m.loft([(V(math.cos(a) * .032, math.sin(a) * .042, u + .012 * math.sin(a * 2)), .0042, .0042, W) for a in [math.tau * k / 18 for k in range(19)]], "C#e8c98a", n=5, caps=(False, False))
    c = V(0, .075, 0)  # a small sun over the hand
    m.ball(c, (.050, .024, .050), W, "E#fff3cf", n=22, m=12)
    for i in range(16):
        a = math.tau * i / 16; d = V(math.sin(a), 0, math.cos(a)); m.spike(c + d * .052, c + d * (.150 if i % 2 else .108), .013, W, "M#f1dc9c", thick=.5, n=7, segs=4, hint=V(math.cos(a), 0, -math.sin(a)))
    return m


def arrow():
    m = Mesh()
    m.loft([(V(0, f, 0), .0105, .0105, W) for f in (-.62, .62)], "M#e2b757", n=10)
    m.loft([(V(0, f, 0), a, b, W) for f, a, b in ((.58, .012, .012), (.63, .050, .012), (.70, .040, .010), (.98, .002, .002))], "E#fff3cf", n=12)
    for i in range(3):
        a = math.tau * i / 3; d = V(math.sin(a), 0, math.cos(a))
        for q in range(7):
            f = -.60 + q * .035; m.loft([(V(0, f, 0), .008, .003, W), (V(0, f - .040, 0) + d * (.055 + .012 * math.sin(q / 6 * PI)), .010, .002, W), (V(0, f - .085, 0) + d * (.075 + .016 * math.sin(q / 6 * PI)), .002, .001, W)], "M#f4e4b4" if q % 2 else "M#d9a441", n=6, hint=V(0, 1, 0))
    return m


# ---------- carp: swims along +f, a metre long ----------
def koi(kind=0):
    m = Mesh(); N, K = 72, 40
    PALE, RED, INK = ("X#f4efe6", "X#d5401c", "X#17130f") if kind == 0 else ("X#d9a02c", "X#f0c75a", "X#1a1410")
    prof = [(-.50, .018, .040), (-.42, .026, .058), (-.30, .046, .078), (-.12, .082, .112), (.06, .104, .130), (.20, .104, .126), (.32, .092, .106), (.41, .070, .076), (.47, .044, .046), (.495, .020, .020)]
    def body(t):
        x = t * (len(prof) - 1); i = min(int(x), len(prof) - 2); e = smooth(x - i) * .35 + (x - i) * .65; return [lerp(a, b, e) for a, b in zip(prof[i], prof[i + 1])]
    rows, base = [], paint("X#ffffff")[0]
    cols = [paint(x)[0] for x in (PALE, RED, INK)]
    for i in range(N + 1):
        f, a, b = body(i / N); row = []
        for k in range(K):
            up_, side = math.sin(math.tau * k / K), math.cos(math.tau * k / K); q = m.vert(V(side * a, f, up_ * b * (1 if k < K / 2 else .92)), W); row.append(q)
            n = noise.noise(Vector((side * 1.1, f * 4.6 + 3 + kind * 9, up_ * .9))); red = smooth((n + .34 * up_ - .06) / .10); ink = smooth((noise.noise(Vector((side * 1.7 + 7, f * 7, 4 + kind))) + .16 * up_ - .34) / .07) * (f < .36)
            e = [lerp(lerp(cols[0][z], cols[1][z], red), cols[2][z], ink) for z in range(3)]
            if -.42 < f < .28 and up_ > -.7:  # every second scale catches the light
                e = [z * (1.10 if (i + k) % 2 else .86) for z in e]
            m.tint[q] = tuple(e)
        rows.append(row)
    for i in range(N):
        for k in range(K):
            m.face((rows[i][k], rows[i][(k + 1) % K], rows[i + 1][(k + 1) % K], rows[i + 1][k]), "X#ffffff")
    for k in range(K):
        m.face((rows[-1][k], rows[-1][(k + 1) % K], m.vert(V(0, .502, -.004), W)), PALE)
    for q in (1, -1):
        m.ball(V(q * .070, .388, .034), (.015, .022, .022), W, "X#e6c56a", n=18, m=10); m.ball(V(q * .0775, .389, .034), (.0105, .0145, .0145), W, "X#070605", n=14, m=10)
        m.spike(V(q * .032, .470, -.022), V(q * .085, .500, -.085), .0055, W, PALE, bend=V(q * .02, .02, 0)); m.loft([(V(q * a, f, u), .004, .007, W) for a, f, u in ((.080, .300, .085), (.101, .285, .03), (.100, .290, -.04), (.075, .310, -.085))], "X#a33416" if kind == 0 else "X#a87416", n=6)
    def fin(root, tip, spread, n, c0, c1, wave=.014):  # a fan of rays with skin between them
        a0, a1 = root; ids = []
        for i in range(n + 1):
            t = i / n; p = a0.lerp(a1, t); d = tip.lerp(spread, t); L = 1 - .16 * abs(math.sin(t * PI * 2.0)); row = []
            for j in range(6):
                s = j / 5; row.append(m.vert(p + d * s * L + V(wave * math.sin(t * 9) * s, 0, wave * .6 * math.cos(t * 11) * s), W))
            ids.append(row)
        for i in range(n):
            for j in range(5):
                m.face((ids[i][j], ids[i + 1][j], ids[i + 1][j + 1], ids[i][j + 1]), mixh(c0, c1, (j + .5) / 5 if i % 2 else (j + .5) / 6))
    FIN = ("X#f0e2d2", "X#ffffff") if kind == 0 else ("X#e0a836", "X#fff0c0"); TAIL = ("X#d5401c", "X#fbe9dc") if kind == 0 else ("X#d9a02c", "X#fff0c0")
    fin((V(0, .16, .122), V(0, -.24, .086)), V(0, -.06, .150), V(0, -.13, .060), 14, *FIN)  # back
    fin((V(0, -.455, .046), V(0, -.485, .0)), V(0, -.22, .215), V(0, -.13, .010), 9, *TAIL); fin((V(0, -.485, .0), V(0, -.455, -.046)), V(0, -.13, -.010), V(0, -.24, -.185), 9, *TAIL)
    fin((V(0, -.22, -.078), V(0, -.32, -.058)), V(0, -.10, -.115), V(0, -.11, -.045), 7, *FIN)
    for q in (1, -1):
        fin((V(q * .082, .255, -.050), V(q * .080, .205, -.066)), V(q * .215, .015, -.050), V(q * .120, -.150, -.085), 9, *FIN); fin((V(q * .055, .00, -.108), V(q * .048, -.05, -.106)), V(q * .115, -.045, -.060), V(q * .055, -.115, -.050), 7, *FIN)
    return m


# ---------- bamboo: three metres, cut to a spear at the top ----------
def bamboo(seed=0):
    m = Mesh(); rnd = random.Random(seed + 4); L, y = 3.0, 0.; rows, cols = [], []; joints = []
    while y < L:
        s = .20 + .10 * min(1, y / 1.2) + rnd.uniform(-.02, .02); joints.append(y); r = lerp(.052, .034, y / L); g = lerp(0, 1, y / L); A, B = mixh("X#5c7f2c", "X#86a53a", g), mixh("X#3f5f22", "X#6d9030", g)
        for t, k in ((.0, 1.0), (.035, 1.13), (.06, 1.02), (.12, .97), (.5, .95), (.9, .97)):
            rows.append((V(.03 * math.sin(y * .9 + seed), .02 * math.sin(y * 1.3 + seed * 2), y + s * t), r * k, r * k, W)); cols.append("X#c9c58a" if t == 0 else B if t < .1 else A)
        y += s
    m.loft(rows, cols[:-1], n=20, caps=(True, False)); e = rows[-1][0]
    ids = [m.vert(e + turn(math.tau * k / 20, .033, .04 + .16 * (1 + math.cos(math.tau * k / 20))), W) for k in range(20)]; low = [m.vert(e + turn(math.tau * k / 20, .033, 0), W) for k in range(20)]; mid_ = m.vert(e + V(0, 0, .17), W)
    for k in range(20):
        m.face((low[k], low[(k + 1) % 20], ids[(k + 1) % 20], ids[k]), "X#86a53a"); m.face((ids[k], ids[(k + 1) % 20], mid_), "X#e9e6b8")
    for j in joints[4:]:  # a twig at every joint, on changing sides, with long leaves
        a0 = rnd.uniform(0, math.tau)
        for q in range(2):
            a = a0 + q * 2.6 + rnd.uniform(-.4, .4); d = turn(a, 1, 0); b = V(0, 0, j + .01) + d * .03; T = rnd.uniform(.22, .40); at = lambda t: b + d * T * t + V(0, 0, T * (.75 * t - .25 * t * t)); m.loft([(at(t), .0065 * (1 - .6 * t), .0065 * (1 - .6 * t), W) for t in (0, .35, .7, 1)], "X#6d9030", n=5)
            for k in range(5):
                p = at(.35 + .16 * k); c = a + rnd.uniform(-1.1, 1.1); l = rnd.uniform(.17, .28); g = turn(c, 1, 0); s = V(g.y, -g.x, 0) if abs(g.x) + abs(g.y) > 0 else V(1, 0, 0); col = rnd.choice(("F#5f8a2e", "F#77a03a", "F#4b7527", "F#93b54a")); rowsL = []
                for i in range(7):
                    t = i / 6; w = .021 * math.sin(PI * min(1, .12 + .88 * t)) ** .8 * (1 - .25 * t); o = p + g * l * t + V(0, 0, .05 * math.sin(t * 2) - l * .55 * t * t); rowsL.append([m.vert(o + s * w, W), m.vert(o - V(0, 0, .006), W), m.vert(o - s * w, W)])
                for i in range(6):
                    for z in range(2):
                        m.face((rowsL[i][z], rowsL[i][z + 1], rowsL[i + 1][z + 1], rowsL[i + 1][z]), col)
    return m


# ---------- jaws of cooled lava. Each half lies on its back with the teeth up and the hinge at the origin; the game stands them up ----------
def jaw(seed=3., eyes=False):
    m = Mesh(); NA, NR, rnd = 96, 26, random.Random(int(seed)); L, WID, DEEP = 1.22, .86, .60
    def rim(a):  # an egg that narrows toward the lip
        return Vector((math.sin(a) * WID * (1 - .16 * math.cos(a)), -(L + math.cos(a) * L), 0))
    mid_ = Vector((0, -L, 0))
    def shell(inner):
        rows = []
        for j in range(NR + 1):
            r = 1 - j / NR; row = []
            for i in range(NA):
                a = math.tau * i / NA; p = mid_.lerp(rim(a), r * (.86 if inner else 1)); h = -DEEP * (1 - r ** 2.4) ** .62 * (.72 if inner else 1) + (0 if inner else 0)
                q = Vector((p.x * 1.9 + seed, p.y * 1.9, h * 2.2)); k = .13 * noise.noise(q) + .07 * (1 - 2 * abs(noise.noise(q * 2.3))) + .03 * noise.noise(q * 6)
                if not inner:
                    k += .16 * smooth(1 - abs(p.x) / .16) * abs(math.sin(-p.y * 7.5)) * smooth(-h / .3)  # knuckles down the middle
                    if eyes:
                        k += .15 * smooth(1 - (Vector((abs(p.x) - .47, -p.y - 1.02))).length / .26)  # brows
                n = Vector((p.x * .9, 0, h - .35)).normalized(); v = Vector((p.x, p.y, h)) + n * k * (.4 if inner else 1.) * smooth(j / 2.); row.append(m.vert(v + Vector((0, 0, .05 * noise.noise(Vector((a * 3, seed, 0))))), W))
            rows.append(row)
        for j in range(NR):
            for i in range(NA):
                m.face((rows[j][i], rows[j][(i + 1) % NA], rows[j + 1][(i + 1) % NA], rows[j + 1][i]), "X#5a0f08" if inner else "N#2a2321")
        return rows[0]
    o, n = shell(False), shell(True)
    for i in range(NA):
        m.face((o[i], o[(i + 1) % NA], n[(i + 1) % NA], n[i]), "N#2a2321")
    for ring_, (cnt, r0, T) in enumerate(((17, .93, .56), (13, .76, .30))):
        for i in range(cnt):
            a = lerp(-2.35, 2.35, i / (cnt - 1)) + rnd.uniform(-.05, .05); b = mid_.lerp(rim(a), r0); front = .5 + .5 * math.cos(a); big = 1.45 if ring_ == 0 and i in (cnt // 2 - 3, cnt // 2 + 3) else 1.
            l = T * (.55 + .55 * front) * rnd.uniform(.85, 1.15) * big; w_ = (.092 if ring_ == 0 else .058) * (.7 + .4 * front) * big ** .5; p0 = b - Vector((0, 0, .10)); tip = mid_.lerp(b, .84) + Vector((0, 0, l)); p1 = b + Vector((b.x * .10, (b.y - mid_.y) * .08, l * .45)); out = []
            for k in range(13):
                t = k / 12; out.append((p0 * (1 - t) ** 2 + p1 * 2 * t * (1 - t) + tip * t * t, w_ * (1 - t) ** .70 + .002, w_ * .84 * (1 - t) ** .70 + .002, W))
            m.loft(out, "D#d8c8b2", n=12)
    if eyes:
        for q in (1, -1):
            m.ball(V(q * .56, 1.05, -.50), (.090, .130, .085), W, "E#ffd060", n=18, m=12)
    for i in range(7):  # broken rock standing up along its back
        f = .5 + i * .27; h = .26 + .10 * math.sin(i * 2.2); p = V(rnd.uniform(-.06, .06), f, -DEEP * .86); m.spike(p, p + V(rnd.uniform(-.10, .10), -.16, -h - .16), .13, W, "N#2a2321", bend=V(0, .07, 0), thick=.7, n=7, segs=4)
    return m


THINGS = {"Umbrella": umbrella, "Drum": drum, "Bell": bell, "Bow": bow, "Arrow": arrow, "KoiRed": koi, "KoiGold": lambda: koi(1), "BambooA": bamboo, "BambooB": lambda: bamboo(5), "JawTop": lambda: jaw(3., True), "JawLow": lambda: jaw(9.)}
SETS = {"paper": ["Umbrella"], "sky": ["Drum"], "temple": ["Bell"], "dawnbow": ["Bow", "Arrow"], "carp": ["KoiRed", "KoiGold"], "grove": ["BambooA", "BambooB"], "maw": ["JawTop", "JawLow"]}

if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    out = os.path.abspath(args[0]); os.makedirs(os.path.join(out, "lite"), exist_ok=True); clear()
    for name in args[1:] or SETS:
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        for sub, lite in (("", 0.), ("lite", .4)):
            b = [bake(THINGS[n](), n, skinned=False, rays=14, reach=.45, lite=lite) for n in SETS[name]]
            size = write(os.path.join(out, sub, name + ".bin"), b, {})
            print("PART", name, sub or "full", sum(len(x["idx"]) // 3 for x in b), "triangles", size // 1024, "KB", flush=True)
