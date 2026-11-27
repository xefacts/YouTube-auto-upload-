#!/usr/bin/env python3
"""catalog.json + CATALOG.md + previews/ auto-generate karta hai.

Haath se catalog edit na karein — `python media-assets/tools/build_catalog.py`
chalayein (add_asset.py ye khud chala deta hai).
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from media_lib import ROOT, ASSETS, iter_assets, probe, grade, md5_short, category_of  # noqa: E402

PREVIEWS = ROOT / "previews"


def make_preview(path: Path, info: dict) -> str | None:
    """Chhoti (640px) preview image banata hai taake catalog GitHub par visual lage."""
    try:
        PREVIEWS.mkdir(exist_ok=True)
        out = PREVIEWS / f"{path.parent.name}-{path.stem}.jpg"
        ext = path.suffix.lower()
        if ext in (".png", ".jpg", ".jpeg", ".webp"):
            from PIL import Image
            with Image.open(path) as im:
                if im.mode in ("RGBA", "LA", "P"):
                    bg = Image.new("RGB", im.size, (24, 24, 28))
                    rgba = im.convert("RGBA")
                    bg.paste(rgba, mask=rgba.split()[-1])
                    im = bg
                im.convert("RGB").copy()
                thumb = im.convert("RGB")
                thumb.thumbnail((640, 640))
                thumb.save(out, quality=82)
        elif ext in (".mp4", ".mov", ".mkv", ".webm"):
            import cv2
            cap = cv2.VideoCapture(str(path))
            cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, info.get("frames", 30) // 2))
            ok, frame = cap.read()
            cap.release()
            if not ok:
                return None
            h, w = frame.shape[:2]
            scale = 640 / w
            frame = cv2.resize(frame, (640, int(h * scale)))
            cv2.imwrite(str(out), frame, [cv2.IMWRITE_JPEG_QUALITY, 82])
        else:
            return None
        return f"previews/{out.name}"
    except Exception:
        return None


def main() -> int:
    entries = []
    for path in iter_assets():
        info = probe(path)
        entry = {
            "file": str(path.relative_to(ROOT)),
            "category": category_of(path),
            "type": path.suffix.lower().lstrip("."),
            "size_mb": round(path.stat().st_size / 1e6, 3),
            "grade": grade(info),
            "md5": md5_short(path),
            **info,
        }
        entry["preview"] = make_preview(path, info)
        entries.append(entry)

    (ROOT / "catalog.json").write_text(json.dumps(
        {"generated_by": "tools/build_catalog.py", "count": len(entries),
         "assets": entries}, indent=2))

    lines = ["# Asset Catalog (auto-generated — haath se edit na karein)",
             "", f"Total assets: **{len(entries)}**", ""]
    by_cat: dict[str, list[dict]] = {}
    for e in entries:
        by_cat.setdefault(e["category"], []).append(e)
    for cat in sorted(by_cat):
        lines += [f"## {cat}", "",
                  "| Preview | File | Type | Quality | Resolution | Size |",
                  "| --- | --- | --- | --- | --- | --- |"]
        for e in by_cat[cat]:
            prev = f"![]({e['preview']})" if e.get("preview") else "-"
            res = f"{e['width']}x{e['height']}" if e.get("width") else "-"
            if e.get("fps"):
                res += f" · {e['fps']}fps · {e.get('duration_s', '?')}s"
            lines.append(f"| {prev} | `{e['file']}` | {e['type']} | {e['grade']} "
                         f"| {res} | {e['size_mb']} MB |")
        lines.append("")
    (ROOT / "CATALOG.md").write_text("\n".join(lines))
    print(f"Catalog updated: {len(entries)} assets -> catalog.json, CATALOG.md, previews/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
