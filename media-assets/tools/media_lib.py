"""Shared helpers for the HQ Media Assets library.

Pure logic lives here so check_quality.py / build_catalog.py / add_asset.py
all judge an asset exactly the same way.
"""
from __future__ import annotations

import hashlib
import json
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
RULES = json.loads((Path(__file__).parent / "quality_rules.json").read_text())

# Folder name -> rule family
CATEGORY_RULES = {
    "4k-backgrounds": "images",
    "thumbnails": "images",
    "overlays-alpha": "alpha_overlays",
    "green-screen": "green_screen",
    "overlays": "video",
    "transitions": "video",
    "lower-thirds": "alpha_or_image_or_video",
    "sfx": "audio",
    "music": "audio",
    "luts": "lut",
    "fonts": "passthrough",
    "icons": "passthrough",
    "textures": "images",
    "3d-models": "model",
}

MEDIA_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".mp4", ".mov", ".mkv",
              ".webm", ".wav", ".mp3", ".flac", ".cube", ".svg",
              ".obj", ".glb"}


def category_of(path: Path) -> str:
    rel = path.relative_to(ASSETS)
    return rel.parts[-2] if len(rel.parts) > 1 else rel.parts[0]


def md5_short(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:10]


def probe_image(path: Path) -> dict:
    from PIL import Image
    with Image.open(path) as im:
        return {"width": im.width, "height": im.height, "mode": im.mode,
                "has_alpha": im.mode in ("RGBA", "LA") or
                (im.mode == "P" and "transparency" in im.info)}


def probe_video(path: Path) -> dict:
    import cv2
    cap = cv2.VideoCapture(str(path))
    info = {
        "width": int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
        "height": int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
        "fps": round(float(cap.get(cv2.CAP_PROP_FPS)), 2),
        "frames": int(cap.get(cv2.CAP_PROP_FRAME_COUNT)),
    }
    info["duration_s"] = round(info["frames"] / info["fps"], 2) if info["fps"] else 0
    # Pure-green corner check (first frame): corners must be chroma green.
    ok, frame = cap.read()
    cap.release()
    if ok:
        h, w, _ = frame.shape
        import numpy as np
        corners = np.concatenate([
            frame[:20, :20].reshape(-1, 3), frame[:20, -20:].reshape(-1, 3),
            frame[-20:, :20].reshape(-1, 3), frame[-20:, -20:].reshape(-1, 3),
        ]).astype(int)  # BGR
        tol = RULES["green_screen"]["green_tolerance"]
        greenish = (corners[:, 1] > 150) & (corners[:, 1] - corners[:, 2] > tol) \
            & (corners[:, 1] - corners[:, 0] > tol)
        info["green_corner_ratio"] = round(float(greenish.mean()), 3)
        b, g, r = (int(v) for v in frame[5, 5])
        info["corner_bgr"] = [b, g, r]
    return info


def probe_audio(path: Path) -> dict:
    if path.suffix.lower() == ".wav":
        with wave.open(str(path)) as w:
            return {"sample_rate": w.getframerate(), "channels": w.getnchannels(),
                    "duration_s": round(w.getnframes() / w.getframerate(), 2)}
    return {"sample_rate": None}  # mp3/flac: extension-level check only


def probe_model(path: Path) -> dict:
    if path.suffix.lower() == ".obj":
        verts = faces = 0
        for line in path.read_bytes().splitlines():
            if line.startswith(b"v "):
                verts += 1
            elif line.startswith(b"f "):
                faces += 1
        return {"vertices": verts, "faces": faces, "format": "obj"}
    return {"format": path.suffix.lower().lstrip(".")}  # glb: binary, size-only


def probe_lut(path: Path) -> dict:
    size = 0
    for line in path.read_text(errors="ignore").splitlines():
        if line.strip().upper().startswith("LUT_3D_SIZE"):
            size = int(line.split()[-1])
    return {"lut_size": size}


