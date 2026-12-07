"""qa_grid.py — Render 1 HUD-composited frame for every shot & flag dark/blown/clipped shots."""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from ..engine import core as C
from ..engine.hud import HUDCompositor, font
from ..scenes.builder import build_shot

ROOT = Path(__file__).resolve().parents[2]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--eps", type=str, default="1,2,3,4,5,6")
    ap.add_argument("--w", type=int, default=480)
    ap.add_argument("--h", type=int, default=270)
    ap.add_argument("--samples", type=int, default=4)
    args = ap.parse_args()
    eps = [int(x) for x in args.eps.split(",")]
    out_dir = ROOT / "work" / "qa_grid"
    out_dir.mkdir(parents=True, exist_ok=True)
    tiles = []
    issues = []
    for ep in eps:
        tl = json.loads((ROOT / "studio3d" / "manifests" / "timelines" / f"ep{ep:02d}_timeline.json").read_text())
        for sh in tl["shots"]:
            t0 = time.time()
            scene = build_shot(sh["scene_id"], sh["n_frames"], sh["hud_local"], width=args.w, height=args.h, samples=args.samples)
            N = sh["n_frames"]
            if sh["hud_local"]:
                lb = sh["hud_local"][0]
                f = int(min(N - 1, max(2, lb["start"] + 0.55 * (lb["end"] - lb["start"]))))
            else:
                f = max(2, int(N * 0.65))
            trk_p = out_dir / "_trk.json"
            C.bake_tracks(trk_p, f, f, out_w=640, out_h=360)
            trk = json.loads(trk_p.read_text())
            comp = HUDCompositor(sh["hud_local"], trk, 640, 360, 30.0)
            scene.frame_set(f)
            png = out_dir / f"ep{ep:02d}_s{sh['idx']:02d}.png"
            scene.render.filepath = str(png)
            C.bpy.ops.render.render(write_still=True)
            with Image.open(png) as im:
                arr = np.asarray(im.convert("L"), dtype=np.float32)
                hud_im = comp.apply(im, f)
            mean_l = float(arr.mean())
            p05, p95 = float(np.percentile(arr, 5)), float(np.percentile(arr, 95))
            flag = ""
            if mean_l < 22 or p95 < 45:
                flag = "DARK?"
            elif mean_l > 228:
                flag = "BRIGHT?"
            if flag:
                issues.append((ep, sh["idx"], sh["scene_id"], round(mean_l, 1), round(p95, 1), flag))
            tile = Image.new("RGB", (320, 180 + 20), (12, 14, 18))
            tile.paste(hud_im.resize((320, 180), Image.Resampling.LANCZOS), (0, 0))
            d = ImageDraw.Draw(tile)
            d.text((4, 182), f"E{ep} S{sh['idx']:02d} {sh['scene_id']} L{mean_l:.0f} {flag}", font=font("SemiBold", 11), fill=(255, 120, 120) if flag else (220, 226, 235))
            tiles.append(tile)
            png.unlink(missing_ok=True)
            print(f"E{ep} S{sh['idx']:02d} {sh['scene_id']:22s} L={mean_l:5.1f} p95={p95:5.1f} {time.time()-t0:.1f}s {flag}", flush=True)
    cols = 5
    rows = (len(tiles) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * 320, rows * 200), (8, 10, 14))
    for i, t in enumerate(tiles):
        sheet.paste(t, ((i % cols) * 320, (i // cols) * 200))
    tag = "_".join(map(str, eps))
    sheet_path = out_dir / f"grid_{tag}.jpg"
    sheet.save(sheet_path, quality=85)
    print(f"SHEET {sheet_path} issues={len(issues)}", flush=True)
    for it in issues:
        print("ISSUE", it, flush=True)


if __name__ == "__main__":
    main()
