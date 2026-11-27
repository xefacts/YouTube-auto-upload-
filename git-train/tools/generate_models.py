#!/usr/bin/env python3
"""Sample 3D models (crate, coin, arrow, play plaque, podium) banata hai —
OBJ + GLB dono, media-assets/assets/3d-models/ mein.

Blender/editors mein seedha import ho jayenge. trimesh se export +
watertight/normals report ke saath.
Usage: python git-train/tools/generate_models.py
"""
import sys
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "media-assets" / "tools"))
from media_lib import ASSETS  # noqa: E402

OUT = ASSETS / "3d-models"


def colored(mesh: trimesh.Trimesh, rgba) -> trimesh.Trimesh:
    mesh.visual.vertex_colors = np.tile(np.array(rgba, dtype=np.uint8),
                                        (len(mesh.vertices), 1))
    return mesh


def build() -> dict[str, trimesh.Trimesh]:
    crate = colored(trimesh.creation.box(extents=[1.6, 1.6, 1.6]),
                    [168, 116, 62, 255])
    crate.apply_translation([0, 0, 0.8])

    coin = colored(trimesh.creation.cylinder(radius=0.9, height=0.22, sections=48),
                   [240, 190, 60, 255])
    coin.apply_transform(trimesh.transformations.rotation_matrix(
        np.radians(90), [1, 0, 0]))
    coin.apply_translation([0, 0, 0.9])

    shaft = trimesh.creation.cylinder(radius=0.26, height=1.5, sections=24)
    shaft.apply_transform(trimesh.transformations.rotation_matrix(
        np.radians(90), [1, 0, 0]))
    head = trimesh.creation.cone(radius=0.65, height=1.1, sections=24)
    head.apply_transform(trimesh.transformations.rotation_matrix(
        np.radians(-90), [1, 0, 0]))
    shaft.apply_translation([0, -0.6, 0])
    head.apply_translation([0, 0.65, 0])
    arrow = colored(trimesh.util.concatenate([shaft, head]), [225, 40, 48, 255])

    plaque = colored(trimesh.creation.box(extents=[2.6, 0.35, 1.8]),
                     [26, 30, 42, 255])
    plaque.apply_translation([0, 0, 0.9])
    play = trimesh.creation.cylinder(radius=0.55, height=1.05, sections=3)
    play.apply_transform(trimesh.transformations.rotation_matrix(
        np.radians(90), [0, 0, 1]) @ trimesh.transformations.rotation_matrix(
        np.radians(90), [1, 0, 0]))
    play.apply_translation([0, 0.25, 0.95])
    plaque_full = trimesh.util.concatenate(
        [plaque, colored(play, [235, 45, 55, 255])])

    podium = colored(trimesh.creation.cylinder(radius=1.4, height=0.35, sections=48),
                     [40, 130, 200, 255])
    podium.apply_translation([0, 0, 0.18])
    return {"crate": crate, "coin": coin, "arrow-3d": arrow,
            "play-plaque": plaque_full, "podium": podium}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, mesh in build().items():
        for ext in ("obj", "glb"):
            path = OUT / f"{name}.{ext}"
            mesh.export(path)
        print(f"model: {name}  verts={len(mesh.vertices)} faces={len(mesh.faces)} "
              f"watertight={mesh.is_watertight}")
    print("\nDone -> media-assets/assets/3d-models/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
