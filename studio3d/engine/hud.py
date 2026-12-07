"""hud.py — Native-resolution Exploded-Works style HUD compositor + H.264 encoder.

Composites razor-sharp 2D pill labels, metric badges and chapter/date cards over
Cycles renders using per-frame 3D tracker projections (tracks.json), and streams
raw RGB24 directly into FFmpeg (zero intermediate overlay PNGs on disk).
"""
from __future__ import annotations

import json
import math
import re
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[2]
FONT_DIR = ROOT / "studio3d" / "assets" / "fonts"

_FCACHE: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}


def font(weight: str = "SemiBold", size: int = 16):
    key = (weight, size)
    if key not in _FCACHE:
        p = FONT_DIR / f"IBMPlexSans-{weight}.ttf"
        if not p.exists():
            p = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
        _FCACHE[key] = ImageFont.truetype(str(p), size)
    return _FCACHE[key]


def smootherstep(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * x * (x * (x * 6 - 15) + 10)


def envelope(f: int, start: float, end: float, fps: float = 30.0):
    """Return (alpha 0..1, scale 0.85..1.0) with soft pop-in and pop-out."""
    t_in = 0.22 * fps
    t_out = 0.18 * fps
    if f < start or f > end:
        return 0.0, 0.9
    if f - start < t_in:
        u = smootherstep((f - start) / t_in)
        return u, 0.88 + 0.12 * u
    if end - f < t_out:
        u = smootherstep((end - f) / t_out)
        return u, 0.90 + 0.10 * u
    return 1.0, 1.0


def _rounded_layer(w: int, h: int, draw_fn, alpha: float):
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    draw_fn(d, alpha)
    return layer


def make_pill_sprite(text: str, s: float = 1.0):
    fnt = font("SemiBold", max(10, int(round(15 * s))))
    pad_x = int(round(10 * s))
    pad_y = int(round(4 * s))
    bbox = fnt.getbbox(text)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    w = tw + 2 * pad_x
    h = max(int(round(24 * s)), th + 2 * pad_y + int(2 * s))
    rad = h // 2
    spr = Image.new("RGBA", (w + 8, h + 8), (0, 0, 0, 0))
    d = ImageDraw.Draw(spr)
    d.rounded_rectangle((4, 4, 4 + w - 1, 4 + h - 1), radius=rad, fill=(20, 22, 27, 238))
    d.text((4 + pad_x - bbox[0], 4 + (h - th) / 2 - bbox[1]), text, font=fnt, fill=(246, 248, 251, 255))
    return spr, w // 2 + 4, h // 2 + 4


def make_metric_sprite(top: str, bottom: str = "", s: float = 1.0):
    f_top = font("Bold", max(12, int(round(21 * s))))
    f_bot = font("SemiBold", max(9, int(round(12 * s))))
    pad_x = int(round(10 * s))
    pad_y = int(round(6 * s))
    b1 = f_top.getbbox(top)
    tw1, th1 = b1[2] - b1[0], b1[3] - b1[1]
    if bottom:
        b2 = f_bot.getbbox(bottom)
        tw2, th2 = b2[2] - b2[0], b2[3] - b2[1]
        w = max(tw1, tw2) + 2 * pad_x
        h = th1 + th2 + 2 * pad_y + int(round(9 * s))
    else:
        tw2 = th2 = 0
        w = tw1 + 2 * pad_x
        h = th1 + 2 * pad_y
    spr = Image.new("RGBA", (w + 12, h + 12), (0, 0, 0, 0))
    d = ImageDraw.Draw(spr)
    d.rounded_rectangle((6, 6, 6 + w - 1, 6 + h - 1), radius=max(3, int(4 * s)), fill=(16, 17, 21, 242))
    y = 6 + pad_y
    d.text((6 + (w - tw1) / 2 - b1[0], y - b1[1]), top, font=f_top, fill=(250, 250, 252, 255))
    if bottom:
        y += th1 + int(round(4 * s))
        lw = max(int(18 * s), int(min(tw1, tw2) * 0.85))
        x0 = 6 + (w - lw) / 2
        d.rectangle((x0, y, x0 + lw, y + max(1, int(1.6 * s))), fill=(224, 123, 57, 255))
        y += int(round(5 * s))
        d.text((6 + (w - tw2) / 2 - b2[0], y - b2[1]), bottom, font=f_bot, fill=(232, 134, 58, 255))
    return spr, w // 2 + 6, h // 2 + 6


def make_title_sprite(title: str, sub: str = "", s: float = 1.0):
    f_t = font("Bold", max(14, int(round(30 * s))))
    f_s = font("SemiBold", max(11, int(round(16 * s))))
    b1 = f_t.getbbox(title)
    tw1, th1 = b1[2] - b1[0], b1[3] - b1[1]
    tw2 = th2 = 0
    if sub:
        b2 = f_s.getbbox(sub)
        tw2, th2 = b2[2] - b2[0], b2[3] - b2[1]
    w = max(tw1, tw2) + int(36 * s)
    h = th1 + th2 + int((18 if sub else 8) * s)
    spr = Image.new("RGBA", (w + 20, h + 20), (0, 0, 0, 0))
    d = ImageDraw.Draw(spr)
    d.text((10 + (w - tw1) / 2 - b1[0], 10 - b1[1]), title, font=f_t, fill=(255, 255, 255, 255), stroke_width=max(1, int(2 * s)), stroke_fill=(10, 12, 16, 200))
    if sub:
        d.text((10 + (w - tw2) / 2 - b2[0], 10 + th1 + int(8 * s) - b2[1]), sub, font=f_s, fill=(240, 180, 120, 255), stroke_width=max(1, int(1.5 * s)), stroke_fill=(10, 12, 16, 200))
    return spr, w // 2 + 10, h // 2 + 10


class HUDCompositor:
    def __init__(self, labels: list[dict], tracks: dict | None, out_w: int = 1280, out_h: int = 720, fps: float = 30.0):
        self.labels = labels or []
        self.tracks = (tracks or {}).get("frames", {})
        self.out_w = out_w
        self.out_h = out_h
        self.fps = fps
        self.s = out_h / 720.0
        self._sprites: dict[int, tuple] = {}
        self.active_frames: set[int] = set()
        for i, lb in enumerate(self.labels):
            kind = lb.get("kind", "pill")
            if kind == "metric":
                spr = make_metric_sprite(lb["top"], lb.get("bottom", ""), self.s)
            elif kind == "title":
                spr = make_title_sprite(lb["top"], lb.get("bottom", ""), self.s)
            else:
                spr = make_pill_sprite(lb["text"], self.s)
            self._sprites[i] = spr
            f0 = lb["start"]
            f1 = lb["end"]
            for f in range(int(math.ceil(f0)), int(math.floor(f1)) + 1):
                self.active_frames.add(f)

    def has_overlay(self, frame: int) -> bool:
        return frame in self.active_frames

    def apply(self, img: Image.Image, frame: int) -> Image.Image:
        if img.size != (self.out_w, self.out_h):
            img = img.resize((self.out_w, self.out_h), Image.Resampling.LANCZOS)
        if frame not in self.active_frames:
            return img.convert("RGB")
        base = img.convert("RGBA")
        row = self.tracks.get(str(frame), {})
        # Draw leader lines + anchor dots first, then pill sprites on top
        lines = Image.new("RGBA", base.size, (0, 0, 0, 0))
        ld = ImageDraw.Draw(lines)
        placements = []
        for i, lb in enumerate(self.labels):
            alpha, sc = envelope(frame, lb["start"], lb["end"], self.fps)
            if alpha <= 0.001:
                continue
            if "track" in lb and lb["track"] in row:
                tx, ty, vis = row[lb["track"]]
                if not vis:
                    continue
                dx, dy = lb.get("offset", [0, -30])
                cx, cy = tx + dx * self.s, ty + dy * self.s
                anchor = (tx, ty)
            else:
                sx, sy = lb.get("screen", [0.85, 0.12])
                cx, cy = sx * self.out_w, sy * self.out_h
                anchor = None
            kind = lb.get("kind", "pill")
            spr, hw, hh = self._sprites[i]
            if kind == "pill" and anchor is not None:
                px, py = cx - hw, cy - hh
                # edge point of pill closest to anchor
                ex = max(px + 6, min(anchor[0], px + 2 * hw - 6))
                ey = py + 2 * hh if anchor[1] > cy else (py if anchor[1] < cy else cy)
                if math.hypot(anchor[0] - ex, anchor[1] - ey) > 4 * self.s:
                    a = int(230 * alpha)
                    ld.line((ex, ey, anchor[0], anchor[1]), fill=(20, 22, 27, a), width=max(2, int(3 * self.s)))
                    ld.line((ex, ey, anchor[0], anchor[1]), fill=(245, 247, 250, a), width=max(1, int(1.3 * self.s)))
                r = 2.6 * self.s
                ld.ellipse((anchor[0] - r - 1, anchor[1] - r - 1, anchor[0] + r + 1, anchor[1] + r + 1), fill=(20, 22, 27, int(230 * alpha)))
                ld.ellipse((anchor[0] - r, anchor[1] - r, anchor[0] + r, anchor[1] + r), fill=(255, 255, 255, int(255 * alpha)))
            placements.append((spr, hw, hh, cx, cy, alpha, sc, kind))
        base = Image.alpha_composite(base, lines)
        for spr, hw, hh, cx, cy, alpha, sc, kind in placements:
            sp = spr
            if abs(sc - 1.0) > 0.005:
                nw, nh = max(1, int(sp.width * sc)), max(1, int(sp.height * sc))
                sp = sp.resize((nw, nh), Image.Resampling.BILINEAR)
                hw2, hh2 = nw / 2, nh / 2
            else:
                hw2, hh2 = hw, hh
            if alpha < 0.999:
                sp = sp.copy()
                a_ch = sp.getchannel("A").point(lambda v: int(v * alpha))
                sp.putalpha(a_ch)
            if kind != "pill":
                # soft drop shadow for badges/titles
                sh = Image.new("RGBA", sp.size, (0, 0, 0, 0))
                sh.putalpha(sp.getchannel("A").point(lambda v: int(v * 0.45)))
                sh = sh.filter(ImageFilter.GaussianBlur(radius=max(1.0, 2.5 * self.s)))
                base.alpha_composite(sh, (int(cx - hw2 + 1), int(cy - hh2 + 3 * self.s)))
            base.alpha_composite(sp, (int(cx - hw2), int(cy - hh2)))
        return base.convert("RGB")


def get_ffmpeg_exe() -> str:
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


def encode_frames(
    pngs: list[Path],
    out_mp4: Path,
    labels: list[dict] | None = None,
    tracks_path: Path | None = None,
    first_frame: int = 1,
    fps: int = 30,
    out_w: int = 1280,
    out_h: int = 720,
    audio: Path | None = None,
    crf: int = 17,
    preset: str = "medium",
) -> Path:
    tracks = json.loads(Path(tracks_path).read_text()) if tracks_path and Path(tracks_path).exists() else None
    comp = HUDCompositor(labels or [], tracks, out_w, out_h, fps)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        get_ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{out_w}x{out_h}", "-r", str(fps), "-i", "-",
    ]
    if audio:
        cmd += ["-i", str(audio)]
    cmd += [
        "-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-profile:v", "high", "-pix_fmt", "yuv420p",
        "-g", str(fps * 2), "-movflags", "+faststart",
    ]
    if audio:
        cmd += ["-c:a", "aac", "-b:a", "192k", "-shortest"]
    cmd.append(str(out_mp4))
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    try:
        for idx, p in enumerate(pngs):
            m = re.search(r"(\d+)(?=\.png$)", p.name)
            fnum = int(m.group(1)) if m else (first_frame + idx)
            with Image.open(p) as im:
                out = comp.apply(im, fnum)
                proc.stdin.write(out.tobytes())
    finally:
        proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"ffmpeg encode failed with code {rc}: {out_mp4}")
    return out_mp4


def sorted_pngs(frames_dir: Path) -> list[Path]:
    def key(p: Path):
        m = re.search(r"(\d+)(?=\.png$)", p.name)
        return int(m.group(1)) if m else p.name

    return sorted(Path(frames_dir).glob("*.png"), key=key)
