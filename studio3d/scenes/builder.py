"""builder.py — Master 3D shot builder for all 6 episodes (81 bespoke shots).

Every shot:
  - continuous gliding camera from frame 1..N (Bezier AUTO_CLAMPED)
  - animated hero elements (exploded layers, gliding packets, TIR pulses, spinning fans)
  - registered 3D anchors for every HUD track key (with safe auto-anchor fallback)
"""
from __future__ import annotations

import math
import random

from ..engine import core as C
from ..kits import tech as T
from ..kits import subsea as S


# ---------------------------------------------------------------------------
# Shared environment presets (matched to reference palettes)
# ---------------------------------------------------------------------------
def _env_indoor(world="#2a2f3a", strength=0.35, key=450.0, scale=1.2, target=(0, 0, 0.2)):
    C.studio_rig(key_energy=key, scale=scale, target=target)


def _env_outdoor(clouds=True, cloud_spread=(70, 40), sun_rot=(0.75, 0.15, -0.55), sky_strength=0.55, sun_energy=2.4):
    C.set_sky_world(top=(0.14, 0.36, 0.82, 1.0), horizon=(0.72, 0.84, 0.96, 1.0), strength=sky_strength)
    C.sun_light("Sun", rot=sun_rot, energy=sun_energy, angle=0.08)
    if clouds:
        T.build_clouds(count=8, spread=cloud_spread, height=(11.0, 16.0))


def _env_space(sun_energy=2.2, rot=(0.9, 0.3, -0.4)):
    C.sun_light("SunSpace", rot=rot, energy=sun_energy, angle=0.05)


def _finish_env(mode: str):
    if mode == "outdoor":
        _env_outdoor()
    elif mode == "outdoor_noclouds":
        _env_outdoor(clouds=False)
    elif mode == "space":
        _env_space()
    elif mode == "space_dim":
        _env_space(sun_energy=1.15)
    else:
        _env_indoor()


def _globe_arc_packet(globe_root, radius, a_name, b_name, f0, f1, color="#fff2c0"):
    a = C.Vector(T.latlon_to_vec(*T.CITIES[a_name], 1.0))
    b = C.Vector(T.latlon_to_vec(*T.CITIES[b_name], 1.0))
    m = C.mat("ArcPulse", color, emission=color, emission_strength=6.0)
    pulses = []
    for k in range(3):
        p = C.sphere(f"ArcPulse_{a_name}_{k}", (0, 0, 0), 0.075, m, segments=12, rings=6, parent=globe_root)
        keys = []
        steps = 16
        for i in range(steps + 1):
            t = (i / steps + k * 0.08) % 1.0
            v = a.lerp(b, t).normalized() * (radius * (1.012 + math.sin(math.pi * t) * 0.07))
            fr = f0 + (f1 - f0) * i / steps
            keys.append((fr, tuple(v)))
        C.animate(p, "location", keys)
        pulses.append(p)
    return pulses


def _safe_anchors(hud_spec, focus=(0, 0, 0.5)):
    """Guarantee every HUD track key exists so no label is ever silently dropped."""
    existing = set(C._TRACKERS.keys())
    n_missing = sum(1 for h in hud_spec if h.get("track") and h["track"] not in existing)
    k = 0
    for h in hud_spec:
        tk = h.get("track")
        if tk and tk not in existing:
            dx = (k - (n_missing - 1) / 2.0) * 0.6
            C.track(tk, (focus[0] + dx, focus[1], focus[2] + 0.15 * (k % 2)))
            k += 1


def _sand_floor(size=(80, 60)):
    P = S.subsea_palette()
    C.box("SandFloor", (0, 0, -0.06), (size[0], size[1], 0.12), P["sand"], bevel=0.02)
    rng = random.Random(12)
    for i in range(18):
        x, y = rng.uniform(-size[0] * 0.42, size[0] * 0.42), rng.uniform(-size[1] * 0.42, size[1] * 0.42)
        if abs(x) < 4.5 and abs(y) < 1.4:
            continue
        r = rng.uniform(0.08, 0.28)
        C.sphere(f"SandPebble_{i}", (x, y, r * 0.35), r, P["rock"], scale=(1.3, 1.0, 0.6), segments=10, rings=6)


def _animate_explode(obj, z0: float, z1: float, f0: int, f1: int):
    C.animate(obj, "location", [(1, (obj.location.x, obj.location.y, z0)), (f1, (obj.location.x, obj.location.y, z1))])


def _cold_aisle_hall(n_rows=4, racks_per_row=8):
    P = T.palette()
    floor = C.mat("DCRaisedFloor", "#244b78", rough=0.4, metallic=0.2)
    C.box("DCFloor", (0, 0, -0.05), (40, 26, 0.1), floor, bevel=0)
    C.box("DCBackWall", (0, 11.5, 2.8), (40, 0.2, 5.6), C.mat("DCWallMat", "#cfd6df", rough=0.8), bevel=0)
    C.area_light("HallTop1", (-4, -3, 5.0), 900, (0.92, 0.96, 1.0), 8.0, (-2, -3, 0))
    C.area_light("HallTop2", (4, -6, 5.0), 800, (0.92, 0.96, 1.0), 8.0, (2, -5, 0))
    C.area_light("HallFront", (0, -14, 4.5), 700, (1.0, 0.97, 0.92), 7.0, (0, -6, 2))
    for r in range(n_rows):
        y = -7.5 + r * 5.0
        for c in range(racks_per_row):
            x = (c - (racks_per_row - 1) / 2) * 1.55
            rk = T.build_server_rack((x, y, 0), name=f"Rack_{r}_{c}", highlight_u=9 if (r == 1 and c == 4) else None)
            rk.rotation_euler.z = 0 if r % 2 == 0 else math.pi
        # Yellow overhead fiber ladder trays (signature reference look)
        C.box(f"TrayRailA_{r}", (0, y - 0.35, 4.85), (racks_per_row * 1.6, 0.06, 0.14), P["yellow"], bevel=0.01)
        C.box(f"TrayRailB_{r}", (0, y + 0.35, 4.85), (racks_per_row * 1.6, 0.06, 0.14), P["yellow"], bevel=0.01)
        rungs = [((-racks_per_row * 0.8 + i * 0.5, y, 4.82), (0.05, 0.72, 0.04), 0) for i in range(int(racks_per_row * 3.2))]
        C.batch_boxes(f"TrayRungs_{r}", rungs, [P["yellow"]])
        for k in range(4):
            C.tube(f"OverheadFiber_{r}_{k}", [(-7.0, y - 0.15 + k * 0.1, 4.92), (0, y - 0.15 + k * 0.1, 4.95), (7.0, y - 0.15 + k * 0.1, 4.92)], 0.025, P["fiber_orange"] if k % 2 else P["fiber_yellow"])
    return floor


