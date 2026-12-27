"""The pictures of the shop: storm gems, what they come in, jade tokens, ryo and the crest of the Storm Circle.
Everything loose falls into place by itself, then Cycles takes the picture.
blender -b --factory-startup -P art/treasury.py -- web/static/img/s [name ...]"""
import json
import math
import os
import random
import struct
import sys

import bmesh
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Euler, Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
rnd = random.Random(4)
MATS = {}


def lin(c):
    c = [int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c) + (1.,)


def mat(name, colour, metal=0., rough=.4, glass=0., coat=0., glow=0., ior=1.5):
    if name in MATS:
        return MATS[name]
    m = MATS[name] = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"].inputs
    b["Base Color"].default_value = lin(colour); b["Metallic"].default_value = metal; b["Roughness"].default_value = rough; b["IOR"].default_value = ior
    b["Transmission Weight"].default_value = glass; b["Coat Weight"].default_value = coat; b["Coat Roughness"].default_value = .06
    b["Emission Color"].default_value = lin(colour); b["Emission Strength"].default_value = glow
    return m


GEM = lambda: mat("gem", "#9a78ff", rough=.0, glass=1., glow=.05, ior=1.9)
GEM2 = lambda: mat("gem2", "#6f9bff", rough=.0, glass=1., glow=.05, ior=1.9)
GOLD = lambda: mat("gold", "#cf8f2a", 1., .22)
OLD = lambda: mat("old", "#a8762a", 1., .38)
JADE = lambda: mat("jade", "#0d7a52", rough=.25, coat=.7, glass=.15)
BLACK = lambda: mat("black", "#17120f", rough=.28, coat=1.)
RED = lambda: mat("red", "#5a0b08", rough=.32, coat=1.)
SILK = lambda: mat("silk", "#4a0a1c", rough=.6)
NIGHT = lambda: mat("night", "#0c2352", rough=.55, coat=.15)
INSIDE = lambda: mat("inside", "#3a0d18", rough=.8)


def thing(name, bm, m, smooth=False, bevel=0.):
    me = bpy.data.meshes.new(name); bm.normal_update(); bm.to_mesh(me); bm.free()
    for p in me.polygons:
        p.use_smooth = smooth
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); me.materials.append(m)
    if bevel:
        b = o.modifiers.new("b", "BEVEL"); b.width = bevel; b.segments = 3; b.limit_method = "ANGLE"; b.harden_normals = False
    return o


def cut_gem(r=1., tall=1.):
    """A brilliant: the hull of its corner points gives the facets."""
    bm = bmesh.new()
    ring = lambda n, q, z, off=0.: [bm.verts.new((math.cos((i + off) * math.tau / n) * r * q, math.sin((i + off) * math.tau / n) * r * q, z * r * tall)) for i in range(n)]
    ring(8, .56, .36); ring(8, .84, .20, .5); ring(16, 1., .02, .5); ring(16, 1., -.04, .5); ring(8, .55, -.46, .5); bm.verts.new((0, 0, -.86 * r * tall))
    bmesh.ops.convex_hull(bm, input=bm.verts[:]); bmesh.ops.dissolve_limit(bm, angle_limit=.02, verts=bm.verts[:], edges=bm.edges[:]); return bm


def lathe(prof, n=64, wave=None):
    bm = bmesh.new(); rows = []
    for r, z in prof:
        rows.append([bm.verts.new((math.cos(a) * r * (wave(a, z) if wave else 1), math.sin(a) * r * (wave(a, z) if wave else 1), z)) for a in (i * math.tau / n for i in range(n))])
    for a, b in zip(rows, rows[1:]):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    return bm


def box(w, d, h, at=(0, 0, 0)):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.); bmesh.ops.transform(bm, matrix=Matrix.Translation(at) @ Matrix.Diagonal((w, d, h, 1)), verts=bm.verts[:]); return bm


def rod(points, r, m, close=False, taper=None):
    c = bpy.data.curves.new("rod", "CURVE"); c.dimensions = "3D"; c.bevel_depth = r; c.bevel_resolution = 5; c.use_fill_caps = True; s = c.splines.new("NURBS"); s.points.add(len(points) - 1)
    for i, (p, q) in enumerate(zip(s.points, points)):
        p.co = (*q, 1); p.radius = taper(i / (len(points) - 1)) if taper else 1
    s.use_cyclic_u = close; s.use_endpoint_u = not close; s.order_u = 4; s.resolution_u = 6
    o = bpy.data.objects.new("rod", c); bpy.context.scene.collection.objects.link(o); c.materials.append(m); return o


def poly(pts, thick, m, bevel=.03, at=(0, 0, 0)):
    bm = bmesh.new(); f = bm.faces.new([bm.verts.new((x, 0, z)) for x, z in pts]); e = bmesh.ops.extrude_face_region(bm, geom=[f])["geom"]
    bmesh.ops.translate(bm, vec=(0, -thick, 0), verts=[v for v in e if isinstance(v, bmesh.types.BMVert)]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); bmesh.ops.triangulate(bm, faces=[g for g in bm.faces if len(g.verts) > 4])
    o = thing("poly", bm, m, bevel=bevel); o.location = at; return o


