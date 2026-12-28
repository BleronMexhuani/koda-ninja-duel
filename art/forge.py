"""Weapon heads, hilts, guards, pendants, sheaths and everything that can be carried on a back.
Each is a part of its own ("k_<name>"); art/armoury.py says which parts make which weapon, and the game puts them together.
A weapon part lies along the grip bone with its base at the grip: x along the weapon, y to where it cuts, z sideways.
A back part sits on the back: x to the left, y up, z away from the body.
The digits 1 to 9 are colours the armoury fills in: 1 metal, 2 bright edge, 3 fittings, 4 wood or lacquer, 5 cord, 6 cloth, 7 what glows, 8 dark metal, 9 second cloth.
blender -b --factory-startup -P art/forge.py -- <out dir> [name ...]"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rig
rig.SLOTS.update({str(i): 20 + i for i in range(1, 10)})
from mathutils.geometry import tessellate_polygon
from arms import *
from pack import write

TAU, sin, cos = math.tau, math.sin, math.cos
PAPER, RED, INK, BONE = "C#ece2c8", "C#a8261a", "X#17130f", "X#e2d8bf"


def curve(pts, n=6, closed=True):
    """A smooth line through points."""
    c, out = len(pts), []
    for i in range(c if closed else c - 1):
        a, b, d, e = (pts[(i + k) % c] if closed else pts[min(c - 1, max(0, i + k))] for k in (-1, 0, 1, 2))
        for j in range(n):
            t = j / n; out.append(tuple(.5 * (2 * b[q] + (d[q] - a[q]) * t + (2 * a[q] - 5 * b[q] + 4 * d[q] - e[q]) * t * t + (3 * b[q] - a[q] - 3 * d[q] + e[q]) * t ** 3) for q in range(len(b))))
    return out if closed else out + [tuple(pts[-1])]


def polar(f, n=96, a0=0.):
    return [(cos(a0 + TAU * i / n) * f(TAU * i / n), sin(a0 + TAU * i / n) * f(TAU * i / n)) for i in range(n)]


def star(n, r, q, a0=0.):
    return [(cos(a0 + PI * i / n) * (q if i % 2 else r), sin(a0 + PI * i / n) * (q if i % 2 else r)) for i in range(2 * n)]


def flip(p):
    return [(x, -y) for x, y in reversed(p)]


def half(p):
    """The outline of both halves from the upper one."""
    return list(p) + [(x, -y) for x, y in reversed(p) if abs(y) > 1e-5]


def moved(p, x=0., y=0., k=1., a=0.):
    return [(x + (u * cos(a) - v * sin(a)) * k, y + (u * sin(a) + v * cos(a)) * k) for u, v in p]


class Forge(Mesh):
    def __init__(self, back=False):
        super().__init__(); self.back, self.bone = back, "chest" if back else "staff"

    def P(self, x, y, z=0.):
        return V(x, -.150 - z, 1.24 + y) if self.back else GRIP + V(z, x, -y)

    def at(self, x, y, z=0., w=None):
        return self.vert(self.P(x, y, z), w or self.bone)

    def cut(self, outline, th=.006, face="1", rim="2", side="8", bev=.004, z=0., w=None):
        """A flat piece cut from a plate, with a ground rim."""
        o = [outline[i] for i in range(len(outline)) if math.dist(outline[i], outline[i - 1]) > 1e-5]; n = len(o)
        if sum(o[i - 1][0] * o[i][1] - o[i][0] * o[i - 1][1] for i in range(n)) < 0:
            o = o[::-1]
        inner = []
        for i in range(n):
            a, b, c = o[i - 1], o[i], o[(i + 1) % n]; p, q = (b[0] - a[0], b[1] - a[1]), (c[0] - b[0], c[1] - b[1]); lp, lq = math.hypot(*p), math.hypot(*q)
            nx, ny = -(p[1] / lp + q[1] / lq), p[0] / lp + q[0] / lq; l = math.hypot(nx, ny) or 1; k = min(bev / max(.45, l / 2), .42 * min(lp, lq) + bev * .5); inner.append((b[0] + nx / l * k, b[1] + ny / l * k))
        T = tessellate_polygon([[Vector((x, y, 0)) for x, y in inner]])
        R = {(s, k): [self.at(x, y, z + s * h, w) for x, y in ring] for s in (1, -1) for k, ring, h in ((0, o, th * .22), (1, inner, th * .5))}
        for i in range(n):
            j = (i + 1) % n; self.face((R[1, 0][i], R[1, 0][j], R[-1, 0][j], R[-1, 0][i]), side)
            for s in (1, -1):
                self.face((R[s, 0][i], R[s, 0][j], R[s, 1][j], R[s, 1][i]), rim)
        for s in (1, -1):
            for t in T:
                self.face([R[s, 1][i] for i in t], face)

    def hoop(self, outer, inner, th=.008, face="3", rim="3", z=0., c=(0., 0.)):
        """A flat ring between two outlines with the same number of points."""
        n = len(outer); L = [[self.at(c[0] + x, c[1] + y, z + h) for x, y in ring] for ring, h in ((outer, 0), ([((a[0] * .8 + b[0] * .2), (a[1] * .8 + b[1] * .2)) for a, b in zip(outer, inner)], th / 2), ([((a[0] * .2 + b[0] * .8), (a[1] * .2 + b[1] * .8)) for a, b in zip(outer, inner)], th / 2), (inner, 0), ([((a[0] * .2 + b[0] * .8), (a[1] * .2 + b[1] * .8)) for a, b in zip(outer, inner)], -th / 2), ([((a[0] * .8 + b[0] * .2), (a[1] * .8 + b[1] * .2)) for a, b in zip(outer, inner)], -th / 2))]
        for k in range(6):
            for i in range(n):
                j = (i + 1) % n; self.face((L[k][i], L[k][j], L[(k + 1) % 6][j], L[(k + 1) % 6][i]), face if k in (1, 4) else rim)

    def blade(self, mid, edge, spine, th=.0085, N=48, double=False, cols=("2", "1", "8"), temper=9.):
        """A ground blade along a line: mid(t) -> (x, y), edge(t) and spine(t) the widths to both sides."""
        rows = []
        for i in range(N + 1):
            t = i / N; x, y = mid(t); a, b = mid(max(0, t - .004)), mid(min(1, t + .004)); dx, dy = b[0] - a[0], b[1] - a[1]; l = math.hypot(dx, dy) or 1; nx, ny = -dy / l, dx / l
            e, s = max(.0004, edge(t)), max(.0004, spine(t)); q = th * .5 * min(1, (e + s) / .022) * (1 - .35 * t); h = .34 + .09 * sin(t * temper * TAU) + .05 * sin(t * temper * 2.7 * TAU)
            pr = [(e, 0), (e - (e + s) * h, .55), (0, 1), (-s * (1 - h), .55), (-s, 0), (-s * (1 - h), -.55), (0, -1), (e - (e + s) * h, -.55)] if double else [(e, 0), (e - (e + s) * h, .60), (e - (e + s) * .68, 1), (-s, .75), (-s, -.75), (e - (e + s) * .68, -1), (e - (e + s) * h, -.60)]
            rows.append([self.at(x + nx * v, y + ny * v, z * q) for v, z in pr])
        c = [cols[0], cols[1], cols[1], cols[0], cols[0], cols[1], cols[1], cols[0]] if double else [cols[0], cols[1], cols[2], cols[2], cols[2], cols[1], cols[0]]; n = len(rows[0])
        for a, b in zip(rows, rows[1:]):
            for k in range(n):
                self.face((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]), c[k])
        self.face(rows[0], cols[2]); self.face(rows[-1], cols[0])

    def rod(self, pts, r, col, n=8, closed=False, w=None, flat=1.):
        tube(self, [(self.P(*p), w or self.bone) for p in pts], r, col, n=n, closed=closed, flat=flat)

    def turn(self, prof, col, n=20, c=(0., 0., 0.), axis="x", squash=1.):
        """Something turned on a lathe: (place along the axis, radius)."""
        put = {"x": lambda h, a, b: (h, a, b * squash), "y": lambda h, a, b: (a, h, b * squash), "z": lambda h, a, b: (a, b * squash, h)}[axis]
        rows = [[self.at(*(c[i] + v for i, v in enumerate(put(h, cos(TAU * k / n) * r, sin(TAU * k / n) * r)))) for k in range(n)] for h, r in prof]
        for i, (a, b) in enumerate(zip(rows, rows[1:])):
            for k in range(n):
                self.face((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]), col[i % len(col)] if isinstance(col, (list, tuple)) else col)
        for row, k in ((rows[0], 0), (rows[-1], -1)):
            self.face(row, col[k] if isinstance(col, (list, tuple)) else col)

    def bead(self, x, y, z, r, col, n=14):
        r = r if isinstance(r, tuple) else (r,) * 3; self.ball(self.P(x, y, z), (r[0], r[2], r[1]) if self.back else (r[2], r[0], r[1]), self.bone, col, n=n, m=max(6, n * 2 // 3))

    def block(self, c, size, col, bev=.10, w=None):
        """A box with broken edges."""
        x, y, z = (k / 2 for k in size); b = min(x, y, z) * bev * 2; rows = []
        for h, i in ((-z, b), (-z + b, 0), (z - b, 0), (z, b)):
            X, Y = x - i, y - i; rows.append([self.at(c[0] + u, c[1] + v, c[2] + h, w) for u, v in ((-X + b, -Y), (X - b, -Y), (X, -Y + b), (X, Y - b), (X - b, Y), (-X + b, Y), (-X, Y - b), (-X, -Y + b))])
        for a, d in zip(rows, rows[1:]):
            for k in range(8):
                self.face((a[k], a[(k + 1) % 8], d[(k + 1) % 8], d[k]), col)
        self.face(rows[0], col); self.face(rows[-1], col)

    def wrap(self, x0, x1, r, col="5", step=.0078, thick=.0038, other=None):
        for i in range(round((x1 - x0) / step)):
            o = x0 + i * step; self.rod([(o + .0025 * cos(q), cos(q) * r, sin(q) * r) for q in [TAU * k / 12 for k in range(12)]], thick, other if other and i % 5 == 0 else col, n=5, closed=True)

    def band(self, x, r, col="3", wide=.016):
        self.turn([(x, r * .9), (x + .002, r * 1.22), (x + wide * .4, r * 1.10), (x + wide * .6, r * 1.10), (x + wide - .002, r * 1.22), (x + wide, r * .9)], col, 18)

    def slip(self, x, y, z, L=.12, width=.032, seed=1, w=None, side=(0, 0, 1)):
        charm(self, self.P(x, y, z), V(*side) if self.back else V(side[2], side[0], -side[1]), w or self.bone, L=L, width=width, seed=seed)


# ---------- outlines ----------
LEAF = half([(0, 0), (.10, .10), (.28, .20), (.50, .22), (.72, .14), (.90, .05), (1, 0)])
FEATHER = [(0, .02), (.12, .10), (.30, .15), (.34, .10), (.42, .16), (.62, .15), (.66, .10), (.74, .13), (.90, .07), (1, 0), (.88, -.06), (.70, -.10), (.60, -.06), (.52, -.11), (.30, -.10), (.12, -.07), (0, -.02)]
FLAME = curve([(0, -.16), (.10, -.30), (.30, -.34), (.42, -.24), (.62, -.32), (.60, -.18), (1.0, -.10), (.72, .06), (.80, .24), (.52, .18), (.46, .34), (.26, .32), (.08, .24), (0, .10)], 4)
CLOUD = polar(lambda a: 1 + .16 * abs(sin(a * 2.5)) - .25 * abs(sin(a)), 80)
MAPLE = [(0, .03), (.16, .06), (.06, .34), (.24, .28), (.22, .52), (.40, .34), (.60, .52), (.62, .30), (.84, .30), (.76, .18), (1.06, 0), (.76, -.18), (.84, -.30), (.62, -.30), (.60, -.52), (.40, -.34), (.22, -.52), (.24, -.28), (.06, -.34), (.16, -.06), (0, -.03)]
FISH = curve([(0, .02), (-.16, .16), (-.14, 0), (-.16, -.16), (0, -.02), (.22, -.15), (.45, -.17), (.70, -.10), (.80, 0), (.70, .10), (.52, .16), (.44, .26), (.34, .16), (.22, .13)], 4)
BUTTERFLY = curve([(0, .03), (.10, .12), (.34, .52), (.60, .50), (.56, .26), (.36, .12), (.10, .04), (.32, -.04), (.38, -.22), (.26, -.38), (.12, -.30), (.02, -.08)], 5)
BAT = [(0, .05), (.10, .42), (.40, .52), (.74, .46), (1.05, .20), (.86, .16), (.78, -.08), (.62, .02), (.48, -.22), (.36, -.04), (.18, -.26), (.12, -.08), (0, -.10)]
crescent = lambda r=1., d=.45, k=.86, n=26: [(cos(a) * r, sin(a) * r) for a in [lerp(-2.35, 2.35, i / n) for i in range(n + 1)]] + [(-d * r + cos(a) * r * k + .12 * r, sin(a) * r * k) for a in [lerp(1.9, -1.9, i / n) for i in range(n + 1)]]
gear = lambda n, r, q: [p for i in range(n) for p in [(cos(TAU * (i + f) / n) * k, sin(TAU * (i + f) / n) * k) for f, k in ((0, q), (.14, r), (.44, r), (.58, q))]]
line = lambda L, bend=0.: (lambda t: (L * t, -bend * t * t * L))
point = lambda t, k=8., p=.6: min(1., (1 - t) * k) ** p
H, G, X, B, S = {}, {}, {}, {}, {}  # heads, hilts and guards, pendants and extras, back pieces, sheaths


def piece(table, back=False):
    def reg(f):
        def make(*a):
            m = Forge(back); f(m, *a); return m
        table[f.__name__.rstrip("_")] = make; return f
    return reg


# ---------- blades: base at 0, about .70 long ----------
def collar_(m, w=.018):
    m.turn([(-.003, w * .8), (0, w * 1.02), (.022, w * .98), (.025, w * .7)], "3", 16, squash=.42)


head = piece(H)


@head
def moonblade(m): collar_(m); m.blade(line(.72, .09), lambda t: .015 * point(t, 9), lambda t: .015 * (1 - .2 * t))
@head
def straight(m): collar_(m, .017); m.blade(line(.70), lambda t: .015 * min(1, max(0, (1 - t) * 14)), lambda t: .014, temper=5)
@head
def jian(m): collar_(m, .019); m.blade(line(.72), lambda t: .018 * point(t, 9), lambda t: .018 * point(t, 9), .010, double=True, temper=0); m.rod([(.03, 0, .0046), (.52, 0, .0036)], .0022, "7"); m.rod([(.03, 0, -.0046), (.52, 0, -.0036)], .0022, "7")
@head
def sabre(m): collar_(m); m.blade(line(.70, .20), lambda t: (.015 + .016 * smooth((t - .45) / .3)) * point(t, 5), lambda t: .013)
@head
def flamberge(m): collar_(m, .022); m.blade(lambda t: (.72 * t, .012 * sin(t * 30) * (1 - t * .5)), lambda t: .021 * point(t, 7), lambda t: .021 * point(t, 7), .010, 96, True, temper=0)
@head
def sawback(m): collar_(m, .020); m.blade(line(.70, .05), lambda t: .018 * point(t, 8), lambda t: .012 + .013 * (1 - (t * 16) % 1) * (.04 < t < .92), N=128)
@head
def leafsword(m): collar_(m); m.blade(line(.66), lambda t: (.012 + .024 * sin(PI * min(1, t * 1.05)) ** 2) * point(t, 5), lambda t: (.012 + .024 * sin(PI * min(1, t * 1.05)) ** 2) * point(t, 5), .012, double=True, temper=0); m.rod([(.02, 0, .006), (.60, 0, .002)], .003, "3"); m.rod([(.02, 0, -.006), (.60, 0, -.002)], .003, "3")
@head
def cleaver(m):
    collar_(m, .020); m.cut([(.0, -.022), (.05, -.034), (.58, -.050), (.66, -.030), (.655, .055), (.60, .078), (.10, .066), (.05, .026), (0, .022)], .009, bev=.012)
    for x in (.10, .17, .24): m.bead(x, -.012, 0, (.010, .010, .0055), "3")
@head
def ringdao(m):
    collar_(m, .020); m.blade(line(.66, .06), lambda t: (.020 + .036 * smooth(t * 1.3)) * (1 if t < .82 else ((1 - t) / .18) ** .6), lambda t: .018 + .006 * t, .010)
    for i in range(6):
        t = .20 + i * .115; x, y = .66 * t, -.06 * t * t * .66 - .018 - .010; m.rod([(x + cos(q) * .014, y - .004 + sin(q) * .014, 0) for q in [TAU * k / 14 for k in range(14)]], .0026, "3", 6, True)
@head
def hooktip(m): collar_(m); m.blade(lambda t: (.62 * min(t / .72, 1) + .075 * sin(max(0, t - .72) / .28 * PI * .95), -.095 * (1 - cos(max(0, t - .72) / .28 * PI * .95)) * .55), lambda t: .015 * point(t, 9), lambda t: .013 * point(t, 9), N=72)
@head
def needle(m): m.turn([(0, .013), (.03, .015), (.05, .010), (.40, .008), (.70, .0008)], ["3", "3", "1", "2"], 10)
@head
def drill(m):
    m.turn([(0, .018), (.04, .021), (.05, .016), (.66, .0008)], ["3", "3", "8"], 14)
    for p in range(3): m.rod([(.05 + .60 * t, cos(t * 26 + p * TAU / 3) * .019 * (1 - t) ** .8, sin(t * 26 + p * TAU / 3) * .019 * (1 - t) ** .8) for t in [i / 100 for i in range(100)]], lambda t: .0060 * (1 - t * .85), "2", 6)
@head
def broken(m): collar_(m, .022); m.cut([(0, -.020), (.40, -.026), (.43, -.020), (.455, -.028), (.50, -.006), (.475, .004), (.515, .020), (.44, .024), (.42, .036), (.34, .031), (.30, .024), (.26, .034), (0, .024)], .010, bev=.009); m.cut(moved([(0, -.012), (.05, -.004), (.03, .016)], .535, .004), .007); m.cut(moved([(0, -.008), (.030, .002), (.004, .010)], .590, -.010), .006); m.rod([(.05, .004, .0052), (.20, -.004, .0052), (.28, .008, .0052), (.42, -.002, .0052)], .0020, "7", 5); m.rod([(.05, .004, -.0052), (.20, -.004, -.0052), (.28, .008, -.0052), (.42, -.002, -.0052)], .0020, "7", 5)
@head
def twintine(m):
    collar_(m, .022)
    for s in (1, -1): m.blade(lambda t, s=s: (.70 * t, s * (.004 + .019 * smooth(t * 4))), lambda t, s=s: (.011 if s > 0 else .005) * point(t, 6), lambda t, s=s: (.005 if s > 0 else .011) * point(t, 6), .007, double=True, temper=0)
    m.bead(.12, 0, 0, .009, "7")
@head
def plume(m):
    m.cut(moved([(x, y * 1.0) for x, y in curve(FEATHER, 3)], 0, 0, .68), .007, bev=.006); m.rod([(0, 0, 0), (.30, .010, 0), (.64, 0, 0)], lambda t: .0062 * (1 - .7 * t), "3", 8)
@head
def boneblade(m):
    m.turn([(0, .017), (.02, .022), (.06, .014), (.42, .012), (.58, .010), (.70, .001)], "1", 12, squash=.7)
    for i in range(9): x = .08 + i * .060; m.spike(m.P(x, .006, 0), m.P(x + .034, .050 - i * .0028, 0), .013, "staff", "2", thick=.6)
@head
def lightning(m): collar_(m); m.cut([(0, -.016), (.22, -.040), (.20, -.012), (.42, -.034), (.40, -.006), (.72, -.012), (.38, .030), (.40, .006), (.18, .032), (.20, .010), (0, .016)], .010, face="1", rim="7", bev=.006)
@head
def shinai(m):
    for k in range(4): a = TAU * k / 4 + .4; m.rod([(0, cos(a) * .010, sin(a) * .010), (.35, cos(a) * .011, sin(a) * .011), (.70, cos(a) * .007, sin(a) * .007)], .0092, "4", 8)
    for x in (.16, .36, .52): m.band(x, .0195, "5", .014)
    m.turn([(.66, .017), (.70, .018), (.715, .010)], "6", 14)
@head
def bokken(m): m.blade(line(.70, .06), lambda t: .016 * point(t, 10), lambda t: .014, .024, cols=("4", "4", "4")); m.band(.0, .020, "5", .03)
@head
def shard(m):
    m.cut([(0, -.018), (.12, -.036), (.34, -.030), (.52, -.040), (.72, .004), (.44, .040), (.22, .030), (.08, .040), (0, .018)], .024, face="1", rim="2", side="7", bev=.016)
    m.cut(moved([(0, -.01), (.12, -.022), (.16, .004), (.06, .014)], .04, .036, 1, .6), .014, face="7", bev=.006); m.cut(moved([(0, -.01), (.10, -.018), (.13, .004), (.05, .012)], .16, -.028, 1, -.5), .012, face="7", bev=.006)
@head
def talisman(m):
    m.rod([(0, 0, 0), (.66, 0, 0)], .005, "4")
    for i in range(10):
        x = .02 + i * .062; s = 1 if i % 2 else -1; m.cut(moved([(0, -.017), (.085, -.017), (.085, .017), (0, .017)], x, .004 * s, 1, .16 * s), .003, face="6", rim="6", side="6", bev=.002, z=.004 * s); m.rod([(x + .018, 0, .0062 * s), (x + .066, .008 * s, .0062 * s)], .0018, "7", 5)
@head
def wavecut(m): collar_(m, .020); m.blade(line(.70, .06), lambda t: (.020 + .010 * abs(sin(t * 15))) * point(t, 7), lambda t: .014, N=110)
@head
def shears(m): m.blade(lambda t: (.64 * t, .020 * sin(t * PI)), lambda t: .028 * (1 - t) ** .5, lambda t: .004); m.hoop(polar(lambda a: .040, 28), polar(lambda a: .026, 28), .012, "1", "2", c=(-.004, -.044)); m.bead(.03, -.004, 0, .013, "3")
@head
def tigerclaw(m):
    collar_(m, .022)
    for i, y in enumerate((-.030, 0, .030)): m.blade(lambda t, y=y: (.06 + .46 * t - abs(y) * .5, y + .05 * t * t), lambda t: .009 * (1 - t) ** .5, lambda t: .009 * (1 - t) ** .5, .008, 24, True, temper=0)
    m.block((.045, 0, 0), (.05, .09, .024), "3")
@head
def thornvine(m):
    pts = [(.70 * t, .020 * sin(t * 14) * (1 - t), .010 * cos(t * 14) * (1 - t)) for t in [i / 60 for i in range(61)]]; m.rod(pts, lambda t: .013 * (1 - t) ** .7 + .001, "1", 9)
    for i in range(4, 52, 5): x, y, z = pts[i]; s = 1 if i % 2 else -1; m.spike(m.P(x, y, z), m.P(x + .030, y + s * .040, z), .0085, "staff", "2")
    for i in (10, 26, 40): x, y, z = pts[i]; m.cut(moved(LEAF, x, y, .085, 1.1 if i % 20 else -1.0), .004, face="6", rim="6", side="6")
@head
def keysword(m): m.rod([(0, 0, 0), (.62, 0, 0)], .0115, "1", 12); m.band(.02, .013); m.band(.30, .013); m.cut([(.50, .008), (.50, .085), (.53, .085), (.53, .050), (.555, .050), (.555, .095), (.59, .095), (.59, .040), (.615, .040), (.615, .008)], .014, bev=.004); m.turn([(.62, .012), (.635, .018), (.65, .010), (.66, .002)], "3", 14)
@head
def serpent(m):
    pts = [(.70 * t, .034 * sin(t * 11) * (.35 + .65 * t), 0) for t in [i / 70 for i in range(71)]]; m.blade(lambda t: (.70 * t, .034 * sin(t * 11) * (.35 + .65 * t)), lambda t: .013 * (1 - .4 * t), lambda t: .013 * (1 - .4 * t), .014, 90, True, temper=0); x, y, _ = pts[-1]
    m.cut(moved([(0, -.014), (.03, -.026), (.085, -.010), (.090, 0), (.085, .010), (.03, .026), (0, .014)], x, y, 1, -.2), .024, bev=.008); m.bead(x + .036, y - .008, .013, .0045, "7", 10); m.bead(x + .036, y - .008, -.013, .0045, "7", 10)
@head
def windowed(m):
    collar_(m, .024); m.blade(lambda t: (.70 * t, .017), lambda t: .012 * point(t, 9), lambda t: .005, .008); m.blade(lambda t: (.62 * t, -.017), lambda t: .004, lambda t: .008, .008)
    for i in range(6): x = .06 + i * .095; m.rod([(x, -.016, 0), (x + .03, .014, 0)], .004, "3", 7)
@head
def fishspine(m):
    m.rod([(0, 0, 0), (.62, 0, 0)], lambda t: .009 * (1 - .5 * t), "1", 9)
    for i in range(10):
        x = .06 + i * .050; q = .052 * sin(PI * (i + 1.5) / 12)
        for s in (1, -1): m.rod([(x, 0, 0), (x - .012, s * q * .6, 0), (x - .034, s * q, 0)], lambda t: .0052 * (1 - .8 * t), "2", 6)
    m.cut(moved([(0, -.022), (.05, -.030), (.10, 0), (.05, .030), (0, .022)], .60, 0), .014); m.bead(.65, -.008, .008, .005, "7", 9)
@head
def goldleafed(m): collar_(m, .018); m.blade(line(.72, .07), lambda t: .016 * point(t, 8), lambda t: .014, .009); [m.cut(moved(LEAF, .05 + i * .078, -.006 - .05 * ((.05 + i * .078) / .72) ** 2, .062, .35 if i % 2 else -.35), .0125, "3", "3", "3", .002) for i in range(6)]
@head
def glassedge(m): collar_(m, .020); m.blade(line(.70, .05), lambda t: .008, lambda t: .015); m.blade(lambda t: (.70 * t, .013 - .05 * t * t * .7), lambda t: .013 * point(t, 9), lambda t: .003, .006, cols=("7", "7", "7"), temper=0)


# ---------- heavy and strange heads: base at 0 ----------
def shaft(m, L, r=.0125, col="4"):
    m.turn([(-.01, r), (L, r * 1.02)], col, 14)


@head
def kanabo(m):
    m.turn([(0, .016), (.03, .020), (.06, .018), (.20, .028), (.62, .037), (.66, .034), (.67, .020)], ["3", "3", "8", "1", "1", "3"], 8)
    for i in range(6):
        for k in range(8): a = TAU * (k + .5) / 8; r = .026 + .0018 * i; m.spike(m.P(.23 + i * .072, cos(a) * r, sin(a) * r), m.P(.23 + i * .072, cos(a) * (r + .020), sin(a) * (r + .020)), .0085, "staff", "3", thick=1)
@head
def ironhammer(m):
    shaft(m, .46); m.block((.50, 0, 0), (.115, .22, .115), "1", .16); m.block((.50, .118, 0), (.13, .030, .13), "3", .2); m.block((.50, -.118, 0), (.13, .030, .13), "3", .2); m.turn([(.555, .030), (.57, .034), (.59, .012)], "3"); m.band(.425, .014)
    for z in (.060, -.060): m.cut(moved(star(6, .034, .016), .50, 0), .006, "7", "3", "3", z=z)
@head
def mallet(m): shaft(m, .44); m.turn([(-.105, .058), (-.10, .066), (-.07, .070), (.07, .070), (.10, .066), (.105, .058)], ["3", "3", "4", "3", "3"], 26, (.48, 0, 0), "y"); [m.turn([(y, .0715), (y + .012, .0715)], "3", 26, (.48, 0, 0), "y") for y in (-.05, .038)]; m.bead(.56, 0, 0, .014, "3")
@head
def flanged(m):
    shaft(m, .42, .013, "8"); m.turn([(.40, .014), (.42, .024), (.60, .020), (.63, .012), (.66, .002)], "3")
    for k in range(6):
        a = TAU * k / 6; v = [m.vert(m.P(x, cos(a) * r, sin(a) * r), "staff") for x, r in ((.42, .018), (.46, .060), (.52, .070), (.60, .018))]; q = Vector(m.P(0, -sin(a), cos(a)) - m.P(0, 0, 0)) * .004; u = [m.vert(m.v[i] + q, "staff") for i in v]; m.face(v, "1"); m.face(u, "1"); [m.face((v[i], v[(i + 1) % 4], u[(i + 1) % 4], u[i]), "2") for i in range(4)]
@head
def morningstar(m):
    shaft(m, .46, .013); m.band(.44, .015); m.bead(.55, 0, 0, .058, "1", 22)
    for i in range(18): z = 1 - 2 * (i + .5) / 18; a = i * 2.4; r = math.sqrt(1 - z * z); d = (cos(a) * r, sin(a) * r, z); m.spike(m.P(.55 + d[0] * .05, d[1] * .05, d[2] * .05), m.P(.55 + d[0] * .098, d[1] * .098, d[2] * .098), .012, "staff", "2", thick=1)
def axe_(m, x, k=1., s=1): m.cut([(x + a * k, s * b * k) for a, b in curve([(-.022, .0), (-.030, .06), (-.085, .135), (-.030, .165), (.035, .170), (.100, .140), (.050, .06), (.035, .0)], 4)], .013, bev=.014)
@head
def axe(m): shaft(m, .56); axe_(m, .48, 1.); m.block((.485, -.018, 0), (.07, .05, .034), "8", .2); m.spike(m.P(.485, -.035, 0), m.P(.49, -.10, 0), .016, "staff", "2"); m.band(.42, .014); m.band(.545, .014)
@head
def twinaxe(m): shaft(m, .58); axe_(m, .48, 1.05); axe_(m, .48, 1.05, -1); m.bead(.485, 0, 0, (.034, .026, .022), "3"); m.spike(m.P(.55, 0, 0), m.P(.68, 0, 0), .016, "staff", "2", thick=.7)
@head
def beardaxe(m): shaft(m, .56); m.cut(curve([(.50, .012), (.56, .07), (.575, .16), (.50, .185), (.40, .175), (.33, .13), (.40, .115), (.44, .07), (.445, .012)], 5), .012, bev=.014); m.bead(.47, 0, 0, (.045, .020, .020), "3"); m.rod([(.47, .05, .0068), (.50, .10, .0068), (.47, .13, .0068)], .003, "7", 6)
@head
def warpick(m): shaft(m, .56); m.blade(lambda t: (.50 - .06 * t * t, .02 + .24 * t), lambda t: .020 * (1 - t) ** .7, lambda t: .020 * (1 - t) ** .7, .022, 24, True, temper=0); m.block((.50, -.035, 0), (.06, .07, .05), "8", .2); m.block((.50, -.075, 0), (.075, .02, .064), "3", .3); m.band(.54, .014)
@head
def rake(m):
    shaft(m, .50); m.rod([(.50, -.15, 0), (.52, 0, 0), (.50, .15, 0)], .011, "3", 10)
    for i in range(7): y = -.145 + i * .0483; m.spike(m.P(.505, y, 0), m.P(.62, y * 1.06, .02), .0095, "staff", "2", bend=V(.012, 0, 0), thick=.7)
@head
def oar(m): shaft(m, .36, .014); m.cut(half([(.30, .012), (.38, .040), (.46, .060), (.70, .064), (.74, .050), (.75, 0)]), .016, "4", "4", "4", .010); m.rod([(.42, 0, .010), (.68, 0, .009)], .005, "3"); m.rod([(.42, 0, -.010), (.68, 0, -.009)], .005, "3"); m.wrap(.18, .30, .016, "5"); m.cut(half([(.60, 0), (.60, .061), (.66, .063), (.66, 0)][1:3]), .0175, "6", "6", "6", .001)
@head
def brush(m):
    shaft(m, .44, .016); m.turn([(.40, .017), (.42, .030), (.47, .034), (.48, .030)], "3", 22)
    for i in range(30): a, r = i * 2.4, .030 * math.sqrt((i + .5) / 30); m.spike(m.P(.47, cos(a) * r, sin(a) * r), m.P(.68 + .03 * (1 - r / .03), cos(a) * r * .35 + .012, sin(a) * r * .35), .0095, "staff", "C#efe8d8" if i % 7 else "9", bend=V(sin(a) * .012, 0, -cos(a) * .012), n=5, segs=6)
    m.turn([(.60, .030), (.64, .026), (.70, .010), (.73, .001)], "7", 14)
@head
def broom(m):
    shaft(m, .42); m.wrap(.40, .46, .020, "5")
    for i in range(44): a, r = i * 2.4, math.sqrt((i + .5) / 44); m.rod([(.42, cos(a) * r * .018, sin(a) * r * .018), (.55, cos(a) * r * .045, sin(a) * r * .035), (.70 + .02 * sin(i), cos(a) * r * .085, sin(a) * r * .05)], lambda t: .0036 * (1 - .6 * t), "9" if i % 3 else "C#8a6a34", 5)
@head
def parasol(m):
    shaft(m, .62, .008); n = 16
    m.turn([(.12, .028), (.13, .034)], "3")
    for i in range(n): a = TAU * i / n; b = TAU * (i + 1) / n; q = [m.vert(m.P(x, cos(c) * r, sin(c) * r), "staff") for x, r, c in ((.62, .006, a), (.10, .046, a), (.10, .046, b), (.62, .006, b), (.14, .030, (a + b) / 2), (.56, .006, (a + b) / 2))]; c = "6" if i % 2 else "9"; m.face((q[0], q[1], q[4], q[5]), c); m.face((q[5], q[4], q[2], q[3]), c); m.rod([(.10, cos(a) * .047, sin(a) * .047), (.62, cos(a) * .008, sin(a) * .008)], .0024, "4", 5)
    m.spike(m.P(.60, 0, 0), m.P(.72, 0, 0), .011, "staff", "3", thick=1); m.wrap(.16, .20, .044, "5", thick=.003)
@head
def openparasol(m):
    shaft(m, .52, .009); n, R = 24, .27; ring = lambda r, x, z=0: [m.at(x, cos(TAU * i / n) * r, sin(TAU * i / n) * r) for i in range(n)]
    for d in (0, .004):
        L = [ring(.012, .50 + d), ring(R * .40, .47 + d), ring(R * .62, .44 + d), ring(R * .70, .425 + d), ring(R, .37 + d)]
        for j, (a, b) in enumerate(zip(L, L[1:])): [m.face((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]), "9" if j == 2 else "6") for i in range(n)]
    for i in range(0, n, 2): a = TAU * i / n; m.rod([(.366, cos(a) * R, sin(a) * R), (.50, cos(a) * .012, sin(a) * .012)], .0026, "4", 5); m.rod([(.28, cos(a) * .012, sin(a) * .012), (.42, cos(a) * R * .6, sin(a) * R * .6)], .0020, "4", 5)
    m.turn([(.49, .016), (.52, .018), (.54, .006)], "3")
@head
def lantern(m):
    shaft(m, .30); m.rod([(.28, 0, 0), (.36, 0, 0), (.42, .03, 0), (.42, .08, 0)], .007, "3"); m.turn([(-.078, .030), (-.066, .040), (-.060, .056), (.0, .066), (.060, .056), (.066, .040), (.078, .030)], ["3", "3", "7", "7", "3", "3"], 24, (.42, .175, 0), "y"); m.rod([(.42, .08, 0), (.42, .10, 0)], .004, "3")
    for i in range(6): m.turn([(-.052 + i * .0205, .0655 - abs(i - 2.5) * .003), (-.049 + i * .0205, .0655 - abs(i - 2.5) * .003)], "4", 24, (.42, .175, 0), "y")
    tassel(m, m.P(.42, .262, 0), "tailA2", "5", 1.2)
@head
def anchor(m): shaft(m, .52, .014, "1"); m.rod([(.38, .17, 0), (.46, .155, 0), (.545, .08, 0), (.57, 0, 0), (.545, -.08, 0), (.46, -.155, 0), (.38, -.17, 0)], .014, "1", 10); [m.cut(moved(half([(0, .006), (.03, .034), (.11, 0)]), .40, s * .172, 1, PI + s * .5), .016) for s in (1, -1)]; m.rod([(.10, -.11, 0), (.10, .11, 0)], .009, "3"); m.bead(.10, .115, 0, .015, "3"); m.bead(.10, -.115, 0, .015, "3")
@head
def greatbell(m): shaft(m, .28, .012); m.turn([(.27, .012), (.30, .030), (.34, .052), (.44, .060), (.52, .072), (.54, .078), (.545, .070)], ["3", "1", "1", "1", "3", "3"], 28); m.rod([(.36, 0, 0), (.55, 0, 0)], .006, "8"); m.bead(.565, 0, 0, .020, "3"); [m.bead(.39, cos(a) * .056, sin(a) * .056, .008, "3", 9) for a in [TAU * i / 12 for i in range(12)]]
@head
def standbell(m): shaft(m, .56, .012); m.turn([(.250, .070), (.255, .078), (.275, .072), (.355, .060), (.455, .052), (.495, .030), (.525, .012)], ["3", "3", "1", "1", "1", "3"], 28); m.rod([(.235, .028, 0), (.42, .010, 0)], .006, "8"); m.bead(.565, 0, 0, .020, "3"); [m.bead(.405, cos(a) * .056, sin(a) * .056, .008, "3", 9) for a in [TAU * i / 12 for i in range(12)]]
@head
def trident(m):
    m.turn([(0, .016), (.03, .022), (.06, .014)], "3"); m.blade(line(.36), lambda t: .016 * point(t, 3), lambda t: .016 * point(t, 3), .012, double=True, temper=0)
    for s in (1, -1): m.blade(lambda t, s=s: (.055 + .26 * t ** 1.4, s * .105 * sin(min(1, t * 1.8) * PI / 2)), lambda t: .012 * point(t, 4), lambda t: .012 * point(t, 4), .010, 32, True, temper=0)
@head
def sasumata(m):
    m.turn([(0, .016), (.03, .022), (.06, .014)], "3"); pts = [(.20 + .15 * -cos(a), .15 * sin(a), 0) for a in [lerp(-2.0, 2.0, i / 30) for i in range(31)]]; m.rod(pts, .010, "1", 9); [m.spike(m.P(*pts[i]), m.P(pts[i][0] + .01, pts[i][1] * 1.26, 0), .008, "staff", "2") for i in (3, 8, 13, 17, 22, 27)]
@head
def moonspade(m): m.turn([(0, .016), (.03, .024), (.05, .014), (.14, .014)], "3"); m.cut(moved(crescent(.135, .45), .22, 0, 1, PI), .011, bev=.010); m.bead(.10, 0, 0, .022, "7")
@head
def sundisc(m): m.turn([(0, .016), (.04, .020)], "3"); m.cut(moved(star(16, .15, .108), .17, 0), .010, bev=.006); m.cut(moved(polar(lambda a: .075, 40), .17, 0), .020, "3", "3", "3", .008); m.bead(.17, 0, 0, (.034, .034, .016), "7", 20)
@head
def crystals(m):
    m.turn([(0, .018), (.04, .034), (.06, .030)], "3")
    for i, (a, L, r) in enumerate(((0, .28, .028), (.45, .19, .020), (-.42, .20, .021), (.9, .12, .015), (-.85, .13, .015))): c, s = cos(a), sin(a); p = lambda q, y=0, z=0: m.P(.04 + c * q - s * y, s * q + c * y, z); R = [[m.vert(p(q, cos(TAU * k / 6) * w, sin(TAU * k / 6) * w), "staff") for k in range(6)] for q, w in ((0, r * .7), (L * .7, r), (L, .001))]; [m.face((u[k], u[(k + 1) % 6], v[(k + 1) % 6], v[k]), "7" if k % 2 else "1") for u, v in zip(R, R[1:]) for k in range(6)]
@head
def lotusbud(m):
    m.turn([(0, .014), (.03, .030), (.05, .034)], "3"); m.bead(.13, 0, 0, (.050, .034, .034), "7", 18)
    for r, n, L, o in ((.030, 6, .20, 0), (.036, 7, .14, .4)):
        for k in range(n): a = TAU * k / n + o; m.spike(m.P(.045, cos(a) * r, sin(a) * r), m.P(.045 + L, cos(a) * r * (1.0 if o == 0 else 2.6), sin(a) * r * (1.0 if o == 0 else 2.6)), .026, "staff", "6" if o == 0 else "9", bend=V(sin(a) * .028, 0, -cos(a) * .028), thick=.25, n=8, segs=8, hint=V(cos(a), 0, sin(a)))
@head
def crane(m):
    m.turn([(0, .016), (.05, .020), (.06, .012)], "3"); m.rod([(.05, 0, 0), (.14, .02, 0), (.18, -.03, 0), (.25, -.03, 0), (.28, .02, 0)], lambda t: .022 * (1 - .55 * t), "1", 12); m.spike(m.P(.28, .015, 0), m.P(.275, .11, 0), .011, "staff", "3"); m.bead(.30, .000, 0, (.010, .014, .010), "7")
    for s in (1, -1): [m.cut(moved(LEAF, .10 + i * .014, 0, .17 - i * .025, s * (1.9 - i * .32)), .006, "2", "1", "1", z=s * .012) for i in range(4)]
@head
def carp(m): m.turn([(0, .016), (.04, .020)], "3"); m.cut(moved(FISH, .12, 0, .32), .036, "1", "1", "2", .016); [m.bead(.12 + .32 * .66, .012, z, .010, "7", 12) for z in (.017, -.017)]; [m.rod([(.20 + i * .032, -.030, z), (.212 + i * .032, 0, z * 1.1), (.20 + i * .032, .030, z)], .0024, "3", 5) for i in range(4) for z in (.018, -.018)]
@head
def pennant(m):
    m.spike(m.P(-.02, 0, 0), m.P(.26, 0, 0), .020, "staff", "2", thick=.5); m.turn([(-.03, .016), (0, .024), (.02, .016)], "3")
    for s, L in ((0, 1.), (1, .8)): m.strip([(m.P(-.05 - .05 * s, .02 + .042 * i, .004 * s + .010 * sin(i * 1.2 + s)), V(1, 0, 0), .040 - .0032 * i, "tailA2") for i in range(round(9 * L))], .04, "tailA2", "6" if s == 0 else "9", thick=.0016)
@head
def firebasket(m):
    m.turn([(0, .016), (.03, .024)], "3"); [m.rod([(.02, cos(a) * .018, sin(a) * .018), (.07, cos(a) * .062, sin(a) * .062), (.16, cos(a) * .070, sin(a) * .070)], .0055, "8", 7) for a in [TAU * i / 8 for i in range(8)]]; [m.rod([(x, cos(a) * r, sin(a) * r) for a in [TAU * i / 26 for i in range(26)]], .0055, "3", 7, True) for x, r in ((.075, .064), (.155, .071))]
    for i in range(9): a = i * 2.4; r = .030 * math.sqrt(i / 9); m.spike(m.P(.07, cos(a) * r, sin(a) * r), m.P(.30 - r * 3.4, cos(a) * r * .5, sin(a) * r * .5), .026 - r * .2, "staff", "7", bend=V(sin(a * 2) * .02, 0, cos(a * 2) * .02), thick=1, n=8, segs=8)
@head
def wheel(m):
    m.turn([(0, .016), (.03, .020)], "3"); m.hoop(moved(polar(lambda a: .125, 48), .16), moved(polar(lambda a: .100, 48), .16), .020, "1", "2"); m.turn([(-.018, .020), (-.012, .028), (.012, .028), (.018, .020)], "3", 20, (.16, 0, 0), "z")
    for k in range(8): a = TAU * k / 8; m.rod([(.16 + cos(a) * .024, sin(a) * .024, 0), (.16 + cos(a) * .102, sin(a) * .102, 0)], .0062, "3", 8); m.spike(m.P(.16 + cos(a) * .120, sin(a) * .120, 0), m.P(.16 + cos(a) * .172, sin(a) * .172, 0), .013, "staff", "2")
@head
def hornhead(m): m.turn([(0, .018), (.04, .030), (.09, .032), (.13, .020), (.17, .004)], ["3", "1", "1", "1"], 16); [m.rod([(.07, s * .02, 0), (.09, s * .09, 0), (.17, s * .125, 0), (.25, s * .095, 0)], lambda t: .017 * (1 - t) ** .8 + .001, "2", 10) for s in (1, -1)]; [m.bead(.10, s * .012, .026, .0055, "7", 9) for s in (1, -1)]
@head
def tanuki(m): m.turn([(0, .016), (.03, .022)], "3"); [m.turn([(-.030, .062), (-.024, .070), (.024, .070), (.030, .062)], ["3", "4", "3"], 30, (.12, 0, 0), "z")]; [m.turn([(z, .060), (z + .001, .058)], "9", 30, (.12, 0, 0), "z") for z in (.030, -.031)]; [m.cut(moved(star(5, .030, .014), .12, 0), .003, "6", "6", "6", .001, z=z) for z in (.033, -.033)]; [m.rod([(.12, s * .068, 0), (.15, s * .10, 0)], .004, "5") for s in (1, -1)]; [m.bead(.155, s * .108, 0, .014, "3") for s in (1, -1)]
@head
def cometball(m): m.turn([(0, .014), (.03, .024), (.05, .016)], "3"); m.bead(.13, 0, 0, .052, "7", 26); [m.rod([(.13 + cos(q) * .082 * cos(k), sin(q) * .082, cos(q) * .082 * sin(k)) for q in [TAU * i / 40 for i in range(40)]], .0042, "3", 7, True) for k in (0, 1.05, 2.1)]


# ---------- scythes: base at 0, the blade reaches down along y ----------
def sickle_(m, L=.62, w=.052, reach=.10, sag=.32, s=1, k=0., th=.011, jag=0., x0=0.):
    m.blade(lambda t: (x0 + reach * sin(t * 1.5) - sag * t * t, s * (L * sin(t * 1.5) + k)), (lambda t: w * .30 * (1 - t) ** .6) if s < 0 else (lambda t: w * .55 * (1 - t) ** .6 + jag * max(0, sin(t * 40)) ** 4 * (1 - t)), (lambda t: w * .30 * (1 - t) ** .6) if s > 0 else (lambda t: w * .55 * (1 - t) ** .6), th, 64)


def socket(m): m.turn([(-.06, .017), (-.055, .024), (.03, .028), (.045, .020), (.05, .006)], ["3", "8", "3", "3"], 18)
@head
def reaper(m): socket(m); sickle_(m)
@head
def twinreaper(m): socket(m); sickle_(m, .46); sickle_(m, .46, s=-1); m.bead(0, 0, 0, .034, "7", 18)
@head
def toothscythe(m): socket(m); sickle_(m, .58, .058); [m.spike(m.P(.10 * sin(t * 1.5) - .32 * t * t + .024, .58 * sin(t * 1.5), 0), m.P(.10 * sin(t * 1.5) - .32 * t * t + .078, .58 * sin(t * 1.5) + .03, 0), .013 * (1 - t * .5), "staff", "2") for t in [.12 + i * .11 for i in range(7)]]
@head
def wingscythe(m): socket(m); [m.cut(moved(curve(FEATHER, 3), .02 - i * .022, .01, .60 - i * .085, 1.60 + i * .16), .007 + .001 * i, "1" if i % 2 else "8", "2", z=.005 * i) for i in range(5)]
@head
def ricesickle(m): socket(m); sickle_(m, .40, .040, .20, .34)
@head
def tidescythe(m): socket(m); m.cut(curve([(.045, .01), (.09, .16), (.075, .32), (.0, .46), (-.16, .56), (-.06, .42), (-.075, .36), (-.02, .30), (-.05, .25), (.01, .20), (-.025, .14), (-.03, .01)], 5), .011, bev=.012); m.bead(0, 0, 0, .030, "7", 16)
@head
def gravehook(m): socket(m); m.blade(lambda t: (.10 * sin(t * PI * .9) + .02, .34 * t + .10 * sin(t * 3)), lambda t: .024 * (1 - t) ** .5, lambda t: .024 * (1 - t) ** .5, .014, 40, True, temper=0); m.blade(lambda t: (.02 + .10 * t, -.14 * t), lambda t: .018 * (1 - t) ** .5, lambda t: .018 * (1 - t) ** .5, .012, 20, True, temper=0); m.spike(m.P(.03, 0, 0), m.P(.20, 0, 0), .017, "staff", "2")
@head
def bonescythe(m): socket(m); m.rod([(.02, 0, 0), (.08, .16, 0), (.06, .34, 0), (-.06, .50, 0), (-.20, .58, 0)], lambda t: .022 * (1 - t) ** .6 + .001, "1", 10); [m.rod([(p[0], p[1], 0), (p[0] - .05, p[1] + .004, 0), (p[0] - .095, p[1] + .03, 0)], lambda t: .009 * (1 - t) + .0008, "2", 7) for p in ((.055, .08), (.078, .16), (.080, .24), (.062, .33), (.015, .42))]; m.bead(.02, 0, 0, (.040, .040, .032), "1", 16); [m.bead(.030, .012 * s, .026, .008, "7", 9) for s in (1, -1)]
@head
def moonscythe(m): socket(m); m.cut(moved(crescent(.25, .42), .02, .20, 1, -PI * .5 + .5), .011, bev=.012); m.rod([(.02, 0, 0), (.02, .03, 0)], .014, "3")
@head
def maplescythe(m): socket(m); sickle_(m, .50, .034); [m.cut(moved(MAPLE, .07 * sin(t * 2) - .30 * t * t + .02, .52 * sin(t * 1.5), .16 - .06 * t, 1.0 + t), .008, "6", "2", "3", z=.010 * (-1) ** i) for i, t in enumerate((.10, .32, .54, .74))]


# ---------- fans: base at 0, the whole fan ----------
def leaf_(m, outline, ribs, r0=.05, col="6", rim="3", th=.006):
    m.cut(outline, th, col, rim, rim, .006); m.turn([(-.02, .012), (0, .016), (.06, .010)], "3")
    for x, y in ribs: m.rod([(.0, 0, .0045), (x * .5, y * .5, .0052), (x, y, .0045)], lambda t: .0042 * (1 - .5 * t), "4", 6); m.rod([(.0, 0, -.0045), (x * .5, y * .5, -.0052), (x, y, -.0045)], lambda t: .0042 * (1 - .5 * t), "4", 6)
spread = lambda n, a, r: [(cos(lerp(-a, a, i / (n - 1))) * r, sin(lerp(-a, a, i / (n - 1))) * r) for i in range(n)]
@head
def roundfan(m): leaf_(m, moved(polar(lambda a: .17 * (1 + .04 * cos(2 * a)), 60), .23), [(x + .03, y) for x, y in spread(11, .8, .33)]); m.cut(moved(polar(lambda a: .062, 36), .25, .02), .009, "9", "9", "9", .002)
@head
def maplefan(m): leaf_(m, moved(MAPLE, .04, 0, .36), [(.40, 0), (.24, .17), (.24, -.17), (.32, .10), (.32, -.10), (.12, .17), (.12, -.17)])
@head
def featherfan(m): m.turn([(-.02, .012), (0, .016), (.05, .022), (.07, .012)], "3"); [m.cut(moved(curve(FEATHER, 3), .04, 0, .36 - .05 * abs(i - 4) / 4, (i - 4) * .27), .004, "6" if i % 2 else "9", "9" if i % 2 else "6", "9", .010, z=.0035 * (i - 4)) for i in range(9)]; m.cut(moved(CLOUD, .06, 0, .045), .040, "3", "3", "3", .008); m.bead(.06, 0, .020, .012, "7"); m.bead(.06, 0, -.020, .012, "7")
@head
def batfan(m): leaf_(m, half([(.03, .012), (.10, .16), (.20, .27), (.23, .20), (.31, .20), (.315, .12), (.40, .10), (.375, .03), (.44, 0)]), [(.20, .25), (.20, -.25), (.31, .19), (.31, -.19), (.39, .10), (.39, -.10), (.43, 0)])
@head
def bladefan(m): m.turn([(-.012, .020), (-.006, .026), (.006, .026), (.012, .020)], "3", 20, (.02, 0, 0), "z"); [m.cut(moved(half([(.02, .010), (.10, .020), (.30, .026), (.36, .012), (.42, 0)]), 0, 0, 1, (i - 4) * .29), .0045, "1", "2", "8", .005, z=.0042 * (i - 4)) for i in range(9)]; m.rod([(.24 * cos(a), .24 * sin(a), .010 * sin(a * 16)) for a in [lerp(-1.16, 1.16, i / 40) for i in range(41)]], .003, "5", 5)
@head
def lotusleaf(m): leaf_(m, moved(polar(lambda a: .19 * (1 + .05 * cos(9 * a)) * (1 - .55 * math.exp(-((a - PI) / .25) ** 2)), 90), .24), [(.24 + cos(a) * .17, sin(a) * .17) for a in [lerp(-2.3, 2.3, i / 8) for i in range(9)]]); m.bead(.24, 0, .006, (.022, .022, .008), "7")
@head
def butterflyfan(m): [m.cut(moved(BUTTERFLY if s > 0 else flip(BUTTERFLY), .16, 0, .42, s * -.0), .006, "6", "3", "3", .008) for s in (1, -1)]; m.rod([(0, 0, 0), (.10, 0, 0), (.30, 0, 0)], lambda t: .012 * (1 - .3 * t), "4", 10); [m.rod([(.30, 0, 0), (.36, s * .03, 0), (.40, s * .07, 0)], .003, "3") for s in (1, -1)]; [m.cut(moved(polar(lambda a: .030, 24), .33, s * .14), .009, "7", "9", "9", .004) for s in (1, -1)]
@head
def wavefan(m): leaf_(m, curve([(.02, -.01), (.10, -.18), (.24, -.27), (.36, -.24), (.33, -.17), (.27, -.18), (.30, -.10), (.42, -.06), (.44, .02), (.36, .03), (.38, .12), (.36, .20), (.29, .17), (.26, .26), (.14, .20), (.02, .01)], 5), [(.24, -.24), (.32, -.12), (.40, -.02), (.34, .12), (.24, .22)])
@head
def palmfan(m): m.turn([(-.02, .012), (.04, .014)], "3"); [m.cut(moved(half([(0, .004), (.10, .020), (.26, .020), (.40 - .05 * abs(i - 5) / 5, 0)]), .02, 0, 1, (i - 5) * .24), .005, "6" if i % 2 else "9", "9", "9", .004, z=.0030 * (-1) ** i) for i in range(11)]
@head
def mooncrescentfan(m): m.cut(moved(crescent(.22, .40), .16, 0, 1, 0), .008, "1", "2", "8", .010); leaf_(m, [(.04 + x, y) for x, y in spread(24, 1.15, .22)] + [(.03, .012), (.03, -.012)][::-1][:2], spread(7, 1.0, .24))


# ---------- hilts and guards ----------
hilt = piece(G)


@hilt
def hilt_silk(m): handle(m, GRIP, FWD, V(0, 0, -1), "staff", .25, cord="5", fit="3")
@hilt
def hilt_long(m): handle(m, GRIP, FWD, V(0, 0, -1), "staff", .36, .0168, .0128, cord="5", fit="3", turns=11)
@hilt
def hilt_leather(m): m.turn([(-.155, .012), (-.150, .018), (-.135, .0145), (.08, .0135), (.095, .016)], ["3", "3", "4", "3"], 16, squash=.8); m.wrap(-.130, .080, .0145, "5", .0095, .0050)
@hilt
def hilt_cane(m): m.turn([(-.16, .012), (-.155, .017), (.09, .0155), (.095, .012)], "4", 14); [m.band(x, .0150, "3", .010) for x in (-.155, -.09, -.02, .05, .085)]
@hilt
def hilt_chain(m): m.turn([(-.155, .010), (-.145, .0175), (-.13, .0125), (.08, .0125), (.095, .0165)], ["3", "3", "8", "3"], 12); m.wrap(-.125, .078, .0135, "3", .016, .0036); m.rod([(-.170 + cos(q) * .018, sin(q) * .018, 0) for q in [TAU * k / 18 for k in range(18)]], .0040, "3", 7, True)
@hilt
def hilt_dagger(m): m.turn([(-.062, .0075), (-.058, .0095), (.050, .0088), (.066, .010)], "8", 14); m.wrap(-.054, .046, .0096, "5"); m.rod([(-.077 + cos(q) * .015, sin(q) * .015, 0) for q in [TAU * k / 18 for k in range(18)]], .0036, "3", 7, True); m.turn([(.050, .011), (.058, .020), (.066, .012)], "3", 16, squash=.5)
@hilt
def hilt_fan(m): m.turn([(-.090, .010), (-.085, .0145), (-.02, .0140), (.035, .0125)], ["3", "4", "4"], 14, squash=.8); m.wrap(-.072, .010, .0145, "5"); m.rod([(-.098 + cos(q) * .0095, sin(q) * .0095, 0) for q in [TAU * k / 14 for k in range(14)]], .0026, "3", 6, True)
def pole_(m, r=.0150, x0=-.72, x1=.80): m.turn([(x0, r * .8), (x0 + .02, r * 1.08), (0, r), (x1, r * 1.05)], "4", 16)
@hilt
def pole_ring(m): pole_(m); [m.band(x, .0165, "3", .032) for x in (-.72, -.58, -.16, .13, .56, .74)]; m.wrap(-.115, .125, .0165, "5")
@hilt
def pole_bamboo(m): pole_(m, .0145); [m.turn([(x, .0150), (x + .004, .0185), (x + .008, .0150)], "4:.7", 14) for x in [-.60 + i * .165 for i in range(9)]]; m.wrap(-.10, .10, .0160, "5"); [m.cut(moved(LEAF, .62, 0, .16, s), .003, "6", "6", "6") for s in (.6, -.7)]
@hilt
def pole_spiral(m): pole_(m); [m.rod([(lerp(a, b, t), cos(s * t * 22) * .0158, sin(s * t * 22) * .0158) for t in [i / 90 for i in range(91)]], .0026, "3", 5) for a, b in ((-.68, -.13), (.13, .74)) for s in (1, -1)]; m.wrap(-.115, .115, .0165, "5"); m.band(.74, .017)
@hilt
def pole_branch(m): m.rod([(-.72, .01, 0), (-.40, -.014, .008), (-.05, .0, 0), (.25, .012, -.006), (.55, -.008, .006), (.80, 0, 0)], lambda t: .0160 + .0022 * sin(t * 21), "4", 12); m.wrap(-.11, .11, .0170, "5"); [m.rod([(x, 0, 0), (x + .05, y, .01), (x + .09, y * 1.5, 0)], lambda t: .008 * (1 - .8 * t), "4", 7) for x, y in ((.46, .035), (.60, -.03), (-.45, -.03))]
@hilt
def pole_iron(m): pole_(m, .0135); [m.turn([(x, .0135), (x + .012, .021), (x + .03, .0135)], "3", 6) for x in (-.70, -.46, -.20, .14, .40, .70)]; m.wrap(-.16, .14, .0150, "5", .0095, .0048)
@hilt
def guard_lobed(m): guard_plate(m, GRIP, FWD, V(0, 0, -1), "staff", .040, col="8", rim="3")
def disc_(m, outline, th=.009):  # a guard stands across the weapon
    n = len(outline); R = [[m.at(x, y * k, z * k) for y, z in outline] for x, k in ((-th * .5, .92), (-th * .25, 1), (th * .25, 1), (th * .5, .92))]
    for a, b, c in zip(R, R[1:], ("3", "3", "3")): [m.face((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]), c) for i in range(n)]
    for x, s in ((-th * .5, -1), (th * .5, 1)): q = m.at(x + s * .002, 0, 0); r = R[0 if s < 0 else -1]; [m.face((r[i], r[(i + 1) % n], q), "8") for i in range(n)]
@hilt
def guard_square(m): disc_(m, [(y * .036, z * .031) for y, z in ((1, .7), (.7, 1), (-.7, 1), (-1, .7), (-1, -.7), (-.7, -1), (.7, -1), (1, -.7))])
@hilt
def guard_petal(m): disc_(m, [(y * .042, z * .038) for y, z in polar(lambda a: .72 + .28 * abs(cos(2.5 * a)), 60)])
@hilt
def guard_star(m): disc_(m, [(y, z * .8) for y, z in star(6, .052, .026)])
@hilt
def guard_cross(m): m.rod([(.012, -.085, 0), (0, -.05, 0), (0, .05, 0), (.012, .085, 0)], .0085, "3", 10); [m.bead(.014, s * .090, 0, .013, "3") for s in (1, -1)]; m.bead(0, 0, 0, (.016, .024, .018), "8")
@hilt
def guard_horn(m): m.bead(0, 0, 0, (.014, .026, .018), "8"); [m.rod([(0, s * .012, 0), (.006, s * .05, 0), (.055, s * .085, 0)], lambda t: .010 * (1 - t) ** .7 + .001, "3", 9) for s in (1, -1)]
@hilt
def guard_wing(m): m.bead(0, 0, 0, (.014, .022, .016), "7"); [m.cut(moved(FEATHER, .0, s * .008, .11 - .02 * i, s * (1.35 - .32 * i)), .006, "3", "3", "3", .003, z=.003 * i) for s in (1, -1) for i in range(3)]
@hilt
def guard_curl(m): m.bead(0, 0, 0, (.014, .022, .016), "8"); [m.rod([(.004, s * .015, 0), (-.004, s * .045, 0), (.022, s * .066, 0), (.040, s * .050, 0), (.026, s * .038, 0)], lambda t: .0078 * (1 - .5 * t), "3", 9) for s in (1, -1)]
@hilt
def guard_moon(m): m.cut(moved(crescent(.052, .4), .012, 0, 1, PI), .014, "3", "3", "8", .005); m.bead(-.004, 0, 0, .016, "8")
@hilt
def guard_skirt(m): m.turn([(-.012, .012), (-.004, .040), (.004, .043), (.010, .030), (.016, .016)], ["3", "8", "3", "3"], 12, squash=.8)


# ---------- pendants: hang from the end of the handle, base at 0 ----------
extra = piece(X)


@extra
def hang_tassel(m): cord_end(m, m.P(0, .004, 0), LOOSE, "5", L=.050, r=.0034, s=1.0, cap="3")
@extra
def hang_twin(m): [cord_end(m, m.P(0, .004, s * .010), LOOSE, "5" if s > 0 else "6", L=.055 + .02 * s, r=.0034, s=.95, cap="3") for s in (1, -1)]
@extra
def hang_charm(m): charm(m, m.P(0, .004, 0), V(1, 0, 0), LOOSE, L=.115, width=.030, seed=5, curl=.010)
@extra
def hang_bells(m): [m.rod([(0, .004, 0), (.004 * i, .03 + .022 * i, .006 * i)], .0022, "5", 5, w=LOOSE) or m.ball(m.P(.004 * i, .036 + .022 * i, .006 * i), (.0115,) * 3, LOOSE, "3", n=14, m=9) for i in (-1, 0, 1)]
@extra
def hang_beads(m): [m.ball(m.P(0, .010 + i * .014, 0), (.0075,) * 3, LOOSE, "7" if i == 3 else "4", n=12, m=8) for i in range(7)]; tassel(m, m.P(0, .108, 0), LOOSE, "5", .9, "3")
@extra
def hang_chain(m): chain(m, [(m.P(0, .004 + i * .018, 0), LOOSE) for i in range(7)], .0062, "3"); m.ball(m.P(0, .125, 0), (.012,) * 3, LOOSE, "8", n=12, m=8)
@extra
def hang_feather(m): [m.spike(m.P(0, .004, s * .006), m.P(.02 * s, .13 - .02 * abs(s), s * .012), .012, LOOSE, "6" if s else "9", thick=.18, n=6, segs=6) for s in (-1, 0, 1)]
@extra
def hang_ribbon(m): [m.strip([(m.P(-.012 * i * (1 if q else .4), .006 + .026 * i, .006 * sin(i + q)), V(1, 0, 0), .020 - .001 * i, LOOSE) for i in range(7)], .02, LOOSE, "6", thick=.0015) for q in (0, 1)]


# ---------- sheaths: base at 0 where the blade begins ----------
sheathed = piece(S)
def sheath_(m, L, r, bend, col="4", tip=1.): N = 16; m.loft([(m.P(L * t, -bend * t * t * L, 0), r * (1 - .18 * t), r * .64 * (1 - .18 * t), "staff") for t in [i / N for i in range(N + 1)]], col, n=18, hint=V(0, 0, 1)); [m.loft([(m.P(L * t, -bend * t * t * L, 0), r * k, r * k * .66, "staff"), (m.P(L * (t + .012), -bend * t * t * L, 0), r * k * 1.05, r * k * .70, "staff"), (m.P(L * (t + d), -bend * (t + d) ** 2 * L, 0), r * k, r * k * .66, "staff")], "3", n=18, hint=V(0, 0, 1)) for t, d, k in ((0, .05, 1.10), (.48, .03, 1.0), (.94, .065, .95))]; [m.rod([(L * t + .001, -bend * t * t * L + cos(q) * r * 1.05, sin(q) * r * .74) for q in [TAU * k / 14 for k in range(14)]], .0042, "5", 6, True) for t in [.10 + .012 * i for i in range(7)]]; cord_end(m, m.P(L * .14, .004, -r * .8), "staff", "5", L=.09, r=.0040, s=.95, cap="3")
@sheathed
def sheath_curved(m): sheath_(m, .70, .021, .07)
@sheathed
def sheath_straight(m): sheath_(m, .72, .023, 0)
@sheathed
def sheath_broad(m): sheath_(m, .70, .042, .04)


exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "packs.py"), encoding="utf-8").read())


def everything():
    return {"k_" + n: f for t in (H, G, X, S, B) for n, f in t.items()}


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]; out = os.path.abspath(args[0]); os.makedirs(os.path.join(out, "lite"), exist_ok=True); clear(); todo = everything(); names = args[1:] or list(todo)
    if names[0].startswith("part="):
        i, n = map(int, names[0][5:].split("/")); names = list(todo)[i::n]
    for name in [n if n in todo else "k_" + n for n in names]:
        m = todo[name]()
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        size = write(os.path.join(out, name + ".bin"), [bake(m, name, rays=16, reach=.10)]); n = sum(len(f) - 2 for f in m.f); lite = min(1, max(900, n * .36) / n)
        write(os.path.join(out, "lite", name + ".bin"), [bake(m, name, rays=10, reach=.10, lite=lite if lite < .95 else 0.)]); print("PART", name, n, "triangles", size // 1024, "KB", flush=True)
