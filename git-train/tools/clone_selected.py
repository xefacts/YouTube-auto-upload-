#!/usr/bin/env python3
"""Selected chhote + license-clear GitHub repos ko `git-train/vendor/` mein
shallow-clone karta hai aur `vendor/VENDOR.md` manifest banata hai.

Har repo sirf tab clone hota hai jab registry mein uski license saaf ho.
Vendor code unki apni license ke tehet hai — LICENSE files andar mojood hain,
reuse se pehle parh lein. `.git` folders hata diye jate hain (history nahi,
sirf snapshot), commit hash manifest mein record rehta hai.

Usage: python git-train/tools/clone_selected.py [--force]
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENDOR = ROOT / "vendor"
REGISTRY = ROOT / "registry" / "repos.json"

# Curated: har category se ek chhota, kaam ka, license-clear repo.
SELECTED = [
    "Radivarig/UvSquares",          # Blender UV addon (GPL-2.0)
    "octimot/StoryToolkitAI",       # DaVinci Resolve AI transcription/editing (GPL-3.0)
    "GuanYixuan/pyJianYingDraft",   # CapCut/JianYing draft automation (Apache-2.0)
    "qmasingarbe/pymiere",          # Premiere Pro Python bridge (GPL-3.0)
    "pavelsiamak/alpha-movie",      # alpha-channel video (Apache-2.0)
    "RayVentura/ShortGPT",          # YouTube Shorts automation (MIT)
]


def git(*args, cwd=None):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True,
                          text=True, check=True).stdout.strip()


def main() -> int:
    force = "--force" in sys.argv
    registry = {r["full_name"]: r for cat in
                json.loads(REGISTRY.read_text())["categories"].values()
                for r in cat}
    VENDOR.mkdir(exist_ok=True)
    manifest = ["# Vendored GitHub Repos (snapshots — haath se edit na karein)",
                "", "`tools/clone_selected.py` se aata hai. Har repo apni andar wali",
                "LICENSE ke tehet hai. Ye sirf seekhne/integration ke liye hain.", "",
                "| Repo | License | ⭐ | Commit | Size |", "| --- | --- | --- | --- | --- |"]
    for full in SELECTED:
        info = registry.get(full)
        if not info or not info.get("license") or info["license"] == "NOASSERTION":
            print(f"SKIP {full}: registry mein license saaf nahi")
            continue
        dest = VENDOR / full.split("/")[1]
        if dest.exists() and not force:
            print(f"SKIP {full}: pehle se mojood hai (--force se refresh)")
        else:
            if dest.exists():
                shutil.rmtree(dest)
            print(f"Cloning {full} ({info['license']}, {info['size_kb']//1024} MB) ...")
            git("clone", "--depth", "1", info["clone_url"], str(dest))
            head = git("-C", str(dest), "rev-parse", "--short", "HEAD")
            shutil.rmtree(dest / ".git", ignore_errors=True)
            info = {**info, "_commit": head}
        commit = info.get("_commit", "—")
        size = sum(p.stat().st_size for p in dest.rglob("*") if p.is_file()) / 1e6 \
            if dest.exists() else 0
        manifest.append(f"| [{full}]({info['url']}) | {info['license']} "
                        f"| {info['stars']} | `{commit}` | {size:.1f} MB |")
    (VENDOR / "VENDOR.md").write_text("\n".join(manifest) + "\n")
    print("\nvendor/VENDOR.md updated.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