BOLT = [(.10, .74), (-.36, -.02), (-.06, .02), (-.22, -.34), (-.46, -.30), (-.10, -.80), (-.02, -.44), (.34, .16), (.06, .12), (.20, .40), (.42, .34)]


# ---------- what falls ----------
def body(o, kind="ACTIVE", shape="CONVEX_HULL", mass=1.):
    bpy.context.view_layer.objects.active = o
    for k in bpy.context.selected_objects:
        k.select_set(False)
    o.select_set(True); bpy.ops.rigidbody.object_add(type=kind); b = o.rigid_body; b.collision_shape = shape; b.mass = mass; b.friction = 1.; b.restitution = 0.; b.use_margin = True; b.collision_margin = .006; b.linear_damping = .12; b.angular_damping = .75


def spill(make, n, at, spread, high=.62, gap=.80):
    """n things let go in layers above a place. Nothing starts inside its neighbour, or the pile would burst."""
    out, layer, z = [], [], 0.
    while len(out) < n:
        for _ in range(60):
            a, r = rnd.uniform(0, math.tau), spread * math.sqrt(rnd.random()); x, y = math.cos(a) * r, math.sin(a) * r
            if all(math.hypot(x - u, y - v) > gap for u, v in layer):
                break
        else:
            layer, z = [], z + high; continue
        layer.append((x, y)); o = make(len(out)); o.location = (at[0] + x, at[1] + y, at[2] + z); o.rotation_euler = [rnd.uniform(-.5, .5), rnd.uniform(-.5, .5), rnd.uniform(0, 6.3)]; body(o); o["at"] = at[:2]; out.append(o)
    return out


def floor(z=0., w=30.):
    o = thing("floor", box(w, w, .4, (0, 0, z - .2)), INSIDE()); body(o, "PASSIVE", "BOX"); o.hide_render = True; return o


def still(o, shape="MESH"):
    body(o, "PASSIVE", shape); return o


def gems(size=.36):
    kinds = [bpy.data.meshes.new("g") for _ in range(3)]
    for me, (s, t) in zip(kinds, ((1., 1.), (.82, 1.1), (1.18, .94))):
        bm = cut_gem(size * s, t); bm.to_mesh(me); bm.free()

    def make(i):
        me = kinds[i % 3]; o = bpy.data.objects.new("gem", me.copy()); o.data.materials.append(GEM() if rnd.random() < .72 else GEM2()); bpy.context.scene.collection.objects.link(o); return o
    return make


def coin(i=0):
    R, H, T = .42, .13, .055; bm = bmesh.new(); n = 48; rows = []
    ring = lambda r, z: [bm.verts.new((math.cos(k * math.tau / n) * r, math.sin(k * math.tau / n) * r, z)) for k in range(n)]
    sq = lambda s, z: [bm.verts.new((math.cos(a) * min(s / max(abs(math.cos(a)), 1e-6), s / max(abs(math.sin(a)), 1e-6)), math.sin(a) * min(s / max(abs(math.cos(a)), 1e-6), s / max(abs(math.sin(a)), 1e-6)), z)) for a in (k * math.tau / n for k in range(n))]
    rows = [sq(H, T), sq(H * 1.42, T), sq(H * 1.5, T * .6), ring(R * .80, T * .6), ring(R * .86, T), ring(R * .97, T), ring(R, T * .7)]; rows += [sq(H, -T), sq(H * 1.42, -T), sq(H * 1.5, -T * .6), ring(R * .80, -T * .6), ring(R * .86, -T), ring(R * .97, -T), ring(R, -T * .7)][::-1]; rows.append(rows[0])
    for a, b in zip(rows, rows[1:]):
        for k in range(n):
            bm.faces.new((a[k], b[k], b[(k + 1) % n], a[(k + 1) % n]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); return thing("coin", bm, GOLD())


def token(i=0):
    """A jade tablet in a gold frame with the forked bolt on both sides."""
    s = .34; o = thing("token", box(s * 2, s * 2, .13), JADE(), bevel=.045); parts = [o]
    f = thing("frame", box(s * 2.12, s * 2.12, .07), GOLD(), bevel=.03); parts.append(f)
    for q in (1, -1):
        b = poly([(x * .30, z * .30) for x, z in BOLT], .02, GOLD(), bevel=.004); b.rotation_euler = (math.radians(-90 * q), 0, 0); b.location = (0, 0, .062 * q); parts.append(b)
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); bm = bmesh.new(); me = bpy.data.meshes.new("token"); me.materials.append(JADE()); me.materials.append(GOLD())
    for k, p in enumerate(parts):
        t = bpy.data.meshes.new_from_object(p.evaluated_get(dg)); t.transform(p.matrix_world); at = len(bm.faces); bm.from_mesh(t); bm.faces.ensure_lookup_table()
        for g in bm.faces[at:]:
            g.material_index = 1 if k else 0
    for p in parts:
        bpy.data.objects.remove(p, do_unlink=True)
    bm.to_mesh(me); bm.free(); o = bpy.data.objects.new("token", me); bpy.context.scene.collection.objects.link(o); return o


