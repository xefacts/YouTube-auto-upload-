"""Blender: selected object ko pure-green background par render karta hai
(hamari media-assets green-screen standard par: 1920x1080, 30fps, RGB 0,1,0).

Blender mein: blender -b my_scene.blend -P render_green_screen.py
ya Blender khol kar Scripting workspace mein Run Script.
End mein video `green_render.mp4` banegi (H.264, quality HIGH).
"""
import bpy  # noqa: E402  (sirf Blender ke andar import hota hai)

scene = bpy.context.scene
scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
scene.render.resolution_percentage = 100
scene.render.fps = 30
scene.render.engine = "BLENDER_EEVEE_NEXT" if hasattr(scene, "eevee") else "BLENDER_EEVEE"

# Pure green world — chroma key ke liye
world = bpy.data.worlds.new("GreenWorld") if not scene.world else scene.world
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
bg.inputs[0].default_value = (0.0, 1.0, 0.0, 1.0)
bg.inputs[1].default_value = 1.0
scene.world = world
# Alpha OFF: background video mein green hi chahiye (alpha chahiye to True)
scene.render.film_transparent = False

scene.render.image_settings.file_format = "FFmpeg"
scene.render.FFmpeg.format = "MPEG4"
scene.render.FFmpeg.codec = "H264"
scene.render.FFmpeg.constant_rate_factor = "HIGH"
scene.render.filepath = "//green_render.mp4"
print("Green-screen render shuru:", scene.render.filepath)
bpy.ops.render.render(animation=True)
print("Done: green_render.mp4 (media-assets/tools/check_quality.py se verify karo)")
