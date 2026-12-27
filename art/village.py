"""The village that is the main screen: seven buildings on a hillside, ray traced.
blender -b --factory-startup -P art/village.py -- <out dir> <width> <samples> <folder of art/sky.py> [day|dusk]
Writes village-<t>.png, village-far.png and village-map.png (red: building, green: depth, blue: water) and village.json (where each building stands in the picture)."""
import json
import math
import os
import random
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector

PLACES = ["fight", "techniques", "training", "wardrobe", "rewards", "shop", "ranking"]
rnd = random.Random(4)
tau = math.tau
MATS = {}


# ---------- materials ----------
def nodes(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    return m, nt, nt.nodes["Principled BSDF"]


def add(nt, kind, inputs=None, **kw):
    n = nt.nodes.new(kind)
    for k, v in kw.items():
        setattr(n, k, v)
    for k, v in (inputs or {}).items():
        if isinstance(v, bpy.types.NodeSocket):
            nt.links.new(v, n.inputs[k])
        else:
            n.inputs[k].default_value = v
    return n


def rgb(h):
    h = h.lstrip("#")
    return tuple(((int(h[i:i + 2], 16) / 255 + .055) / 1.055) ** 2.4 if int(h[i:i + 2], 16) > 10 else int(h[i:i + 2], 16) / 255 / 12.92 for i in (0, 2, 4)) + (1,)


def ramp(nt, fac, a, b, lo=.35, hi=.65):
    r = add(nt, "ShaderNodeValToRGB", {0: fac})
    e = r.color_ramp.elements
    e[0].position, e[0].color, e[1].position, e[1].color = lo, a, hi, b
    return r.outputs[0]


def surface(name, a, b, scale=(1, 1, 1), size=3, rough=.7, bump=.25, metal=0, edge=.025, detail=8, spec=.4):
    """Two tones broken up by noise, a little relief and softened edges."""
    m, nt, p = nodes(name)
    co = add(nt, "ShaderNodeTexCoord").outputs["Object"]
    mp = add(nt, "ShaderNodeMapping", {"Vector": co, "Scale": scale}).outputs[0]
    n = add(nt, "ShaderNodeTexNoise", {"Vector": mp, "Scale": size, "Detail": detail, "Roughness": .62}).outputs[0]
    big = add(nt, "ShaderNodeTexNoise", {"Vector": co, "Scale": .35, "Detail": 3}).outputs[0]
    c = ramp(nt, n, rgb(a), rgb(b))
    isl = add(nt, "ShaderNodeNewGeometry").outputs["Random Per Island"]
    v = add(nt, "ShaderNodeMath", {0: isl, 1: .22, 2: .72}, operation="MULTIPLY_ADD").outputs[0]
    v = add(nt, "ShaderNodeMath", {0: big, 1: .34, 2: v}, operation="MULTIPLY_ADD").outputs[0]
    hs = add(nt, "ShaderNodeHueSaturation", {"Value": v, "Color": c}).outputs[0]
    nt.links.new(hs, p.inputs["Base Color"])
    p.inputs["Roughness"].default_value, p.inputs["Metallic"].default_value, p.inputs["Specular IOR Level"].default_value = rough, metal, spec
    kw = {"Height": n, "Strength": bump, "Distance": .04}
    if edge:
        kw["Normal"] = add(nt, "ShaderNodeBevel", {"Radius": edge}, samples=4).outputs[0]
    nt.links.new(add(nt, "ShaderNodeBump", kw).outputs[0], p.inputs["Normal"])
    MATS[name] = m
    return m


def glow(name, c, k):
    m, nt, p = nodes(name)
    p.inputs["Base Color"].default_value = rgb(c)
    p.inputs["Emission Color"].default_value, p.inputs["Emission Strength"].default_value = rgb(c), k
    MATS[name] = m


def brick(name, a, b, mortar, w, h, gap=.03, bump=.7):
    m, nt, p = nodes(name)
    g = add(nt, "ShaderNodeNewGeometry")
    s = add(nt, "ShaderNodeSeparateXYZ", {0: g.outputs["Position"]})
    nrm = add(nt, "ShaderNodeSeparateXYZ", {0: g.outputs["True Normal"]})
    up = add(nt, "ShaderNodeMath", {0: nrm.outputs[2], 1: .7}, operation="GREATER_THAN").outputs[0]
    along = add(nt, "ShaderNodeMath", {0: s.outputs[0], 1: s.outputs[1]}, operation="ADD").outputs[0]
    side = add(nt, "ShaderNodeCombineXYZ", {0: along, 1: s.outputs[2]}).outputs[0]
    flat = add(nt, "ShaderNodeCombineXYZ", {0: s.outputs[0], 1: s.outputs[1]}).outputs[0]
    v = add(nt, "ShaderNodeMix", {0: up, 4: side, 5: flat}, data_type="VECTOR").outputs[1]
    wob = add(nt, "ShaderNodeTexNoise", {"Vector": g.outputs["Position"], "Scale": 1.3, "Detail": 4})
    v = add(nt, "ShaderNodeVectorMath", {0: v, 1: add(nt, "ShaderNodeVectorMath", {0: wob.outputs[1], "Scale": .16}, operation="SCALE").outputs[0]}, operation="ADD").outputs[0]
    t = add(nt, "ShaderNodeTexBrick", {"Vector": v, "Color1": rgb(a), "Color2": rgb(b), "Mortar": rgb(mortar), "Scale": 1, "Mortar Size": gap, "Mortar Smooth": .4, "Brick Width": w, "Row Height": h})
    fine = add(nt, "ShaderNodeTexNoise", {"Vector": g.outputs["Position"], "Scale": 3.5, "Detail": 9, "Roughness": .7}).outputs[0]
    c = add(nt, "ShaderNodeHueSaturation", {"Value": add(nt, "ShaderNodeMath", {0: fine, 1: .9, 2: .52}, operation="MULTIPLY_ADD").outputs[0], "Color": t.outputs[0]}).outputs[0]
    nt.links.new(c, p.inputs["Base Color"])
    hgt = add(nt, "ShaderNodeMath", {0: fine, 1: .35, 2: add(nt, "ShaderNodeMath", {0: 1, 1: t.outputs[1]}, operation="SUBTRACT").outputs[0]}, operation="MULTIPLY_ADD").outputs[0]
    nt.links.new(add(nt, "ShaderNodeBump", {"Height": hgt, "Strength": bump, "Distance": .08}).outputs[0], p.inputs["Normal"])
    p.inputs["Roughness"].default_value = .82
    MATS[name] = m


def leaf(name, *cols):
    m, nt, p = nodes(name)
    isl = add(nt, "ShaderNodeNewGeometry").outputs["Random Per Island"]
    r = add(nt, "ShaderNodeValToRGB", {0: isl})
    e = r.color_ramp.elements
    e[0].color, e[1].color = rgb(cols[0]), rgb(cols[-1])
    for i, c in enumerate(cols[1:-1], 1):
        e.new(i / (len(cols) - 1)).color = rgb(c)
    nt.links.new(r.outputs[0], p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = .6
    tr = add(nt, "ShaderNodeBsdfTranslucent", {0: r.outputs[0]})
    mx = add(nt, "ShaderNodeMixShader", {0: .38, 1: p.outputs[0], 2: tr.outputs[0]})
    nt.links.new(mx.outputs[0], nt.nodes["Material Output"].inputs[0])
    MATS[name] = m


def materials():
    surface("wood", "#4a2c1a", "#7a4c2c", (1, 1, .12), 6, .6)
    surface("dark", "#1f1512", "#3a271d", (1, 1, .15), 6, .55)
    surface("red", "#a01d14", "#c8321f", (1, 1, .2), 4, .42, .12)
    surface("plaster", "#d9c9a8", "#f0e5cb", size=2, rough=.9, bump=.12)
    surface("white", "#e8e2d4", "#fbf7ec", size=2, rough=.85, bump=.1)
    surface("tile", "#2b3a4a", "#4a6072", size=5, rough=.42, bump=.2, edge=0, spec=.6)
    surface("tileR", "#7c2417", "#ad3d24", size=5, rough=.45, bump=.2, edge=0, spec=.6)
    surface("tileG", "#1f5a4c", "#3a8a70", size=5, rough=.38, bump=.2, edge=0, spec=.7)
    surface("tileV", "#46305f", "#6d4d8e", size=5, rough=.42, bump=.2, edge=0, spec=.6)
    surface("thatch", "#8a6a3a", "#c29a58", (3, 3, 8), 4, .95, .6)
    surface("gold", "#d79a2c", "#ffd36a", size=6, rough=.28, bump=.08, metal=1)
    surface("bronze", "#5c6b4e", "#a47a3c", size=3, rough=.4, bump=.15, metal=1)
    surface("stone", "#7d7a72", "#aba698", size=2.2, rough=.88, bump=.5, edge=.05)
    surface("rock", "#5a5a56", "#8e8c82", size=1.1, rough=.92, bump=.9, edge=0)
    surface("cloth", "#b51f24", "#d9352f", size=8, rough=.9, bump=.1, edge=0)
    surface("indigo", "#22366e", "#3555a0", size=8, rough=.9, bump=.1, edge=0)
    surface("saffron", "#d98a1e", "#f5b63e", size=8, rough=.9, bump=.1, edge=0)
    surface("teal", "#1d7d78", "#34a89c", size=8, rough=.9, bump=.1, edge=0)
    surface("plum", "#6a2f72", "#97509c", size=8, rough=.9, bump=.1, edge=0)
    surface("straw", "#b8935a", "#dcbc82", size=9, rough=.95, bump=.4)
    surface("skin", "#d8a27c", "#e8b792", size=3, rough=.6, bump=0, edge=0)
    surface("hair", "#1a1412", "#33241c", size=3, rough=.5, bump=0, edge=0)
    surface("bark", "#3a281e", "#5d4433", (1, 1, .3), 5, .9, .8, edge=0)
    surface("grass", "#3f5a26", "#6b7f38", size=1.6, rough=.95, bump=.5, edge=0)
    surface("earth", "#8f744e", "#b5986a", size=1.4, rough=.95, bump=.5, edge=0)
    brick("paving", "#a59c8a", "#c9bfa8", "#6b6a48", 1.5, .9)
    brick("wall", "#77746c", "#9b968a", "#3d4030", 1.7, .85, .05, 1)
    brick("ring", "#b9ae98", "#d9cfb8", "#7d7860", 1.3, 1.3)
    glow("lamp", "#ff9a2e", 5.5)
    glow("paper", "#ffb55c", 2.1)
    glow("lampR", "#ff3a18", 4.0)
    leaf("maple", "#8e1f10", "#d2401a", "#f07a22", "#f5a631")
    leaf("cherry", "#e58aa6", "#f7b9c8", "#ffe1e6", "#f29ab4")
    leaf("green", "#2f5e22", "#4f8a30", "#83ad42", "#3c7030")
    leaf("pine", "#17402a", "#245a35", "#3a7a42", "#1c4a30")
    leaf("blade", "#465f25", "#6f8a35", "#93a548", "#556f2b")
    m, nt, p = nodes("water")
    co = add(nt, "ShaderNodeNewGeometry").outputs["Position"]
    mp = add(nt, "ShaderNodeMapping", {"Vector": co, "Scale": (.45, 1, 1)}).outputs[0]
    n = add(nt, "ShaderNodeTexNoise", {"Vector": mp, "Scale": 1.1, "Detail": 5}).outputs[0]
    p.inputs["Base Color"].default_value, p.inputs["Roughness"].default_value = rgb("#1c6a72"), .06
    nt.links.new(add(nt, "ShaderNodeBump", {"Height": n, "Strength": .22, "Distance": .2}).outputs[0], p.inputs["Normal"])
    MATS["water"] = m


# ---------- shapes ----------
class Kit:
    """Collects faces by material, then becomes one object per building."""

    def __init__(self, place=0, at=(0, 0, 0), turn=0., scale=1.):
        self.v, self.f, self.mi, self.smooth, self.mats = [], [], [], [], []
        self.place, self.M = place, Matrix.Translation(at) @ Matrix.Rotation(math.radians(turn), 4, "Z") @ Matrix.Scale(scale, 4)

    def mat(self, name):
        if name not in self.mats:
            self.mats.append(name)
        return self.mats.index(name)

    def add(self, vs, fs, mat, smooth=False):
        b, k = len(self.v), self.mat(mat)
        self.v += vs
        for f in fs:
            self.f.append(tuple(b + i for i in f)); self.mi.append(k); self.smooth.append(smooth)

    def box(self, c, s, mat, rz=0., rx=0., taper=1.):
        R = Matrix.Rotation(rz, 3, "Z") @ Matrix.Rotation(rx, 3, "X")
        c = Vector(c)
        vs = []
        for z in (-.5, .5):
            k = taper if z > 0 else 1
            for x, y in ((-.5, -.5), (.5, -.5), (.5, .5), (-.5, .5)):
                vs.append(c + R @ Vector((x * s[0] * k, y * s[1] * k, z * s[2])))
        self.add(vs, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], mat)

    def tube(self, pts, rs, mat, n=10, smooth=True, cap=True):
        pts = [Vector(p) for p in pts]
        if not isinstance(rs, (list, tuple)):
            rs = [rs] * len(pts)
        vs, fs = [], []
        side = None
        for i, p in enumerate(pts):
            d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            if side is None:
                side = d.cross(Vector((0, 0, 1))) if abs(d.z) < .95 else d.cross(Vector((1, 0, 0)))
            side = (side - d * side.dot(d)).normalized()
            up = d.cross(side)
            for k in range(n):
                a = tau * k / n
                vs.append(p + (side * math.cos(a) + up * math.sin(a)) * rs[i])
        for i in range(len(pts) - 1):
            for k in range(n):
                fs.append((i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k))
        self.add(vs, fs, mat, smooth)
        if cap:
            self.add(vs[:n], [tuple(range(n))], mat); self.add(vs[-n:], [tuple(reversed(range(n)))], mat)

    def post(self, x, y, z, h, r, mat, n=12):
        self.tube([(x, y, z), (x, y, z + h)], r, mat, n)

    def lathe(self, c, prof, mat, n=24):
        """prof: (radius, height) from below."""
        c = Vector(c)
        vs = [c + Vector((math.cos(tau * k / n) * r, math.sin(tau * k / n) * r, z)) for r, z in prof for k in range(n)]
        self.add(vs, [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k) for i in range(len(prof) - 1) for k in range(n)], mat, True)

    def quad(self, pts, mat):
        self.add([Vector(p) for p in pts], [tuple(range(len(pts)))], mat)

    def done(self, name="kit"):
        if not self.f:
            return
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        me.polygons.foreach_set("material_index", self.mi)
        me.polygons.foreach_set("use_smooth", self.smooth)
        for m in self.mats:
            me.materials.append(MATS[m])
        o = bpy.data.objects.new(name, me)
        o.matrix_world, o.pass_index = self.M, self.place
        bpy.context.scene.collection.objects.link(o)
        return o


