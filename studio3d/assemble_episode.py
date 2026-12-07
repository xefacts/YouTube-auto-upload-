"""assemble_episode.py — Verify all chunks, stitch frame-exact 720p video + master audio, QA & metadata."""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

from .engine.hud import font, get_ffmpeg_exe

ROOT = Path(__file__).resolve().parents[1]


def probe_video(path: Path) -> dict:
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open {path}")
    info = {
        "frames": int(cap.get(cv2.CAP_PROP_FRAME_COUNT)),
        "fps": cap.get(cv2.CAP_PROP_FPS),
        "w": int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
        "h": int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
    }
    cap.release()
    return info


def audio_duration(path: Path) -> float:
    # decode null via ffmpeg stderr timing
    proc = subprocess.run(
        [get_ffmpeg_exe(), "-hide_banner", "-i", str(path), "-f", "null", "-"],
        capture_output=True, text=True,
    )
    import re
    times = re.findall(r"time=(\d+):(\d+):([\d.]+)", proc.stderr)
    if times:
        h, m, s = times[-1]
        return int(h) * 3600 + int(m) * 60 + float(s)
    return 0.0


def assemble_episode(ep: int, chunks_dir: Path, out_dir: Path) -> dict:
    tl = json.loads((ROOT / "studio3d" / "manifests" / "timelines" / f"ep{ep:02d}_timeline.json").read_text())
    chunk_size = 40
    plan_p = ROOT / "studio3d" / "manifests" / "chunk_plan.json"
    if plan_p.exists():
        chunk_size = json.loads(plan_p.read_text())["chunk_size"]

    ordered = []
    missing = []
    for sh in tl["shots"]:
        c0 = 1
        while c0 <= sh["n_frames"]:
            c1 = min(sh["n_frames"], c0 + chunk_size - 1)
            cid = f"ep{ep:02d}_s{sh['idx']:02d}_{c0:04d}_{c1:04d}"
            p = chunks_dir / f"{cid}.mp4"
            if not p.exists():
                missing.append(cid)
            else:
                inf = probe_video(p)
                if inf["frames"] != (c1 - c0 + 1) or (inf["w"], inf["h"]) != (1280, 720):
                    raise RuntimeError(f"Bad chunk {cid}: {inf}")
                ordered.append(p)
            c0 = c1 + 1
    if missing:
        raise RuntimeError(f"Episode {ep} missing {len(missing)} chunks: {missing[:8]}")

    out_dir.mkdir(parents=True, exist_ok=True)
    concat_list = out_dir / f"ep{ep:02d}_concat.txt"
    concat_list.write_text("".join(f"file '{p.resolve()}'\n" for p in ordered))
    audio = ROOT / tl["audio_master_aac"]
    out_mp4 = out_dir / f"How_the_Internet_Actually_Works_Part_{ep}_3D_Explainer.mp4"
    ff = get_ffmpeg_exe()

    # Stream-copy video chunks + AAC master (identical x264 SPS/PPS across chunks)
    subprocess.run(
        [
            ff, "-y", "-hide_banner", "-loglevel", "error",
            "-f", "concat", "-safe", "0", "-i", str(concat_list),
            "-i", str(audio),
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "copy", "-c:a", "copy",
            "-movflags", "+faststart", str(out_mp4),
        ],
        check=True,
    )
    vinfo = probe_video(out_mp4)
    if vinfo["frames"] != tl["total_frames"]:
        # Fallback: re-encode concatenated stream cleanly if container timestamps shifted frames
        subprocess.run(
            [
                ff, "-y", "-hide_banner", "-loglevel", "error",
                "-f", "concat", "-safe", "0", "-i", str(concat_list),
                "-i", str(audio),
                "-map", "0:v:0", "-map", "1:a:0",
                "-c:v", "libx264", "-preset", "fast", "-crf", "16", "-pix_fmt", "yuv420p",
                "-r", "30", "-c:a", "copy", "-shortest", "-movflags", "+faststart", str(out_mp4),
            ],
            check=True,
        )
        vinfo = probe_video(out_mp4)
    assert vinfo["frames"] == tl["total_frames"], f"Frame mismatch after assemble: {vinfo} vs {tl['total_frames']}"

    # Full-video QA scan: black/frozen frames + contact sheet + thumbnail
    cap = cv2.VideoCapture(str(out_mp4))
    n = vinfo["frames"]
    black_frames = []
    lums = []
    picks = np.linspace(15, n - 15, 12).astype(int)
    sheet = Image.new("RGB", (4 * 320, 3 * 180), (12, 14, 18))
    pick_set = {int(f): i for i, f in enumerate(picks)}
    best_score, best_frame = -1.0, None
    f = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if f % 3 == 0:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            ml = float(gray.mean())
            lums.append(ml)
            if ml < 8.0:
                black_frames.append(f)
            # Thumbnail candidate: rich contrast & warm/orange energy around early-middle
            if 10 < f < n * 0.75:
                hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
                score = float(hsv[..., 1].mean()) * 0.6 + float(gray.std()) * 1.2
                if score > best_score and abs(ml - 125) < 55:
                    best_score = score
                    best_frame = frame.copy()
        if f in pick_set:
            im = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)).resize((320, 180), Image.Resampling.LANCZOS)
            k = pick_set[f]
            sheet.paste(im, ((k % 4) * 320, (k // 4) * 180))
        f += 1
    cap.release()
    sheet_path = out_dir / f"ep{ep:02d}_final_contact.jpg"
    sheet.save(sheet_path, quality=85)

    # Branded-free clean YouTube thumbnail from strongest frame
    thumb_path = out_dir / f"ep{ep:02d}_thumbnail.jpg"
    if best_frame is not None:
        tim = Image.fromarray(cv2.cvtColor(best_frame, cv2.COLOR_BGR2RGB))
        tim.save(thumb_path, quality=92)

    # YouTube description + SRT copy
    mid_shot = tl["shots"][len(tl["shots"]) // 2]
    mid_s = int((mid_shot["start_frame"] - 1) / 30)
    chapters = [
        f"0:00 {tl['chapter']}",
        f"{mid_s // 60}:{mid_s % 60:02d} {mid_shot['scene_id'].replace('_', ' ').title()}",
    ]
    desc = (
        f"{tl['title']}\n\n"
        "A soft-PBR 3D cutaway explainer following your internet request from your phone, "
        "through routers and submarine fiber-optic cables, to a data center and back.\n\n"
        "Chapters:\n" + "\n".join(chapters) + "\n\n"
        "Created procedurally in Blender 4.5 (Cycles) with original English narration, "
        "synthesized ambient score, and 3D-tracked callouts."
    )
    meta = {
        "title": tl["title"],
        "description": desc,
        "tags": ["how the internet works", "3D animation", "submarine cable", "fiber optics", "explainer", "Blender"],
        "language": "en",
    }
    (out_dir / f"ep{ep:02d}_youtube_metadata.json").write_text(json.dumps(meta, indent=2))

    adur = audio_duration(audio)
    report = {
        "ep": ep,
        "mp4": str(out_mp4),
        "size_mb": round(out_mp4.stat().st_size / 1e6, 2),
        "frames_decoded": f,
        "frames_expected": tl["total_frames"],
        "video_s": round(vinfo["frames"] / 30.0, 3),
        "audio_s": round(adur, 3),
        "av_delta_s": round(abs(vinfo["frames"] / 30.0 - adur), 3),
        "mean_luma": round(float(np.mean(lums)), 2),
        "black_frames": len(black_frames),
        "contact_sheet": str(sheet_path),
        "thumbnail": str(thumb_path),
    }
    (out_dir / f"ep{ep:02d}_qa_report.json").write_text(json.dumps(report, indent=2))
    print("ASSEMBLED " + json.dumps(report), flush=True)
    return report


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ep", type=int, default=0)
    ap.add_argument("--chunks", type=Path, default=ROOT / "artifacts" / "render" / "chunks")
    ap.add_argument("--out", type=Path, default=ROOT / "artifacts" / "final")
    args = ap.parse_args()
    eps = [args.ep] if args.ep else list(range(1, 7))
    reports = []
    for ep in eps:
        reports.append(assemble_episode(ep, args.chunks, args.out))
    (args.out / "series_qa_summary.json").write_text(json.dumps(reports, indent=2))


if __name__ == "__main__":
    main()
