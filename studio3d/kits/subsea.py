"""subsea.py — Submarine cable, fiber optics, repeaters, ships, hazards & data centers."""
from __future__ import annotations

import math
import random

from ..engine import core as C
from .tech import palette


def subsea_palette():
    P = palette()
    P.update(
        {
            "sand": C.mat("Seabed_Sand", "#d9c49a", rough=0.92, noise_bump=0.35, noise_scale=35),
            "sand_wet": C.mat("Sand_Wet", "#c4ad82", rough=0.85, noise_bump=0.3, noise_scale=40),
            "strata1": C.mat("Strata_Ochre", "#b89968", rough=0.9, noise_bump=0.2, noise_scale=18),
            "strata2": C.mat("Strata_Tan", "#cbb284", rough=0.9, noise_bump=0.2, noise_scale=22),
            "strata3": C.mat("Strata_Brown", "#9c8058", rough=0.9, noise_bump=0.25, noise_scale=20),
            "rock": C.mat("Seabed_Rock", "#8d8a82", rough=0.85, noise_bump=0.4, noise_scale=15),
            "water": C.mat("Ocean_Surface", "#1b86c8", rough=0.16, metallic=0.10, coat=0.3, alpha=0.18, noise_bump=0.08, noise_scale=8),
            "water_side": C.mat("Ocean_Cutaway_Tint", "#2aa5e8", rough=0.2, alpha=0.28),
            "foam": C.mat("Sea_Foam", "#e8f6ff", rough=0.6, emission="#d8f0ff", emission_strength=0.25),
            "hull_navy": C.mat("Ship_Hull_Navy", "#17263f", metallic=0.35, rough=0.38),
            "hull_red": C.mat("Ship_Hull_Red", "#8f2420", metallic=0.3, rough=0.45),
            "ship_white": C.mat("Ship_Superstructure", "#f0f2f4", metallic=0.1, rough=0.4),
            "crane_orange": C.mat("Crane_Orange", "#e8721c", metallic=0.25, rough=0.38),
            "rov_yellow": C.mat("ROV_Yellow", "#f0b400", metallic=0.25, rough=0.36),
            "grass": C.mat("Island_Grass", "#3c7d2c", rough=0.85, noise_bump=0.2, noise_scale=25),
            "lava_rock": C.mat("Volcanic_Rock", "#2b2724", rough=0.9, noise_bump=0.4, noise_scale=20),
            "ash": C.mat("Volcanic_Ash", "#2a2826", rough=0.95, noise_bump=0.3, noise_scale=8),
            "ash_light": C.mat("Steam_White", "#d8dde2", rough=0.95),
            "mudflow": C.mat("Turbidity_Sediment", "#7d6b50", rough=0.95, noise_bump=0.4, noise_scale=12),
            "erbium": C.mat("Erbium_Fiber_Red", "#d6453a", rough=0.32, coat=0.3, emission="#ff4b3a", emission_strength=0.6),
            "laser_red": C.mat("Laser_Pulse_Red", "#ff5038", emission="#ff4028", emission_strength=6.0),
            "ray_gold": C.mat("TIR_Ray_Gold", "#fff2b0", emission="#ffd76a", emission_strength=6.0),
            "cladding": C.mat("Fiber_Cladding", "#d4ecff", rough=0.25, coat=0.3, alpha=0.28),
            "core": C.mat("Fiber_Core", "#e8f7ff", rough=0.2, coat=0.3, alpha=0.18),
            "gel": C.mat("WaterBlocking_Gel", "#d9f2ff", rough=0.28, coat=0.35),
            "pin_red": C.mat("Marker_Pin_Red", "#e8505b", rough=0.4, emission="#e8505b", emission_strength=0.4),
            "hose_green": C.mat("GardenHose_Green", "#2f9e44", rough=0.42, coat=0.2),
            "brass": C.mat("Brass_Fitting", "#c9a44c", metallic=1.0, rough=0.28),
            "shark": C.mat("Shark_Skin", "#5b6b7a", rough=0.55),
            "phosphor": C.mat("CRT_Phosphor", "#06180c", rough=0.2, coat=0.4),
            "crt_text": C.mat("CRT_Green_Text", "#45ff7a", emission="#45ff7a", emission_strength=3.5),
        }
    )
    return P


FIBER_COLORS = ["#e63946", "#2a9d8f", "#e9c46a", "#457b9d", "#9b5de5", "#f3722c", "#43aa8b", "#f15bb5"]