def lerp(a, b, t):
    return a + (b - a) * t


def roof(k, c, w, d, h, mat="tile", lift=.7, ridge=.45, trim="dark", gold=True, pitch=.42):
    """A hipped roof with rows of rounded tiles, a sagging slope and corners that sweep up. w >= d."""
    cx, cy, cz = c
    rw = max(0, w - d * (1 - ridge * .6)) if w > d * 1.05 else .02 * w

    def pt(side, u, s):  # side 0 front, 1 right, 2 back, 3 left; u -1..1 along the eave; s 0 eave .. 1 ridge
        hx, hy = lerp(w / 2, rw / 2, s), lerp(d / 2, 0, s)
        x, y = ((u * hx, -hy), (hx, u * hy), (-u * hx, hy), (-hx, -u * hy))[side]
        z = h * (pitch * s + (1 - pitch) * s * s) + lift * abs(u) ** 5 * (1 - s) ** 2
        return Vector((cx + x, cy + y, cz + z))

    for side in range(4):
        L, half1 = (w, rw / 2) if side % 2 == 0 else (d, 0)
        half0 = L / 2
        slope = math.hypot(d / 2 if side % 2 == 0 else (w - rw) / 2, h)
        rows, pitch_w = max(5, round(slope / .42)), .44
        cols = max(4, round(L / pitch_w))
        n = cols * 4
        for r in range(rows):
            s0, s1 = r / rows, min(1, (r + 1.15) / rows)
            vs, fs = [], []
            for i in range(n + 1):
                x = lerp(-half0, half0, i / n)
                rib = max(0, math.cos(tau * i / 4)) * .075
                for s, up in ((s0, .055), (s1, 0)):
                    lim = lerp(half0, half1, s)
                    u = max(-1, min(1, x / lim)) if lim > 1e-6 else 0
                    p = pt(side, u, s)
                    p.z += rib + up
                    vs.append(p)
            for i in range(n):
                a, b, c2, e = 2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1
                if (vs[a] - vs[b]).length > .004 or (vs[e] - vs[c2]).length > .004:
                    fs.append((a, b, c2, e))
            k.add(vs, fs, mat, False)
        # eaves: a board, rafters under it and a line of round tile ends
        edge = [pt(side, -1 + 2 * i / 16, 0) for i in range(17)]
        k.tube([p + Vector((0, 0, -.10)) for p in edge], .10, trim, 6)
        inn = [pt(side, (-1 + 2 * i / 16) * .82, .25) for i in range(17)]
        for i in range(16):
            k.quad([edge[i] + Vector((0, 0, -.16)), inn[i] + Vector((0, 0, -.22)), inn[i + 1] + Vector((0, 0, -.22)), edge[i + 1] + Vector((0, 0, -.16))], "red" if gold else trim)
        # hips
        hip = [pt(side, 1, i / 10) + Vector((0, 0, .12)) for i in range(11)]
        k.tube(hip, [.17] * 11, trim if not gold else mat, 8)
        tip = hip[0]
        out = Vector((tip.x - cx, tip.y - cy, 0)).normalized()
        k.tube([tip, tip + out * .25 + Vector((0, 0, .18)), tip + out * .38 + Vector((0, 0, .48))], [.16, .12, .03], "gold" if gold else trim, 8)
    top = cz + h
    k.box((cx, cy, top + .16), (rw + .5, .42, .46), trim)
    k.tube([(cx - rw / 2 - .3, cy, top + .44), (cx + rw / 2 + .3, cy, top + .44)], .2, mat, 8)
    if gold and rw > 1:
        for sx in (-1, 1):
            x = cx + sx * (rw / 2 + .2)
            k.tube([(x, cy, top + .3), (x + sx * .18, cy, top + .8), (x - sx * .1, cy, top + 1.25), (x - sx * .5, cy, top + 1.45)], [.26, .24, .16, .03], "gold", 8)


