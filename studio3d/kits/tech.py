"""tech.py — Reusable hard-surface 3D assets for internet/tech explainer shots."""
from __future__ import annotations

import math
import random
from pathlib import Path

from PIL import Image, ImageDraw

from ..engine import core as C
from ..engine.hud import font as hud_font


# ---------------------------------------------------------------------------
# Materials palette (sampled from the reference videos)
# ---------------------------------------------------------------------------
def palette():
    return {
        "pcb": C.mat("PCB_Soldermask", "#0c4a3b", metallic=0.05, rough=0.34, coat=0.25),
        "chip": C.mat("IC_Charcoal", "#15181d", rough=0.38, coat=0.1),
        "silk": C.mat("Silkscreen_White", "#e8edf2", rough=0.5),
        "copper": C.mat("Copper_Metal", "#e8863c", metallic=1.0, rough=0.24),
        "gold": C.mat("Gold_Pads", "#f2c14e", metallic=1.0, rough=0.22),
        "trace_glow": C.mat("Trace_Glow", "#f5a742", metallic=0.1, rough=0.35, emission="#ffae45", emission_strength=1.8),
        "solder": C.mat("Solder_Tin", "#b8c0c8", metallic=0.95, rough=0.28),
        "tan_smd": C.mat("SMD_Ceramic", "#b89b72", rough=0.5),
        "alu": C.mat("Brushed_Aluminum", "#b9c1c9", metallic=0.9, rough=0.32, noise_bump=0.08, noise_scale=220),
        "steel": C.mat("Steel_Dark", "#2b3038", metallic=0.85, rough=0.35),
        "rack": C.mat("Rack_Black", "#12151a", metallic=0.55, rough=0.38),
        "blade": C.mat("Server_Blade", "#22272f", metallic=0.7, rough=0.32),
        "white_plastic": C.mat("Plastic_White", "#eceff2", rough=0.35, coat=0.2),
        "black_poly": C.mat("Polyethylene_Black", "#14171c", rough=0.42),
        "led_green": C.mat("LED_Green", "#30ff88", emission="#30ff88", emission_strength=5.0),
        "led_blue": C.mat("LED_Blue", "#38a8ff", emission="#38a8ff", emission_strength=5.0),
        "yellow": C.mat("Tray_Yellow", "#f2b705", metallic=0.15, rough=0.38),
        "fiber_yellow": C.mat("FiberCord_Yellow", "#f5c518", rough=0.35),
        "fiber_aqua": C.mat("FiberCord_Aqua", "#1fd1c4", rough=0.35),
        "fiber_orange": C.mat("FiberCord_Orange", "#f07d24", rough=0.35),
        "fiber_purple": C.mat("FiberCord_Purple", "#9b5de5", rough=0.35),
        "glass": C.mat("Glass_Clear", "#dff3ff", rough=0.08, transmission=0.92, ior=1.46),
        "battery": C.mat("Battery_Foil", "#1e2229", metallic=0.4, rough=0.42),
        "battery_label": C.mat("Battery_Label", "#f2f3f5", rough=0.55),
        "brick": C.mat("Brick_Red", "#8c3b30", rough=0.85, noise_bump=0.35, noise_scale=45),
        "mortar": C.mat("Mortar", "#c9c4bc", rough=0.9),
        "asphalt": C.mat("Asphalt", "#262b33", rough=0.85, noise_bump=0.25, noise_scale=80),
        "sidewalk": C.mat("Sidewalk", "#aeb4bc", rough=0.8),
        "sofa": C.mat("Sofa_Blue", "#3b6d99", rough=0.85, noise_bump=0.2, noise_scale=160),
        "leaf": C.mat("Tree_Leaf", "#2f7a35", rough=0.75),
        "trunk": C.mat("Tree_Trunk", "#5b4230", rough=0.85),
    }


# ---------------------------------------------------------------------------
# Screen UI textures generated with Pillow at crisp 2x resolution
# ---------------------------------------------------------------------------
_UI_CACHE = Path("work/ui_textures")


