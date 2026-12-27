"""Small things that make clothes look worn by somebody: cords, tassels, chains, buckles, plates, paper charms."""
import random

from tailor import *

PI = math.pi
GOLD, STEEL, DARK, SILVER = "M#b8924a", "M#7c828c", "M#3a3d44", "M#b9bec8"


def tube(m, pts, r, col, n=8, closed=False, flat=1.0, roll=0.0):
    """A round cord through points. pts: [(point, weights)]; r: radius or function of 0..1."""
    P = [Vector(p) for p, _ in pts]; c = len(P); T = []
    for i in range(c):
        a, b = (P[(i - 1) % c], P[(i + 1) % c]) if closed else (P[max(0, i - 1)], P[min(c - 1, i + 1)])
        T.append((b - a).normalized())
    x = T[0].orthogonal().normalized(); X = [x]
    for i in range(1, c):
        x = (x - T[i] * x.dot(T[i])).normalized(); X.append(x)
    turn = 0.0
    if closed:  # spread what the frame has turned by the time it comes round
        e = (x - T[0] * x.dot(T[0])).normalized(); turn = math.atan2(X[0].cross(e).dot(T[0]), X[0].dot(e))
    ids = []
    for i in range(c):
        y = T[i].cross(X[i]); rr = r(i / max(1, c - 1)) if callable(r) else r; o = roll - turn * i / c
        ids.append([m.vert(P[i] + X[i] * math.cos(q + o) * rr + y * math.sin(q + o) * rr * flat, pts[i][1]) for q in [math.tau * k / n for k in range(n)]])
    for i in range(c if closed else c - 1):
        a, b = ids[i], ids[(i + 1) % c]
        for k in range(n):
            m.face((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]), col)
    if not closed:
        for e, g, f in ((0, ids[0], 1), (-1, ids[-1], 0)):
            v = m.vert(P[e], pts[e][1])
            for k in range(n):
                m.face((g[(k + 1) % n], g[k], v) if f else (g[k], g[(k + 1) % n], v), col)
    return ids


def dense(pts, step, closed=False):
    """The same line with points every few millimetres, rounded at the corners."""
    P = [Vector(p) for p, _ in pts]; W = [w for _, w in pts]; c = len(P); out = []
    for i in range(c if closed else c - 1):
        a, b, d, e = (P[(i + k) % c] if closed else P[min(c - 1, max(0, i + k))] for k in (-1, 0, 1, 2)); s = max(1, round((d - b).length / step))
        for j in range(s):
            t = j / s; p = (b * 2 + (d - a) * t + (a * 2 - b * 5 + d * 4 - e) * t * t + (b * 3 - a - d * 3 + e) * t ** 3) * .5
            out.append((p, blend(W[i], W[(i + 1) % c], t)))
    if not closed:
        out.append((P[-1], W[-1]))
    return out


def blend(a, b, t):
    a, b = ({w: 1.0} if isinstance(w, str) else w for w in (a, b))
    return {k: a.get(k, 0) * (1 - t) + b.get(k, 0) * t for k in {*a, *b}}


def rope(m, pts, r, col, closed=False, strands=3, pitch=5.5, col2=None):
    """A cord twisted from several strands."""
    D = dense(pts, r * .85, closed); c = len(D); L = c * r * .85; turns = max(1, round(L / (r * pitch))) if closed else L / (r * pitch)
    P = [p for p, _ in D]; x = None; F = []
    for i in range(c):
        t = ((P[(i + 1) % c] - P[(i - 1) % c]) if closed else (P[min(c - 1, i + 1)] - P[max(0, i - 1)])).normalized()
        x = t.orthogonal().normalized() if x is None else (x - t * x.dot(t)).normalized(); F.append((x, t.cross(x), t))
    tw = 0.0
    if closed:
        e = (x - F[0][2] * x.dot(F[0][2])).normalized(); tw = math.atan2(F[0][0].cross(e).dot(F[0][2]), F[0][0].dot(e))
    for s in range(strands):
        q = [(P[i] + (F[i][0] * math.cos(a) + F[i][1] * math.sin(a)) * r * .52, D[i][1]) for i in range(c) for a in [math.tau * (s / strands + turns * i / c) - tw * i / c]]
        tube(m, q, r * .56, col2 if col2 and s == 0 else col, n=6, closed=closed)


def around(t, u, lift, n=64, tilt=0.0, taut=5, key="trunk", a0=0, a1=math.tau, sag=0.0):
    """Points around the waist or the chest, for cords and chains."""
    _, r = t.ring(u, 96, taut=taut, key=key, tilt=tilt); full = abs(a1 - a0 - math.tau) < 1e-6; out = []
    for i in range(n if full else n + 1):
        a = lerp(a0, a1, i / n); k = (a % math.tau) / math.tau * 96; q = lerp(r[int(k) % 96], r[(int(k) + 1) % 96], k % 1) + lift
        z = u + tilt * math.cos(a) - sag * math.sin(PI * i / n); p = V(math.sin(a) * q, math.cos(a) * q - .005, z); out.append((p, trunk_w(p)))
    return out