def lantern(k, x, y, z, r=.24, mat="lampR", drop=.35):
    k.tube([(x, y, z), (x, y, z - drop)], .015, "dark", 4)
    zz = z - drop
    k.lathe((x, y, zz - r * 2.4), [(r * .5, 0), (r * .85, r * .35), (r, r * 1.1), (r * .85, r * 1.95), (r * .5, r * 2.3)], mat, 12)
    for h in (-.02, r * 2.3):
        k.lathe((x, y, zz - r * 2.4 + h), [(0, 0), (r * .55, 0), (r * .55, .06), (0, .06)], "dark", 12)


def window(k, x, y, z, w, h, axis=0, lit="paper"):
    """A lattice of thin bars in front of glowing paper. axis 0: faces -y; +-1: faces +-x."""
    def b(u, v, su, sv, dp, mat, off):
        if axis == 0:
            k.box((x + u, y - off, z + v), (su, dp, sv), mat)
        else:
            k.box((x + axis * off, y + u, z + v), (dp, su, sv), mat)
    b(0, 0, w, h, .04, lit, .02)
    for sx in (-1, 1):
        b(sx * w / 2, 0, .1, h + .1, .12, "dark", .05)
    for sz in (-1, 1):
        b(0, sz * h / 2, w + .1, .1, .12, "dark", .05)
    n = max(2, round(w / .32))
    for i in range(1, n):
        b(-w / 2 + w * i / n, 0, .035, h, .05, "dark", .06)
    n = max(2, round(h / .42))
    for i in range(1, n):
        b(0, -h / 2 + h * i / n, w, .035, .05, "dark", .06)


def storey(k, x, y, z, w, d, h, wall="plaster", beam="dark", door=0., bay=2.0, lit="paper", front=True):
    """Four walls with posts and beams, windows between them, and a doorway of the given width in front."""
    k.box((x, y, z + h / 2), (w, d, h), wall)
    nx, ny = max(2, round(w / bay)), max(2, round(d / bay))
    for i in range(nx + 1):
        px = x - w / 2 + w * i / nx
        for sy in (-1, 1):
            k.box((px, y + sy * d / 2, z + h / 2), (.22, .22, h), beam)
    for i in range(1, ny):
        py = y - d / 2 + d * i / ny
        for sx in (-1, 1):
            k.box((x + sx * w / 2, py, z + h / 2), (.22, .22, h), beam)
    for zz in (.12, h * .30, h - .14):
        k.box((x, y, z + zz), (w + .14, d + .14, .18), beam)
    for i in range(nx):
        px = x - w / 2 + w * (i + .5) / nx
        if front and not abs(px - x) < door / 2:
            window(k, px, y - d / 2 - .04, z + h * .60, w / nx - .5, h * .42, 0, lit)
    for i in range(ny):
        py = y - d / 2 + d * (i + .5) / ny
        for sx in (-1, 1):
            window(k, x + sx * (w / 2 + .04), py, z + h * .60, d / ny - .5, h * .42, sx, lit)
    if door:
        k.box((x, y - d / 2 - .05, z + h * .42), (door, .1, h * .8), "lamp")
        k.box((x, y - d / 2 - .02, z + h * .42), (door, .1, h * .8), "dark")
        for sx in (-1, 1):
            k.box((x + sx * door / 2, y - d / 2 - .1, z + h * .42), (.2, .2, h * .84), beam)
            window(k, x + sx * door * .25, y - d / 2 - .1, z + h * .42, door * .46, h * .74, 0, "paper")
        k.box((x, y - d / 2 - .1, z + h * .84), (door + .5, .24, .2), beam)


def noren(k, x, y, z, w, h, mat, n=4):
    """A split curtain over a doorway."""
    k.tube([(x - w / 2 - .15, y, z), (x + w / 2 + .15, y, z)], .04, "wood", 6)
    for i in range(n):
        a, b = x - w / 2 + w * i / n + .03, x - w / 2 + w * (i + 1) / n - .03
        m = 5
        vs = [Vector((lerp(a, b, j / 3), y - .05 * math.sin(r * 1.1 + i) * r / m - .03 * math.sin(j * 2.1), z - h * r / m)) for r in range(m + 1) for j in range(4)]
        k.add(vs, [(r * 4 + j, (r + 1) * 4 + j, (r + 1) * 4 + j + 1, r * 4 + j + 1) for r in range(m) for j in range(3)], mat, True)
    k.quad([(x - .32, y - .12, z - h * .3), (x, y - .12, z - h * .3 - .32), (x + .32, y - .12, z - h * .3), (x, y - .12, z - h * .3 + .32)], "white")


def steps(k, x, y, z0, z1, w, run=.42, mat="stone", cheeks=True):
    """Stairs that climb towards +y and end at y."""
    n = max(1, round((z1 - z0) / .2))
    for i in range(n):
        z = lerp(z0, z1, (i + 1) / n)
        k.box((x, y - run * (n - i) + run / 2, (z0 + z) / 2 - .05), (w, run + .06, z - z0 + .1), mat)
    if cheeks:
        for sx in (-1, 1):
            a, b = Vector((x + sx * (w / 2 + .2), y - run * n - .2, z0 + .25)), Vector((x + sx * (w / 2 + .2), y, z1 + .25))
            k.tube([a, b], .24, mat, 6)


def rail(k, a, b, h=.8, mat="red", gap=1.4):
    a, b = Vector(a), Vector(b)
    n = max(1, round((b - a).length / gap))
    for i in range(n + 1):
        p = a.lerp(b, i / n)
        k.box(p + Vector((0, 0, h / 2)), (.13, .13, h + .12), mat)
        k.lathe(p + Vector((0, 0, h + .06)), [(.09, 0), (.12, .07), (.02, .2)], "gold", 8)
    for z in (h * .45, h * .85):
        k.tube([a + Vector((0, 0, z)), b + Vector((0, 0, z))], .045, mat, 6)


def flag(k, x, y, z, h, mat, w=.95):
    k.post(x, y, z, h, .06, "dark", 8)
    k.lathe((x, y, z + h), [(.06, 0), (.13, .1), (.02, .28)], "gold", 8)
    n = 10
    vs = [Vector((x + .08 + w * j / 3, y - .10 * math.sin(i * .8 + j) * (.3 + j / 3), z + h - .15 - (h * .66) * i / n)) for i in range(n + 1) for j in range(4)]
    k.add(vs, [(i * 4 + j, (i + 1) * 4 + j, (i + 1) * 4 + j + 1, i * 4 + j + 1) for i in range(n) for j in range(3)], mat, True)
    k.quad([(x + .08 + w / 2 - .26, y - .2, z + h * .7), (x + .08 + w / 2, y - .2, z + h * .7 - .26), (x + .08 + w / 2 + .26, y - .2, z + h * .7), (x + .08 + w / 2, y - .2, z + h * .7 + .26)], "gold")


def gate(k, x, y, z, w, h, r=.3):
    for sx in (-1, 1):
        k.tube([(x + sx * w / 2 * 1.06, y, z), (x + sx * w / 2 * .97, y, z + h)], [r * 1.1, r * .9], "red", 16)
        k.lathe((x + sx * w / 2 * 1.06, y, z - .05), [(r * 1.9, 0), (r * 1.8, .35), (r * 1.3, .5)], "stone", 16)
    k.box((x, y, z + h * .76), (w * 1.14, r * 1.1, r * 1.6), "red")
    n = 14
    for dz, t, m in ((0, 1.5, "red"), (r * 1.5, 1.3, "dark")):
        for i in range(n):
            a, b = -1 + 2 * i / n, -1 + 2 * (i + 1) / n
            W = w * (.68 + (.03 if m == "dark" else 0))
            za, zb = z + h + dz + abs(a) ** 3 * r * 2.2, z + h + dz + abs(b) ** 3 * r * 2.2
            y0, y1, t2 = y - r * 1.1, y + r * 1.1, r * t
            vs = [Vector(p) for p in ((x + a * W, y0, za), (x + b * W, y0, zb), (x + b * W, y1, zb), (x + a * W, y1, za), (x + a * W, y0, za + t2), (x + b * W, y0, zb + t2), (x + b * W, y1, zb + t2), (x + a * W, y1, za + t2))]
            k.add(vs, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], m)
    k.box((x, y - r * .4, z + h * .89), (w * .17, r, h * .16), "dark"); k.box((x, y - r * .95, z + h * .89), (w * .12, .04, h * .12), "gold")
    pts = [(x + (i / 24 - .5) * w * .92, y - r * 1.2, z + h * .70 - math.cos((i / 24 - .5) * math.pi) * h * .07) for i in range(25)]
    k.tube(pts, [.10 + .10 * math.cos((i / 24 - .5) * math.pi) for i in range(25)], "straw", 8)
    for i in (4, 9, 15, 20):
        px, py, pz = pts[i]
        for j in range(3):
            k.box((px + (.08 if j % 2 else -.08), py - .05, pz - .35 - j * .3), (.26, .02, .32), "white")


