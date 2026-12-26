"""Shop portraits. blender -b -P art/portraits.py -- <out dir>"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import animations, characters
from rig import *

out = os.path.abspath(sys.argv[sys.argv.index("--") + 1])
os.makedirs(out, exist_ok=True)
for name in characters.CAST:
    rig, _ = characters.build(name)
    animations.apply(rig, "m_guard" if name in ("acolyte", "varga", "ikaru") else "guard" if name == "bandit" else "idle", 0)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sh = sc.display.shading
    sh.light, sh.color_type, sh.show_object_outline, sh.show_cavity, sh.cavity_type, sh.show_shadows = "STUDIO", "VERTEX", True, True, "BOTH", False
    sc.display.render_aa = "16"
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.exposure = .55
    sc.render.film_transparent = True
    cam = bpy.data.cameras.new("c"); cam.lens = 85
    co = bpy.data.objects.new("c", cam); sc.collection.objects.link(co); sc.camera = co
    tgt = V(0, .06, 1.42 if name not in ("varga", "ikaru") else 1.50)
    a = math.radians(24)
    co.location = tgt + V(math.sin(a) * 3.0, math.cos(a) * 3.0, .08)
    co.rotation_euler = (tgt - co.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.resolution_x, sc.render.resolution_y = 320, 360
    sc.render.image_settings.file_format = "WEBP"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.image_settings.quality = 90
    sc.render.filepath = os.path.join(out, name + ".webp")
    bpy.ops.render.render(write_still=True)
