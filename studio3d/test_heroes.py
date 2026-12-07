"""Quick visual QA of 3 signature Exploded-Works style shots."""
import json
import sys
from pathlib import Path

from PIL import Image

from .engine import core as C
from .engine import hud as H
from .kits import tech as T
from .kits import subsea as S


def shot_phone_pcb(out_dir: Path):
    C.reset_scene()
    scene = C.init_scene(960, 540, 30, 8, world_color=(0.32, 0.36, 0.42, 1), world_strength=0.5)
    T.build_desk(with_paper=True, with_cup=True)
    phone = T.build_phone(loc=(0, 0, 0.10), rot=(0, 0, 0.12), exploded=True)
    # lift screen glass off to the side so PCB is visible
    scr = C.bpy.data.objects["PhoneScreenRoot"]
    scr.location = (-0.9, -0.1, 1.15)
    scr.rotation_euler = (0.12, 0.25, -0.15)
    C.animate(scr, "location", [(1, (0, 0, 0.095)), (30, (-0.9, -0.1, 1.15)), (90, (-0.95, -0.05, 1.22))])
    # hide closed body back plate by lowering it slightly
    body = C.bpy.data.objects["PhoneBody"]
    body.scale.z = 0.3

    pkt = T.build_packet("Pkt1", "GET river.page", "Your phone → London")
    pkt.parent = phone
    T.animate_packet_along(pkt, [(-0.52, -0.45, 0.42), (-0.42, -0.38, 0.42), (-0.48, 0.05, 0.42), (-0.10, 0.12, 0.42), (0.08, 0.72, 0.42), (0.0, 1.35, 0.42)], 1, 90)
    C.studio_rig(key_energy=320.0, scale=1.2, target=(0, 0, 0.2))
    C.area_light("TopSoft", (0, 1, 7), 220.0, (1.0, 0.98, 0.95), 6.0, (0, 0, 0))
    cam, tgt = C.cam_rig((3.4, -4.8, 4.4), (2.5, -3.6, 3.3), (-0.2, 0.0, 0.35), (-0.25, 0.05, 0.4), 1, 90, lens=46)
    C.track("soc", obj=C.bpy.data.objects["SoC"], offset=(0, 0, 0.08))
    C.track("modem", obj=C.bpy.data.objects["Modem5G"], offset=(0, 0, 0.08))
    C.track("heat", obj=C.bpy.data.objects["HeatPipe_1"], offset=(0.3, 0.05, 0.0))
    labels = [
        {"kind": "pill", "text": "SoC", "track": "soc", "offset": [55, -28], "start": 10, "end": 90},
        {"kind": "pill", "text": "5G modem", "track": "modem", "offset": [-60, 28], "start": 20, "end": 90},
        {"kind": "pill", "text": "Copper heat pipe", "track": "heat", "offset": [90, -20], "start": 30, "end": 90},
    ]
    return scene, labels, 90


def shot_cable_teardown(out_dir: Path):
    C.reset_scene()
    P = S.subsea_palette()
    scene = C.init_scene(960, 540, 30, 8, world_color=(0.55, 0.72, 0.88, 1), world_strength=0.4)
    C.set_sky_world(strength=0.45)
    C.box("SandFloor", (0, 0, -0.12), (24, 16, 0.25), P["sand"], bevel=0.02)
    import random
    rng = random.Random(12)
    for i in range(26):
        x, y = rng.uniform(-9, 9), rng.uniform(-5, 5)
        if abs(y) < 0.9 and abs(x) < 4.5:
            continue
        r = rng.uniform(0.08, 0.28)
        C.sphere(f"Rock_{i}", (x, y, r * 0.35), r, P["rock"], scale=(1.3, 1.0, 0.6), segments=10, rings=6)
    S.build_garden_hose(loc=(-0.5, 1.15, 0.17), length=4.2)
    root, anchors = S.build_cable_teardown(loc=(0, -0.35, 0.23))
    C.sun_light("Sun", rot=(0.6, 0.3, -0.7), energy=3.0)
    C.studio_rig(key_energy=260.0, scale=2.0, target=(0, 0, 0))
    cam, tgt = C.cam_rig((5.6, -8.2, 5.4), (4.2, -6.4, 4.3), (0.0, 0.2, 0.15), (0.15, 0.1, 0.18), 1, 90, lens=42)
    for k, pt in anchors.items():
        w = root.matrix_world @ C.Vector(pt)
        C.track(k, w)
    labels = [
        {"kind": "metric", "top": "3/4 in", "bottom": "2 cm", "screen": [0.80, 0.18], "start": 5, "end": 90},
        {"kind": "pill", "text": "Polyethylene jacket", "track": "jacket", "offset": [-20, -38], "start": 10, "end": 90},
        {"kind": "pill", "text": "Copper tube", "track": "copper", "offset": [0, -36], "start": 18, "end": 90},
        {"kind": "pill", "text": "Steel wires", "track": "steel", "offset": [10, 36], "start": 26, "end": 90},
        {"kind": "pill", "text": "Gel filling", "track": "gel", "offset": [20, -36], "start": 34, "end": 90},
        {"kind": "pill", "text": "Optical fibers", "track": "fibers", "offset": [30, 38], "start": 42, "end": 90},
    ]
    return scene, labels, 90


