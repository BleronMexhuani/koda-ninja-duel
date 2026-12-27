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
BODIES = {  # what clothes, hair and masks are fitted to; the faces sit on these
    "body_m": dict(sex="m", age=.52, mus=.68, wgt=.46, race=(.62, .38, 0), skin="young_asian_male", brow="012", t={"head/head-angle-out": .3, "chin/chin-width-decr": .25, "chin/chin-bones-incr": .3, "cheek/*-cheek-bones-incr": .35, "eyes/*-eye-height2-decr": .15, "nose/nose-scale-horiz-decr": .35}),
    "body_f": dict(sex="f", age=.50, mus=.58, wgt=.42, race=(.65, .35, 0), skin="young_asian_female", brow="011", t={"head/head-diamond": .35, "chin/chin-triangle": .25, "cheek/*-cheek-bones-incr": .35, "eyes/*-eye-corner2-up": .3, "nose/nose-scale-horiz-decr": .3}),
}
FACES = {
    "calm":    dict(sex="m", age=0.5, mus=0.66, wgt=0.42, race=(0.55, 0.45, 0), skin="young_asian_male", brow="004", t={"head/head-fat-decr": 0.45, "head/head-oval": 0.35, "eyes/*-eye-scale-incr": 0.4, "eyes/*-eye-corner2-up": 0.15, "nose/nose-scale-horiz-decr": 0.45, "nose/nose-volume-decr": 0.3, "nose/nose-hump-incr": 0.1, "neck/neck-scale-horiz-decr": 0.3, "chin/chin-width-decr": 0.35, "chin/chin-bones-incr": 0.35, "chin/chin-prominent-incr": 0.15, "cheek/*-cheek-bones-incr": 0.45, "cheek/*-cheek-volume-decr": 0.3, "mouth/mouth-scale-horiz-decr": 0.1, "mouth/mouth-lowerlip-volume-incr": 0.15}),
    "young":   dict(sex="m", age=0.45, mus=0.58, wgt=0.38, race=(0.4, 0.6, 0), skin="young_caucasian_male2", brow="008", t={"head/head-fat-decr": 0.3, "head/head-oval": 0.55, "eyes/*-eye-scale-incr": 0.72, "eyes/*-eye-height2-incr": 0.15, "nose/nose-scale-horiz-decr": 0.45, "nose/nose-volume-decr": 0.3, "nose/nose-point-up": 0.25, "nose/nose-scale-vert-decr": 0.2, "neck/neck-scale-horiz-decr": 0.3, "chin/chin-width-decr": 0.45, "chin/chin-triangle": 0.2, "cheek/*-cheek-bones-incr": 0.2, "mouth/mouth-angles-up": 0.2}),
    "worn":    dict(sex="m", age=0.66, mus=0.8, wgt=0.46, race=(0.3, 0.7, 0), skin="middleage_caucasian_male", brow="009", t={"head/head-fat-decr": 0.65, "head/head-square": 0.4, "eyes/*-eye-scale-incr": 0.22, "eyes/*-eye-bag-incr": 0.3, "nose/nose-scale-horiz-decr": 0.3, "nose/nose-volume-decr": 0.3, "nose/nose-hump-incr": 0.45, "neck/neck-scale-horiz-decr": 0.3, "chin/chin-bones-incr": 0.6, "chin/chin-prominent-incr": 0.35, "chin/chin-cleft-incr": 0.3, "cheek/*-cheek-inner-decr": 0.55, "cheek/*-cheek-bones-incr": 0.45, "cheek/*-cheek-volume-decr": 0.35, "eyebrows/eyebrows-trans-down": 0.2}),
    "stern":   dict(sex="m", age=0.54, mus=0.78, wgt=0.44, race=(0.1, 0.2, 0.7), skin="young_african_male", brow="002", t={"head/head-fat-decr": 0.55, "head/head-rectangular": 0.3, "eyes/*-eye-scale-incr": 0.35, "eyes/*-eye-corner2-up": 0.2, "nose/nose-scale-horiz-decr": 0.4, "nose/nose-volume-decr": 0.3, "neck/neck-scale-horiz-decr": 0.3, "chin/chin-bones-incr": 0.5, "chin/chin-width-decr": 0.1, "chin/chin-prominent-incr": 0.2, "cheek/*-cheek-bones-incr": 0.5, "cheek/*-cheek-volume-decr": 0.3, "eyebrows/eyebrows-angle-down": 0.3}),
    "sharp":   dict(sex="f", age=0.49, mus=0.56, wgt=0.38, race=(0.6, 0.4, 0), skin="young_asian_female", brow="002", t={"head/head-fat-decr": 0.3, "head/head-diamond": 0.4, "eyes/*-eye-scale-incr": 0.48, "eyes/*-eye-corner2-up": 0.55, "eyes/*-eye-height2-decr": 0.1, "nose/nose-scale-horiz-decr": 0.55, "nose/nose-volume-decr": 0.4, "neck/neck-scale-horiz-decr": 0.45, "neck/neck-scale-depth-decr": 0.25, "chin/chin-triangle": 0.4, "chin/chin-width-decr": 0.25, "cheek/*-cheek-bones-incr": 0.45, "cheek/*-cheek-volume-decr": 0.25, "eyebrows/eyebrows-angle-down": 0.25, "mouth/mouth-upperlip-volume-incr": 0.2, "mouth/mouth-lowerlip-volume-incr": 0.25}),
    "gentle":  dict(sex="f", age=0.48, mus=0.5, wgt=0.42, race=(0.35, 0.65, 0), skin="young_caucasian_female", brow="001", t={"head/head-fat-decr": 0.3, "head/head-oval": 0.65, "eyes/*-eye-scale-incr": 0.57, "eyes/*-eye-height2-incr": 0.2, "nose/nose-scale-horiz-decr": 0.55, "nose/nose-volume-decr": 0.4, "nose/nose-point-up": 0.25, "neck/neck-scale-horiz-decr": 0.45, "neck/neck-scale-depth-decr": 0.25, "chin/chin-width-decr": 0.25, "chin/chin-triangle": 0.15, "cheek/*-cheek-volume-incr": 0.15, "cheek/*-cheek-bones-incr": 0.2, "mouth/mouth-angles-up": 0.25, "mouth/mouth-lowerlip-volume-incr": 0.4, "mouth/mouth-upperlip-volume-incr": 0.2}),
    "bold":    dict(sex="f", age=0.5, mus=0.6, wgt=0.4, race=(0.1, 0.25, 0.65), skin="young_african_female", brow="002", t={"head/head-fat-decr": 0.3, "head/head-diamond": 0.35, "eyes/*-eye-scale-incr": 0.48, "eyes/*-eye-corner2-up": 0.4, "nose/nose-scale-horiz-decr": 0.55, "nose/nose-volume-decr": 0.4, "neck/neck-scale-horiz-decr": 0.45, "neck/neck-scale-depth-decr": 0.25, "chin/chin-width-decr": 0.2, "chin/chin-triangle": 0.2, "cheek/*-cheek-bones-incr": 0.55, "cheek/*-cheek-volume-decr": 0.15, "mouth/mouth-lowerlip-volume-incr": 0.25}),
    "refined": dict(sex="m", age=0.48, mus=0.56, wgt=0.36, race=(0.65, 0.35, 0), skin="young_asian_male", brow="003", t={"head/head-fat-decr": 0.45, "head/head-oval": 0.55, "head/head-scale-vert-incr": 0.2, "eyes/*-eye-scale-incr": 0.4, "eyes/*-eye-corner2-up": 0.5, "eyes/*-eye-bag-incr": 0.15, "nose/nose-scale-horiz-decr": 0.6, "nose/nose-volume-decr": 0.3, "nose/nose-greek-incr": 0.2, "neck/neck-scale-horiz-decr": 0.3, "chin/chin-triangle": 0.45, "chin/chin-width-decr": 0.45, "cheek/*-cheek-bones-incr": 0.6, "cheek/*-cheek-volume-decr": 0.4, "mouth/mouth-scale-horiz-decr": 0.15}),
    "fierce":  dict(sex="m", age=0.5, mus=0.84, wgt=0.42, race=(0.3, 0.7, 0), skin="young_caucasian_male", brow="002", t={"head/head-fat-decr": 0.55, "head/head-triangular": 0.15, "eyes/*-eye-scale-incr": 0.35, "eyes/*-eye-corner2-up": 0.55, "nose/nose-scale-horiz-decr": 0.45, "nose/nose-volume-decr": 0.3, "neck/neck-scale-horiz-decr": 0.3, "chin/chin-bones-incr": 0.6, "chin/chin-prominent-incr": 0.3, "chin/chin-cleft-incr": 0.4, "cheek/*-cheek-bones-incr": 0.55, "cheek/*-cheek-volume-decr": 0.3, "eyebrows/eyebrows-angle-down": 0.15, "eyebrows/eyebrows-trans-down": 0.15, "mouth/mouth-angles-down": 0.2}),
    "elder":   dict(sex="m", age=0.86, mus=0.52, wgt=0.36, race=(0.8, 0.2, 0), skin="old_asian_male", brow="009", t={"head/head-fat-decr": 0.65, "head/head-oval": 0.4, "eyes/*-eye-scale-incr": 0.15, "eyes/*-eye-eyefold-down": 0.3, "eyes/*-eye-bag-incr": 0.35, "nose/nose-scale-horiz-decr": 0.35, "nose/nose-volume-decr": 0.3, "nose/nose-hump-incr": 0.35, "neck/neck-scale-horiz-decr": 0.3, "cheek/*-cheek-bones-incr": 0.65, "cheek/*-cheek-inner-decr": 0.6, "cheek/*-cheek-volume-decr": 0.4, "chin/chin-width-decr": 0.2, "chin/chin-bones-incr": 0.25, "mouth/mouth-laugh-lines-in": 0.45, "ears/*-ear-scale-incr": 0.3}),
    "steady":  dict(sex="m", age=0.58, mus=0.86, wgt=0.5, race=(0.12, 0.23, 0.65), skin="middleage_african_male", brow="004", t={"head/head-fat-decr": 0.45, "head/head-square": 0.4, "eyes/*-eye-scale-incr": 0.35, "nose/nose-scale-horiz-decr": 0.35, "nose/nose-volume-decr": 0.3, "chin/chin-bones-incr": 0.55, "chin/chin-width-incr": 0.1, "chin/chin-prominent-incr": 0.2, "cheek/*-cheek-bones-incr": 0.35, "mouth/mouth-angles-up": 0.25}),
    "fair":    dict(sex="f", age=0.49, mus=0.52, wgt=0.38, race=(0.2, 0.8, 0), skin="young_caucasian_female2", brow="001", t={"head/head-fat-decr": 0.3, "head/head-oval": 0.55, "eyes/*-eye-scale-incr": 0.53, "eyes/*-eye-corner2-up": 0.3, "nose/nose-scale-horiz-decr": 0.55, "nose/nose-volume-decr": 0.4, "nose/nose-point-up": 0.35, "neck/neck-scale-horiz-decr": 0.45, "neck/neck-scale-depth-decr": 0.25, "chin/chin-triangle": 0.4, "chin/chin-width-decr": 0.3, "cheek/*-cheek-bones-incr": 0.45, "cheek/*-cheek-volume-decr": 0.15, "mouth/mouth-upperlip-volume-incr": 0.35, "mouth/mouth-lowerlip-volume-incr": 0.4}),
    "soft":    dict(sex="f", age=0.47, mus=0.46, wgt=0.46, race=(0.75, 0.25, 0), skin="young_asian_female", brow="008", t={"head/head-fat-decr": 0.05, "head/head-round": 0.35, "eyes/*-eye-scale-incr": 0.64, "eyes/*-eye-height2-incr": 0.25, "nose/nose-scale-horiz-decr": 0.55, "nose/nose-volume-decr": 0.4, "nose/nose-scale-vert-decr": 0.25, "nose/nose-point-up": 0.2, "neck/neck-scale-horiz-decr": 0.45, "neck/neck-scale-depth-decr": 0.25, "cheek/*-cheek-volume-incr": 0.25, "chin/chin-width-decr": 0.35, "chin/chin-triangle": 0.15, "mouth/mouth-angles-up": 0.35, "mouth/mouth-scale-horiz-decr": 0.15, "mouth/mouth-lowerlip-volume-incr": 0.35}),
    "wise":    dict(sex="f", age=0.68, mus=0.5, wgt=0.42, race=(0.65, 0.35, 0), skin="middleage_asian_female", brow="005", t={"head/head-fat-decr": 0.3, "head/head-oval": 0.5, "eyes/*-eye-scale-incr": 0.45, "eyes/*-eye-eyefold-down": 0.15, "eyes/*-eye-corner2-up": 0.25, "nose/nose-scale-horiz-decr": 0.55, "nose/nose-volume-decr": 0.4, "neck/neck-scale-horiz-decr": 0.45, "neck/neck-scale-depth-decr": 0.25, "cheek/*-cheek-bones-incr": 0.6, "cheek/*-cheek-inner-decr": 0.25, "cheek/*-cheek-volume-decr": 0.2, "chin/chin-width-decr": 0.3, "mouth/mouth-angles-up": 0.2, "mouth/mouth-lowerlip-volume-incr": 0.2}),
    "fiery":   dict(sex="f", age=0.5, mus=0.66, wgt=0.4, race=(0.25, 0.4, 0.35), skin="middleage_african_female", brow="003", t={"head/head-fat-decr": 0.3, "head/head-diamond": 0.45, "eyes/*-eye-scale-incr": 0.49, "eyes/*-eye-corner2-up": 0.6, "nose/nose-scale-horiz-decr": 0.55, "nose/nose-volume-decr": 0.4, "neck/neck-scale-horiz-decr": 0.45, "neck/neck-scale-depth-decr": 0.25, "chin/chin-triangle": 0.35, "chin/chin-width-decr": 0.2, "cheek/*-cheek-bones-incr": 0.65, "cheek/*-cheek-volume-decr": 0.25, "eyebrows/eyebrows-angle-down": 0.45, "mouth/mouth-upperlip-volume-incr": 0.35, "mouth/mouth-lowerlip-volume-incr": 0.4}),
}
# Nobody comes here by accident: brows low, eyes narrow and slanted, a firm jaw, the corner of a smile. 1 = all of it.
WILL = {"calm": 1.0, "young": .9, "worn": .9, "stern": 1.0, "sharp": 1.0, "gentle": .45, "bold": .95, "refined": 1.0, "fierce": 1.0, "elder": .55, "steady": .9, "fair": .75, "soft": .45, "wise": .7, "fiery": 1.05}


