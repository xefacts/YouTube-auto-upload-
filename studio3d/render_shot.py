"""render_shot.py — Stateless parallel chunk renderer & QA contact-sheet generator.

Usage:
  # Render frames 1..45 of episode 1 shot 7 -> composited 720p MP4 chunk
  python -m studio3d.render_shot --ep 1 --shot 7 --c0 1 --c1 45 --out work/render

  # Render a 3-frame HUD contact strip for QA of one shot
  python -m studio3d.render_shot --ep 1 --shot 7 --contact --out work/qa_shots

  # Save the .blend project file for a shot
  python -m studio3d.render_shot --ep 1 --shot 7 --save-blend artifacts/blends
"""
from __future__ import annotations

import argparse
import json
import shutil
import time
from pathlib import Path

from PIL import Image, ImageDraw

from .engine import core as C
from .engine.hud import HUDCompositor, encode_frames, font, sorted_pngs
from .scenes.builder import build_shot

ROOT = Path(__file__).resolve().parents[1]


def load_timeline(ep: int) -> dict:
    p = ROOT / "studio3d" / "manifests" / "timelines" / f"ep{ep:02d}_timeline.json"
    return json.loads(p.read_text())


def render_chunk(ep: int, shot_idx: int, c0: int, c1: int, out_dir: Path, samples: int = 8, keep_frames: bool = False):
    tl = load_timeline(ep)
    sh = tl["shots"][shot_idx]
    c0 = max(1, c0)
    c1 = min(sh["n_frames"], c1)
    assert c0 <= c1, f"empty chunk {c0}..{c1} (shot frames={sh['n_frames']})"
    W, H = tl.get("render_width", 960), tl.get("render_height", 540)
    OW, OH = tl.get("output_width", 1280), tl.get("output_height", 720)

    t0 = time.time()
    scene = build_shot(sh["scene_id"], sh["n_frames"], sh["hud_local"], width=W, height=H, fps=tl["fps"], samples=samples)
    scene.frame_start = c0
    scene.frame_end = c1

    chunk_id = f"ep{ep:02d}_s{shot_idx:02d}_{c0:04d}_{c1:04d}"
    work_dir = out_dir / "tmp" / chunk_id
    frames_dir = work_dir / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(frames_dir / "f_")

    tracks_path = work_dir / "tracks.json"
    C.bake_tracks(tracks_path, c0, c1, out_w=OW, out_h=OH)
    t_build = time.time() - t0

    t1 = time.time()
    C.bpy.ops.render.render(animation=True)
    t_render = time.time() - t1

    pngs = sorted_pngs(frames_dir)
    if len(pngs) != (c1 - c0 + 1):
        raise RuntimeError(f"Expected {c1 - c0 + 1} frames, got {len(pngs)} in {frames_dir}")
    out_mp4 = out_dir / "chunks" / f"{chunk_id}.mp4"
    t2 = time.time()
    encode_frames(
        pngs, out_mp4, labels=sh["hud_local"], tracks_path=tracks_path,
        first_frame=c0, fps=tl["fps"], out_w=OW, out_h=OH, crf=17, preset="fast",
    )
    t_encode = time.time() - t2
    if not keep_frames:
        shutil.rmtree(work_dir, ignore_errors=True)
    stats = {
        "chunk": chunk_id, "frames": len(pngs), "build_s": round(t_build, 2),
        "render_s": round(t_render, 2), "sec_per_frame": round(t_render / len(pngs), 3),
        "encode_s": round(t_encode, 2), "mp4": str(out_mp4),
    }
    print("CHUNK_DONE " + json.dumps(stats), flush=True)
    return out_mp4, stats


