"""package_metadata.py — Pre-publish QA gate, YouTube-ready chapters & thumbnail fallback.

Run inside studio3d_publish.yml after downloading final-episodes and before uploading.
No re-rendering: operates on assembled MP4s + tracked timelines.
"""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def build_chapters(tl: dict, min_len_s: float = 10.0) -> list[tuple[int, str]]:
    """Group consecutive shots into >=10s chapters (YouTube requires >=3 stamps, >=10s each)."""
    shots = tl["shots"]
    groups: list[list[dict]] = []
    cur: list[dict] = []
    cur_s = 0.0
    # Aim for 5..8 chapters across the episode
    target_n = max(3, min(8, round(tl["duration_s"] / 16.0)))
    target_len = tl["duration_s"] / target_n
    for sh in shots:
        cur.append(sh)
        cur_s += float(sh["duration_s"])
        remaining = sum(float(x["duration_s"]) for x in shots[sh["idx"] + 1:])
        if cur_s >= max(min_len_s, target_len) and (remaining >= min_len_s or remaining == 0):
            groups.append(cur)
            cur, cur_s = [], 0.0
    if cur:
        if groups:
            groups[-1].extend(cur)
        else:
            groups.append(cur)
    # Guarantee >=3 chapters when duration >= 30s
    if len(groups) < 3 and tl["duration_s"] >= 30:
        groups = []
        cur, cur_s = [], 0.0
        target_len = tl["duration_s"] / 4.0
        for sh in shots:
            cur.append(sh)
            cur_s += float(sh["duration_s"])
            remaining = sum(float(x["duration_s"]) for x in shots[sh["idx"] + 1:])
            if cur_s >= max(min_len_s, target_len) and remaining >= min_len_s:
                groups.append(cur)
                cur, cur_s = [], 0.0
        if cur:
            groups[-1].extend(cur)
    acronyms = {
        "Pcb": "PCB", "Dns": "DNS", "Https": "HTTPS", "Isp": "ISP", "Ixp": "IXP",
        "Arpanet": "ARPANET", "Tir": "TIR", "Wdm": "WDM", "Rov": "ROV", "Uk": "UK",
        "37Mi": "37 mi", "2Africa": "2Africa",
    }
    def fmt(sid: str) -> str:
        words = sid.replace("_", " ").title().split()
        return " ".join(acronyms.get(w, w) for w in words)

    out = []
    for g in groups:
        s = int((g[0]["start_frame"] - 1) / tl["fps"])
        label = fmt(g[0]["scene_id"])
        if len(g) >= 2:
            label = f"{label} → {fmt(g[-1]['scene_id'])}"
        out.append((s, label))
    return out