def many(make):
    first = make(); me = first.data; bpy.data.objects.remove(first, do_unlink=True)

    def again(i):
        o = bpy.data.objects.new("copy", me); bpy.context.scene.collection.objects.link(o); return o
    return again


def fence(w, d, h):
    """Unseen walls above the edge, so that nothing falls out while it fills."""
    for x, y, a, b in ((0, -d / 2, w, .1), (0, d / 2, w, .1), (-w / 2, 0, .1, d), (w / 2, 0, .1, d)):
        o = still(thing("fence", box(a, b, 1.6, (x, y, h + .84)), INSIDE()), "BOX"); o.hide_render = True


def box_fill(make, n, w, d, h, gap):
    """Falls in rows into a box, heaped a little higher than its edge."""
    nx, ny = int(w / gap) + 1, int(d / gap) + 1
    for i in range(n):
        x, y, z = i % nx, i // nx % ny, i // (nx * ny); o = make(i); o.location = ((x - (nx - 1) / 2) * gap * .96 + rnd.uniform(-.03, .03), (y - (ny - 1) / 2) * gap * .96 + rnd.uniform(-.03, .03), h - .02 + z * .62); o.rotation_euler = [rnd.uniform(-.6, .6), rnd.uniform(-.6, .6), rnd.uniform(0, 6)]; body(o); o["at"] = (0, 0)


# ---------- the pictures ----------
def s_gem():
    o = thing("gem", cut_gem(1., 1.06), GEM()); o.rotation_euler = (math.radians(24), math.radians(-12), .2); return dict(settle=0, look=(0, -1, .28), catch=False)


def s_handful():
    floor(); mound(.7, .30); spill(gems(), 10, (0, 0, .75), .62); return dict(settle=80, keep=1.3)


def pouch_shape():
    fold = lambda a, z: 1 + (.055 * math.sin(a * 13 + 1.3 * math.sin(a * 2)) + .03 * math.sin(a * 7 + 1)) * min(1, max(0, (z - .35) / .8)) + .018 * math.sin(a * 3 + z * 4)
    prof = [(.02, .0), (.7, .0), (1.02, .08), (1.26, .32), (1.33, .62), (1.24, .92), (1.02, 1.18), (.86, 1.33), (.84, 1.42), (.96, 1.55), (1.12, 1.70), (1.18, 1.80)]
    return lathe(prof, 160, fold)


def s_pouch():
    o = thing("pouch", pouch_shape(), SILK(), True); so = o.modifiers.new("s", "SOLIDIFY"); so.thickness = .035; sub = o.modifiers.new("u", "SUBSURF"); sub.levels = sub.render_levels = 1; floor()
    rod([(math.cos(a) * (.90 + .03 * math.sin(a * 9)), math.sin(a) * (.90 + .03 * math.sin(a * 9)), 1.385 + .02 * math.sin(a * 5)) for a in (i * math.tau / 40 for i in range(40))], .052, GOLD(), True)
    for q in (-1, 1):
        rod([(q * .05, -.90, 1.38), (q * .20, -1.10, 1.30), (q * .30, -1.36, .98), (q * .34, -1.44, .62)], .036, GOLD()); k = thing("knot", lathe([(.0, .12), (.07, .09), (.09, 0), (.06, -.08), (.075, -.12), (.10, -.42), (.0, -.42)], 20), GOLD(), True); k.location = (q * .34, -1.44, .58)
    lid = thing("lid", lathe([(.0, 1.36), (.86, 1.36)], 40), INSIDE()); still(lid); wall = thing("wall", lathe([(1.0, 1.3), (1.10, 2.2)], 40), INSIDE()); still(wall); wall.hide_render = True
    g = gems(.33); spill(g, 15, (0, 0, 1.75), .55, gap=.70)
    for x, y in ((-1.55, -.75), (1.62, -.55), (1.25, -1.25), (-1.05, -1.42)):
        spill(g, 1, (x, y, .4), .05)
    return dict(settle=100, keep=1.05)


def crate(w, d, h, m, t=.10, trim=None):
    """An open box standing on z 0, with fittings on its edges."""
    for a in (box(w, t, h, (0, -d / 2 + t / 2, h / 2)), box(w, t, h, (0, d / 2 - t / 2, h / 2)), box(t, d, h, (-w / 2 + t / 2, 0, h / 2)), box(t, d, h, (w / 2 - t / 2, 0, h / 2)), box(w, d, t, (0, 0, t / 2))):
        still(thing("wall", a, m, bevel=.018), "BOX")
    e = .028
    for x in (-1, 1):
        for y in (-1, 1):
            thing("post", box(.17, .17, h + e * 2, (x * (w / 2 - .06), y * (d / 2 - .06), h / 2)), trim, bevel=.015)
    for y in (-1, 1):
        thing("rail", box(w + e, .13, .10, (0, y * (d / 2 - .045), h)), trim, bevel=.02); thing("rail", box(w + e, .13, .12, (0, y * (d / 2 - .045), .06)), trim, bevel=.02)
    for x in (-1, 1):
        thing("rail", box(.13, d + e, .10, (x * (w / 2 - .045), 0, h)), trim, bevel=.02); thing("rail", box(.13, d + e, .12, (x * (w / 2 - .045), 0, .06)), trim, bevel=.02)


