"""The people who walk through the village: eight of them, seen from the front, the side and the back.
blender -b --factory-startup -P art/villagers.py -- <out.png>"""
import math
import os
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import village as V

W, H = 1.35, 2.25
WHO = [("indigo", "white", 0), ("cloth", "dark", 0), ("plum", "gold", 0), ("teal", "saffron", 1), ("saffron", "dark", 1), ("white", "cloth", 0), ("wood", "white", 1), ("indigo", "saffron", 1)]

bpy.ops.wm.read_factory_settings(use_empty=True)
V.materials()
k = V.Kit()
for j, turn in enumerate((0, math.pi / 2, math.pi)):
    for i, (robe, sash, hat) in enumerate(WHO):
        k.M = V.Matrix.Identity(4)
        V.person(k, (i + .5) * W, 0, -(j + 1) * H + .12, turn, robe, sash, hat, arm=.12)
k.done()
sc = bpy.context.scene
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value, w.node_tree.nodes["Background"].inputs[1].default_value = (.62, .72, .9, 1), .8
l = bpy.data.lights.new("sun", "SUN"); l.energy, l.color = 4.2, (1, .93, .8)
o = bpy.data.objects.new("sun", l); o.rotation_euler = Vector((-.62, -.5, .6)).to_track_quat("Z", "Y").to_euler(); sc.collection.objects.link(o)
c = bpy.data.cameras.new("c"); c.type = "ORTHO"; c.ortho_scale = W * 8
o = bpy.data.objects.new("c", c); o.location, o.rotation_euler = (W * 4, -30, -H * 1.5), (math.pi / 2, 0, 0); sc.collection.objects.link(o); sc.camera = o
sc.render.engine, sc.cycles.samples, sc.render.film_transparent = "CYCLES", 48, True
sc.render.resolution_x, sc.render.resolution_y = 1152, 720
sc.view_settings.view_transform, sc.view_settings.look = "AgX", "AgX - Medium High Contrast"
sc.render.image_settings.file_format, sc.render.image_settings.color_mode = "PNG", "RGBA"
sc.render.filepath = os.path.abspath(sys.argv[sys.argv.index("--") + 1]); bpy.ops.render.render(write_still=True)
