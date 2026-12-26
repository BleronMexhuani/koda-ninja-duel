"""Real people for the ninja: takes MakeHuman bodies (CC0), fits them to our skeleton and stores them for wardrobe.py.
Needs the MPFB extension with the MakeHuman system assets.
blender -b -P art/people.py -- <cache dir> [face ...]"""
import importlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np
from mathutils import Matrix, Vector
from rig import *

SV = importlib.import_module("bl_ext.user_default.mpfb.services")
H, T, LOC, CL = SV.HumanService, SV.TargetService, SV.LocationService, SV.ClothesService
DATA, TG = LOC.get_user_data(), os.path.join(LOC.get_mpfb_root(), "data", "targets")

# sex, age (.5 = 25 years), muscle, weight, asian/european/african shares, skin photo, brows, lashes, face shaping
FACES = {
    "calm":   dict(sex="m", age=.52, mus=.68, wgt=.46, race=(.62, .38, 0), skin="young_asian_male", brow="012", t={"head/head-angle-out": .3, "chin/chin-width-decr": .25, "chin/chin-bones-incr": .3, "cheek/*-cheek-bones-incr": .35, "eyes/*-eye-height2-decr": .15, "nose/nose-scale-horiz-decr": .35}),
    "young":  dict(sex="m", age=.46, mus=.62, wgt=.42, race=(.45, .55, 0), skin="young_caucasian_male2", brow="004", t={"head/head-oval": .5, "chin/chin-width-decr": .4, "eyes/*-eye-scale-incr": .3, "nose/nose-scale-horiz-decr": .3}),
    "worn":   dict(sex="m", age=.66, mus=.78, wgt=.50, race=(.35, .65, 0), skin="middleage_caucasian_male", brow="009", t={"head/head-square": .45, "chin/chin-bones-incr": .55, "chin/chin-prominent-incr": .3, "cheek/*-cheek-inner-decr": .4, "nose/nose-hump-incr": .35}),
    "stern":  dict(sex="m", age=.55, mus=.75, wgt=.48, race=(.1, .15, .75), skin="young_african_male", brow="002", t={"head/head-rectangular": .3, "chin/chin-bones-incr": .4, "cheek/*-cheek-bones-incr": .3}),
    "sharp":  dict(sex="f", age=.50, mus=.58, wgt=.42, race=(.65, .35, 0), skin="young_asian_female", brow="011", t={"head/head-diamond": .35, "chin/chin-triangle": .25, "cheek/*-cheek-bones-incr": .35, "eyes/*-eye-corner2-up": .3, "nose/nose-scale-horiz-decr": .3}),
    "gentle": dict(sex="f", age=.50, mus=.54, wgt=.44, race=(.40, .60, 0), skin="young_caucasian_female", brow="010", t={"head/head-oval": .6, "eyes/*-eye-scale-incr": .3, "mouth/mouth-lowerlip-volume-incr": .3, "nose/nose-scale-horiz-decr": .3}),
    "bold":   dict(sex="f", age=.52, mus=.62, wgt=.44, race=(.1, .2, .7), skin="young_african_female", brow="001", t={"head/head-diamond": .3, "cheek/*-cheek-bones-incr": .4, "eyes/*-eye-corner2-up": .2}),
    "refined": dict(sex="m", age=.50, mus=.60, wgt=.40, race=(.70, .30, 0), skin="young_asian_male", brow="003", t={"head/head-oval": .45, "head/head-scale-vert-incr": .25, "chin/chin-triangle": .30, "chin/chin-width-decr": .35, "cheek/*-cheek-bones-incr": .55, "cheek/*-cheek-volume-decr": .35, "eyes/*-eye-corner2-up": .35, "eyes/*-eye-height2-decr": .25, "eyes/*-eye-bag-incr": .35, "nose/nose-scale-horiz-decr": .45, "nose/nose-greek-incr": .25, "mouth/mouth-scale-horiz-decr": .15}),
    "fierce":  dict(sex="m", age=.52, mus=.80, wgt=.46, race=(.35, .65, 0), skin="young_caucasian_male", brow="006", t={"head/head-triangular": .20, "chin/chin-bones-incr": .55, "chin/chin-prominent-incr": .25, "chin/chin-cleft-incr": .35, "cheek/*-cheek-bones-incr": .40, "eyebrows/eyebrows-angle-down": .55, "eyebrows/eyebrows-trans-down": .25, "eyes/*-eye-corner2-up": .45, "eyes/*-eye-height2-decr": .30, "nose/nose-scale-horiz-decr": .20, "mouth/mouth-angles-down": .25}),
    "elder":   dict(sex="m", age=.84, mus=.55, wgt=.42, race=(.85, .15, 0), skin="old_asian_male", brow="007", t={"head/head-oval": .3, "cheek/*-cheek-bones-incr": .55, "cheek/*-cheek-inner-decr": .45, "eyes/*-eye-eyefold-down": .35, "eyes/*-eye-bag-incr": .4, "nose/nose-hump-incr": .25, "mouth/mouth-laugh-lines-in": .5, "ears/*-ear-scale-incr": .25}),
    "steady":  dict(sex="m", age=.60, mus=.82, wgt=.56, race=(.15, .20, .65), skin="middleage_african_male", brow="005", t={"head/head-square": .45, "chin/chin-bones-incr": .45, "chin/chin-width-incr": .25, "eyes/*-eye-scale-incr": .10, "nose/nose-scale-horiz-decr": .15, "mouth/mouth-angles-up": .25}),
    "fair":    dict(sex="f", age=.50, mus=.55, wgt=.42, race=(.25, .75, 0), skin="young_caucasian_female2", brow="010", t={"head/head-oval": .5, "chin/chin-triangle": .30, "chin/chin-width-decr": .20, "cheek/*-cheek-bones-incr": .35, "eyes/*-eye-scale-incr": .35, "eyes/*-eye-corner2-up": .20, "nose/nose-point-up": .35, "nose/nose-scale-horiz-decr": .40, "mouth/mouth-upperlip-volume-incr": .30, "mouth/mouth-lowerlip-volume-incr": .35}),
    "soft":    dict(sex="f", age=.50, mus=.50, wgt=.50, race=(.80, .20, 0), skin="young_asian_female", brow="008", t={"head/head-round": .40, "cheek/*-cheek-volume-incr": .35, "chin/chin-width-decr": .15, "eyes/*-eye-scale-incr": .45, "eyes/*-eye-height2-incr": .20, "nose/nose-scale-horiz-decr": .35, "nose/nose-scale-vert-decr": .20, "mouth/mouth-angles-up": .35, "mouth/mouth-lowerlip-volume-incr": .30}),
    "wise":    dict(sex="f", age=.70, mus=.52, wgt=.46, race=(.70, .30, 0), skin="middleage_asian_female", brow="011", t={"head/head-oval": .45, "cheek/*-cheek-bones-incr": .50, "cheek/*-cheek-inner-decr": .20, "eyes/*-eye-eyefold-down": .20, "eyes/*-eye-corner2-up": .20, "nose/nose-scale-horiz-decr": .35, "mouth/mouth-angles-up": .20}),
    "fiery":   dict(sex="f", age=.52, mus=.66, wgt=.44, race=(.30, .35, .35), skin="middleage_african_female", brow="012", t={"head/head-diamond": .45, "chin/chin-triangle": .20, "cheek/*-cheek-bones-incr": .60, "eyebrows/eyebrows-angle-down": .40, "eyes/*-eye-corner2-up": .50, "eyes/*-eye-scale-incr": .15, "nose/nose-scale-horiz-decr": .35, "mouth/mouth-upperlip-volume-incr": .35, "mouth/mouth-lowerlip-volume-incr": .40}),
}
# game_engine rig bone -> ours; the client adds the finger joints
def bone_map():
    m = {"Root": "hips", "pelvis": "hips", "spine_01": "spine", "spine_02": "spine", "spine_03": "chest", "neck_01": "neck", "head": "head"}
    for s, S in (("_l", "L"), ("_r", "R")):
        m.update({"clavicle" + s: "chest", "upperarm" + s: "arm" + S, "lowerarm" + s: "fore" + S, "hand" + s: "hand" + S, "thigh" + s: "thigh" + S, "calf" + s: "shin" + S, "foot" + s: "foot" + S, "ball" + s: "foot" + S,
                  })
        for f in ("index", "middle", "ring", "pinky", "thumb"):
            m.update({"%s_0%d%s" % (f, n, s): "%s%d%s" % (f[0], n, S) for n in (1, 2, 3)})
    return m