def ensure_thumbnail(ep: int, out_dir: Path) -> None:
    thumb = out_dir / f"ep{ep:02d}_thumbnail.jpg"
    if thumb.exists() and thumb.stat().st_size > 10_000:
        return
    mp4s = sorted(out_dir.glob(f"ep{ep:02d}_*.mp4"))
    if not mp4s:
        return
    import imageio_ffmpeg
    import numpy as np
    from PIL import Image

    ff = imageio_ffmpeg.get_ffmpeg_exe()
    mp4 = mp4s[0]
    dur = 90.0
    best_score, best_img = -1.0, None
    for t in (dur * 0.08, dur * 0.2, dur * 0.35, dur * 0.5, dur * 0.65):
        raw = subprocess.run(
            [ff, "-ss", f"{t:.2f}", "-i", str(mp4), "-frames:v", "1", "-f", "image2pipe", "-vcodec", "ppm", "-"],
            capture_output=True, check=True,
        ).stdout
        import io
        im = Image.open(io.BytesIO(raw)).convert("RGB")
        arr = np.asarray(im, dtype=np.float32)
        lum = arr.mean(axis=2)
        score = float(lum.std()) * 1.2 + float((arr[..., 0] - arr[..., 2]).mean()) * 0.3
        if 35 < float(lum.mean()) < 190 and score > best_score:
            best_score, best_img = score, im
    if best_img is not None:
        best_img.save(thumb, quality=92)
        print(f"[package] Fallback thumbnail written: {thumb.name}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", type=Path, required=True)
    ap.add_argument("--check-only", action="store_true")
    args = ap.parse_args()
    summary_path = args.dir / "series_qa_summary.json"
    reports = json.loads(summary_path.read_text()) if summary_path.exists() else []
    by_ep = {r["ep"]: r for r in reports}

    errors = []
    table = []
    for ep in range(1, 7):
        tpaths = sorted((ROOT / "studio3d/manifests/timelines").glob(f"ep{ep:02d}_*.json"))
        if not tpaths:
            continue
        tl = json.loads(tpaths[0].read_text())
        chapters = build_chapters(tl)
        if not args.check_only:
            mid_shot = tl["shots"][len(tl["shots"]) // 2]
            mid_s = int((mid_shot["start_frame"] - 1) / 30)
            fallback_ch = [f"0:00 {tl['chapter']}", f"{mid_s // 60}:{mid_s % 60:02d} {mid_shot['scene_id'].replace('_', ' ').title()}"]
            if len(chapters) < 3:
                raise SystemExit(f"ep{ep}: could not form >=3 YouTube chapters")
            ch_lines = [f"{s // 60}:{s % 60:02d} {lbl}" for s, lbl in chapters] if len(chapters) >= 3 else fallback_ch
            desc = (
                f"{tl['title']}\n\n"
                "A soft-PBR 3D cutaway explainer following your internet request from your phone, "
                "through routers and submarine fiber-optic cables, to a data center and back.\n\n"
                "Chapters:\n" + "\n".join(ch_lines) + "\n\n"
                "Created procedurally in Blender 4.5 (Cycles) with original English narration, "
                "synthesized ambient score, and 3D-tracked callouts."
            )
            meta = {
                "title": tl["title"],
                "description": desc,
                "chapters": ch_lines,
                "tags": ["how the internet works", "3D animation", "submarine cable", "fiber optics", "explainer", "Blender"],
                "language": "en",
                "category_id": "28",
            }
            (args.dir / f"ep{ep:02d}_youtube_metadata.json").write_text(json.dumps(meta, indent=2))
            ensure_thumbnail(ep, args.dir)
        r = by_ep.get(ep)
        if not args.check_only and r is not None:
            if r["frames_decoded"] != r["frames_expected"]:
                errors.append(f"ep{ep}: frames {r['frames_decoded']} != {r['frames_expected']}")
            if r["av_delta_s"] > 0.1:
                errors.append(f"ep{ep}: A/V delta {r['av_delta_s']}s > 0.1s")
            table.append((ep, r["frames_decoded"], r["video_s"], r["av_delta_s"], r["black_frames"], r["mean_luma"], r["size_mb"]))
        else:
            print(f"ep{ep}: {len(chapters)} chapters -> " + " | ".join(f"{s}s {l}" for s, l in chapters))
    if not args.check_only and table:
        guide = [
            "# How the Internet Actually Works — 6-Part 3D Explainer Series",
            "",
            "Blender 4.5 Cycles · 1280x720 @ 30fps · H.264 CRF 16 + AAC 192 kbps · English narration + original score",
            "",
            "For each episode upload `epXX_*.mp4` to YouTube, set `epXX_thumbnail.jpg` as custom thumbnail,",
            "upload `epXX.srt` as English subtitles, and paste `title` / `description` / `tags` from `epXX_youtube_metadata.json`.",
            "",
            "| Ep | File | Duration | Frames | A/V Δ (s) | Black frames | Chapters |",
            "|---|---|---|---|---|---|---|",
        ]
        for ep, frames, vs, avd, blk, luma, mb in table:
            tl_p = next((ROOT / "studio3d/manifests/timelines").glob(f"ep{ep:02d}_*.json"))
            tl = json.loads(tl_p.read_text())
            mp4s = sorted(args.dir.glob(f"ep{ep:02d}_*.mp4"))
            mp4n = mp4s[0].name if mp4s else f"ep{ep:02d}.mp4"
            mm, ss = divmod(int(round(vs)), 60)
            guide.append(f"| {ep} | `{mp4n}` | {mm}:{ss:02d} | {frames} | {avd:.3f} | {blk} | {len(build_chapters(tl))} |")
        guide += ["", f"Total: {sum(r[1] for r in table):,} frames · {sum(r[2] for r in table):.1f}s ({sum(r[2] for r in table)/60:.1f} min)", ""]
        (args.dir / "YouTube_Upload_Guide.md").write_text("\n".join(guide))

    for row in table:
        print("QA ep%d: frames=%d video=%.2fs av_delta=%.3fs black=%d luma=%.1f size=%.2fMB" % row)
    if errors:
        raise SystemExit("QA gate failed: " + "; ".join(errors))


if __name__ == "__main__":
    main()
