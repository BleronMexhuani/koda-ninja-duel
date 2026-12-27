"""Ray-traced 360 degree landscapes around the shrine, one per time of day.
blender -b -P art/sky.py -- <out dir> <width of the panorama> <width of the view behind the gate> <samples> [theme ...]"""
import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Vector

# sun: (compass angle from the gate, clockwise; elevation) in degrees. Keep in step with THEMES in engine.js.
THEMES = {
    "dusk": dict(sun=(-78, 11), sunI=11, sunC=(1, .50, .22), sky=.13, tint=(1.30, .84, .74), fog=(.86, .40, .24), fogTop=(.34, .24, .36), fogK=.42, cloud=(1.30, .50, .26), cover=.52, exp=.05, size=2.5, lit=2.6, leaves=1, look="AgX - High Contrast"),
    "day": dict(sun=(-112, 33), sunI=6.4, sunC=(1, .92, .78), sky=.115, tint=(.74, .92, 1.16), fog=(.50, .70, .95), fogTop=(.34, .55, .90), fogK=.26, cloud=(1.5, 1.5, 1.5), cover=.50, exp=.0, size=1.0, lit=0, leaves=1, look="AgX - High Contrast"),
    "night": dict(sun=(30, 27), sunI=2.2, sunC=(.58, .74, 1), sky=None, top=(.004, .009, .032), low=(.030, .062, .140), fog=(.036, .070, .150), fogTop=(.012, .024, .070), fogK=.50, cloud=(.12, .17, .32), cover=.44, exp=.95, moon=(1, .98, .92), stars=1, lit=5, leaves=0, look="AgX - High Contrast"),
    "storm": dict(sun=(-20, 40), sunI=1.2, sunC=(.75, .84, 1), sky=None, top=(.030, .038, .062), low=(.125, .145, .200), fog=(.130, .150, .205), fogTop=(.065, .076, .115), fogK=.72, cloud=(.24, .27, .36), cover=.62, exp=.38, lit=3, leaves=0, look="AgX - High Contrast"),
    "crimson": dict(sun=(0, 17), sunI=1.8, sunC=(1, .16, .10), sky=None, top=(.022, .002, .005), low=(.13, .008, .010), fog=(.115, .009, .011), fogTop=(.030, .003, .007), fogK=.62, cloud=(.25, .018, .020), cover=.50, exp=.45, moon=(1.0, .055, .035), moonR=7.5, lit=0, leaves=0, look="AgX - High Contrast"),
}
# the part behind the gate is drawn a second time, much larger: compass angles and heights in degrees. Keep in step with world.js
FRONT = (-72, 72, -12, 40)
LAKE = -56

rng = np.random.default_rng(5)
PERM = np.concatenate([rng.permutation(256)] * 2)
GRAD = np.stack([np.cos(np.arange(256) * 2.399), np.sin(np.arange(256) * 2.399)], 1)


def perlin(x, y):
    xi, yi = np.floor(x).astype(int), np.floor(y).astype(int)
    xf, yf = x - xi, y - yi
    u, v = xf ** 3 * (xf * (xf * 6 - 15) + 10), yf ** 3 * (yf * (yf * 6 - 15) + 10)

    def g(a, b):
        h = GRAD[PERM[PERM[(xi + a) & 255] + ((yi + b) & 255)]]
        return h[..., 0] * (xf - a) + h[..., 1] * (yf - b)
    return (g(0, 0) * (1 - u) + g(1, 0) * u) * (1 - v) + (g(0, 1) * (1 - u) + g(1, 1) * u) * v


def ridged(x, y, octaves=9):
    s, amp, f, w = 0, .5, 1.0, 1.0
    for _ in range(octaves):
        n = 1 - np.abs(perlin(x * f + 17.3, y * f + 4.1)) * 2.1
        n = np.clip(n, 0, 1) ** 2 * w
        w = np.clip(n * 1.9, 0, 1)
        s = s + n * amp
        f *= 2.07
        amp *= .5
    return s