# A mouth that closes softly: wider, set back into the face, a clear bow; a narrow nose tip. How much of each for men and women.
GRACE = {"mouth/mouth-scale-horiz-incr": (.85, .72), "mouth/mouth-scale-depth-decr": (.70, .50), "mouth/mouth-trans-backward": (.45, .15), "mouth/mouth-scale-vert-decr": (.30, .20), "mouth/mouth-cupidsbow-incr": (.22, .55), "mouth/mouth-cupidsbow-width-decr": (0, .25), "mouth/mouth-philtrum-volume-incr": (.20, .25),
         "mouth/mouth-upperlip-height-incr": (0, .22), "mouth/mouth-lowerlip-volume-decr": (.55, .70), "mouth/mouth-lowerlip-height-decr": (.15, .20), "mouth/mouth-upperlip-volume-decr": (.20, .15), "mouth/mouth-upperlip-ext-down": (.10, .10), "mouth/mouth-dimples-out": (.10, .10),
         "nose/nose-flaring-decr": (.25, .35), "nose/nose-point-width-decr": (.20, .35), "nose/nose-nostrils-width-decr": (.15, .25), "chin/chin-height-decr": (.40, .15), "chin/chin-width-decr": (.15, .10), "chin/chin-triangle": (0, .22), "nose/nose-scale-vert-decr": (0, .18), "nose/nose-hump-decr": (0, .35), "nose/nose-curve-concave": (0, .22), "nose/nose-width2-incr": (.10, .20), "head/head-fat-incr": (0, .14), "nose/nose-scale-horiz-incr": (0, .16), "eyes/*-eye-bag-decr": (.25, .35), "cheek/*-cheek-inner-incr": (.25, .30), "cheek/*-cheek-volume-incr": (.05, .10)}


