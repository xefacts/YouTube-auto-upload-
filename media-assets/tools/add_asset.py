#!/usr/bin/env python3
"""Naya HQ asset library mein add karein — pehle quality check, phir copy,
phir catalog auto-update.

Examples:
  python media-assets/tools/add_asset.py ~/Downloads/pop.mp4 --category green-screen
  python media-assets/tools/add_asset.py bg.png --category 4k-backgrounds --name neon-studio
"""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from media_lib import ASSETS, validate  # noqa: E402

CATEGORY_DIRS = {
    "4k-backgrounds": "images/4k-backgrounds",
    "thumbnails": "images/thumbnails",
    "overlays-alpha": "images/overlays-alpha",
    "green-screen": "green-screen",
    "overlays": "video-editing/overlays",
    "transitions": "video-editing/transitions",
    "lower-thirds": "video-editing/lower-thirds",
    "luts": "video-editing/luts",
    "sfx": "video-editing/sfx",
    "music": "video-editing/music",
    "fonts": "video-editing/fonts",
    "icons": "video-editing/icons",
    "textures": "textures",
    "3d-models": "3d-models",
}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("file", type=Path)
    ap.add_argument("--category", required=True, choices=sorted(CATEGORY_DIRS))
    ap.add_argument("--name", help="naya file name (bina extension); default: original name")
    args = ap.parse_args()

    if not args.file.is_file():
        print(f"File nahi mili: {args.file}")
        return 2

    dest_dir = ASSETS / CATEGORY_DIRS[args.category]
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / ((args.name or args.file.stem) + args.file.suffix.lower())

    shutil.copy2(args.file, dest)
    problems = validate(dest)
    if problems:
        dest.unlink()
        print(f"REJECTED — quality gate fail ({args.file.name}):")
        for p in problems:
            print(f"  - {p}")
        print("Standards: media-assets/docs/QUALITY_STANDARD.md")
        return 1

    print(f"ADDED  {dest.relative_to(ASSETS.parent)}")
    subprocess.run([sys.executable, str(Path(__file__).parent / "build_catalog.py")],
                   check=False)
    print("\nAb commit karein:\n  git add media-assets && git commit -m 'assets: add "
          f"{dest.name}'")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