# ---------------------------------------------------------------------------
# Seabed cutaway block with stratified cross-section + turquoise ocean
# ---------------------------------------------------------------------------
def build_seabed_cutaway(length: float = 36.0, width: float = 16.0, depth: float = 5.0, water_depth: float = 6.0, beach: bool = True, seed: int = 5):
    P = subsea_palette()
    root = C.empty("SeabedRoot", (0, 0, 0))
    strata_mats = [P["strata1"], P["strata2"], P["strata3"], P["strata2"]]
    n_layers = 6
    for i in range(n_layers):
        z_top = -i * (depth / n_layers)
        h = depth / n_layers + 0.01
        C.box(f"Strata_{i}", (0, 0, z_top - h / 2), (length, width, h), strata_mats[i % len(strata_mats)], bevel=0.02, parent=root)
    C.box("SandTop", (0, 0, 0.04), (length, width, 0.12), P["sand"], bevel=0.02, parent=root)

    # Continental slope at far end: stepped descending strata
    for step in range(7):
        x = length / 2 + 1.6 + step * 2.6
        z = -step * (water_depth / 5.5)
        for i in range(4):
            C.box(f"Slope_{step}_{i}", (x, 0, z - i * 1.2 - 0.6), (2.7, width, 1.22), strata_mats[(step + i) % 4], bevel=0.03, parent=root)
        C.box(f"SlopeSand_{step}", (x, 0, z + 0.03), (2.7, width, 0.1), P["sand_wet"], bevel=0.02, parent=root)

    # Pebbles & rocks scattered on sand (low poly ico spheres)
    rng = random.Random(seed)
    for k in range(28):
        x = rng.uniform(-length / 2 + 1, length / 2 + 12)
        y = rng.uniform(-width / 2 + 0.5, width / 2 - 0.5)
        r = rng.uniform(0.08, 0.32)
        C.sphere(f"Pebble_{k}", (x, y, 0.10 + r * 0.3), r, P["rock"], scale=(1.3, 1.0, 0.65), segments=10, rings=6, parent=root)

    # Red survey marker pins (seen in reference seabed shots)
    for k in range(8):
        x = rng.uniform(-length / 2 + 2, length / 2 + 8)
        y = rng.uniform(-width / 2 + 1, width / 2 - 1)
        C.cyl(f"PinStem_{k}", (x, y, 0.45), 0.015, 0.8, P["pin_red"], bevel=0, parent=root)
        C.sphere(f"PinHead_{k}", (x, y, 0.9), 0.09, P["pin_red"], scale=(1, 1, 1.3), segments=12, rings=8, parent=root)

    if beach:
        C.box("BeachLand", (-length / 2 - 6, 0, 1.2), (12, width, 2.6), P["sand"], bevel=0.05, parent=root)

    # Water surface + semi-transparent front cutaway wall (signature Exploded Works ocean slice)
    total_len = length + 22
    osurf = C.box("OceanSurface", (4, 0, water_depth), (total_len, width, 0.06), P["water"], bevel=0.0, parent=root)
    osurf.visible_shadow = False
    ocut = C.box("OceanCutFront", (4, -width / 2, water_depth / 2), (total_len, 0.04, water_depth), P["water_side"], bevel=0.0, parent=root)
    ocut.visible_shadow = False
    return root, water_depth


# ---------------------------------------------------------------------------
# Deep-sea submarine cable teardown + garden hose comparison
# ---------------------------------------------------------------------------
def build_garden_hose(loc=(0, 1.1, 0.2), length: float = 4.0):
    P = subsea_palette()
    root = C.empty("GardenHose", loc)
    C.cyl("HoseBody", (0, 0, 0), 0.17, length, P["hose_green"], rot=(0, math.pi / 2, 0), parent=root)
    C.cyl("HoseBrass", (length / 2 + 0.18, 0, 0), 0.21, 0.36, P["brass"], rot=(0, math.pi / 2, 0), bevel=0.02, parent=root)
    return root