def tassel(m, p, w, col, s=1.0, cap=GOLD, L=.060):
    """A knot, a metal cap and a brush of threads."""
    p = Vector(p); n = 30; rows = []
    m.ball(p - V(0, 0, .004 * s), (.0075 * s, .0075 * s, .0070 * s), w, col, n=12, m=8)
    for z, r in ((-.009, .0045), (-.011, .0088), (-.020, .0094), (-.022, .0070)):
        rows.append([m.vert(p + V(math.cos(q) * r * s, math.sin(q) * r * s, z * s), w) for q in [math.tau * k / n for k in range(n)]])
    for i in range(7):
        f = i / 6; r = lerp(.0076, .0128, smooth(f * 1.4)); rows.append([m.vert(p + V(math.cos(q) * r * s * (1 + .13 * math.cos(k * PI)), math.sin(q) * r * s * (1 + .13 * math.cos(k * PI)), (-.022 - (L + .006 * math.sin(k * 2.3)) * f) * s), w) for k, q in enumerate([math.tau * k / n for k in range(n)])])
    for j in range(len(rows) - 1):
        for k in range(n):
            m.face((rows[j + 1][k], rows[j + 1][(k + 1) % n], rows[j][(k + 1) % n], rows[j][k]), cap if j < 3 else col)
    c = m.vert(p + V(0, 0, (-.022 - L * .94) * s), w)
    for k in range(n):
        m.face((rows[-1][(k + 1) % n], rows[-1][k], c), col)


def cord_end(m, p, w, col, L=.16, r=.0045, s=1.0, swing=(0, 0), cap=GOLD):
    """A cord hanging down with a tassel."""
    p = Vector(p); q = [p + V(swing[0] * f, swing[1] * f, -L * f) + V(.004 * math.sin(f * 7), .003 * math.sin(f * 5), 0) for f in (0, .33, .66, 1)]
    rope(m, [(x, w) for x in q], r, col); tassel(m, q[-1], w, col, s, cap)


def chain(m, pts, r, col, wire=None):
    """Metal links, every second one turned."""
    wire = wire or r * .30; D = dense(pts, r * 1.55)
    for i in range(1, len(D) - 1):
        p, w = D[i]; t = (D[i + 1][0] - D[i - 1][0]).normalized(); x = t.cross(Vector((0, 0, 1)) if abs(t.z) < .9 else Vector((1, 0, 0))).normalized(); y = t.cross(x)
        x = x if i % 2 else y; tube(m, [(p + t * math.cos(q) * r * 1.25 + x * math.sin(q) * r * .72, w) for q in [math.tau * k / 12 for k in range(12)]], wire, col, n=6, closed=True)


def buckle(m, p, n, w, size=(.024, .020), col=GOLD, side=None, r=.0028, pin=True):
    """A frame with rounded corners and a pin across it."""
    p, n = Vector(p), Vector(n).normalized(); s = (side or Vector((0, 0, 1)).cross(n)).normalized(); u = n.cross(s); a, b = size; q = []
    for cx, cy, t0 in ((1, 1, 0), (-1, 1, .25), (-1, -1, .5), (1, -1, .75)):
        for j in range(4):
            t = math.tau * (t0 + .25 * j / 3); k = min(a, b) * .30; q.append((p + s * (cx * (a - k) + math.cos(t) * k) + u * (cy * (b - k) + math.sin(t) * k), w))
    tube(m, q, r, col, n=7, closed=True)
    if pin:
        tube(m, [(p - s * a, w), (p + n * r * 1.2, w), (p + s * a * 1.05 + n * r * .6, w)], r * .7, col, n=6)


def stud(m, p, n, w, r=.0055, col=GOLD):
    p, n = Vector(p), Vector(n).normalized(); s = n.orthogonal().normalized()
    m.loft([(p - n * .001, r, r, w), (p + n * r * .30, r * .96, r * .96, w), (p + n * r * .70, r * .62, r * .62, w), (p + n * r * .84, r * .20, r * .20, w)], col, n=12, caps=(False, True), hint=s)