# ---------------------------------------------------------------------------
# Master dispatcher
# ---------------------------------------------------------------------------
def build_shot(scene_id: str, n_frames: int, hud_spec: list[dict], width: int = 960, height: int = 540, fps: int = 30, samples: int = 8):
    C.reset_scene()
    scene = C.init_scene(width, height, fps, samples, world_color=(0.025, 0.032, 0.048, 1.0), world_strength=0.25)
    scene.frame_start = 1
    scene.frame_end = max(2, n_frames)
    N = scene.frame_end
    fmid = max(2, N // 2)
    P = T.palette()
    SP = S.subsea_palette()
    env = "indoor"

    # =======================================================================
    # GLOBE / SPACE SHOTS
    # =======================================================================
    if scene_id in (
        "globe_atlantic", "coast_globe_ny", "history_1866", "globe_600_cables",
        "africa_2africa", "globe_redundancy", "latency_globe", "tonga_single_cable",
        "reliance_voyage", "night_earth_6b", "arpanet_origin_map", "uk_landing_route",
        "grand_banks_1929", "satellite_vs_cable", "satellite_cost",
    ):
        env = "space_dim"
        R = 5.0
        night = scene_id in ("night_earth_6b", "globe_redundancy", "arpanet_origin_map")
        g = T.build_globe(radius=R, night=night, rot=(0, 0, 0))
        arc_m = C.mat("Arc_Orange", "#f08a3c", rough=0.35, emission="#ff8c38", emission_strength=2.6)
        green_m = C.mat("Arc_Green", "#3ddc84", rough=0.35, emission="#3ddc84", emission_strength=2.2)

        if scene_id in ("globe_atlantic", "latency_globe"):
            for dst, lift in (("London", 1.07), ("Ireland", 1.05), ("Marseille", 1.08)):
                T.add_cable_arc(g, R, "New York", dst, arc_m, lift=lift, thickness=0.016 if dst == "London" else 0.009)
            T.add_cable_arc(g, R, "Virginia", "London", arc_m, lift=1.06, thickness=0.010)
            T.add_cable_arc(g, R, "New York", "Sao Paulo", arc_m, lift=1.06, thickness=0.010)
            _globe_arc_packet(g, R, "New York", "London", 1, N)
            ny = T.latlon_to_vec(*T.CITIES["New York"], R * 1.01)
            ld = T.latlon_to_vec(*T.CITIES["London"], R * 1.01)
            C.track("ny", ny, obj=g) if False else None
            eny = C.empty("trk_ny", ny); eny.parent = g; C.track("ny", obj=eny)
            eld = C.empty("trk_ld", ld); eld.parent = g; C.track("ld", obj=eld)
            C.animate(g, "rotation_euler", [(1, (0, 0, math.radians(-3))), (N, (0, 0, math.radians(3)))])
            C.cam_rig(T.latlon_to_vec(35, -44, 16.8), T.latlon_to_vec(40, -34, 15.6), (0, 0, 0.3), (0, 0, 0.4), 1, N, lens=42)

        elif scene_id == "coast_globe_ny":
            for dst in ("London", "Ireland", "Marseille"):
                T.add_cable_arc(g, R, "New Jersey", dst, arc_m, lift=1.06, thickness=0.014)
            _globe_arc_packet(g, R, "New Jersey", "London", 1, N)
            nj = C.empty("trk_nj", T.latlon_to_vec(*T.CITIES["New Jersey"], R * 1.01)); nj.parent = g; C.track("nj", obj=nj)
            C.animate(g, "rotation_euler", [(1, (0, 0, math.radians(-2))), (N, (0, 0, math.radians(2)))])
            C.cam_rig(T.latlon_to_vec(38, -80, 13.8), T.latlon_to_vec(41, -72, 11.8), T.latlon_to_vec(38, -60, 2.5), T.latlon_to_vec(40, -68, 3.2), 1, N, lens=45)

        elif scene_id == "history_1866":
            T.add_cable_arc(g, R, "Canada", "Ireland", arc_m, lift=1.04, thickness=0.018)
            ca = C.empty("trk_ca", T.latlon_to_vec(*T.CITIES["Canada"], R * 1.01)); ca.parent = g; C.track("ca", obj=ca)
            ie = C.empty("trk_ie", T.latlon_to_vec(*T.CITIES["Ireland"], R * 1.01)); ie.parent = g; C.track("ie", obj=ie)
            C.animate(g, "rotation_euler", [(1, (0, 0, math.radians(2))), (N, (0, 0, math.radians(-2)))])
            C.cam_rig(T.latlon_to_vec(48, -36, 16.5), T.latlon_to_vec(52, -30, 15.0), (0, 0, 0.5), (0, 0, 0.8), 1, N, lens=42)

        elif scene_id == "globe_600_cables":
            pairs = [
                ("New York", "London"), ("New York", "Marseille"), ("Virginia", "London"), ("Miami", "Sao Paulo"),
                ("Sao Paulo", "Lagos"), ("Cape Town", "Lagos"), ("Mumbai", "Marseille"), ("Singapore", "Mumbai"),
                ("Tokyo", "Los Angeles"), ("Seattle", "Tokyo"), ("Sydney", "Los Angeles"), ("Perth", "Singapore"),
                ("Singapore", "Tokyo"), ("Fiji", "Sydney"), ("Lagos", "London"), ("Durban", "Mumbai"),
            ]
            for a, b in pairs:
                T.add_cable_arc(g, R, a, b, arc_m, lift=1.04, thickness=0.011, steps=18)
            C.animate(g, "rotation_euler", [(1, (0, 0, math.radians(-18))), (N, (0, 0, math.radians(12)))])
            C.cam_rig((-8, -13, 6.5), (-6, -12, 6.0), (0, 0, 0), (0, 0, 0), 1, N, lens=38)

        elif scene_id == "africa_2africa":
            loop = ["Port Sudan", "Cairo", "Marseille", "London", "Lagos", "Mombasa", "Durban", "Cape Town", "Lagos", "Port Sudan"]
            for i in range(len(loop) - 1):
                T.add_cable_arc(g, R, loop[i], loop[i + 1], green_m if i % 2 else arc_m, lift=1.025, thickness=0.014)
            af = C.empty("trk_africa", T.latlon_to_vec(2.0, 18.0, R * 1.02)); af.parent = g; C.track("africa", obj=af)
            C.animate(g, "rotation_euler", [(1, (0, 0, math.radians(-4))), (N, (0, 0, math.radians(4)))])
            C.cam_rig(T.latlon_to_vec(4, 16, 16.5), T.latlon_to_vec(6, 20, 15.2), (0, 0, 0.2), (0, 0, 0.3), 1, N, lens=42)

        elif scene_id in ("globe_redundancy", "arpanet_origin_map", "night_earth_6b"):
            env = "space_dim"
            pairs = [
                ("New York", "London"), ("Virginia", "Frankfurt"), ("Miami", "Marseille"),
                ("Los Angeles", "Tokyo"), ("Seattle", "Tokyo"), ("Sydney", "Singapore"),
                ("Mumbai", "Singapore"), ("Lagos", "London"), ("Sao Paulo", "Lagos"),
            ]
            for i, (a, b) in enumerate(pairs):
                mat_use = C.mat("Arc_Cut", "#5a2b22", rough=0.6) if (scene_id == "globe_redundancy" and i == 0) else arc_m
                T.add_cable_arc(g, R, a, b, mat_use, lift=1.05, thickness=0.012, steps=18)
            if scene_id == "globe_redundancy":
                T.add_cable_arc(g, R, "New York", "Frankfurt", green_m, lift=1.12, thickness=0.018)
            C.animate(g, "rotation_euler", [(1, (0, 0, math.radians(-12))), (N, (0, 0, math.radians(10)))])
            C.cam_rig((-9, -13, 6.0), (-6, -12, 5.5), (0, 0, 0), (0, 0, 0), 1, N, lens=38)

        elif scene_id == "uk_landing_route":
            T.add_cable_arc(g, R, "New York", "London", arc_m, lift=1.05, thickness=0.014)
            T.add_cable_arc(g, R, "Ireland", "London", arc_m, lift=1.04, thickness=0.014)
            T.add_cable_arc(g, R, "London", "Frankfurt", arc_m, lift=1.03, thickness=0.012)
            _globe_arc_packet(g, R, "Ireland", "London", 1, N)
            C.animate(g, "rotation_euler", [(1, (0, 0, math.radians(-2))), (N, (0, 0, math.radians(2)))])
            C.cam_rig(T.latlon_to_vec(54, -12, 10.5), T.latlon_to_vec(52, -2, 9.2), T.latlon_to_vec(51, -4, 3.0), T.latlon_to_vec(51.5, 0, 4.0), 1, N, lens=48)

        elif scene_id == "tonga_single_cable":
            T.add_cable_arc(g, R, "Tonga", "Fiji", arc_m, lift=1.03, thickness=0.02)
            tg = C.empty("trk_tonga", T.latlon_to_vec(*T.CITIES["Tonga"], R * 1.01)); tg.parent = g; C.track("tonga", obj=tg)
            fj = C.empty("trk_fiji", T.latlon_to_vec(*T.CITIES["Fiji"], R * 1.01)); fj.parent = g; C.track("fiji", obj=fj)
            C.animate(g, "rotation_euler", [(1, (0, 0, math.radians(-2))), (N, (0, 0, math.radians(2)))])
            C.cam_rig(T.latlon_to_vec(-22, 178, 11.5), T.latlon_to_vec(-19, 177, 10.2), T.latlon_to_vec(-20, 178, 3.0), T.latlon_to_vec(-20, 177, 3.8), 1, N, lens=45)

        elif scene_id in ("reliance_voyage", "grand_banks_1929"):
            if scene_id == "reliance_voyage":
                T.CITIES["PNG"] = (-6.3, 147.0)
                T.add_cable_arc(g, R, "PNG", "Tonga", arc_m, lift=1.08, thickness=0.016)
                _globe_arc_packet(g, R, "PNG", "Tonga", 1, N, color="#ffcc66")
                c0, c1 = T.latlon_to_vec(-12, 165, 15.5), T.latlon_to_vec(-15, 172, 14.2)
                t0 = T.latlon_to_vec(-12, 165, 2.5)
            else:
                T.CITIES["Newfoundland"] = (47.5, -52.7)
                for dst in ("Ireland", "London"):
                    T.add_cable_arc(g, R, "Newfoundland", dst, C.mat("TelegraphArc", "#c98d52", emission="#d99858", emission_strength=1.6), lift=1.04, thickness=0.015)
                c0, c1 = T.latlon_to_vec(45, -45, 15.0), T.latlon_to_vec(47, -40, 13.8)
                t0 = T.latlon_to_vec(45, -40, 2.5)
            C.animate(g, "rotation_euler", [(1, (0, 0, math.radians(-2))), (N, (0, 0, math.radians(2)))])
            C.cam_rig(c0, c1, t0, t0, 1, N, lens=42)

        elif scene_id in ("satellite_vs_cable", "satellite_cost"):
            for a, b in (("New York", "London"), ("Los Angeles", "Tokyo"), ("Mumbai", "Singapore")):
                T.add_cable_arc(g, R, a, b, arc_m, lift=1.04, thickness=0.011)
            sat = T.build_satellite(loc=(0, 0, 0), scale=0.9)
            sat.parent = g
            sat.location = T.latlon_to_vec(38, -45, R * 1.42)
            sat.rotation_euler = (0.3, -0.4, 0.5)
            C.animate(sat, "location", [(1, T.latlon_to_vec(36, -50, R * 1.42)), (N, T.latlon_to_vec(40, -40, R * 1.42))])
            beam_m = C.mat("SatBeam", "#7fd0ff", emission="#7fd0ff", emission_strength=2.0, alpha=0.55)
            C.tube("SatDownlink", [T.latlon_to_vec(38, -45, R * 1.41), T.latlon_to_vec(40.7, -74, R * 1.01)], 0.018, beam_m, parent=g)
            C.animate(g, "rotation_euler", [(1, (0, 0, math.radians(-3))), (N, (0, 0, math.radians(3)))])
            C.cam_rig(T.latlon_to_vec(36, -46, 17.5), T.latlon_to_vec(39, -40, 16.2), (0, 0, 0.4), (0, 0, 0.6), 1, N, lens=40)

    # =======================================================================
    # DESK / PHONE / PCB SHOTS
    # =======================================================================
    elif scene_id in (
        "desk_tap_link", "phone_explode", "pcb_packets", "pcb_envelope", "pcb_sequence",
        "dns_directory", "encrypted_trace", "https_handshake", "restored_mom_call", "phone_offline_sat",
    ):
        T.build_desk()
        if scene_id == "desk_tap_link":
            ph = T.build_phone(loc=(0, 0, 0.08), rot=(0, 0, 0.22), screen="compose")
            # fingertip tap ring ripple on link
            ring_m = C.mat("TapRipple", "#4aa8ff", emission="#4aa8ff", emission_strength=2.5, alpha=0.7)
            ring = C.torus("TapRing", (0.0, -0.05, 0.105), 0.10, 0.008, ring_m, parent=ph)
            C.animate(ring, "scale", [(1, (0.3, 0.3, 1)), (int(N * 0.35), (2.2, 2.2, 1)), (N, (2.4, 2.4, 1))])
            C.cam_rig((2.8, -3.8, 4.2), (1.6, -2.4, 2.7), (0, 0, 0.1), (0.0, -0.05, 0.15), 1, N, lens=50, fstop=5.6)

        elif scene_id == "phone_explode":
            ph = T.build_phone(loc=(0, 0, 0.08), rot=(0, 0, 0.18), screen="browser", exploded=True)
            scr = C.bpy.data.objects["PhoneScreenRoot"]
            C.animate(scr, "location", [(1, (0, 0, 0.095)), (fmid, (-0.95, 0.85, 1.15)), (N, (-1.05, 0.92, 1.22))])
            soc = C.empty("trk_soc", (0.08, 0.42, 0.31)); soc.parent = ph; C.track("soc", obj=soc)
            mdm = C.empty("trk_modem", (-0.18, -0.16, 0.31)); mdm.parent = ph; C.track("modem", obj=mdm)
            C.cam_rig((3.4, -4.6, 4.2), (2.3, -3.4, 3.1), (-0.1, 0.15, 0.4), (-0.05, 0.3, 0.45), 1, N, lens=48)

        elif scene_id in ("pcb_packets", "pcb_envelope", "pcb_sequence", "encrypted_trace"):
            ph = T.build_phone(loc=(0, 0, 0.08), rot=(0, 0, 0.12), screen="browser", exploded=True)
            scr = C.bpy.data.objects["PhoneScreenRoot"]
            scr.location.z = 1.35
            scr.hide_render = True
            for ch in scr.children_recursive:
                ch.hide_render = True
            path = T.build_pcb_highway(ph, pcb_z=0.22)
            texts = {
                "pcb_packets": [("Packet #1041", "GET river.page"), ("Packet #1042", "Header + data"), ("Packet #1043", "More bytes")],
                "pcb_envelope": [("From: Your phone", "To: London 203.0.113.7"), ("From: Your phone", "To: 203.0.113.7")],
                "pcb_sequence": [("Seq #1042", "Reassemble in order"), ("Seq #1043", "Next in order")],
                "encrypted_trace": [("9C7F A631 F02B", "HTTPS encrypted"), ("81E4 55D3 0A7E", "HTTPS encrypted"), ("3DE8 9017 6AF2", "HTTPS encrypted")],
            }[scene_id]
            first_pkt = None
            for i, (l1, l2) in enumerate(texts):
                pk = T.build_packet_card(f"Pkt_{i}", l1, l2, scale=0.78)
                pk.parent = ph
                keys = []
                segs = len(path) - 1
                steps = segs * 2
                for s_i in range(steps + 1):
                    u = (s_i / steps) * segs - i * 1.9
                    u_clamped = max(0.0, min(segs - 0.001, u))
                    idx = int(u_clamped)
                    frac = u_clamped - idx
                    p0, p1 = path[idx], path[idx + 1]
                    pos = tuple(p0[d] + (p1[d] - p0[d]) * frac for d in range(3))
                    keys.append((1 + (N - 1) * s_i / steps, pos))
                C.animate(pk, "location", keys, interpolation="LINEAR")
                # orient along each segment using track-to is overkill; PCB bus is mostly vertical/horizontal
                if first_pkt is None:
                    first_pkt = pk
            C.track("pkt", obj=first_pkt)
            if scene_id == "encrypted_trace":
                card = T.make_ui_quad("MonitorCard", 1.35, 0.72, T.monitor_material(), loc=(-1.25, 0.55, 0.80))
                card.rotation_euler = (math.radians(62), 0, math.radians(22))
                C.cam_rig((2.2, -3.6, 2.8), (1.4, -2.8, 2.3), (-0.35, 0.35, 0.50), (-0.25, 0.40, 0.45), 1, N, lens=46)
            else:
                C.cam_rig((1.9, -3.1, 3.2), (1.1, -2.2, 2.7), (0.0, 0.25, 0.35), (0.0, 0.45, 0.35), 1, N, lens=48)

        elif scene_id == "dns_directory":
            ph = T.build_phone(loc=(0, 0, 0.08), rot=(0, 0, 0.2), screen="browser")
            # floating DNS directory cards above phone
            card_m = C.mat("DNSCard", "#ffffff", rough=0.35)
            C.box("DNSPanel", (0, 0.2, 1.35), (1.6, 0.06, 0.95), card_m, bevel=0.03, rot=(math.radians(18), 0, 0))
            C.text_obj("DNS_Title", "DNS Directory", (0, 0.05, 1.65), 0.11, P["chip"], rot=(math.radians(72), 0, 0), weight="Bold")
            C.text_obj("DNS_Name", "london-river.page", (0, 0.10, 1.42), 0.075, C.mat("DNSBlue", "#1a66cc", rough=0.4), rot=(math.radians(72), 0, 0), weight="SemiBold")
            C.text_obj("DNS_IP", "→  203.0.113.7", (0, 0.15, 1.20), 0.095, P["chip"], rot=(math.radians(72), 0, 0), weight="Bold")
            C.cam_rig((2.2, -3.4, 2.9), (1.3, -2.5, 2.2), (0, 0.1, 0.85), (0, 0.12, 1.05), 1, N, lens=48)

        elif scene_id == "https_handshake":
            ph = T.build_phone(loc=(-0.9, 0, 0.08), rot=(0, 0, 0.25), screen="secret")
            # distant server on right side of desk
            srv, lid, _ = T.build_server_tray(loc=(1.6, 0.4, 0.15), opened=False)
            code_m = C.mat("SecretCodeGold", "#ffd452", rough=0.3, emission="#ffd452", emission_strength=2.2)
            code_box = C.box("SecretCode", (0.35, 0.15, 0.65), (0.65, 0.32, 0.06), code_m, bevel=0.02)
            C.text_obj("SecretHex", "7F3A 91C2", (0.35, 0.15, 0.69), 0.075, P["chip"], weight="Bold")
            C.animate(code_box, "location", [(1, (-0.6, 0.1, 0.45)), (fmid, (1.4, 0.3, 0.45)), (N, (0.35, 0.15, 0.65))])
            C.track("code", obj=code_box)
            C.cam_rig((1.2, -4.2, 3.2), (0.5, -3.4, 2.5), (0.3, 0.1, 0.4), (0.3, 0.1, 0.4), 1, N, lens=48)

        elif scene_id in ("restored_mom_call", "phone_offline_sat"):
            scr_mode = "mom" if scene_id == "restored_mom_call" else "offline"
            ph = T.build_phone(loc=(0, 0, 0.08), rot=(0, 0, 0.18), screen=scr_mode)
            if scene_id == "phone_offline_sat":
                sat = T.build_satellite(loc=(-1.8, 1.2, 2.2), scale=0.35)
                C.tube("WeakSatLink", [(-1.8, 1.2, 2.1), (0, 0, 0.2)], 0.01, C.mat("WeakBeam", "#f28b82", emission="#f28b82", emission_strength=1.5, alpha=0.5))
            C.cam_rig((2.0, -3.2, 3.4), (1.2, -2.0, 2.3), (0, 0, 0.15), (0, 0, 0.15), 1, N, lens=50, fstop=5.6)

    # =======================================================================
    # HOME / CITY / ROUTING SHOTS
    # =======================================================================
    elif scene_id in ("city_fiber_street", "city_reroute", "edge_cache", "radio_to_tower", "arpanet_city" ):
        env = "outdoor_noclouds"
        T.build_city(nx=12, ny=12, seed=11)
        if scene_id in ("city_fiber_street", "radio_to_tower"):
            C.box("TowerHostRoof", (-6.0, 4.0, 2.6), (4.2, 4.2, 5.2), C.mat("TowerBrick", "#9c5a48", rough=0.8), bevel=0.04)
            tower = T.build_cell_tower((-6.0, 4.0, 5.2))
            C.track("tower", (-6.0, 4.0, 10.8))
            cols = ["#ff8c38", "#38a8ff", "#e05263"]
            for i, col in enumerate(cols):
                m = C.mat(f"StreetFiber_{i}", col, rough=0.35, emission=col, emission_strength=2.0)
                C.tube(f"StreetLine_{i}", [(-28, -2.2 + i * 0.25, 0.08), (-6, -2.2 + i * 0.25, 0.08), (-6, 4, 0.08), (28, 4 + i * 0.25, 0.08)], 0.04, m)
            if scene_id == "radio_to_tower":
                ph = T.build_phone(loc=(2.5, -5.5, 1.1), rot=(0, 0, -0.4), screen="browser")
                ph.scale = (0.6, 0.6, 0.6)
                for r in range(4):
                    arc_m2 = C.mat("RadioWave", "#8fd6ff", emission="#8fd6ff", emission_strength=2.0, alpha=0.45)
                    C.tube(f"Radio_{r}", [(2.5 - k * 1.6, -5.5 + k * 1.8, 1.2 + k * 0.9 + r * 0.12) for k in range(6)], 0.015, arc_m2)
            C.cam_rig((12, -20, 17.5), (3, -13, 13.5), (-4, 2, 5.0), (-5.5, 3.5, 7.0), 1, N, lens=42)

        elif scene_id == "city_reroute":
            # X-ray frosted city + colored multi-path packet routes (reference Part 2 18-53s)
            xr = C.mat("CityXRay", "#b6c5d6", rough=0.45, coat=0.25)
            bld = C.bpy.data.objects.get("CityBuildings")
            if bld:
                bld.data.materials.clear()
                bld.data.materials.append(xr)
            routes = [
                ("#2ecc71", [(-24, -18, 0.5), (-10, -8, 2.0), (0, -2, 1.5), (14, 10, 2.2), (24, 18, 0.5)]),
                ("#9b59b6", [(-24, -18, 0.5), (-14, 6, 2.2), (4, 8, 1.8), (24, 18, 0.5)]),
                ("#f39c12", [(-24, -18, 0.5), (-2, -14, 2.0), (12, -4, 2.4), (24, 18, 0.5)]),
                ("#3498db", [(-24, -18, 0.5), (-18, -2, 1.6), (8, 4, 2.0), (24, 18, 0.5)]),
            ]
            for i, (col, pts) in enumerate(routes):
                m = C.mat(f"Reroute_{i}", col, rough=0.35, emission=col, emission_strength=2.4)
                C.tube(f"RoutePath_{i}", pts, 0.07, m)
            C.cam_rig((10, -30, 34), (6, -26, 30), (0, 0, 0), (2, 2, 0), 1, N, lens=42)

        elif scene_id == "edge_cache":
            rk = T.build_server_rack((4.0, -2.0, 0.1), name="EdgeCacheRack", highlight_u=8)
            m = C.mat("EdgeRoute", "#3ddc84", rough=0.35, emission="#3ddc84", emission_strength=2.5)
            C.tube("EdgeShortPath", [(-12, -8, 0.3), (0, -4, 0.4), (4.0, -3.2, 1.8)], 0.07, m)
            C.cam_rig((13, -17, 15.0), (9, -12, 11.0), (2, -2, 1.8), (3.5, -2, 2.0), 1, N, lens=42)

    elif scene_id in ("living_room_wifi", "wall_cables"):
        T.build_living_room()
        if scene_id == "living_room_wifi":
            ph = T.build_phone(loc=(-1.2, -1.2, 0.55), rot=(0, 0, 0.3), screen="browser")
            ph.scale = (0.45, 0.45, 0.45)
            wave_m = C.mat("WiFiWave", "#6ec6ff", emission="#6ec6ff", emission_strength=1.8, alpha=0.4)
            for r in range(4):
                ring = C.torus(f"WiFiRing_{r}", (-4.2, 3.0, 1.3), 0.5 + r * 0.55, 0.018, wave_m, rot=(math.pi / 2, 0, 0))
                C.animate(ring, "scale", [(1, (0.3, 0.3, 0.3)), (N, (1.4, 1.4, 1.4))])
            C.cam_rig((2.8, -5.5, 3.6), (0.8, -3.5, 2.6), (-2.2, 1.5, 1.0), (-3.0, 2.0, 1.1), 1, N, lens=40)
        else:
            # close-up on brick wall conduits: copper pair, coax TV cable, fiber
            C.track("coax", (-2.6, 3.68, 1.62))
            fm = C.mat("WallFiber", "#ffd76a", emission="#ffd76a", emission_strength=3.5)
            C.cyl("WallFiberIn", (-1.7, 3.70, 1.25), 0.035, 0.45, fm, rot=(math.pi / 2, 0, 0))
            C.track("fiber_in", (-1.7, 3.66, 1.25))
            cu = C.cyl("CopperPhone", (-3.4, 3.70, 1.95), 0.035, 0.4, P["copper"], rot=(math.pi / 2, 0, 0))
            C.cam_rig((0.8, -0.8, 2.4), (-0.6, 0.2, 1.9), (-2.5, 3.7, 1.55), (-2.5, 3.7, 1.55), 1, N, lens=48)

    elif scene_id in ("underground_laser", "return_journey"):
        env = "outdoor_noclouds"
        # Stratified street cutaway with glowing fiber conduits underneath
        C.box("AsphaltSlab", (0, 1.5, 0.15), (26, 5, 0.3), P["asphalt"], bevel=0.02)
        for i, mname in enumerate(("strata1", "strata2", "strata3")):
            C.box(f"StreetStrata_{i}", (0, 1.5, -0.3 - i * 0.6), (26, 5, 0.62), SP[mname], bevel=0.01)
        laser, l_anc = T.build_laser_module(loc=(-8.5, -1.55, -0.75))
        C.track("laser", l_anc)
        fm = C.mat("UndergroundFiberGlow", "#ffd76a", emission="#ffd76a", emission_strength=4.0)
        C.tube("BuriedFiber", [(-8.0, -1.55, -0.53), (12.0, -1.55, -0.53)], 0.05, SP["cladding"])
        for k in range(4):
            pulse = C.sphere(f"FiberFlash_{k}", (0, 0, 0), 0.09, fm, scale=(3.0, 1, 1), segments=12, rings=6)
            C.animate(pulse, "location", [(1, (-8.0 + k * 2.5, -1.55, -0.53)), (N, (10.0 + k * 2.5, -1.55, -0.53))], interpolation="LINEAR")
        C.cam_rig((-4.5, -10.5, 1.8), (1.5, -9.5, 1.4), (-2.5, -1.4, -0.5), (1.5, -1.4, -0.5), 1, N, lens=42)

    elif scene_id in ("router_sorting", "ixp_hall", "isp_monitor", "cold_aisle"):
        _cold_aisle_hall(n_rows=4, racks_per_row=8)
        if scene_id == "router_sorting":
            C.track("router", (0.0, 1.35, 2.6))
            for k, col in enumerate(("#ff9d3c", "#38a8ff", "#3ddc84")):
                m = C.mat(f"SortTrace_{k}", col, emission=col, emission_strength=2.5)
                C.tube(f"SortIn_{k}", [(-9, -2.5 + k * 0.2, 2.4), (0, -2.5, 2.4)], 0.03, m)
                C.tube(f"SortOut_{k}", [(0, -2.5, 2.4), (9, -2.5 + (k - 1) * 4.8, 2.4)], 0.03, m)
            C.cam_rig((6.5, 0.0, 2.4), (3.0, 0.0, 2.6), (0, 0.8, 2.3), (-2, 0.8, 2.4), 1, N, lens=32)
        elif scene_id == "ixp_hall":
            C.track("switch", (-1.0, 1.35, 3.2))
            for k, col in enumerate(("#ff9d3c", "#38a8ff", "#9b5de5", "#3ddc84")):
                m = C.mat(f"IXP_{k}", col, emission=col, emission_strength=2.2)
                C.tube(f"IXPOverhead_{k}", [(-8, -7.5 + k * 0.3, 5.0), (0, -2.5 + k * 0.3, 5.05), (8, 2.5 + k * 0.3, 5.0)], 0.035, m)
            C.cam_rig((8.5, 0.0, 2.8), (4.5, 0.0, 3.0), (-1.0, 0.0, 2.8), (-4.0, 0.0, 3.0), 1, N, lens=30)
        elif scene_id == "isp_monitor":
            card = T.make_ui_quad("ISPMonitor", 2.6, 1.39, T.monitor_material(), loc=(0, -11.2, 2.4))
            card.rotation_euler = (math.pi / 2, 0, 0)
            C.cam_rig((1.0, -17.2, 2.9), (0.4, -16.2, 2.7), (0, -11.2, 2.4), (0, -11.2, 2.4), 1, N, lens=50)
        else:
            C.cam_rig((7.5, 0.0, 1.9), (3.5, 0.0, 2.2), (-2.0, 0.0, 2.0), (-5.0, 0.0, 2.3), 1, N, lens=28)

    # =======================================================================
    # SUBSEA CUTAWAY / SHIPS / PLOW / HAZARDS / REPAIR
    # =======================================================================
    elif scene_id in (
        "ship_cutaway_cost", "shore_landing_floats", "undersea_plow", "continental_drop",
        "reliance_ship", "ship_tension_control", "ship_investment", "trawler_anchor",
        "storm_anchor_2002", "repair_grapple", "volcano_island", "tonga_eruption",
        "outro_island_zoom", "congo_turbidity", "underwater_avalanche", "buried_72ft",
        "blackout_7min", "shattered_cable", "shark_myth",
        "abyss_hose_teaser", "landing_station",
    ):
        env = "outdoor"
        if scene_id == "landing_station":
            env = "outdoor_noclouds"
            C.box("GrassPlot", (0, 0, -0.1), (28, 22, 0.2), SP["grass"], bevel=0.02)
            C.box("SandPatch", (0, 0, 0.02), (16, 12, 0.1), SP["sand"], bevel=0.03)
            xr = T.xray_mat("StationXRay", "#9ccbf0", 0.25)
            C.box("StationShell", (-1.5, 0, 1.4), (5.0, 3.6, 2.8), xr, bevel=0.04)
            for i in range(3):
                lr = T.build_server_rack((-2.8 + i * 1.3, 0.4, 0.08), name=f"LandingRack_{i}")
                lr.scale = (0.48, 0.48, 0.48)
            C.box("RedBarn", (4.2, 1.5, 1.3), (4.0, 3.5, 2.6), C.mat("BarnRed", "#8e2f24", rough=0.7), bevel=0.04)
            C.tube("BeachCable", [(1.0, 0, 0.3), (8.0, -1.0, 0.15), (14.0, -2.0, 0.1)], 0.10, P["black_poly"])
            C.track("station", (-1.5, 0, 2.9))
            C.cam_rig((12.0, -17.5, 11.0), (8.0, -13.5, 8.5), (0.5, 0, 1.2), (-0.5, 0, 1.3), 1, N, lens=42)

        elif scene_id in ("volcano_island", "tonga_eruption", "outro_island_zoom", "blackout_7min"):
            C.box("OceanPlane", (0, 0, -0.05), (70, 70, 0.1), SP["water"], bevel=0)
            erupt = scene_id in ("tonga_eruption", "blackout_7min")
            isl, plume = S.build_volcano_island(radius=5.0, erupting=erupt)
            # sister volcanic cones to the left (reference Part 5 152s)
            if erupt:
                isl2, _ = S.build_volcano_island(loc=(-8.5, 1.5, -0.1), radius=2.4, erupting=True)
                C.animate(plume, "scale", [(1, (0.25, 0.25, 0.25)), (fmid, (1.05, 1.05, 1.05)), (N, (1.2, 1.2, 1.2))])
                if scene_id == "blackout_7min":
                    C.set_sky_world(top=(0.18, 0.16, 0.15, 1), horizon=(0.55, 0.45, 0.38, 1), strength=0.45)
            if scene_id == "outro_island_zoom":
                C.cam_rig((10, -14, 9.0), (22, -32, 20.0), (0, 0, 1.2), (0, 0, 1.0), 1, N, lens=42)
            elif erupt:
                C.cam_rig((14, -20, 8.5), (10, -15, 7.5), (-1.5, 0, 4.2), (-1.0, 0, 4.8), 1, N, lens=40)
            else:
                C.cam_rig((11, -15, 8.0), (8.0, -11, 6.2), (0, 0, 1.2), (0, 0, 1.4), 1, N, lens=42)

        elif scene_id in ("shark_myth", "abyss_hose_teaser", "shattered_cable", "buried_72ft", "underwater_avalanche", "congo_turbidity"):
            S.build_seabed_cutaway(length=36, width=16, depth=5.0, water_depth=6.0, beach=False)
            if scene_id == "shark_myth":
                C.tube("IntactCable", [(-16, 0, 0.14), (0, 0.3, 0.14), (20, -0.5, -2.0)], 0.08, P["black_poly"])
                sh = S.build_shark(loc=(-6, -2.5, 1.2))
                C.animate(sh, "location", [(1, (-7, -2.5, 1.2)), (N, (8, -1.5, 1.4))])
                C.animate(sh, "rotation_euler", [(1, (0, 0, 0.05)), (N, (0, 0, 0.05))])
                C.cam_rig((-2.0, -12.5, 6.5), (2.0, -11.0, 5.5), (-1.0, -1.5, 0.9), (1.5, -1.5, 1.0), 1, N, lens=40)
            elif scene_id == "abyss_hose_teaser":
                S.build_garden_hose(loc=(-1.5, 0.9, 0.25), length=3.2)
                S.build_cable_teardown(loc=(-1.2, -0.6, 0.24), exploded=False)
                C.cam_rig((3.5, -7.5, 4.8), (2.0, -6.0, 3.8), (0, 0, 0.2), (0, 0, 0.2), 1, N, lens=45)
            else:
                # broken / turbidity cable scenes
                red = C.mat("CutGlow", "#ff4d4d", emission="#ff4d4d", emission_strength=4.0)
                C.tube("Cable_Left", [(-16, 0, 0.14), (-1.2, 0, 0.14)], 0.08, P["black_poly"])
                C.tube("Cable_Right", [(1.4, 0.6, 0.14), (18, 0.6, -1.0)], 0.08, P["black_poly"])
                C.sphere("BreakSparkL", (-1.2, 0, 0.14), 0.12, red, segments=12, rings=6)
                C.sphere("BreakSparkR", (1.4, 0.6, 0.14), 0.12, red, segments=12, rings=6)
                if scene_id in ("underwater_avalanche", "congo_turbidity"):
                    flow = C.empty("TurbidityFlow", (-10, 2.5, 0.5))
                    rng = random.Random(5)
                    for i in range(14):
                        C.sphere(f"Mud_{i}", (i * 0.8, rng.uniform(-1.0, 1.0), rng.uniform(0.0, 0.6)), rng.uniform(0.5, 1.0), SP["mudflow"], scale=(1.4, 1.1, 0.7), segments=12, rings=6, parent=flow)
                    C.animate(flow, "location", [(1, (-12, 2.5, 0.5)), (N, (4, 1.0, 0.3))])
                if scene_id == "buried_72ft":
                    for i in range(8):
                        C.sphere(f"Rubble_{i}", (-1.0 + i * 0.4, 0.2, 0.3), 0.45, SP["rock"], scale=(1.2, 1.0, 0.8), segments=12, rings=6)
                C.cam_rig((3.5, -10.5, 6.5), (1.5, -8.5, 5.0), (0, 0.2, 0.3), (0, 0.2, 0.3), 1, N, lens=42)

        else:
            # Full ocean cross-section with ship on surface & cable descending to seabed
            seabed, wz = S.build_seabed_cutaway(length=36, width=16, depth=5.0, water_depth=6.0, beach=True)
            storm = scene_id == "storm_anchor_2002"
            ship_loc = (2.0, 0.5, wz + 0.05)
            if storm:
                ship = S.build_cable_ship(loc=ship_loc, scale=0.9, containers=True)
                env = "storm"
                C.set_sky_world(top=(0.16, 0.20, 0.26, 1), horizon=(0.45, 0.50, 0.56, 1), strength=0.45)
                C.sun_light("StormSun", rot=(0.9, 0.2, -0.5), energy=1.0)
                C.animate(ship, "rotation_euler", [(1, (0.08, 0.04, 0)), (fmid, (-0.10, -0.05, 0)), (N, (0.08, 0.03, 0))])
            else:
                ship = S.build_cable_ship(loc=ship_loc, scale=0.9)
            C.track("ship", (2.0, 0.5, wz + 3.2))
            # payout cable from stern to seabed and along sand
            C.tube("PayoutCable", [(-2.0, 0.5, wz + 1.1), (-5.5, 0.3, 2.5), (-9.0, 0.0, 0.15), (-18.0, -0.5, 0.15)], 0.07, P["black_poly"])
            C.tube("SeawardCable", [(-9.0, 0.0, 0.15), (4.0, 0.0, 0.15), (16.0, 0.0, -2.8), (26.0, 0.0, -6.0)], 0.07, P["black_poly"])

            if scene_id == "undersea_plow":
                plow = S.build_plow(loc=(-5.0, -1.8, 0.10))
                C.tube("PlowTowWire", [(-2.0, 0.5, wz + 1.0), (-1.8, -1.8, 0.9)], 0.025, P["steel"])
                C.animate(plow, "location", [(1, (-6.5, -1.8, 0.10)), (N, (-2.5, -1.8, 0.10))])
            if scene_id in ("trawler_anchor", "storm_anchor_2002", "repair_grapple"):
                anc = S.build_anchor(loc=(-3.0, -1.2, 0.15), scale=0.85)
                C.tube("AnchorChain", [(-3.0, -1.2, 2.2), (-1.0, -0.5, wz)], 0.03, P["steel"])
                C.animate(anc, "location", [(1, (-4.5, -1.2, 0.15)), (N, (-1.5, -1.2, 0.15))])
            if scene_id == "shore_landing_floats":
                for i in range(8):
                    C.sphere(f"Float_{i}", (-12.0 - i * 1.1, -1.2, wz + 0.1), 0.28, SP["crane_orange"], segments=14, rings=8)
            C.cam_rig((12.0, -30.0, 16.5), (7.5, -26.5, 14.5), (-2.5, 0.0, 1.8), (-2.0, 0.0, 1.8), 1, N, lens=40)

    elif scene_id in ("armored_shore_cable", "hose_vs_cable", "cable_layers", "deck_splice"):
        env = "outdoor_noclouds"
        _sand_floor((26, 18))
        if scene_id in ("hose_vs_cable", "cable_layers"):
            S.build_garden_hose(loc=(0, 1.35, 0.20), length=4.2)
            _, anc = S.build_cable_teardown(loc=(0, -0.35, 0.24))
            for k, v in anc.items():
                C.track(k, v)
            if scene_id == "cable_layers":
                C.cam_rig((1.2, -6.4, 5.4), (3.6, -5.6, 4.2), (0.2, 0.1, 0.2), (1.6, -0.1, 0.2), 1, N, lens=46)
            else:
                C.cam_rig((5.4, -8.0, 5.8), (3.8, -6.6, 4.8), (0.0, 0.3, 0.15), (0.2, 0.2, 0.15), 1, N, lens=42)
        elif scene_id == "armored_shore_cable":
            _, anc = S.build_cable_teardown(loc=(0, 0, 0.26))
            # extra heavy outer armor braid around jacket
            for i in range(14):
                a = 2 * math.pi * i / 14
                C.cyl(f"ShoreArmor_{i}", (-2.4, 0.23 * math.cos(a), 0.26 + 0.23 * math.sin(a)), 0.028, 2.3, P["alu"], rot=(0, math.pi / 2, 0))
            C.track("armor", (-2.4, 0, 0.52))
            C.cam_rig((0.5, -4.8, 3.8), (-1.2, -3.8, 2.9), (-1.2, 0, 0.25), (-1.8, 0, 0.25), 1, N, lens=50)
        else:
            # deck splice: steel ship deck + yellow drum + two orange-vest crew + fresh cable
            deck_m = C.mat("ShipDeckMatte", "#8a95a3", metallic=0.2, rough=0.55)
            C.box("ShipDeck", (0, 0, -0.02), (36, 26, 0.12), deck_m, bevel=0.02)
            C.cyl("SpliceDrum", (0, 3.2, 0.75), 1.1, 1.2, P["yellow"], bevel=0.05)
            S.build_cable_teardown(loc=(0, -0.5, 0.22))
            for sx in (-1.4, 1.4):
                C.cyl(f"CrewTorso_{sx}", (sx, 0.8, 1.05), 0.22, 0.65, SP["crane_orange"], bevel=0.05)
                C.sphere(f"CrewHelmet_{sx}", (sx, 0.8, 1.52), 0.15, SP["rov_yellow"], segments=16, rings=8)
                C.cyl(f"CrewLegs_{sx}", (sx, 0.8, 0.4), 0.18, 0.75, P["chip"], bevel=0.03)
            C.cam_rig((5.5, -8.5, 5.5), (3.5, -6.5, 4.2), (0, 0.2, 0.7), (0, 0.0, 0.6), 1, N, lens=44)

    elif scene_id == "rov_reburial":
        env = "outdoor_noclouds"
        _sand_floor((26, 18))
        rov = S.build_rov(loc=(0, 1.2, 1.1))
        C.tube("RovCable", [(-12, -0.6, 0.08), (12, -0.6, 0.08)], 0.07, P["black_poly"])
        C.animate(rov, "location", [(1, (-2.5, 1.0, 1.1)), (N, (2.5, 1.0, 1.1))])
        C.cam_rig((4.5, -6.5, 4.2), (2.0, -5.2, 3.2), (0, 0.2, 0.8), (0.5, 0.2, 0.7), 1, N, lens=45)

    # =======================================================================
    # FIBER OPTICS / WDM / REPEATERS / CAPACITY
    # =======================================================================
    elif scene_id in ("hair_fibers_teaser", "fibers_16"):
        env = "outdoor_noclouds"
        _sand_floor((22, 16))
        _, anc = S.build_hair_vs_fibers(loc=(0, 0, 0.12))
        C.track("hair", anc["hair"])
        C.track("fibers", anc["fibers"])
        if scene_id == "fibers_16":
            for i in range(8):
                col = S.FIBER_COLORS[i]
                fm = C.mat(f"ExtraFiber_{i}", col, rough=0.25, emission=col, emission_strength=0.35)
                y = 0.62 + i * 0.07
                C.tube(f"ExtraFiberLine_{i}", [(-2.5, y, 0.14), (2.5, y, 0.14)], 0.011, fm)
        C.cam_rig((3.2, -4.8, 3.2), (1.6, -3.6, 2.3), (0, 0.3, 0.1), (0.2, 0.35, 0.1), 1, N, lens=50)

    elif scene_id in ("fiber_tir", "fiber_speed", "wdm_streams"):
        env = "outdoor_noclouds"
        _sand_floor((26, 16))
        wdm = scene_id == "wdm_streams"
        root, ray, pts, pulses, anc = S.build_fiber_tir(loc=(0, 0, 0.42), length=9.0, wdm=wdm)
        C.track("core", anc["core"])
        C.track("cladding", anc["cladding"])
        if wdm:
            ray.hide_render = True
            for p in pulses:
                p.hide_render = True
        else:
            for k, p in enumerate(pulses):
                keys = []
                mseg = len(pts) - 1
                for s_i in range(mseg * 2 + 1):
                    u = (s_i / (mseg * 2)) * mseg - k * 1.5
                    u = max(0.0, min(mseg - 0.001, u))
                    i = int(u); fr = u - i
                    pos = tuple(pts[i][d] + (pts[i + 1][d] - pts[i][d]) * fr for d in range(3))
                    keys.append((1 + (N - 1) * s_i / (mseg * 2), pos))
                C.animate(p, "location", keys, interpolation="LINEAR")
        C.cam_rig((-2.8, -7.2, 3.2), (2.2, -6.6, 2.8), (-1.0, 0, 0.42), (1.0, 0, 0.42), 1, N, lens=44)

    elif scene_id == "video_wall_capacity":
        wall = T.build_video_wall(cols=18, rows=10, loc=(0, 0, 2.2))
        C.cam_rig((2.5, -9.5, 2.8), (-1.5, -7.8, 2.2), (0, 0, 2.2), (0, 0, 2.2), 1, N, lens=42)

    elif scene_id in ("attenuation_37mi", "repeater_chain", "repeater_teardown", "repeater_power", "branching_unit"):
        env = "outdoor_noclouds"
        _sand_floor((30, 18))
        if scene_id in ("repeater_teardown", "repeater_power"):
            rep, shell, tray, pump_anc = S.build_repeater(loc=(0, 0.4, 0.60), opened=True)
            C.animate(shell, "location", [(1, (0, 0.3, 0.60)), (fmid, (0, 0.3, 1.85)), (N, (0, 0.3, 1.95))])
            C.track("pump", pump_anc)
            if scene_id == "repeater_power":
                volt = C.mat("PowerCopperGlow", "#ffcf4d", emission="#ffcf4d", emission_strength=2.5)
                C.tube("PowerLine", [(-5.0, 0.4, 0.32), (5.0, 0.4, 0.32)], 0.025, volt)
            C.cam_rig((3.8, -5.6, 3.8), (2.2, -4.2, 2.8), (0, -0.2, 0.7), (0, -0.35, 0.7), 1, N, lens=46)
        elif scene_id == "branching_unit":
            bu, lid = S.build_branching_unit(loc=(0, 0, 0.35), opened=True)
            C.animate(lid, "location", [(1, (0, 0.3, 0.4)), (fmid, (0, 1.1, 1.1)), (N, (0, 1.2, 1.15))])
            C.track("bu", (0, 0, 0.75))
            C.cam_rig((5.2, -8.2, 5.8), (3.6, -6.6, 4.6), (0, 0.2, 0.5), (0, 0.2, 0.5), 1, N, lens=46)
        else:
            # chain of repeaters fading into distance
            C.tube("LongCable", [(-14, 0, 0.2), (14, 0, 0.2)], 0.06, P["black_poly"])
            for i in range(4):
                x = -9.0 + i * 6.0
                rep, _, _, _ = S.build_repeater(loc=(x, 0, 0.55), opened=False)
            dim = C.mat("AttenDim", "#7a4a2a", emission="#ff9d3c", emission_strength=0.6)
            bright = C.mat("AttenBright", "#ffd76a", emission="#ffd76a", emission_strength=4.0)
            pulse = C.sphere("AttenPulse", (-10, 0, 0.28), 0.14, bright, scale=(2.5, 1, 1), segments=14, rings=8)
            C.animate(pulse, "location", [(1, (-10, 0, 0.28)), (N, (10, 0, 0.28))], interpolation="LINEAR")
            C.cam_rig((-5.0, -11.5, 5.5), (2.0, -9.5, 4.5), (0, 0, 0.4), (2.0, 0, 0.4), 1, N, lens=44)

    # =======================================================================
    # DATA CENTERS / SERVER TRAY
    # =======================================================================
    elif scene_id in ("datacenter_campus", "datacenter_cooling"):
        env = "outdoor"
        campus, fans = S.build_datacenter_campus()
        C.track("dc", (0, -6.6, 4.2))
        for f in fans:
            C.animate(f, "rotation_euler", [(1, (0, 0, 0)), (N, (0, 0, math.radians(720)))], index=-1, interpolation="LINEAR")
        if scene_id == "datacenter_cooling":
            C.cam_rig((10, -14, 11.5), (5.5, -9.5, 8.5), (0, 0, 4.5), (0, -1.0, 4.9), 1, N, lens=44)
        else:
            C.cam_rig((22, -26, 16.0), (16, -20, 12.5), (0, 0, 2.2), (0, 0, 2.5), 1, N, lens=42)

    elif scene_id in ("server_pullout", "light_detector", "server_response_pcb"):
        _cold_aisle_hall(n_rows=4, racks_per_row=8)
        tray, lid, anc = T.build_server_tray(loc=(0.0, -10.6, 2.1), opened=True)
        C.animate(lid, "location", [(1, (0, 0, 0.33)), (fmid, (0, 0.4, 0.85)), (N, (0, 0.45, 0.90))])
        for k in ("cpu", "mem", "storage", "detector"):
            e = C.empty(f"trk_{k}", anc[k]); e.parent = tray; C.track(k, obj=e)
        if scene_id == "light_detector":
            fm = C.mat("FiberToDetector", "#ffd76a", emission="#ffd76a", emission_strength=4.5)
            C.tube("PatchToDet", [(-1.8, -9.4, 2.8), (0.36, -9.94, 2.32)], 0.025, P["fiber_yellow"])
            C.cam_rig((1.8, -13.0, 3.2), (1.1, -12.0, 2.9), (0.36, -10.0, 2.3), (0.36, -10.0, 2.3), 1, N, lens=55)
        elif scene_id == "server_response_pcb":
            pk = T.build_packet_card("ReplyPkt", "From: London", "To: Your phone", scale=1.2)
            pk.parent = tray
            C.animate(pk, "location", [(1, (-0.4, 0.6, 0.38)), (N, (0.36, 0.66, 0.38))])
            C.cam_rig((2.2, -14.2, 3.9), (1.4, -13.0, 3.4), (0.0, -10.4, 2.3), (0.1, -10.3, 2.3), 1, N, lens=48)
        else:
            C.cam_rig((2.6, -14.6, 4.2), (1.6, -13.2, 3.5), (0.0, -10.5, 2.3), (0.0, -10.4, 2.3), 1, N, lens=48)

    # =======================================================================
    # 1969 ARPANET ROOM
    # =======================================================================
    elif scene_id in ("arpanet_1969", "arpanet_lo"):
        room, txt_objs, crt = S.build_arpanet_room()
        for i, t in enumerate(txt_objs):
            t.hide_render = i > (2 if scene_id == "arpanet_1969" else 3)
        if scene_id == "arpanet_lo":
            C.animate(txt_objs[4], "hide_render", [(1, True), (fmid, True), (fmid + 1, False)], interpolation="CONSTANT")
            C.cam_rig((2.15, -3.35, 1.75), (1.65, -2.85, 1.55), (0.72, -0.81, 1.28), (0.68, -0.81, 1.22), 1, N, lens=48)
        else:
            C.cam_rig((4.8, -5.5, 3.0), (3.2, -4.2, 2.4), (-0.6, 0.8, 1.2), (0.2, 0.2, 1.2), 1, N, lens=40)

    else:
        raise ValueError(f"Unknown scene_id: {scene_id}")

    # Apply lighting preset (unless overridden by storm/custom sky)
    if env == "storm":
        pass
    elif env == "outdoor":
        _env_outdoor()
    elif env == "outdoor_noclouds":
        _env_outdoor(clouds=False)
    elif env == "space_dim":
        cam0 = scene.camera.location.copy() if scene.camera else C.Vector((0, -10, 6))
        ld = C.sun_light("SunSpace", energy=2.0, angle=0.06)
        C.look_at(ld, (0, 0, 0))
        d = -cam0.normalized() + C.Vector((0.25, 0.0, -0.35))
        ld.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    else:
        _env_indoor()

    # Lighten indoor hall ambient so dark racks read clearly
    if scene_id in ("router_sorting", "ixp_hall", "isp_monitor", "cold_aisle", "server_pullout", "light_detector", "server_response_pcb"):
        C.bpy.context.scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.65
        C.bpy.context.scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.55, 0.62, 0.75, 1.0)

    # Reference editing rhythm (~4.2s mean shot): long tabletop/hall/seabed shots get
    # a clean mid-shot angle punch-in with zero-shutter cut frame (no cross-cut smear).
    if N >= 210 and scene_id in {"phone_explode", "cable_layers", "hose_vs_cable", "repeater_power", "branching_unit", "datacenter_cooling", "hair_fibers_teaser", "fibers_16", "congo_turbidity", "underwater_avalanche", "shattered_cable", "buried_72ft", "repeater_teardown"}:
        _apply_mid_cut(scene, N)

    _safe_anchors(hud_spec, focus=(0, 0, 0.6))
    return scene