def build_cable_teardown(loc=(0, 0, 0.25), exploded: bool = True):
    """Stepped peeled submarine cable exposing every layer (polyethylene, copper, steel, gel, fibers)."""
    P = subsea_palette()
    root = C.empty("CableTeardown", loc)
    rot = (0, math.pi / 2, 0)
    # Layer sections along X (stepped cutaway)
    # 1) Black polyethylene outer jacket
    C.cyl("Layer_Polyethylene", (-2.4, 0, 0), 0.22, 2.4, P["black_poly"], rot=rot, parent=root)
    # 2) Copper tube (power conductor)
    C.cyl("Layer_CopperTube", (-0.8, 0, 0), 0.185, 1.4, P["copper"], rot=rot, bevel=0.01, parent=root)
    # 3) Steel armor / strength wires wrapped around core
    wire_specs = []
    for i in range(18):
        a = 2 * math.pi * i / 18
        y, z = 0.15 * math.cos(a), 0.15 * math.sin(a)
        C.cyl(f"SteelWire_{i}", (0.55, y, z), 0.022, 1.4, P["alu"], rot=rot, bevel=0.004, parent=root)
    # 4) Inner steel pipe + water-blocking gel
    C.cyl("Layer_GelCore", (1.75, 0, 0), 0.105, 1.2, P["gel"], rot=rot, bevel=0.01, parent=root)
    # 5) Optical fibers fanning out at right end
    fan_ends = []
    for i, col in enumerate(FIBER_COLORS):
        a = 2 * math.pi * i / len(FIBER_COLORS)
        fm = C.mat(f"Fiber_{i}", col, rough=0.25, coat=0.3)
        y0, z0 = 0.055 * math.cos(a), 0.055 * math.sin(a)
        y1, z1 = 0.20 * math.cos(a), 0.16 * math.sin(a)
        C.tube(f"OpticalFiber_{i}", [(2.1, y0, z0), (2.7, y1 * 0.6, z1 * 0.6), (3.5, y1, z1)], 0.009, fm, parent=root)
        fan_ends.append((3.5, y1, z1))
    anchors = {
        "jacket": (-2.4, 0, 0.24),
        "copper": (-0.8, 0, 0.20),
        "steel": (0.55, 0, 0.18),
        "gel": (1.75, 0, 0.12),
        "fibers": (3.1, 0, 0.10),
    }
    return root, anchors


def build_hair_vs_fibers(loc=(0, 0, 0.12)):
    P = subsea_palette()
    root = C.empty("HairVsFibers", loc)
    hair = C.mat("HumanHair", "#1c1410", rough=0.35, coat=0.3)
    C.tube("HumanHair", [(-2.5, -0.35, 0.02), (-0.8, -0.15, 0.03), (1.0, -0.25, 0.02), (2.5, -0.05, 0.02)], 0.012, hair, parent=root)
    for i, col in enumerate(FIBER_COLORS):
        fm = C.mat(f"HairCmpFiber_{i}", col, rough=0.25, emission=col, emission_strength=0.35)
        y = 0.06 + i * 0.07
        C.tube(f"HairFiber_{i}", [(-2.5, y, 0.02), (0.0, y + 0.03 * math.sin(i), 0.02), (2.5, y, 0.02)], 0.011, fm, parent=root)
    return root, {"hair": (0.6, -0.22, 0.04), "fibers": (0.4, 0.30, 0.05)}


def build_fiber_tir(loc=(0, 0, 0.35), length: float = 8.0, wdm: bool = False):
    """Cutaway glass fiber showing total internal reflection zigzag ray & WDM wavelengths."""
    P = subsea_palette()
    root = C.empty("FiberTIR", loc)
    rot = (0, math.pi / 2, 0)
    # Reference style: rectangular frosted silica cladding bar with inner core channel
    cl_o = C.box("Cladding", (0, 0, 0), (length, 0.84, 0.70), P["cladding"], bevel=0.03, parent=root)
    cl_o.visible_shadow = False
    cr_o = C.box("CoreChannel", (0, 0, 0), (length + 0.02, 0.50, 0.48), P["core"], bevel=0.02, parent=root)
    cr_o.visible_shadow = False
    # Zigzag total-internal-reflection ray path
    pts = []
    n_bounce = 9
    for i in range(n_bounce + 1):
        x = -length / 2 + length * i / n_bounce
        z = 0.22 if i % 2 == 0 else -0.22
        pts.append((x, 0, z))
    ray_mat = P["ray_gold"]
    ray = C.tube("TIR_LightRay", pts, 0.028, ray_mat, resolution=1, parent=root)
    pulses = []
    for k in range(4):
        p = C.sphere(f"TIR_Pulse_{k}", (0, 0, 0), 0.065, ray_mat, scale=(2.4, 1, 1), segments=16, rings=8, parent=root)
        pulses.append(p)
    if wdm:
        for i, col in enumerate(["#ff3b30", "#ffcc00", "#34c759", "#00c7be", "#0a84ff", "#bf5af2"]):
            wm = C.mat(f"WDM_{i}", col, emission=col, emission_strength=4.5)
            y = -0.14 + i * 0.056
            C.tube(f"WDM_Stream_{i}", [(-length / 2, y, 0), (length / 2, y, 0)], 0.02, wm, parent=root)
    return root, ray, pts, pulses, {"core": (0.0, 0, 0.05), "cladding": (1.4, 0, 0.42)}


