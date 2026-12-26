"""Contact sheet of the cast in rest pose or in chosen animation frames.
blender -b -P art/preview.py -- out.png name[:clip:frame] ..."""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector
import characters
from rig import *

args = sys.argv[sys.argv.index("--") + 1:]
out, views = os.path.abspath(args[0]), args[1:]
size = int(os.environ.get("SIZE", 420)); yaw = float(os.environ.get("YAW", 28)); top = os.environ.get("HEAD")
import tempfile
tiles = []
for i, spec in enumerate(views):
    parts = spec.split(":")
    rig, obs = characters.build(parts[0])
    if len(parts) > 1 and parts[1]:
        import animations
        animations.apply(rig, parts[1], int(parts[2]))
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sh = sc.display.shading
    sh.light, sh.color_type, sh.show_object_outline, sh.show_cavity, sh.cavity_type = "STUDIO", "VERTEX", True, True, "WORLD"
    sh.object_outline_color = (.05, .03, .05)
    sc.display.render_aa = "8"
    sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("w"); w.color = (.45, .5, .55); sc.world = w
    sc.render.film_transparent = False
    cam = bpy.data.cameras.new("c"); co = bpy.data.objects.new("c", cam); sc.collection.objects.link(co); sc.camera = co
    y = float(parts[3]) if len(parts) > 3 else yaw
    a = math.radians(y)
    tgt, dist = (V(0, 0, 1.62), 2.2) if top else (V(0, 0, .98), 7.2)
    cam.lens = 85
    co.location = tgt + V(math.sin(a) * dist, math.cos(a) * dist, .25 if not top else .05)
    co.rotation_euler = (tgt - co.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.resolution_x, sc.render.resolution_y = int(size * (.9 if not os.environ.get("WIDE") else 1.3)), size
    f = os.path.join(tempfile.gettempdir(), "koda_tile_%d.png" % i)
    sc.render.filepath = f
    bpy.ops.render.render(write_still=True)
    tiles.append(f)
print("TILES", "|".join(tiles), "->", out)