def wave_line(w, y, z, amp, n, m, r=.02):
    rod([(-w / 2 + w * i / (n * 8), y, z + amp * math.sin(i * math.tau / 8)) for i in range(n * 8 + 1)], r, m)


def s_casket():
    w, d, h = 2.5, 1.7, 1.0; floor(); crate(w, d, h, BLACK(), trim=GOLD())
    m = Matrix.Translation((0, d / 2 - .02, h + .05)) @ Matrix.Rotation(math.radians(-112), 4, "X")
    for bm, k in ((box(w, d, .09, (0, -d / 2, .20)), BLACK()), (box(w, .09, .20, (0, -d + .045, .10)), BLACK()), (box(.09, d, .20, (-w / 2 + .045, -d / 2, .10)), BLACK()), (box(.09, d, .20, (w / 2 - .045, -d / 2, .10)), BLACK()), (box(w - .12, d - .12, .02, (0, -d / 2, .145)), SILK()), (box(w + .03, .10, .07, (0, -d + .03, 0)), GOLD()), (box(.10, d, .07, (-w / 2 + .03, -d / 2, 0)), GOLD()), (box(.10, d, .07, (w / 2 - .03, -d / 2, 0)), GOLD())):
        o = thing("lid", bm, k, bevel=.015); o.matrix_world = m
    b = poly([(x * .42, z * .42) for x, z in BOLT], .035, GOLD(), bevel=.008, at=(0, -d / 2, h * .52)); thing("ring", lathe([(.40, 0), (.44, .02), (.46, 0), (.44, -.02), (.40, 0)], 48), GOLD(), True).matrix_world = Matrix.Translation((0, -d / 2 - .01, h * .52)) @ Matrix.Rotation(math.pi / 2, 4, "X"); del b
    for q in (-1, 1):
        wave_line(.62, -d / 2 - .012, h * .30, .035, 2, GOLD(), .014) if q < 0 else None
        rod([(q * .62 + .12 * math.cos(a) * a / 9, -d / 2 - .012, h * .58 + .12 * math.sin(a) * a / 9) for a in (i * .45 for i in range(24))], .014, GOLD())
    still(thing("bed", box(w - .2, d - .2, .1, (0, 0, h - .42)), INSIDE()), "BOX"); still(thing("back", box(w, .1, 1.4, (0, d / 2 + .06, h + .7)), INSIDE()), "BOX").hide_render = True
    fence(w - .1, d - .1, h); g = gems(.33); box_fill(g, 26, w - .8, d - .8, h, .74)
    for x, y in ((-1.62, -.95), (1.5, -1.2), (.55, -1.42)):
        spill(g, 1, (x, y, .4), .05)
    return dict(settle=130, keep=1.5)


def s_chest():
    w, d, h = 3.2, 2.0, 1.25; floor(); crate(w, d, h, RED(), t=.13, trim=OLD())
    for x in (-.62, .62):
        thing("band", box(.20, .05, h, (x, -d / 2 - .01, h / 2)), OLD(), bevel=.015)
        for z in (.22, .55, .88):
            s = thing("stud", lathe([(0, .05), (.05, .035), (.07, 0)], 18), GOLD(), True); s.matrix_world = Matrix.Translation((x, -d / 2 - .035, z)) @ Matrix.Rotation(math.pi / 2, 4, "X")
    lock = thing("lock", box(.56, .08, .60, (0, -d / 2 - .03, h * .60)), GOLD(), bevel=.03); del lock; poly([(x * .24, z * .24) for x, z in BOLT], .03, NIGHT(), bevel=.005, at=(0, -d / 2 - .07, h * .60))
    m = Matrix.Translation((0, d / 2, h + .06)) @ Matrix.Rotation(math.radians(-104), 4, "X"); n = 16  # the arched lid stands open behind
    for a0, a1, r, k in ((0, w, d / 2, RED()), (-w / 2 + .09, .20, d / 2 + .03, OLD()), (w / 2 - .09, .20, d / 2 + .03, OLD()), (-.62, .20, d / 2 + .025, OLD()), (.62, .20, d / 2 + .025, OLD())):
        bm = bmesh.new(); rows = [[bm.verts.new((a0 + q * a1 / 2, -d / 2 - math.cos(i / n * math.pi) * rr, math.sin(i / n * math.pi) * rr * .72)) for i in range(n + 1)] for q, rr in ((-1, r), (1, r), (1, r - .11), (-1, r - .11))]
        for p, q in zip(rows, rows[1:] + rows[:1]):
            for i in range(n):
                bm.faces.new((p[i], q[i], q[i + 1], p[i + 1]))
        for i in (0, n):
            bm.faces.new([row[i] for row in rows])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); thing("arch", bm, k, bevel=.012).matrix_world = m
    for q in (-1, 1):
        bm = bmesh.new(); bm.faces.new([bm.verts.new((q * (w / 2 - .06), -d / 2 - math.cos(i / n * math.pi) * (d / 2 - .02), math.sin(i / n * math.pi) * (d / 2 - .02) * .72)) for i in range(n + 1)]); thing("end", bm, RED()).matrix_world = m
    still(thing("bed", box(w - .26, d - .26, .1, (0, 0, h - .5)), INSIDE()), "BOX"); still(thing("back", box(w, .1, 1.8, (0, d / 2 + .06, h + .9)), INSIDE()), "BOX").hide_render = True
    fence(w - .1, d - .1, h); g, c = gems(.36), many(coin); box_fill(lambda i: g(i) if i % 5 else c(i), 48, w - 1., d - 1., h, .84)
    for x, y in ((-1.9, -1.05), (-1.35, -1.55), (1.75, -1.3), (.55, -1.75), (2.1, -.7)):
        spill(g, 1, (x, y, .4), .05)
    for x, y in ((1.15, -1.65), (-.55, -1.6), (-2.2, -.5)):
        spill(c, 1, (x, y, .4), .05)
    return dict(settle=150, keep=1.9)


