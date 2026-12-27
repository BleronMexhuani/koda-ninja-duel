"""Shared skeleton and mesh-building helpers for Koda's Blender art.

Everything is written in "character space": s = toward the character's left,
f = forward, u = up, in metres. Blender space is (s, -f, u), so characters face
-Y in Blender and +Z once exported to glTF.
"""
import math
import bpy
from mathutils import Matrix, Quaternion, Vector


def V(s, f, u):
    return Vector((s, -f, u))


ARM = math.radians(50)  # rest pose: arms 50 degrees below horizontal
UP, FORE, HAND = .265, .245, .085
SH = V(.170, -.005, 1.375)
ARMDIR = V(math.cos(ARM), 0, -math.sin(ARM))
HIP, KNEE, ANKLE, TOE = V(.092, 0, .90), V(.100, .015, .495), V(.102, -.02, .085), V(.102, .125, .03)
PELVIS = V(0, 0, .92)


def mirror(v):
    return Vector((-v.x, v.y, v.z))


def bone_table():
    """name -> (parent, head, tail)"""
    t = {
        "hips": (None, PELVIS, V(0, 0, 1.03)),
        "spine": ("hips", V(0, 0, 1.03), V(0, 0, 1.19)),
        "chest": ("spine", V(0, 0, 1.19), V(0, 0, 1.43)),
        "neck": ("chest", V(0, -.005, 1.43), V(0, .005, 1.50)),
        "head": ("neck", V(0, .005, 1.50), V(0, .005, 1.78)),
    }
    for side, m in (("L", lambda v: v.copy()), ("R", mirror)):
        a, b = SH, SH + ARMDIR * UP
        c, d = b + ARMDIR * FORE, b + ARMDIR * (FORE + HAND)
        t["arm" + side] = ("chest", m(a), m(b))
        t["fore" + side] = ("arm" + side, m(b), m(c))
        t["hand" + side] = ("fore" + side, m(c), m(d))
        t["fing" + side] = ("hand" + side, m(d), m(d + ARMDIR * .08))
        t["thigh" + side] = ("hips", m(HIP), m(KNEE))
        t["shin" + side] = ("thigh" + side, m(KNEE), m(ANKLE))
        t["foot" + side] = ("shin" + side, m(ANKLE), m(TOE))
    grip = mirror(SH + ARMDIR * (UP + FORE + HAND * .8))
    t["staff"] = ("handR", grip, grip + V(0, .3, 0))
    p = V(0, -.085, 1.45)
    for i in range(5):  # scarf or cape
        q = p + V(0, -.03, -.135)
        t["tailA%d" % (i + 1)] = ("chest" if i == 0 else "tailA%d" % i, p, q)
        p = q
    p = V(.10, -.10, 1.02)
    for i in range(4):  # sash ends
        q = p + V(.004, -.012, -.12)
        t["tailB%d" % (i + 1)] = ("hips" if i == 0 else "tailB%d" % i, p, q)
        p = q
    return t


BONES = bone_table()


def make_armature(name="Rig"):
    arm = bpy.data.armatures.new(name)
    ob = bpy.data.objects.new(name, arm)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    for n, (p, h, t) in BONES.items():
        b = arm.edit_bones.new(n)
        b.head, b.tail, b.roll = h, t, 0
        if p:
            b.parent = arm.edit_bones[p]
    bpy.ops.object.mode_set(mode="OBJECT")
    return ob


# Materials. A colour is "<slot letter>#rrggbb" for fixed paint or "<slot letter>:k" / ":r,g,b" for a
# shade of whatever dye the player picked. A plain "#rrggbb" uses the mesh's current slot.
SLOTS = {"C": 0, "S": 1, "H": 2, "A": 3, "B": 4, "T": 5, "L": 6, "M": 7, "E": 8, "W": 9, "G": 10, "K": 11, "D": 12, "X": 13, "F": 14, "N": 15, "P": 16, "V": 17, "Q": 18, "R": 19}


def srgb(h):
    h = h.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4)
    return tuple(out) + (1.0,)


def paint(c, slot="C"):
    """colour spec -> ((r, g, b) linear, slot number)"""
    if not isinstance(c, str):
        return tuple(c[:3]), SLOTS[c[3] if len(c) > 3 and isinstance(c[3], str) else slot]
    if c[0] != "#":
        slot, c = c[0], c[1:]
    if not c:
        return (1, 1, 1), SLOTS[slot]
    if c[0] == ":":
        k = [float(x) for x in c[1:].split(",")]
        return (tuple(k) if len(k) == 3 else (k[0],) * 3), SLOTS[slot]
    return srgb(c)[:3], SLOTS[slot]


