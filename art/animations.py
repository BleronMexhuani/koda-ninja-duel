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
)


def P(base=None, **k):
    d = dict(base or BASE)
    d.update(k)
    return d


# Fighting stance: left foot leads, hands up.
FIGHT = P(hip=(0, -.02, -.12), hipr=(4, -32, 0), sp=(8, 14, 0), hd=(-4, 18, 0),
          LH=(.13, .36, -.02), RH=(-.12, .24, -.12), LE=(.6, -.1, -.8), RE=(-.7, -.2, -.7),
          LF=(.10, .24, 0), RF=(-.16, -.24, 0), LFy=-4, RFy=-48, LC=70, RC=78, LK=(.15, 1, 0), RK=(-.7, 1, 0))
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
    "out": lambda t: 1 - (1 - t) ** 3,
    "l": lambda t: t,
    "snap": lambda t: 1 - (1 - min(1, t * 1.25)) ** 4,
    "over": lambda t: 1 + 2.7 * (t - 1) ** 3 + 1.7 * (t - 1) ** 2,
}


def keys(*ks):
    """ks: (frame, pose[, ease into this pose])"""
    def fn(fr):
        if fr <= ks[0][0]:
            return dict(ks[0][1])
        for a, b in zip(ks, ks[1:]):
            if fr <= b[0]:
                return lerp_pose(a[1], b[1], EASE[b[2] if len(b) > 2 else "s"]((fr - a[0]) / (b[0] - a[0])))
        return dict(ks[-1][1])
    return ks[-1][0], fn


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
                 LH=(.23, -.40 + .03 * s, -.16), RH=(-.23, -.40 - .03 * s, -.16), LE=(.8, .0, .5), RE=(-.8, .0, .5), LC=15, RC=15)
    return n, fn


GUARDP = P(FIGHT, hip=(0, -.05, -.19), sp=(16, 10, 0), hd=(2, 14, 0), LH=(-.02, .30, .06), RH=(.03, .24, .00), LE=(.7, .1, -.7), RE=(-.7, .1, -.7), LC=95, RC=95,
           LF=(.12, .25, 0), RF=(-.18, -.28, 0))
SEAL = P(FIGHT, hip=(0, -.02, -.13), hipr=(2, -10, 0), sp=(4, 4, 0), hd=(6, 5, 0), LH=(.028, .27, -.06), RH=(-.028, .27, -.06), LE=(.9, -.1, -.35), RE=(-.9, -.1, -.35), LC=10, RC=10,
         LF=(.14, .14, 0), RF=(-.16, -.14, 0), RFy=-28)
HURT = P(FIGHT, hip=(0, -.14, -.12), hipr=(-10, -20, 0), sp=(-22, 10, 6), hd=(-26, -8, 10), LH=(.40, .22, -.10), RH=(-.38, .12, .02), LE=(.6, -.6, -.3), RE=(-.6, -.7, 0), LC=20, RC=20)
AIR = P(air=1, hip=(0, 0, 0), LF=(.10, .10, .22), RF=(-.10, -.12, .10), LFp=40, RFp=40, LH=(.32, .16, -.10), RH=(-.32, .16, -.10), LC=60, RC=60)
TUCK = P(AIR, sp=(38, 0, 0), hd=(24, 0, 0), LF=(.09, .26, .50), RF=(-.09, .26, .48), LH=(.17, .30, -.34), RH=(-.17, .30, -.34))
SIT = P(air=1, hip=(0, 0, -.70), sp=(2, 0, 0), hd=(8, 0, 0), LF=(-.15, .24, .72), RF=(.15, .28, .70), LK=(1, .55, -.05), RK=(-1, .55, -.05), LFp=30, RFp=30, LFy=70, RFy=-70,
        LH=(.24, .30, -.44), RH=(-.24, .30, -.44), LE=(.9, -.2, -.4), RE=(-.9, -.2, -.4), LC=20, RC=20)
