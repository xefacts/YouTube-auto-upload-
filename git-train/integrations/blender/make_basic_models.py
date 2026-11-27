"""Blender: starter props banata hai (crate, coin, arrow, play plaque) —
wahi shapes jo `git-train/tools/generate_models.py` bina Blender ke banata hai.
Blender mein Run karo, phir File -> Export -> glTF se media-assets/assets/3d-models/ mein daalo."""
import bpy  # noqa: E402

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()

# Crate
bpy.ops.mesh.primitive_cube_add(size=2, location=(0, 0, 1))
bpy.context.active_object.name = "Crate"
# Coin
bpy.ops.mesh.primitive_cylinder_add(radius=1, depth=0.25, location=(4, 0, 0.13))
bpy.context.active_object.name = "Coin"
# Arrow (cone + cylinder shaft)
bpy.ops.mesh.primitive_cone_add(radius1=0.7, depth=1.2, location=(8, 0, 0.6))
bpy.context.active_object.name = "ArrowHead"
bpy.ops.mesh.primitive_cylinder_add(radius=0.28, depth=1.6, location=(8, 0, -0.9))
bpy.context.active_object.name = "ArrowShaft"
# Play plaque (rounded-ish box; bevel modifier)
bpy.ops.mesh.primitive_cube_add(size=2, location=(12, 0, 1))
plaque = bpy.context.active_object
plaque.name = "PlayPlaque"
plaque.scale = (1.4, 0.25, 1.0)
mod = plaque.modifiers.new("SoftEdges", "BEVEL")
mod.width = 0.12

print("Starter models ready: Crate, Coin, ArrowHead/Shaft, PlayPlaque")
print("Export: File -> Export -> glTF (.glb) -> media-assets/assets/3d-models/")