def shield(m, at, wt, col, rim, nu=20, nv=14, edge=.10, up=.0030, thick=.006, shape=None, pattern=None):
    """A bent plate with a raised border. at(u, v) -> (point, outward), u -1..1, v 0..1; shape(v): how much of the width is used."""
    U = sorted({-1, -1 + edge * .55, -1 + edge, 1 - edge, 1 - edge * .55, 1, *[lerp(-1 + edge, 1 - edge, i / nu) for i in range(nu + 1)]}); e2 = edge * .8; Vv = sorted({0, e2 * .55, e2, 1 - e2, 1 - e2 * .55, 1, *[lerp(e2, 1 - e2, i / nv) for i in range(nv + 1)]})
    G = []
    for v in Vv:
        row = []; k = shape(v) if shape else 1
        for u in U:
            p, o = at(u * k, v); e = min((1 - abs(u)) / edge, min(v, 1 - v) / e2); h = up * (1 if .3 < e < .8 else .45 if e < .3 else 0) + (pattern(u, v) if pattern and e >= 1 else 0); row.append(m.vert(p + o * h, wt(p, u, v) if callable(wt) else wt))
        G.append(row)
    for j in range(len(Vv) - 1):
        for i in range(len(U) - 1):
            e = min((1 - abs((U[i] + U[i + 1]) / 2)) / edge, min((Vv[j] + Vv[j + 1]) / 2, 1 - (Vv[j] + Vv[j + 1]) / 2) / e2); c = rim if e < 1 else col((U[i] + U[i + 1]) / 2, (Vv[j] + Vv[j + 1]) / 2) if callable(col) else col
            m.face((G[j][i], G[j][i + 1], G[j + 1][i + 1], G[j + 1][i]), c)
    ring = [(j, 0) for j in range(len(Vv))] + [(len(Vv) - 1, i) for i in range(1, len(U))] + [(j, len(U) - 1) for j in range(len(Vv) - 2, -1, -1)] + [(0, i) for i in range(len(U) - 2, 0, -1)]
    low = []
    for j, i in ring:
        v, u = Vv[j], U[i]; p, o = at(u * (shape(v) if shape else 1), v); low.append(m.vert(p - o * thick, m.w[G[j][i]]))
    for a in range(len(ring)):
        b = (a + 1) % len(ring); m.face((G[ring[a][0]][ring[a][1]], G[ring[b][0]][ring[b][1]], low[b], low[a]), rim)


def guard(m, t, kind, side, d0, d1, half, col, rim, lift=.007, mid=None, key="all", bulge=0.0, wt=None, flare=0.0, **k):
    """A plate lying on an arm or a leg. mid: angle around the limb (default: the outside); bulge: how far the middle stands out."""
    out = (-PI / 2 if side == "L" else PI / 2) if mid is None else mid; J = 12; L = [t.limb(kind, side, lerp(d0, d1, j / J), 48, taut=4, key=key) for j in range(J + 1)]
    R = np.array([l[4] for l in L])
    for _ in range(3):
        R[1:-1] = np.maximum(R[1:-1], (R[:-2] + R[2:]) / 2)

    def at(u, v):
        j = min(J - 1, int(v * J)); f = v * J - j; q = out + u * half; b = (q % math.tau) / math.tau * 48; i = int(b) % 48; g = b % 1
        a, x, h1, h2, _ = L[j]; a2, _, _, _, _ = L[j + 1]; r = lerp(lerp(R[j][i], R[j][(i + 1) % 48], g), lerp(R[j + 1][i], R[j + 1][(i + 1) % 48], g), f)
        o = h1 * math.cos(q) + h2 * math.sin(q); return a.lerp(a2, f) + o * (r + lift + bulge * math.sin(PI * v) * (1 - u * u) + flare * (1 - v) ** 2), o
    shield(m, at, wt or (lambda p, u, v: limb_w(kind, side, lerp(d0, d1, v))), col, rim, **k)
    return at


def pauldron(m, side, col, rim, plates=4, r=.076, wide=1.40, step=.034, start=-.040, grow=.0045, lean=.60, up=.0032, size=.046, pattern=None):
    """Overlapping shoulder plates, the top one largest."""
    a, d = AXIS["arm" + side]; q0 = 1 if side == "L" else -1; out = V(q0, 0, lean).normalized(); f = V(0, 1, 0)
    for j in range(plates):
        c = a + d * (start + j * step) + out * (.012 - .003 * j); w = {"arm" + side: lerp(.62, .9, j / max(1, plates - 1)), "chest": lerp(.38, .1, j / max(1, plates - 1))}; rr = r + grow * (plates - 1 - j)
        def at(u, v, c=c, rr=rr):
            q = u * wide; o = out * math.cos(q) + f * math.sin(q) * (1 if q0 > 0 else -1); return c + d * size * v * (1 + .16 * math.cos(q)) + o * (rr - .010 * v), o
        shield(m, at, w, col(j) if callable(col) else col, rim, nu=22, nv=5, edge=.045, up=up, thick=.007, pattern=pattern)


