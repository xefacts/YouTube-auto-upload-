"""analyze_refs.py — Frame-by-frame telemetry, word-level transcripts & contact sheets.

Outputs into TRACKED studio3d/refs/ so reference analysis survives sandbox restarts.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "studio3d" / "refs"
MODELS = Path(os.environ.get("STUDIO3D_MODELS", ROOT / "artifacts" / "models"))
FFMPEG = str(ROOT / ".venv" / "bin" / "ffmpeg")


def cut_detect(mp4: Path) -> dict:
    cap = cv2.VideoCapture(str(mp4))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    n_total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    prev = None
    diffs = []
    flow_mags = []
    lums = []
    sats = []
    step = 1
    i = 0
    sampled = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if i % step == 0:
            small = cv2.resize(frame, (160, 90), interpolation=cv2.INTER_AREA)
            hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
            gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY).astype(np.float32)
            sampled += 1
            if sampled % 3 == 0:
                lums.append(float(gray.mean()))
                sats.append(float(hsv[:, :, 1].mean() / 255.0))
            if prev is not None:
                diffs.append((i, float(np.mean(np.abs(gray - prev)))))
                flow = cv2.calcOpticalFlowFarneback(
                    prev.astype(np.uint8), gray.astype(np.uint8), None,
                    pyr_scale=0.5, levels=2, winsize=12, iterations=2,
                    poly_n=5, poly_sigma=1.1, flags=0,
                )
                flow_mags.append((i, float(np.mean(np.hypot(flow[..., 0], flow[..., 1])))))
            prev = gray
        i += 1
    cap.release()
    dvals = np.array([d for _, d in diffs])
    thresh = max(14.0, float(np.median(dvals) + 6.0 * np.median(np.abs(dvals - np.median(dvals)))))
    cuts = [fr for (fr, d) in diffs if d > thresh]
    # merge cuts closer than 5 frames
    merged = []
    for c in cuts:
        if not merged or c - merged[-1] >= 5:
            merged.append(c)
    fvals = np.array([m for _, m in flow_mags])
    moving_pct = float(np.mean(fvals > 0.12) * 100.0) if len(fvals) else 0.0
    shot_lengths = np.diff([0] + merged + [n_total]) / fps
    return {
        "file": mp4.name,
        "width": w, "height": h, "fps": round(fps, 3),
        "frames": n_total, "duration_s": round(n_total / fps, 3),
        "hard_cuts": len(merged), "cut_frames": merged,
        "mean_shot_s": round(float(shot_lengths.mean()), 3),
        "median_shot_s": round(float(np.median(shot_lengths)), 3),
        "camera_moving_pct": round(moving_pct, 2),
        "mean_luma": round(float(np.mean(lums)), 2),
        "mean_sat": round(float(np.mean(sats)), 3),
    }


def make_contact_sheet(mp4: Path, out_path: Path, cols: int = 6, rows: int = 5, half: int = 0) -> None:
    cap = cv2.VideoCapture(str(mp4))
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    lo = int(fps * 1.0) if half == 0 else n // 2
    hi = (n // 2 - 1) if half == 0 else (n - int(fps * 1.5))
    idxs = np.linspace(lo, hi, cols * rows).astype(int)
    tw, th = 256, 144
    sheet = Image.new("RGB", (cols * tw, rows * (th + 16)), (14, 16, 20))
    draw = ImageDraw.Draw(sheet)
    for k, fr in enumerate(idxs):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(fr))
        ok, frame = cap.read()
        if not ok:
            continue
        im = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)).resize((tw, th), Image.LANCZOS)
        x, y = (k % cols) * tw, (k // cols) * (th + 16)
        sheet.paste(im, (x, y))
        draw.text((x + 4, y + th + 1), f"{fr / fps:6.1f}s  f{fr}", fill=(220, 225, 235))
    cap.release()
    sheet.save(out_path, quality=82)


def transcribe(mp4: Path, part: int, model) -> dict:
    wav = ROOT / "work" / "analysis" / f"part{part}_16k.wav"
    wav.parent.mkdir(parents=True, exist_ok=True)
    os.system(f'"{FFMPEG}" -y -hide_banner -loglevel error -i "{mp4}" -vn -ac 1 -ar 16000 "{wav}"')
    segs, info = model.transcribe(str(wav), beam_size=4, word_timestamps=True, vad_filter=True)
    words = []
    lines = []
    for s in segs:
        lines.append({"start": round(s.start, 3), "end": round(s.end, 3), "text": s.text.strip()})
        if s.words:
            for w in s.words:
                words.append({"w": w.word.strip(), "start": round(w.start, 3), "end": round(w.end, 3)})
    data = {"part": part, "language": info.language, "segments": lines, "words": words}
    (OUT / f"part{part}_transcript.json").write_text(json.dumps(data, indent=1, ensure_ascii=False))
    txt = "\n".join(f"[{l['start']:6.2f} - {l['end']:6.2f}] {l['text']}" for l in lines)
    (OUT / f"part{part}_transcript.txt").write_text(txt)
    wav.unlink(missing_ok=True)
    return data


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-whisper", action="store_true")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    files = sorted(glob.glob(str(ROOT / "google_drive" / "*part*.mp4")))
    model = None
    if not args.skip_whisper:
        from faster_whisper import WhisperModel
        model = WhisperModel(str(MODELS / "whisper-base-en"), device="cpu", compute_type="int8", cpu_threads=2)
    summary = []
    for f in files:
        mp4 = Path(f)
        m = re.search(r"part(\d+)", mp4.name)
        part = int(m.group(1)) if m else 0
        tel = cut_detect(mp4)
        tel["part"] = part
        summary.append(tel)
        (OUT / f"part{part}_telemetry.json").write_text(json.dumps(tel, indent=2))
        make_contact_sheet(mp4, OUT / f"part{part}_sheet_A.jpg", cols=6, rows=5, half=0)
        make_contact_sheet(mp4, OUT / f"part{part}_sheet_B.jpg", cols=6, rows=5, half=1)
        if model is not None:
            transcribe(mp4, part, model)
        print(f"Part {part}: cuts={tel['hard_cuts']} mean_shot={tel['mean_shot_s']}s moving={tel['camera_moving_pct']}%", flush=True)
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
