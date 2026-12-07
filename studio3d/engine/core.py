"""core.py — Fast, cinematic Blender (bpy) hard-surface & motion engine.

Designed for the Exploded-Works / Branch-Education visual grammar measured from the
6 reference videos (30,728 frames inspected):
  - Continuous smooth camera glide on >=97% of frames (Bezier AUTO_CLAMPED).
  - Soft PBR shading, bevelled hard-surface edges, AgX Medium-High Contrast.
  - Cycles CPU + adaptive sampling + FAST OpenImageDenoise (~2.3x faster than default).
  - 3D anchor empties exported per-frame to drive native-res 2D pill/metric HUD labels.
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path

import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "studio3d" / "assets"
TEX_DIR = ASSETS / "textures"
FONT_DIR = ASSETS / "fonts"

_MATS: dict[str, bpy.types.Material] = {}
_FONTS: dict[str, bpy.types.VectorFont] = {}
_TRACKERS: dict[str, object] = {}


# ---------------------------------------------------------------------------
# Scene setup
# ---------------------------------------------------------------------------
def reset_scene() -> None:
    global _MATS, _TRACKERS, _FONTS
    _MATS = {}
    _TRACKERS = {}
    _FONTS = {}
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for block in (bpy.data.meshes, bpy.data.curves, bpy.data.materials, bpy.data.cameras, bpy.data.lights):
        for item in list(block):
            if item.users == 0:
                block.remove(item)


def init_scene(
    width: int = 960,
    height: int = 540,
    fps: int = 30,
    samples: int = 8,
    world_color=(0.035, 0.045, 0.065, 1.0),
    world_strength: float = 0.35,
    exposure: float = 0.0,
    motion_blur: bool = True,
    seed: int = 7,
) -> bpy.types.Scene:
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.14
    scene.cycles.adaptive_min_samples = 2
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.denoising_prefilter = "FAST"
    scene.cycles.denoising_quality = "FAST"
    scene.cycles.use_light_tree = False
    scene.cycles.max_bounces = 3
    scene.cycles.diffuse_bounces = 1
    scene.cycles.glossy_bounces = 1
    scene.cycles.transmission_bounces = 2
    scene.cycles.transparent_max_bounces = 3
    scene.cycles.volume_bounces = 0
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False
    scene.cycles.blur_glossy = 1.5
    scene.cycles.sample_clamp_indirect = 3.0
    scene.cycles.seed = seed
    scene.cycles.use_animated_seed = False  # avoid temporal denoise flicker

    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.fps = fps
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.compression = 15
    scene.render.film_transparent = False
    scene.render.use_persistent_data = True  # HUGE speedup across animation frames
    scene.render.use_motion_blur = motion_blur
    if motion_blur:
        scene.render.motion_blur_shutter = 0.45

    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass
    scene.view_settings.exposure = exposure
    scene.view_settings.gamma = 1.0

    world = bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = world_color
    bg.inputs["Strength"].default_value = world_strength
    return scene


def set_sky_world(top=(0.22, 0.42, 0.78, 1.0), horizon=(0.78, 0.86, 0.95, 1.0), strength: float = 0.8) -> None:
    """Soft blue-to-horizon sky gradient (outdoor / ocean / campus shots)."""
    world = bpy.context.scene.world
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    tex = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = horizon
    ramp.color_ramp.elements[1].position = 0.55
    ramp.color_ramp.elements[1].color = top
    bg.inputs["Strength"].default_value = strength
    nt.links.new(tex.outputs["Generated"], sep.inputs[0])
    # Generated Z on world is not valid; use Normal Z mapped from -1..1 -> 0..1
    mapr = nt.nodes.new("ShaderNodeMapRange")
    mapr.inputs["From Min"].default_value = -0.05
    mapr.inputs["From Max"].default_value = 0.7
    nt.links.new(tex.outputs["Normal"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], mapr.inputs["Value"])
    nt.links.new(mapr.outputs["Result"], ramp.inputs[0])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs[0], out.inputs[0])


# ---------------------------------------------------------------------------
# Colors & materials
# ---------------------------------------------------------------------------
def hex_rgba(h: str, alpha: float = 1.0):
    h = h.lstrip("#")
    srgb = [int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4)]

    def lin(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return (lin(srgb[0]), lin(srgb[1]), lin(srgb[2]), alpha)


def mat(
    name: str,
    color="#cccccc",
    metallic: float = 0.0,
    rough: float = 0.45,
    emission=None,
    emission_strength: float = 0.0,
    transmission: float = 0.0,
    ior: float = 1.45,
    alpha: float = 1.0,
    coat: float = 0.0,
    noise_bump: float = 0.0,
    noise_scale: float = 120.0,
) -> bpy.types.Material:
    if name in _MATS:
        return _MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    rgba = hex_rgba(color, alpha) if isinstance(color, str) else color
    bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["IOR"].default_value = ior
    bsdf.inputs["Alpha"].default_value = alpha
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = 0.15
    if "Transmission Weight" in bsdf.inputs:
        bsdf.inputs["Transmission Weight"].default_value = transmission
    if emission is not None:
        ecol = hex_rgba(emission) if isinstance(emission, str) else emission
        bsdf.inputs["Emission Color"].default_value = ecol
        bsdf.inputs["Emission Strength"].default_value = emission_strength
        # Decorative glows (traces, LEDs, screens, rays, arcs) must NOT be sampled as
        # Cycles mesh lights — otherwise light-tree MIS slows CPU renders 5-10x.
        try:
            m.cycles.emission_sampling = "NONE"
        except Exception:
            pass
    if noise_bump > 0:
        nt = m.node_tree
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = noise_scale
        noise.inputs["Detail"].default_value = 3.0
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = min(noise_bump, 0.2)
        bump.inputs["Distance"].default_value = 0.008
        nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    if alpha < 1.0:
        m.surface_render_method = "DITHERED"
    _MATS[name] = m
    return m


def image_mat(name: str, img_path: Path, rough: float = 0.5, metallic: float = 0.0, emission_strength: float = 0.0) -> bpy.types.Material:
    if name in _MATS:
        return _MATS[name]
    m = mat(name, "#ffffff", metallic=metallic, rough=rough)
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(img_path), check_existing=True)
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    if emission_strength > 0:
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emission_strength
        try:
            m.cycles.emission_sampling = "NONE"
        except Exception:
            pass
    return m


# ---------------------------------------------------------------------------
# Geometry primitives
# ---------------------------------------------------------------------------
def _assign(obj, material):
    if material is not None:
        obj.data.materials.append(material)
    return obj


def empty(name: str, loc=(0, 0, 0), size: float = 0.2):
    obj = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(obj)
    obj.location = loc
    obj.empty_display_size = size
    return obj


def parent_keep(child, parent):
    child.parent = parent
    return child


def box(name: str, loc=(0, 0, 0), scale=(1, 1, 1), material=None, bevel: float = 0.04, rot=(0, 0, 0), parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    _assign(obj, material)
    if bevel > 0:
        mod = obj.modifiers.new("Bevel", "BEVEL")
        mod.width = min(bevel, min(scale) * 0.45)
        mod.segments = 2
    if parent is not None:
        obj.parent = parent
    return obj


def cyl(name: str, loc=(0, 0, 0), radius: float = 0.5, depth: float = 1.0, material=None, rot=(0, 0, 0), vertices: int = 32, bevel: float = 0.02, parent=None):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth, location=loc, rotation=rot)
    obj = bpy.context.object
    obj.name = name
    _assign(obj, material)
    for p in obj.data.polygons:
        p.use_smooth = len(p.vertices) == 4
    if bevel > 0:
        mod = obj.modifiers.new("Bevel", "BEVEL")
        mod.width = min(bevel, radius * 0.4, depth * 0.4)
        mod.segments = 2
    if parent is not None:
        obj.parent = parent
    return obj


def sphere(name: str, loc=(0, 0, 0), radius: float = 0.5, material=None, scale=(1, 1, 1), segments: int = 40, rings: int = 20, parent=None):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings, radius=radius, location=loc)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    _assign(obj, material)
    for p in obj.data.polygons:
        p.use_smooth = True
    if parent is not None:
        obj.parent = parent
    return obj


def torus(name: str, loc=(0, 0, 0), major: float = 0.5, minor: float = 0.1, material=None, rot=(0, 0, 0), parent=None):
    bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor, major_segments=36, minor_segments=10, location=loc, rotation=rot)
    obj = bpy.context.object
    obj.name = name
    _assign(obj, material)
    for p in obj.data.polygons:
        p.use_smooth = True
    if parent is not None:
        obj.parent = parent
    return obj


def tube(name: str, points, radius: float = 0.03, material=None, cyclic: bool = False, resolution: int = 2, parent=None):
    """Fast poly/nurbs tube through 3D points (copper traces, fiber cables, globe arcs)."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.resolution_u = resolution
    cu.bevel_depth = radius
    cu.bevel_resolution = 1 if radius < 0.04 else 2
    cu.use_fill_caps = True
    sp = cu.splines.new("NURBS" if len(points) > 3 else "POLY")
    sp.points.add(len(points) - 1)
    for i, p in enumerate(points):
        sp.points[i].co = (float(p[0]), float(p[1]), float(p[2]), 1.0)
    if len(points) > 3:
        sp.order_u = min(3, len(points))
        sp.use_endpoint_u = not cyclic
    sp.use_cyclic_u = cyclic
    obj = bpy.data.objects.new(name, cu)
    bpy.context.collection.objects.link(obj)
    _assign(obj, material)
    if parent is not None:
        obj.parent = parent
    return obj