BMAP = bone_map()
OURS = JOINTS


def targets(b, t):
    for k, v in t.items():
        for q in (["l", "r"] if "*" in k else [""]):
            f = os.path.join(TG, k.replace("*", q) + ".target.gz")
            if os.path.exists(f):
                T.load_target(b, f, weight=v)
            else:
                print("NO TARGET", k)


def coords(ob):
    n = len(ob.data.vertices)
    a = np.empty(n * 3); ob.data.vertices.foreach_get("co", a)
    return a.reshape(-1, 3)


def fit_maps(rig):
    """For each rig bone: the affine move from the MakeHuman rest pose to ours."""
    hb = {b.name: (rig.matrix_world @ b.head_local, rig.matrix_world @ b.tail_local) for b in rig.data.bones}
    j = {"hips": hb["pelvis"][0], "chest": hb["spine_03"][0], "neck": hb["neck_01"][0], "head": hb["head"][0]}
    out = {}

    def seg(a0, a1, b0, b1, width=1.0):
        d0, d1 = (a1 - a0), (b1 - b0)
        R = d0.rotation_difference(d1).to_matrix()
        u = d0.normalized()
        k = d1.length / d0.length
        S = Matrix.Identity(3) * width + Matrix([[u[i] * u[c] * (k - width) for c in range(3)] for i in range(3)])
        A = R @ S
        return A, Vector(b0) - A @ Vector(a0)
    for s, S in (("_l", "L"), ("_r", "R")):
        for a, b, o in (("upperarm", "lowerarm", "arm"), ("lowerarm", "hand", "fore"), ("thigh", "calf", "thigh"), ("calf", "foot", "shin")):
            out[o + S] = seg(hb[a + s][0], hb[b + s][0], BONES[o + S][1], BONES[o + S][2])
        A = hb["hand" + s][0]
        mid = sum((hb[f + "_01" + s][0] for f in ("index", "middle", "ring", "pinky")), Vector()) / 4
        R = (mid - A).rotation_difference(BONES["hand" + S][2] - BONES["hand" + S][1]).to_matrix()
        out["hand" + S] = (R, BONES["hand" + S][1] - R @ A)
        an = hb["foot" + s][0]
        out["foot" + S] = (Matrix.Identity(3), Vector((BONES["foot" + S][1].x - an.x, BONES["foot" + S][1].y - an.y, 0)))
    I = Matrix.Identity(3)
    # The trunk is stretched so hips and shoulders land on our joints; the head only moves.
    hipz, shz = (hb["thigh_l"][0].z, hb["upperarm_l"][0].z)
    k = (SH.z - HIP.z) / (shz - hipz)
    hx = HIP.x / hb["thigh_l"][0].x; sx = SH.x / hb["upperarm_l"][0].x
    dy = SH.y - hb["upperarm_l"][0].y
    out["trunk"] = (hipz, shz, k, hx, sx, dy, HIP.y - hb["thigh_l"][0].y)
    return out, hb