def stonelamp(k, x, y, z, s=1.):
    k.lathe((x, y, z), [(.42 * s, 0), (.42 * s, .14 * s), (.17 * s, .22 * s), (.15 * s, 1.0 * s), (.36 * s, 1.12 * s), (.36 * s, 1.22 * s)], "stone", 6)
    k.lathe((x, y, z + 1.22 * s), [(.24 * s, 0), (.24 * s, .4 * s)], "lamp", 6)
    for i in range(6):
        a = tau * i / 6
        k.box((x + math.cos(a) * .27 * s, y + math.sin(a) * .27 * s, z + 1.42 * s), (.07 * s, .07 * s, .42 * s), "stone")
    k.lathe((x, y, z + 1.62 * s), [(.58 * s, 0), (.52 * s, .08 * s), (.18 * s, .36 * s), (.08 * s, .42 * s), (.13 * s, .52 * s), (.0, .66 * s)], "stone", 6)


def person(k, x, y, z, turn, robe, sash="saffron", hat=False, arm=0.):
    c, s = math.cos(turn), math.sin(turn)

    def at(a, b, h):
        return (x + a * c - b * s, y + a * s + b * c, z + h)
    k.lathe((x, y, z), [(.30, .05), (.27, .5), (.20, .92), (.24, 1.2), (.22, 1.38), (.09, 1.48)], robe, 12)
    k.lathe((x, y, z), [(.225, .88), (.235, .95), (.225, 1.04)], sash, 12)
    k.lathe((x, y, z + 1.46), [(.06, 0), (.13, .08), (.15, .18), (.12, .29), (.02, .34)], "skin", 12)
    if hat:
        k.lathe((x, y, z + 1.70), [(.42, 0), (.2, .14), (.02, .24)], "straw", 14)
    else:
        k.lathe((x + s * .03, y - c * -.03, z + 1.56), [(.155, .03), (.165, .12), (.12, .24), (.02, .28)], "hair", 12)
    for sx in (-1, 1):
        k.tube([at(sx * .2, 0, 1.32), at(sx * .32, -.08, 1.06), at(sx * .24, -.24 - arm * .1, .96 + arm)], [.09, .10, .11], robe, 8)


# ---------- trees and rocks ----------
def leaves(k, c, r, n, mat, size=.22, flat=.7):
    vs, fs = [], []
    for _ in range(n):
        d = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized() * r * rnd.uniform(.55, 1.05)
        d.z *= flat
        p = Vector(c) + d
        a = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, .6))).normalized() * size * rnd.uniform(.6, 1.2)
        b = a.cross(Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1)))).normalized() * a.length * .7
        i = len(vs)
        vs += [p - a, p - b * .9 + a * .1, p + a, p + b * .9 + a * .1]; fs.append((i, i + 1, i + 2, i + 3))
    k.add(vs, fs, mat)