def height(x, y):
    r = np.hypot(x, y)
    warp = perlin(x / 900 + 3, y / 900) * 260
    h = ridged((x + warp) / 1500, (y - warp) / 1500)
    rise = np.clip((r - 260) / 2100, 0, 1) ** .85
    a = np.arctan2(x, y)  # 0 = behind the gate
    gap = 1 - .55 * np.exp(-((a - .05) / .36) ** 2)  # leave open sky behind the gate
    near = np.clip((r - 60) / 260, 0, 1)
    basin = np.exp(-(((y - 800) / 430) ** 2 + ((x - 40) / 640) ** 2) * 1.1)  # a lake lies in the valley behind the gate
    fine = ridged(x / 210, y / 210, 6) * 60 * np.clip(rise * 2.2, 0, 1) + perlin(x / 47, y / 47) * 9 * near
    return -66 + rise * (60 + 1250 * h * gap) + perlin(x / 130, y / 130) * 22 * np.clip(r / 500, 0, 1) + fine - 34 * basin


def node(nt, kind, **kw):
    n = nt.nodes.new(kind)
    for k, v in kw.items():
        setattr(n, k, v)
    return n


def math_node(nt, op, a, b=None, c=None, clamp=False):
    n = node(nt, "ShaderNodeMath", operation=op, use_clamp=clamp)
    for i, v in enumerate((a, b, c)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            nt.links.new(v, n.inputs[i])
    return n.outputs[0]


def fogged(mat, T, shader):
    """Distance and height haze worked out per ray, so it renders without noise."""
    nt = mat.node_tree
    geo, cam = node(nt, "ShaderNodeNewGeometry"), node(nt, "ShaderNodeCameraData")
    z = node(nt, "ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Position"], z.inputs[0])
    dist = math_node(nt, "MULTIPLY", cam.outputs["View Distance"], -T["fogK"] / 2600)
    far = math_node(nt, "SUBTRACT", 1, math_node(nt, "EXPONENT", dist))
    nz = node(nt, "ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value, nz.inputs["Detail"].default_value = .0035, 7
    nt.links.new(geo.outputs["Position"], nz.inputs["Vector"])
    top = math_node(nt, "MULTIPLY_ADD", nz.outputs["Fac"], 230, -150)
    low = math_node(nt, "DIVIDE", math_node(nt, "SUBTRACT", top, z.outputs[2]), 80, clamp=True)
    low = math_node(nt, "MULTIPLY", low, math_node(nt, "MULTIPLY", cam.outputs["View Distance"], 1 / 420, clamp=True))
    k = math_node(nt, "MAXIMUM", far, low, clamp=True)
    mixc = node(nt, "ShaderNodeMix", data_type="RGBA")
    mixc.inputs[6].default_value, mixc.inputs[7].default_value = (*T["fog"], 1), (*T["fogTop"], 1)
    nt.links.new(math_node(nt, "DIVIDE", math_node(nt, "ADD", z.outputs[2], 60), 700, clamp=True), mixc.inputs[0])
    em = node(nt, "ShaderNodeEmission")
    nt.links.new(mixc.outputs[2], em.inputs[0])
    mx, out = node(nt, "ShaderNodeMixShader"), node(nt, "ShaderNodeOutputMaterial")
    nt.links.new(k, mx.inputs[0]); nt.links.new(shader, mx.inputs[1]); nt.links.new(em.outputs[0], mx.inputs[2]); nt.links.new(mx.outputs[0], out.inputs[0])


def terrain(T, front=False):
    na, nr = (4200, 1500) if front else (1800, 620)  # twice: the part in view as fine as the picture needs it, the rest coarser
    lo, hi = math.radians(FRONT[0] - 3), math.radians(FRONT[1] + 3); a = np.linspace(lo, hi, na) if front else np.linspace(hi - .01, math.tau + lo + .01, na)
    r = 45 * (7200 / 45) ** np.linspace(0, 1, nr)
    A, R = np.meshgrid(a, r)
    X, Y = np.sin(A) * R, np.cos(A) * R
    Z = height(X, Y)
    v = np.stack([X, Y, Z], -1).reshape(-1, 3).astype(np.float32)
    i = (np.arange(nr - 1)[:, None] * na + np.arange(na - 1)[None]).reshape(-1)
    f = np.stack([i, i + na, i + na + 1, i + 1], -1).astype(np.int32)
    me = bpy.data.meshes.new("terrain"); me.vertices.add(len(v)); me.vertices.foreach_set("co", v.ravel()); me.loops.add(f.size); me.loops.foreach_set("vertex_index", f.ravel()); me.polygons.add(len(f)); me.polygons.foreach_set("loop_start", np.arange(0, f.size, 4, dtype=np.int32)); me.polygons.foreach_set("use_smooth", np.ones(len(f), bool)); me.update(calc_edges=True)
    ob = bpy.data.objects.new("terrain", me)
    bpy.context.scene.collection.objects.link(ob)
    m = bpy.data.materials.new("terrain"); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    geo, sep, nrm = node(nt, "ShaderNodeNewGeometry"), node(nt, "ShaderNodeSeparateXYZ"), node(nt, "ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Position"], sep.inputs[0]); nt.links.new(geo.outputs["Normal"], nrm.inputs[0])
    n1, n2 = node(nt, "ShaderNodeTexNoise"), node(nt, "ShaderNodeTexNoise")
    for n, s, d in ((n1, .012, 10), (n2, .030, 15)):
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = s, d
        nt.links.new(geo.outputs["Position"], n.inputs["Vector"])
    n2.inputs["Roughness"].default_value = .72; squash = node(nt, "ShaderNodeVectorMath", operation="MULTIPLY"); squash.inputs[1].default_value = (1, 1, .22); nt.links.new(geo.outputs["Position"], squash.inputs[0]); nt.links.new(squash.outputs[0], n2.inputs["Vector"])
    rock = node(nt, "ShaderNodeValToRGB")
    for e, (p, c) in zip(rock.color_ramp.elements, ((.36, (.050, .046, .050, 1)), (.64, (.30, .265, .235, 1)))):
        e.position, e.color = p, c
    nt.links.new(n2.outputs["Fac"], rock.inputs[0])

    def mixed(fac, a, b):
        x = node(nt, "ShaderNodeMix", data_type="RGBA")
        nt.links.new(fac, x.inputs[0])
        for q, i in ((a, 6), (b, 7)):
            if isinstance(q, tuple):
                x.inputs[i].default_value = q
            else:
                nt.links.new(q, x.inputs[i])
        return x.outputs[2]
    line = math_node(nt, "MULTIPLY_ADD", n1.outputs["Fac"], 420, -60)
    flat = math_node(nt, "MULTIPLY", math_node(nt, "SUBTRACT", nrm.outputs[2], .46), 4, clamp=True)
    snow = math_node(nt, "MULTIPLY", math_node(nt, "DIVIDE", math_node(nt, "SUBTRACT", sep.outputs[2], line), 70, clamp=True), flat)
    grass = math_node(nt, "MULTIPLY", math_node(nt, "DIVIDE", math_node(nt, "SUBTRACT", math_node(nt, "SUBTRACT", line, 30), sep.outputs[2]), 90, clamp=True), flat)
    c = mixed(grass, rock.outputs[0], (.060, .100, .030, 1))
    c = mixed(snow, c, (.80, .84, .90, 1))
    b = node(nt, "ShaderNodeBsdfPrincipled")
    nt.links.new(c, b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .85
    bump = node(nt, "ShaderNodeBump"); bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 1.0, 9
    nt.links.new(n2.outputs["Fac"], bump.inputs["Height"]); nt.links.new(bump.outputs[0], b.inputs["Normal"])
    fogged(m, T, b.outputs[0])
    me.materials.append(m)


def forest(T):
    """Conifers instanced on small triangles; each triangle's size sets a tree's height."""
    rnd = random.Random(2)
    v, f = [], []
    for i in range(13):  # one tree: drooping star-shaped skirts
        t = i / 13
        R, z = .235 * (1 - t) ** .9 + .012, .10 + .86 * t
        n, b = 15, len(v)
        v.append((0, 0, z + .115))
        for k in range(n):
            a = math.tau * k / n + i
            q = R * (1 if k % 2 else .50) * rnd.uniform(.75, 1.15)
            v.append((math.cos(a) * q, math.sin(a) * q, z - (.055 if k % 2 else -.01)))
        f += [(b, b + 1 + k, b + 1 + (k + 1) % n) for k in range(n)]
    me = bpy.data.meshes.new("pine"); me.from_pydata(v, [], f)
    m = bpy.data.materials.new("pine"); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    info, ramp, b = node(nt, "ShaderNodeObjectInfo"), node(nt, "ShaderNodeValToRGB"), node(nt, "ShaderNodeBsdfPrincipled")
    ramp.color_ramp.interpolation = "CONSTANT" if T["leaves"] else "LINEAR"
    for e, c in zip(ramp.color_ramp.elements, ((.012, .034, .018, 1), (.052, .090, .030, 1))):
        e.color = c
    if T["leaves"]:  # autumn among the firs
        for p, c in ((.30, (.022, .052, .022, 1)), (.58, (.050, .085, .026, 1)), (.78, (.36, .105, .018, 1)), (.88, (.46, .22, .030, 1)), (.95, (.30, .040, .018, 1))):
            ramp.color_ramp.elements.new(p).color = c
    nt.links.new(info.outputs["Random"], ramp.inputs[0]); nt.links.new(ramp.outputs[0], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .9
    fogged(m, T, b.outputs[0]); me.materials.append(m)
    tree = bpy.data.objects.new("pine", me); bpy.context.scene.collection.objects.link(tree)
    g = np.random.default_rng(9)
    n = 420000
    r, a = 170 * (4200 / 170) ** g.random(n), g.random(n) * 2 * np.pi
    x, y = np.sin(a) * r, np.cos(a) * r
    z = height(x, y)
    e = 6.0
    slope = np.hypot(height(x + e, y) - z, height(x, y + e) - z) / e
    keep = (slope < 1.15) & (z > LAKE + 4) & (np.hypot(x - 175, y - 1330) > 190) & (np.hypot((x + 340) / 1.4, y - 1080) > 130) & (z < 190 + 150 * perlin(x / 210, y / 210)) & (perlin(x / 160 + 9, y / 160) > -.30)
    x, y, z = x[keep], y[keep], z[keep]
    s = g.uniform(11, 25, len(x)) ; th = g.random(len(x)) * 6.28
    vs = np.empty((len(x) * 3, 3))
    for k in range(3):
        q = th + k * 2 * np.pi / 3
        vs[k::3] = np.stack([x + np.cos(q) * s * .8774, y + np.sin(q) * s * .8774, z - 1], 1)
    pm = bpy.data.meshes.new("spots"); pm.from_pydata(vs.tolist(), [], np.arange(len(vs)).reshape(-1, 3).tolist())
    host = bpy.data.objects.new("spots", pm); bpy.context.scene.collection.objects.link(host)
    tree.parent = host; host.instance_type = "FACES"; host.use_instance_faces_scale = True; host.instance_faces_scale = 1; host.show_instancer_for_render = False
    print("TREES", len(x))


def paintwork(name, c, T, rough=.7, glow=0.):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    if glow:
        b = node(nt, "ShaderNodeEmission"); b.inputs[0].default_value, b.inputs[1].default_value = (*c, 1), glow
    else:
        b = node(nt, "ShaderNodeBsdfPrincipled"); b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (*c, 1), rough
    fogged(m, T, b.outputs[0]); return m


def village(T):
    """A town on the shore of the lake: houses in rows, two pagodas and a red gate standing in the water."""
    v, f, mat = [], [], []

    def box(c, s, m, turn=0., top=1.):
        b = len(v); co, si = math.cos(turn), math.sin(turn)
        for z, k in ((0, 1), (1, top)):
            for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                X, Y = x * s[0] * k, y * s[1] * k; v.append((c[0] + X * co - Y * si, c[1] + X * si + Y * co, c[2] + z * s[2]))
        for q in ((0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)):
            f.append(tuple(b + i for i in q)); mat.append(m)

    def roof(c, s, h, turn, m=1):  # eaves that turn up at the corners
        b = len(v); co, si = math.cos(turn), math.sin(turn); rings = ((1.0, 0., .13), (.74, .20, .03), (.44, .52, 0), (.16, 1., 0))
        for k, z, lift in rings:
            for i in range(16):
                a = i / 16 * 4; e, t = int(a), a % 1; x, y = ((-1 + 2 * t, -1), (1, -1 + 2 * t), (1 - 2 * t, 1), (-1, 1 - 2 * t))[e]; X, Y = x * s[0] * k, y * s[1] * k; v.append((c[0] + X * co - Y * si, c[1] + X * si + Y * co, c[2] + (z + lift * abs(2 * t - 1) ** 3) * h))
        for j in range(3):
            for i in range(16):
                f.append((b + j * 16 + i, b + j * 16 + (i + 1) % 16, b + j * 16 + 16 + (i + 1) % 16, b + j * 16 + 16 + i)); mat.append(m)
        f.append(tuple(b + 48 + i for i in range(16))); mat.append(m); f.append(tuple(b + i for i in range(15, -1, -1))); mat.append(3)

    def house(x, y, w, d, h, turn, floors=1):
        z = float(height(np.array([x]), np.array([y]))[0]); z = max(z, LAKE + 2.5) - 1
        box((x, y, z - 6), (w * 1.04, d * 1.04, 7), 4, turn)
        for i in range(floors):
            k = 1 - .16 * i; box((x, y, z + 1 + i * (h + 1.6)), (w * k, d * k, h), 0, turn)
            for q in (-.55, 0, .55):  # windows
                for side in (-1, 1):
                    box((x + math.cos(turn) * w * k * q - math.sin(turn) * d * k * side, y + math.sin(turn) * w * k * q + math.cos(turn) * d * k * side, z + 1 + i * (h + 1.6) + h * .30), (w * k * .17, .25, h * .42), 2, turn)
            roof((x, y, z + 1 + i * (h + 1.6) + h), (w * k * 1.32, d * k * 1.42), h * (.95 if i == floors - 1 else .5), turn)

    def pagoda(x, y, s, floors=5):
        z = max(float(height(np.array([x]), np.array([y]))[0]), LAKE + 2.5) - 1; box((x, y, z - 8), (s * 1.3, s * 1.3, 11), 4); z += 3
        for i in range(floors):
            k = (1 - .135 * i) * s; box((x, y, z), (k * .74, k * .74, s * .62), 3)
            for q in (-.40, 0, .40):
                for a in range(4):
                    t = a * math.pi / 2; box((x + math.cos(t) * k * .745 - math.sin(t) * k * q, y + math.sin(t) * k * .745 + math.cos(t) * k * q, z + s * .14), (.25, k * .13, s * .34), 2, t)
            z += s * .62; roof((x, y, z), (k * 1.36, k * 1.36), s * .40, 0); z += s * .30
        box((x, y, z), (.5, .5, s * 1.3), 5, 0, .3)
        for i in range(5):
            box((x, y, z + s * (.25 + .16 * i)), (1.6 - .2 * i, 1.6 - .2 * i, .7), 5)
    rnd = random.Random(12)
    pagoda(120, 1240, 34); pagoda(-300, 1010, 24, 4); pagoda(470, 1220, 22, 4)
    for cx, cy, n, spread in ((190, 1290, 74, 170), (-340, 1060, 44, 130), (450, 1190, 34, 120), (-20, 1560, 40, 210)):
        put = []
        for _ in range(n * 6):
            x, y = cx + rnd.gauss(0, spread), cy + rnd.gauss(0, spread * .55); z = float(height(np.array([x]), np.array([y]))[0])
            if len(put) < n and LAKE + 1 < z < LAKE + 150 and all(math.hypot(x - a, y - b) > 31 for a, b in put) and math.hypot(x - 120, y - 1240) > 56:
                put.append((x, y)); house(x, y, rnd.uniform(9, 15), rnd.uniform(7.5, 10), rnd.uniform(6.0, 7.6), rnd.choice((0, .3, -.35, 1.57, 1.3)) + rnd.uniform(-.1, .1), rnd.choice((1, 1, 2, 2, 3)))
    x, y, z, s = -60, 640, LAKE - 1, 27  # the gate in the lake
    for q in (-1, 1):
        box((x + q * s * .72, y, z), (1.25, 1.25, s * 1.75), 3, 0, .86)
    box((x, y, z + s * 1.18), (s * .98, .8, 1.5), 3); box((x, y, z + s * 1.62), (s * 1.16, 1.2, 1.6), 3); box((x, y, z + s * 1.62 + 1.6), (s * 1.26, 1.7, 1.2), 1)
    me = bpy.data.meshes.new("village"); me.from_pydata(v, [], f)
    lit = T["lit"]
    for args in (("plaster", (.62, .55, .44)), ("tiles", (.040, .052, .070), .45), ("window", (1.0, .52, .18) if lit else (.06, .05, .05), .4, lit), ("red", (.42, .045, .026)), ("stone", (.20, .19, .18)), ("gold", (.65, .42, .12), .3)):
        me.materials.append(paintwork(args[0], args[1], T, args[2] if len(args) > 2 else .7, args[3] if len(args) > 3 else 0))
    me.polygons.foreach_set("material_index", mat); bpy.context.scene.collection.objects.link(bpy.data.objects.new("village", me))


def lake(T):
    me = bpy.data.meshes.new("lake"); R = 2600; me.from_pydata([(-R, -R, LAKE), (R, -R, LAKE), (R, R, LAKE), (-R, R, LAKE)], [], [(0, 1, 2, 3)])
    m = bpy.data.materials.new("lake"); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); b = node(nt, "ShaderNodeBsdfPrincipled"); b.inputs["Base Color"].default_value = (.012, .060, .080, 1); b.inputs["Roughness"].default_value = .06
    geo, n, bump = node(nt, "ShaderNodeNewGeometry"), node(nt, "ShaderNodeTexNoise"), node(nt, "ShaderNodeBump"); n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = .16, 6; nt.links.new(geo.outputs["Position"], n.inputs["Vector"]); bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = .10, 1.2
    nt.links.new(n.outputs["Fac"], bump.inputs["Height"]); nt.links.new(bump.outputs[0], b.inputs["Normal"]); fogged(m, T, b.outputs[0]); me.materials.append(m); bpy.context.scene.collection.objects.link(bpy.data.objects.new("lake", me))


def world(T, d):
    w = bpy.data.worlds.new("w"); w.use_nodes = True; bpy.context.scene.world = w
    nt = w.node_tree; nt.nodes.clear()
    tc, sep = node(nt, "ShaderNodeTexCoord"), node(nt, "ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    h = sep.outputs[2]

    def mix(fac, a, b, mode="MIX"):
        x = node(nt, "ShaderNodeMix", data_type="RGBA", blend_type=mode)
        for q, i in ((fac, 0), (a, 6), (b, 7)):
            if isinstance(q, (tuple, float, int)):
                x.inputs[i].default_value = q
            else:
                nt.links.new(q, x.inputs[i])
        return x.outputs[2]
    if T["sky"]:
        s = node(nt, "ShaderNodeTexSky", sky_type="MULTIPLE_SCATTERING", sun_disc=False)
        s.sun_elevation, s.sun_rotation = math.radians(T["sun"][1]), math.radians(T["sun"][0])
        s.air_density, s.aerosol_density = 1.1, 1.6
        c = mix(1.0, s.outputs[0], tuple(T["sky"] * k for k in T.get("tint", (1, 1, 1))) + (1,), "MULTIPLY")
    else:
        c = mix(math_node(nt, "POWER", math_node(nt, "MAXIMUM", h, 0), .55, clamp=True), (*T["low"], 1), (*T["top"], 1))
    dirv = node(nt, "ShaderNodeVectorMath", operation="DOT_PRODUCT")
    nt.links.new(tc.outputs["Generated"], dirv.inputs[0]); dirv.inputs[1].default_value = d
    dot = math_node(nt, "MAXIMUM", dirv.outputs["Value"], 0)
    if T.get("stars"):
        vor = node(nt, "ShaderNodeTexVoronoi"); vor.inputs["Scale"].default_value = 210
        nt.links.new(tc.outputs["Generated"], vor.inputs["Vector"])
        star = math_node(nt, "POWER", math_node(nt, "SUBTRACT", 1, math_node(nt, "MULTIPLY", vor.outputs["Distance"], 6), clamp=True), 3)
        pick = node(nt, "ShaderNodeSeparateColor"); nt.links.new(vor.outputs["Color"], pick.inputs[0])
        star = math_node(nt, "MULTIPLY", star, math_node(nt, "POWER", pick.outputs[0], 14))
        way = node(nt, "ShaderNodeTexNoise"); way.inputs["Scale"].default_value, way.inputs["Detail"].default_value = 3.2, 9
        nt.links.new(tc.outputs["Generated"], way.inputs["Vector"])
        c = mix(1.0, c, mix(math_node(nt, "POWER", way.outputs["Fac"], 5), (0, 0, 0, 1), (.11, .10, .20, 1)), "ADD")
        em = node(nt, "ShaderNodeCombineColor"); [nt.links.new(math_node(nt, "MULTIPLY", star, k), em.inputs[i]) for i, k in enumerate((1.5, 1.6, 1.9))]
        c = mix(1.0, c, em.outputs[0], "ADD")
    if T.get("moon"):
        R = math.radians(T.get("moonR", 2.2))
        disc = math_node(nt, "MULTIPLY", math_node(nt, "SUBTRACT", dot, math.cos(R)), 1 / (1 - math.cos(R * .97)) * 14, clamp=True)
        nz = node(nt, "ShaderNodeTexNoise"); nz.inputs["Scale"].default_value, nz.inputs["Detail"].default_value = 26 * 2.2 / T.get("moonR", 2.2), 8
        nt.links.new(tc.outputs["Generated"], nz.inputs["Vector"])
        face = mix(math_node(nt, "MULTIPLY", math_node(nt, "SUBTRACT", nz.outputs["Fac"], .42), 5, clamp=True), tuple(k * .42 for k in T["moon"]) + (1,), (*T["moon"], 1))
        c = mix(disc, c, mix(1.0, face, (1.15,) * 3 + (1,), "MULTIPLY"))
    if T["sunI"] > 1:
        g = math_node(nt, "ADD", math_node(nt, "MULTIPLY", math_node(nt, "POWER", dot, 900), 3.0 if T["sky"] else .0), math_node(nt, "MULTIPLY", math_node(nt, "POWER", dot, 14), .42 if T["sky"] else .10))
        glow = node(nt, "ShaderNodeCombineColor"); [nt.links.new(math_node(nt, "MULTIPLY", g, k), glow.inputs[i]) for i, k in enumerate(T["sunC"])]
        c = mix(1.0, c, glow.outputs[0], "ADD")
    # Clouds on a flat layer, thinner toward the horizon
    proj = node(nt, "ShaderNodeCombineXYZ")
    dz = math_node(nt, "ADD", math_node(nt, "MAXIMUM", h, 0), .13)
    nt.links.new(math_node(nt, "DIVIDE", sep.outputs[0], dz), proj.inputs[0]); nt.links.new(math_node(nt, "DIVIDE", sep.outputs[1], dz), proj.inputs[1])
    dens = []
    for off in (0, .10):
        mp = node(nt, "ShaderNodeVectorMath", operation="ADD"); nt.links.new(proj.outputs[0], mp.inputs[0]); mp.inputs[1].default_value = (d.x * off + 3.7, d.y * off + 1.2, 0)
        n = node(nt, "ShaderNodeTexNoise"); n.inputs["Scale"].default_value, n.inputs["Detail"].default_value, n.inputs["Roughness"].default_value, n.inputs["Distortion"].default_value = .62, 11, .58, .35
        nt.links.new(mp.outputs[0], n.inputs["Vector"])
        dens.append(math_node(nt, "MULTIPLY", math_node(nt, "SUBTRACT", n.outputs["Fac"], 1 - T["cover"]), 5.5, clamp=True))
    lit = math_node(nt, "SUBTRACT", 1, math_node(nt, "MULTIPLY", dens[1], .72))
    cc = mix(lit, tuple(a * .30 + b * .35 for a, b in zip(T["cloud"], T["fogTop"])) + (1,), (*T["cloud"], 1))
    edge = math_node(nt, "MULTIPLY", math_node(nt, "MULTIPLY", dens[0], .93), math_node(nt, "MULTIPLY", h, 9, clamp=True))
    c = mix(edge, c, cc)
    haze = math_node(nt, "POWER", math_node(nt, "SUBTRACT", 1, math_node(nt, "MULTIPLY", math_node(nt, "MAXIMUM", h, 0), 3.2), clamp=True), 2.2)
    c = mix(math_node(nt, "MULTIPLY", haze, .80), c, (*T["fog"], 1))
    bg = node(nt, "ShaderNodeBackground"); out = node(nt, "ShaderNodeOutputWorld")
    nt.links.new(c, bg.inputs[0]); nt.links.new(bg.outputs[0], out.inputs[0])


def render(name, out, width, front=0, samples=96):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    T, sc = THEMES[name], bpy.context.scene
    a, e = map(math.radians, T["sun"])
    d = Vector((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)))
    terrain(T); terrain(T, True); forest(T); village(T); lake(T); world(T, d)
    l = bpy.data.lights.new("sun", "SUN"); l.energy, l.color, l.angle = T["sunI"], T["sunC"], math.radians(T.get("size", 2))
    lo = bpy.data.objects.new("sun", l); lo.rotation_euler = d.to_track_quat("Z", "Y").to_euler(); sc.collection.objects.link(lo)
    cam = bpy.data.cameras.new("c"); cam.type = "PANO"; cam.clip_end = 20000; cam.panorama_type = "EQUIRECTANGULAR"
    co = bpy.data.objects.new("c", cam); co.location, co.rotation_euler = (0, 0, 2), (math.pi / 2, 0, 0); sc.collection.objects.link(co); sc.camera = co
    sc.render.engine = "CYCLES"; p = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA", "HIP"):
        try:
            p.compute_device_type = kind; p.get_devices()
            if any(x.type == kind for x in p.devices):
                for x in p.devices:
                    x.use = x.type == kind
                sc.cycles.device = "GPU"; break
        except TypeError:
            pass
    sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.max_bounces = samples, True, 4
    sc.render.resolution_x, sc.render.resolution_y = width, width // 2
    sc.view_settings.view_transform, sc.view_settings.look, sc.view_settings.exposure = "AgX", T["look"], T["exp"]
    sc.render.image_settings.file_format, sc.render.image_settings.quality = "WEBP", 93
    if width:
        sc.render.filepath = os.path.join(out, "sky-%s.webp" % name); bpy.ops.render.render(write_still=True); print("SKY", name, os.path.getsize(sc.render.filepath) // 1024, "KB", flush=True)
    if front:
        a, b, lo, hi = map(math.radians, FRONT); cam.longitude_min, cam.longitude_max, cam.latitude_min, cam.latitude_max = a, b, lo, hi; sc.render.resolution_x, sc.render.resolution_y = front, round(front * (hi - lo) / (b - a) / 8) * 8
        sc.render.filepath = os.path.join(out, "vista-%s.webp" % name); bpy.ops.render.render(write_still=True); print("VISTA", name, sc.render.resolution_x, sc.render.resolution_y, os.path.getsize(sc.render.filepath) // 1024, "KB", flush=True)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    os.makedirs(args[0], exist_ok=True)
    for t in args[4:] or THEMES:
        render(t, os.path.abspath(args[0]), int(args[1]), int(args[2]), int(args[3]))