def probe(path: Path) -> dict:
    ext = path.suffix.lower()
    if ext in (".png", ".jpg", ".jpeg", ".webp"):
        return probe_image(path)
    if ext in (".mp4", ".mov", ".mkv", ".webm"):
        return probe_video(path)
    if ext in (".wav", ".mp3", ".flac"):
        return probe_audio(path)
    if ext == ".cube":
        return probe_lut(path)
    if ext in (".obj", ".glb"):
        return probe_model(path)
    return {}


def grade(info: dict) -> str:
    w, h = info.get("width", 0), info.get("height", 0)
    if w >= 3840 and h >= 2160:
        return "4K UHD"
    if w >= 2560 and h >= 1440:
        return "QHD"
    if w >= 1920 and h >= 1080:
        return "Full HD"
    if w:
        return "Below HD"
    return "-"


def validate(path: Path) -> list[str]:
    """Return a list of quality problems (empty list = pass)."""
    problems: list[str] = []
    size_mb = path.stat().st_size / 1e6
    hard = RULES["github"]["hard_file_limit_mb"]
    family = CATEGORY_RULES.get(category_of(path), "passthrough")
    # Asli judge file ki type hai, folder nahi: video-editing/overlays mein
    # transparent PNGs bhi hoti hain aur lower-thirds PNG ya video dono ho sakte hain.
    ext = path.suffix.lower()
    if ext in (".png", ".jpg", ".jpeg", ".webp"):
        family = ("alpha_overlays"
                  if category_of(path) in ("overlays-alpha", "overlays", "lower-thirds")
                  else "images")
    elif ext in RULES["video"]["extensions"]:
        family = "green_screen" if category_of(path) == "green-screen" else "video"
    elif ext in RULES["audio"]["extensions"]:
        family = "audio"
    elif ext == ".cube":
        family = "lut"
    elif ext in (".obj", ".glb"):
        family = "model"

    if size_mb > hard:
        problems.append(f"file {size_mb:.1f} MB > GitHub {hard} MB hard limit "
                        f"(use Git LFS / Drive, see docs)")

    try:
        info = probe(path)
    except Exception as exc:  # unreadable file is a failure, not a silent pass
        return [f"cannot read/probe file: {exc}"]

    if family in ("images", "alpha_overlays"):
        r = RULES[family]
        if info["width"] < r["min_width"] or info["height"] < r["min_height"]:
            problems.append(f"image {info['width']}x{info['height']} < minimum "
                            f"{r['min_width']}x{r['min_height']}")
        if r.get("require_alpha") and not info.get("has_alpha"):
            problems.append("alpha overlay has no transparency channel")

    elif family in ("green_screen", "video"):
        r = RULES[family]
        if info["width"] < r["min_width"] or info["height"] < r["min_height"]:
            problems.append(f"video {info['width']}x{info['height']} < minimum "
                            f"{r['min_width']}x{r['min_height']}")
        if info["fps"] and info["fps"] < r["min_fps"]:
            problems.append(f"fps {info['fps']} < minimum {r['min_fps']}")
        if family == "green_screen":
            ratio = info.get("green_corner_ratio", 0)
            if ratio < RULES["green_screen"]["min_green_corner_ratio"]:
                problems.append(f"corners are not pure green "
                                f"(green ratio {ratio:.2f} < 0.95) — chroma key will fail")

    elif family == "audio":
        sr = info.get("sample_rate")
        if sr and sr < RULES["audio"]["min_sample_rate"]:
            problems.append(f"sample rate {sr} < {RULES['audio']['min_sample_rate']}")

    elif family == "lut":
        if info.get("lut_size", 0) < RULES["lut"]["min_lut_size"]:
            problems.append(f"LUT size {info.get('lut_size', 0)} < {RULES['lut']['min_lut_size']}")

    elif family == "model":
        if info.get("format") == "obj" and info.get("vertices", 0) < 8:
            problems.append(f"OBJ mein sirf {info.get('vertices', 0)} vertices — model khaali lagta hai")
        if size_mb > 25:
            problems.append(f"model {size_mb:.1f} MB > 25 MB — video props halke rakho (decimate karo)")
    return problems


def iter_assets() -> list[Path]:
    return sorted(p for p in ASSETS.rglob("*")
                  if p.is_file() and p.suffix.lower() in MEDIA_EXTS)