LIE = P(air=1, hip=(0, -.30, -.80), hipr=(-88, 8, 0), sp=(-4, 0, 0), hd=(-8, 24, 0), LF=(.17, .10, .12), RF=(-.13, .02, .02), LFp=30, RFp=35, LK=(.5, 1, 0),
        LH=(.46, .04, .02), RH=(-.40, .02, -.32), LE=(.5, -.5, .2), RE=(-.7, -.4, 0), LC=25, RC=25)


def flip(n, height=.95, turns=-360):
    """Backflip; the game moves the fighter while it plays."""
    a, b = 6, n - 7
    crouch = P(FIGHT, hip=(0, -.04, -.34), sp=(26, 8, 0), LH=(.28, -.24, -.30), RH=(-.28, -.24, -.30), LC=40, RC=40)
    land = P(FIGHT, hip=(0, .02, -.36), sp=(28, 8, 0), hd=(-24, 10, 0), LH=(.34, .22, -.34), RH=(-.24, .30, -.52), LC=30, RC=20)

    def fn(fr):
        if fr < a:
            return lerp_pose(FIGHT, crouch, EASE["out"](fr / a))
        if fr <= b:
            t = (fr - a) / (b - a)
            k = math.sin(math.pi * t)
            p = lerp_pose(P(AIR, LF=(.10, .05, .02), RF=(-.10, -.05, .02)), TUCK, smooth(k * 1.5))
            p["hip"] = (0, 0, -.12 + height * 4 * t * (1 - t) - .16 * t)
            p["spin"] = turns * smooth(t)
            return p
        return lerp_pose(land, FIGHT, smooth((fr - b) / (n - b)))
    return n, fn


def meditate(fr):
    a = math.tau * fr / 90
    return add(SIT, hip=(0, 0, .16 + .035 * math.sin(a)), sp=(1.5 * math.sin(a - .6), 0, 0), LH=(0, 0, .01 * math.sin(a)), RH=(0, 0, .01 * math.sin(a)))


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