# ---------------------------------------------------------------------------
# Submarine repeater with erbium-doped fiber amplifiers & pump lasers
# ---------------------------------------------------------------------------
def build_repeater(loc=(0, 0, 0.55), opened: bool = True):
    P = subsea_palette()
    root = C.empty("RepeaterRoot", loc)
    rot = (0, math.pi / 2, 0)
    # Pressure housing bottom half + sliding cylindrical copper shell
    shell = C.cyl("RepeaterShell", (0, 0, 0), 0.55, 2.6, P["copper"], rot=rot, bevel=0.06, parent=root)
    for sx in (-1.28, 1.28):
        C.cyl(f"RepeaterEndCap_{sx}", (sx, 0, 0), 0.50, 0.16, P["copper"], rot=rot, bevel=0.04, parent=shell.parent)
        # tapered orange cable boots
        for b in range(4):
            bx = sx + (0.25 + b * 0.22) * (1 if sx > 0 else -1)
            C.cyl(f"CableBoot_{sx}_{b}", (bx, 0, -0.15), 0.16 - b * 0.022, 0.24, P["crane_orange"], rot=rot, bevel=0.01, parent=root)
    C.tube("RepeaterCable_L", [(-5.0, 0, -0.30), (-2.2, 0, -0.15)], 0.09, P["crane_orange"], parent=root)
    C.tube("RepeaterCable_R", [(2.2, 0, -0.15), (5.0, 0, -0.30)], 0.09, P["crane_orange"], parent=root)

    # Internal tray revealed beneath/inside shell
    tray = C.empty("RepeaterInternals", (0, -0.95 if opened else 0.0, -0.1))
    tray.parent = root
    C.box("RepeaterChassis", (0, 0, 0), (2.4, 0.8, 0.12), P["alu"], bevel=0.03, parent=tray)
    pump_anchors = []
    for i in range(4):
        x = -0.88 + i * 0.58
        C.box(f"AmpUnit_{i}", (x, 0, 0.10), (0.50, 0.70, 0.10), P["steel"], bevel=0.015, parent=tray)
        # red erbium-doped fiber spool
        for ring in range(3):
            C.torus(f"ErbiumSpool_{i}_{ring}", (x - 0.08, -0.10, 0.18 + ring * 0.03), 0.15 - ring * 0.012, 0.018, P["erbium"], parent=tray)
        # gold pump laser butterfly package + green carrier PCB
        C.box(f"PumpPCB_{i}", (x + 0.10, 0.20, 0.17), (0.26, 0.20, 0.02), P["pcb"], bevel=0.004, parent=tray)
        C.box(f"PumpLaser_{i}", (x + 0.10, 0.20, 0.20), (0.14, 0.09, 0.05), P["gold"], bevel=0.008, parent=tray)
        C.tube(f"PumpPigtail_{i}", [(x + 0.10, 0.15, 0.20), (x + 0.05, 0.0, 0.22), (x - 0.02, -0.05, 0.20)], 0.008, P["fiber_yellow"], parent=tray)
        pump_anchors.append((x + 0.10, -0.75, 0.15))
    # Signal path glowing brighter after amplifier
    C.tube("AmpSignal_Dim", [(-1.3, 0.0, 0.22), (-0.4, 0.0, 0.22)], 0.015, C.mat("Signal_Dim", "#802a20", emission="#ff3820", emission_strength=0.8), parent=tray)
    C.tube("AmpSignal_Bright", [(-0.4, 0.0, 0.22), (1.3, 0.0, 0.22)], 0.022, P["laser_red"], parent=tray)
    return root, shell, tray, pump_anchors[1]


def build_branching_unit(loc=(0, 0, 0.5), opened: bool = True):
    P = subsea_palette()
    root = C.empty("BranchingUnit", loc)
    C.box("BU_Base", (0, 0, 0), (2.2, 1.3, 0.55), P["alu"], bevel=0.08, parent=root)
    lid = C.box("BU_Lid", (0, 0.9 if opened else 0.0, 0.36), (2.24, 1.34, 0.18), P["steel"], bevel=0.06, parent=root)
    for x in (-0.8, 0.8):
        C.torus(f"BU_Eye_{x}", (x, 0, 0.5), 0.10, 0.025, P["alu"], rot=(math.pi / 2, 0, 0), parent=root)
    C.box("BU_Splitter", (-0.2, 0, 0.32), (0.55, 0.45, 0.18), P["gold"], bevel=0.03, parent=root)
    C.tube("BU_Trunk", [(-4.5, 0, -0.2), (-1.1, 0, 0.1), (-0.2, 0, 0.32)], 0.10, P["black_poly"], parent=root)
    for i, (col, yend) in enumerate((("#ff4d4d", -2.5), ("#4da6ff", 0.0), ("#ffd24d", 2.5))):
        wm = C.mat(f"BU_Wave_{i}", col, emission=col, emission_strength=2.5)
        C.tube(f"BU_SpurGlow_{i}", [(-0.2, 0, 0.38), (0.8, yend * 0.15, 0.32), (1.2, yend * 0.3, 0.1), (4.2, yend, -0.2)], 0.035, wm, parent=root)
    return root, lid