def lerp(a, b, t):
    return a + (b - a) * t


def smooth(t):
    t = max(0., min(1., t))
    return t * t * (3 - 2 * t)


class Mesh:
    """Collects vertices with weights and faces with a flat colour."""

    def __init__(self):
        self.v, self.w, self.f, self.c, self.slot, self.tint, self.nrm, self.hang = [], [], [], [], "C", {}, {}, 0  # hang: pieces made while this is 1 hang freely, swing and give way to the legs; tint: vertex -> colour factor

    def vert(self, p, w):
        self.v.append(Vector(p))
        self.w.append(w if isinstance(w, dict) else {w: 1.0})
        return len(self.v) - 1

    def face(self, idx, col):
        self.f.append(tuple(idx)); k = paint(col, self.slot)
        self.c.append((k[0], k[1] + 64 * self.hang))

    def loft(self, rings, col, n=14, caps=(True, True), hint=None, arc=None):
        """rings: list of (centre, rx, ry, weights[, exponent]). rx runs along the
        sideways axis, ry along the other. col: colour or list, one per segment."""
        hint = hint or V(1, 0, 0)
        cs = [Vector(r[0]) for r in rings]
        ids = []
        for i, r in enumerate(rings):
            tan = (cs[min(i + 1, len(cs) - 1)] - cs[max(i - 1, 0)])
            tan = tan.normalized() if tan.length > 1e-6 else Vector((0, 0, 1))
            x = (hint - tan * hint.dot(tan)).normalized()
            y = tan.cross(x)
            e = r[4] if len(r) > 4 else 1.0
            ring = []
            a0, a1 = arc or (0, math.tau)
            cnt = n if not arc else n + 1
            for k in range(cnt):
                a = a0 + (a1 - a0) * k / n
                ca, sa = math.cos(a), math.sin(a)
                px = math.copysign(abs(ca) ** e, ca) * r[1]
                py = math.copysign(abs(sa) ** e, sa) * r[2]
                ring.append(self.vert(cs[i] + x * px + y * py, r[3]))
            ids.append(ring)
        for i in range(len(ids) - 1):
            c = col[i] if isinstance(col, list) else col
            m = len(ids[i])
            for k in range(m if not arc else m - 1):
                k2 = (k + 1) % m
                self.face((ids[i][k], ids[i][k2], ids[i + 1][k2], ids[i + 1][k]), c)
        first, last = (col[0], col[-1]) if isinstance(col, list) else (col, col)
        if caps[0] and not arc:
            c = self.vert(cs[0], rings[0][3])
            for k in range(n):
                self.face((ids[0][(k + 1) % n], ids[0][k], c), first)
        if caps[1] and not arc:
            c = self.vert(cs[-1], rings[-1][3])
            for k in range(n):
                self.face((ids[-1][k], ids[-1][(k + 1) % n], c), last)
        return ids

    def spike(self, base, tip, width, w, col, bend=None, thick=.55, n=6, segs=5, hint=None):
        """A tapered, curved lock: hair, horns, cloth points."""
        base, tip = Vector(base), Vector(tip)
        bend = Vector(bend) if bend is not None else Vector((0, 0, 0))
        rings = []
        for i in range(segs + 1):
            t = i / segs
            c = base.lerp(tip, t) + bend * (4 * t * (1 - t))
            r = width * (1 - t) ** .75 * (1 + .25 * math.sin(math.pi * t)) + .0008
            rings.append((c, r, r * thick, w))
        self.loft(rings, col, n=n, hint=hint or V(1, 0, 0))

    def ball(self, centre, r, w, col, n=14, m=9, shape=None):
        """Ellipsoid; shape(x, y, z) may bend unit-sphere points (s, f, u)."""
        rows = []
        for j in range(1, m):
            th = math.pi * j / m
            row = []
            for k in range(n):
                a = math.tau * k / n
                p = (math.sin(th) * math.cos(a), math.sin(th) * math.sin(a), math.cos(th))
                p = shape(*p) if shape else p
                row.append(self.vert(Vector(centre) + V(p[0] * r[0], p[1] * r[1], p[2] * r[2]), w))
            rows.append(row)
        top = shape(0, 0, 1) if shape else (0, 0, 1)
        bot = shape(0, 0, -1) if shape else (0, 0, -1)
        t = self.vert(Vector(centre) + V(top[0] * r[0], top[1] * r[1], top[2] * r[2]), w)
        b = self.vert(Vector(centre) + V(bot[0] * r[0], bot[1] * r[1], bot[2] * r[2]), w)
        cf = col if callable(col) else (lambda j, k: col)
        for k in range(n):
            k2 = (k + 1) % n
            self.face((t, rows[0][k2], rows[0][k]), cf(0, k))
            for j in range(len(rows) - 1):
                self.face((rows[j][k], rows[j][k2], rows[j + 1][k2], rows[j + 1][k]), cf(j + 1, k))
            self.face((rows[-1][k], rows[-1][k2], b), cf(m - 1, k))

    def strip(self, pts, width, w, col, up=None, thick=.006):
        """A flat band following pts. pts: (point, outward normal[, width[, weights]])."""
        rows = []
        for i, q in enumerate(pts):
            p, nrm = Vector(q[0]), Vector(q[1]).normalized()
            wd = q[2] if len(q) > 2 else width
            ww = q[3] if len(q) > 3 else w
            a, b = Vector(pts[max(i - 1, 0)][0]), Vector(pts[min(i + 1, len(pts) - 1)][0])
            side = (b - a).cross(nrm).normalized() * wd / 2
            o = nrm * thick
            rows.append([self.vert(p + side, ww), self.vert(p + side * .8 + o, ww), self.vert(p - side * .8 + o, ww), self.vert(p - side, ww)])
        for i in range(len(rows) - 1):
            a, b = rows[i], rows[i + 1]
            for k in range(4):
                k2 = (k + 1) % 4
                self.face((a[k], b[k], b[k2], a[k2]), col)
        for r, flip in ((rows[0], False), (rows[-1], True)):
            self.face(tuple(reversed(r)) if flip else tuple(r), col)