def fit(P, W, maps, hb):
    """Moves points (n,3) with weights (n,len(OURS)) onto our skeleton."""
    hipz, shz, k, hx, sx, dyS, dyH = maps["trunk"]
    out = np.zeros_like(P)
    ix = {n: i for i, n in enumerate(OURS)}
    t = np.clip((P[:, 2] - hipz) / (shz - hipz), 0, 1)
    tr = P.copy()
    tr[:, 0] *= hx + (sx - hx) * t
    tr[:, 1] += dyH + (dyS - dyH) * t
    tr[:, 2] = np.where(P[:, 2] < shz, HIP.z + (P[:, 2] - hipz) * k, SH.z + (P[:, 2] - shz))
    hd = P.copy(); hd[:, 1] += dyS; hd[:, 2] += SH.z - shz
    for S in "LR":
        for o, src in (("arm", ["arm"]), ("fore", ["fore"]), ("hand", ["hand"] + DIGITS), ("thigh", ["thigh"]), ("shin", ["shin"]), ("foot", ["foot"])):
            A, b = maps[o + S]
            q = P @ np.array(A).T + np.array(b)
            for x in src:
                out += q * W[:, ix[x + S]][:, None]
    for x in ("hips", "spine", "chest"):
        out += tr * W[:, ix[x]][:, None]
    for x in ("neck", "head"):
        out += hd * W[:, ix[x]][:, None]
    return out