def dragon():
    """The head the water dragon has in the game, cast in gold."""
    b = open(os.path.join(HERE, "..", "web", "static", "parts", "wyrm.bin"), "rb").read(); n = struct.unpack_from("<I", b)[0]; head = json.loads(b[4:4 + n]); at = 4 + n; out = []
    for e in head["meshes"]:
        p = struct.unpack_from(f"<{e['n'] * 3}f", b, at + e["pos"]); cnt = e["i"]; ix = struct.unpack_from(f"<{cnt}{'I' if e['big'] else 'H'}", b, at + e["idx"]); me = bpy.data.meshes.new(e["name"]); me.from_pydata([(p[i], -p[i + 2], p[i + 1]) for i in range(0, len(p), 3)], [], [ix[i:i + 3] for i in range(0, cnt, 3)]); me.validate(); o = bpy.data.objects.new(e["name"], me); bpy.context.scene.collection.objects.link(o); me.materials.append(GOLD())
        for f in me.polygons:
            f.use_smooth = True
        w = o.modifiers.new("w", "WELD"); w.merge_threshold = .0008; out.append(o)
    return out


def s_vault():
    floor(); hill = thing("hill", lathe([(0, 1.25), (.7, 1.05), (1.5, .55), (2.3, .12), (2.6, 0)], 40), INSIDE()); still(hill)
    m = Matrix.Translation((.1, .05, 2.45)) @ Euler((math.radians(-14), 0, math.radians(-26))).to_matrix().to_4x4() @ Matrix.Scale(2.0, 4)
    for o in dragon():
        o.matrix_world = m
    neck = thing("neck", lathe([(.50, 0), (.56, 1.1), (.60, 2.2)], 40), GOLD(), True); neck.matrix_world = Matrix.Translation((.0, 1.55, .35)) @ Matrix.Rotation(math.radians(14), 4, "X"); still(thing("post", lathe([(.8, 0), (.8, 3)], 24), INSIDE())).hide_render = True; bpy.data.objects["post"].location = (.0, 1.3, .6)
    g, c = gems(.38), many(coin); spill(lambda i: c(i) if i % 5 < 2 else g(i), 210, (0, -.35, 1.6), 2.1, .55, .88); return dict(settle=190, keep=2.9, look=(0, -1, .34))


def mound(w, h):
    """An unseen hill that holds a heap up."""
    o = thing("mound", lathe([(0, h), (w * .4, h * .82), (w * .75, h * .36), (w, 0)], 32), INSIDE()); still(o); o.hide_render = True


def heap(make, n, spread, hill, gap):
    floor(); hill and mound(spread * 1.25, hill); spill(make, n, (0, 0, hill + .5), spread, .5, gap); return dict(settle=80 + n, keep=spread * 1.9)


def s_crest():
    face = Matrix.Rotation(math.pi / 2, 4, "X"); parts = [thing("disc", lathe([(0, .02), (.86, .02), (.88, -.06), (0, -.06)], 96), NIGHT()), thing("rim", lathe([(.86, -.06), (.86, .07), (.89, .10), (.93, .07), (.98, .07), (1.03, .13), (1.09, .13), (1.14, .06), (1.14, -.06), (.86, -.06)], 128), GOLD(), True)]
    for i in range(36):
        a = i * math.tau / 36; parts.append(thing("tick", box(.022, .055, .03, (0, .955, .085)), OLD(), bevel=.004)); parts[-1].matrix_world = Matrix.Rotation(a, 4, "Z")
    for o in parts:
        o.matrix_world = face @ o.matrix_world
    for q in (-1, 1):  # clouds that roll in from both sides
        for cx, cz, r, turn in ((.50, -.40, .20, 1), (.68, -.12, .13, 1), (.26, -.62, .15, 1), (.60, .18, .09, 1)):
            rod([(q * (cx + math.cos(a) * r * (1 - a / 15)), -.045, cz + math.sin(a) * r * (1 - a / 15)) for a in (-.9 + i * .42 for i in range(26))], .026, GOLD(), taper=lambda u: 1 - .6 * u)
        rod([(q * (.80 - .10 * math.cos(i * .9)), -.045, -.30 + i * .11) for i in range(3)], .02, GOLD())
    poly([(x * .94, z * .94 + .03) for x, z in BOLT], .13, mat("bolt", "#ffd46a", 1., .16), bevel=.022, at=(0, -.03, 0)); return dict(settle=0, look=(-.20, -1, .10), catch=False)


