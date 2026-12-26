"""Cools the haze of the dusk sky so the warm clouds, gate and leaves stand out against it.
usage: python art/grade.py <raw sky image> <out.webp>"""
import sys
import numpy as np
from PIL import Image

im = np.asarray(Image.open(sys.argv[1]).convert("RGB")).astype(np.float32) / 255
h = im.shape[0]
y = np.linspace(0, 1, h)[:, None]
step = lambda a, b: np.clip((y - a) / (b - a), 0, 1) ** 2 * (3 - 2 * np.clip((y - a) / (b - a), 0, 1))
w = (step(.36, .50) * .92)[..., None]  # nothing above the peaks, nearly everything below them
lum = (im @ np.array([.3, .59, .11], np.float32))[..., None]
near, deep = np.array([.98, .90, 1.10]), np.array([.66, .74, 1.10])
tint = near + (deep - near) * step(.50, .80)[..., None]
Image.fromarray((np.clip(im * (1 - w) + lum * tint * w, 0, 1) * 255).astype(np.uint8)).save(sys.argv[2], quality=88)