def person(name):
    p = FACES[name]
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    tot = sum(p["race"])
    b = H.create_human(macro_detail_dict=dict(gender=1 if p["sex"] == "m" else 0, age=p["age"], muscle=p["mus"], weight=p["wgt"], proportions=.8, height=.5, cupsize=.35, firmness=.7,
                                              race=dict(zip(("asian", "caucasian", "african"), [x / tot for x in p["race"]]))))
    targets(b, p["t"])
    T.bake_targets(b)
    add = lambda kind, n, typ: H.add_mhclo_asset(os.path.join(DATA, kind, n, n + ".mhclo"), b, asset_type=typ, subdiv_levels=0, set_up_rigging=False, import_subrig=False, import_weights=False)
    add("eyes", "high-poly", "Eyes"); add("eyebrows", "eyebrow" + p["brow"], "Eyebrows"); add("eyelashes", "eyelashes02" if p["sex"] == "f" else "eyelashes01", "Eyelashes"); add("teeth", "teeth_base", "Teeth")
    extra = {o.name.split(".")[-1]: o for o in bpy.data.objects if o.type == "MESH" and o is not b}
    rig = H.add_builtin_rig(b, "game_engine")
    maps, hb = fit_maps(rig)
    base = coords(b)
    # expressions: blink and shout, as offsets
    shapes = {}
    race = "asian" if p["race"][0] >= max(p["race"]) else "caucasian" if p["race"][1] >= max(p["race"]) else "african"
    U = "expression/units/%s/" % race
    rest = {k: coords(o).copy() for k, o in extra.items()}
    for sh, t in (("blink", {U + "eye-left-closure": 1, U + "eye-right-closure": 1}), ("shout", {U + "mouth-open": .55, U + "eyebrows-left-down": .8, U + "eyebrows-right-down": .8, U + "nose-compression": .5, U + "mouth-upward-retraction": .3})):
        targets(b, t)
        kb = b.data.shape_keys.key_blocks
        cur = kb[0].data
        d = np.zeros_like(base)
        k0 = np.array([v.co for v in cur])
        for key in list(kb)[1:]:
            d += (np.array([v.co for v in key.data]) - k0) * key.value
        ex = {}
        for k, o in extra.items():
            try:
                CL.fit_clothes_to_human(o, b)
            except Exception as e:
                print("REFIT", k, e)
            ex[k] = coords(o) - rest[k]
        shapes[sh] = (d, ex)
        for key in reversed(list(kb)[1:]):
            b.shape_key_remove(key)
        b.shape_key_clear()
    # weights in our bones
    ix = {n: i for i, n in enumerate(OURS)}
    W = np.zeros((len(base), len(OURS)))
    gn = {g.index: g.name for g in b.vertex_groups}
    body = np.zeros(len(base), bool)
    for v in b.data.vertices:
        for g in v.groups:
            n = gn[g.group]
            if n in BMAP:
                W[v.index, ix[BMAP[n]]] += g.weight
            elif n == "body":
                body[v.index] = True
    W /= np.maximum(W.sum(1, keepdims=True), 1e-6)
    P = fit(base, W, maps, hb)
    res = dict(pos=P, wei=W, body=body)
    for sh, (d, ex) in shapes.items():
        res[sh] = fit(base + d, W, maps, hb) - P
    uv = b.data.uv_layers[0].data
    fs, us = [], []
    for f in b.data.polygons:
        if all(body[i] for i in f.vertices):
            v = list(f.vertices); l = list(f.loop_indices)
            if len(v) == 3:
                v.append(v[2]); l.append(l[2])
            fs.append(v); us.append([tuple(uv[i].uv) for i in l])
    res["faces"], res["uv"] = np.array(fs), np.array(us)
    hw = np.zeros((1, len(OURS))); hw[0, ix["head"]] = 1
    for k, o in extra.items():
        kind = "eye" if "poly" in k else "brow" if "brow" in k else "lash" if "lash" in k else "teeth"
        w = np.repeat(hw, len(rest[k]), 0)
        q = fit(rest[k], w, maps, hb)
        res[kind + "_pos"] = q
        for sh, (d, ex) in shapes.items():
            res[kind + "_" + sh] = fit(rest[k] + ex[k], w, maps, hb) - q
        uvl = o.data.uv_layers[0].data
        fs, us = [], []
        for f in o.data.polygons:
            v = list(f.vertices); l = list(f.loop_indices)
            if len(v) == 3:
                v.append(v[2]); l.append(l[2])
            fs.append(v); us.append([tuple(uvl[i].uv) for i in l])
        res[kind + "_faces"], res[kind + "_uv"] = np.array(fs), np.array(us)
    sk = os.path.join(DATA, "skins", p["skin"])
    res["skin"] = os.path.join(sk, next(f for f in os.listdir(sk) if f.endswith(".png")))
    res["brow"] = os.path.join(DATA, "eyebrows", "eyebrow" + p["brow"], "eyebrow%s.png" % p["brow"])
    # finger joints for the client, in our space
    jn = {}
    for s, S in (("_l", "L"), ("_r", "R")):
        A, t = maps["hand" + S]
        for n, src in (("fing", "_01"), ("f2", "_02"), ("f3", "_03")):
            c = sum((hb[f + src + s][0] for f in ("index", "middle", "ring", "pinky")), Vector()) / 4
            jn[n + S] = A @ c + t
        jn["th" + S] = A @ hb["thumb_02" + s][0] + t
        for f in ("index", "middle", "ring", "pinky", "thumb"):
            for n in (1, 2, 3):
                jn["%s%d%s" % (f[0], n, S)] = A @ hb["%s_0%d%s" % (f, n, s)][0] + t
            jn[f[0] + "4" + S] = A @ hb["%s_03%s" % (f, s)][1] + t  # the fingertip
    res["joint_names"], res["joints"] = np.array(list(jn)), np.array([tuple(v) for v in jn.values()])
    return res


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:]
    os.makedirs(a[0], exist_ok=True)
    for n in a[1:] or FACES:
        r = person(n)
        np.savez_compressed(os.path.join(a[0], n + ".npz"), **r)
        P = r["pos"][r["body"]]
        print("PERSON", n, len(r["faces"]), "faces; box", P.min(0).round(3), P.max(0).round(3), "kinds", [k for k in r if k.endswith("_pos")], "blink", np.abs(r["blink"]).max().round(4), np.abs(r["lash_blink"]).max().round(4), "shout", np.abs(r["shout"]).max().round(4), flush=True)