# ---------- what a fighter carries in the pouch ----------
RICE = lambda: mat("rice", "#efe9dc", rough=.55, coat=.1)
NORI = lambda: mat("nori", "#0f1d14", rough=.5, coat=.3)
CLAY = lambda: mat("clay", "#6d3a22", rough=.35, coat=.6)
TEA = lambda: mat("tea", "#ff6a1c", rough=.05, coat=1., glow=2.2)
BUN = lambda: mat("bun", "#b98d5c", rough=.7)
SEED = lambda: mat("seed", "#4a2c16", rough=.6)
LEAF = lambda: mat("leaf", "#2f7d4a", rough=.45, coat=.3)
SALVE = lambda: mat("salve", "#7fe0b8", rough=.3, coat=.8, glow=.25)
FLASK = lambda: mat("flask", "#9fe8c8", rough=.0, glass=1., ior=1.45)
TONIC = lambda: mat("tonic", "#39d08a", rough=.0, glass=.6, glow=.5)
CORK = lambda: mat("cork", "#a9773f", rough=.8)
FIVE = ["#d8372b", "#57b98a", "#7f8cff", "#c08a3e", "#3fa3d8"]


def onigiri(at, yaw, k=1.):
    """A rounded triangle of rice, pressed by hand, with a strip of seaweed."""
    bm = bmesh.new(); n, m = 60, 24; rows = []
    for j in range(m + 1):
        v = -math.pi / 2 + math.pi * j / m; rows.append([])
        for i in range(n):
            a = i * math.tau / n; e = (a + math.pi / 2 + math.pi / 3) % (math.tau / 3) - math.pi / 3; r = ((.50 / math.cos(e)) ** -7 + .74 ** -7) ** (-1 / 7); q = max(0., math.cos(v)) ** .42
            rows[-1].append(bm.verts.new((math.cos(a) * r * q + rnd.uniform(-.006, .006), math.sin(v) * .27 + rnd.uniform(-.008, .008), math.sin(a) * r * q + rnd.uniform(-.006, .006))))
    for a, b in zip(rows, rows[1:]):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    o = thing("rice", bm, RICE(), True); s = thing("nori", box(.42, .60, .66, (0, 0, -.22)), NORI(), bevel=.05)
    for x in (o, s):
        x.scale = (k,) * 3; x.location = (at[0], at[1], .52 * k); x.rotation_euler = (0, 0, yaw)


def s_riceball():
    still(thing("plate", lathe([(0, .02), (.95, .02), (1.35, .12), (1.38, .15), (.95, .06), (0, .05)], 64), BLACK(), True)); onigiri((-.42, .10), .25); onigiri((.44, -.12), -.35, .92); return dict(settle=1, exp=-1.15, look=(-.15, -1, .55))


def s_embertea():
    thing("bowl", lathe([(0, 0), (.36, 0), (.38, .12), (.62, .22), (.86, .55), (.90, .95), (.84, .95), (.80, .58), (.56, .30), (0, .26)], 72), CLAY(), True); thing("tea", lathe([(0, .78), (.83, .78)], 64), TEA(), True)
    thing("rim", lathe([(.905, .90), (.92, .95), (.87, .985), (.835, .95)], 72), GOLD(), True); thing("saucer", lathe([(0, .0), (.8, .0), (1.2, .10), (1.2, .14), (.8, .04), (0, .04)], 64), BLACK(), True)
    return dict(settle=1, exp=-1.15, look=(-.15, -1, .75))


def s_willowsalve():
    thing("jar", lathe([(0, 0), (.62, 0), (.80, .18), (.82, .50), (.70, .66), (.66, .66), (.74, .48), (.70, .2), (0, .12)], 72), mat("celadon", "#3c6f8a", rough=.15, coat=1.), True); thing("salve", lathe([(0, .62), (.3, .64), (.70, .56)], 48, lambda a, z: 1 + .02 * math.sin(a * 5)), SALVE(), True)
    lid = thing("lid", lathe([(0, .16), (.10, .16), (.12, .08), (.70, .05), (.78, 0), (0, 0)], 64), mat("celadon", "#3c6f8a"), True); lid.location = (1.02, -.38, .30); lid.rotation_euler = (.0, -1.0, .25)
    for i, (x, y, a) in enumerate(((-.95, -.45, .4), (-1.05, -.15, .9), (-.75, -.75, -.1))):
        o = poly([(math.sin(t * math.pi) * .10 * q, t * .95) for t, q in [(k / 10, 1) for k in range(11)] + [(1 - k / 10, -1) for k in range(1, 10)]], .012, LEAF(), .004); o.rotation_euler = (-math.pi / 2 + .12, 0, a); o.location = (x, y, .04 + i * .03)
    return dict(settle=1, exp=-1.15, look=(-.15, -1, .70))


