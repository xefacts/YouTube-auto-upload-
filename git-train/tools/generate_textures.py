#!/usr/bin/env python3
"""Seamless PBR textures generate karta hai (albedo + normal map, 2048x2048).

Saari noise periodic (integer-frequency sinusoids) hai, is liye texture
hamesha perfectly tile hoti hai — Blender mein seam nahi aati.
Output: media-assets/assets/textures/<name>.jpg + <name>_normal.png

Usage: python git-train/tools/generate_textures.py
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "media-assets" / "tools"))
from media_lib import ASSETS  # noqa: E402

OUT = ASSETS / "textures"
SIZE = 2048
RNG = np.random.default_rng(42)


def periodic_noise(size: int, octaves=(4, 8, 16, 32), seed=1) -> np.ndarray:
    """Tileable fractal noise: integer-frequency sinusoids ka sum —
    integer frequencies ki wajah se har layer perfectly tile hoti hai."""
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:size, 0:size].astype(np.float64)
    out = np.zeros((size, size))
    amp = 1.0
    for f in octaves:
        layer = np.zeros((size, size))
        for _ in range(20):  # random directions at integer frequencies
            i, j = rng.integers(-f, f + 1, 2)
            if i == 0 and j == 0:
                continue
            layer += np.sin(2 * np.pi * (i * x + j * y) / size
                            + rng.uniform(0, 2 * np.pi))
        out += amp * layer / 8.0
        amp *= 0.55
    out -= out.min()
    return out / (out.max() + 1e-9)


def normal_from_height(h: np.ndarray, strength: float = 2.0) -> Image.Image:
    gx = np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)  # roll = tile-safe
    gy = np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)
    n = np.dstack([-gx * strength, gy * strength, np.ones_like(h)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return Image.fromarray(((n * 0.5 + 0.5) * 255).astype(np.uint8))


def save(name: str, rgb: np.ndarray, height: np.ndarray):
    OUT.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).save(
        OUT / f"{name}.jpg", quality=94)
    normal_from_height(height).save(OUT / f"{name}_normal.png")
    print("texture:", name)


def brick():
    s, bh, bw, m = SIZE, 128, 512, 14  # brick h/w + mortar
    y, x = np.mgrid[0:s, 0:s]
    row = (y // bh) % 2
    xx = (x + row * bw // 2) % bw
    inside = (xx > m) & (xx < bw - m) & ((y % bh) > m) & ((y % bh) < bh - m)
    n = periodic_noise(s, seed=11)
    base = np.dstack([np.full((s, s), 142), np.full((s, s), 62), np.full((s, s), 44)])
    vary = (n[..., None] * 60 - 30)
    rgb = np.where(inside[..., None], base + vary, np.array([168, 160, 148]))
    height = inside.astype(float) * 0.8 + n * 0.2
    save("brick-wall", rgb, height)


def wood():
    s = SIZE
    y, x = np.mgrid[0:s, 0:s].astype(float)
    plank = (x // 512) % 4
    # Vertical grain: x-direction mein tez variation, y mein lambi streaks
    rng = np.random.default_rng(5)
    grain = np.zeros((s, s))
    for _ in range(60):
        i = rng.integers(-48, 49)
        j = rng.integers(-3, 4)
        grain += np.sin(2 * np.pi * (i * x + j * y) / s + rng.uniform(0, 2 * np.pi))
    grain = (grain - grain.min()) / (grain.max() - grain.min())
    rings = 0.5 + 0.5 * np.sin(2 * np.pi * (x % 512) / 90.0 + grain * 5.0)
    n = periodic_noise(s, seed=6)
    tone = 108 + rings * 46 + grain * 38 + n * 22 + plank * 9
    rgb = np.dstack([tone * 1.28, tone * 0.84, tone * 0.47])
    seam = ((x % 512) < 5)
    rgb[seam] *= 0.5
    save("wood-planks", rgb, rings * 0.6 + grain * 0.4)


def brushed_metal():
    s = SIZE
    # Horizontal brushing: har row ki apni halki value, andar streaks smooth
    row_val = 168 + np.convolve(RNG.normal(0, 16, s), np.ones(24) / 24, mode="same")
    streak = np.convolve(RNG.normal(0, 7, s * 2), np.ones(60) / 60, mode="same")[:s]
    img = row_val[:, None] + streak[None, :] * 0.4
    n = periodic_noise(s, seed=9) * 8
    rgb = np.dstack([img + n] * 3)
    save("brushed-metal", rgb, np.repeat(row_val[:, None] / 255.0, s, axis=1))


def marble():
    s = SIZE
    y, x = np.mgrid[0:s, 0:s].astype(float)
    turb = periodic_noise(s, seed=21) * 10
    vein = np.abs(np.sin(2 * np.pi * (x / s * 2 + y / s) + turb))
    vein = np.power(1 - vein, 8)
    base = 225 - periodic_noise(s, seed=22) * 28
    v = base - vein * 150
    rgb = np.dstack([v, v - 4, v + 8])
    save("marble-white", rgb, vein)


def carbon_fiber():
    s, cell = SIZE, 32
    y, x = np.mgrid[0:s, 0:s]
    cx, cy = (x // cell) % 2, (y // cell) % 2
    horiz = (cx + cy) % 2 == 0
    shade = np.where(horiz, np.sin((x % cell) / cell * np.pi),
                     np.sin((y % cell) / cell * np.pi))
    v = 28 + shade * 62
    rgb = np.dstack([v, v, v + 6])
    save("carbon-fiber", rgb, shade)


def grunge():
    n = periodic_noise(SIZE, octaves=(4, 8, 16, 32, 64), seed=31)
    v = 52 + n * 120
    rgb = np.dstack([v, v * 0.96, v * 0.88])
    save("grunge-dark", rgb, n)


if __name__ == "__main__":
    for fn in (brick, wood, brushed_metal, marble, carbon_fiber, grunge):
        fn()
    print("\nDone -> media-assets/assets/textures/ "
          "(check: python media-assets/tools/check_quality.py)")