# ---------------------------------------------------------------------------
# Cable-laying ship, subsea plow, ROV, grapple, container ship & anchor, shark
# ---------------------------------------------------------------------------
def build_cable_ship(loc=(0, 0, 0), scale: float = 1.0, historic: bool = False, containers: bool = False):
    P = subsea_palette()
    root = C.empty("Ship", loc)
    root.scale = (scale, scale, scale)
    # Hull: navy upper + red waterline
    C.box("HullUpper", (0, 0, 0.55), (9.0, 2.3, 1.1), P["hull_navy"], bevel=0.28, parent=root)
    C.box("HullLower", (-0.1, 0, -0.15), (8.8, 2.2, 0.5), P["hull_red"], bevel=0.22, parent=root)
    C.box("Bow", (4.5, 0, 0.55), (1.2, 1.6, 1.0), P["hull_navy"], bevel=0.25, rot=(0, 0.2, 0), parent=root)
    C.box("MainDeck", (0, 0, 1.12), (8.6, 2.15, 0.10), P["steel"], bevel=0.02, parent=root)
    if containers:
        cols = ["#c0392b", "#2980b9", "#27ae60", "#f39c12", "#8e44ad", "#16a085", "#d35400"]
        mats = [C.mat(f"Cont_{i}", c, metallic=0.3, rough=0.5) for i, c in enumerate(cols)]
        specs = []
        for ix in range(5):
            for iy in range(3):
                for iz in range(3):
                    specs.append(((-2.2 + ix * 1.15, -0.72 + iy * 0.72, 1.5 + iz * 0.52), (1.05, 0.64, 0.48), (ix + iy + iz) % len(mats)))
        C.batch_boxes("ShipContainers", specs, mats).parent = root
        C.box("Bridge", (-3.5, 0, 2.4), (1.4, 2.0, 2.5), P["ship_white"], bevel=0.06, parent=root)
        return root
    if historic:
        C.box("HistoricDeckhouse", (0.2, 0, 1.7), (5.0, 1.2, 1.0), P["ship_white"], bevel=0.05, parent=root)
        for x in (-1.6, 0.0, 1.6):
            C.cyl(f"Funnel_{x}", (x, 0, 2.8), 0.22, 1.4, P["chip"], bevel=0.03, parent=root)
        for x in (-2.5, -0.8, 0.8, 2.5):
            C.cyl(f"Mast_{x}", (x, 0, 3.6), 0.04, 4.5, P["trunk"], bevel=0, parent=root)
        for y in (-1.2, 1.2):
            C.cyl(f"PaddleWheel_{y}", (0.3, y, 0.6), 0.75, 0.25, P["chip"], rot=(math.pi / 2, 0, 0), parent=root)
        return root
    # Modern cable ship superstructure at bow
    C.box("BridgeBlock", (2.7, 0, 2.0), (2.0, 1.95, 1.7), P["ship_white"], bevel=0.08, parent=root)
    C.box("BridgeTop", (2.9, 0, 3.1), (1.5, 1.7, 0.6), P["ship_white"], bevel=0.06, parent=root)
    C.box("BridgeWindows", (3.66, 0, 3.15), (0.04, 1.55, 0.25), P["chip"], bevel=0.01, parent=root)
    C.cyl("RadarMast", (2.9, 0, 4.1), 0.06, 1.4, P["alu"], parent=root)
    C.cyl("ShipFunnel", (1.6, 0, 3.2), 0.30, 1.2, P["chip"], bevel=0.04, parent=root)
    # Yellow cable drums / tanks on deck
    for x in (-0.4, -2.2):
        C.cyl(f"CableTank_{x}", (x, 0, 1.55), 0.85, 0.7, P["yellow"], bevel=0.04, parent=root)
        C.torus(f"CoiledCable_{x}", (x, 0, 1.92), 0.60, 0.18, P["black_poly"], parent=root)
    # Orange cranes
    for x in (0.8, -1.3):
        C.cyl(f"CranePedestal_{x}", (x, 0.85, 1.7), 0.14, 1.1, P["crane_orange"], parent=root)
        boom = C.box(f"CraneBoom_{x}", (x - 0.5, 0.85, 2.8), (0.14, 0.14, 2.2), P["crane_orange"], bevel=0.02, rot=(0, -0.6, 0), parent=root)
    # Stern A-frame gantry + sheave paying out cable
    for y in (-0.9, 0.9):
        C.box(f"SternAFrame_{y}", (-4.1, y, 2.2), (0.18, 0.18, 2.4), P["crane_orange"], bevel=0.02, rot=(0, 0.25, 0), parent=root)
    C.box("SternCrossbar", (-4.4, 0, 3.35), (0.2, 1.95, 0.18), P["crane_orange"], bevel=0.02, parent=root)
    C.cyl("SternSheave", (-4.3, 0, 1.4), 0.45, 0.30, P["yellow"], rot=(math.pi / 2, 0, 0), parent=root)
    return root