def s_stonebun():
    def bun(at, k):
        lump = lambda a, z: 1 + .025 * math.sin(a * 3 + z * 4) + .018 * math.sin(a * 7 + 1)
        o = thing("bun", lathe([(0, 0), (.62, .0), (.86, .16), (.88, .36), (.66, .60), (.34, .70), (0, .73)], 72, lump), BUN(), True); o.location = (*at, 0); o.scale = (k,) * 3
        for i in range(26):
            a, r = rnd.uniform(0, math.tau), .5 * math.sqrt(rnd.random()); s = thing("seed", lathe([(0, -.05), (.028, 0), (0, .05)], 10), SEED(), True); s.location = (at[0] + math.cos(a) * r * k, at[1] + math.sin(a) * r * k, k * (.735 - .42 * r * r)); s.rotation_euler = (1.5, 0, rnd.uniform(0, 6))
    thing("board", box(2.9, 1.7, .10, (0, 0, -.05)), mat("wood", "#54301a", rough=.5, coat=.4), bevel=.04); bun((-.52, .12), 1.); bun((.72, -.18), .78); return dict(settle=1, exp=-1.15, look=(-.15, -1, .60))


def s_swifttonic():
    prof = [(0, 0), (.44, 0), (.60, .14), (.64, .42), (.50, .74), (.20, .98), (.17, 1.32), (.23, 1.36), (.23, 1.42)]
    thing("flask", lathe(prof + [(r - .045 if r > .1 else 0, max(z, .05)) for r, z in reversed(prof)], 72), FLASK(), True); thing("tonic", lathe([(0, .07), (.40, .07), (.545, .18), (.585, .42), (.50, .62), (0, .62)], 64), TONIC(), True)
    thing("cork", lathe([(0, 1.28), (.155, 1.28), (.185, 1.56), (.16, 1.60), (0, 1.60)], 40), CORK(), True); rod([(math.cos(a) * .215, math.sin(a) * .215, 1.06 + .02 * math.sin(a * 2)) for a in (i * math.tau / 16 for i in range(16))], .028, mat("cord", "#a51f2c", rough=.7), True)
    rod([(.0, -.22, 1.05), (.06, -.34, .92), (.04, -.52, .70), (.12, -.60, .46)], .024, mat("cord", "#a51f2c")); return dict(settle=1, exp=-1.15, look=(-.12, -1, .35))


def s_wardcharm():
    o = poly([(-.42, -.62), (.42, -.62), (.42, .42), (.22, .66), (-.22, .66), (-.42, .42)], .12, mat("cloth", "#e9dcc0", rough=.75), .05); thing("edge", box(.88, .16, .10, (0, -.06, -.60)), GOLD(), bevel=.03)
    for i, h in enumerate(FIVE):
        m = mat("thread%d" % i, h, rough=.5, coat=.4); a = math.pi / 2 + i * math.tau / 5; b = a + 2 * math.tau / 5
        rod([(math.cos(a) * .33, -.15, math.sin(a) * .33 - .08), (0.5 * (math.cos(a) + math.cos(b)) * .33, -.19, .5 * (math.sin(a) + math.sin(b)) * .33 - .08), (math.cos(b) * .33, -.15, math.sin(b) * .33 - .08)], .030, m)
        rod([(-.20 + i * .10, -.06, -.62), (-.22 + i * .11, -.10, -.86), (-.26 + i * .13, -.06, -1.10)], .026, m); k = thing("bead", lathe([(0, -.07), (.05, -.05), (.07, 0), (.05, .05), (0, .07)], 24), m, True); k.location = (math.cos(a) * .33, -.16, math.sin(a) * .33 - .08)
    rod([(-.12, -.06, .62), (-.18, -.06, .92), (0, -.06, 1.10), (.18, -.06, .92), (.12, -.06, .62)], .03, mat("cord", "#a51f2c", rough=.7)); return dict(settle=1, exp=-1.15, look=(-.18, -1, .10), catch=False)


SHOTS = {"gem": s_gem, "handful": s_handful, "pouch": s_pouch, "casket": s_casket, "chest": s_chest, "vault": s_vault, "crest": s_crest,
         "riceball": s_riceball, "embertea": s_embertea, "willowsalve": s_willowsalve, "stonebun": s_stonebun, "swifttonic": s_swifttonic, "wardcharm": s_wardcharm,
         "tokens-s": lambda: heap(many(token), 5, .75, .10, 1.0), "tokens-m": lambda: heap(many(token), 16, .95, .45, 1.0), "tokens-l": lambda: heap(many(token), 44, 1.35, .95, 1.0),
         "ryo-s": lambda: heap(many(coin), 8, .75, .10, .9), "ryo-m": lambda: heap(many(coin), 28, 1.0, .45, .9), "ryo-l": lambda: heap(many(coin), 80, 1.4, .95, .9)}


def lamp(at, size, power, colour):
    l = bpy.data.lights.new("l", "AREA"); l.size = size; l.energy = power; l.color = lin(colour)[:3]; o = bpy.data.objects.new("l", l); bpy.context.scene.collection.objects.link(o); o.location = at; o.rotation_euler = (-Vector(at)).to_track_quat("-Z", "Y").to_euler()


