"""Turns the pictures of art/village.py into the files of the game: haze, a soft glow around the lamps, and three sizes.
python art/village_post.py <folder> [day dusk]"""
import os
import sys

import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "web", "static", "img")
AIR = {"day": ((.70, .82, .96), .62), "dusk": ((.66, .42, .50), .50)}
src = sys.argv[1]
for t in sys.argv[2:] or ("day", "dusk"):
    c = np.asarray(Image.open(os.path.join(src, "village-%s.png" % t)).convert("RGB"), np.float32) / 255
    h, w = c.shape[:2]
    far = 1 - np.asarray(Image.open(os.path.join(src, "village-far.png")).convert("RGB").resize((w, h), Image.LANCZOS), np.float32)[..., 1] / 255  # 0 near .. 1 far, the sky too
    col, k = AIR[t]
    y = np.linspace(0, 1, h)[:, None]
    a = np.clip((far - .42) / .58, 0, 1) ** 1.6 * k
    a = np.where(far > .985, .10 + .30 * np.clip((y - .02) / .22, 0, 1), a)[..., None]  # mountains stay clear, their feet lie in mist
    c = c * (1 - a) + np.array(col, np.float32) * a
    lum = c @ np.array([.3, .59, .11], np.float32)
    hot = c * np.clip((lum - (.72 if t == "day" else .55)) / .3, 0, 1)[..., None]
    im = Image.fromarray((np.clip(hot, 0, 1) * 255).astype(np.uint8)).resize((w // 4, h // 4), Image.BOX)
    for r, g in ((w / 900, .20), (w / 260, .16)):
        c = 1 - (1 - c) * (1 - np.asarray(im.filter(ImageFilter.GaussianBlur(r)).resize((w, h), Image.BICUBIC), np.float32) / 255 * (g if t == "day" else g * 1.7))
    c = np.clip(c, 0, 1)
    c = c + (c * c * (3 - 2 * c) - c) * .22  # a little more contrast
    g = c.mean(-1, keepdims=True)
    out = Image.fromarray((np.clip(g + (c - g) * 1.08, 0, 1) * 255).astype(np.uint8))
    for name, size, q in (("", 3840, 88), ("-m", 2560, 86), ("-s", 1600, 84)):
        if size <= w or name == "-s":
            p = os.path.join(HERE, "village-%s%s.webp" % (t, name))
            out.resize((size, size * 9 // 16), Image.LANCZOS).filter(ImageFilter.UnsharpMask(1.0, 45, 2)).save(p, quality=q, method=6)
            print(p, os.path.getsize(p) // 1024, "KB")
m = Image.open(os.path.join(src, "village-map.png")).convert("RGB")
m.resize((1920, 1080), Image.NEAREST).save(os.path.join(HERE, "village-map.webp"), lossless=True, quality=100, method=6)  # every number in it counts