def build_plow(loc=(0, 0, 0)):
    P = subsea_palette()
    root = C.empty("SubseaPlow", loc)
    for y in (-0.65, 0.65):
        C.box(f"PlowSkid_{y}", (0, y, 0.12), (2.6, 0.22, 0.22), P["rov_yellow"], bevel=0.04, parent=root)
    C.box("PlowBeam", (0, 0, 0.55), (2.2, 1.4, 0.18), P["rov_yellow"], bevel=0.03, parent=root)
    C.box("PlowShare", (-0.2, 0, -0.35), (1.6, 0.12, 1.2), P["rov_yellow"], bevel=0.02, rot=(0, 0.35, 0), parent=root)
    C.torus("PlowBellmouth", (-0.9, 0, 0.65), 0.22, 0.05, P["steel"], rot=(0, math.pi / 2, 0), parent=root)
    C.tube("PlowTowBridle", [(1.1, -0.65, 0.5), (3.2, 0, 0.8), (1.1, 0.65, 0.5)], 0.03, P["steel"], parent=root)
    return root


def build_rov(loc=(0, 0, 0.8)):
    P = subsea_palette()
    root = C.empty("ROV", loc)
    C.box("ROV_Frame", (0, 0, 0.2), (1.4, 1.0, 0.8), P["rov_yellow"], bevel=0.05, parent=root)
    C.box("ROV_Buoyancy", (0, 0, 0.72), (1.5, 1.05, 0.22), P["rov_yellow"], bevel=0.04, parent=root)
    for x in (-0.45, 0.45):
        C.cyl(f"ROV_Thruster_{x}", (x, -0.55, 0.2), 0.16, 0.2, P["chip"], rot=(math.pi / 2, 0, 0), parent=root)
        C.tube(f"ROV_Arm_{x}", [(x, -0.45, -0.05), (x * 1.3, -0.95, -0.35), (x * 1.1, -1.2, -0.45)], 0.045, P["alu"], parent=root)
        # water jetting sword
        jet = C.mat("WaterJet", "#bfeaff", emission="#8fdcff", emission_strength=2.5, alpha=0.6)
        C.cyl(f"ROV_Jet_{x}", (x * 0.6, -0.7, -0.55), 0.03, 0.9, jet, rot=(0.4, 0, 0), bevel=0, parent=root)
    return root


def build_anchor(loc=(0, 0, 0), scale: float = 1.0):
    P = subsea_palette()
    root = C.empty("Anchor", loc)
    root.scale = (scale, scale, scale)
    C.cyl("AnchorShank", (0, 0, 1.2), 0.10, 2.4, P["steel"], parent=root)
    C.box("AnchorStock", (0, 0, 2.1), (1.4, 0.16, 0.16), P["steel"], bevel=0.03, parent=root)
    C.torus("AnchorRing", (0, 0, 2.5), 0.18, 0.04, P["steel"], rot=(math.pi / 2, 0, 0), parent=root)
    C.tube("AnchorArms", [(-0.9, 0, 0.5), (-0.6, 0, 0.05), (0, 0, 0.0), (0.6, 0, 0.05), (0.9, 0, 0.5)], 0.10, P["steel"], parent=root)
    for x in (-0.9, 0.9):
        C.box(f"AnchorFluke_{x}", (x, 0, 0.55), (0.35, 0.5, 0.12), P["steel"], bevel=0.03, rot=(0, (-1 if x < 0 else 1) * 0.4, 0), parent=root)
    return root


def build_shark(loc=(0, 0, 1.0)):
    P = subsea_palette()
    root = C.empty("Shark", loc)
    C.sphere("SharkBody", (0, 0, 0), 0.7, P["shark"], scale=(2.2, 0.65, 0.6), segments=28, rings=14, parent=root)
    C.sphere("SharkSnout", (1.35, 0, -0.04), 0.32, P["shark"], scale=(1.4, 0.75, 0.7), segments=20, rings=10, parent=root)
    # Dorsal & tail fins as flattened cones/boxes
    bpy = C.bpy
    bpy.ops.mesh.primitive_cone_add(vertices=3, radius1=0.45, depth=0.7, location=(-0.1, 0, 0.48))
    fin = bpy.context.object
    fin.name = "DorsalFin"
    fin.scale = (1.0, 0.12, 1.0)
    fin.data.materials.append(P["shark"])
    fin.parent = root
    C.box("TailUpper", (-1.65, 0, 0.25), (0.7, 0.06, 0.65), P["shark"], bevel=0.02, rot=(0, -0.6, 0), parent=root)
    C.box("TailLower", (-1.65, 0, -0.18), (0.55, 0.06, 0.45), P["shark"], bevel=0.02, rot=(0, 0.5, 0), parent=root)
    return root