def shot_globe(out_dir: Path):
    C.reset_scene()
    scene = C.init_scene(960, 540, 30, 8, world_color=(0.002, 0.004, 0.01, 1), world_strength=0.08, exposure=0.3)
    R = 5.0
    g = T.build_globe(radius=R, night=False, rot=(0, 0, 0))
    for a, b in [("New York", "London"), ("Virginia", "London"), ("New Jersey", "Frankfurt"), ("Miami", "Sao Paulo"), ("London", "Mumbai"), ("London", "Lagos"), ("New York", "Los Angeles"), ("Marseille", "Mombasa"), ("Mumbai", "Singapore")]:
        T.add_cable_arc(g, R, a, b, lift=1.04, thickness=0.018)
    C.sun_light("Sun", rot=(0.9, -0.4, 0.5), energy=3.8, angle=0.05)
    C.area_light("SpaceFill", (-8, -6, 4), 150.0, (0.6, 0.75, 1.0), 8.0, (0, 0, 0))
    cam, tgt = C.cam_rig(T.latlon_to_vec(36, -42, 16.2), T.latlon_to_vec(39, -35, 15.4), (0, 0, 0.2), (0, 0, 0.3), 1, 90, lens=42)
    C.animate(g, "rotation_euler", [(1, (0, 0, C.math.radians(-2))), (90, (0, 0, C.math.radians(2)))])
    ny = C.empty("NY_Pin", T.latlon_to_vec(*T.CITIES["New York"], R * 1.02))
    ny.parent = g
    ld = C.empty("LD_Pin", T.latlon_to_vec(*T.CITIES["London"], R * 1.02))
    ld.parent = g
    C.track("ny", obj=ny)
    C.track("ld", obj=ld)
    labels = [
        {"kind": "pill", "text": "New York", "track": "ny", "offset": [-55, 10], "start": 5, "end": 90},
        {"kind": "pill", "text": "London", "track": "ld", "offset": [50, -14], "start": 10, "end": 90},
        {"kind": "metric", "top": "3,460 mi", "bottom": "5,570 km", "screen": [0.82, 0.18], "start": 20, "end": 90},
    ]
    return scene, labels, 90


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    out = Path("work/hero_qa")
    out.mkdir(parents=True, exist_ok=True)
    builders = {"pcb": shot_phone_pcb, "cable": shot_cable_teardown, "globe": shot_globe}
    for key, fn in builders.items():
        if which != "all" and which != key:
            continue
        scene, labels, nfr = fn(out)
        frame = 75
        scene.frame_set(frame)
        png = out / f"{key}_raw.png"
        scene.render.filepath = str(png.resolve())
        C.bpy.ops.render.render(write_still=True)
        trk = out / f"{key}_tracks.json"
        C.bake_tracks(trk, frame, frame, 1280, 720)
        comp = H.HUDCompositor(labels, json.loads(trk.read_text()), 1280, 720, 30)
        with Image.open(png) as im:
            final = comp.apply(im, frame)
            final.save(out / f"{key}_hud.jpg", quality=92)
        print("DONE", key, flush=True)


if __name__ == "__main__":
    main()