def render_contact(ep: int, shot_idx: int, out_dir: Path, samples: int = 8):
    tl = load_timeline(ep)
    sh = tl["shots"][shot_idx]
    W, H = 960, 540
    OW, OH = 1280, 720
    t0 = time.time()
    scene = build_shot(sh["scene_id"], sh["n_frames"], sh["hud_local"], width=W, height=H, fps=tl["fps"], samples=samples)
    N = sh["n_frames"]
    if sh["hud_local"]:
        lb = sh["hud_local"][0]
        active_mid = int(min(N - 2, max(2, (lb["start"] + lb["end"]) / 2)))
        active_end = int(min(N - 1, max(active_mid + 1, lb["end"] - 4)))
        pick = sorted(set([max(1, N // 5), active_mid, active_end]))
    else:
        pick = sorted(set([max(1, N // 4), max(1, N // 2), max(1, int(N * 0.8))]))
    out_dir.mkdir(parents=True, exist_ok=True)
    tracks_path = out_dir / f"_trk_ep{ep:02d}_{shot_idx:02d}.json"
    comp_frames = {}
    strip = Image.new("RGB", (640 * len(pick), 360 + 28), (14, 16, 20))
    draw = ImageDraw.Draw(strip)
    times = []
    for k, f in enumerate(pick):
        C.bake_tracks(tracks_path, f, f, out_w=OW, out_h=OH)
        trk = json.loads(tracks_path.read_text())
        comp = HUDCompositor(sh["hud_local"], trk, OW, OH, tl["fps"])
        scene.frame_set(f)
        png = out_dir / f"_f_ep{ep:02d}_{shot_idx:02d}_{f}.png"
        scene.render.filepath = str(png)
        t1 = time.time()
        C.bpy.ops.render.render(write_still=True)
        times.append(time.time() - t1)
        with Image.open(png) as im:
            hud_im = comp.apply(im, f)
            strip.paste(hud_im.resize((640, 360), Image.Resampling.LANCZOS), (k * 640, 0))
        draw.text((k * 640 + 8, 364), f"EP{ep} S{shot_idx:02d} {sh['scene_id']}  f{f}/{N}", font=font("SemiBold", 14), fill=(235, 238, 244))
        png.unlink(missing_ok=True)
    tracks_path.unlink(missing_ok=True)
    out_jpg = out_dir / f"ep{ep:02d}_s{shot_idx:02d}_{sh['scene_id']}.jpg"
    strip.save(out_jpg, quality=86)
    print(f"CONTACT_DONE {out_jpg.name} avg_frame={sum(times)/len(times):.2f}s total={time.time()-t0:.1f}s", flush=True)
    return out_jpg


def save_blend(ep: int, shot_idx: int, blend_dir: Path):
    tl = load_timeline(ep)
    sh = tl["shots"][shot_idx]
    build_shot(sh["scene_id"], sh["n_frames"], sh["hud_local"], width=960, height=540, fps=tl["fps"], samples=8)
    blend_dir.mkdir(parents=True, exist_ok=True)
    out = (blend_dir / f"ep{ep:02d}_s{shot_idx:02d}_{sh['scene_id']}.blend").resolve()
    # Pack fonts/textures so .blend is portable
    C.bpy.ops.file.pack_all()
    C.bpy.ops.wm.save_as_mainfile(filepath=str(out), compress=True)
    print(f"BLEND_SAVED {out}", flush=True)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ep", type=int, required=True)
    ap.add_argument("--shot", type=int, required=True)
    ap.add_argument("--c0", type=int, default=1)
    ap.add_argument("--c1", type=int, default=45)
    ap.add_argument("--out", type=Path, default=ROOT / "work" / "render")
    ap.add_argument("--samples", type=int, default=8)
    ap.add_argument("--contact", action="store_true")
    ap.add_argument("--save-blend", type=Path, default=None)
    ap.add_argument("--keep-frames", action="store_true")
    args = ap.parse_args()
    if args.save_blend is not None:
        save_blend(args.ep, args.shot, args.save_blend)
    elif args.contact:
        render_contact(args.ep, args.shot, args.out, samples=args.samples)
    else:
        render_chunk(args.ep, args.shot, args.c0, args.c1, args.out, samples=args.samples, keep_frames=args.keep_frames)


if __name__ == "__main__":
    main()
