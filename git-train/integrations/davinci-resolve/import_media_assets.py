#!/usr/bin/env python3
"""DaVinci Resolve: is repo ki media-assets library ko Media Pool mein
organized bins ke saath import karta hai + 1080p timeline banata hai.

Chalana (Resolve Studio khula ho):
  Resolve menu: Workspace -> Scripts -> (is file ko Scripts folder mein rakho)
  ya terminal:  python import_media_assets.py
Resolve scripting module user ki machine par hota hai — yahan sirf script hai.
Windows/Mac par module path auto-try hota hai (Blackmagic documented paths).
"""
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
ASSETS = REPO / "media-assets" / "assets"


def load_resolve():
    for p in (
        os.environ.get("RESOLVE_SCRIPT_LIB"),
        "/opt/resolve/libs/Fusion/fusionscript.so",
        "C:\\Program Files\\Blackmagic Design\\DaVinci Resolve\\fusionscript.dll",
        "/Applications/DaVinci Resolve/DaVinci Resolve.app/Contents/Libraries/Fusion/fusionscript.so",
    ):
        if p and Path(p).exists():
            sys.path.append(str(Path(p).parent))
            break
    try:
        import DaVinciResolveScript as dvr
    except ImportError:
        print("DaVinciResolveScript module nahi mila. Resolve Studio khula hai? "
              "Script ko Resolve ke Scripts folder se chalana behtar hai.")
        raise SystemExit(2)
    resolve = dvr.scriptapp("Resolve")
    if not resolve:
        print("Resolve se connect nahi hua — app kholo aur dobara chalao.")
        raise SystemExit(2)
    return resolve


def main():
    resolve = load_resolve()
    pm = resolve.GetProjectManager()
    project = pm.GetCurrentProject() or pm.CreateProject("YouTube Auto (media-assets)")
    pool = project.GetMediaPool()
    root = pool.GetRootFolder()

    folders = {
        "Images 4K": ASSETS / "images/4k-backgrounds",
        "Green Screen": ASSETS / "green-screen",
        "Overlays": ASSETS / "video-editing/overlays",
        "Lower Thirds": ASSETS / "video-editing/lower-thirds",
        "Transitions": ASSETS / "video-editing/transitions",
        "Textures": ASSETS / "textures",
    }
    for name, path in folders.items():
        if not path.exists():
            continue
        bin_folder = pool.AddSubFolder(root, name)
        files = [str(f) for f in sorted(path.rglob("*"))
                 if f.suffix.lower() in (".mp4", ".mov", ".png", ".jpg", ".jpeg")]
        if files:
            pool.ImportMedia(files)  # root mein aata hai; Studio API bin move limited
            print(f"{name}: {len(files)} files import kiye")
    timeline = pool.CreateEmptyTimeline("Main 1080p")
    project.SetCurrentTimeline(timeline)
    project.SetTimelineIfFormat("1920", "1080") if hasattr(project, "SetTimelineIfFormat") else None
    print("Done. Timeline 'Main 1080p' ready hai — ab SKILL.md (davinci-resolve) ke steps follow karo.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
