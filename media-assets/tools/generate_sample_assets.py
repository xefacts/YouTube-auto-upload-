#!/usr/bin/env python3
"""Ready-to-use HQ sample assets generate karta hai (procedural, license-free).

  python media-assets/tools/generate_sample_assets.py

Banata hai: 4K backgrounds, thumbnail art, alpha overlays/lower-third,
2x green-screen videos (1080p30), luma-matte transition, .cube LUT, SFX WAVs.
Video encoding ke liye ffmpeg chahiye (imageio-ffmpeg se bhi chalega).
"""
import math
import shutil
import struct
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).parent))
from media_lib import ASSETS  # noqa: E402

GREEN = (0, 255, 0)  # pure chroma green (RGB)


def ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def encode(frames_dir: Path, pattern: str, out: Path, fps: int = 30,
           crf: int = 12, pix: str = "yuv444p"):
    cmd = [ffmpeg(), "-y", "-framerate", str(fps), "-i", str(frames_dir / pattern),
           "-c:v", "libx264", "-preset", "medium", "-crf", str(crf),
           "-pix_fmt", pix, "-movflags", "+faststart", str(out)]
    subprocess.run(cmd, check=True, capture_output=True)
    print("video:", out.name)


# ---------------------------------------------------------------- images
def img_studio_gradient_4k():
    w, h = 3840, 2160
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    cx, cy = w * 0.5, h * 0.42
    d = np.sqrt(((x - cx) / w) ** 2 + ((y - cy) / h) ** 2)
    base = np.clip(1.15 - d * 1.5, 0, 1) ** 1.6
    img = np.zeros((h, w, 3), np.float32)
    top, bottom = np.array([32, 90, 160]), np.array([6, 10, 26])
    t = (y / h)[..., None]
    img[:] = top[None, None, :] * (1 - t) + bottom[None, None, :] * t
    img += base[..., None] * np.array([70, 60, 40])[None, None, :]
    img += (np.random.default_rng(7).normal(0, 2.2, (h, w, 1))).astype(np.float32)
    out = ASSETS / "images/4k-backgrounds/studio-blue-gradient-4k.png"
    Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).save(out)
    print("image:", out.name)


def img_finance_chart_4k():
    w, h = 3840, 2160
    img = Image.new("RGB", (w, h), (7, 12, 22))
    dr = ImageDraw.Draw(img, "RGBA")
    for gx in range(0, w, 160):  # grid
        dr.line([(gx, 0), (gx, h)], fill=(30, 60, 95, 90), width=2)
    for gy in range(0, h, 160):
        dr.line([(0, gy), (w, gy)], fill=(30, 60, 95, 90), width=2)
    xs = np.linspace(80, w - 80, 60)
    ys = h * 0.78 - (np.linspace(0, 1, 60) ** 1.6) * h * 0.52 \
        + np.sin(np.linspace(0, 9, 60)) * 55
    pts = list(zip(xs, ys))
    glow = Image.new("RGB", (w, h), (0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.line(pts, fill=(0, 200, 130), width=26)
    img = Image.fromarray(np.clip(np.asarray(img, np.float32)
                                  + np.asarray(glow.filter(ImageFilter.GaussianBlur(28)), np.float32), 0, 255).astype(np.uint8))
    dr = ImageDraw.Draw(img)
    dr.line(pts, fill=(40, 255, 175), width=10)
    for px, py in pts[::6]:
        dr.ellipse([px - 14, py - 14, px + 14, py + 14], fill=(190, 255, 230))
    out = ASSETS / "images/4k-backgrounds/finance-growth-chart-4k.jpg"
    img.save(out, quality=95)
    print("image:", out.name)


def img_thumbnail_bg():
    w, h = 2560, 1440
    img = Image.new("RGB", (w, h), (16, 16, 20))
    dr = ImageDraw.Draw(img)
    dr.polygon([(0, h), (w * 0.62, 0), (w, 0), (w, h)], fill=(214, 34, 44))
    dr.polygon([(0, h), (w * 0.5, 0), (w * 0.62, 0), (0, h * 0.86)], fill=(255, 176, 32))
    out = ASSETS / "images/thumbnails/thumbnail-red-alert-bg.jpg"
    img.save(out, quality=95)
    print("image:", out.name)


def overlay_lower_third():
    w, h = 1920, 1080
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)
    dr.rounded_rectangle([90, 800, 1150, 920], 26, fill=(10, 14, 24, 235))
    dr.rounded_rectangle([90, 800, 118, 920], 12, fill=(255, 176, 32, 255))
    dr.rounded_rectangle([90, 932, 820, 988], 18, fill=(255, 176, 32, 255))
    out = ASSETS / "images/overlays-alpha/lower-third-finance.png"
    img.save(out)
    # video-editing copy bhi (editors yahin dhoondte hain)
    img.save(ASSETS / "video-editing/lower-thirds/lower-third-finance.png")
    print("overlay:", out.name)


def overlay_arrow():
    w, h = 1920, 1080
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)
    dr.polygon([(560, 420), (1160, 420), (1160, 300), (1420, 540),
                (1160, 780), (1160, 660), (560, 660)], fill=(230, 30, 40, 255),
               outline=(255, 255, 255, 255), width=14)
    out = ASSETS / "video-editing/overlays/arrow-pointer-red.png"
    img.save(out)
    print("overlay:", out.name)


