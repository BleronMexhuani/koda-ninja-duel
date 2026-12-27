"""Fight animations for the shared skeleton, posed in code and solved with IK.

A pose is a dict. Hands are targets relative to the middle of the shoulders,
in the chest's own frame; feet are on the ground (or relative to the pelvis when
'air' is set). All positions are (side, forward, up) with side + = the
character's left. Angles are degrees; positive pitch leans forward.

Run: blender -b -P art/animations.py -- <out.glb>
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Matrix, Quaternion, Vector
from rig import *

SHMID = V(0, -.005, 1.375)
BASE = dict(
    hip=(0, 0, -.03), hipr=(0, 0, 0),           # pelvis offset; (pitch, yaw, roll)
    spin=0, spinr=0,                            # somersault and cartwheel about the pelvis
    sp=(0, 0, 0), hd=(0, 0, 0),                 # spine and head (pitch, yaw, roll)
    LH=(.30, .10, -.46), RH=(-.30, .10, -.46),
    LE=(.5, -.6, -.6), RE=(-.5, -.6, -.6),      # elbow directions
    LF=(.11, .02, 0), RF=(-.11, -.02, 0),       # ankle targets, height above standing
    LFy=8, RFy=-8, LFp=0, RFp=0,                # foot yaw, pitch (heel up +)
    LK=(.12, 1, 0), RK=(-.12, 1, 0),            # knee directions
    LC=35, RC=35,                               # finger curl
    air=0, st=0, stw=0,                         # staff pitch and twist
    W=0,                                        # 1 = right hand aims in the world's forward, not the chest's
    sr=0, sw=0,                                 # weapon: roll about its own length; 1 = its angles are the world's, not the chest's
    G=(0, -.14),                                # how firmly the left hand holds the weapon too, and how far along it
)


def P(base=None, **k):
    d = dict(base or BASE)
    d.update(k)
    return d


# Fighting stance: low and wide, the front hand open and low, the fist waiting at the hip, eyes up. Nobody here is afraid.
FIGHT = P(hip=(0, -.03, -.165), hipr=(6, -44, 0), sp=(9, 18, 0), hd=(-13, 25, 0),
          LH=(.24, .38, -.22), RH=(-.35, .02, -.33), LE=(.9, .0, -.5), RE=(-.8, -.65, -.05),
          LF=(.12, .33, 0), RF=(-.17, -.31, 0), LFy=2, RFy=-54, LC=38, RC=98, LK=(.14, 1, 0), RK=(-.62, 1, 0), st=34, stw=14)
MONK = P(hip=(0, 0, -.05), hipr=(0, -24, 0), sp=(2, 10, 0), hd=(0, 14, 0),
         LH=(.06, .27, -.20), RH=(-.32, .16, -.30), LE=(.7, -.3, -.6), RE=(-.7, -.5, -.5),
         LF=(.10, .13, 0), RF=(-.13, -.14, 0), LFy=0, RFy=-38, LC=12, RC=95, RK=(-.5, 1, 0), st=62)


def lerp_pose(a, b, t):
    o = {}
    for k in BASE:
        x, y = a.get(k, BASE[k]), b.get(k, BASE[k])
        o[k] = tuple(p + (q - p) * t for p, q in zip(x, y)) if isinstance(BASE[k], tuple) else x + (y - x) * t
    return o


EASE = {
    "s": smooth,
    "in": lambda t: t * t * t,
    "out": lambda t: 1 - (1 - t ** 1.3) ** 3,  # a body has weight: even a quick move needs a moment to get going
    "l": lambda t: t,
    "snap": lambda t: 1 - (1 - min(1, t * 1.12) ** 1.55) ** 3.4,
    "over": lambda t: 1 + 2.7 * (t - 1) ** 3 + 1.7 * (t - 1) ** 2,
    "settle": lambda t: smooth(min(1, t / .78)) + .055 * math.sin(math.pi * max(0, (t - .55) / .45)),  # arrives a little early, sinks past and comes to rest
}
# A body never moves as one piece: the hips start, the back follows, the hands arrive last. Frames ahead (+) or behind (-).
ACT = dict(hip=1.1, hipr=1.1, sp=.35, hd=.6, LH=-1.0, LE=-1.0, LC=-1.0, RH=-.35, RE=-.35)
REACT = dict(hip=1.0, hipr=1.0, sp=.2, hd=-1.2, LH=-1.7, LE=-1.7, LC=-2, RH=-1.3, RE=-1.3, RC=-2)  # taking a hit: head and arms are thrown after the body


def keys(*ks, lag=ACT):
    """ks: (frame, pose[, ease into this pose])"""
    end = ks[-1][0]

    def at(fr):
        if fr <= ks[0][0]:
            return dict(ks[0][1])
        for i, (a, b) in enumerate(zip(ks, ks[1:])):
            if fr <= b[0]:
                t = EASE[b[2] if len(b) > 2 else "settle" if i == len(ks) - 2 else "s"]((fr - a[0]) / (b[0] - a[0]))
                p = lerp_pose(a[1], b[1], t)
                for f in ("LF", "RF"):  # a foot that changes its place on the ground is picked up and set down
                    u, v = a[1].get(f, BASE[f]), b[1].get(f, BASE[f]); far = math.hypot(v[0] - u[0], v[1] - u[1])
                    if far > .045 and max(u[2], v[2]) < .06 and not a[1]["air"] and not b[1]["air"]:
                        p[f] = (p[f][0], p[f][1], p[f][2] + min(.09, .34 * far) * math.sin(math.pi * max(0, min(1, t))))
                return p
        return dict(ks[-1][1])

    def fn(fr):
        w = max(0, min(1, fr / 4, (end - fr) / 4)); p = at(fr); near = {}
        for k, d in lag.items():
            if d not in near:
                near[d] = at(max(0, min(end, fr + d * w)))
            p[k] = near[d][k]
        return p
    return end, fn


def add(p, **k):
    p = dict(p)
    for n, v in k.items():
        p[n] = tuple(a + b for a, b in zip(p[n], v)) if isinstance(v, tuple) else p[n] + v
    return p


def loop(n, fn):
    return n, fn


def sway(base, n, amt=1.0, sp=1):
    def fn(fr):
        a = math.tau * fr / n * sp
        b, c = math.sin(a), math.sin(a - .9)
        return add(base, hip=(.004 * c * amt, 0, -.012 * (1 + b) * amt), sp=(1.6 * c * amt, 0, 0), hd=(-1.4 * c * amt, 0, 0),
                   LH=(0, .006 * c * amt, .012 * c * amt), RH=(0, .006 * c * amt, .014 * c * amt))
    return n, fn


def stance(base, n=120, amt=1.0):
    """Waiting for the next move: weight rolls from foot to foot, the chest breathes, the hands keep circling."""
    def fn(fr):
        a = math.tau * fr / n; S, C = math.sin, math.cos; up = .5 + .5 * S(a + .6)
        p = add(base, hip=(.016 * S(a) * amt, .022 * S(a + .6) * amt, (-.011 * (1 + S(2 * a)) - .007 * (1 + C(4 * a))) * amt), hipr=(0, 3.4 * S(a + .3) * amt, 1.3 * S(a) * amt),
                sp=(2.4 * S(2 * a - .7) * amt, -2.2 * S(a - .2) * amt, -.9 * S(a) * amt), hd=(-1.8 * S(2 * a - 1) * amt, -1.4 * S(a) * amt, 0),
                LH=(.012 * S(a - .8) * amt, .020 * S(2 * a - 1.1) * amt, .022 * C(2 * a - 1.1) * amt), RH=(.010 * S(a - 1.4) * amt, .016 * C(2 * a - .4) * amt, .018 * S(2 * a - .4) * amt),
                RF=(0, 0, .012 * up * amt))
        p["RFp"] += 9 * up * amt
        return p
    return n, fn


def step(n, way):
    """A quick shuffle over about 40 cm while the game moves the fighter: one foot reaches, the other closes up."""
    far = .40 * way

    def fn(fr):
        t = fr / n; here = far * smooth(t)
        def foot(y, a, b):
            k = max(0, min(1, (t - a) / (b - a)))
            return y + far * smooth(k) - here, .075 * math.sin(math.pi * k), 24 * math.sin(math.pi * k)
        first, then = foot(.33 if way > 0 else -.31, .04, .54), foot(-.31 if way > 0 else .33, .44, .96)
        lf, rf = (first, then) if way > 0 else (then, first)
        dip = math.sin(math.pi * t)
        return P(FIGHT, hip=(0, -.02 + .05 * way * dip, -.12 - .035 * dip + .02 * math.sin(math.tau * t)), hipr=(4 + 5 * way * dip, -32 + 6 * dip, 0), sp=(8 + 5 * dip, 14, 0),
                 LH=(.24, .38 - .03 * dip, -.22 - .03 * dip), RH=(-.35, .02 - .02 * dip, -.33 - .03 * dip), LF=(.10, lf[0], lf[1]), RF=(-.16, rf[0], rf[1]), LFp=lf[2], RFp=rf[2])
    return n, fn


def run(n, stride=.46, lift=.24):
    def fn(fr):
        t = fr / n
        def foot(ph):
            q = (t + ph) % 1
            if q < .42:
                k = q / .42
                return lerp(stride * .55, -stride * .85, k), max(0, (k - .6) / .4) * .08, max(0, (k - .5) * 90)
            k = (q - .42) / .58
            return lerp(-stride * .85, stride * .55, smooth(k)), .08 * (1 - k) + lift * math.sin(math.pi * k) * (1.15 - k * .5), 45 * (1 - k) - 14 * math.sin(math.pi * k)
        lf, lu, lp = foot(0)
        rf, ru, rp = foot(.5)
        s = math.sin(math.tau * t + .4)
        # Arms trail behind: the classic low sprint of a ninja carrying speed.
        return P(hip=(0, .02, -.13 + .035 * math.cos(2 * math.tau * t + .6)), hipr=(16, 7 * s, 0), sp=(26, -8 * s, 0), hd=(-34, 0, 0),
                 LF=(.07, lf, lu), RF=(-.07, rf, ru), LFp=lp, RFp=rp, LFy=2, RFy=-2, LK=(.05, 1, 0), RK=(-.05, 1, 0),
                 LH=(.23, -.40 + .03 * s, -.16), RH=(-.23, -.40 - .03 * s, -.16), LE=(.8, .0, .5), RE=(-.8, .0, .5), LC=15, RC=15, st=-20, stw=-170)
    return n, fn


GUARDP = P(FIGHT, hip=(0, -.05, -.19), sp=(16, 10, 0), hd=(2, 14, 0), LH=(-.02, .30, .06), RH=(.03, .24, .00), LE=(.7, .1, -.7), RE=(-.7, .1, -.7), LC=95, RC=95,
           LF=(.12, .25, 0), RF=(-.18, -.28, 0))
SEAL = P(FIGHT, hip=(0, -.02, -.13), hipr=(2, -10, 0), sp=(4, 4, 0), hd=(6, 5, 0), LH=(.028, .27, -.06), RH=(-.028, .27, -.06), LE=(.9, -.1, -.35), RE=(-.9, -.1, -.35), LC=10, RC=10,
         LF=(.14, .14, 0), RF=(-.16, -.14, 0), RFy=-28)
HURT = P(FIGHT, hip=(0, -.14, -.12), hipr=(-10, -20, 0), sp=(-22, 10, 6), hd=(-26, -8, 10), LH=(.40, .22, -.10), RH=(-.38, .12, .02), LE=(.6, -.6, -.3), RE=(-.6, -.7, 0), LC=20, RC=20, st=-20, stw=-50)
AIR = P(air=1, hip=(0, 0, 0), LF=(.10, .10, .22), RF=(-.10, -.12, .10), LFp=40, RFp=40, LH=(.32, .16, -.10), RH=(-.32, .16, -.10), LC=60, RC=60)
TUCK = P(AIR, sp=(38, 0, 0), hd=(24, 0, 0), LF=(.09, .26, .50), RF=(-.09, .26, .48), LH=(.17, .30, -.34), RH=(-.17, .30, -.34))
SIT = P(air=1, hip=(0, 0, -.735), sp=(0, 0, 0), hd=(7, 0, 0), LF=(-.12, .30, .715), RF=(.13, .36, .705), LK=(1, .62, .02), RK=(-1, .62, .02), LFp=62, RFp=62, LFy=62, RFy=-62,
        LH=(.27, .29, -.43), RH=(-.27, .29, -.43), LE=(.9, -.4, -.3), RE=(-.9, -.4, -.3), LC=20, RC=20)
LIE = P(air=1, hip=(0, -.34, -.80), hipr=(-88, 8, 0), sp=(-3, 4, 0), hd=(-6, 38, 6), LF=(.19, -.075, .05), RF=(-.16, -.085, .40), LFp=24, RFp=80, LFy=16, LK=(.6, 1, 0), RK=(-.35, 1, 0),
        LH=(.47, -.05, -.12), RH=(-.05, .19, -.33), LE=(.5, -.5, .2), RE=(-.9, .1, -.2), LC=25, RC=25, st=86, stw=0)
PROUD = P(hip=(0, .01, -.012), hipr=(0, -16, 0), sp=(-7, 8, 0), hd=(2, 8, 0), LH=(.235, -.02, -.40), LE=(.9, -.55, .1), LC=95, RH=(-.27, .05, -.50), RE=(-.6, -.7, -.2), RC=60, LF=(.13, .08, 0), RF=(-.13, -.07, 0), LFy=10, RFy=-34, LK=(.1, 1, 0), RK=(-.3, 1, 0), st=-66, stw=-30)


# How a fighter shows himself while nobody dares to attack
SWAGGER = P(hip=(-.055, 0, -.03), hipr=(-3, -24, -6), sp=(-8, 14, 8), hd=(-5, 12, -6), LH=(.265, -.03, -.375), LE=(.95, -.5, .1), LC=92, RH=(-.31, .03, -.47), RE=(-.75, -.6, -.1), RC=70,
            LF=(.21, .13, 0), RF=(-.085, -.05, 0), LFy=26, RFy=-30, LK=(.35, 1, 0), RK=(-.3, 1, 0), st=-66, stw=-30)
FOLDED = P(hip=(0, .01, -.045), hipr=(-3, -18, 0), sp=(-9, 8, 0), hd=(-7, 10, 4), LH=(-.13, .225, -.275), RH=(.125, .175, -.315), LE=(.9, .30, -.35), RE=(-.9, .30, -.35), LC=42, RC=42,
           LF=(.20, .05, 0), RF=(-.20, -.05, 0), LFy=20, RFy=-34, LK=(.35, 1, 0), RK=(-.45, 1, 0))
DRAWN = P(hip=(0, -.03, -.20), hipr=(8, -50, 0), sp=(14, 12, 0), hd=(-18, 38, 0), LH=(.20, .10, -.43), LE=(.9, -.5, 0), LC=85, RH=(.05, .31, -.36), RE=(-.8, .2, -.6), RC=62,
          LF=(.12, -.30, 0), RF=(-.13, .33, 0), LFy=36, RFy=-8, LK=(.6, 1, 0), RK=(-.12, 1, 0))
BECKON = P(hip=(0, -.05, -.10), hipr=(-2, -58, 0), sp=(-5, 4, 0), hd=(-4, 52, 4), LH=(.50, .28, -.13), LE=(.6, -.3, -.8), LC=5, RH=(-.13, -.20, -.40), RE=(-1, -.5, .1), RC=95,
           LF=(.13, .30, 0), RF=(-.15, -.24, 0), LFy=-4, RFy=-66, LK=(.1, 1, 0), RK=(-.7, 1, 0))
PERCH = P(hip=(0, -.05, -.50), hipr=(14, -24, 0), sp=(20, 10, 0), hd=(-32, 14, 5), LH=(.22, .30, -.30), LE=(.9, -.2, -.2), LC=55, RH=(-.24, .30, -.575), RE=(-.9, -.1, .3), RC=100, W=0,
          LF=(.19, .27, 0), RF=(-.17, -.24, .055), LFy=16, RFy=-26, RFp=52, LK=(.55, 1, .1), RK=(-.5, 1, 0))


def show(base, n=150, amt=1.0, more=None):
    """Standing there on purpose: slow breath from the belly, a little weight shift, a look around."""
    def fn(fr):
        a = math.tau * fr / n; S = math.sin
        p = add(base, hip=(.007 * S(a) * amt, 0, -.005 * (1 + S(2 * a)) * amt), sp=(-1.7 * S(2 * a - .6) * amt, 1.6 * S(a) * amt, .7 * S(a) * amt), hd=(1.0 * S(2 * a - 1) * amt, 3.2 * S(a + 1) * amt, 1.0 * S(a + .4) * amt),
                LH=(0, 0, .005 * S(2 * a - .6) * amt), RH=(0, .003 * S(a) * amt, .006 * S(2 * a - .8) * amt))
        if more:
            more(p, fr / n)
        return p
    return n, fn


def come(p, t):
    """Two short curls of the fingers: come, then."""
    k = max(0, math.sin(math.tau * (t - .22) / .15)) if .22 < t < .52 else 0
    p["LC"] += 78 * k; p["LH"] = (p["LH"][0], p["LH"][1] - .03 * k, p["LH"][2] + .035 * k)


def flip(n, height=.95, turns=-360):
    """Backflip; the game moves the fighter while it plays."""
    a, b = 6, n - 7
    crouch = P(FIGHT, hip=(0, -.05, -.34), hipr=(10, -14, 0), sp=(30, 6, 0), hd=(-24, 8, 0), LH=(.32, -.16, -.34), RH=(-.32, -.18, -.34), LC=40, RC=40, LF=(.11, .04, 0), RF=(-.12, -.06, 0), RFy=-20)
    push = P(FIGHT, air=0, hip=(0, -.10, .05), hipr=(-12, -6, 0), sp=(-14, 0, 0), hd=(-14, 0, 0), LH=(.24, .20, .34), RH=(-.24, .20, .34), LE=(.9, .2, 0), RE=(-.9, .2, 0), LC=30, RC=30, LF=(.11, .04, .07), RF=(-.12, -.06, .06), LFp=42, RFp=42, RFy=-14)
    wide = P(AIR, hip=(0, 0, 0), sp=(-8, 0, 0), hd=(-6, 0, 0), LF=(.11, -.06, .10), RF=(-.11, -.14, .14), LFp=48, RFp=48, LH=(.28, .22, .22), RH=(-.28, .22, .20), LE=(.9, .1, -.2), RE=(-.9, .1, -.2))
    reach = P(AIR, hip=(0, 0, 0), hipr=(14, -10, 0), sp=(16, 4, 0), hd=(-18, 4, 0), LF=(.11, .14, .16), RF=(-.13, .02, .16), LFp=10, RFp=14, LH=(.42, .14, -.12), RH=(-.42, .12, -.14), LE=(.7, -.6, -.2), RE=(-.7, -.6, -.2), LC=25, RC=25)
    land = P(FIGHT, hip=(0, -.02, -.40), hipr=(12, -18, 0), sp=(30, 8, 0), hd=(-28, 8, 0), LH=(.38, .20, -.30), RH=(-.34, .20, -.40), LC=30, RC=20, LF=(.12, .16, 0), RF=(-.16, -.16, 0), RFy=-34)
    up = lambda t: height * 4 * t * (1 - t)

    def fn(fr):
        if fr <= 4:
            return lerp_pose(FIGHT, crouch, smooth(fr / 4))
        if fr <= a + .5:
            return lerp_pose(crouch, push, smooth((fr - 4) / (a - 3.5)) ** 1.2)
        if fr <= b:
            t = (fr - a - .5) / (b - a - .5)
            p = lerp_pose(lerp_pose(push, wide, smooth(min(1, t / .16))), TUCK, smooth(max(0, min(1, (t - .10) / .24)))); p = lerp_pose(p, reach, smooth(max(0, min(1, (t - .60) / .26))))
            p["air"] = min(1, t / .10); p["hip"] = (0, -.10 * (1 - smooth(min(1, t / .3))), .05 + up(t) - .17 * smooth(t)); p["spin"] = turns * smooth(t * .97 + .03 * t * t)
            if t > .86:
                p = lerp_pose(p, dict(land, hip=(0, 0, -.12 + up(t)), spin=p["spin"]), smooth((t - .86) / .14) * .5)
            return p
        k = (fr - b) / (n - b); p = lerp_pose(reach, land, smooth(min(1, k / .34)) if k < .34 else 1); p["air"] = 0
        if k < .34:
            q = k / .34; p["LF"], p["RF"] = land["LF"], land["RF"]; p["hip"] = (0, -.02 * q, -.12 - .28 * EASE["out"](q)); return p
        return lerp_pose(land, FIGHT, smooth((k - .34) / .66))
    return n, fn


def meditate(fr):
    a = math.tau * fr / 90
    return add(SIT, hip=(0, 0, .004 * math.sin(a)), sp=(1.8 * math.sin(a - .6), 0, 0), hd=(-1.2 * math.sin(a - .9), 0, 0), LH=(0, 0, .01 * math.sin(a)), RH=(0, 0, .01 * math.sin(a)))


def dizzy(fr):
    a = math.tau * fr / 60
    return P(FIGHT, hip=(.03 * math.sin(a), -.03, -.17), hipr=(0, -14, 5 * math.sin(a)), sp=(20 + 5 * math.cos(a), 0, 8 * math.sin(a)), hd=(20 + 9 * math.cos(a), 0, 15 * math.sin(a)),
             LH=(.26, .20 + .03 * math.cos(a), -.46), RH=(-.26, .16 - .03 * math.cos(a), -.46), LC=20, RC=20)


def spinkick(n):
    def fn(fr):
        t = fr / n
        p = keys((0, FIGHT), (5, P(FIGHT, hip=(0, .04, -.20), hipr=(4, 40, 0), sp=(12, 30, 0))),
                 (11, P(FIGHT, hip=(0, .10, .02), hipr=(-6, -110, -20), sp=(0, -26, -16), hd=(0, 50, 0), LF=(-.04, .06, 0), LFy=-90, LFp=20, RF=(.02, .92, .98), RFp=-10, RFy=-90, RK=(-1, .3, .3), LH=(.34, .06, -.16), RH=(-.38, -.10, -.22))),
                 (15, P(FIGHT, hip=(0, .10, .0), hipr=(-6, -190, -16), sp=(0, -34, -10), hd=(0, 60, 0), LF=(-.02, .06, 0), LFy=-150, LFp=20, RF=(.62, .60, .92), RFp=-10, RFy=-150, RK=(-.4, 1, .3), LH=(.34, .06, -.16), RH=(-.38, -.10, -.22))),
                 (22, P(FIGHT, hip=(0, .02, -.16), hipr=(4, -392, 0), RF=(-.16, -.24, 0), RFy=-408, LFy=-364)))[1](fr)
        return p
    return n, fn


def turned(p, deg):
    """The same pose after turning round on the spot."""
    a = math.radians(deg); c, q = math.cos(a), math.sin(a); r = lambda v: (v[0] * c + v[1] * q, v[1] * c - v[0] * q, v[2]); p = dict(p)
    p["hipr"] = (p["hipr"][0], p["hipr"][1] + deg, p["hipr"][2]); h = r(p["hip"]); p["hip"] = h
    for f in ("LF", "RF"):
        p[f] = r(p[f]); p[f + "y"] += deg
    if p["W"]:
        p["RH"] = r(p["RH"])
    if p["sw"]:
        p["stw"] += deg
    return p


# ---------- weapons: a stance and one flowing combination for each. Hand and blade are given in the world's frame (W, sw). ----------
KATANA = P(FIGHT, hip=(0, -.03, -.165), hipr=(5, -38, 0), sp=(8, 18, 0), hd=(-10, 18, 0), W=1, sw=1, RH=(-.09, .34, -.30), RE=(-.8, -.3, -.6), LE=(.8, -.3, -.6), RC=95, LC=95, st=36, stw=8, G=(1, -.13))
ODACHI = P(FIGHT, hip=(0, -.03, -.160), hipr=(3, -42, 0), sp=(0, 14, 0), hd=(-5, 28, 4), W=1, sw=1, RH=(-.23, .10, -.17), RE=(-1, -.2, -.1), LE=(.5, .2, -.9), RC=95, LC=95, st=44, stw=-164, G=(1, -.21))
DAGGERS = P(FIGHT, hip=(0, .0, -.165), hipr=(8, -30, 0), sp=(20, 12, 0), hd=(-22, 20, 0), RH=(-.17, .33, -.12), LH=(.14, .36, -.02), LE=(.9, -.1, -.3), RE=(-.9, -.2, -.4), RC=95, LC=95, st=44, stw=34)
FAN = P(FIGHT, hip=(-.02, .0, -.075), hipr=(-2, -28, -3), sp=(-5, 12, 4), hd=(-4, 16, -4), RH=(-.12, .33, -.03), RE=(-.9, -.2, -.5), LH=(.12, -.19, -.38), LE=(.9, -.5, 0), LF=(.09, .18, 0), RF=(-.12, -.16, 0), RC=95, LC=30, st=64, stw=16)
SCYTHE = P(FIGHT, hip=(0, -.03, -.165), hipr=(5, -44, 0), sp=(7, 14, 0), hd=(-10, 30, 0), W=1, sw=1, RH=(-.24, .12, -.27), RE=(-1, -.3, -.3), LH=(.16, .34, -.10), RC=95, st=40, stw=-168)
WGUARD = P(GUARDP, W=1, sw=1, RH=(-.20, .34, -.04), RE=(-.9, 0, -.5), LH=(.08, .32, .06), LE=(.9, .1, -.4), st=26, stw=66, LC=20, RC=95)

KATANA_X = keys((0, KATANA),
    (6, P(KATANA, hip=(0, -.08, -.21), hipr=(6, -78, 0), sp=(14, -16, 0), hd=(0, 92, 0), RH=(-.33, -.12, -.36), st=-12, stw=-165), "out"),
    (10, P(KATANA, hip=(0, .12, -.21), hipr=(4, 18, 0), sp=(6, 30, 0), hd=(-4, -42, 0), RH=(.14, .50, .04), st=26, stw=62, LF=(.10, .34, 0), RF=(-.15, -.26, .02), RFp=25), "snap"),
    (15, P(KATANA, hip=(0, .12, -.17), hipr=(2, 26, 0), sp=(0, 34, 0), hd=(-2, -52, 0), RH=(.22, .30, .20), st=68, stw=104, LF=(.10, .34, 0), RF=(-.15, -.20, .02), RFp=25)),
    (20, P(KATANA, hip=(0, .12, -.07), hipr=(-2, -4, 0), sp=(-10, 0, 0), hd=(6, 4, 0), RH=(-.04, .10, .42), RE=(-.9, .1, -.3), LE=(.9, .1, -.3), st=126, stw=0, LF=(.12, .24, 0), RF=(-.11, .20, .05), RFy=-20)),
    (24, P(KATANA, hip=(0, .22, -.31), hipr=(10, 8, 0), sp=(24, 4, 0), hd=(-28, -8, 0), RH=(-.02, .54, -.32), st=-14, stw=0, LF=(.14, -.16, .03), LFp=35, LFy=14, RF=(-.12, .46, 0), RFy=-4), "snap"),
    (32, P(KATANA, hip=(0, .22, -.30), hipr=(10, 8, 0), sp=(23, 4, 0), hd=(-28, -8, 0), RH=(-.02, .53, -.33), st=-18, stw=0, LF=(.14, -.16, .03), LFp=35, LFy=14, RF=(-.12, .46, 0), RFy=-4), "l"), (43, KATANA))
ODACHI_X = keys((0, ODACHI),
    (9, P(ODACHI, hip=(0, -.10, -.25), hipr=(6, -84, 0), sp=(14, -26, 0), hd=(0, 104, 0), RH=(-.36, -.08, -.12), st=6, stw=-168), "out"),
    (15, P(ODACHI, hip=(0, .14, -.27), hipr=(6, 30, 0), sp=(12, 34, 0), hd=(-8, -56, 0), RH=(.12, .52, -.14), st=-4, stw=70, LF=(.12, .36, 0), RF=(-.17, -.30, .02), RFp=30), "snap"),
    (20, P(ODACHI, hip=(0, .12, -.25), hipr=(4, 40, 0), sp=(10, 42, 0), hd=(-6, -72, 0), RH=(.28, .30, -.04), st=12, stw=126, LF=(.12, .36, 0), RF=(-.17, -.30, .02), RFp=30)),
    (28, P(AIR, hip=(0, .06, .36), sp=(-18, 0, 0), hd=(12, 0, 0), W=1, sw=1, RH=(-.04, .05, .47), RE=(-.9, .2, 0), LE=(.9, .2, 0), LC=95, RC=95, LF=(.12, -.10, .34), RF=(-.12, -.18, .26), st=138, stw=0, G=(1, -.21)), "out"),
    (33, P(ODACHI, hip=(0, .10, -.48), hipr=(20, 0, 0), sp=(32, 0, 0), hd=(-40, 0, 0), RH=(-.02, .50, -.46), st=-16, stw=0, LF=(.20, .26, 0), RF=(-.20, -.22, .04), RFp=45, RFy=-20, LK=(.6, 1, 0), RK=(-.5, 1, 0)), "in"),
    (44, P(ODACHI, hip=(0, .10, -.47), hipr=(20, 0, 0), sp=(31, 0, 0), hd=(-40, 0, 0), RH=(-.02, .50, -.45), st=-15, stw=0, LF=(.20, .26, 0), RF=(-.20, -.22, .04), RFp=45, RFy=-20, LK=(.6, 1, 0), RK=(-.5, 1, 0)), "l"), (57, ODACHI))
DAGGERS_X = keys((0, DAGGERS),
    (3, P(DAGGERS, hipr=(8, -62, 0), sp=(18, -20, 0), hd=(-18, 80, 0), RH=(-.36, .02, .08), st=20, stw=-70), "out"),
    (6, P(DAGGERS, hip=(0, .13, -.22), hipr=(10, 14, 0), sp=(20, 26, 0), hd=(-22, -38, 0), W=1, sw=1, RH=(.15, .54, -.04), st=0, stw=62, LH=(.24, .02, -.14), LF=(.10, .34, 0), RFp=25, RF=(-.15, -.24, .02)), "snap"),
    (10, P(DAGGERS, hip=(0, .15, -.24), hipr=(10, -44, 0), sp=(22, -30, 0), hd=(-22, 72, 0), LH=(-.10, .55, .06), RH=(-.22, -.02, -.20), st=20, stw=-60, LF=(.10, .34, 0), RFp=20, RF=(-.15, -.24, .02)), "snap"),
    (13, P(DAGGERS, hip=(0, .17, -.20), hipr=(6, 14, 0), sp=(14, 20, 0), hd=(-16, -32, 0), W=1, sw=1, RH=(-.24, .54, .12), st=10, stw=-46, LH=(.30, .02, -.20), LF=(.10, .34, 0), RFp=30, RF=(-.14, -.10, .03)), "snap"),
    (18, P(DAGGERS, hip=(0, .16, -.05), hipr=(-2, -8, 0), sp=(-12, 0, 0), hd=(8, 6, 0), RH=(-.42, .10, .32), LH=(.42, .10, .32), LE=(.9, -.2, .2), RE=(-.9, -.2, .2), st=60, stw=-36, LF=(.12, .24, 0), RF=(-.12, .16, .05)), "out"),
    (22, P(DAGGERS, hip=(0, .26, -.33), hipr=(14, -4, 0), sp=(28, 0, 0), hd=(-32, 0, 0), RH=(.15, .48, -.24), LH=(-.13, .47, -.20), LE=(.9, 0, -.4), RE=(-.9, 0, -.4), st=-6, stw=46, LF=(.15, -.16, .03), LFp=35, LFy=14, RF=(-.13, .44, 0), RFy=-4), "snap"),
    (29, P(DAGGERS, hip=(0, .26, -.32), hipr=(14, -4, 0), sp=(27, 0, 0), hd=(-32, 0, 0), RH=(.17, .46, -.26), LH=(-.15, .45, -.22), LE=(.9, 0, -.4), RE=(-.9, 0, -.4), st=-8, stw=50, LF=(.15, -.16, .03), LFp=35, LFy=14, RF=(-.13, .44, 0), RFy=-4), "l"), (39, DAGGERS))
FAN_T = P(FAN, hip=(0, .06, -.05), hipr=(0, 0, 0), sp=(-4, 22, 0), hd=(0, 24, 0), W=1, sw=1, RH=(-.30, .36, .02), st=24, stw=-50, LH=(.42, .0, -.06), LE=(.6, -.6, -.3), LF=(.08, .06, 0), RF=(-.08, .0, .05), LFp=22, RFp=30)
FAN_X = keys((0, FAN),
    (6, P(FAN, hip=(0, -.05, -.14), hipr=(4, -70, 0), sp=(8, -24, 0), hd=(0, 90, 0), W=1, sw=1, RH=(-.38, .02, -.16), st=6, stw=-130), "out"),
    (11, P(FAN, hip=(0, .12, -.15), hipr=(2, 18, 0), sp=(4, 30, 0), hd=(-4, -42, 0), W=1, sw=1, RH=(.18, .50, .06), st=22, stw=66, LH=(.42, -.04, -.10), LE=(.6, -.6, -.3), LF=(.10, .32, 0), RF=(-.13, -.20, .02), RFp=30), "snap"),
    (17, turned(FAN_T, 140), "l"), (22, turned(FAN_T, 262), "l"),
    (27, turned(P(FAN, hip=(0, .10, -.02), hipr=(-4, -10, 0), sp=(-12, 0, 0), hd=(8, 8, 0), W=1, sw=1, RH=(-.10, .12, .45), RE=(-.9, .1, -.1), st=122, stw=0, LH=(.36, .10, -.16), LE=(.6, -.6, -.3), RF=(-.10, .12, .05)), 360)),
    (31, turned(P(FAN, hip=(0, .20, -.28), hipr=(10, 6, 0), sp=(22, 6, 0), hd=(-26, -8, 0), W=1, sw=1, RH=(-.02, .56, -.24), st=-12, stw=0, LH=(.38, -.14, .02), LE=(.6, -.6, -.3), LF=(.14, -.16, .03), LFp=35, LFy=14, RF=(-.12, .42, 0), RFy=-4), 360), "snap"),
    (40, turned(P(FAN, hip=(0, .20, -.27), hipr=(10, 6, 0), sp=(21, 6, 0), hd=(-26, -8, 0), W=1, sw=1, RH=(.0, .55, -.26), st=-16, stw=6, LH=(.38, -.14, .03), LE=(.6, -.6, -.3), LF=(.14, -.16, .03), LFp=35, LFy=14, RF=(-.12, .42, 0), RFy=-4), 360), "l"), (51, turned(FAN, 360)))
SCYTHE_T = P(SCYTHE, hip=(0, .04, -.22), hipr=(6, 0, 0), sp=(10, 26, 0), hd=(-6, 20, 0), RH=(-.16, .48, -.28), st=0, stw=20, sr=-90, LH=(.36, .06, -.16), LF=(.12, .10, 0), RF=(-.12, -.04, .04), LFp=18, RFp=26)
SCYTHE_X = keys((0, SCYTHE),
    (9, P(SCYTHE, hip=(0, -.10, -.28), hipr=(8, -88, 0), sp=(16, -22, 0), hd=(0, 106, 0), RH=(-.36, -.06, -.28), st=2, stw=-160, sr=-90, LH=(.10, .34, -.24)), "out"),
    (15, P(SCYTHE, hip=(0, .14, -.31), hipr=(8, 30, 0), sp=(14, 32, 0), hd=(-8, -54, 0), RH=(.08, .50, -.34), st=-2, stw=66, sr=-90, LH=(.36, .04, -.14), LF=(.12, .36, 0), RF=(-.17, -.30, .02), RFp=30), "snap"),
    (21, turned(SCYTHE_T, 140), "l"), (26, turned(SCYTHE_T, 262), "l"),
    (32, turned(P(SCYTHE, hip=(0, .08, -.04), hipr=(-2, -6, 0), sp=(-12, 0, 0), hd=(8, 6, 0), RH=(-.08, .10, .42), RE=(-.9, .1, -.1), LE=(.9, .1, -.3), st=116, stw=0, sr=0, G=(1, -.30)), 360)),
    (37, turned(P(SCYTHE, hip=(0, .16, -.38), hipr=(14, 4, 0), sp=(28, 2, 0), hd=(-32, -4, 0), RH=(-.05, .42, -.34), LE=(.9, -.1, -.4), st=6, stw=0, sr=0, G=(1, -.30), LF=(.18, .30, 0), RF=(-.18, -.24, .03), RFp=40), 360), "in"),
    (41, turned(P(SCYTHE, hip=(0, .02, -.34), hipr=(10, -24, 0), sp=(20, -10, 0), hd=(-20, 30, 0), RH=(-.18, .16, -.34), LE=(.9, -.1, -.4), st=4, stw=-4, sr=0, G=(1, -.30), LF=(.18, .30, 0), RF=(-.18, -.24, .0)), 360), "out"),
    (48, turned(P(SCYTHE, hip=(0, .02, -.33), hipr=(10, -24, 0), sp=(19, -10, 0), hd=(-20, 30, 0), RH=(-.18, .17, -.34), LE=(.9, -.1, -.4), st=5, stw=-4, sr=0, G=(1, -.30), LF=(.18, .30, 0), RF=(-.18, -.24, .0)), 360), "l"), (59, turned(SCYTHE, 360)))
STAFF_X = keys((0, MONK),
    (6, P(MONK, hip=(0, -.04, -.10), hipr=(0, -40, 0), sp=(2, 6, 0), hd=(0, 34, 0), W=1, sw=1, RH=(-.34, .30, .0), RE=(-.9, -.3, -.3), st=-120, stw=0), "l"),
    (12, P(MONK, hip=(0, .0, -.06), hipr=(-2, -30, 0), sp=(-8, 0, 0), hd=(4, 30, 0), W=1, sw=1, RH=(-.14, .10, .42), RE=(-.9, -.3, .3), LC=95, st=-234, stw=0, G=(1, -.32)), "l"),
    (16, P(MONK, hip=(0, .14, -.25), hipr=(14, 14, 0), sp=(26, 18, 0), hd=(-24, -20, 0), W=1, sw=1, RH=(-.02, .48, -.18), LC=95, LF=(.13, .32, 0), RF=(-.16, -.26, .02), RFp=25, st=-372, stw=0, G=(1, -.32)), "snap"),
    (22, P(MONK, hip=(0, -.06, -.22), hipr=(6, -62, 0), sp=(10, -14, 0), hd=(-6, 74, 0), W=1, sw=1, RH=(-.24, .02, -.20), LC=95, LF=(.13, .32, 0), RF=(-.16, -.26, 0), st=-358, stw=4, G=(1, .30))),
    (26, P(MONK, hip=(0, .18, -.24), hipr=(8, 10, 0), sp=(14, 20, 0), hd=(-14, -24, 0), W=1, sw=1, RH=(-.03, .62, -.08), LC=95, LF=(.13, .44, 0), RF=(-.16, -.26, .02), RFp=30, st=-358, stw=0, G=(1, -.32)), "snap"),
    (34, P(MONK, hip=(0, .18, -.23), hipr=(8, 10, 0), sp=(14, 20, 0), hd=(-14, -24, 0), W=1, sw=1, RH=(-.03, .61, -.08), LC=95, LF=(.13, .44, 0), RF=(-.16, -.26, .02), RFp=30, st=-358, stw=0, G=(1, -.32)), "l"), (46, P(MONK, st=62 - 360)))

BOWMAN = P(FIGHT, hip=(0, .0, -.075), hipr=(0, -60, 0), sp=(-3, -14, 0), hd=(0, 68, 0), LH=(.62, .20, .07), LE=(.2, -.3, -1), LC=88, RH=(.30, .20, .05), RE=(-.9, -.2, .1), RC=70,
           LF=(.10, .27, 0), RF=(-.13, -.25, 0), LFy=-14, RFy=-80, RK=(-.7, 1, 0))
DRUMS = P(FIGHT, hip=(0, .0, -.13), hipr=(0, 0, 0), sp=(-6, 0, 0), hd=(-10, 0, 0), LF=(.20, .06, 0), RF=(-.20, .02, 0), LFy=18, RFy=-18, LK=(.4, 1, 0), RK=(-.4, 1, 0), LH=(.26, .10, .42), RH=(-.26, .10, .42), LE=(.9, .1, -.2), RE=(-.9, .1, -.2), LC=96, RC=96)
PARASOL = P(FIGHT, hip=(0, .04, -.15), hipr=(4, -30, 0), sp=(8, 20, 0), hd=(-6, 12, 0), W=1, RH=(-.05, .52, -.02), RE=(-.8, -.2, -.6), RC=92, LH=(.10, .46, -.12), LE=(.8, -.2, -.6), LC=92, LF=(.10, .32, 0), RF=(-.16, -.26, .02), RFp=26)


def drumming(fr):
    """Two sticks, one after the other, and the whole body goes into each stroke."""
    a = (fr / 26) % 1; p = dict(DRUMS)
    def arm(t, s):  # up slowly, down like a whip
        u = smooth(t / .62) if t < .62 else 1 - EASE["snap"]((t - .62) / .30) if t < .92 else 0.
        return (s * lerp(.17, .28, u), lerp(.44, .02, u), lerp(-.20, .50, u)), u
    p["RH"], r = arm(a, -1); p["LH"], l = arm((a + .5) % 1, 1); d = 1 - max(0, abs(r - l)); p["sp"] = (-8 + 16 * (1 - max(r, l)), 13 * (r - l), 0); p["hd"] = (-8 - 6 * max(r, l), -8 * (r - l), 0); p["hip"] = (.012 * (l - r), 0, -.13 - .035 * (1 - max(r, l)))
    return p


CLIPS = {
    # nocks, draws to the cheek, holds while the light gathers, lets go
    "draw": keys((0, FIGHT), (9, P(BOWMAN, sp=(4, -6, 0), LH=(.34, .30, -.10), RH=(.16, .30, -.10))), (15, BOWMAN), (30, P(BOWMAN, sp=(-6, -18, 0), LH=(.63, .20, .08), RH=(-.17, .10, .14), RE=(-1, -.1, .22), RC=88), "out"),
                 (52, P(BOWMAN, sp=(-7, -19, 0), LH=(.635, .20, .085), RH=(-.185, .09, .15), RE=(-1, -.1, .25), RC=88), "l"),
                 (55, P(BOWMAN, sp=(-5, -24, 0), LH=(.65, .20, .06), RH=(-.44, -.10, .16), RE=(-1, -.2, .2), RC=6), "snap"), (70, P(BOWMAN, sp=(-5, -23, 0), LH=(.64, .20, .05), RH=(-.45, -.10, .10), RE=(-1, -.2, .1), RC=10), "l"), (84, FIGHT)),
    "beat": loop(26, drumming),
    "brace": loop(60, lambda fr: add(PARASOL, hip=(0, .006 * math.sin(fr * math.tau / 60), -.006 * math.sin(fr * math.tau / 30)), RH=(.006 * math.sin(fr * math.tau / 10), 0, .006 * math.cos(fr * math.tau / 10)))),
    "idle": stance(FIGHT, 120, 1.35),
    "swagger": show(SWAGGER), "folded": show(FOLDED), "drawn": show(DRAWN, 130, .8), "beckon": show(BECKON, 150, 1, come), "perch": show(PERCH, 140, .8),
    "step": step(12, 1), "stepb": step(12, -1),
    "run": run(16),
    "punch": keys((0, FIGHT), (4, P(FIGHT, hip=(0, -.05, -.16), hipr=(4, -52, 0), sp=(8, -26, 0), hd=(-4, 60, 0), RH=(-.22, -.06, -.12), LH=(.10, .38, .02)), "out"),
                  (8, P(FIGHT, hip=(0, .14, -.17), hipr=(8, 22, 0), sp=(12, 34, 0), hd=(-6, -36, 0), W=1, RH=(-.02, .74, .0), RE=(-.7, 0, -.6), RC=100, LH=(.18, .06, -.14), LF=(.10, .34, 0), RF=(-.13, -.24, .04), RFp=40), "snap"),
                  (13, P(FIGHT, hip=(0, .14, -.17), hipr=(8, 22, 0), sp=(12, 36, 0), hd=(-6, -36, 0), W=1, RH=(-.02, .74, .0), RE=(-.7, 0, -.6), RC=100, LH=(.18, .06, -.14), LF=(.10, .34, 0), RF=(-.13, -.24, .04), RFp=40), "l"), (20, FIGHT)),
    "kick": spinkick(22),
    "uppercut": keys((0, FIGHT), (5, P(FIGHT, hip=(0, .02, -.36), hipr=(10, -50, 0), sp=(24, -20, 0), hd=(-20, 50, 0), RH=(-.20, -.06, -.40)), "out"),
                     (9, P(FIGHT, hip=(0, .16, .02), hipr=(-6, 20, 0), sp=(-14, 28, 0), hd=(-18, -30, 0), W=1, RH=(.0, .36, .46), RE=(-.8, .3, -.4), RC=100, LH=(.26, .04, -.30), RF=(-.12, -.12, .08), RFp=50), "snap"),
                     (15, P(FIGHT, hip=(0, .16, .0), hipr=(-6, 24, 0), sp=(-16, 30, 0), hd=(-18, -30, 0), W=1, RH=(.0, .34, .48), RE=(-.8, .3, -.4), RC=100, LH=(.26, .04, -.30), RF=(-.12, -.12, .06), RFp=50), "l"), (23, FIGHT)),
    "throw": keys((0, FIGHT), (5, P(FIGHT, hip=(0, -.06, -.14), hipr=(0, -64, 0), sp=(-6, -30, 0), hd=(0, 78, 0), RH=(-.18, -.20, .22), RE=(-.9, -.2, .3), RC=60, LH=(.10, .42, .06), LC=10), "out"),
                  (9, P(FIGHT, hip=(0, .12, -.18), hipr=(12, 16, 0), sp=(20, 30, 0), hd=(-14, -26, 0), W=1, RH=(-.02, .70, .0), RC=5, LH=(.24, -.08, -.22), LF=(.10, .32, 0), RFp=30, RF=(-.15, -.24, .03)), "snap"),
                  (13, P(FIGHT, hip=(0, .12, -.18), hipr=(12, 20, 0), sp=(22, 36, 0), hd=(-14, -30, 0), W=1, RH=(.08, .58, -.26), RC=5, LH=(.24, -.08, -.22), LF=(.10, .32, 0), RFp=30, RF=(-.15, -.24, .03))), (20, FIGHT)),
    # the hands belong to the signs, so the body only breathes under them
    "seal": loop(60, lambda fr: add(SEAL, hip=(0, .005 * math.sin(fr * math.tau / 60), -.012 - .007 * math.sin(fr * math.tau / 30)), sp=(1.1 * math.sin(fr * math.tau / 30 - .8), .7 * math.sin(fr * math.tau / 60), 0), hd=(-1. * math.sin(fr * math.tau / 30 - 1.1), 0, 0))),
    "cast": keys((0, SEAL), (4, P(SEAL, hip=(0, -.10, -.20), sp=(-6, -14, 0), hd=(4, 14, 0), LH=(.02, .06, -.22), RH=(-.12, .04, -.22)), "out"),
                 (8, P(FIGHT, hip=(0, .14, -.24), hipr=(8, -6, 0), sp=(12, 4, 0), hd=(-10, 2, 0), LH=(.05, .56, -.01), RH=(-.05, .56, -.06), LE=(.9, 0, -.4), RE=(-.9, 0, -.4), LC=-15, RC=-15, LF=(.14, .36, 0), RF=(-.18, -.32, 0)), "snap"),
                 (20, P(FIGHT, hip=(0, .12, -.24), hipr=(8, -6, 0), sp=(10, 4, 0), hd=(-10, 2, 0), LH=(.05, .55, .00), RH=(-.05, .55, -.05), LE=(.9, 0, -.4), RE=(-.9, 0, -.4), LC=-15, RC=-15, LF=(.14, .36, 0), RF=(-.18, -.32, 0)), "l"), (28, FIGHT)),
    "slash": keys((0, FIGHT), (6, P(FIGHT, hip=(0, -.06, -.20), hipr=(4, -74, 0), sp=(10, -40, 0), hd=(0, 96, 0), RH=(-.10, -.10, .30), RE=(-.9, -.3, .4), RC=0, LH=(.02, .30, -.10)), "out"),
                  (10, P(FIGHT, hip=(0, .14, -.24), hipr=(10, 40, 0), sp=(16, 44, 0), hd=(-10, -66, 0), W=1, RH=(.20, .58, -.20), RE=(-.7, .3, 0), RC=0, LH=(.36, -.18, -.16), LF=(.12, .34, 0), RF=(-.16, -.28, .02), RFp=25), "snap"),
                  (17, P(FIGHT, hip=(0, .13, -.24), hipr=(10, 44, 0), sp=(16, 50, 0), hd=(-10, -72, 0), W=1, RH=(.34, .46, -.28), RE=(-.7, .3, 0), RC=0, LH=(.36, -.18, -.16), LF=(.12, .34, 0), RF=(-.16, -.28, .02), RFp=25), "l"), (25, FIGHT)),
    "slam": keys((0, FIGHT), (7, P(AIR, hip=(0, .02, .34), sp=(-20, 0, 0), hd=(6, 0, 0), LH=(.10, .06, .50), RH=(-.10, .06, .50), LE=(.9, .2, 0), RE=(-.9, .2, 0), LC=100, RC=100, LF=(.12, -.10, .34), RF=(-.12, -.16, .26)), "out"),
                 (12, P(FIGHT, hip=(0, .06, -.50), hipr=(24, 0, 0), sp=(40, 0, 0), hd=(-42, 0, 0), LH=(.14, .34, -.44), RH=(-.14, .34, -.44), LC=0, RC=0, LF=(.22, .20, 0), RF=(-.20, -.24, .05), RFp=45, RFy=-20, LK=(.6, 1, 0), RK=(-.5, 1, 0)), "in"),
                 (24, P(FIGHT, hip=(0, .06, -.49), hipr=(24, 0, 0), sp=(39, 0, 0), hd=(-42, 0, 0), LH=(.14, .34, -.43), RH=(-.14, .34, -.43), LC=0, RC=0, LF=(.22, .20, 0), RF=(-.20, -.24, .05), RFp=45, RFy=-20, LK=(.6, 1, 0), RK=(-.5, 1, 0)), "l"), (34, FIGHT)),
    "summon": keys((0, SEAL), (6, P(SEAL, hip=(0, 0, -.30), sp=(24, 0, 0), hd=(10, 0, 0), LH=(.20, .20, -.50), RH=(-.20, .20, -.50), LC=60, RC=60), "out"),
                   (13, P(SEAL, hip=(0, .02, -.04), sp=(-14, 0, 0), hd=(-14, 0, 0), LH=(.34, .22, .36), RH=(-.34, .22, .36), LE=(.8, .2, -.5), RE=(-.8, .2, -.5), LC=-10, RC=-10), "over"),
                   (34, P(SEAL, hip=(0, .02, -.05), sp=(-13, 0, 0), hd=(-14, 0, 0), LH=(.36, .22, .34), RH=(-.36, .22, .34), LE=(.8, .2, -.5), RE=(-.8, .2, -.5), LC=-10, RC=-10), "l"), (44, FIGHT)),
    "crush": keys((0, SEAL), (6, P(FIGHT, hip=(0, 0, -.12), hipr=(0, -10, 0), sp=(0, 8, 0), hd=(-4, 4, 0), RH=(-.06, .54, .08), RE=(-.9, 0, -.4), RC=-15, LH=(.24, .06, -.34)), "out"),
                  (20, P(FIGHT, hip=(0, .01, -.12), hipr=(0, -10, 0), sp=(0, 8, 0), hd=(-4, 4, 0), RH=(-.06, .53, .10), RE=(-.9, 0, -.4), RC=-15, LH=(.24, .06, -.34)), "l"),
                  (24, P(FIGHT, hip=(0, .0, -.18), hipr=(4, -14, 0), sp=(8, 0, 0), hd=(2, 10, 0), RH=(-.05, .40, .02), RE=(-.9, 0, -.5), RC=100, LH=(.24, .04, -.34)), "snap"), (36, P(FIGHT, hip=(0, .0, -.18), hipr=(4, -14, 0), sp=(8, 0, 0), hd=(2, 10, 0), RH=(-.05, .40, .02), RE=(-.9, 0, -.5), RC=100, LH=(.24, .04, -.34)), "l"), (46, FIGHT)),
    "backflip": flip(28),
    "leap": keys((0, SEAL), (6, P(FIGHT, hip=(0, -.02, -.40), sp=(34, 0, 0), LH=(.28, -.30, -.26), RH=(-.28, -.30, -.26)), "out"), (10, P(AIR, sp=(-16, 0, 0), hd=(-20, 0, 0), LH=(.24, .10, .44), RH=(-.24, .06, .40), LF=(.09, -.12, -.02), RF=(-.09, .10, .26), LFp=60), "out"),
                 (30, P(AIR, spin=360, sp=(-10, 0, 0), LH=(.40, -.10, .10), RH=(-.40, -.10, .10)))),
    "dive": loop(12, lambda fr: P(AIR, hipr=(-42, 0, 0), sp=(12, 14, 0), hd=(26, 0, 0), LF=(.05, .52, .20), RF=(-.10, .06, .40), LFp=-20, RFp=60, LK=(.1, 1, .4), LH=(.38, -.28, .10 + .02 * math.sin(fr * math.tau / 6)), RH=(-.40, -.28, .14 - .02 * math.sin(fr * math.tau / 6)), LC=70, RC=70)),
    "guard": stance(GUARDP, 90, .55),
    "block": keys((0, GUARDP), (3, add(GUARDP, hip=(0, -.12, -.04), sp=(-10, 0, 0), hd=(4, 0, 0), LH=(0, -.05, .02), RH=(0, -.05, .02)), "snap"), (14, GUARDP), lag=REACT),
    "hurt": keys((0, FIGHT), (3, HURT, "snap"), (8, add(HURT, hip=(0, -.02, -.03))), (18, FIGHT), lag=REACT),
    "hurt2": keys((0, FIGHT), (3, P(HURT, hip=(0, .02, -.22), hipr=(14, -24, 0), sp=(36, 8, -10), hd=(24, -6, -14), LH=(.12, .20, -.40), RH=(-.10, .18, -.42)), "snap"), (9, P(HURT, hip=(0, .0, -.24), hipr=(14, -24, 0), sp=(38, 8, -10), hd=(28, -6, -14), LH=(.10, .18, -.42), RH=(-.08, .16, -.44))), (19, FIGHT), lag=REACT),
    "dodge": keys((0, FIGHT), (4, P(FIGHT, hip=(.22, -.20, -.26), hipr=(-6, -60, 14), sp=(-14, -10, 16), hd=(0, 60, -16), LH=(.36, .06, -.20), RH=(-.30, .24, .10), LF=(.40, -.06, 0), RF=(-.10, -.34, .02)), "snap"), (10, P(FIGHT, hip=(.22, -.20, -.27), hipr=(-6, -60, 14), sp=(-14, -10, 16), hd=(0, 60, -16), LH=(.36, .06, -.20), RH=(-.30, .24, .10), LF=(.40, -.06, 0), RF=(-.10, -.34, .02)), "l"), (18, FIGHT)),
    "stagger": keys((0, FIGHT), (4, P(HURT, hip=(0, -.22, -.18), sp=(-32, 14, 10), hd=(-30, 0, 12), RF=(-.18, -.46, 0)), "snap"), (14, P(FIGHT, hip=(0, -.16, -.38), hipr=(18, -20, 0), sp=(34, 0, 0), hd=(16, 0, 0), LH=(.18, .26, -.50), RH=(-.24, .20, -.40), LC=20, RC=20)), (22, P(FIGHT, hip=(0, -.12, -.36), hipr=(18, -20, 0), sp=(32, 0, 0), hd=(8, 0, 0), LH=(.18, .26, -.50), RH=(-.24, .20, -.40), LC=20, RC=20)), (32, FIGHT), lag=REACT),
    "stun": loop(60, dizzy),
    "meditate": loop(90, meditate),
    # the blow, the knees give way, down on the seat, then the back; one bounce, and the head rolls aside
    "ko": keys((0, FIGHT), (3, P(HURT, hip=(0, -.12, -.10), hipr=(-14, -14, 0), sp=(-28, 8, 6), hd=(-34, 0, 10)), "snap"),
               (10, P(FIGHT, hip=(.02, -.19, -.38), hipr=(-4, -14, 4), sp=(20, 0, 8), hd=(34, 0, -10), LH=(.24, .20, -.46), RH=(-.28, .12, -.48), LC=20, RC=20, LF=(.13, .20, 0), RF=(-.17, -.26, .03), RFp=42)),
               (16, P(FIGHT, hip=(0, -.36, -.68), hipr=(-34, -4, 0), sp=(12, 0, 0), hd=(20, 0, 0), LH=(.40, -.08, -.40), RH=(-.40, -.06, -.38), LC=0, RC=0, LF=(.16, .30, 0), RF=(-.16, .14, 0), LK=(.4, 1, .3), RK=(-.4, 1, .3)), "in"),
               (21, P(LIE, hip=(0, -.36, -.82), hipr=(-84, 4, 0), sp=(4, 0, 0), hd=(16, 4, 0), LH=(.50, .16, .10), RH=(-.34, .30, -.10), LF=(.18, .06, .10)), "in"),
               (24, P(LIE, hip=(0, -.35, -.765), sp=(5, 0, 0), hd=(8, 14, 0), LH=(.48, .06, -.02), RH=(-.20, .27, -.26), LF=(.18, .0, .07)), "out"), (28, P(LIE, hd=(-2, 24, 4)), "in"), (44, LIE), lag=REACT),
    # gathers himself, throws a fist up, lets it sink and stands proud
    "victory": keys((0, FIGHT), (9, P(PROUD, hip=(0, 0, -.13), hipr=(6, -24, 0), sp=(18, -8, 0), hd=(16, 6, 0), LH=(.20, .14, -.40), RH=(-.16, .16, -.34), RC=100, RE=(-.8, -.4, -.4))),
                    (17, P(PROUD, hip=(0, .02, .012), sp=(-12, 12, -3), hd=(-14, 6, 0), RH=(-.33, .06, .43), RE=(-1, -.25, .1), RC=108, st=84, stw=0, RFp=16, RF=(-.13, -.07, .02)), "over"),
                    (26, P(PROUD, hip=(0, .01, -.02), sp=(-9, 10, -2), hd=(-11, 6, 0), RH=(-.33, .06, .38), RE=(-1, -.25, .1), RC=108, st=84, stw=0)), (48, P(PROUD, hip=(0, .01, -.008), sp=(-11, 10, -2), hd=(-12, 8, 0), RH=(-.33, .06, .395), RE=(-1, -.25, .1), RC=108, st=84, stw=0)),
                    (64, P(PROUD, hip=(0, .01, -.03), sp=(-2, 4, 0), hd=(6, 4, 0), RH=(-.24, .20, -.34), RE=(-.8, -.4, -.4), RC=80)), (76, PROUD)),
    "proud": loop(90, lambda fr: add(PROUD, hip=(.006 * math.sin(fr * math.tau / 90), 0, -.006 * (1 + math.sin(fr * math.tau / 45))), sp=(-2.0 * math.sin(fr * math.tau / 45 - .6), 1.2 * math.sin(fr * math.tau / 90), 0), hd=(1.2 * math.sin(fr * math.tau / 45 - 1), 2.5 * math.sin(fr * math.tau / 90 + 1), 0),
                                     LH=(0, 0, .006 * math.sin(fr * math.tau / 45 - .6)), RH=(0, .008 * math.sin(fr * math.tau / 90), .008 * math.sin(fr * math.tau / 45 - .8)))),
    "k_idle": stance(KATANA, 120, 1.0), "o_idle": stance(ODACHI, 130, .9), "d_idle": stance(DAGGERS, 90, 1.5), "f_idle": stance(FAN, 140, .8), "s_idle": stance(SCYTHE, 130, .9),
    "k_hit": KATANA_X, "o_hit": ODACHI_X, "d_hit": DAGGERS_X, "f_hit": FAN_X, "s_hit": SCYTHE_X, "m_hit": STAFF_X,
    "w_guard": stance(WGUARD, 90, .5),
    "w_block": keys((0, WGUARD), (3, add(WGUARD, hip=(0, -.12, -.04), sp=(-10, 0, 0), hd=(4, 0, 0), LH=(0, -.05, .02), RH=(0, -.07, .02), st=10), "snap"), (14, WGUARD), lag=REACT),
    "m_idle": loop(80, sway(MONK, 80, .8)[1]),
    "m_glide": loop(30, lambda fr: P(MONK, air=1, hip=(0, 0, .02 + .02 * math.sin(fr * math.tau / 30)), hipr=(24, -10, 0), sp=(12, 4, 0), hd=(-30, 4, 0), LF=(.08, -.16, .06), RF=(-.09, -.26, .12), LFp=55, RFp=60, LH=(.30, -.16, -.34), RH=(-.30, -.10, -.34), st=20)),
    "m_swing": keys((0, MONK), (8, P(MONK, hip=(0, -.06, -.10), hipr=(0, -60, 0), sp=(-10, -26, 0), hd=(0, 70, 0), RH=(-.14, -.02, .42), LH=(.02, .12, .30), RE=(-.9, -.3, .3), LC=95, st=120), "out"),
                    (12, P(MONK, hip=(0, .14, -.24), hipr=(14, 14, 0), sp=(26, 18, 0), hd=(-22, -20, 0), W=1, RH=(-.02, .50, -.12), LH=(.0, .34, -.02), LC=95, LF=(.13, .32, 0), RF=(-.16, -.26, .02), RFp=25, st=-12), "snap"),
                    (19, P(MONK, hip=(0, .14, -.24), hipr=(14, 16, 0), sp=(26, 20, 0), hd=(-22, -20, 0), W=1, RH=(-.02, .50, -.14), LH=(.0, .34, -.04), LC=95, LF=(.13, .32, 0), RF=(-.16, -.26, .02), RFp=25, st=-16), "l"), (28, MONK)),
    "m_raise": loop(40, lambda fr: P(MONK, hip=(0, 0, -.02 + .008 * math.sin(fr * math.tau / 40)), sp=(-8, 4, 0), hd=(-14, 8, 0), RH=(-.20, .16, .44 + .006 * math.sin(fr * math.tau / 5)), RE=(-.9, .3, 0), LH=(.36, .12, -.10), LC=-5, st=78)),
    "m_cast": loop(40, lambda fr: P(MONK, hip=(0, .06, -.12 + .008 * math.sin(fr * math.tau / 40)), hipr=(4, -8, 0), sp=(6, 6, 0), hd=(-6, 2, 0), RH=(-.12, .48, -.06 + .006 * math.sin(fr * math.tau / 20)), LH=(.26, .32, .06), LC=-10, LF=(.12, .26, 0), RF=(-.15, -.20, 0), st=28)),
    "m_guard": loop(60, sway(P(MONK, hip=(0, -.03, -.13), sp=(8, 8, 0), RH=(-.10, .32, -.06), LH=(.10, .34, .00), LC=90, LF=(.12, .18, 0), RF=(-.16, -.20, 0), st=88, stw=0), 60, .6)[1]),
}


def clear_of_body(at, low, top, C):
    """How far a point has to move to be outside the trunk, an oval column from the waist to the neck."""
    up = (top - low).normalized(); side = (C @ V(1, 0, 0) - up * up.dot(C @ V(1, 0, 0))).normalized(); front = up.cross(side); d = at - low; z = d.dot(up); n = (top - low).length
    k = max(0, min(1, (z + .10) / .08)) * max(0, min(1, (n + .05 - z) / .08)); x, y = d.dot(side) / .20, d.dot(front) / .158; r = math.hypot(x, y)
    if not k or r >= 1:
        return V(0, 0, 0)
    a, b = x, y + (.55 if y > -.35 else -.35) * (1 - r); g = k / max(1e-4, math.hypot(a, b)) if k == 1 else (1 + (1 / max(1e-4, math.hypot(a, b)) - 1) * k)
    return side * ((a * g - x) * .20) + front * ((b * g - y) * .158)


def solve(rig, p):
    """Pose the rig: returns bone -> world rotation applied to the rest bone, and the pelvis position."""
    d2 = math.radians
    def rot(pitch, yaw, roll):  # yaw about up, pitch leans forward, roll tips to the left
        return Matrix.Rotation(d2(yaw), 3, "Z") @ Matrix.Rotation(d2(pitch), 3, "X") @ Matrix.Rotation(d2(roll), 3, "Y")
    R = {}
    spin = Matrix.Rotation(d2(p["spin"]), 3, "X") @ Matrix.Rotation(d2(p["spinr"]), 3, "Y")
    pel = PELVIS + V(*p["hip"])
    R["hips"] = spin @ rot(*p["hipr"])
    a = p["sp"]
    R["spine"] = R["hips"] @ rot(a[0] * .45, a[1] * .45, a[2] * .45)
    R["chest"] = R["spine"] @ rot(a[0] * .55, a[1] * .55, a[2] * .55)
    h = p["hd"]
    R["neck"] = R["chest"] @ rot(h[0] * .35, h[1] * .35, h[2] * .35)
    R["head"] = R["neck"] @ rot(h[0] * .65, h[1] * .65, h[2] * .65)
    pos = {"hips": pel}
    def tip(b):
        return pos[b] + R[b] @ (BONES[b][2] - BONES[b][1])
    pos["spine"], = (tip("hips"),)
    pos["chest"] = tip("spine")

    def frame(d, side):
        d = d.normalized()
        x = (side - d * side.dot(d)).normalized()
        return Matrix((x, d, x.cross(d))).transposed()

    def two_bone(a, b, start, target, pole, ra, rb):
        la, lb = (BONES[a][2] - BONES[a][1]).length, (BONES[b][2] - BONES[b][1]).length
        v = target - start
        L = max(.06, min(la + lb - .002, v.length))
        d = v.normalized()
        q = pole - d * pole.dot(d)
        q = q.normalized() if q.length > 1e-4 else d.orthogonal().normalized()
        x = (la * la + L * L - lb * lb) / (2 * L)
        k = start + d * x + q * math.sqrt(max(0, la * la - x * x))
        e = start + d * L
        n = d.cross(q)  # hinge axis
        da, db = BONES[a][2] - BONES[a][1], BONES[b][2] - BONES[b][1]
        R[a] = frame(k - start, n) @ frame(da, ra).transposed()
        R[b] = frame(e - k, n) @ frame(db, rb).transposed()
        pos[a], pos[b] = start, k
        return e

    C = R["chest"]
    # The weapon keeps its own direction, in the chest's frame or the world's, whatever the wrist does.
    F = C.to_quaternion().slerp(spin.to_quaternion(), max(0, min(1, p["sw"]))).to_matrix() if p["sw"] else C
    R["staff"] = F @ Matrix.Rotation(d2(p["stw"]), 3, "Z") @ Matrix.Rotation(-d2(p["st"]), 3, "X") @ Matrix.Rotation(d2(p["sr"]), 3, "Y")
    for s, q in (("L", 1), ("R", -1)):
        sh = BONES["arm" + s][1]
        start = pos["chest"] + C @ (sh - BONES["chest"][1])
        mid = pos["chest"] + C @ (SHMID - BONES["chest"][1])
        tgt = mid + C @ V(*p[s + "H"])
        if s == "R" and p["W"]:
            tgt = tgt.lerp(mid + spin @ V(*p["RH"]), p["W"])
        if s == "L" and p["G"][0]:
            a = mid + C @ V(*p["RH"])
            tgt = tgt.lerp(a.lerp(mid + spin @ V(*p["RH"]), p["W"]) + R["staff"] @ V(0, p["G"][1], 0), p["G"][0])
        pole = C @ V(*p[s + "E"])
        d = ARMDIR if q > 0 else mirror(ARMDIR)
        rest_pole = V(0, -1, 0)
        rn = d.cross(rest_pole).normalized()
        for _ in range(4):  # a hand goes around the body, never through it: wrist and knuckles both stay outside
            e = two_bone("arm" + s, "fore" + s, start, tgt, pole, rn, rn); far = V(0, 0, 0)
            for at in (e, e + R["fore" + s] @ (BONES["hand" + s][2] - BONES["hand" + s][1])):
                w = clear_of_body(at, pos["spine"], pos["chest"] + C @ (BONES["neck"][1] - BONES["chest"][1]), C)
                if w.length > far.length:
                    far = w
            if far.length < .002:
                break
            tgt = e + far
        R["hand" + s] = R["fore" + s]
        # Curl the fingers toward the palm, which faces the body at rest
        axis = V(0, 1, 0)
        R["fing" + s] = R["hand" + s] @ Matrix.Rotation(d2(p[s + "C"]) * q, 3, axis)
        pos["hand" + s] = e
        pos["fing" + s] = e + R["hand" + s] @ (BONES["hand" + s][2] - BONES["hand" + s][1])
    H = R["hips"]
    for s, q in (("L", 1), ("R", -1)):
        start = pel + H @ (BONES["thigh" + s][1] - PELVIS)
        f = p[s + "F"]
        ground = V(f[0], f[1], ANKLE.z + f[2])
        air = pel + spin @ (rot(*p["hipr"]) if p["air"] else Matrix.Identity(3)) @ (V(f[0], f[1], ANKLE.z + f[2]) - PELVIS)
        k = p["air"]
        tgt = ground.lerp(air, k); lying = max(0, min(1, (-p["hipr"][0] - 25) / 40)); floor = ANKLE.z + (.048 - ANKLE.z) * lying
        if tgt.z < floor:
            tgt.z = floor
        kn = V(*p[s + "K"]); y = p["hipr"][1]
        pole = (H @ kn) if k > .5 else (Matrix.Rotation(d2(y * .5 if abs(y) <= 90 else y - math.copysign(45, y)), 3, "Z") @ kn)
        d = BONES["shin" + s][2] - BONES["thigh" + s][1]
        rn = d.normalized().cross(V(0, 1, 0)).normalized()
        e = two_bone("thigh" + s, "shin" + s, start, tgt, pole, rn, rn)
        fr = Matrix.Rotation(d2(p[s + "Fy"]), 3, "Z") @ Matrix.Rotation(d2(p[s + "Fp"]), 3, "X")
        R["foot" + s] = (H @ fr) if k > .5 else fr
        pos["foot" + s] = e
    return R, pel


def key(rig, p, frame, prev):
    R, pel = solve(rig, p)
    for n, (parent, _, _) in BONES.items():
        pb = rig.pose.bones[n]
        rest = rig.data.bones[n].matrix_local.to_3x3()
        r = R.get(n)
        if r is None:
            continue
        pr = R[parent] if parent else Matrix.Identity(3)
        q = (rest.transposed() @ pr.transposed() @ r @ rest).to_quaternion()
        if n in prev and prev[n].dot(q) < 0:
            q.negate()
        prev[n] = q
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = q
        if frame is not None:
            pb.keyframe_insert("rotation_quaternion", frame=frame, group=n)
        if n == "hips":
            pb.location = rest.transposed() @ (pel - PELVIS)
            if frame is not None:
                pb.keyframe_insert("location", frame=frame, group=n)


def apply(rig, clip, frame):
    key(rig, CLIPS[clip][1](frame), None, {})
    bpy.context.view_layer.update()


if __name__ == "__main__":
    out = os.path.abspath(sys.argv[sys.argv.index("--") + 1])
    clear()
    rig = make_armature()
    rig.animation_data_create()
    for name, (n, fn) in CLIPS.items():
        act = bpy.data.actions.new(name)
        act.use_fake_user = True
        rig.animation_data.action = act
        prev = {}
        for f in range(n + 1):
            key(rig, fn(f), f, prev)
        tr = rig.animation_data.nla_tracks.new()
        tr.name = name
        tr.strips.new(name, 0, act)
        rig.animation_data.action = None
        tr.mute = True
    # glTF only keeps joints that skin something, so a sliver of mesh rides along.
    m = Mesh()
    for b, (_, h, t) in BONES.items():
        i = [m.vert(h, b), m.vert(h + Vector((.001, 0, 0)), b), m.vert(h + Vector((0, .001, 0)), b)]
        m.face(i, "#000000")
    me = bpy.data.meshes.new("Sliver")
    me.from_pydata(m.v, [], m.f)
    me.materials.append(material())
    ob = bpy.data.objects.new("Sliver", me)
    bpy.context.scene.collection.objects.link(ob)
    for i, w in enumerate(m.w):
        for b, x in w.items():
            (ob.vertex_groups.get(b) or ob.vertex_groups.new(name=b)).add([i], x, "REPLACE")
    ob.parent = rig
    ob.modifiers.new("Rig", "ARMATURE").object = rig
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_animations=True, export_animation_mode="NLA_TRACKS", export_force_sampling=True, export_optimize_animation_size=True, export_yup=True, export_def_bones=False)
    print("ANIMS", len(CLIPS), os.path.getsize(out) // 1024, "KB")
