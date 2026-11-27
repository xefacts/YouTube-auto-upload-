#!/usr/bin/env python3
"""Premiere Pro: vendored Pymiere se naya project + timeline auto-build.

Premiere Pro khula hona lazmi hai (Pymiere ExtendScript bridge se baat karta hai).
Usage: python pymiere_build_timeline.py <main-video.mp4> [overlay.png ...]
"""
import sys
from pathlib import Path

VENDOR = Path(__file__).resolve().parents[2] / "vendor" / "pymiere"
sys.path.insert(0, str(VENDOR))


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    import pymiere
    from pymiere import wrappers

    if not pymiere.objects.app or not wrappers.check_active_sequence(False):
        print("Premiere se connection nahi bana — Premiere kholo, ek project banao, phir chalao.")
    project = pymiere.objects.app.project
    main_video = str(Path(sys.argv[1]).resolve())
    ok = project.importFiles([main_video] +
                             [str(Path(p).resolve()) for p in sys.argv[2:]],
                             True, project.getInsertionBin(), False)
    print("Import:", "OK" if ok else "FAILED")
    seq = project.createNewSequenceFromClips("Auto Timeline", None, project.rootItem)
    print(f"Sequence bana: {seq.name if seq else 'FAILED'} — ab premiere-pro SKILL.md ke steps.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