def overlay_frame():
    w, h = 1920, 1080
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)
    dr.rounded_rectangle([26, 26, w - 26, h - 26], 44, outline=(255, 255, 255, 255), width=22)
    dr.rounded_rectangle([52, 52, w - 52, h - 52], 30, outline=(255, 176, 32, 255), width=6)
    out = ASSETS / "video-editing/overlays/rounded-frame-white.png"
    img.save(out)
    print("overlay:", out.name)


# ---------------------------------------------------------------- video
def green_screen_pop():
    tmp = ASSETS.parent / "_tmp_pop"
    tmp.mkdir(exist_ok=True)
    fps, n, w, h = 30, 120, 1920, 1080
    for i in range(n):
        t = i / fps
        im = Image.new("RGB", (w, h), GREEN)
        dr = ImageDraw.Draw(im)
        scale = min(1.0, t / 0.45)  # pop-in
        scale = 1 + 0.18 * math.exp(-4 * t) * math.sin(14 * t) if t > 0.45 else scale
        r = int(300 * max(scale, 0.01))
        dr.ellipse([w//2 - r, h//2 - r, w//2 + r, h//2 + r], fill=(225, 32, 42))
        r2 = int(r * 0.82)
        dr.ellipse([w//2 - r2, h//2 - r2, w//2 + r2, h//2 + r2], fill=(245, 245, 245))
        # play-triangle (YouTube style mark, text ki jagah shape)
        dr.polygon([(w//2 - 70, h//2 - 95), (w//2 - 70, h//2 + 95), (w//2 + 95, h//2)],
                   fill=(225, 32, 42))
        im.save(tmp / f"f{i:04d}.png")
    encode(tmp, "f%04d.png", ASSETS / "green-screen/green-screen-play-pop.mp4", fps)
    shutil.rmtree(tmp)


def green_screen_banner():
    tmp = ASSETS.parent / "_tmp_banner"
    tmp.mkdir(exist_ok=True)
    fps, n, w, h = 30, 120, 1920, 1080
    for i in range(n):
        t = i / fps
        slide = min(1.0, t / 0.6)
        ease = 1 - (1 - slide) ** 3
        im = Image.new("RGB", (w, h), GREEN)
        dr = ImageDraw.Draw(im)
        x0 = int(-820 + ease * 910)
        dr.rounded_rectangle([x0, 760, x0 + 820, 900], 30, fill=(12, 16, 28))
        dr.rounded_rectangle([x0, 760, x0 + 26, 900], 10, fill=(255, 176, 32))
        dr.ellipse([x0 + 48, 796, x0 + 112, 860], fill=(40, 220, 150))
        im.save(tmp / f"f{i:04d}.png")
    encode(tmp, "f%04d.png", ASSETS / "green-screen/green-screen-lower-banner.mp4", fps)
    shutil.rmtree(tmp)


def transition_luma_wipe():
    tmp = ASSETS.parent / "_tmp_wipe"
    tmp.mkdir(exist_ok=True)
    fps, n, w, h = 30, 30, 1920, 1080
    for i in range(n):
        # luma matte: black -> white left-to-right wipe (editor mein Luma Key lagayein)
        arr = np.zeros((h, w), np.uint8)
        edge = int((i + 1) / n * (w + 400)) - 200
        xs = np.arange(w)[None, :]
        arr[:] = np.clip((edge - xs) / 200.0, 0, 1) * 255
        Image.fromarray(arr, "L").convert("RGB").save(tmp / f"f{i:04d}.png")
    encode(tmp, "f%04d.png", ASSETS / "video-editing/transitions/wipe-luma-matte.mp4",
           fps, crf=10, pix="yuv420p")
    shutil.rmtree(tmp)


# ---------------------------------------------------------------- lut/audio
def write_lut():
    n = 32
    lines = ["# Teal & Orange cinematic (sample, generated)",
             f"LUT_3D_SIZE {n}", "DOMAIN_MIN 0 0 0", "DOMAIN_MAX 1 1 1"]
    for b in range(n):
        for g in range(n):
            for r in range(n):
                R, G, B = r / (n - 1), g / (n - 1), b / (n - 1)
                # shadows -> teal, highlights -> warm orange
                lum = 0.2126 * R + 0.7152 * G + 0.0722 * B
                R2 = np.clip(R + (lum - 0.5) * -0.06 + 0.03, 0, 1)
                G2 = np.clip(G + (0.5 - abs(lum - 0.5)) * 0.04, 0, 1)
                B2 = np.clip(B + (0.5 - lum) * 0.10, 0, 1)
                lines.append(f"{R2:.6f} {G2:.6f} {B2:.6f}")
    out = ASSETS / "video-editing/luts/teal-orange-cinematic.cube"
    out.write_text("\n".join(lines))
    print("lut:", out.name)


def write_wav(path: Path, samples: np.ndarray, sr: int = 48000):
    data = np.clip(samples, -1, 1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(b"".join(struct.pack("<h", int(s * 32767)) for s in data))
    print("sfx:", path.name)


def sfx():
    sr = 48000
    t = np.linspace(0, 0.5, int(sr * 0.5))
    whoosh = (np.random.default_rng(3).normal(0, 1, len(t))
              * np.sin(np.pi * t / t[-1]) ** 2)
    # simple lowpass-ish smoothing
    whoosh = np.convolve(whoosh, np.ones(180) / 180, mode="same") * 3.2
    write_wav(ASSETS / "video-editing/sfx/whoosh-soft.wav", whoosh, sr)
    t2 = np.linspace(0, 0.18, int(sr * 0.18))
    pop = np.sin(2 * np.pi * (700 * np.exp(-t2 * 18) + 120) * t2) * np.exp(-t2 * 22)
    write_wav(ASSETS / "video-editing/sfx/pop-ui.wav", pop * 0.9, sr)


def folder_readmes():
    (ASSETS / "video-editing/fonts/README.md").write_text(
        "# Fonts\n\nSirf woh fonts daalein jinki license redistribution allow karti ho "
        "(masalan Google Fonts / OFL). Font ke saath license file bhi rakhein.\n")
    (ASSETS / "video-editing/music/README.md").write_text(
        "# Music\n\nSirf apni ya royalty-free licensed music daalein (license note "
        "saath rakhein). Format: WAV 48 kHz ya MP3 320 kbps, min 44.1 kHz.\n")
    (ASSETS / "video-editing/icons/README.md").write_text(
        "# Icons\n\nSVG preferred (chhota + scalable), warna transparent PNG ≥ 512×512.\n")


def main():
    for fn in (img_studio_gradient_4k, img_finance_chart_4k, img_thumbnail_bg,
               overlay_lower_third, overlay_arrow, overlay_frame,
               green_screen_pop, green_screen_banner, transition_luma_wipe,
               write_lut, sfx, folder_readmes):
        fn()
    print("\nDone. Ab chalao: python media-assets/tools/build_catalog.py && "
          "python media-assets/tools/check_quality.py")


if __name__ == "__main__":
    main()