def shoot(name, out):
    bpy.ops.wm.read_factory_settings(use_empty=True); MATS.clear(); rnd.seed(name); sc = bpy.context.scene; sc.render.engine = "CYCLES"
    p = bpy.context.preferences.addons["cycles"].preferences; p.compute_device_type = "OPTIX"; p.get_devices()
    for d in p.devices:
        d.use = d.type == "OPTIX"
    sc.cycles.device = "GPU"; sc.cycles.samples = 160; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 14; sc.cycles.transmission_bounces = 12; sc.cycles.caustics_reflective = sc.cycles.caustics_refractive = False
    sc.rigidbody_world or bpy.ops.rigidbody.world_add(); sc.rigidbody_world.substeps_per_frame = 12; sc.rigidbody_world.solver_iterations = 24
    opt = SHOTS[name](); n = opt["settle"]; sc.frame_end = n + 2; sc.rigidbody_world.point_cache.frame_end = n + 2
    for f in range(1, n + 1):
        sc.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get(); pts = []
    for o in sc.objects:  # what rolled away stays out of the picture
        if "at" in o and math.hypot(*(o.matrix_world.translation.xy - Vector(o["at"]))) > opt.get("keep", 9):
            o.hide_render = True
    for o in sc.objects:
        if o.type in ("MESH", "CURVE") and not o.hide_render:
            e = o.evaluated_get(dg); pts += [e.matrix_world @ Vector(c) for c in e.bound_box] if o.type == "CURVE" else [e.matrix_world @ v.co for v in e.data.vertices]
    lo, hi = [Vector([f(q[i] for q in pts) for i in range(3)]) for f in (min, max)]; c = (lo + hi) / 2; size = (hi - lo).length
    if opt.get("catch", True):
        s = thing("catch", box(60, 60, .1, (0, 0, -.05)), INSIDE()); s.is_shadow_catcher = True
    w = sc.world = bpy.data.worlds.new("w"); w.use_nodes = True; nt = w.node_tree; bg = nt.nodes["Background"]; g = nt.nodes.new("ShaderNodeTexGradient"); mp = nt.nodes.new("ShaderNodeMapping"); tc = nt.nodes.new("ShaderNodeTexCoord"); r = nt.nodes.new("ShaderNodeValToRGB")
    mp.inputs["Rotation"].default_value = (0, math.pi / 2, 0); mp.inputs["Location"].default_value = (.5, 0, 0); mp.inputs["Scale"].default_value = (.5, .5, .5); r.color_ramp.elements[0].color = (.030, .024, .055, 1); r.color_ramp.elements[1].color = (.62, .60, .85, 1)
    nt.links.new(tc.outputs["Generated"], mp.inputs[0]); nt.links.new(mp.outputs[0], g.inputs[0]); nt.links.new(g.outputs[0], r.inputs[0]); nt.links.new(r.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = .75
    k = size / 2; lamp(c + Vector((-1.6, -1.8, 2.2)) * k, k * 1.1, 130 * k * k, "#fff0d8"); lamp(c + Vector((2.1, .9, 1.4)) * k, k * .9, 115 * k * k, "#b9a6ff"); lamp(c + Vector((-1.2, 2.0, .9)) * k, k * .7, 110 * k * k, "#8fd0ff"); lamp(c + Vector((.3, -2.4, .4)) * k, k * .5, 26 * k * k, "#ffffff"); [lamp(c + Vector((math.cos(a) * 1.9, math.sin(a) * 1.9, 1.5 + .5 * math.sin(a * 3))) * k, k * .16, 22 * k * k, "#ffffff") for a in (i * math.tau / 9 for i in range(9))]
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam; look = Vector(opt.get("look", (-.22, -1, .52))).normalized(); cam.location = c + look * size * 3.2; cam.rotation_euler = (-look).to_track_quat("-Z", "Y").to_euler(); cam.data.lens = 60
    sc.render.resolution_x = sc.render.resolution_y = 512; sc.render.film_transparent = True
    for _ in range(3):  # fill the picture
        bpy.context.view_layer.update(); q = [world_to_camera_view(sc, cam, v) for v in pts]; x0, x1, y0, y1 = min(v.x for v in q), max(v.x for v in q), min(v.y for v in q), max(v.y for v in q); cam.data.shift_x += (x0 + x1) / 2 - .5; cam.data.shift_y += (y0 + y1) / 2 - .5; f = .90 / max(x1 - x0, y1 - y0); cam.data.lens *= f; cam.data.shift_x *= f; cam.data.shift_y *= f
    sc.view_settings.view_transform = "Khronos PBR Neutral"; sc.view_settings.exposure = opt.get("exp", .1); i = sc.render.image_settings; i.file_format = "WEBP"; i.color_mode = "RGBA"; i.quality = 88; sc.render.filepath = os.path.join(out, name + ".webp"); bpy.ops.render.render(write_still=True); print("SHOT", name, flush=True)


args = sys.argv[sys.argv.index("--") + 1:]
for n in args[1:] or SHOTS:
    shoot(n, os.path.abspath(args[0]))