CLIPS = {
    "idle": loop(60, sway(FIGHT, 60)[1]),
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
    "seal": loop(24, lambda fr: add(SEAL, LH=(.006 * math.sin(fr * math.tau / 6), 0, .008 * math.sin(fr * math.tau / 8)), RH=(-.006 * math.sin(fr * math.tau / 6), 0, -.008 * math.sin(fr * math.tau / 8)), hip=(0, 0, -.006 * math.sin(fr * math.tau / 24)),
                                    LC=45 + 45 * math.sin(fr * math.tau / 12), RC=45 - 45 * math.sin(fr * math.tau / 12))),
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
    "guard": loop(60, sway(GUARDP, 60, .6)[1]),
    "block": keys((0, GUARDP), (3, add(GUARDP, hip=(0, -.12, -.04), sp=(-10, 0, 0), hd=(4, 0, 0), LH=(0, -.05, .02), RH=(0, -.05, .02)), "snap"), (14, GUARDP)),
    "hurt": keys((0, FIGHT), (3, HURT, "snap"), (8, add(HURT, hip=(0, -.02, -.03))), (18, FIGHT)),
    "hurt2": keys((0, FIGHT), (3, P(HURT, hip=(0, .02, -.22), hipr=(14, -24, 0), sp=(36, 8, -10), hd=(24, -6, -14), LH=(.12, .20, -.40), RH=(-.10, .18, -.42)), "snap"), (9, P(HURT, hip=(0, .0, -.24), hipr=(14, -24, 0), sp=(38, 8, -10), hd=(28, -6, -14), LH=(.10, .18, -.42), RH=(-.08, .16, -.44))), (19, FIGHT)),
    "dodge": keys((0, FIGHT), (4, P(FIGHT, hip=(.22, -.20, -.26), hipr=(-6, -60, 14), sp=(-14, -10, 16), hd=(0, 60, -16), LH=(.36, .06, -.20), RH=(-.30, .24, .10), LF=(.40, -.06, 0), RF=(-.10, -.34, .02)), "snap"), (10, P(FIGHT, hip=(.22, -.20, -.27), hipr=(-6, -60, 14), sp=(-14, -10, 16), hd=(0, 60, -16), LH=(.36, .06, -.20), RH=(-.30, .24, .10), LF=(.40, -.06, 0), RF=(-.10, -.34, .02)), "l"), (18, FIGHT)),
    "stagger": keys((0, FIGHT), (4, P(HURT, hip=(0, -.22, -.18), sp=(-32, 14, 10), hd=(-30, 0, 12), RF=(-.18, -.46, 0)), "snap"), (14, P(FIGHT, hip=(0, -.16, -.38), hipr=(18, -20, 0), sp=(34, 0, 0), hd=(16, 0, 0), LH=(.18, .26, -.50), RH=(-.24, .20, -.40), LC=20, RC=20)), (22, P(FIGHT, hip=(0, -.12, -.36), hipr=(18, -20, 0), sp=(32, 0, 0), hd=(8, 0, 0), LH=(.18, .26, -.50), RH=(-.24, .20, -.40), LC=20, RC=20)), (32, FIGHT)),
    "stun": loop(60, dizzy),
    "meditate": loop(90, meditate),
    "ko": keys((0, FIGHT), (4, P(HURT, hip=(0, -.18, -.10), hipr=(-20, -10, 0), sp=(-26, 0, 0)), "snap"), (12, P(LIE, hip=(0, -.30, -.34), hipr=(-60, 4, 0), LF=(.16, .30, .30), RF=(-.13, .20, .16), LH=(.44, .30, .10), RH=(-.44, .26, .06), hd=(20, 0, 0)), "l"), (18, P(LIE, hip=(0, -.30, -.82)), "in"), (21, P(LIE, hip=(0, -.30, -.74), sp=(6, 0, 0)), "out"), (25, LIE, "in"), (40, LIE)),
    "victory": keys((0, FIGHT), (12, P(hip=(0, 0, -.02), hipr=(0, -18, 0), sp=(-4, 8, 0), hd=(-8, 10, 0), LH=(.24, .06, -.44), RH=(-.18, .16, .42), RE=(-.9, .2, -.2), RC=105, LC=90, LF=(.13, .06, 0), RF=(-.13, -.06, 0), LE=(.9, -.5, 0)), "over"),
                    (75, P(hip=(0, 0, -.03), hipr=(0, -18, 0), sp=(-6, 8, 0), hd=(-10, 10, 0), LH=(.24, .06, -.44), RH=(-.18, .16, .44), RE=(-.9, .2, -.2), RC=105, LC=90, LF=(.13, .06, 0), RF=(-.13, -.06, 0), LE=(.9, -.5, 0)))),
    "m_idle": loop(80, sway(MONK, 80, .8)[1]),
    "m_glide": loop(30, lambda fr: P(MONK, air=1, hip=(0, 0, .02 + .02 * math.sin(fr * math.tau / 30)), hipr=(24, -10, 0), sp=(12, 4, 0), hd=(-30, 4, 0), LF=(.08, -.16, .06), RF=(-.09, -.26, .12), LFp=55, RFp=60, LH=(.30, -.16, -.34), RH=(-.30, -.10, -.34), st=20)),
    "m_swing": keys((0, MONK), (8, P(MONK, hip=(0, -.06, -.10), hipr=(0, -60, 0), sp=(-10, -26, 0), hd=(0, 70, 0), RH=(-.14, -.02, .42), LH=(.02, .12, .30), RE=(-.9, -.3, .3), LC=95, st=120), "out"),
                    (12, P(MONK, hip=(0, .14, -.24), hipr=(14, 14, 0), sp=(26, 18, 0), hd=(-22, -20, 0), W=1, RH=(-.02, .50, -.12), LH=(.0, .34, -.02), LC=95, LF=(.13, .32, 0), RF=(-.16, -.26, .02), RFp=25, st=-12), "snap"),
                    (19, P(MONK, hip=(0, .14, -.24), hipr=(14, 16, 0), sp=(26, 20, 0), hd=(-22, -20, 0), W=1, RH=(-.02, .50, -.14), LH=(.0, .34, -.04), LC=95, LF=(.13, .32, 0), RF=(-.16, -.26, .02), RFp=25, st=-16), "l"), (28, MONK)),
    "m_raise": loop(40, lambda fr: P(MONK, hip=(0, 0, -.02 + .008 * math.sin(fr * math.tau / 40)), sp=(-8, 4, 0), hd=(-14, 8, 0), RH=(-.20, .16, .44 + .006 * math.sin(fr * math.tau / 5)), RE=(-.9, .3, 0), LH=(.36, .12, -.10), LC=-5, st=78)),
    "m_cast": loop(40, lambda fr: P(MONK, hip=(0, .06, -.12 + .008 * math.sin(fr * math.tau / 40)), hipr=(4, -8, 0), sp=(6, 6, 0), hd=(-6, 2, 0), RH=(-.12, .48, -.06 + .006 * math.sin(fr * math.tau / 20)), LH=(.26, .32, .06), LC=-10, LF=(.12, .26, 0), RF=(-.15, -.20, 0), st=28)),
    "m_guard": loop(60, sway(P(MONK, hip=(0, -.03, -.13), sp=(8, 8, 0), RH=(-.10, .32, -.06), LH=(.10, .34, .00), LC=90, LF=(.12, .18, 0), RF=(-.16, -.20, 0), st=88, stw=0), 60, .6)[1]),
}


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
    for s, q in (("L", 1), ("R", -1)):
        sh = BONES["arm" + s][1]
        start = pos["chest"] + C @ (sh - BONES["chest"][1])
        mid = pos["chest"] + C @ (SHMID - BONES["chest"][1])
        tgt = mid + C @ V(*p[s + "H"])
        if s == "R" and p["W"]:
            tgt = tgt.lerp(mid + spin @ V(*p["RH"]), p["W"])
        pole = C @ V(*p[s + "E"])
        d = ARMDIR if q > 0 else mirror(ARMDIR)
        rest_pole = V(0, -1, 0)
        rn = d.cross(rest_pole).normalized()
        e = two_bone("arm" + s, "fore" + s, start, tgt, pole, rn, rn)
        R["hand" + s] = R["fore" + s]
        # Curl the fingers toward the palm, which faces the body at rest
        axis = V(0, 1, 0)
        R["fing" + s] = R["hand" + s] @ Matrix.Rotation(d2(p[s + "C"]) * q, 3, axis)
        pos["hand" + s] = e
        pos["fing" + s] = e + R["hand" + s] @ (BONES["hand" + s][2] - BONES["hand" + s][1])
    # The staff keeps its own direction in the chest frame, whatever the wrist does.
    R["staff"] = C @ Matrix.Rotation(d2(p["stw"]), 3, "Z") @ Matrix.Rotation(-d2(p["st"]), 3, "X")
    H = R["hips"]
    for s, q in (("L", 1), ("R", -1)):
        start = pel + H @ (BONES["thigh" + s][1] - PELVIS)
        f = p[s + "F"]
        ground = V(f[0], f[1], ANKLE.z + f[2])
        air = pel + spin @ (rot(*p["hipr"]) if p["air"] else Matrix.Identity(3)) @ (V(f[0], f[1], ANKLE.z + f[2]) - PELVIS)
        k = p["air"]
        tgt = ground.lerp(air, k)
        kn = V(*p[s + "K"])
        pole = (H @ kn) if k > .5 else (Matrix.Rotation(d2(p["hipr"][1] * .5), 3, "Z") @ kn)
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
    m.build("Sliver", rig, material())
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_animations=True, export_animation_mode="NLA_TRACKS", export_force_sampling=True, export_optimize_animation_size=True, export_yup=True, export_def_bones=False)
    print("ANIMS", len(CLIPS), os.path.getsize(out) // 1024, "KB")