def tree(x, y, z, h, mat, place=0, n=420):
    k = Kit(place, (x, y, z), rnd.uniform(0, 360))
    lean = Vector((rnd.uniform(-.12, .12), rnd.uniform(-.12, .12), 0)) * h
    mid, top = Vector((0, 0, h * .42)) + lean, Vector((0, 0, h * .7)) + lean * .5
    k.tube([(0, 0, -.4), lean * .5 + Vector((0, 0, h * .2)), mid, top], [h * .055, h * .04, h * .032, h * .015], "bark", 9)
    leaves(k, top + Vector((0, 0, h * .12)), h * .27, n * 3, mat, h * .021)
    for i in range(6):
        a = tau * i / 6 + rnd.uniform(-.3, .3)
        e = mid + Vector((math.cos(a) * h * .34, math.sin(a) * h * .34, h * rnd.uniform(.10, .26)))
        k.tube([mid.lerp(top, rnd.uniform(-.2, .4)), mid.lerp(e, .55) + Vector((0, 0, h * .03)), e], [h * .022, h * .014, h * .006], "bark", 6)
        leaves(k, e, h * rnd.uniform(.17, .23), n * 9 // 4, mat, h * .021)
    return k.done("tree")


PINES = []


def pine(x, y, z, h, place=0):
    if len(PINES) < 5:
        k = Kit()
        k.tube([(0, 0, -.1), (0, 0, .9)], [.035, .006], "bark", 7)
        for i in range(24):
            t = i / 24
            R = .26 * (1 - t) ** .85 + .02
            zz = .13 + .84 * t
            m = max(7, int(19 * (1 - t * .6)))
            for j in range(m):
                a = tau * (j + rnd.random() * .6) / m + i
                q = R * rnd.uniform(.8, 1.12)
                vs, fs = [], []
                for s in range(7):
                    u = (s + .6) / 7
                    p = Vector((math.cos(a) * q * u, math.sin(a) * q * u, zz - .15 * u * q / .26 + .03 * u * u))
                    wd = .058 * (1 - u * .75) * (1.15 - t * .4)
                    for sg in (-1, 1):
                        i0 = len(vs)
                        sd = Vector((-math.sin(a), math.cos(a), -.25)) * wd * sg
                        f = Vector((math.cos(a), math.sin(a), -.1)) * .022
                        vs += [p, p + sd + f, p + sd * 1.05 + f * 2.2, p + f * 1.2]; fs.append((i0, i0 + 1, i0 + 2, i0 + 3))
                k.add(vs, fs, "pine")
        PINES.append(k.done("pine"))
        PINES[-1].hide_render = True
    src = PINES[rnd.randrange(len(PINES))] if len(PINES) == 5 else PINES[-1]
    o = bpy.data.objects.new("pine", src.data)
    o.matrix_world = Matrix.Translation((x, y, z)) @ Matrix.Rotation(rnd.uniform(0, tau), 4, "Z") @ Matrix.Diagonal((h * rnd.uniform(.9, 1.2), h * rnd.uniform(.9, 1.2), h, 1))
    o.pass_index = place
    bpy.context.scene.collection.objects.link(o)


def boulder(k, x, y, z, r, mat="rock"):
    n, m = 12, 7
    ph = [rnd.uniform(0, 6) for _ in range(4)]
    vs = []
    for i in range(m + 1):
        for j in range(n):
            a, b = tau * j / n, math.pi * i / m
            q = r * (1 + .16 * math.sin(2 * a + ph[0]) * math.sin(b) + .13 * math.sin(3 * a + ph[1] + b * 2) + .08 * math.sin(5 * b + ph[2]))
            vs.append(Vector((x + math.cos(a) * math.sin(b) * q, y + math.sin(a) * math.sin(b) * q, z + math.cos(b) * q * .72)))
    k.add(vs, [(i * n + j, (i + 1) * n + j, (i + 1) * n + (j + 1) % n, i * n + (j + 1) % n) for i in range(m) for j in range(n)], mat, True)


# ---------- the seven buildings ----------
def arena():
    k = Kit(1, (0, -13, 0))
    for r0, r1, z, m in ((10.2, 10.2, .0, "wall"), (8.6, 8.6, .55, "stone"), (7.6, 7.6, .85, "ring")):
        k.lathe((0, 0, 0), [(r0, -1), (r1, z + .55), (r1 - .25, z + .6), (0, z + .6)], m, 72)
    z = 1.45
    k.lathe((0, 0, z), [(7.0, .0), (7.0, .04), (6.6, .05), (6.6, 0)], "gold", 72)
    k.lathe((0, 0, z), [(3.2, .0), (3.2, .05), (0, .05)], "dark", 48)
    k.lathe((0, 0, z), [(3.2, .0), (3.2, .07), (2.95, .07), (2.95, 0)], "gold", 48)
    for sx in (-1, 1):
        k.box((sx * .95, 0, z + .06), (.24, 2.3, .05), "gold")
    k.box((0, 1.15, z + .06), (3.6, .28, .05), "gold"); k.box((0, .55, z + .06), (2.7, .2, .05), "gold"); k.lathe((0, -.5, z + .03), [(.42, 0), (.42, .05), (0, .05)], "gold", 24)
    gate(k, 0, 8.2, 1.1, 7.2, 7.2, .42)
    for i in range(16):
        a = tau * (i + .5) / 16
        if abs(math.cos(a)) > .25 or math.sin(a) > 0:
            x, y = math.cos(a) * 9.4, math.sin(a) * 9.4
            if y < 6.5:
                stonelamp(k, x, y, .95, 1.15)
    for sx in (-1, 1):
        for i in range(3):
            a = math.radians(28 + i * 20)
            flag(k, sx * math.cos(a) * 10.6 - .4, math.sin(a) * 10.6, .2, 5.4, ("cloth", "indigo", "cloth")[i])
        # drums on frames
        x, y = sx * 6.2, 6.6
        k.tube([(x, y - .7, 2.9), (x, y - .35, 2.9), (x, y + .35, 2.9), (x, y + .7, 2.9)], [.95, 1.12, 1.12, .95], "red", 24)
        k.tube([(x, y - .74, 2.9), (x, y - .69, 2.9)], .93, "white", 24)
        for q in (-1, 1):
            k.box((x + q * .95, y, 2.1), (.18, 1.2, 1.8), "dark")
    steps(k, 0, -9.0, 0, 1.0, 5.0)
    # two fighters facing each other
    person(k, -3.9, -.4, z, 1.57, "cloth", "dark", arm=.35); person(k, 3.9, -.4, z, -1.57, "indigo", "white", arm=.3)
    k.tube([(-3.55, -.5, z + 1.3), (-2.2, -.6, z + 1.95)], [.035, .015], "white", 6); k.tube([(3.55, -.5, z + 1.25), (2.25, -.6, z + 1.8)], [.035, .015], "white", 6)
    k.done("arena")


def market():
    k = Kit(6, (-26, -9.5, 0), 14)
    k.box((0, 3, .3), (13, 8, .7), "stone")
    storey(k, 0, 3.4, .6, 11, 6, 3.4, "plaster", "wood", door=3.0)
    roof(k, (0, 3.4, 4.0), 14.2, 9.2, 1.9, "tileG", .6)
    storey(k, 0, 3.8, 5.2, 7, 4, 2.3, "white", "wood")
    roof(k, (0, 3.8, 7.5), 10, 7, 2.6, "tileG", .8)
    noren(k, 0, -.1, 3.6, 3.0, 1.2, "plum")
    k.box((0, -.2, 5.05), (4.4, .22, 1.0), "dark"); k.box((0, -.34, 5.05), (4.0, .06, .72), "gold")
    for sx in (-1, 1):
        for i in range(3):
            lantern(k, sx * (2.6 + i * 1.8), -.9, 3.9, .3)
    for i, (x, y, r, cloth) in enumerate(((-5.4, -3.6, 8, "cloth"), (-1.7, -4.8, 0, "saffron"), (2.4, -4.8, 0, "teal"), (6.0, -3.4, -10, "cloth"))):
        s = Kit(6, (0, 0, 0)); s.M = k.M @ Matrix.Translation((x, y, 0)) @ Matrix.Rotation(math.radians(r), 4, "Z")
        for px in (-1.4, 1.4):
            s.post(px, -.9, 0, 2.1, .06, "wood", 8); s.post(px, .9, 0, 2.7, .06, "wood", 8)
        for j in range(8):
            a, b = -1.6 + j * .4, -1.2 + j * .4
            s.quad([(a, -1.35, 1.95), (b, -1.35, 1.95), (b, 1.05, 2.8), (a, 1.05, 2.8)], cloth if j % 2 else "white")
            s.quad([(a, -1.35, 1.95), (a + .02, -1.38, 1.66), (b - .02, -1.38, 1.66), (b, -1.35, 1.95)], cloth if j % 2 else "white")
        s.box((0, -.4, .5), (2.7, 1.2, 1.0), "wood"); s.box((0, -.5, 1.03), (2.9, 1.4, .08), "dark")
        for j in range(6):
            for q in range(3):
                X, Y = -1.1 + j * .44, -.9 + q * .34
                if i % 2:
                    s.lathe((X, Y, 1.07), [(.07, 0), (.13, .09), (.11, .2), (.05, .26), (.06, .32)], ("teal", "gold", "cloth", "white")[(j + q) % 4], 10)
                else:
                    boulder(s, X, Y, 1.15, .12, ("saffron", "cloth", "green", "plum")[(j * 2 + q) % 4])
        lantern(s, 0, -1.2, 1.95, .2, "lamp", .1)
        s.done("stall")
    for i, (x, y) in enumerate(((-7.6, -.5), (-7.0, .6), (7.4, .2), (7.0, -1.0), (-3.6, -2.4), (4.4, -2.3))):
        if i % 2:
            k.lathe((x, y, 0), [(.38, 0), (.5, .45), (.38, .95), (.0, .95)], "wood", 16); k.lathe((x, y, 0), [(.46, .2), (.47, .27)], "bronze", 16)
        else:
            k.box((x, y, .4), (.85, .85, .8), "wood", .3)
    k.done("market")


def dojo():
    k = Kit(3, (-22.5, 14, 5), 9)
    k.box((0, 1, .35), (18, 10.5, .8), "stone")
    storey(k, 0, 1.6, .75, 15, 7.4, 3.3, "white", "wood", door=4.4)
    roof(k, (0, 1.6, 4.1), 19.5, 12, 4.6, "tile", 1.0)
    # veranda
    k.box((0, -3.0, .85), (15.6, 2.0, .16), "wood")
    for i in range(8):
        x = -7.4 + i * 2.114
        k.box((x, -3.8, 2.4), (.24, .24, 3.2), "wood")
    k.box((0, -3.8, 3.95), (15.6, .26, .3), "wood")
    steps(k, 0, -4.0, 0, .8, 4.4, cheeks=False, mat="wood")
    k.box((0, -4.3, 4.75), (4.6, .22, 1.1), "dark"); k.box((0, -4.44, 4.75), (4.1, .06, .8), "gold")
    for sx in (-1, 1):
        for i in range(2):
            lantern(k, sx * (3.2 + i * 2.2), -4.1, 3.9, .3, "lamp")
    # training yard
    for i in range(4):
        x = -7.5 + i * 1.9
        k.post(x, -7.4, 0, 2.1, .14, "wood"); k.tube([(x - .6, -7.4, 1.5), (x + .6, -7.4, 1.5)], .08, "wood", 8); k.lathe((x, -7.4, .9), [(.2, 0), (.26, .2), (.26, .7), (.2, .9)], "straw", 12)
    for i in range(3):
        x = 4.4 + i * 1.8
        k.tube([(x, -7.0, 1.4), (x, -6.8, 1.45)], .75, "white", 24); k.tube([(x, -7.03, 1.4), (x, -6.99, 1.4)], .48, "cloth", 24); k.tube([(x, -7.06, 1.4), (x, -7.02, 1.4)], .2, "white", 16)
        for q in (-1, 1):
            k.tube([(x + q * .5, -7.0, 0), (x, -6.7, 2.2)], .05, "wood", 6)
    k.box((9.0, -4.6, 1.0), (2.2, .16, 1.9), "wood")
    for i in range(5):
        k.tube([(8.2 + i * .4, -4.75, .2), (8.2 + i * .4, -4.7, 2.5)], .035, ("dark", "red")[i % 2], 6)
    person(k, -5.6, -8.5, 0, 0, "white", "dark", arm=.4); person(k, -1.6, -8.4, 0, .4, "white", "cloth", arm=.4); person(k, 2.0, -6.4, 0, -.5, "indigo", "white")
    k.done("dojo")


def tailor():
    k = Kit(4, (25.5, -9, 0), -14)
    k.box((0, 3, .3), (12, 8, .7), "stone")
    storey(k, 0, 3.4, .6, 10, 6, 3.3, "white", "red", door=2.8)
    roof(k, (0, 3.4, 3.9), 13.2, 9.2, 2.0, "tileV", .6)
    storey(k, 0, 3.8, 5.2, 6.6, 4, 2.3, "white", "red")
    roof(k, (0, 3.8, 7.5), 9.6, 7, 2.6, "tileV", .8)
    noren(k, 0, -.1, 3.5, 2.8, 1.2, "teal")
    k.box((0, -.2, 4.95), (4.0, .22, .95), "dark"); k.box((0, -.34, 4.95), (3.6, .06, .7), "gold")
    for sx in (-1, 1):
        for i in range(2):
            lantern(k, sx * (2.6 + i * 1.8), -.9, 3.8, .3, "lamp")
    # dyed cloth drying on tall racks
    cols = ["cloth", "saffron", "teal", "indigo", "plum", "white"]
    for q, (x0, y0, n) in enumerate(((-7.2, -3.4, 5), (1.8, -4.4, 6))):
        L = n * 1.1
        for px in (x0 - .2, x0 + L + .1):
            k.post(px, y0, 0, 3.9, .08, "wood", 8)
        k.tube([(x0 - .5, y0, 3.8), (x0 + L + .4, y0, 3.8)], .06, "wood", 6)
        for i in range(n):
            m, a = 8, x0 + i * 1.1
            ln = rnd.uniform(2.5, 3.1)
            vs = [Vector((a + .95 * j / 4, y0 - .06 + .16 * math.sin(r * .7 + i * 1.7 + j * .8) * r / m, 3.84 - ln * r / m)) for r in range(m + 1) for j in range(5)]
            k.add(vs, [(r * 5 + j, (r + 1) * 5 + j, (r + 1) * 5 + j + 1, r * 5 + j + 1) for r in range(m) for j in range(4)], cols[(i + q * 2) % 6], True)
    # dye vats, and robes on stands
    for i in range(4):
        x, y = 8.6 + (i % 2) * 1.5, -1.0 + (i // 2) * 1.5
        k.lathe((x, y, 0), [(.55, 0), (.65, .8), (.6, .82), (.56, .6)], "wood", 20); k.lathe((x, y, .66), [(.57, 0), (0, .01)], cols[i], 20)
    for i, x in enumerate((-6.3, 6.6)):
        k.post(x, -1.3, 0, 1.9, .05, "wood", 6); k.lathe((x, -1.3, .25), [(.45, 0), (.34, .8), (.28, 1.2), (.1, 1.4)], ("cloth", "indigo")[i], 14); k.tube([(x - .95, -1.3, 1.35), (x, -1.3, 1.6), (x + .95, -1.3, 1.35)], [.2, .14, .2], ("cloth", "indigo")[i], 10)
    person(k, -1.6, -2.6, 0, .3, "plum", "gold", arm=.25)
    k.done("tailor")


def shrine():
    k = Kit(5, (22, 14, 5), -9)
    k.box((0, 1, .5), (12.5, 10, 1.1), "stone")
    steps(k, 0, -4.0, 0, 1.0, 4.4)
    storey(k, 0, 2.2, 1.05, 8.4, 6, 3.4, "white", "red", door=3.4)
    for x in (-4.6, -1.9, 1.9, 4.6):
        k.post(x, -2.4, 1.05, 3.5, .22, "red", 14)
    k.box((0, -2.4, 4.4), (10, .3, .4), "red")
    roof(k, (0, .8, 4.6), 13.5, 10.6, 3.9, "tileR", 1.0)
    rail(k, (-5.9, -3.7, 1.05), (-2.5, -3.7, 1.05)); rail(k, (2.5, -3.7, 1.05), (5.9, -3.7, 1.05))
    pts = [(-3 + 6 * i / 20, -2.75, 4.2 - math.cos((i / 20 - .5) * math.pi) * .55) for i in range(21)]
    k.tube(pts, [.12 + .2 * math.cos((i / 20 - .5) * math.pi) for i in range(21)], "straw", 10)
    # chests of presents
    for x, y, s, m in ((-3.3, -2.9, 1, "wood"), (3.3, -2.9, 1, "wood"), (0, -1.9, 1.35, "red")):
        k.box((x, y, 1.05 + .32 * s), (1.2 * s, .75 * s, .64 * s), m); k.tube([(x - .6 * s, y, 1.05 + .64 * s), (x + .6 * s, y, 1.05 + .64 * s)], .375 * s, m, 16)
        for q in (-.45, .45):
            k.box((x + q * s, y - .02, 1.05 + .32 * s), (.1 * s, .8 * s, .66 * s), "gold"); k.tube([(x + (q - .05) * s, y, 1.05 + .64 * s), (x + (q + .05) * s, y, 1.05 + .64 * s)], .40 * s, "gold", 16)
        k.box((x, y - .4 * s, 1.05 + .6 * s), (.2 * s, .08, .26 * s), "gold")
    # the great bell in its own little house
    b = Kit(5); b.M = k.M @ Matrix.Translation((-9.3, -2.2, 0))
    b.box((0, 0, .3), (4.2, 4.2, .7), "stone")
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.tube([(sx * 1.6, sy * 1.6, .6), (sx * 1.4, sy * 1.4, 4.0)], .16, "red", 10)
    b.box((0, 0, 3.9), (3.4, 3.4, .25), "red")
    roof(b, (0, 0, 4.1), 5.8, 5.7, 2.2, "tileR", .7)
    b.lathe((0, 0, 1.55), [(.95, 0), (.98, .12), (.86, .3), (.80, 1.2), (.62, 1.65), (.2, 1.85), (.12, 2.3)], "bronze", 28)
    b.lathe((0, 0, 1.55), [(.90, .42), (.89, .55)], "gold", 28)
    b.done("bell")
    for sx in (-1, 1):
        stonelamp(k, sx * 3.4, -5.6, 0, 1.2)
    person(k, 1.4, -6.6, 0, 3.0, "white", "cloth"); person(k, -1.0, -7.2, 0, 2.8, "saffron", "dark", hat=True)
    k.done("shrine")


def library():
    k = Kit(2, (-9.5, 35, 11))
    k.lathe((0, 0, 0), [(8.2, -1.5), (8.0, .9), (0, .9)], "wall", 8)
    z, w = .9, 8.4
    for i in range(5):
        s = 1 - i * .125
        hh = 3.1 * (1 - i * .05)
        storey(k, 0, 0, z, w * s, w * s, hh, "white" if i % 2 else "plaster", "red", door=2.6 if i == 0 else 0)
        if i:
            r = w * s / 2 + .75
            k.box((0, 0, z + .02), (r * 2, r * 2, .14), "red")
            for a, b in (((-r, -r), (r, -r)), ((r, -r), (r, r)), ((-r, r), (-r, -r))):
                rail(k, (*a, z + .08), (*b, z + .08), .75)
        z += hh
        roof(k, (0, 0, z - .1), w * s + 4.6, w * s + 4.59, 1.55 if i < 4 else 3.0, "tile", .95)
        for sx in (-1, 1):
            lantern(k, sx * (w * s / 2 + 1.9), -(w * s / 2 + 1.9), z + .45, .26, "lampR", .3)
        z += 1.0 if i < 4 else 3.0
    k.tube([(0, 0, z), (0, 0, z + 4.2)], [.14, .04], "gold", 10)
    for i in range(7):
        r = .62 - i * .06
        k.lathe((0, 0, z + .7 + i * .4), [(r * .4, 0), (r, .02), (r, .12), (r * .4, .14)], "gold", 20)
    noren(k, 0, -4.35, 3.6, 2.6, 1.0, "indigo")
    # giant scrolls beside the door
    for sx in (-1, 1):
        x = sx * 5.6
        k.tube([(x, -4.6, .9), (x, -4.6, 3.9)], .5, "white", 18); k.tube([(x, -4.6, .6), (x, -4.6, .95)], .62, "gold", 18); k.tube([(x, -4.6, 3.85), (x, -4.6, 4.2)], .62, "gold", 18); k.tube([(x, -4.6, 2.1), (x, -4.6, 2.6)], .53, "cloth", 18)
    steps(k, 0, -7.2, 0, .9, 3.6)
    k.done("library")


def hall():
    k = Kit(7, (13, 34, 11))
    k.box((0, 0, .5), (20, 11, 1.4), "wall")
    steps(k, 0, -5.4, 0, 1.2, 6)
    storey(k, 0, .6, 1.2, 16.5, 7.6, 3.6, "plaster", "red", door=4.4)
    for i in range(8):
        k.post(-8.4 + i * 2.4, -4.2, 1.2, 3.7, .2, "red", 14)
    k.box((0, -4.2, 4.8), (17.4, .32, .4), "gold")
    roof(k, (0, 0, 5.0), 21, 12.5, 2.4, "tile", 1.1)
    storey(k, 0, .6, 6.6, 9.5, 5.4, 2.6, "white", "red")
    roof(k, (0, .6, 9.2), 14.5, 9.8, 4.0, "tile", 1.2)
    k.box((0, -2.5, 9.0), (3.8, .25, 1.0), "dark"); k.box((0, -2.65, 9.0), (3.4, .06, .75), "gold")
    for sx in (-1, 1):
        for i in range(3):
            x = sx * (3.6 + i * 2.4)
            n = 8
            vs = [Vector((x - .55 + 1.1 * j / 3, -4.45 - .05 * math.sin(r + j), 4.6 - 2.9 * r / n)) for r in range(n + 1) for j in range(4)]
            k.add(vs, [(r * 4 + j, (r + 1) * 4 + j, (r + 1) * 4 + j + 1, r * 4 + j + 1) for r in range(n) for j in range(3)], ("cloth", "indigo", "cloth")[i], True)
            k.quad([(x - .32, -4.56, 3.4), (x, -4.56, 3.02), (x + .32, -4.56, 3.4), (x, -4.56, 3.78)], "gold")
        flag(k, sx * 10.6 - .4, -5.6, 0, 7.6, "cloth", 1.2)
    # the winners' steps with three golden cups
    for x, h in ((-1.9, .8), (0, 1.25), (1.9, .55)):
        k.box((x, -8.6, h / 2), (1.8, 1.5, h), "stone")
        k.lathe((x, -8.6, h), [(.34, 0), (.3, .1), (.09, .2), (.09, .45), (.36, .7), (.42, 1.15), (.38, 1.15), (.3, .75), (0, .6)], "gold", 20)
    k.done("hall")


# ---------- the ground, the river and everything between ----------
def terrace(x0, x1, y0, y1, z0, z1, top="grass"):
    k = Kit()
    k.box(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2 - .06), (x1 - x0, y1 - y0, z1 - z0), "wall", taper=1)
    k.box(((x0 + x1) / 2, (y0 + y1) / 2 + .2, z1 - .05), (x1 - x0 - .7, y1 - y0 - .7, .16), top)
    k.box(((x0 + x1) / 2, y0 + .12, z1 + .02), (x1 - x0, .7, .3), "stone")
    k.done("terrace")


def cottage(x, y, z, s, turn, tilemat, floors=1):
    k = Kit(0, (x, y, z), turn, s)
    k.box((0, 0, .2), (7.4, 5.8, .5), "stone")
    storey(k, 0, 0, .4, 6.4, 4.8, 2.7, "plaster", "dark", door=1.6)
    zz = 3.1
    if floors > 1:
        roof(k, (0, 0, 3.1), 9, 7.4, 1.2, tilemat, .4, gold=False)
        storey(k, 0, .2, 4.0, 4.8, 3.6, 2.2, "white", "dark"); zz = 6.2
        roof(k, (0, .2, zz), 7.4, 6.2, 2.2, tilemat, .5, gold=False)
    else:
        roof(k, (0, 0, zz), 9.2, 7.6, 2.9, tilemat, .45, gold=False)
    lantern(k, 1.3, -2.9, 3.0, .24, "lampR", .2)
    k.done("cottage")


def land():
    k = Kit()
    k.box((0, 20, -1.0), (400, 100, 2.0), "grass")
    k.box((0, -31.2, -1.35), (400, 3.4, 2.4), "wall"); k.box((0, -32.2, -.1), (400, 1.2, .34), "stone")
    k.box((0, -62, -4), (400, 60, 2), "earth")
    # squares and roads
    k.box((0, -13, .02), (27, 31, .06), "paving"); k.box((0, -12, .03), (90, 5.4, .06), "paving"); k.box((0, -28, .035), (120, 3.6, .06), "paving")
    k.done("land")
    w = Kit(15); w.quad([(-200, -34, -1.7), (-200, -80, -1.7), (200, -80, -1.7), (200, -34, -1.7)][::1], "water"); o = w.done("river")
    terrace(-75, 75, 6, 70, 0, 5); terrace(-44, 44, 26.5, 70, 5, 11)
    k = Kit()
    for a, b, c, d, z in ((-34, 34, 8, 12.5, 5), (-4, 4, 6.4, 26, 5), (-4.5, 6.5, 27, 42, 11), (-18, 24, 26.9, 29.6, 11)):
        k.box(((a + b) / 2, (c + d) / 2, z + .06), (b - a, d - c, .07), "paving")
    steps(k, 0, 6.3, 0, 5.05, 7.0, .36); steps(k, 0, 26.8, 5, 11.05, 6.0, .34)
    for x in (-3.9, 3.9):
        stonelamp(k, x * 1.25, -3.6, 0, 1.3); stonelamp(k, x * 1.2, 14.8, 5, 1.2); stonelamp(k, x * 1.15, 27.6, 11, 1.1)
    # low walls with tiled caps on the terraces
    for z, y, spans in ((5, 6.5, ((-44, -5.5), (5.5, 44))), (11, 27.0, ((-40, -20), (26, 40), (-17, -4.6), (4.6, 22)))):
        for a, b in spans:
            rail(k, (a, y, z), (b, y, z), .8, "red", 1.9)
    # the bridge over the river
    n = 26
    for i in range(n):
        t0, t1 = i / n, (i + 1) / n
        y0, y1 = lerp(-31, -55, t0), lerp(-31, -55, t1)
        z0, z1 = math.sin(t0 * math.pi) * 2.6, math.sin(t1 * math.pi) * 2.6
        k.box((0, (y0 + y1) / 2, (z0 + z1) / 2 - .02), (5.4, .86, .2), "wood", rx=math.atan2(z1 - z0, y1 - y0))
        if i % 3 == 0:
            for sx in (-1, 1):
                k.box((sx * 2.7, y0, z0 + .5), (.22, .22, 1.3), "red"); k.lathe((sx * 2.7, y0, z0 + 1.15), [(.13, 0), (.18, .1), (.03, .32)], "gold", 10)
    for sx in (-1, 1):
        for dz in (.45, .95, -.25):
            k.tube([(sx * 2.7, lerp(-31, -55, i / n), math.sin(i / n * math.pi) * 2.6 + dz) for i in range(n + 1)], .09 if dz > 0 else .2, "red", 8)
    # strings of lanterns over the main road
    for y, z, w2 in ((-2.6, 0, 7.4), (-26.5, 0, 9), (16.5, 5, 6)):
        for sx in (-1, 1):
            k.post(sx * w2, y, z, 5.4, .1, "red", 8)
        pts = [Vector((lerp(-w2, w2, i / 20), y, z + 5.2 - 1.0 * math.sin(math.pi * i / 20))) for i in range(21)]
        k.tube(pts, .02, "dark", 4)
        for i in range(2, 20, 2):
            lantern(k, *pts[i], .25, "lampR" if i % 4 else "lamp", .08)
    for x in (-15.5, -36, -52, 15.5, 36, 52):
        stonelamp(k, x, -29.4, 0, 1.2)
    # people on their way
    robes = ["indigo", "cloth", "plum", "teal", "saffron", "white", "wood"]
    for x, y, z in ((-12.8, -22, 0), (-11.8, -21.4, 0), (12.6, -21, 0), (-15.6, -13, 0), (-16.8, -12.2, 0), (15.0, -11.6, 0), (1.6, -28, 0), (-1.0, -34.6, 1.25), (1.2, -37.5, 1.95), (-7, -28.4, 0), (22, -28, 0), (23, -27.4, 0), (-30, -28, 0), (1.5, 9.8, 5), (-9.6, 10.2, 5), (9.8, 10.6, 5), (-.8, 21, 5), (1.6, 29, 11), (3.2, 29.8, 11), (-38, -14, 0), (38, -13, 0)):
        person(k, x, y, z, rnd.uniform(0, tau), rnd.choice(robes), rnd.choice(robes), rnd.random() < .35)
    # stones on the banks
    for _ in range(90):
        x = rnd.uniform(-80, 80)
        if abs(x) > 4.5:
            boulder(k, x, -33.6 - rnd.random() * 1.6, -1.7, rnd.uniform(.3, 1.1))
    for x, y, z, r in ((-13.5, 24.5, 5, 1.6), (12, 23.5, 5, 1.4), (-35, 9.5, 5, 1.2), (36, 9.6, 5, 1.5), (-14, 3.2, 0, 1.3), (14.5, 3.4, 0, 1.5), (-13.2, 4.2, 0, .8), (-24, 40, 11, 2), (28, 38, 11, 2.2)):
        boulder(k, x, y, z + .2, r)
    k.done("things")
    for c in ((-41, -12, 0, 1.15, 26, "tile", 2), (-54, -7, 0, 1.2, 20, "tileR", 1), (41, -12, 0, 1.15, -26, "tile", 2), (54, -7, 0, 1.2, -22, "tileG", 1), (-40, -2, 0, 1.0, 10, "tileR", 1), (40.5, -2, 0, 1.0, -10, "tile", 1),
              (-41, 15, 5, 1.15, 16, "tileR", 2), (-52, 20, 5, 1.2, 20, "tile", 1), (41, 15, 5, 1.15, -16, "tile", 2), (52, 21, 5, 1.2, -20, "tileR", 1), (-27, 32, 11, 1.1, 10, "tile", 2), (-36, 37, 11, 1.2, 14, "tileR", 2), (31, 33, 11, 1.1, -10, "tileR", 2), (38, 39, 11, 1.2, -12, "tile", 2), (-13, 52, 11, 1.2, 0, "tileR", 2), (3, 50, 11, 1.2, 0, "tile", 2), (-66, 4, 0, 1.2, 24, "tile", 2), (66, 4, 0, 1.2, -24, "tileR", 2)):
        cottage(*c)
    for t in ((-13.2, 2.2, 0, 9, "maple"), (13.6, 2.4, 0, 9, "cherry"), (-34.5, -20, 0, 8, "cherry"), (35, -20, 0, 8.5, "maple"), (-17.6, -24.5, 0, 6.5, "maple"), (18, -24.6, 0, 6.5, "cherry"), (-10.6, 20.5, 5, 8, "cherry"), (9.6, 20.6, 5, 8, "maple"), (-35, 23, 5, 9, "maple"), (35.5, 23, 5, 9, "cherry"), (-21, 38, 11, 9, "maple"), (26.5, 42, 11, 10, "maple"), (-48, -20, 0, 9, "maple"), (49, -20, 0, 9, "green"), (2.2, 45, 11, 8, "cherry"), (-31, 3, 0, 7, "green"), (31.5, 3, 0, 7, "green"), (-60, -18, 0, 9, "green"), (61, -18, 0, 9, "maple")):
        tree(*t)
    # firs behind and beside the houses
    for _ in range(900):
        x, y = rnd.uniform(-130, 130), rnd.uniform(45, 114)
        z = hill(x, y)
        pine(x, y, z, rnd.uniform(7, 13))
    for _ in range(150):
        s = rnd.choice((-1, 1)); x, y = s * rnd.uniform(58, 110), rnd.uniform(-26, 42)
        pine(x, y, max(0, hill(x, y)), rnd.uniform(6, 11))
    slope()
    garden()
    grasses()


def hill(x, y):
    a = max(0, y - 44) * .27 + max(0, abs(x) - 56) * .24
    return (11 if y > 27 and abs(x) < 44 else 5 if y > 6 and abs(x) < 75 else 0) * (1 if a < .01 else 1) + a * (.75 + .25 * math.sin(x * .06 + 1) * math.cos(y * .05)) - .3


def garden():
    """Bushes along the walls, flower beds and stepping stones on the lawns."""
    k = Kit()
    rows = [(x, 5.2, 0) for x in range(-34, 35, 3) if abs(x) > 5] + [(x, 25.6, 5) for x in range(-33, 34, 3) if abs(x) > 5] + [(s * 14.6, y, 0) for s in (-1, 1) for y in range(-26, 0, 4) if abs(y + 12) > 3.4] + [(x, -30, 0) for x in range(-60, 61, 5)]
    for x, y, z in rows:
        r = rnd.uniform(.55, 1.05)
        leaves(k, (x + rnd.uniform(-.8, .8), y + rnd.uniform(-.5, .3), z + r * .45), r, 420, "green", .13, .75)
        if rnd.random() < .5:
            leaves(k, (x + rnd.uniform(-1, 1), y - .6, z + .4), .6, 150, rnd.choice(("cherry", "maple")), .10, .7)
    for x, y, z, w, d in ((-21, -21, 0, 5, 2.2), (22, -20.4, 0, 5, 2.2), (-19, -5, 0, 2.4, 3), (19.4, -4.6, 0, 2.4, 3), (-9, 23.5, 5, 3, 1.4), (15, 20.6, 5, 2, 2)):
        for _ in range(620):
            a, q = rnd.uniform(0, tau), math.sqrt(rnd.random())
            px, py, h = x + math.cos(a) * q * w / 2, y + math.sin(a) * q * d / 2, rnd.uniform(.25, .5)
            k.add([Vector((px - .02, py, z)), Vector((px + .02, py, z)), Vector((px, py, z + h))], [(0, 1, 2)], "blade")
            m = ("white", "saffron", "cloth", "plum")[int((math.sin(px * 1.1) + math.sin(py * 1.7 + 1) + 2) * .99) % 4]
            for j in range(5):
                b, r = tau * j / 5 + a, .085
                k.add([Vector((px, py, z + h)), Vector((px + math.cos(b - .5) * r, py + math.sin(b - .5) * r, z + h + .03)), Vector((px + math.cos(b + .5) * r, py + math.sin(b + .5) * r, z + h + .03))], [(0, 1, 2)], m)
        for i in range(16):
            a = tau * i / 16
            boulder(k, x + math.cos(a) * (w / 2 + .25), y + math.sin(a) * (d / 2 + .25), z, rnd.uniform(.16, .28))
    k.done("garden")


def slope():
    k = Kit()
    n, m = 90, 34
    vs = [Vector((-150 + 300 * i / n, 43 + 72 * j / m, hill(-150 + 300 * i / n, 43 + 72 * j / m))) for j in range(m + 1) for i in range(n + 1)]
    k.add(vs, [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(m) for i in range(n)], "grass", True)
    k.done("slope")


def grasses():
    vs, fs = [], []
    zones = [((-75, 75), (-30.6, -2), 0, 26000), ((-44, 44), (7, 26), 5, 13000), ((-40, 40), (28, 43), 11, 7000)]
    for (x0, x1), (y0, y1), z, n in zones:
        for _ in range(n):
            x, y = rnd.uniform(x0, x1), rnd.uniform(y0, y1)
            if z == 0 and (abs(x) < 13.8 and y < 2.6 or abs(y + 12) < 2.9 or abs(y + 28) < 2) or z == 5 and (abs(x) < 4.2 or 7.8 < y < 12.7) or z == 11 and (y < 29.8 or abs(x - 1) < 5.7):
                continue
            h, a, b = rnd.uniform(.16, .42), rnd.uniform(0, tau), rnd.uniform(-.2, .2)
            dx, dy = math.cos(a) * .05, math.sin(a) * .05
            i = len(vs)
            vs += [Vector((x - dx, y - dy, z)), Vector((x + dx, y + dy, z)), Vector((x + b, y + b, z + h))]; fs.append((i, i + 1, i + 2))
    k = Kit(); k.add(vs, fs, "blade"); k.done("blades")


# ---------- light, camera, pictures ----------
LIGHT = {
    "day": dict(sun=(-128, 38), k=4.6, c=(1, .93, .80), sky=1.0, lift=.56, back=1.5, exp=.15, look="AgX - Medium High Contrast", lamp=.42),
    "dusk": dict(sun=(-104, 15), k=6.0, c=(1, .55, .27), sky=1.15, lift=.56, back=1.5, exp=.35, look="AgX - Medium High Contrast", lamp=.72),
}


def setting(sky, vista, t):
    sc, L = bpy.context.scene, LIGHT[t]
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    nt = w.node_tree
    im = bpy.data.images.load(sky); im.colorspace_settings.name = "sRGB"
    co = add(nt, "ShaderNodeTexCoord").outputs["Generated"]
    mp = add(nt, "ShaderNodeMapping", {"Vector": co, "Rotation": (0, 0, math.radians(0))}).outputs[0]
    e = add(nt, "ShaderNodeTexEnvironment", {"Vector": mp}, image=im)
    nt.links.new(e.outputs[0], nt.nodes["Background"].inputs[0]); nt.nodes["Background"].inputs[1].default_value = L["sky"]
    # what the camera itself sees behind the forest: the sharp view of the mountains, drawn closer together
    s = add(nt, "ShaderNodeSeparateXYZ", {0: co})
    az = add(nt, "ShaderNodeMath", {0: s.outputs[0], 1: s.outputs[1]}, operation="ARCTAN2").outputs[0]
    el = add(nt, "ShaderNodeMath", {0: s.outputs[2]}, operation="ARCSINE").outputs[0]
    u = add(nt, "ShaderNodeMath", {0: az, 1: 1.9 / math.radians(144), 2: .5}, operation="MULTIPLY_ADD").outputs[0]
    v = add(nt, "ShaderNodeMath", {0: el, 1: 1.9 / math.radians(52), 2: L["lift"]}, operation="MULTIPLY_ADD").outputs[0]
    vi = bpy.data.images.load(vista); vi.colorspace_settings.name = "sRGB"
    pic = add(nt, "ShaderNodeTexImage", {0: add(nt, "ShaderNodeCombineXYZ", {0: u, 1: v}).outputs[0]}, image=vi, extension="EXTEND")
    b2 = add(nt, "ShaderNodeBackground", {0: pic.outputs[0], 1: L["back"]})
    mx = add(nt, "ShaderNodeMixShader", {0: add(nt, "ShaderNodeLightPath").outputs["Is Camera Ray"], 1: nt.nodes["Background"].outputs[0], 2: b2.outputs[0]})
    nt.links.new(mx.outputs[0], nt.nodes["World Output"].inputs[0])
    a, h = map(math.radians, L["sun"])
    d = Vector((math.sin(a) * math.cos(h), math.cos(a) * math.cos(h), math.sin(h)))
    l = bpy.data.lights.new("sun", "SUN"); l.energy, l.color, l.angle = L["k"], L["c"], math.radians(1.2)
    o = bpy.data.objects.new("sun", l); o.rotation_euler = d.to_track_quat("Z", "Y").to_euler(); sc.collection.objects.link(o)
    for n in ("lamp", "lampR", "paper"):
        MATS[n].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value *= L["lamp"]
    c = bpy.data.cameras.new("c"); c.angle = math.radians(60); c.clip_end = 3000
    o = bpy.data.objects.new("c", c); o.location = (0, -80, 30)
    o.rotation_euler = (Vector((0, 12, 15.5)) - o.location).to_track_quat("-Z", "Y").to_euler(); sc.collection.objects.link(o); sc.camera = o
    sc.view_settings.view_transform, sc.view_settings.look, sc.view_settings.exposure = "AgX", L["look"], L["exp"]


def shoot(out, width, samples, t):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    p = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA"):
        try:
            p.compute_device_type = kind; p.get_devices()
            if any(x.type == kind for x in p.devices):
                for x in p.devices:
                    x.use = x.type == kind
                sc.cycles.device = "GPU"; break
        except TypeError:
            pass
    sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.max_bounces = samples, True, 5
    sc.render.resolution_x, sc.render.resolution_y = width, width * 9 // 16
    sc.render.image_settings.file_format = "PNG"
    sc.render.filepath = os.path.join(out, "village-%s.png" % t)
    bpy.ops.render.render(write_still=True)
    # which building, how far away, and where the water is
    m = bpy.data.materials.new("map"); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    i = add(nt, "ShaderNodeObjectInfo").outputs["Object Index"]
    r = add(nt, "ShaderNodeMath", {0: i, 1: 16}, operation="DIVIDE").outputs[0]
    z = add(nt, "ShaderNodeCameraData").outputs["View Z Depth"]
    g = add(nt, "ShaderNodeMapRange", {0: z, 1: 25, 2: 185, 3: 1, 4: 0}).outputs[0]
    b = add(nt, "ShaderNodeMath", {0: i, 1: 14.5}, operation="GREATER_THAN").outputs[0]
    e = add(nt, "ShaderNodeEmission", {0: add(nt, "ShaderNodeCombineColor", {0: r, 1: g, 2: b}).outputs[0]})
    nt.links.new(e.outputs[0], add(nt, "ShaderNodeOutputMaterial").inputs[0])
    bpy.context.view_layer.material_override = m
    for n in sc.world.node_tree.nodes:
        if n.type == "BACKGROUND":
            for q in list(n.inputs[0].links):
                sc.world.node_tree.links.remove(q)
            n.inputs[0].default_value = (0, 0, 0, 1)
    sc.view_settings.view_transform, sc.view_settings.look, sc.view_settings.exposure = "Raw", "None", 0
    sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.max_bounces = 24, False, 0
    sc.render.filepath = os.path.join(out, "village-far.png"); bpy.ops.render.render(write_still=True)  # with soft edges, for the haze
    sc.cycles.samples, sc.cycles.filter_width = 1, .01
    sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
    sc.render.filepath = os.path.join(out, "village-map.png")
    bpy.ops.render.render(write_still=True)
    at = {}
    for o in sc.objects:
        if o.type == "MESH" and 1 <= o.pass_index <= 7:
            q = at.setdefault(PLACES[o.pass_index - 1], [9, 9, -9, -9])
            for c in o.bound_box:
                v = world_to_camera_view(sc, sc.camera, o.matrix_world @ Vector(c))
                q[0], q[1], q[2], q[3] = min(q[0], v.x), min(q[1], 1 - v.y), max(q[2], v.x), max(q[3], 1 - v.y)
    json.dump({k: [round(x, 4) for x in v] for k, v in at.items()}, open(os.path.join(out, "village.json"), "w"))


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:]
    t = a[4] if len(a) > 4 else "day"
    bpy.ops.wm.read_factory_settings(use_empty=True)
    materials()
    for f in (arena, library, dojo, tailor, shrine, market, hall, land):
        f(); print("BUILT", f.__name__, flush=True)
    setting(*(os.path.join(os.path.abspath(a[3]), "%s-%s.webp" % (n, t)) for n in ("sky", "vista")), t)
    shoot(os.path.abspath(a[0]), int(a[1]), int(a[2]), t)
