"""Blender: active object ke gird 360-degree turntable (120 frames @ 30fps).

Chalana: blender -b scene.blend -P render_turntable.py
Pehle viewport mein hero object select karo; camera light khud ban jayenge.
Output: //turntable.mp4 — transparent chahiye to film_transparent True karke
PNG sequence render karo (file_format niche comment mein)."""
import math

import bpy  # noqa: E402

obj = bpy.context.active_object
if obj is None:
    raise SystemExit("Pehle hero object select karo, phir script chalao.")

scene = bpy.context.scene
scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
scene.render.fps = 30
scene.frame_start, scene.frame_end = 1, 120

# Camera rig: empty ke gird orbit
rig = bpy.data.objects.new("TurntableRig", None)
bpy.context.collection.objects.link(rig)
rig.location = obj.location
cam_data = bpy.data.cameras.new("TCam")
cam = bpy.data.objects.new("TCam", cam_data)
bpy.context.collection.objects.link(cam)
cam.parent = rig
cam.location = (obj.location.x, obj.location.y - 6, obj.location.z + 1.5)
con = cam.constraints.new("TRACK_TO")
con.target = obj
con.track_axis, con.up_axis = "TRACK_NEGATIVE_Z", "UP_Y"
scene.camera = cam

# 3-point lights
for name, loc, energy in (("Key", (4, -4, 6), 900), ("Fill", (-5, -2, 3), 350),
                          ("Rim", (0, 5, 4), 650)):
    ld = bpy.data.lights.new(name, "AREA")
    lo = bpy.data.objects.new(name, ld)
    bpy.context.collection.objects.link(lo)
    lo.location = loc
    ld.energy = energy

rig.rotation_euler = (0, 0, 0)
rig.keyframe_insert("rotation_euler", frame=1)
rig.rotation_euler = (0, 0, math.radians(360))
rig.keyframe_insert("rotation_euler", frame=120)

scene.render.image_settings.file_format = "FFmpeg"
scene.render.FFmpeg.format = "MPEG4"
scene.render.FFmpeg.constant_rate_factor = "HIGH"
scene.render.filepath = "//turntable.mp4"
bpy.ops.render.render(animation=True)
print("Done: turntable.mp4")