def material(name="Paint"):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = .85
    vc = nt.nodes.new("ShaderNodeVertexColor")
    vc.layer_name = "Color"
    nt.links.new(vc.outputs["Color"], bsdf.inputs["Base Color"])
    return m


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = 30


# ---------- compact export ----------
# The file format is described in pack.py.
# After the clip bones: three old helper joints a hand, then every finger (index, middle, ring, pinky, thumb) with three joints
DIGITS = [f + n for f in "imrpt" for n in "123"]
JOINTS = list(BONES) + [a + b for b in "LR" for a in ("f2", "f3", "th")] + [d + b for b in "LR" for d in DIGITS]


def bake(m, name, subdiv=0, crease=0.0, occluders=(), rays=20, reach=.35, skinned=True, ao=True, fold=0.0, lite=0.0):
    """Turns a Mesh into arrays: consistent normals, optional subdivision, cloth folds and ambient occlusion."""
    import numpy as np
    from mathutils.bvhtree import BVHTree
    from mathutils import noise
    import random
    me = bpy.data.meshes.new(name)
    me.from_pydata(m.v, [], m.f)
    ca = me.color_attributes.new("Color", "FLOAT_COLOR", "CORNER")
    sl = me.attributes.new("slot", "INT", "FACE")
    for poly, (rgb, slot) in zip(me.polygons, m.c):
        poly.use_smooth = True
        sl.data[poly.index].value = slot
        for li in poly.loop_indices:
            t = m.tint.get(me.loops[li].vertex_index, (1, 1, 1))
            ca.data[li].color = (rgb[0] * t[0], rgb[1] * t[1], rgb[2] * t[2], 1)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if skinned:
        for b in JOINTS:
            ob.vertex_groups.new(name=b)
        for i, w in enumerate(m.w):
            tot = sum(w.values()) or 1
            for b, x in w.items():
                if x > 1e-4:
                    ob.vertex_groups[b].add([i], x / tot, "REPLACE")
    for o in bpy.context.selected_objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    if lite:
        mod = ob.modifiers.new("d", "DECIMATE")
        mod.ratio, subdiv = lite, subdiv or 1
        if skinned:  # hems and seams keep their line: points between two colours go last
            tone = {}
            for f, c in zip(m.f, m.c):
                for i in f:
                    tone.setdefault(i, set()).add((c[1], tuple(round(x, 2) for x in c[0])))
            g = ob.vertex_groups.new(name="free"); seam = {i for i, s in tone.items() if len(s) > 1}
            if seam and len(seam) < len(m.v) * .25:
                g.add([i for i in range(len(m.v)) if i not in seam], 1, "REPLACE"); g.add(list(seam), .12, "REPLACE"); mod.vertex_group, mod.vertex_group_factor = "free", 1
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    elif subdiv:
        mod = ob.modifiers.new("s", "SUBSURF")
        mod.levels = mod.render_levels = subdiv
        mod.boundary_smooth = "PRESERVE_CORNERS"
        ob = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
        me = bpy.data.meshes.new_from_object(ob)
        ob = None
    me.calc_loop_triangles()
    n = len(me.vertices)
    co, no = np.empty(n * 3), np.empty(n * 3)
    me.vertices.foreach_get("co", co); me.vertices.foreach_get("normal", no)
    co, no = co.reshape(-1, 3), no.reshape(-1, 3)
    slot = np.array([a.value for a in me.attributes["slot"].data])
    if m.nrm and not subdiv:  # hand-set normals, for leaves and paving
        for i, v in m.nrm.items():
            no[i] = v
    if fold:  # gentle cloth folds, mostly running down the body
        soft = np.zeros(n, bool)
        for p in me.polygons:
            if slot[p.index] % 64 in (0, 3, 4, 5):
                soft[list(p.vertices)] = True
        for i in np.nonzero(soft)[0]:
            p = Vector(co[i])
            a = 1 - 2 * abs(noise.noise(Vector((p.x * 13, p.y * 13, p.z * 8))))  # ridged: soft valleys, sharper creases
            b = 1 - 2 * abs(noise.noise(Vector((p.x * 9 + 5, p.y * 9, p.z * 19))))
            co[i] += no[i] * fold * (a + .8 * b - .7)
        me.vertices.foreach_set("co", co.ravel()); me.update()
        me.vertices.foreach_get("normal", no2 := np.empty(n * 3)); no = no2.reshape(-1, 3)
    shade = np.ones(n)
    if ao:
        vs, fs = [tuple(p) for p in co], [tuple(p.vertices) for p in me.polygons]
        for o in occluders:
            b = len(vs)
            vs += [tuple(p) for p in o.v]; fs += [tuple(i + b for i in f) for f in o.f]
        tree, rnd, dirs = BVHTree.FromPolygons(vs, fs), random.Random(1), []
        while len(dirs) < rays:
            d = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1)))
            if .1 < d.length < 1:
                dirs.append(d.normalized())
        for i in range(n):
            if i in m.tint and i in m.nrm:
                continue  # leaves carry their own shading
            nn, o, hit, tot = Vector(no[i]), Vector(co[i]) + Vector(no[i]) * .004, 0, 0
            for d in dirs:
                k = d.dot(nn)
                if k < .08:
                    continue
                tot += k
                h = tree.ray_cast(o, d, reach)
                if h[0]:
                    hit += k * (1 - .7 * h[3] / reach)
            shade[i] = lerp(.38, 1, (1 - hit / tot) if tot else 1)
    cols = np.empty(len(me.loops) * 4); me.color_attributes["Color"].data.foreach_get("color", cols); cols = cols.reshape(-1, 4)
    wt = None
    if skinned:
        wt = [sorted(((g.weight, g.group) for g in v.groups if g.group < len(JOINTS)), reverse=True)[:4] for v in me.vertices]
    seen, idx, out = {}, [], []
    for t in me.loop_triangles:
        s = int(slot[t.polygon_index])
        pairs = list(zip(t.loops, t.vertices))
        if not subdiv and t.vertices[0] in m.nrm and Vector(no[t.vertices[0]]).dot(Vector(np.cross(co[t.vertices[1]] - co[t.vertices[0]], co[t.vertices[2]] - co[t.vertices[0]]))) < 0:
            pairs.reverse()
        for li, vi in pairs:
            c = cols[li]
            key = (vi, s, int(c[0] * 255), int(c[1] * 255), int(c[2] * 255))
            if key not in seen:
                seen[key] = len(out); out.append((vi, s, c[:3] * shade[vi]))
            idx.append(seen[key])
    return dict(name=name, co=co, no=no, wt=wt, out=out, idx=idx)


from pack import write  # noqa: E402,F401
