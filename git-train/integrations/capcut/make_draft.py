#!/usr/bin/env python3
"""CapCut/JianYing draft auto-generate karta hai vendored pyJianYingDraft se.

JianYing (CapCut ka China version) draft folder mein ek ready timeline ban
jata hai: main video + lower-third overlay track + caption text track.
Draft ko JianYing app mein kholo, phir export karo.

Usage:
  python make_draft.py <main-video.mp4> <drafts-folder> [--title "Hook text"]
Drafts folder aam tor par:
  Windows: C:/Users/<you>/AppData/Local/JianyingPro/User Data/Projects/com.lveditor.draft
"""
import argparse
import sys
from pathlib import Path

VENDOR = Path(__file__).resolve().parents[2] / "vendor" / "pyJianYingDraft"
sys.path.insert(0, str(VENDOR))
ASSETS = Path(__file__).resolve().parents[3] / "media-assets" / "assets"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("video", type=Path)
    ap.add_argument("drafts_folder", type=Path)
    ap.add_argument("--name", default="auto-draft")
    ap.add_argument("--title", default="")
    args = ap.parse_args()

    import pyJianYingDraft as draft
    from pyJianYingDraft import trange_seconds

    folder = draft.DraftFolder(str(args.drafts_folder))
    script = folder.create_draft(args.name, 1920, 1080, allow_replace=True)
    script.append_tracks([
        draft.TrackSpec(draft.TrackType.video, "main"),
        draft.TrackSpec(draft.TrackType.video, "overlay"),
        draft.TrackSpec(draft.TrackType.text, "caption"),
    ])
    mat = draft.VideoMaterial(str(args.video))
    dur_s = mat.duration / 1e6
    seg = draft.VideoSegment(mat, trange_seconds(0, duration=dur_s))
    script.add_segment(seg, "main")

    lower = ASSETS / "video-editing/lower-thirds/lower-third-finance.png"
    if lower.exists():
        img = draft.VideoSegment(str(lower), trange_seconds(1, duration=4))
        script.add_segment(img, "overlay")
    if args.title:
        txt = draft.TextSegment(args.title, trange_seconds(0.5, duration=3))
        script.add_segment(txt, "caption")

    script.save()
    print(f"Draft saved: {args.drafts_folder / args.name} "
          f"({dur_s:.1f}s) — ab JianYing kholo aur export karo.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