def _apply_mid_cut(scene, N: int) -> None:
    fcut = N // 2
    cam = scene.camera
    tgt = C.bpy.data.objects.get("CamTarget")
    if cam is None or tgt is None:
        return
    samples = {}
    for f in (1, fcut - 1, fcut, N):
        scene.frame_set(f)
        samples[f] = (tuple(cam.location), tuple(tgt.location))
    lens = cam.data.lens
    dof_on = cam.data.dof.use_dof
    fstop = cam.data.dof.aperture_fstop
    C.bpy.data.objects.remove(cam, do_unlink=True)
    C.bpy.data.objects.remove(tgt, do_unlink=True)

    p_a0, t_a0 = samples[1]
    p_a1, t_a1 = samples[fcut - 1]
    _, t_b0 = samples[fcut]
    _, t_b1 = samples[N]
    # New angle: orbit ~24 deg around target and move 22% closer
    v = C.Vector(p_a1) - C.Vector(t_a1)
    ang = math.radians(24.0)
    vx = v.x * math.cos(ang) - v.y * math.sin(ang)
    vy = v.x * math.sin(ang) + v.y * math.cos(ang)
    v2 = C.Vector((vx, vy, v.z * 0.92 + 0.08)) * 0.78
    p_b0 = tuple(C.Vector(t_b0) + v2)
    p_b1 = tuple(C.Vector(t_b1) + v2 * 0.90)

    new_cam, new_tgt = C.punch_cut_rig(
        [
            {"f0": 1, "f1": fcut - 1, "pos0": p_a0, "pos1": p_a1, "tgt0": t_a0, "tgt1": t_a1, "lens": lens},
            {"f0": fcut, "f1": N, "pos0": p_b0, "pos1": p_b1, "tgt0": t_b0, "tgt1": t_b1, "lens": lens * 1.06},
        ]
    )
    if dof_on:
        new_cam.data.dof.use_dof = True
        new_cam.data.dof.focus_object = new_tgt
        new_cam.data.dof.aperture_fstop = fstop
    # Zero shutter on cut frame only (RenderSettings animates via Scene.animation_data)
    for fr, val in [(1, 0.45), (fcut - 1, 0.45), (fcut, 0.0), (fcut + 1, 0.45), (N, 0.45)]:
        scene.render.motion_blur_shutter = val
        scene.render.keyframe_insert(data_path="motion_blur_shutter", frame=fr)
    for fc in C._iter_fcurves(scene):
        if fc.data_path == "render.motion_blur_shutter":
            for kp in fc.keyframe_points:
                kp.interpolation = "CONSTANT"
    scene.frame_set(1)
