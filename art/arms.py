"""The weapons. "hold_*" sits in the hand along the grip bone, "worn_*" is how it is carried."""
from trim import *

GRIP = BONES["staff"][1]
FWD, UPV = V(0, 1, 0), V(0, 0, 1)
RAY, INK = "W#ded3b8", "C#17151a"


def axes(d, up):
    d = Vector(d).normalized(); up = Vector(up); up = (up - d * up.dot(d)).normalized(); return d, up, d.cross(up).normalized()


def handle(m, g, d, up, w, L, rx=.0150, ry=.0112, cord=INK, fit=GOLD, turns=None, cap=True, ornament=True):
    """Ray skin under crossed silk cords, with an ornament on each side and a metal cap."""
    d, up, s = axes(d, up); a, b = -L * .60, L * .38; w1 = lambda t: 1 - .10 * math.sin(PI * t)
    at = lambda t, q, k=0: g + d * lerp(a, b, t) + up * math.cos(q) * (rx * w1(t) + k) + s * math.sin(q) * (ry * w1(t) + k)
    m.loft([(g + d * lerp(a, b, i / 8), rx * w1(i / 8), ry * w1(i / 8), w) for i in range(9)], RAY, n=18, hint=up)
    n = turns or max(3, round(L / .030)); C = 14
    for sg in (1, -1):
        for ph in (0, PI):
            tube(m, [(at(i / (n * C), ph + sg * math.tau * .5 * i / C, .0012 + .0010 * (1 if (i // (C // 2)) % 2 == (sg > 0) else 0)), w) for i in range(n * C + 1)], .0031, cord, n=6, flat=.62)
    if ornament:
        for q in (1, -1):
            p = g + d * lerp(a, b, .45 if q > 0 else .62) + s * q * (ry + .0015); m.ball(p, (.0045, .0045, .0045), w, fit, n=10, m=7)
            for k in (-1, 1):
                m.ball(p + d * k * .008, (.0036, .0036, .0036), w, fit, n=10, m=7)
    if cap:
        e = g + d * a; m.loft([(e - d * .012, rx * .55, ry * .55, w), (e - d * .011, rx * .92, ry * .92, w), (e - d * .004, rx * 1.12, ry * 1.12, w), (e + d * .004, rx * 1.10, ry * 1.10, w), (e + d * .005, rx, ry, w)], fit, n=18, hint=up)
    e = g + d * b; m.loft([(e - d * .012, rx * 1.0, ry * 1.0, w), (e - d * .011, rx * 1.10, ry * 1.12, w), (e, rx * 1.12, ry * 1.14, w)], fit, n=18, hint=up)
    return g + d * b, g + d * a


def guard_plate(m, c, d, up, w, r=.038, lobes=4, col="M#3b3732", rim=GOLD):
    """An openwork sword guard: a lobed ring, a hub, and four curved bridges between them."""
    d, up, s = axes(d, up); R = lambda q: r * (1 + .055 * math.cos(q * lobes)); P = lambda q, k, h=0: c + (up * math.cos(q) + s * math.sin(q) * .94) * k + d * h
    n = 48; prof = [(1.0, -.0028), (1.03, 0), (1.0, .0028), (.80, .0024), (.77, 0), (.80, -.0024)]; ids = [[m.vert(P(math.tau * i / n, R(math.tau * i / n) * k, h), w) for k, h in prof] for i in range(n)]
    for i in range(n):
        for j in range(6):
            a, b = ids[i], ids[(i + 1) % n]; m.face((a[j], b[j], b[(j + 1) % 6], a[(j + 1) % 6])[::-1], rim if j in (0, 1) else col)
    m.loft([(c - d * .0036, r * .46, r * .40, w), (c - d * .0030, r * .50, r * .44, w), (c + d * .0030, r * .50, r * .44, w), (c + d * .0036, r * .46, r * .40, w)], col, n=26, hint=up)
    for i in range(4):
        q0 = math.tau * i / 4; tube(m, [(P(q0 + .42 * t, lerp(r * .44, r * .86, t)), w) for t in [j / 9 for j in range(10)]], .0030, rim, n=7, flat=.8)
    m.loft([(c + d * .0036, r * .44, r * .36, w), (c + d * .0056, r * .43, r * .35, w)], rim, n=22, hint=up); m.loft([(c - d * .0056, r * .43, r * .35, w), (c - d * .0036, r * .44, r * .36, w)], rim, n=22, hint=up)


def steel(m, c, d, up, w, length, width, curve=.05, thick=.0040, N=64, wave=9, seed=0, tip=.09, taper=.24, body="M#99a2ad", flat="M#7d8590", back="M#565d66", hamon="M#eef4fa", groove=None, collar=True):
    """A ground blade: cutting edge, wavy temper line, ridge, groove and back. up points where it cuts."""
    d, up, s = axes(d, up)
    if collar:
        m.loft([(c - d * .002, width * 1.02, thick * 1.7, w), (c + d * .024, width * 1.0, thick * 1.5, w), (c + d * .0255, width * .90, thick * 1.1, w)], GOLD, n=16, hint=up)
    rows = []; tp = tip / length
    for i in range(N + 1):
        t = i / N; o = c + d * (length * t) - up * curve * t * t * length; wd = width * (1 - taper * t); th = thick * (1 - .45 * t); k = min(1, max(0, (1 - t) / tp)); e = 1 if k >= 1 else k ** .62  # the point sweeps up to the back
        E, B = lerp(-1, 1, e) * wd, -wd; hm = .30 + .11 * math.sin(t * wave * math.tau + seed) + .06 * math.sin(t * wave * 2.7 * math.tau + seed * 2); H = lerp(E, B, min(.86, hm * (1 if e >= 1 else lerp(.75, 1, e)))); G = lerp(E, B, .70); g2 = lerp(E, B, .84); th2 = th * (.25 + .75 * min(1, (E - B) / wd * .5)); dip = (.42 if groove and t < .80 else 1)
        pts = [(E, 0), (H, .58), (G, 1.0), (lerp(G, g2, .15), dip), (lerp(G, g2, .85), dip), (g2, 1.0), (B, .72), (B, -.72), (g2, -1.0), (lerp(G, g2, .85), -dip), (lerp(G, g2, .15), -dip), (G, -1.0), (H, -.58)]
        rows.append([m.vert(o + up * a + s * b * th2, w) for a, b in pts])
    cols = [hamon, body, flat, groove or flat, flat, flat, back, flat, flat, groove or flat, flat, body, hamon]
    for i in range(N):
        for k in range(13):
            m.face((rows[i][k], rows[i][(k + 1) % 13], rows[i + 1][(k + 1) % 13], rows[i + 1][k])[::-1], cols[k])
    return rows


def sheath(m, a, d, up, w, length, r=.021, col="P#141218", cord="T", curve=.05, fit=GOLD, bands=True):
    """Lacquered, with metal mouth and foot, a knob for the cord and the cord tied around it."""
    d, up, s = axes(d, up); N = 18; at = lambda t: a + d * length * t - up * curve * t * t * length; rr = lambda t: r * (1 - .20 * t); f = .64
    m.loft([(at(i / N), rr(i / N), rr(i / N) * f, w) for i in range(N + 1)], col, n=20, hint=up)
    for t0, t1, k in ((-.004, .030, 1.12), (.93, 1.012, 1.13), (.985, 1.018, 1.04)):
        m.loft([(at(t0), rr(t0) * k * .95, rr(t0) * k * f * .95, w), (at(t0 + .004), rr(t0) * k, rr(t0) * k * f, w), (at(t1 - .004), rr(t1) * k, rr(t1) * k * f, w), (at(t1), rr(t1) * k * .92, rr(t1) * k * f * .92, w)], fit, n=20, hint=up)
    if bands:
        for t in (.46, .50, .54, .72, .76):
            m.loft([(at(t), rr(t) * 1.03, rr(t) * f * 1.05, w), (at(t + .012), rr(t) * 1.03, rr(t) * f * 1.05, w)], fit, n=20, hint=up, caps=(False, False))
    side = s if s.z >= 0 and abs(s.x) < .3 else (s if s.x * (a.x or 1) > 0 else -s)
    for t in [.10 + .010 * i for i in range(7)]:
        tube(m, [(at(t) + up * math.cos(q) * rr(t) * 1.06 + s * math.sin(q) * rr(t) * f * 1.12, w) for q in [math.tau * k / 14 for k in range(14)]], .0042, cord, n=6, closed=True)
    p = at(.13) + side * r * f * 1.35; m.ball(p, (.0085, .0085, .0085), w, fit, n=12, m=8)
    cord_end(m, p + side * .004, w, cord, L=.105, r=.0040, s=.95, swing=(.012, -.010)); cord_end(m, p - d * .012 + side * .004, w, cord, L=.075, r=.0040, s=.95, swing=(-.012, -.006))
    return at


def ring(m, c, ax1, ax2, r, th, w, col, n=22, k=8):
    tube(m, [(c + ax1 * math.cos(q) * r + ax2 * math.sin(q) * r, w) for q in [math.tau * i / n for i in range(n)]], th, col, n=k, closed=True)


LOOSE, LOOSE2 = "tailA1", "tailA2"  # what dangles from a held weapon; the game gives each of the two a joint that swings


def katana(h, b):
    c, e = handle(h, GRIP, FWD, V(0, 0, -1), "staff", .25, cord="B:.6"); guard_plate(h, c + FWD * .006, FWD, V(0, 0, -1), "staff", .040)
    steel(h, c + FWD * .012, FWD, V(0, 0, -1), "staff", .70, .0165, .050, groove="M#4d545d")
    cord_end(h, e + V(0, -.006, -.004), LOOSE, "T", L=.045, r=.0032, s=.95)
    a, d = V(.165, .085, 1.055), V(.10, -1, -.32); sheath(b, a, d, UPV, "hips", .68); g = a - Vector(d).normalized() * .108; c, e = handle(b, g, d, UPV, "hips", .25, cord="B:.6"); guard_plate(b, c + Vector(d).normalized() * .006, d, UPV, "hips", .040)


def odachi(h, b):
    up = V(0, 0, -1); c, e = handle(h, GRIP, FWD, up, "staff", .36, .0168, .0128, cord="B:.55", turns=11); guard_plate(h, c + FWD * .007, FWD, up, "staff", .052, lobes=6)
    steel(h, c + FWD * .013, FWD, up, "staff", 1.06, .0245, .060, .0052, N=84, wave=12, seed=1.3, tip=.14, taper=.18, groove="M#3d444c")
    for i in range(9):  # cloth wound around the lower blade, one end loose
        t = .040 + i * .0125; o = c + FWD * (.013 + t); tilt = .004 * (1 if i % 2 else -1)
        h.loft([(o + up * 0 + FWD * tilt, .0275, .0085, "staff"), (o + FWD * (.007 + tilt), .0290, .0098, "staff"), (o + FWD * (.0145 + tilt), .0275, .0085, "staff")], "C#8c1f1c" if i % 3 else "C#a32a22", n=18, hint=up)
    for q in (0, 1):
        pts = [(c + FWD * (.05 + .02 * q) + up * (.028 + .038 * i) + V(.010 * math.sin(i * 1.1 + q), 0, 0) - FWD * .018 * i, V(1, 0, 0), .024 - .0012 * i, LOOSE2) for i in range(6)]; h.strip(pts, .024, LOOSE2, "C#8c1f1c", thick=.0016)
    ring(h, e - FWD * .020, FWD, V(0, 0, 1), .012, .0032, "staff", GOLD); chain(h, [(e - FWD * .030 + V(0, .002 * i, -.016 * i), LOOSE) for i in range(6)], .0052, STEEL); tassel(h, e - FWD * .022 + V(0, 0, -.080), LOOSE, "C#8c1f1c", 1.15)
    a, d, u = V(-.215, -.150, 1.52), V(.62, -.02, -.95), V(.8, 0, .5); sheath(b, a, d, u, "chest", 1.02, .029, col="P#3a1012", cord="T"); n = Vector(d).normalized(); g = a - n * .150; c, e = handle(b, g, d, u, "chest", .36, .0168, .0128, cord="B:.55", turns=11); guard_plate(b, c + n * .007, d, u, "chest", .052, lobes=6)


def leaf(m, c, d, up, w, L, wd, th=.0052):
    """A double-edged throwing blade with a raised spine."""
    d, up, s = axes(d, up); prof = [(0, .24), (.05, .34), (.16, .80), (.24, 1.0), (.40, .90), (.62, .64), (.82, .34), (.95, .10), (1.0, .004)]; rows = []
    for t, k in prof:
        o = c + d * L * t; q = th * (1 - .75 * t); rows.append([m.vert(o + up * a * wd * k + s * z * q, w) for a, z in ((1, 0), (.62, .42), (.12, 1), (0, .72), (-.12, 1), (-.62, .42), (-1, 0), (-.62, -.42), (-.12, -1), (0, -.72), (.12, -1), (.62, -.42))])
    col = ["M#eef4fa", "M#8b939d", "M#4a5059", "M#4a5059", "M#8b939d", "M#eef4fa"] * 2
    for i in range(len(rows) - 1):
        for k in range(12):
            m.face((rows[i][k], rows[i][(k + 1) % 12], rows[i + 1][(k + 1) % 12], rows[i + 1][k])[::-1], col[k])
    m.face(rows[0], "M#4a5059")


def dagger(m, g, d, up, w, charmed=False):
    d, up, s = axes(d, up); m.loft([(g - d * .062, .0075, .0068, w), (g - d * .058, .0092, .0084, w), (g + d * .050, .0086, .0078, w), (g + d * .056, .0100, .0086, w)], "M#4a5059", n=14, hint=up)
    for i in range(13):
        o = g + d * (-.054 + i * .0080); tube(m, [(o + d * .0022 * math.cos(q + i) + up * math.cos(q) * .0098 + s * math.sin(q) * .0090, w) for q in [math.tau * k / 14 for k in range(14)]], .0036, "C#b7a888" if i % 4 else "C#8c1f1c", n=6, closed=True)
    ring(m, g - d * .077, d, up, .0150, .0036, w, "M#7d8590"); m.loft([(g + d * .054, .0110, .0085, w), (g + d * .062, .0200, .0080, w), (g + d * .070, .0125, .0070, w)], "M#6a727c", n=16, hint=up)
    leaf(m, g + d * .066, d, up, w, .245, .027)
    if charmed:
        p = g - d * .090; charm(m, p + Vector((0, 0, -.004)), s, LOOSE if w == "staff" else w, L=.105, width=.026, seed=5, curl=.010)


def daggers(h, b):
    dagger(h, GRIP, FWD, V(0, 0, -1), "staff", True)
    g2 = SH + ARMDIR * (UP + FORE + HAND - .014) + Vector((-math.sin(ARM), 0, -math.cos(ARM))) * .021; dagger(h, g2, -FWD, V(0, 0, -1), "handL")
    for q in (1, -1):
        a, d = V(q * .075, -.150, 1.075), V(q * .9, 0, -.42); n = Vector(d).normalized(); _, u, s = axes(d, UPV); w = "hips"
        b.loft([(a - n * .002, .024, .0105, w), (a + n * .004, .0265, .0120, w), (a + n * .10, .0290, .0125, w), (a + n * .19, .0190, .0105, w), (a + n * .235, .0070, .0070, w), (a + n * .240, .003, .003, w)], ["M#6a727c", "L#3a281c", "L#33231a", "L#33231a", "M#6a727c"], n=20, hint=u)
        for t in (.045, .125):
            b.loft([(a + n * t, .0300, .0140, w), (a + n * (t + .014), .0302, .0141, w)], "L#1d1410", n=20, hint=u); stud(b, a + n * (t + .007) - V(0, .0140, 0), V(0, -1, 0), w, .0045)
        dagger(b, a - n * .072, d, UPV, w)


def scythe(h, b):
    d, W = FWD, "staff"; at = lambda t: GRIP + d * t + V(0, 0, .035 * math.sin(t * 3))
    h.loft([(at(t), r, r, W) for t, r in [(lerp(-.74, .80, i / 20), .0150 + .0012 * math.sin(i * 2.1)) for i in range(21)]], "P#1a1218", n=16)
    for t0, t1 in ((-.36, -.20), (-.06, .10), (.26, .36)):
        n = round((t1 - t0) / .0072)
        for i in range(n):
            o = at(t0 + i * .0072); tube(h, [(o + V(math.cos(q), .06 * math.cos(q + i), math.sin(q)) * .0170, W) for q in [math.tau * k / 14 for k in range(14)]], .0040, "B" if i % 5 else "T", n=6, closed=True)
    for t in (-.70, -.18, .24, .52, .66):
        h.loft([(at(t), .0165, .0165, W), (at(t + .003), .0215, .0215, W), (at(t + .012), .0195, .0195, W), (at(t + .021), .0215, .0215, W), (at(t + .024), .0165, .0165, W)], SILVER, n=18)
    h.spike(at(-.73), at(-.73) - d * .085, .0130, W, SILVER, thick=1, n=10)
    top = GRIP + d * .78 + V(0, 0, .02); h.loft([(top - d * .070, .018, .018, W), (top - d * .066, .0255, .0255, W), (top - d * .02, .0290, .0290, W), (top + d * .035, .0290, .0290, W), (top + d * .050, .0230, .0230, W), (top + d * .056, .010, .010, W)], ["M#3b3732", SILVER, "M#3b3732", SILVER, SILVER], n=20)
    for q in (1, -1):
        h.ball(top + V(q * .028, 0, -.004), (.0075, .013, .013), W, "G#ff4a3a", n=16, m=10); ring(h, top + V(q * .030, 0, -.004), V(0, 1, 0), V(0, 0, 1), .0145, .0026, W, GOLD)
    h.spike(top + V(0, .006, .018), top + V(0, .030, .150), .0170, W, SILVER, bend=V(0, -.020, 0), thick=.45, n=8, segs=7)  # hook on the back
    N, rows = 60, []; ctr = lambda t: top + d * (.10 * math.sin(t * 1.55) + .02 - .32 * t * t) + V(0, 0, -1) * (.66 * math.sin(t * 1.52) * .92)
    for i in range(N + 1):
        t = i / N; c = ctr(t); tan = (ctr(min(1, t + .01)) - ctr(max(0, t - .01))).normalized(); o = V(1, 0, 0).cross(tan).normalized(); o = -o if o.dot(d) > 0 else o  # o: the inside, where it cuts
        wd = .056 * (1 - t) ** .60 + .0008; th = .0055 * (1 - t) ** .6 + .0004; jag = .012 * max(0, math.sin(t * 26)) ** 6 * (1 - t) if t > .10 else 0; hm = .34 + .08 * math.sin(t * 60) + .05 * math.sin(t * 143)
        pts = [(1, 0), (1 - hm, .55), (.05, 1), (-.12, .5), (-.28, .5), (-.44, 1), (-.70 - jag / wd, .5), (-.70 - jag / wd, -.5), (-.44, -1), (-.28, -.5), (-.12, -.5), (.05, -1), (1 - hm, -.55)]; rows.append([h.vert(c + o * a * wd + V(1, 0, 0) * z * th, W) for a, z in pts])
    cols = ["M#f2f6fb", "M#8f98a4", "M#5a616b", "G#c23a34", "M#5a616b", "M#4a5059", "M#2f343b", "M#4a5059", "M#5a616b", "G#c23a34", "M#5a616b", "M#8f98a4", "M#f2f6fb"]
    for i in range(N):
        for k in range(13):
            c = cols[k] if cols[k][0] != "G" or 4 < i < 44 else "M#5a616b"; h.face((rows[i][k], rows[i][(k + 1) % 13], rows[i + 1][(k + 1) % 13], rows[i + 1][k]), c)
    chain(h, [(top - d * (.02 + .006 * i) + V(.030, 0, -.020 - .018 * i), LOOSE) for i in range(8)], .0062, SILVER); tassel(h, top - d * .066 + V(.030, 0, -.160), LOOSE, "C#8c1f1c", 1.4, SILVER)
    for i, t in enumerate((.56, .60)):
        charm(h, at(t) + V(.018 * (1 if i else -1), 0, -.012), V(1 if i else -1, 0, 0), LOOSE2, L=.150, width=.034, seed=8 + i)
    R = Matrix.Rotation(math.radians(58), 3, "Y") @ Matrix.Rotation(math.radians(-90), 3, "X"); b.v = [V(0, -.175, 1.18) + R @ (v - GRIP) for v in h.v]; b.w = [{"chest": 1.0} for _ in h.w]; b.f, b.c = list(h.f), list(h.c)


def fan(h, b):
    """Iron ribs, pleated silk with a sun over waves on it, a gold rim."""
    W, N, J, F = "staff", 18, 22, 6; A0 = 1.22; r0, r1 = .105, .405; c0 = GRIP + FWD * .02
    fold = lambda x: abs((x * N) % 1 * 2 - 1) * 2 - 1
    p = lambda x, r, o=0: c0 + FWD * (.05 + math.cos(lerp(-A0, A0, x)) * r) + V(0, 0, math.sin(lerp(-A0, A0, x)) * r) + V(fold(x) * .0085 * r / r1 + o, 0, 0)
    def ink(x, r):
        a = lerp(-A0, A0, x); X, Y = math.sin(a) * r, math.cos(a) * r
        if r > r1 - .016 or r < r0 + .010:
            return "T"
        if math.hypot(X - .055, Y - .275) < .070:
            return "C#a8201c"
        for i, (cx, cy) in enumerate([(-.30 + .075 * k + .0375 * (j % 2), .125 + .030 * j) for j in range(4) for k in range(9)]):
            q = math.hypot(X - cx, Y - cy)
            if q < .040 and Y > cy - .004 and Y < .235 - .25 * abs(X + .05):
                return "T" if .033 < q or .018 < q < .025 else "B"
        return "A"
    X = N * 2 * F
    for o, flip in ((.0010, 0), (-.0010, 1)):
        G = [[h.vert(p(i / X, lerp(r0, r1, j / J), o), W) for i in range(X + 1)] for j in range(J + 1)]
        for j in range(J):
            for i in range(X):
                f = (G[j][i], G[j][i + 1], G[j + 1][i + 1], G[j + 1][i]); h.face(f if flip else f[::-1], ink((i + .5) / X, lerp(r0, r1, (j + .5) / J)))
    for i in range(N + 1):
        x = i / N; e = i in (0, N); a, z = c0, p(x, r1 - .004); s = V(1, 0, 0)
        for q in (1, -1):
            u = s * q * (.0035 if not e else .0045); tube(h, [(a.lerp(z, t) + u + (V(fold(x) * .0085 * t, 0, 0) if 0 else V(0, 0, 0)), W) for t in (0, .25, .5, .75, 1)], (lambda t: lerp(.0046, .0024, t)) if not e else .0062, "M#5a616b" if not e else "M#3b3732", n=7, flat=.7)
        if e:
            for t in (.35, .60, .85):
                for q in (1, -1):
                    stud(h, a.lerp(z, t) + s * q * .0085, s * q, W, .0050)
    for q in (1, -1):
        h.loft([(c0 + V(q * .006, 0, 0), .011, .011, W), (c0 + V(q * .010, 0, 0), .0095, .0095, W), (c0 + V(q * .012, 0, 0), .004, .004, W)], GOLD, n=16, hint=FWD)
    h.loft([(GRIP - FWD * .085, .0110, .0080, W), (GRIP - FWD * .080, .0140, .0100, W), (GRIP + FWD * .02, .0140, .0105, W), (GRIP + FWD * .035, .0115, .0090, W)], "M#3b3732", n=16, hint=V(0, 0, 1))
    for i in range(10):
        tube(h, [(GRIP + FWD * (-.070 + i * .0082) + V(0, 0, math.cos(q) * .0145) + V(math.sin(q) * .0108, 0, 0), W) for q in [math.tau * k / 14 for k in range(14)]], .0040, "B", n=6, closed=True)
    ring(h, GRIP - FWD * .094, FWD, V(0, 0, 1), .0095, .0026, W, GOLD); cord_end(h, GRIP - FWD * .104, LOOSE, "T", L=.050, r=.0036, s=1.1)
    w = "hips"; a, z = V(-.150, .015, 1.11), V(-.188, -.24, .91); b.loft([(a, .012, .010, w), (a.lerp(z, .02), .016, .013, w), (a.lerp(z, .28), .018, .014, w), (a.lerp(z, .30), .024, .017, w), (a.lerp(z, .97), .032, .017, w), (z, .029, .014, w)], ["M#3b3732", "M#3b3732", GOLD, "M#3b3732", GOLD], n=18, hint=UPV)
    for i in range(7):
        t0 = .34 + i * .09; b.loft([(a.lerp(z, t0), .0262, .0185, w), (a.lerp(z, t0 + .045), .0268, .0187, w)], "A" if i % 2 else "B", n=18, hint=UPV)
    cord_end(b, a, w, "T", L=.050, r=.0036, s=1.0)


def pole(h, W, wrap="B", wood="D#3b271c"):
    d = FWD; h.loft([(GRIP + d * t, r, r, W) for t, r in ((-.72, .012), (-.70, .0165), (-.2, .0150), (.3, .0150), (.80, .0165))], wood, n=16)
    for t in (-.72, -.60, -.14, .14, .62, .74):
        h.loft([(GRIP + d * t, .0155, .0155, W), (GRIP + d * (t + .003), .0215, .0215, W), (GRIP + d * (t + .010), .0190, .0190, W), (GRIP + d * (t + .022), .0190, .0190, W), (GRIP + d * (t + .029), .0215, .0215, W), (GRIP + d * (t + .032), .0155, .0155, W)], GOLD, n=20, caps=(False, False))
    for i in range(32):
        tube(h, [(GRIP + d * (-.105 + i * .0074) + V(math.cos(q), .10 * math.cos(q), math.sin(q)) * .0165, W) for q in [math.tau * k / 14 for k in range(14)]], .0040, wrap, n=6, closed=True)
    for sg in (1, -1):  # a vein of gold winding up the wood
        tube(h, [(GRIP + d * lerp(.18, .62, t) + V(math.cos(sg * t * 14), 0, math.sin(sg * t * 14)) * .0155, W) for t in [i / 90 for i in range(91)]], .0021, GOLD, n=5)
        tube(h, [(GRIP + d * lerp(-.57, -.15, t) + V(math.cos(sg * t * 14), 0, math.sin(sg * t * 14)) * .0155, W) for t in [i / 90 for i in range(91)]], .0021, GOLD, n=5)


def staff(h, b):
    W, d = "staff", FWD; pole(h, W); top = GRIP + d * .90
    h.ball(top, (.047,) * 3, W, "G#8fc8ff", n=28, m=18)
    for i in range(4):  # claws holding the stone
        a = math.tau * i / 4 + .4; x, y = V(math.cos(a), 0, math.sin(a)), None
        tube(h, [(top + d * u + x * r, W) for u, r in ((-.135, .013), (-.105, .030), (-.070, .050), (-.020, .060), (.030, .056), (.060, .038), (.072, .022))], lambda t: lerp(.0110, .0024, t), GOLD, n=9)
        for u, r in ((-.095, .036), (-.030, .062)):
            h.spike(top + d * u + x * r, top + d * (u - .030) + x * (r + .034), .0072, W, GOLD, thick=.8, n=7, segs=4)
    for i in range(3):  # sparks frozen in metal
        a = math.tau * i / 3; x = V(math.cos(a), 0, math.sin(a)); P = [top + d * .055 + x * .030]
        for j in range(4):
            P.append(P[-1] + d * (.030 if j % 2 else .012) + x * (.020 if j % 2 == 0 else -.012))
        tube(h, [(q, W) for q in P], lambda t: lerp(.0060, .0010, t), "M#d8e6f4", n=6)
    ring(h, top - d * .062, V(1, 0, 0), V(0, 0, 1), .054, .0045, W, GOLD, n=36)
    for i, x in enumerate((-.045, .045)):
        p = top - d * .070 + V(x, 0, -.030); cord_end(h, p, LOOSE, "T", L=.055, r=.0032, s=.95)
    for i in (0, 1):
        charm(h, GRIP + d * (.60 + .05 * i) + V(.0165 * (1 if i else -1), 0, -.010), V(1 if i else -1, 0, 0), LOOSE2, L=.135, width=.032, seed=14 + i)


def ringstaff(h, b):
    W, d = "staff", FWD; pole(h, W, wrap="T", wood="P#4a1512"); top = GRIP + d * .945; y, z = FWD, V(0, 0, 1)
    pts = []
    for i in range(48):  # a heart-shaped hoop with a flame at the top
        a = math.tau * i / 48; r = .118 * (1 + .10 * math.cos(a) - .10 * math.cos(2 * a)); pts.append((top + y * math.cos(a) * r + z * math.sin(a) * r * 1.02, W))
    tube(h, pts, .0105, GOLD, n=10, closed=True)
    for i in range(0, 48, 4):
        if 5 < i < 43 and i != 24:
            h.ball(pts[i][0], (.0140,) * 3, W, "M#d8b468", n=14, m=9)
    h.loft([(top - y * .125, .012, .012, W), (top - y * .100, .020, .020, W), (top - y * .070, .010, .010, W), (top - y * .02, .017, .017, W), (top + y * .02, .021, .021, W), (top + y * .055, .010, .010, W), (top + y * .070, .003, .003, W)], GOLD, n=18)  # the small tower inside
    for q in (1, -1):
        tube(h, [(top - y * .070 + z * q * .010, W), (top - y * .045 + z * q * .050, W), (top + y * .010 + z * q * .045, W), (top + y * .020 + z * q * .072, W)], lambda t: lerp(.0060, .0030, t), GOLD, n=7)
    h.ball(top + y * .155, (.017, .024, .017), W, "G#ffb648", n=18, m=12)
    for i in range(4):
        a = math.tau * i / 4 + .78; x = V(math.cos(a), 0, math.sin(a)); h.spike(top + y * .130 + x * .010, top + y * .235, .0080, W, GOLD, bend=x * .030, thick=.8, n=8, segs=7)
    for q in (1, -1):
        for j in range(3):
            c = top + y * (-.052 + j * .046) + z * q * (.112 + .010 * (j == 1)); ring(h, c - V(0, 0, .024), V(1, 0, 0), z, .031, .0038, W, "M#e0bf74" if j % 2 else "M#c9a052", n=24)
    for i in (0, 1):
        cord_end(h, top - y * .115 + V(.016 * (1 if i else -1), 0, -.010), LOOSE, "T", L=.080, r=.0038, s=1.15)


WEAPONS = {f.__name__: f for f in (katana, daggers, odachi, scythe, fan, staff, ringstaff)}


def weapon(kind):
    """What is held, and what is worn when it is put away."""
    h, b = Mesh(), Mesh(); WEAPONS[kind](h, b); return h, b