def full(name, t):
    """Young faces are full: the hollows belong to the old and the weathered."""
    if name in ("worn", "elder"):
        return {k: v * (.75 if "fat-decr" in k or "volume-decr" in k or "inner-decr" in k else 1) for k, v in t.items()}
    m = FACES[name]["sex"] == "m"; cut = {"head/head-fat-decr": .30 if m else .15, "cheek/*-cheek-volume-decr": .15, "cheek/*-cheek-inner-decr": 0, "cheek/*-cheek-bones-incr": .62, "chin/chin-bones-incr": .75}
    t = {k: v * cut.get(k, 1) for k, v in t.items()}
    for k, v in {"cheek/*-cheek-volume-incr": .10 if m else .22, "cheek/*-cheek-inner-incr": .12 if m else .22, "eyes/*-eye-scale-incr": .10 if m else .16}.items():
        t[k] = t.get(k, 0) + v
    return {k: v for k, v in t.items() if v}


def will(p, k):
    m = p["sex"] == "m"; race = "asian" if p["race"][0] >= max(p["race"]) else "caucasian" if p["race"][1] >= max(p["race"]) else "african"; U = "expression/units/%s/" % race
    t = {"eyebrows/eyebrows-trans-down": .34 if m else .16, "eyebrows/eyebrows-angle-down": .14 if m else .10, "eyes/*-eye-corner2-up": .40 if m else .45, "eyes/*-eye-corner1-down": .32, "eyes/*-eye-height2-incr": .10 if m else .30, "eyes/*-eye-height1-decr": .12 if m else 0, "eyes/*-eye-scale-incr": .32 if m else .40,
         U + "eye-left-closure": .04 if m else .09, U + "eye-right-closure": .04 if m else .09, U + "eyebrows-left-down": .08 if m else .03, U + "eyebrows-right-down": .08 if m else .03, U + "mouth-corner-puller": .15, "mouth/mouth-angles-up": .22, U + "mouth-compression": .22 if m else .14,
         "chin/chin-triangle": .38 if m else .24, "chin/chin-width-decr": .24 if m else .10, "chin/chin-bones-decr": .25 if m else 0, "head/head-invertedtriangular": .25 if m else .15, "chin/chin-prominent-incr": .22 if m else .08, "cheek/*-cheek-bones-incr": .12, "nose/nose-scale-horiz-decr": .10}
    return {a: v * k for a, v in t.items() if v}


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
    p = {**BODIES, **FACES}[name]
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    tot = sum(p["race"])
    b = H.create_human(macro_detail_dict=dict(gender=1 if p["sex"] == "m" else 0, age=p["age"], muscle=p["mus"], weight=p["wgt"], proportions=.8, height=.5, cupsize=.35, firmness=.7,
                                              race=dict(zip(("asian", "caucasian", "african"), [x / tot for x in p["race"]]))))
    targets(b, full(name, p["t"]) if name in FACES else p["t"])
    T.bake_targets(b)
    if name in FACES:
        soft = .5 if name in ("elder", "worn", "wise") else 1
        targets(b, {a: v[p["sex"] == "f"] * soft for a, v in GRACE.items() if v[p["sex"] == "f"]})
        T.bake_targets(b)
    if name in WILL:
        targets(b, will(p, WILL[name]))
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
    for sh, t in (("blink", {U + "eye-left-closure": 1.14, U + "eye-right-closure": 1.14}), ("shout", {U + "mouth-open": .55, U + "eyebrows-left-down": .8, U + "eyebrows-right-down": .8, U + "nose-compression": .5, U + "mouth-upward-retraction": .3})):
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
    for n in a[1:] or [*BODIES, *FACES]:
        r = person(n)
        np.savez_compressed(os.path.join(a[0], n + ".npz"), **r)
        P = r["pos"][r["body"]]
        print("PERSON", n, len(r["faces"]), "faces; box", P.min(0).round(3), P.max(0).round(3), "kinds", [k for k in r if k.endswith("_pos")], "blink", np.abs(r["blink"]).max().round(4), np.abs(r["lash_blink"]).max().round(4), "shout", np.abs(r["shout"]).max().round(4), flush=True)