# ---------------------------------------------------------------------------
# Data center campus + roof HVAC chillers
# ---------------------------------------------------------------------------
def build_datacenter_campus():
    P = subsea_palette()
    root = C.empty("DataCenterCampus", (0, 0, 0))
    C.box("CampusGrass", (0, 0, -0.2), (50, 36, 0.4), P["grass"], bevel=0.0, parent=root)
    C.box("CampusPad", (0, 0, 0.02), (30, 22, 0.15), P["sidewalk"], bevel=0.02, parent=root)
    C.box("DC_Building", (0, 0, 2.0), (22, 13, 4.0), P["ship_white"], bevel=0.08, parent=root)
    C.box("DC_RoofTrim", (0, 0, 4.05), (22.3, 13.3, 0.18), P["alu"], bevel=0.03, parent=root)
    fans = []
    for ix in range(5):
        for iy in range(2):
            x, y = -8.0 + ix * 4.0, -3.2 + iy * 6.4
            C.box(f"Chiller_{ix}_{iy}", (x, y, 4.65), (3.0, 2.2, 1.1), P["alu"], bevel=0.06, parent=root)
            for fx in (-0.7, 0.7):
                C.cyl(f"ChillerFanRing_{ix}_{iy}_{fx}", (x + fx, y, 5.23), 0.55, 0.08, P["steel"], parent=root)
                blade = C.box(f"ChillerBlade_{ix}_{iy}_{fx}", (x + fx, y, 5.28), (0.95, 0.12, 0.02), P["chip"], bevel=0.01, parent=root)
                fans.append(blade)
    # Backup generators along side
    for i in range(5):
        C.box(f"Generator_{i}", (13.2, -8.0 + i * 4.0, 1.0), (2.0, 3.2, 2.0), P["steel"], bevel=0.06, parent=root)
    # Perimeter trees
    rng = random.Random(9)
    for i in range(26):
        ang = 2 * math.pi * i / 26
        tx, ty = 21 * math.cos(ang), 14.5 * math.sin(ang)
        C.cyl(f"TreeTrunk_{i}", (tx, ty, 0.6), 0.12, 1.2, P["trunk"], parent=root)
        C.sphere(f"TreeTop_{i}", (tx, ty, 1.8), 0.95, P["leaf"], scale=(1, 1, 1.25), segments=12, rings=8, parent=root)
    return root, fans


# ---------------------------------------------------------------------------
# Tonga volcanic island + eruption ash column + turbidity current
# ---------------------------------------------------------------------------
def build_volcano_island(loc=(0, 0, 0), radius: float = 5.0, erupting: bool = False):
    P = subsea_palette()
    root = C.empty("VolcanoIsland", loc)
    C.cyl("IslandSandRing", (0, 0, 0.05), radius, 0.35, P["sand"], vertices=48, bevel=0.08, parent=root)
    C.cyl("IslandGreen", (0, 0, 0.28), radius * 0.88, 0.35, P["grass"], vertices=48, bevel=0.08, parent=root)
    bpy = C.bpy
    bpy.ops.mesh.primitive_cone_add(vertices=36, radius1=radius * 0.55, radius2=radius * 0.12, depth=2.4, location=(0, 0, 1.5))
    cone = bpy.context.object
    cone.name = "VolcanoCone"
    cone.data.materials.append(P["lava_rock"] if erupting else P["leaf"])
    cone.parent = root
    # crater rim
    C.torus("CraterRim", (0, 0, 2.7), radius * 0.12, 0.12, P["lava_rock"], parent=root)
    # village houses
    rng = random.Random(4)
    specs = []
    roofs = []
    for i in range(22):
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(radius * 0.55, radius * 0.80)
        x, y = r * math.cos(a), r * math.sin(a)
        specs.append(((x, y, 0.55), (0.32, 0.26, 0.22), 0))
        roofs.append(((x, y, 0.70), (0.36, 0.30, 0.10), 0))
    C.batch_boxes("VillageWalls", specs, [P["ship_white"]]).parent = root
    C.batch_boxes("VillageRoofs", roofs, [C.mat("Roof_Terracotta", "#b84a32", rough=0.7)]).parent = root
    plume = C.empty("AshPlume", (0, 0, 2.8))
    plume.parent = root
    if erupting:
        for i in range(16):
            z = i * 0.55
            spread = 0.35 + (i / 15.0) ** 2 * 2.6
            for k in range(3):
                a = k * 2.094 + i * 0.7
                px, py = spread * 0.55 * math.cos(a), spread * 0.55 * math.sin(a)
                C.sphere(f"AshPuff_{i}_{k}", (px, py, z), 0.55 + spread * 0.35, P["ash"] if i > 2 else P["ash_light"], segments=14, rings=8, parent=plume)
        # white atmospheric shockwave ring
        shock = C.torus("EruptionShockwave", (0, 0, 6.5), 3.2, 0.06, P["foam"], parent=plume)
    return root, plume