def batch_boxes(name: str, specs, materials) -> bpy.types.Object:
    """Merge hundreds of small boxes (SMD resistors, buildings, rack units) into ONE mesh.

    specs: list of (loc_xyz, scale_xyz, mat_index)
    Massive BVH sync & memory speedup for animated scenes.
    """
    verts, faces, mids = [], [], []
    cube_v = [(-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1), (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)]
    cube_f = [(0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (4, 0, 3, 7)]
    for loc, sc, mi in specs:
        base = len(verts)
        hx, hy, hz = sc[0] / 2, sc[1] / 2, sc[2] / 2
        for vx, vy, vz in cube_v:
            verts.append((loc[0] + vx * hx, loc[1] + vy * hy, loc[2] + vz * hz))
        for f in cube_f:
            faces.append(tuple(base + i for i in f))
            mids.append(mi)
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    for m in materials:
        me.materials.append(m)
    for poly, mi in zip(me.polygons, mids):
        poly.material_index = mi
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    return obj


def get_font(weight: str = "SemiBold"):
    if weight in _FONTS:
        return _FONTS[weight]
    path = FONT_DIR / f"IBMPlexSans-{weight}.ttf"
    if path.exists():
        _FONTS[weight] = bpy.data.fonts.load(str(path), check_existing=True)
    else:
        _FONTS[weight] = bpy.data.fonts.get("Bfont")
    return _FONTS[weight]


def text_obj(name: str, body: str, loc=(0, 0, 0), size: float = 0.2, material=None, rot=(0, 0, 0), align: str = "CENTER", weight: str = "SemiBold", extrude: float = 0.001, parent=None):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body
    cu.align_x = align
    cu.align_y = "CENTER"
    cu.size = size
    cu.extrude = extrude
    cu.font = get_font(weight)
    obj = bpy.data.objects.new(name, cu)
    bpy.context.collection.objects.link(obj)
    obj.location = loc
    obj.rotation_euler = rot
    _assign(obj, material)
    if parent is not None:
        obj.parent = parent
    return obj


# ---------------------------------------------------------------------------
# Lighting & camera rig
# ---------------------------------------------------------------------------
def area_light(name: str, loc, energy: float, color=(1.0, 0.97, 0.93), size: float = 5.0, target=(0, 0, 0)):
    ld = bpy.data.lights.new(name, "AREA")
    ld.energy = energy
    ld.color = color
    ld.shape = "DISK"
    ld.size = size
    obj = bpy.data.objects.new(name, ld)
    bpy.context.collection.objects.link(obj)
    obj.location = loc
    look_at(obj, target)
    return obj


def sun_light(name: str, rot=(0.7, 0.2, -0.6), energy: float = 2.5, color=(1.0, 0.96, 0.90), angle: float = 0.12):
    ld = bpy.data.lights.new(name, "SUN")
    ld.energy = energy
    ld.color = color
    ld.angle = angle
    obj = bpy.data.objects.new(name, ld)
    bpy.context.collection.objects.link(obj)
    obj.rotation_euler = rot
    return obj


def point_light(name: str, loc, energy: float, color=(1.0, 0.75, 0.4), radius: float = 0.2, parent=None):
    ld = bpy.data.lights.new(name, "POINT")
    ld.energy = energy
    ld.color = color
    ld.shadow_soft_size = radius
    obj = bpy.data.objects.new(name, ld)
    bpy.context.collection.objects.link(obj)
    obj.location = loc
    if parent is not None:
        obj.parent = parent
    return obj


def studio_rig(key_energy=450.0, scale: float = 1.0, target=(0, 0, 0), warm=True):
    kcol = (1.0, 0.95, 0.88) if warm else (0.95, 0.97, 1.0)
    area_light("Key", (4 * scale, -5 * scale, 6 * scale), key_energy, kcol, 5 * scale, target)
    area_light("Fill", (-5 * scale, -2 * scale, 2.5 * scale), key_energy * 0.35, (0.78, 0.87, 1.0), 6 * scale, target)
    area_light("Rim", (1 * scale, 5 * scale, 5 * scale), key_energy * 0.65, (1.0, 0.98, 0.95), 4 * scale, target)


def look_at(obj, target) -> None:
    loc = obj.location if not isinstance(obj.location, Vector) else obj.location.copy()
    direction = Vector(target) - loc
    if direction.length < 1e-8:
        return
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def animate(obj, path: str, keys, index: int = -1, interpolation: str = "BEZIER") -> None:
    for frame, val in keys:
        if index >= 0:
            getattr(obj, path)[index] = val
            obj.keyframe_insert(data_path=path, index=index, frame=frame)
        else:
            setattr(obj, path, val)
            obj.keyframe_insert(data_path=path, frame=frame)
    ad = obj.animation_data
    if ad and ad.action:
        try:
            fcurves = ad.action.fcurves
        except AttributeError:
            # Blender 4.4+ layered actions
            fcurves = []
            for layer in ad.action.layers:
                for strip in layer.strips:
                    for bag in strip.channelbags:
                        fcurves.extend(bag.fcurves)
        for fc in fcurves:
            if fc.data_path == path and (index < 0 or fc.array_index == index):
                for kp in fc.keyframe_points:
                    kp.interpolation = interpolation
                    if interpolation == "BEZIER":
                        kp.handle_left_type = "AUTO_CLAMPED"
                        kp.handle_right_type = "AUTO_CLAMPED"


def cam_rig(
    pos0,
    pos1,
    target0=(0, 0, 0),
    target1=None,
    f0: int = 1,
    f1: int = 120,
    lens: float = 45.0,
    lens1: float | None = None,
    fstop: float | None = None,
    pos_mid=None,
):
    """Continuous gliding camera — never static (reference: 97.9% frames moving)."""
    if target1 is None:
        target1 = target0
    cam_data = bpy.data.cameras.new("Camera")
    cam_data.lens = lens
    cam_data.sensor_width = 36.0
    cam_data.clip_start = 0.01
    cam_data.clip_end = 2000.0
    cam = bpy.data.objects.new("Camera", cam_data)
    bpy.context.collection.objects.link(cam)
    bpy.context.scene.camera = cam

    tgt = empty("CamTarget", target0)
    track = cam.constraints.new("TRACK_TO")
    track.target = tgt
    track.track_axis = "TRACK_NEGATIVE_Z"
    track.up_axis = "UP_Y"

    if pos_mid is not None:
        animate(cam, "location", [(f0, pos0), ((f0 + f1) // 2, pos_mid), (f1, pos1)])
    else:
        animate(cam, "location", [(f0, pos0), (f1, pos1)])
    animate(tgt, "location", [(f0, target0), (f1, target1)])
    if lens1 is not None:
        cam_data.lens = lens
        cam_data.keyframe_insert("lens", frame=f0)
        cam_data.lens = lens1
        cam_data.keyframe_insert("lens", frame=f1)
    if fstop is not None:
        cam_data.dof.use_dof = True
        cam_data.dof.focus_object = tgt
        cam_data.dof.aperture_fstop = fstop
    return cam, tgt


def punch_cut_rig(shots, lens: float = 45.0):
    """Single camera with multiple smooth sub-moves and hard jumps inside one render chunk.

    shots: list of dicts {f0, f1, pos0, pos1, tgt0, tgt1, lens?}
    At each cut boundary, interpolation between previous shot's end and next shot's start
    is switched to CONSTANT so the camera cuts cleanly within a single chunk.
    """
    cam_data = bpy.data.cameras.new("Camera")
    cam_data.lens = lens
    cam_data.sensor_width = 36.0
    cam_data.clip_start = 0.01
    cam_data.clip_end = 2000.0
    cam = bpy.data.objects.new("Camera", cam_data)
    bpy.context.collection.objects.link(cam)
    bpy.context.scene.camera = cam
    tgt = empty("CamTarget", shots[0]["tgt0"])
    tr = cam.constraints.new("TRACK_TO")
    tr.target = tgt
    tr.track_axis = "TRACK_NEGATIVE_Z"
    tr.up_axis = "UP_Y"
    for s in shots:
        animate(cam, "location", [(s["f0"], s["pos0"]), (s["f1"], s["pos1"])])
        animate(tgt, "location", [(s["f0"], s["tgt0"]), (s["f1"], s["tgt1"])])
        if "lens" in s:
            cam_data.lens = s["lens"]
            cam_data.keyframe_insert("lens", frame=s["f0"])
        # Insert CONSTANT cut key at f0 for jumps (except very first frame)
        if s["f0"] > 1:
            _set_cut_interpolation(cam, "location", s["f0"])
            _set_cut_interpolation(tgt, "location", s["f0"])
    return cam, tgt


def _iter_fcurves(obj):
    ad = obj.animation_data
    if not ad or not ad.action:
        return []
    try:
        return list(ad.action.fcurves)
    except AttributeError:
        out = []
        for layer in ad.action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    out.extend(bag.fcurves)
        return out


def _set_cut_interpolation(obj, path: str, cut_frame: int) -> None:
    for fc in _iter_fcurves(obj):
        if fc.data_path != path:
            continue
        for i, kp in enumerate(fc.keyframe_points):
            if abs(kp.co.x - cut_frame) < 0.01 and i > 0:
                fc.keyframe_points[i - 1].interpolation = "CONSTANT"


# ---------------------------------------------------------------------------
# 3D anchor trackers -> 2D native-res HUD overlay
# ---------------------------------------------------------------------------
def track(name: str, loc=(0, 0, 0), obj=None, offset=(0, 0, 0)):
    """Register a 3D point or object to export screen-space coords each frame."""
    if obj is None:
        obj = empty(f"trk_{name}", loc, size=0.05)
    _TRACKERS[name] = (obj, Vector(offset))
    return obj


def bake_tracks(out_path: str | Path, f0: int, f1: int, out_w: int = 1280, out_h: int = 720) -> None:
    scene = bpy.context.scene
    cam = scene.camera
    dg = bpy.context.evaluated_depsgraph_get()
    data = {"width": out_w, "height": out_h, "frames": {}}
    orig_f0, orig_f1 = scene.frame_start, scene.frame_end
    for f in range(f0, f1 + 1):
        scene.frame_set(f)
        dg.update()
        row = {}
        for name, (obj, off) in _TRACKERS.items():
            eval_obj = obj.evaluated_get(dg)
            wco = eval_obj.matrix_world.translation + off
            ndc = world_to_camera_view(scene, cam, wco)
            # camera-space depth for behind-camera culling
            cam_inv = cam.matrix_world.inverted()
            local = cam_inv @ wco
            behind = local.z > -0.02
            row[name] = [round(ndc.x * out_w, 2), round((1.0 - ndc.y) * out_h, 2), bool(not behind and -0.15 <= ndc.x <= 1.15 and -0.15 <= ndc.y <= 1.15)]
        data["frames"][str(f)] = row
    scene.frame_start, scene.frame_end = orig_f0, orig_f1
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    Path(out_path).write_text(json.dumps(data))
