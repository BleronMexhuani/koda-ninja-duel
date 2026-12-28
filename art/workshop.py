"""The materials of the Workshop, lit and photographed like the pictures of the shop (art/treasury.py).
blender -b --factory-startup -P art/workshop.py -- <folder> [name ...]   then   python art/workshop.py <folder>"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__)); IDS = "iron silk cinder quill stormglass redclay tidepearl heartwood moonsteel fallenstar".split()
if "--" not in sys.argv:  # small copies for the game
    from PIL import Image
    out = os.path.join(HERE, "..", "web", "static", "img", "m"); os.makedirs(out, exist_ok=True)
    for i in IDS:
        im = Image.open(os.path.join(sys.argv[1], i + ".webp")); x0, y0, x1, y1 = im.getchannel("A").point(lambda a: 255 if a > 190 else 0).getbbox(); im.putalpha(im.getchannel("A").point(lambda a: max(0, a - 190) * 255 // 65)); r = max(x1 - x0, y1 - y0) * .54; x, y = (x0 + x1) / 2, (y0 + y1) / 2  # the thing fills the picture, without its shadow
        im.crop([round(v) for v in (x - r, y - r, x + r, y + r)]).resize((160, 160), Image.LANCZOS).save(os.path.join(out, i + ".webp"), quality=86, method=6)
    sys.exit()
exec(open(os.path.join(HERE, "treasury.py"), encoding="utf-8").read().split("\nargs = ")[0])  # its light, camera and materials


def nodes(m):
    return m.node_tree.nodes, m.node_tree.links, m.node_tree.nodes["Principled BSDF"]


def patchy(m, a, b, scale=4., lo=.42, hi=.60, bump=.25, coord="Object"):
    """Two colours in patches, and a rough surface."""
    N, L, p = nodes(m); t = N.new("ShaderNodeTexCoord"); n = N.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = scale; n.inputs["Detail"].default_value = 8; r = N.new("ShaderNodeValToRGB"); r.color_ramp.elements[0].position = lo; r.color_ramp.elements[1].position = hi; r.color_ramp.elements[0].color = lin(a); r.color_ramp.elements[1].color = lin(b)
    u = N.new("ShaderNodeBump"); u.inputs["Strength"].default_value = bump; u.inputs["Distance"].default_value = .05; L.new(t.outputs[coord], n.inputs["Vector"]); L.new(n.outputs[0], r.inputs[0]); L.new(r.outputs[0], p.inputs["Base Color"]); L.new(n.outputs[0], u.inputs["Height"]); L.new(u.outputs[0], p.inputs["Normal"]); return m


def lump(r, seed, rough=.25, flat=False, sub=5, tall=1.):
    from mathutils import noise
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r); o = Vector((seed * 7.3, seed * 3.1, seed))
    for v in bm.verts:
        d = v.co.normalized(); v.co *= 1 + rough * (noise.noise(d * 1.3 + o) * 1.2 + noise.noise(d * 3.1 + o) * .5 + (0 if flat else noise.noise(d * 7 + o) * .16)); v.co.z *= tall
    return bm


def place(o, at=(0, 0, 0), rot=(0, 0, 0)):
    o.location = at; o.rotation_euler = rot; return o


def m_iron():
    m = patchy(mat("iron", "#6f747c", 1., .42), "#8d5a3c", "#8b929c", 3.2, .40, .56, .35)
    for i, (x, y, z, a) in enumerate([(-.42, 0, .16, .10), (.40, .06, .16, -.12), (0, .02, .47, .55)]):
        bm = box(1.25, .52, .30); [setattr(v, "co", Vector((v.co.x * (.86 if v.co.z > 0 else 1), v.co.y * (.74 if v.co.z > 0 else 1), v.co.z))) for v in bm.verts]; place(thing("bar", bm, m, bevel=.045), (x, y, z), (0, 0, math.pi / 2 + a))
    return dict(settle=1, exp=-.25, look=(-.5, -1, .75))


def m_silk():
    m = mat("silkcloth", "#27357c", rough=.34, coat=.25); g = mat("silkgold", "#d9a441", .9, .3); roll = [(0, -.95)] + [(.34, -.95), (.36, -.93), (.355, 0), (.36, .93), (.34, .95), (0, .95)]
    for x, z, a in ((-.36, .36, 0), (.36, .36, .06), (0, .96, -.05)):
        o = place(thing("roll", lathe(roll, 64, lambda a, z: 1 + .012 * math.sin(a * 9 + z * 3)), m, True), (x, 0, z), (math.pi / 2, 0, a))
        for y in (-.955, .955):
            place(thing("core", lathe([(0, 0), (.10, 0), (.10, .02), (.06, .03), (0, .03)], 32), g, True), (x + y * math.sin(-a) * 0, y * 1.0, z), (math.pi / 2 if y < 0 else -math.pi / 2, 0, a))
        for y in (-.45, .45):
            rod([(x + math.cos(t) * .372 - y * a, y, z + math.sin(t) * .372) for t in (i * math.tau / 24 for i in range(24))], .022, g, True)
    bm = bmesh.new(); W = 26; rows = [[bm.verts.new((-.72 - i * .035, -.55 + 1.1 * j / 8, .42 * math.exp(-i * .16) + .03 + .035 * math.sin(i * .75 + j * .5) * min(1, i / 6))) for j in range(9)] for i in range(W)]
    for a, b in zip(rows, rows[1:]):
        for j in range(8):
            bm.faces.new((a[j], a[j + 1], b[j + 1], b[j]))
    o = thing("tail", bm, m, True); s = o.modifiers.new("s", "SOLIDIFY"); s.thickness = .02; return dict(settle=1, exp=.15, look=(-.62, -1, .62))


def m_cinder():
    m = mat("coal", "#17110f", rough=.72); N, L, p = nodes(m); t = N.new("ShaderNodeTexCoord"); n = N.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 2.2; x = N.new("ShaderNodeVectorMath"); x.inputs[1].default_value = (.35,) * 3; x.operation = "MULTIPLY_ADD"; v = N.new("ShaderNodeTexVoronoi"); v.feature = "DISTANCE_TO_EDGE"; v.inputs["Scale"].default_value = 2.0; r = N.new("ShaderNodeValToRGB")
    e = r.color_ramp.elements; e[0].position, e[0].color = 0, (1., .42, .05, 1); e[1].position, e[1].color = .085, (0, 0, 0, 1); k = e.new(.030); k.color = (1., .09, .004, 1)
    L.new(t.outputs["Object"], n.inputs["Vector"]); L.new(n.outputs[1], x.inputs[0]); L.new(t.outputs["Object"], x.inputs[2]); L.new(x.outputs[0], v.inputs["Vector"]); L.new(v.outputs["Distance"], r.inputs[0]); L.new(r.outputs[0], p.inputs["Emission Color"]); p.inputs["Emission Strength"].default_value = 2.6
    u = N.new("ShaderNodeBump"); u.inputs["Strength"].default_value = .8; u.inputs["Distance"].default_value = .1; L.new(v.outputs["Distance"], u.inputs["Height"]); L.new(u.outputs[0], p.inputs["Normal"])
    for i, (r0, at) in enumerate([(.62, (-.42, 0, .50)), (.50, (.50, -.10, .42)), (.42, (.05, -.52, .34)), (.46, (.10, .12, 1.10))]):
        place(thing("coal", lump(r0, i + 2, .42, True, 3), m), at, (i, i * 2, 0))
    return dict(settle=1, exp=-.1, look=(-.3, -1, .55))


def m_quill():
    g = mat("vane", "#7fd8bd", rough=.45, coat=.2); h = mat("vane2", "#e9fff6", rough=.45, coat=.2); s = mat("shaft", "#fff3d2", rough=.3, coat=.5)
    for q, (tilt, scale, off, m) in enumerate([(.34, 1., 0, g), (-.30, .74, .12, h)]):
        spine = lambda t: Vector((.22 * math.sin(t * 2.2) , 0, t * 2.4)); root = bpy.data.objects.new("root", None); bpy.context.scene.collection.objects.link(root)
        for side in (-1, 1):
            bm = bmesh.new(); n = 64; rows = []
            for i in range(n + 1):
                t = .16 + .84 * i / n; w = .40 * math.sin(min(1, (t - .16) / .84 * 1.05) ** .62 * math.pi) ** .8 * (1.1 if side > 0 else .78); cut = .72 if i in (20, 21, 38, 47) and side > 0 or i in (30, 31, 52) and side < 0 else 1; c = spine(t); rows.append([bm.verts.new(c + Vector((side * w * cut * k / 6, -.10 * (k / 6) ** 2 - .012 * (i % 2), .30 * w * (k / 6) ** 1.4))) for k in range(7)])
            for a, b in zip(rows, rows[1:]):
                for k in range(6):
                    bm.faces.new((a[k], a[k + 1], b[k + 1], b[k]))
            o = thing("vane", bm, m, True); o.parent = root; z = o.modifiers.new("s", "SOLIDIFY"); z.thickness = .012
        o = rod([spine(i / 14) + Vector((0, -.01, 0)) for i in range(15)], .034, s, taper=lambda t: 1.15 - t); o.parent = root
        root.rotation_euler = (0, tilt, 0); root.scale = (scale,) * 3; root.location = (.10 if q else -.18, off, 0)
    return dict(settle=1, exp=-.1, look=(-.12, -1, .10), catch=False)


def m_stormglass():
    a = mat("glass", "#7f9dff", rough=.0, glass=1., glow=.10, ior=1.6); f = mat("flash", "#fff2a0", glow=14.); rnd.seed(3)
    for i, (x, y, r, h, tx, ty) in enumerate([(0, 0, .40, 1.75, .06, -.05), (-.52, -.08, .27, 1.05, .05, -.42), (.50, -.05, .30, 1.20, .04, .40), (.12, -.46, .20, .74, .45, .10)]):
        bm = bmesh.new(); ring = [[bm.verts.new((math.cos(k * math.tau / 6 + i) * r * q, math.sin(k * math.tau / 6 + i) * r * q, z)) for k in range(6)] for q, z in ((.72, 0), (1, h * .22), (.88, h * .74))]; bm.verts.new((r * .15, 0, h)); bmesh.ops.convex_hull(bm, input=bm.verts[:]); place(thing("shard", bm, a, bevel=.015), (x, y, 0), (tx, ty, 0))
        pts = [(0, 0, h * .10)]
        for k in range(1, 7):
            pts.append((rnd.uniform(-1, 1) * r * .42, rnd.uniform(-1, 1) * r * .3, h * (.10 + .12 * k)))
        for u, v in zip(pts, pts[1:]):
            place(rod([u, tuple((c + d) / 2 for c, d in zip(u, v)), v], .017, f), (x, y, 0), (tx, ty, 0))
    return dict(settle=1, exp=.1, look=(-.2, -1, .38))


def m_redclay():
    m = patchy(mat("clay", "#a4452a", rough=.62, coat=.15), "#8a321c", "#c5683f", 2.4, .35, .65, .22); d = patchy(mat("clay2", "#7c2f1c", rough=.7), "#6e2816", "#94442a", 3., .35, .65, .3)
    o = place(thing("lump", lump(.80, 4, .20, False, 5, .74), m, True), (0, .05, .54)); w = mat("band", "#e8d3a6", rough=.7)
    place(thing("bit", lump(.30, 8, .28, False, 4), m, True), (-.86, -.42, .24)); place(thing("bit", lump(.22, 9, .3, False, 4), d, True), (.78, -.55, .18)); place(thing("bit", lump(.16, 12, .3, False, 4), m, True), (.38, -.86, .13))
    bpy.context.view_layer.update()
    for a in (0, math.pi / 2):  # a cord around it, as it comes from the river
        rod([tuple(Vector((math.cos(a), math.sin(a), 0)) * math.cos(t) * .86 + Vector((0, .05, .55 + math.sin(t) * .67))) for t in (i * math.tau / 32 for i in range(32))], .035, w, True)
    return dict(settle=1, exp=.05, look=(-.35, -1, .62))


def m_tidepearl():
    s = mat("shell", "#c9e6ea", rough=.28, coat=.8); p = mat("pearl", "#e8f6ff", .15, .12, coat=1., glow=.12); N, L, b = nodes(s); t = N.new("ShaderNodeLayerWeight"); r = N.new("ShaderNodeValToRGB"); r.color_ramp.elements[0].color = lin("#5fb9cf"); r.color_ramp.elements[1].color = lin("#f3d9e8"); L.new(t.outputs["Facing"], r.inputs[0]); L.new(r.outputs[0], b.inputs["Base Color"]); b.inputs["Thin Film Thickness"].default_value = 420; b.inputs["Thin Film IOR"].default_value = 1.6

    def half(up):
        bm = bmesh.new(); n, k = 72, 14; rows = [[bm.verts.new((math.sin(a) * q * (1 + .035 * math.cos(a * 22) * q), -math.cos(a) * q * .92 - .0, (.42 * (1 - (1 - min(1, 1.35 * (1 - q))) ** 2) + .030 * math.cos(a * 22) * q * q) * (-1))) for a in (i * math.tau / n for i in range(n))] for q in ((j + .02) / k for j in range(k + 1))]
        for a, b in zip(rows, rows[1:]):
            for i in range(n):
                bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
        o = thing("shell", bm, s, True); z = o.modifiers.new("s", "SOLIDIFY"); z.thickness = .05; return o
    place(half(0), (0, 0, .46)); o = half(1); o.location = (0, .86, .62); o.rotation_euler = (math.radians(-112), 0, 0); o.scale = (1, 1, 1)
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=40, radius=.36); place(thing("pearl", bm, p, True), (0, -.08, .50)); return dict(settle=1, exp=-.45, look=(-.18, -1, .55))


def m_heartwood():
    w = mat("wood", "#8a4a26", rough=.42, coat=.35); N, L, p = nodes(w); t = N.new("ShaderNodeTexCoord"); v = N.new("ShaderNodeTexWave"); v.wave_type = "RINGS"; v.rings_direction = "Z"; v.inputs["Scale"].default_value = 3.6; v.inputs["Distortion"].default_value = 3.; v.inputs["Detail Scale"].default_value = 1.4; r = N.new("ShaderNodeValToRGB"); r.color_ramp.elements[0].color = lin("#6a2f18"); r.color_ramp.elements[1].color = lin("#d98f4c"); L.new(t.outputs["Object"], v.inputs["Vector"]); L.new(v.outputs[0], r.inputs[0]); L.new(r.outputs[0], p.inputs["Base Color"])
    b = patchy(mat("bark", "#3a2418", rough=.9), "#24150e", "#5a3a26", 7., .38, .62, 1.); g = mat("heart", "#ff9a3c", glow=5.)
    for at, rot, r0, h in (((0, 0, .40), (math.pi / 2, 0, .30), .40, 1.5), ((.70, .32, .34), (math.pi / 2, 0, -.20), .34, 1.3), ((.30, .16, .95), (math.pi / 2, 0, .06), .33, 1.35)):
        wob = lambda a, z, r0=r0: 1 + .05 * math.sin(a * 3 + r0 * 20) + .025 * math.sin(a * 11 + z * 2); place(thing("bark", lathe([(r0, -h / 2), (r0 * 1.03, -h / 4), (r0, h / 4), (r0 * .98, h / 2)], 64, wob), b, True), at, rot)
        for z in (-1, 1):
            place(thing("end", lathe([(0, z * h * .497), (r0 * .5, z * h * .499), (r0 * .97, z * h * .495)], 64, wob), w, True), at, rot)
        o = place(thing("heart", lathe([(0, h * .502), (r0 * .20, h * .502), (r0 * .22, h * .498)], 6), g), at, rot)
        o = place(thing("heart", lathe([(0, -h * .502), (r0 * .20, -h * .502), (r0 * .22, -h * .498)], 6), g), at, rot)
    return dict(settle=1, exp=.1, look=(.10, -1, .42))


def m_moonsteel():
    m = mat("moon", "#a9c4e8", 1., .16); N, L, p = nodes(m); t = N.new("ShaderNodeTexCoord"); v = N.new("ShaderNodeTexWave"); v.inputs["Scale"].default_value = 2.2; v.inputs["Distortion"].default_value = 9.; v.inputs["Detail"].default_value = 3; r = N.new("ShaderNodeValToRGB"); r.color_ramp.elements[0].color = lin("#5b7bb0"); r.color_ramp.elements[1].color = lin("#e6f1ff"); L.new(t.outputs["Object"], v.inputs["Vector"]); L.new(v.outputs[0], r.inputs[0]); L.new(r.outputs[0], p.inputs["Base Color"]); g = mat("crescent", "#cfe4ff", glow=5.)
    for x, y, z, a in ((-.40, .10, .17, .16), (.44, .14, .17, -.10), (.02, .06, .51, .06)):
        bm = box(1.45, .62, .34); [setattr(k, "co", Vector((k.co.x * (.84 if k.co.z > 0 else 1), k.co.y * (.70 if k.co.z > 0 else 1), k.co.z))) for k in bm.verts]; o = place(thing("bar", bm, m, bevel=.05), (x, y, z), (0, 0, math.pi / 2 + a))
    pts = [(math.cos(i * math.pi * 1.4 / 20 + .95) * .17, math.sin(i * math.pi * 1.4 / 20 + .95) * .17) for i in range(21)] + [(math.cos(i * math.pi * 1.4 / 20 + .95) * .125 + .055, math.sin(i * math.pi * 1.4 / 20 + .95) * .135 + .0) for i in range(20, -1, -1)]
    o = poly([(q[0] * 1.15, q[1] * 1.15) for q in pts], .02, g, .0); o.location = (.02, -.02, .682); o.rotation_euler = (-math.pi / 2, 0, .06); return dict(settle=1, exp=-.35, look=(-.42, -1, .95))


def m_fallenstar():
    m = mat("star", "#26304f", .6, .30, coat=.6); g = mat("core", "#8fd0ff", glow=9.); t = mat("tip", "#fff0b8", 1., .2, glow=.35); bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=1, radius=.52); faces = bm.faces[:]
    for f in faces:
        c = f.calc_center_median(); n = c.normalized(); long = 1.34 if n.z > .7 or abs(n.x) > .75 else 1.02; v = bm.verts.new(n * long * .92)
        E = f.verts[:]; bm.faces.remove(f); [bm.faces.new((E[i], E[(i + 1) % 3], v)) for i in range(3)]
    o = thing("star", bm, m, bevel=.012); o.location = (0, 0, 1.); o.rotation_euler = (.35, .25, .4)
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=1, radius=.525); k = thing("seams", bm, g); w = k.modifiers.new("w", "WIREFRAME"); w.thickness = .055; k.location = o.location; k.rotation_euler = o.rotation_euler
    for i in range(7):
        a = i * 2.4; place(thing("spark", cut_gem(.05 + .02 * (i % 3)), t), (math.cos(a) * 1.18, math.sin(a) * .5, 1 + math.sin(a * 1.7) * .95), (a, a * 2, 0))
    return dict(settle=1, exp=.25, look=(-.1, -1, .15), catch=False)


SHOTS = {i: globals()["m_" + i] for i in IDS}
args = sys.argv[sys.argv.index("--") + 1:]
for n in args[1:] or SHOTS:
    shoot(n, os.path.abspath(args[0]))