# ---------------------------------------------------------------------------
# 1969 ARPANET computer room (UCLA SDS Sigma 7 + green phosphor CRT)
# ---------------------------------------------------------------------------
def build_arpanet_room():
    P = subsea_palette()
    root = C.empty("ARPANET_Room", (0, 0, 0))
    tile = C.mat("Lab_Tile", "#d8dcd6", rough=0.65)
    C.box("LabFloor", (0, 0, -0.05), (10, 8, 0.1), tile, bevel=0, parent=root)
    C.box("LabBackWall", (0, 3.5, 2.0), (10, 0.15, 4.0), C.mat("Lab_Wall", "#e6e8e2", rough=0.8), bevel=0, parent=root)
    # Mainframe cabinets
    cab = C.mat("Mainframe_Beige", "#c9c6b8", metallic=0.2, rough=0.45)
    for i in range(4):
        x = -3.6 + i * 1.1
        C.box(f"Sigma7_Cab_{i}", (x, 2.8, 1.25), (1.0, 1.1, 2.5), cab, bevel=0.04, parent=root)
        C.box(f"Sigma7_Panel_{i}", (x, 2.23, 1.6), (0.82, 0.04, 1.2), P["steel"], bevel=0.01, parent=root)
        for k in range(6):
            C.box(f"Sigma7_LED_{i}_{k}", (x - 0.3 + k * 0.12, 2.20, 1.9), (0.04, 0.02, 0.04), P["led_green"] if k % 2 else P["led_blue"], bevel=0, parent=root)
    # Terminal desk + CRT
    C.box("TermDesk", (0.8, -0.6, 0.75), (2.2, 1.2, 0.08), cab, bevel=0.03, parent=root)
    C.box("TermLegs", (0.8, -0.6, 0.37), (2.0, 1.0, 0.74), P["alu"], bevel=0.02, parent=root)
    crt = C.empty("CRT_Terminal", (0.8, -0.35, 0.80))
    crt.parent = root
    C.box("CRT_Case", (0, 0, 0.48), (0.95, 0.85, 0.85), cab, bevel=0.08, parent=crt)
    C.box("CRT_Bezel", (0, -0.43, 0.52), (0.80, 0.04, 0.62), P["chip"], bevel=0.04, parent=crt)
    C.box("CRT_Screen", (0, -0.455, 0.52), (0.68, 0.01, 0.50), P["phosphor"], bevel=0.03, parent=crt)
    C.box("Keyboard", (0, -0.75, 0.04), (0.75, 0.28, 0.06), cab, bevel=0.02, parent=crt)
    lines = [
        "HOST READY",
        "@ NETWORK OPEN",
        "@ LINK TO HOST 2",
        "@ L",
        "@ LO",
    ]
    txt_objs = []
    for i, ln in enumerate(lines):
        t = C.text_obj(f"CRT_Line_{i}", ln, (-0.30, -0.464, 0.70 - i * 0.095), 0.055, P["crt_text"], rot=(math.pi / 2, 0, 0), align="LEFT", weight="Regular", extrude=0.0, parent=crt)
        txt_objs.append(t)
    # Two stylized 1960s researchers
    skin = C.mat("Skin_Tone", "#e0b08c", rough=0.55)
    coat = C.mat("LabCoat_White", "#f2f3f0", rough=0.6)
    suit = C.mat("Suit_Gray", "#4a525e", rough=0.65)
    for i, (x, y, shirt) in enumerate(((0.05, -1.35, coat), (2.05, -1.05, suit))):
        h = 1.65 if i == 0 else 1.78
        C.cyl(f"PersonTorso_{i}", (x, y, h * 0.58), 0.20, 0.62, shirt, bevel=0.05, parent=root)
        C.sphere(f"PersonHead_{i}", (x, y, h * 0.90), 0.14, skin, segments=20, rings=12, parent=root)
        C.sphere(f"PersonHair_{i}", (x, y + 0.02, h * 0.95), 0.14, C.mat(f"Hair_{i}", "#4b3020" if i == 0 else "#b5834a", rough=0.7), scale=(1.02, 1.0, 0.65), segments=16, rings=8, parent=root)
        C.cyl(f"PersonLegs_{i}", (x, y, 0.35), 0.17, 0.70, P["chip"] if i else shirt, bevel=0.03, parent=root)
        # arm reaching toward keyboard
        C.tube(f"PersonArm_{i}", [(x - 0.18, y, h * 0.70), (x - 0.15, y + 0.35, 0.90), (x - 0.05, y + 0.55, 0.86)], 0.055, shirt, parent=root)
    return root, txt_objs, crt