def gourd(m, p, w, s=1.0, col="D#a5682c", cord="T"):
    p = Vector(p); prof = [(0, .004), (-.008, .0085), (-.020, .0075), (-.030, .012), (-.044, .0195), (-.058, .0175), (-.066, .0135), (-.074, .0195), (-.092, .031), (-.112, .031), (-.128, .020), (-.133, .006)]
    m.loft([(p + V(0, 0, z * s), r * s, r * s, w) for z, r in prof], ["D#3a2113"] * 2 + [col] * (len(prof) - 3), n=22)
    rope(m, [(p + V(math.cos(q) * .0150 * s, math.sin(q) * .0150 * s, -.066 * s), w) for q in [math.tau * i / 10 for i in range(10)]], .0032 * s, cord, closed=True)
    cord_end(m, p + V(.013 * s, .008 * s, -.066 * s), w, cord, L=.05 * s, r=.0028 * s, s=.62 * s)


def charm(m, p, n, w, L=.13, width=.036, seed=1, paper="W#e6d6ab", ink="C#1a1210", seal="C#a5231c", curl=.012):
    """A paper strip with brush marks and a red seal. w: weights, or a function of how far down it is."""
    p, n = Vector(p), Vector(n).normalized(); s = Vector((0, 0, 1)).cross(n).normalized(); X, Y = 11, 40; rnd = random.Random(seed); art = {}
    for cy in range(4, Y - 9, 6):  # three-stroke signs
        for _ in range(5):
            x, y = rnd.randint(3, 7), cy + rnd.randint(0, 4)
            for i in range(rnd.randint(2, 4)):
                art[(min(8, x + i) if rnd.random() < .55 else x, y if _ % 2 else min(cy + 4, y + i))] = ink
    for x in range(3, 8):
        for y in range(Y - 8, Y - 3):
            if (x + y * 2) % 5:
                art[(x, y)] = seal
    for x in range(1, X - 1):
        art[(x, 1)] = art[(x, Y - 2)] = seal
    for back in (0, 1):
        G = [[m.vert(p + s * (x / X - .5) * width + Vector((0, 0, -L * y / Y)) + n * (curl * math.sin(y / Y * 5 + seed) * y / Y + .0018 * math.sin(x * .6) - back * .0012), w(y / Y) if callable(w) else w) for x in range(X + 1)] for y in range(Y + 1)]
        for y in range(Y):
            for x in range(X):
                c = art.get((x, y), paper); q = (G[y][x], G[y + 1][x], G[y + 1][x + 1], G[y][x + 1]); m.face(q if not back else q[::-1], c)


LOOSE = ("t3L", "t3R", "p3L", "p3R")  # cloth that hangs and is bound to one of these fingertips gets a joint of its own in the game and swings


def bow(m, p, n, w, col, s=1.0, r=.0065, tail=.15):
    """A cord bow: two loops, a knot, two hanging ends with tassels."""
    p, n = Vector(p), Vector(n).normalized(); x = Vector((0, 0, 1)).cross(n).normalized(); z = Vector((0, 0, 1))
    for q in (1, -1):
        rope(m, [(p + (x * q * a + z * b + n * c) * s, w) for a, b, c in ((0, 0, .004), (.022, .014, .012), (.052, .020, .010), (.066, .002, .006), (.050, -.016, .008), (.022, -.008, .010), (0, 0, .006))], r * s, col)
        cord_end(m, p + (x * q * .006 + n * .006) * s, LOOSE[(q + 1) // 2], col, L=tail * s, r=r * .8 * s, s=1.15 * s, swing=(q * .030 * s * (1 if x.x > 0 else -1), 0))
    m.ball(p + n * .009 * s, (.013 * s, .012 * s, .013 * s), w, col, n=14, m=10)


def knives(m, pts, w, n=4, col=STEEL):
    """Throwing knives tucked into a strap. pts: [(point, normal, along)]."""
    for p, o, d in pts:
        p, o, d = Vector(p), Vector(o).normalized(), Vector(d).normalized(); s = d.cross(o).normalized()
        m.loft([(p - d * .030 + o * .006, .0012, .0006, w), (p - d * .012 + o * .006, .0065, .0018, w), (p + o * .006, .0030, .0020, w)], col, n=8, hint=s)
        m.loft([(p + o * .006, .0030, .0030, w), (p + d * .028 + o * .006, .0032, .0032, w)], "L#1b1512", n=8, hint=s)
        tube(m, [(p + d * .034 + o * .006 + (s * math.cos(q) + d * math.sin(q)) * .0062, w) for q in [math.tau * i / 12 for i in range(12)]], .0014, col, n=5, closed=True)