def screen_material(mode: str = "article") -> object:
    _UI_CACHE.mkdir(parents=True, exist_ok=True)
    path = _UI_CACHE / f"screen_{mode}.png"
    W, H = 516, 1080
    if not path.exists():
        im = Image.new("RGB", (W, H), (247, 248, 250))
        d = ImageDraw.Draw(im)
        fb = hud_font("Bold", 34)
        fs = hud_font("SemiBold", 22)
        fr = hud_font("Regular", 19)
        fm = hud_font("SemiBold", 30)
        if mode in ("article", "browser"):
            d.rectangle((0, 0, W, 88), fill=(247, 248, 250))
            d.text((28, 34), "9:41", font=fs, fill=(20, 22, 26))
            d.rounded_rectangle((168, 20, 348, 58), radius=18, fill=(12, 13, 16))
            if mode == "browser":
                d.rounded_rectangle((24, 96, W - 24, 152), radius=22, fill=(232, 235, 240))
                d.text((42, 112), "https://london-river.page", font=fr, fill=(40, 44, 52))
                y0 = 176
            else:
                y0 = 108
            # hero photo: Tower Bridge stylized
            d.rectangle((24, y0, W - 24, y0 + 280), fill=(154, 198, 232))
            d.rectangle((24, y0 + 190, W - 24, y0 + 280), fill=(52, 112, 158))
            d.rectangle((110, y0 + 70, 155, y0 + 210), fill=(210, 214, 220))
            d.rectangle((W - 155, y0 + 70, W - 110, y0 + 210), fill=(210, 214, 220))
            d.rectangle((100, y0 + 55, 165, y0 + 72), fill=(60, 70, 84))
            d.rectangle((W - 165, y0 + 55, W - 100, y0 + 72), fill=(60, 70, 84))
            d.rectangle((24, y0 + 175, W - 24, y0 + 192), fill=(42, 92, 140))
            d.line((155, y0 + 90, W // 2, y0 + 165), fill=(235, 238, 242), width=4)
            d.line((W - 155, y0 + 90, W // 2, y0 + 165), fill=(235, 238, 242), width=4)
            d.text((30, y0 + 12), "LIVE FEED", font=hud_font("Bold", 15), fill=(210, 35, 45))
            ty = y0 + 304
            for line in ("London, live", "from the river"):
                d.text((30, ty), line, font=fb, fill=(18, 20, 25))
                ty += 42
            d.text((30, ty + 8), "london-river.page", font=fr, fill=(40, 105, 200))
            if mode == "browser":
                # loading bar animates via emission strength / clip in 3D if needed
                d.rectangle((24, y0 - 6, int(W * 0.72), y0 - 2), fill=(35, 115, 230))
            ty += 58
            for row in range(10):
                wline = W - 60 if row % 3 != 2 else int(W * 0.62)
                d.rounded_rectangle((30, ty, wline, ty + 10), radius=4, fill=(212, 216, 223))
                ty += 26
        elif mode == "compose":
            d.rectangle((0, 0, W, 88), fill=(247, 248, 250))
            d.text((28, 34), "9:41", font=fs, fill=(20, 22, 26))
            d.rounded_rectangle((168, 20, 348, 58), radius=18, fill=(12, 13, 16))
            d.rounded_rectangle((60, 130, W - 30, 205), radius=28, fill=(36, 120, 240))
            d.text((84, 153), "Read latest stories", font=fs, fill=(255, 255, 255))
            d.rounded_rectangle((30, 250, W - 30, 580), radius=18, fill=(255, 255, 255), outline=(220, 224, 230), width=2)
            d.text((48, 275), "This is what it", font=fs, fill=(40, 44, 52))
            d.text((48, 304), "looks like right now", font=fs, fill=(40, 44, 52))
            d.rectangle((48, 350, W - 48, 480), fill=(154, 198, 232))
            d.text((48, 502), "London, live from the river", font=hud_font("SemiBold", 20), fill=(20, 22, 26))
            d.text((48, 532), "https://london-river.page", font=hud_font("Regular", 18), fill=(40, 105, 200))
            d.rounded_rectangle((30, H - 120, W - 30, H - 64), radius=24, fill=(236, 238, 242))
            d.text((52, H - 106), "Message", font=fr, fill=(140, 145, 155))
        elif mode == "secret":
            d.rectangle((0, 0, W, H), fill=(247, 248, 250))
            d.rounded_rectangle((24, 20, W - 24, 74), radius=22, fill=(232, 235, 240))
            d.text((40, 34), "https://london-river.page", font=fr, fill=(40, 44, 52))
            d.rounded_rectangle((40, 560, W - 40, 730), radius=22, fill=(18, 20, 25))
            d.text((68, 586), "Secret code", font=fs, fill=(240, 200, 80))
            d.text((68, 636), "7F3A 91C2", font=hud_font("Bold", 40), fill=(245, 215, 90))
        elif mode == "offline":
            d.rectangle((0, 0, W, H), fill=(14, 16, 22))
            cx, cy = W // 2, 390
            for r in (60, 105, 150):
                d.arc((cx - r, cy - r, cx + r, cy + r), 205, 335, fill=(245, 90, 95), width=10)
            d.line((cx - 120, cy - 110, cx + 120, cy + 20), fill=(245, 90, 95), width=10)
            d.text((W // 2 - 150, 510), "No internet", font=hud_font("Bold", 42), fill=(245, 90, 95))
            d.text((W // 2 - 125, 564), "connection", font=hud_font("Bold", 42), fill=(245, 90, 95))
            for i, t in enumerate(("Airplane mode", "Wi-Fi", "Mobile data")):
                d.text((48, 720 + i * 72), t, font=fs, fill=(225, 228, 234))
                d.ellipse((W - 90, 724 + i * 72, W - 68, 746 + i * 72), fill=(245, 90, 95))
        elif mode == "mom":
            d.rectangle((0, 0, W, H), fill=(16, 19, 26))
            d.text((W // 2 - 105, 220), "Mom", font=hud_font("SemiBold", 52), fill=(245, 247, 250))
            d.text((W // 2 - 125, 290), "mobile", font=fs, fill=(160, 168, 180))
            for y, col in ((790, (235, 70, 75)), (920, (50, 205, 105))):
                d.ellipse((W // 2 - 52, y - 52, W // 2 + 52, y + 52), fill=col)
                d.rounded_rectangle((W // 2 - 26, y - 10, W // 2 + 26, y + 10), radius=10, fill=(255, 255, 255))
        elif mode == "map_app":
            d.rectangle((0, 0, W, H), fill=(14, 18, 26))
            d.text((W // 2 - 110, 240), "NETWORK", font=fb, fill=(230, 234, 240))
            d.text((W // 2 - 115, 285), "Status & route", font=fs, fill=(150, 160, 175))
            for i in range(5):
                y = 380 + i * 90
                d.rounded_rectangle((36, y, W - 36, y + 66), radius=14, fill=(26, 32, 44))
                d.ellipse((54, y + 22, 76, y + 44), fill=(60, 220, 140) if i < 4 else (240, 170, 60))
        im.save(path)
    m = C.image_mat(f"Screen_{mode}", path.resolve(), rough=0.18, emission_strength=1.15)
    return m


def make_ui_quad(name: str, w: float, h: float, material, parent=None, loc=(0, 0, 0)):
    import bpy

    me = bpy.data.meshes.new(name)
    me.from_pydata([(-w / 2, -h / 2, 0), (w / 2, -h / 2, 0), (w / 2, h / 2, 0), (-w / 2, h / 2, 0)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new(name="UVMap")
    for i, co in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
        uv.data[i].uv = co
    me.materials.append(material)
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    obj.location = loc
    if parent:
        obj.parent = parent
    return obj


# ---------------------------------------------------------------------------
# Smartphone + exploded internals
# ---------------------------------------------------------------------------
def build_desk(with_paper: bool = True, with_cup: bool = True):
    P = palette()
    wood = C.mat("Desk_Wood", "#8b5a36", rough=0.42, coat=0.15)
    nt = wood.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = C.bpy.data.images.load(str((C.TEX_DIR / "hardwood2_diffuse.jpg").resolve()), check_existing=True)
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    C.box("DeskTop", (0, 0, -0.15), (22, 16, 0.3), wood, bevel=0.12)
    if with_paper:
        paper = C.mat("Newsprint", "#f1efe9", rough=0.85)
        p = C.box("Newspaper", (-3.2, -0.6, 0.02), (2.6, 3.6, 0.03), paper, bevel=0.01, rot=(0, 0, 0.28))
        ink = C.mat("PrintInk", "#555b64", rough=0.8)
        rng = random.Random(3)
        specs = []
        for col in range(3):
            for row in range(22):
                specs.append(((-0.95 + col * 0.68), (-1.5 + row * 0.13), 0.022, (0.54 * rng.uniform(0.8, 1.0), 0.018, 0.005), 0))
        # attach lines in local space of newspaper
        import bpy

        lines = C.batch_boxes("NewsLines", [((x, y, z), sc, mi) for x, y, z, sc, mi in specs], [ink])
        lines.parent = p
    if with_cup:
        ceramic = C.mat("Cup_White", "#f6f5f2", rough=0.22, coat=0.4)
        coffee = C.mat("Coffee", "#2b170c", rough=0.15, coat=0.5)
        C.cyl("Saucer", (2.9, 1.7, 0.04), 0.85, 0.07, ceramic)
        C.cyl("Cup", (2.9, 1.7, 0.36), 0.48, 0.62, ceramic)
        C.cyl("CoffeeSurface", (2.9, 1.7, 0.66), 0.42, 0.01, coffee, bevel=0)
        C.torus("CupHandle", (3.4, 1.7, 0.38), 0.2, 0.05, ceramic, rot=(math.pi / 2, 0, 0))


def build_phone(loc=(0, 0, 0.08), rot=(0, 0, 0.18), screen: str = "article", exploded: bool = False):
    P = palette()
    root = C.empty("PhoneRoot", loc)
    root.rotation_euler = rot
    W, H = 1.48, 3.05
    frame = C.mat("Phone_Titanium", "#9aa2ab", metallic=0.95, rough=0.28)
    C.box("PhoneBody", (0, 0, 0), (W, H, 0.16), frame, bevel=0.07, parent=root)
    C.box("PhoneBezel", (0, 0, 0.082), (W - 0.06, H - 0.06, 0.02), P["black_poly"], bevel=0.05, parent=root)
    scr_root = C.empty("PhoneScreenRoot", (0, 0, 0.095))
    scr_root.parent = root
    make_ui_quad("PhoneScreen", W - 0.13, H - 0.13, screen_material(screen), parent=scr_root)
    C.box("DynamicIsland", (0, H / 2 - 0.19, 0.003), (0.42, 0.10, 0.004), P["black_poly"], bevel=0.04, parent=scr_root)
    if not exploded:
        return root

    # Hide closed back & expose layered internals above the frame
    P["black_poly"]
    pcb_z = 0.22
    pcb = C.box("PhonePCB", (0, 0.35, pcb_z), (W - 0.14, H - 0.95, 0.05), P["pcb"], bevel=0.04, parent=root)
    # Battery below PCB (left/lower half)
    batt = C.box("PhoneBattery", (0.02, -0.78, pcb_z + 0.01), (W - 0.26, 1.18, 0.11), P["battery"], bevel=0.03, parent=root)
    C.box("BattLabel", (0.02, -0.78, pcb_z + 0.068), (W - 0.40, 0.82, 0.004), P["battery_label"], bevel=0.005, parent=root)
    C.text_obj("BattText", "Li-ion\n3.87 V  4,320 mAh\nRechargeable battery", (0.02, -0.78, pcb_z + 0.073), 0.085, P["chip"], parent=root)

    # Major ICs
    soc = C.box("SoC", (0.08, 0.42, pcb_z + 0.055), (0.46, 0.46, 0.06), P["chip"], bevel=0.015, parent=root)
    C.text_obj("SoC_Label", "SoC\nCPU GPU", (0.08, 0.42, pcb_z + 0.088), 0.085, P["silk"], weight="Bold", parent=root)
    modem = C.box("Modem5G", (-0.18, -0.16, pcb_z + 0.055), (0.42, 0.34, 0.06), P["chip"], bevel=0.015, parent=root)
    C.text_obj("Modem_Label", "5G\nMODEM", (-0.18, -0.16, pcb_z + 0.088), 0.075, P["silk"], weight="Bold", parent=root)
    rf = C.box("RF_Transceiver", (0.36, -0.16, pcb_z + 0.055), (0.28, 0.30, 0.06), P["chip"], bevel=0.012, parent=root)
    C.text_obj("RF_Label", "RF", (0.36, -0.16, pcb_z + 0.088), 0.085, P["silk"], weight="Bold", parent=root)
    for i, x in enumerate((-0.36, 0.36)):
        C.box(f"RAM_{i}", (x, 0.98, pcb_z + 0.055), (0.42, 0.32, 0.06), P["alu"], bevel=0.015, parent=root)
        C.text_obj(f"RAM_Label_{i}", "LPDDR5X\nRAM", (x, 0.98, pcb_z + 0.088), 0.062, P["chip"], weight="SemiBold", parent=root)
    # Camera block top-left
    C.box("CamBlock", (-0.33, 1.27, pcb_z + 0.07), (0.56, 0.30, 0.09), P["alu"], bevel=0.02, parent=root)
    for i in range(2):
        C.cyl(f"Lens_{i}", (-0.47 + i * 0.27, 1.27, pcb_z + 0.125), 0.10, 0.03, P["chip"], parent=root)
        C.cyl(f"LensGlass_{i}", (-0.47 + i * 0.27, 1.27, pcb_z + 0.142), 0.065, 0.005, P["led_blue"], parent=root)
    C.text_obj("Cam_Label", "CAM 48MP", (0.34, 1.27, pcb_z + 0.09), 0.065, P["chip"], weight="Bold", parent=root)
    C.box("CamShield", (0.34, 1.27, pcb_z + 0.055), (0.48, 0.28, 0.05), P["alu"], bevel=0.015, parent=root)

    # Copper heat pipes
    C.tube("HeatPipe_1", [(-0.52, 0.72, pcb_z + 0.12), (-0.12, 0.68, pcb_z + 0.12), (0.08, 0.42, pcb_z + 0.12), (0.46, 0.10, pcb_z + 0.12), (0.55, -0.42, pcb_z + 0.12)], 0.028, P["copper"], parent=root)
    C.tube("HeatPipe_2", [(-0.55, -0.05, pcb_z + 0.11), (-0.18, -0.16, pcb_z + 0.11), (0.15, -0.35, pcb_z + 0.11), (0.45, -0.48, pcb_z + 0.11)], 0.022, P["copper"], parent=root)

    # Golden glowing signal traces (packet highway)
    trace_paths = [
        [(-0.58, -0.62, pcb_z + 0.028), (-0.42, -0.40, pcb_z + 0.028), (-0.18, -0.16, pcb_z + 0.028), (0.08, 0.10, pcb_z + 0.028), (0.08, 0.42, pcb_z + 0.028), (0.08, 0.85, pcb_z + 0.028), (0.0, 1.42, pcb_z + 0.028)],
        [(-0.58, -0.56, pcb_z + 0.028), (-0.30, -0.34, pcb_z + 0.028), (0.36, -0.16, pcb_z + 0.028), (0.48, 0.25, pcb_z + 0.028), (0.36, 0.98, pcb_z + 0.028)],
        [(-0.55, -0.68, pcb_z + 0.028), (-0.36, -0.62, pcb_z + 0.028), (-0.36, 0.42, pcb_z + 0.028), (-0.36, 0.98, pcb_z + 0.028)],
    ]
    for i, pts in enumerate(trace_paths):
        for off in (-0.02, 0.0, 0.02):
            C.tube(f"Trace_{i}_{off}", [(x + off, y, z) for x, y, z in pts], 0.008, P["trace_glow"], parent=root)

    # Board edge connector (bottom)
    C.box("EdgeConnector", (0, -0.42, pcb_z + 0.04), (0.9, 0.12, 0.05), P["copper"], bevel=0.01, parent=root)

    # Hundreds of SMD components in ONE batched mesh (parented via transform)
    rng = random.Random(42)
    specs = []
    keepouts = [(0.08, 0.42, 0.32), (-0.18, -0.16, 0.30), (0.36, -0.16, 0.22), (-0.36, 0.98, 0.26), (0.36, 0.98, 0.26), (0.0, 1.27, 0.40)]
    for _ in range(190):
        x = rng.uniform(-0.60, 0.60)
        y = rng.uniform(-0.36, 1.38)
        if any(math.hypot(x - kx, y - ky) < kr for kx, ky, kr in keepouts):
            continue
        w = rng.choice((0.035, 0.05, 0.07))
        specs.append(((x, y, pcb_z + 0.04), (w, w * 0.55, 0.025), 0 if rng.random() < 0.6 else 1))
        specs.append(((x - w * 0.45, y, pcb_z + 0.04), (w * 0.22, w * 0.58, 0.026), 2))
        specs.append(((x + w * 0.45, y, pcb_z + 0.04), (w * 0.22, w * 0.58, 0.026), 2))
    smd = C.batch_boxes("SMD_Components", specs, [P["tan_smd"], P["chip"], P["solder"]])
    smd.parent = root
    return root


# ---------------------------------------------------------------------------
# Data packets ("glowing capsule cars" with header labels)
# ---------------------------------------------------------------------------
def build_packet(name: str = "Packet", payload: str = "GET river.page", header: str = "Your phone  →  London", color="#ff9d3c", with_light: bool = False):
    P = palette()
    root = C.empty(name, (0, 0, 0))
    body = C.mat(f"{name}_Body", "#fff1cf", rough=0.25, emission="#ffd27a", emission_strength=2.2)
    cap = C.mat(f"{name}_Cap", "#e0442e", metallic=0.2, rough=0.3, emission="#ff5a36", emission_strength=1.2)
    C.box(f"{name}_Core", (0, 0, 0), (0.34, 0.10, 0.055), body, bevel=0.025, parent=root)
    C.box(f"{name}_CapL", (-0.18, 0, 0), (0.045, 0.115, 0.065), cap, bevel=0.018, parent=root)
    C.box(f"{name}_CapR", (0.18, 0, 0), (0.045, 0.115, 0.065), cap, bevel=0.018, parent=root)
    C.box(f"{name}_Tag", (0, 0, 0.032), (0.22, 0.07, 0.008), body, bevel=0.004, parent=root)
    C.text_obj(f"{name}_Hdr", header, (0, 0.01, 0.039), 0.028, P["chip"], weight="Bold", extrude=0.0003, parent=root)
    if payload:
        C.text_obj(f"{name}_Pay", payload, (0, -0.022, 0.039), 0.019, P["chip"], weight="SemiBold", extrude=0.0003, parent=root)
    if with_light:
        C.point_light(f"{name}_Glow", (0, 0, 0.12), 3.0, (1.0, 0.65, 0.25), 0.15, parent=root)
    return root


def animate_packet_along(pkt, points, f0: int, f1: int, loop: int = 1):
    """Move packet through waypoints across [f0, f1] with smooth linear-ish pacing."""
    n = len(points)
    for i, p in enumerate(points):
        f = f0 + (f1 - f0) * i / max(1, n - 1)
        pkt.location = p
        pkt.keyframe_insert("location", frame=f)
        if i < n - 1:
            dx, dy = points[i + 1][0] - p[0], points[i + 1][1] - p[1]
            pkt.rotation_euler = (0, 0, math.atan2(dy, dx))
            pkt.keyframe_insert("rotation_euler", frame=f)
    for fc in C._iter_fcurves(pkt):
        for kp in fc.keyframe_points:
            kp.interpolation = "BEZIER"
            kp.handle_left_type = "AUTO_CLAMPED"
            kp.handle_right_type = "AUTO_CLAMPED"


# ---------------------------------------------------------------------------
# Earth globe with NASA day/night maps, clouds & glowing cable arcs
# ---------------------------------------------------------------------------
def latlon_to_vec(lat: float, lon: float, r: float):
    la, lo = math.radians(lat), math.radians(lon)
    # Texture equirectangular maps: lon=0 at +X? three.js earth maps align with (-cos, sin) convention
    return (r * math.cos(la) * math.cos(lo), r * math.cos(la) * math.sin(lo), r * math.sin(la))


def build_globe(radius: float = 5.0, night: bool = False, rot=(math.radians(18), 0, math.radians(-105))):
    root = C.empty("GlobeRoot", (0, 0, 0))
    root.rotation_euler = rot
    bpy = C.bpy
    m = C.bpy.data.materials.new("Earth_NASA")
    m.use_nodes = True
    m.cycles.emission_sampling = "NONE"
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = 0.55
    day = nt.nodes.new("ShaderNodeTexImage")
    day.image = bpy.data.images.load(str((C.TEX_DIR / "earth_day_clouds_2048.jpg").resolve()), check_existing=True)
    spec = nt.nodes.new("ShaderNodeTexImage")
    spec.image = bpy.data.images.load(str((C.TEX_DIR / "earth_specular_2048.jpg").resolve()), check_existing=True)
    spec.image.colorspace_settings.name = "Non-Color"
    night_tex = nt.nodes.new("ShaderNodeTexImage")
    night_tex.image = bpy.data.images.load(str((C.TEX_DIR / "earth_night_4096.jpg").resolve()), check_existing=True)
    if night:
        nt.links.new(day.outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(night_tex.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = 3.2
    else:
        nt.links.new(day.outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(night_tex.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = 0.0
    mapr = nt.nodes.new("ShaderNodeMapRange")
    mapr.inputs["To Min"].default_value = 0.78
    mapr.inputs["To Max"].default_value = 0.16
    nt.links.new(spec.outputs["Color"], mapr.inputs["Value"])
    nt.links.new(mapr.outputs["Result"], bsdf.inputs["Roughness"])
    C.sphere("Earth", (0, 0, 0), radius, m, segments=48, rings=24, parent=root)

    # Cloud shell with alpha from NASA cloud PNG
    cm = C.bpy.data.materials.new("Earth_Clouds")
    cm.use_nodes = True
    cnt = cm.node_tree
    cbsdf = cnt.nodes.get("Principled BSDF")
    ctex = cnt.nodes.new("ShaderNodeTexImage")
    ctex.image = bpy.data.images.load(str((C.TEX_DIR / "earth_clouds_1024.png").resolve()), check_existing=True)
    cnt.links.new(ctex.outputs["Color"], cbsdf.inputs["Base Color"])
    if False:
        cnt.links.new(ctex.outputs["Alpha"], cbsdf.inputs["Alpha"])
        cbsdf.inputs["Roughness"].default_value = 0.9
        cm.surface_render_method = "DITHERED"
        cl = C.sphere("Clouds", (0, 0, 0), radius * 1.008, cm, segments=48, rings=24, parent=root)
        cl.visible_shadow = False

    # Subtle atmosphere rim (backface-ish fresnel emission shell)
    atm = C.bpy.data.materials.new("Atmosphere_Rim")
    atm.use_nodes = True
    ant = atm.node_tree
    ant.nodes.clear()
    out = ant.nodes.new("ShaderNodeOutputMaterial")
    mix = ant.nodes.new("ShaderNodeMixShader")
    trans = ant.nodes.new("ShaderNodeBsdfTransparent")
    em = ant.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = C.hex_rgba("#3d8bff")
    em.inputs["Strength"].default_value = 0.85 if not night else 0.55
    lw = ant.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.18
    ramp = ant.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.72
    ramp.color_ramp.elements[0].color = (0, 0, 0, 1)
    ramp.color_ramp.elements[1].position = 0.98
    ramp.color_ramp.elements[1].color = (1, 1, 1, 1)
    ant.links.new(lw.outputs["Facing"], ramp.inputs[0])
    ant.links.new(ramp.outputs[0], mix.inputs[0])
    ant.links.new(trans.outputs[0], mix.inputs[1])
    ant.links.new(em.outputs[0], mix.inputs[2])
    ant.links.new(mix.outputs[0], out.inputs[0])
    atm.surface_render_method = "DITHERED"
    atm.cycles.emission_sampling = "NONE"
    at = C.sphere("Atmosphere", (0, 0, 0), radius * 1.025, atm, segments=40, rings=20, parent=root)
    at.visible_shadow = False
    return root


CITIES = {
    "New York": (40.71, -74.0),
    "New Jersey": (40.2, -74.3),
    "London": (51.5, -0.12),
    "Ireland": (53.3, -8.0),
    "Canada": (52.0, -63.0),
    "Lagos": (6.5, 3.4),
    "Cape Town": (-33.9, 18.4),
    "Sao Paulo": (-23.55, -46.63),
    "Mumbai": (19.07, 72.88),
    "Singapore": (1.35, 103.82),
    "Tokyo": (35.68, 139.69),
    "Sydney": (-33.87, 151.21),
    "Fiji": (-18.14, 178.44),
    "Tonga": (-21.18, -175.2),
    "Los Angeles": (34.05, -118.24),
    "Frankfurt": (50.11, 8.68),
    "Marseille": (43.3, 5.37),
    "Mombasa": (-4.04, 39.66),
    "Cairo": (30.04, 31.24),
    "Durban": (-29.86, 31.02),
    "Port Sudan": (19.62, 37.22),
    "Perth": (-31.95, 115.86),
    "Seattle": (47.61, -122.33),
    "Miami": (25.76, -80.19),
    "Virginia": (37.4, -76.3),
}


def add_cable_arc(globe_root, radius: float, city_a: str, city_b: str, material=None, lift: float = 1.06, thickness: float = 0.014, steps: int = 24):
    if material is None:
        material = C.mat("CableArc_Orange", "#f28a3c", rough=0.35, emission="#ff8c38", emission_strength=2.4)
    a = C.Vector(latlon_to_vec(*CITIES[city_a], 1.0))
    b = C.Vector(latlon_to_vec(*CITIES[city_b], 1.0))
    pts = []
    for i in range(steps + 1):
        t = i / steps
        v = a.lerp(b, t)
        if v.length < 1e-6:
            v = a.copy()
        v.normalize()
        bump = math.sin(math.pi * t) * (lift - 1.0) + 1.003
        pts.append(v * (radius * bump))
    return C.tube(f"Arc_{city_a}_{city_b}", pts, thickness, material, parent=globe_root)


# ---------------------------------------------------------------------------
# Home WiFi router + living room + brick wall
# ---------------------------------------------------------------------------
def build_wifi_router(loc=(0, 0, 0)):
    P = palette()
    root = C.empty("WiFiRouter", loc)
    C.box("RouterBody", (0, 0, 0.12), (0.95, 0.58, 0.16), P["white_plastic"], bevel=0.06, parent=root)
    for i, x in enumerate((-0.36, -0.12, 0.12, 0.36)):
        C.cyl(f"Antenna_{i}", (x, 0.24, 0.58), 0.025, 0.85, P["white_plastic"], rot=(0.18, (-1) ** i * 0.18, 0), bevel=0.01, parent=root)
    for i in range(4):
        C.box(f"RouterLED_{i}", (-0.24 + i * 0.16, -0.292, 0.12), (0.05, 0.01, 0.02), P["led_green"] if i < 3 else P["led_blue"], bevel=0.003, parent=root)
    return root


def build_living_room():
    P = palette()
    wood = C.mat("Floor_Wood", "#8a603c", rough=0.5, noise_bump=0.15, noise_scale=30)
    C.box("Floor", (0, 0, -0.1), (12, 10, 0.2), wood, bevel=0)
    C.box("BackWallMortar", (0, 4.0, 2.5), (12, 0.25, 5.2), P["mortar"], bevel=0)
    # brick relief via batched boxes
    specs = []
    for r in range(18):
        for c in range(26):
            x = -5.9 + c * 0.47 + (0.235 if r % 2 else 0)
            if x > 5.9:
                continue
            specs.append(((x, 3.86, 0.14 + r * 0.28), (0.44, 0.04, 0.25), 0))
    C.batch_boxes("BrickWall", specs, [P["brick"]])
    C.box("RightWall", (6.0, 0, 2.5), (0.2, 8, 5.2), C.mat("Wall_Cream", "#e5dfd3", rough=0.85), bevel=0)
    # window frame on back wall
    C.box("WindowGlass", (3.2, 3.80, 2.8), (2.2, 0.03, 2.0), C.mat("Window_Day", "#bfe0f7", emission="#d6ecff", emission_strength=1.2), bevel=0.01)
    for x in (2.1, 3.2, 4.3):
        C.box(f"WinV_{x}", (x, 3.77, 2.8), (0.06, 0.06, 2.06), P["white_plastic"], bevel=0.01)
    C.box("WinH", (3.2, 3.77, 2.8), (2.26, 0.06, 0.06), P["white_plastic"], bevel=0.01)
    # Sofa
    C.box("SofaBase", (-1.4, 0.6, 0.35), (3.0, 1.2, 0.5), P["sofa"], bevel=0.14)
    C.box("SofaBack", (-1.4, 1.1, 0.9), (3.0, 0.3, 0.9), P["sofa"], bevel=0.12)
    for sx in (-2.8, 0.0):
        C.box(f"SofaArm_{sx}", (sx, 0.6, 0.65), (0.3, 1.2, 0.65), P["sofa"], bevel=0.12)
    # Coffee table + rug
    C.box("Rug", (-1.0, -1.2, 0.015), (4.2, 2.4, 0.03), C.mat("Rug_Red", "#7e2a24", rough=0.95), bevel=0.02)
    C.box("CoffeeTable", (-1.2, -1.2, 0.42), (1.8, 0.95, 0.08), wood, bevel=0.04)
    # Side table + router against brick wall
    C.box("SideTable", (-4.2, 3.0, 0.8), (1.6, 0.8, 0.08), wood, bevel=0.03)
    for lx in (-4.85, -3.55):
        C.box(f"TableLeg_{lx}", (lx, 3.0, 0.4), (0.08, 0.6, 0.8), wood, bevel=0.01)
    r = build_wifi_router((-4.2, 3.0, 0.85))
    # TV cable conduit in brick wall
    coax = C.cyl("TV_Cable_Pipe", (-2.6, 3.70, 1.6), 0.06, 0.35, P["black_poly"], rot=(math.pi / 2, 0, 0))
    return r, coax


# ---------------------------------------------------------------------------
# Cell tower + stylized city + home ISP street
# ---------------------------------------------------------------------------
def build_cell_tower(loc=(0, 0, 0)):
    P = palette()
    root = C.empty("CellTower", loc)
    C.box("TowerBase", (0, 0, 0.25), (2.4, 2.0, 0.5), P["sidewalk"], bevel=0.05, parent=root)
    for x in (-0.7, 0.7):
        C.box(f"Cabinet_{x}", (x, 0.3, 1.1), (0.8, 0.9, 1.7), P["alu"], bevel=0.04, parent=root)
    C.cyl("TowerMast", (0, -0.3, 3.2), 0.12, 5.6, P["alu"], parent=root)
    for i, ang in enumerate((0, 2.094, 4.188)):
        ax, ay = 0.45 * math.cos(ang), -0.3 + 0.45 * math.sin(ang)
        panel = C.box(f"SectorPanel_{i}", (ax, ay, 5.6), (0.28, 0.14, 1.5), P["white_plastic"], bevel=0.03, parent=root)
        panel.rotation_euler.z = ang + math.pi / 2
    return root


def build_city(nx: int = 14, ny: int = 14, seed: int = 11):
    P = palette()
    rng = random.Random(seed)
    C.box("CityGround", (0, 0, -0.2), (nx * 4.5 + 6, ny * 4.5 + 6, 0.4), P["asphalt"], bevel=0)
    mats = [
        C.mat("Bldg_WarmGray", "#9aa0a6", rough=0.75),
        C.mat("Bldg_Light", "#c9cdd2", rough=0.7),
        C.mat("Bldg_Brick", "#8f5644", rough=0.8),
        C.mat("Bldg_Slate", "#6e7885", rough=0.65),
        C.mat("Bldg_Roof", "#545b64", rough=0.7),
    ]
    specs = []
    roofs = []
    for ix in range(nx):
        for iy in range(ny):
            cx, cy = (ix - nx / 2) * 4.5, (iy - ny / 2) * 4.5
            C.box(f"Sidewalk_{ix}_{iy}", (cx, cy, 0.04), (3.4, 3.4, 0.12), P["sidewalk"], bevel=0.01)
            if rng.random() < 0.12:
                continue
            for bx in (-0.75, 0.75):
                for by in (-0.75, 0.75):
                    if rng.random() < 0.15:
                        continue
                    h = rng.uniform(0.8, 5.5) * (1.4 if abs(ix - nx / 2) < 3 and abs(iy - ny / 2) < 3 else 1.0)
                    w, d = rng.uniform(1.0, 1.45), rng.uniform(1.0, 1.45)
                    mi = rng.randrange(4)
                    x, y = cx + bx, cy + by
                    specs.append(((x, y, h / 2 + 0.1), (w, d, h), mi))
                    specs.append(((x, y, h + 0.14), (w * 0.85, d * 0.85, 0.08), 4))
                    roofs.append((x, y, h + 0.2))
    C.batch_boxes("CityBuildings", specs, mats)
    return roofs


# ---------------------------------------------------------------------------
# Server racks, cold aisle, pull-out server tray, ISP sorting office
# ---------------------------------------------------------------------------
def build_server_tray(loc=(0, 0, 0), opened: bool = True):
    P = palette()
    root = C.empty("ServerTray", loc)
    C.box("TrayChassis", (0, 0, 0.0), (1.1, 2.0, 0.14), P["alu"], bevel=0.02, parent=root)
    board = C.box("ServerPCB", (0, 0.05, 0.08), (1.02, 1.82, 0.03), P["pcb"], bevel=0.01, parent=root)
    # Dual CPUs + finned heatsinks
    cpu_objs = []
    for i, y in enumerate((0.35, -0.15)):
        C.box(f"CPU_{i}", (0.05, y, 0.11), (0.34, 0.34, 0.03), P["gold"], bevel=0.01, parent=root)
        C.box(f"HeatsinkBase_{i}", (0.05, y, 0.15), (0.38, 0.38, 0.05), P["alu"], bevel=0.01, parent=root)
        fins = [((0.05 - 0.17 + k * 0.034, y, 0.27), (0.012, 0.38, 0.22), 0) for k in range(11)]
        fin_obj = C.batch_boxes(f"HeatsinkFins_{i}", fins, [P["alu"]])
        fin_obj.parent = root
        cpu_objs.append((0.05, y, 0.38))
    # 8 DIMM slots along left side
    mem_specs = []
    for i in range(8):
        x = -0.42 + i * 0.055
        C.box(f"DIMM_{i}", (x, 0.10, 0.22), (0.018, 0.95, 0.22), P["pcb"], bevel=0.003, parent=root)
        for k in range(6):
            mem_specs.append(((x - 0.012, -0.28 + k * 0.15, 0.22), (0.008, 0.11, 0.15), 0))
    chips = C.batch_boxes("DIMM_Chips", mem_specs, [P["chip"]])
    chips.parent = root
    # Rear fan wall (6 fans)
    fans = []
    for i in range(6):
        x = -0.40 + i * 0.16
        C.box(f"FanFrame_{i}", (x, -0.68, 0.20), (0.15, 0.15, 0.18), P["chip"], bevel=0.015, parent=root)
        C.cyl(f"FanHub_{i}", (x, -0.68, 0.30), 0.045, 0.02, P["led_green"], parent=root)
        lbl = C.text_obj(f"FanLbl_{i}", "FAN", (x, -0.68, 0.315), 0.032, P["silk"], weight="Bold", parent=root)
        fans.append(lbl)
    # Front storage bays
    for i in range(4):
        C.box(f"SSD_{i}", (-0.30 + i * 0.20, 0.86, 0.16), (0.18, 0.22, 0.12), P["steel"], bevel=0.01, parent=root)
    # Optical transceiver / light detector at front-right
    det = C.box("LightDetector", (0.36, 0.66, 0.16), (0.22, 0.24, 0.08), P["gold"], bevel=0.01, parent=root)
    C.cyl("PhotoDiode", (0.36, 0.66, 0.22), 0.045, 0.03, C.mat("DiodeGlow", "#8be9ff", emission="#8be9ff", emission_strength=3.5), parent=root)
    lid = C.box("ServerLid", (0, 0, 0.45 if opened else 0.33), (1.12, 2.02, 0.03), P["alu"], bevel=0.015, parent=root)
    return root, lid, {"cpu": cpu_objs[0], "mem": (-0.25, 0.1, 0.35), "storage": (0.0, 0.86, 0.26), "detector": (0.36, 0.66, 0.28), "fan": (0.0, -0.68, 0.35)}


def build_server_rack(loc=(0, 0, 0), name: str = "Rack", highlight_u: int | None = None):
    P = palette()
    root = C.empty(name, loc)
    W, D, H = 1.3, 2.2, 4.6
    C.box(f"{name}_Back", (0, D / 2, H / 2), (W, 0.06, H), P["rack"], bevel=0.01, parent=root)
    for x in (-W / 2, W / 2):
        C.box(f"{name}_Side_{x}", (x, 0, H / 2), (0.06, D, H), P["rack"], bevel=0.01, parent=root)
    C.box(f"{name}_Top", (0, 0, H), (W, D, 0.08), P["rack"], bevel=0.01, parent=root)
    specs = []
    leds = []
    for u in range(18):
        z = 0.22 + u * 0.245
        mi = 1 if (highlight_u is not None and u == highlight_u) else 0
        specs.append(((0, -0.02, z), (W - 0.12, D - 0.12, 0.21), mi))
        for k in range(4):
            leds.append(((W / 2 - 0.16 - k * 0.07, -D / 2 + 0.04, z), (0.03, 0.02, 0.025), 0 if (u + k) % 3 else 1))
    C.batch_boxes(f"{name}_Blades", specs, [P["blade"], C.mat("Blade_Highlight", "#7c2330", metallic=0.5, rough=0.35, emission="#d9384e", emission_strength=0.5)]).parent = root
    C.batch_boxes(f"{name}_LEDs", leds, [P["led_green"], P["led_blue"]]).parent = root
    # yellow fiber patch bundle inside front
    for k in range(6):
        x = -0.45 + k * 0.18
        C.tube(f"{name}_Patch_{k}", [(x, -D / 2 - 0.02, 4.1), (x + 0.05, -D / 2 - 0.06, 2.4), (x * 0.7, -D / 2 - 0.03, 0.8)], 0.018, P["fiber_yellow"], parent=root)
    return root


# ---------------------------------------------------------------------------
# Reference-matched additions: Manhattan PCB highway, clouds, x-ray, satellite,
# HTTPS monitor card, video wall, coax/fiber wall conduits, laser module
# ---------------------------------------------------------------------------
def build_pcb_highway(phone_root, pcb_z: float = 0.22):
    """Wide glowing orange Manhattan bus routing AROUND chips (reference Part 1 57-95s)."""
    P = palette()
    bus_mat = C.mat("PCB_Bus_Glow", "#e8781c", rough=0.35, emission="#ff8c24", emission_strength=0.85)
    bus_edge = C.mat("PCB_Bus_Edge", "#ffd27a", rough=0.3, emission="#ffd27a", emission_strength=1.4)
    pts = [
        (-0.52, -0.40, pcb_z + 0.14),
        (-0.52, 0.12, pcb_z + 0.14),
        (-0.12, 0.18, pcb_z + 0.14),
        (0.42, 0.18, pcb_z + 0.14),
        (0.54, 0.30, pcb_z + 0.14),
        (0.54, 0.74, pcb_z + 0.14),
        (0.10, 0.80, pcb_z + 0.14),
        (-0.02, 0.92, pcb_z + 0.14),
        (-0.02, 1.44, pcb_z + 0.14),
    ]
    for i in range(len(pts) - 1):
        x0, y0, z0 = pts[i]
        x1, y1, z1 = pts[i + 1]
        mx, my, mz = (x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2
        w = abs(x1 - x0) + 0.11
        d = abs(y1 - y0) + 0.11
        C.box(f"BusSeg_{i}", (mx, my, mz), (max(w, 0.11), max(d, 0.11), 0.018), bus_mat, bevel=0.008, parent=phone_root)
        C.sphere(f"BusJoint_{i}", (x0, y0, z0), 0.055, bus_mat, scale=(1, 1, 0.18), segments=12, rings=6, parent=phone_root)
    # thin bright center guide line
    C.tube("BusCenterLine", pts, 0.010, bus_edge, resolution=1, parent=phone_root)
    return [(x, y, z + 0.045) for x, y, z in pts]


def build_packet_card(name: str, line1: str, line2: str, scale: float = 1.0):
    """Chunky reference packet: cream glowing payload slab + red end caps + bold header."""
    P = palette()
    root = C.empty(name, (0, 0, 0))
    root.scale = (scale, scale, scale)
    body = C.mat(f"{name}_Cream", "#fff3d6", rough=0.3, emission="#ffe4a8", emission_strength=1.6)
    cap = C.mat(f"{name}_RedCap", "#e24a2a", rough=0.32, emission="#ff5a30", emission_strength=1.1)
    C.box(f"{name}_Slab", (0, 0, 0), (0.48, 0.20, 0.05), body, bevel=0.015, parent=root)
    for sx in (-0.225, 0.225):
        C.box(f"{name}_Cap_{sx}", (sx, 0, 0), (0.035, 0.175, 0.058), cap, bevel=0.01, parent=root)
    C.text_obj(f"{name}_L1", line1, (0, 0.040, 0.028), 0.046, P["chip"], weight="Bold", extrude=0.0002, parent=root)
    if line2:
        C.text_obj(f"{name}_L2", line2, (0, -0.036, 0.028), 0.042, P["chip"], weight="Bold", extrude=0.0002, parent=root)
    return root


def xray_mat(name: str = "XRay_Blue", color: str = "#7fb6e8", alpha: float = 0.22):
    return C.mat(name, color, rough=0.25, alpha=alpha, coat=0.2)


def build_clouds(count: int = 9, spread=(50, 24), height=(9.0, 13.0), seed: int = 8):
    P = subsea_cloud_mat()
    rng = random.Random(seed)
    root = C.empty("CloudLayer", (0, 0, 0))
    for i in range(count):
        cx = rng.uniform(-spread[0] / 2, spread[0] / 2)
        cy = rng.uniform(2.0, spread[1])
        cz = rng.uniform(*height)
        cl = C.empty(f"Cloud_{i}", (cx, cy, cz))
        cl.parent = root
        s = rng.uniform(1.2, 2.4)
        for k in range(4):
            C.sphere(
                f"Puff_{i}_{k}",
                ((k - 1.5) * 0.9 * s, rng.uniform(-0.2, 0.2) * s, (0.25 if k in (1, 2) else 0.0) * s),
                (1.05 if k in (1, 2) else 0.75) * s,
                P, scale=(1.2, 0.85, 0.65), segments=12, rings=8, parent=cl,
            )
    return root


def subsea_cloud_mat():
    return C.mat("Cloud_White", "#f5f8fc", rough=0.95)


def build_satellite(loc=(0, 0, 0), scale: float = 1.0):
    P = palette()
    root = C.empty("Satellite", loc)
    root.scale = (scale, scale, scale)
    foil = C.mat("Sat_GoldFoil", "#d9a441", metallic=0.85, rough=0.35)
    panel = C.mat("Sat_SolarPanel", "#163a7a", metallic=0.6, rough=0.25, coat=0.5)
    C.box("SatBus", (0, 0, 0), (0.7, 0.7, 0.9), foil, bevel=0.04, parent=root)
    for sx in (-1.9, 1.9):
        C.box(f"SatWing_{sx}", (sx, 0, 0), (2.8, 0.06, 0.9), panel, bevel=0.01, parent=root)
        C.box(f"SatBoom_{sx}", (sx * 0.28, 0, 0), (0.6, 0.05, 0.05), P["alu"], bevel=0.01, parent=root)
        for k in range(4):
            C.box(f"SatGrid_{sx}_{k}", (sx - 1.05 + k * 0.7, -0.035, 0), (0.02, 0.01, 0.88), P["alu"], bevel=0, parent=root)
    # white parabolic dish
    import math as _m
    C.cyl("SatDish", (0, -0.45, -0.2), 0.34, 0.06, P["ship_white"] if "ship_white" in P else P["white_plastic"], rot=(_m.pi / 2, 0, 0), parent=root)
    C.cyl("SatFeed", (0, -0.65, -0.2), 0.03, 0.35, P["alu"], rot=(_m.pi / 2, 0, 0), parent=root)
    return root


def monitor_material():
    _UI_CACHE.mkdir(parents=True, exist_ok=True)
    path = _UI_CACHE / "monitor_https.png"
    if not path.exists():
        W, H = 900, 480
        im = Image.new("RGB", (W, H), (245, 246, 249))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((6, 6, W - 6, H - 6), radius=18, fill=(245, 246, 249), outline=(190, 196, 206), width=4)
        d.text((32, 22), "Internet provider / network monitor", font=hud_font("Bold", 26), fill=(30, 34, 42))
        d.rounded_rectangle((28, 72, W - 28, 168), radius=10, fill=(232, 248, 238), outline=(60, 180, 105), width=2)
        d.text((48, 86), "From:  198.51.100.24   (your phone)", font=hud_font("SemiBold", 24), fill=(24, 90, 48))
        d.text((48, 122), "To:    203.0.113.7     (London server)", font=hud_font("SemiBold", 24), fill=(24, 90, 48))
        d.text((W - 88, 96), "OK", font=hud_font("Bold", 34), fill=(30, 160, 80))
        d.text((32, 190), "Payload (HTTPS encrypted):", font=hud_font("SemiBold", 22), fill=(60, 66, 78))
        hex_lines = [
            "9C 7F A6 31 F0 2B 81 E4 55 D3 0A 7E 19 B8 42 C1",
            "3D E8 90 17 6A F2 4C 08 B1 77 A0 5E 29 D4 63 F8",
            "11 AC 40 92 E7 3B 08 FE 62 18 C9 A4 70 D2 35 89",
        ]
        for i, ln in enumerate(hex_lines):
            d.text((44, 226 + i * 32), ln, font=hud_font("Regular", 22), fill=(70, 76, 88))
        d.rounded_rectangle((28, 350, W - 28, 436), radius=10, fill=(254, 236, 236), outline=(220, 60, 60), width=2)
        d.text((52, 372), "X  Can't read it or change it", font=hud_font("Bold", 28), fill=(200, 40, 45))
        im.save(path)
    return C.image_mat("Monitor_HTTPS", path.resolve(), rough=0.25, emission_strength=0.8)


def build_video_wall(cols: int = 18, rows: int = 10, loc=(0, 0, 0)):
    import random as _r
    rng = _r.Random(21)
    root = C.empty("VideoWall", loc)
    W, H = cols * 0.64 + 0.2, rows * 0.40 + 0.2
    C.box("WallBack", (0, 0, -0.04), (W, 0.08, H), C.mat("WallDark", "#0d1016", rough=0.5), bevel=0.02, rot=(math.pi / 2, 0, 0), parent=root)
    specs = []
    mats = [C.mat(f"Thumb_{i}", f"#{rng.randint(60,255):02x}{rng.randint(60,255):02x}{rng.randint(60,255):02x}", rough=0.4, emission_strength=0.0) for i in range(24)]
    for m in mats:
        bsdf = m.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Emission Color"].default_value = bsdf.inputs["Base Color"].default_value
        bsdf.inputs["Emission Strength"].default_value = 0.55
        try:
            m.cycles.emission_sampling = "NONE"
        except Exception:
            pass
    # batch_boxes in XZ plane (thin Y)
    for r in range(rows):
        for c in range(cols):
            x = (c - (cols - 1) / 2) * 0.64
            z = (r - (rows - 1) / 2) * 0.40
            specs.append(((x, -0.02, z), (0.58, 0.04, 0.34), rng.randrange(len(mats))))
    C.batch_boxes("Thumbnails", specs, mats).parent = root
    return root


def build_laser_module(loc=(0, 0, 0)):
    P = palette()
    root = C.empty("LaserModule", loc)
    C.box("LaserBench", (0, 0, -0.06), (2.4, 1.2, 0.12), P["steel"], bevel=0.03, parent=root)
    C.box("LaserBlueBox", (-0.4, 0, 0.20), (0.95, 0.55, 0.40), C.mat("Laser_AnodizedBlue", "#2456b8", metallic=0.6, rough=0.3), bevel=0.04, parent=root)
    C.cyl("LaserLens", (0.12, 0, 0.22), 0.09, 0.12, P["gold"], rot=(0, math.pi / 2, 0), parent=root)
    beam = C.mat("LaserBeam", "#fff1a8", emission="#ffd76a", emission_strength=6.0)
    C.tube("LaserBeamOut", [(0.18, 0, 0.22), (3.5, 0, 0.22)], 0.022, beam, parent=root)
    return root, (0.0, 0.0, 0.45)
