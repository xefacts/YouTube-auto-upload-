# SKILL: 3D Models — OBJ/GLB Assets for Blender & Editors

## Role
Video ke liye simple props/icons 3D mein: crate, coin, arrow, play plaque
waghera. Models `media-assets/assets/3d-models/` mein `.obj` (+`.mtl`) aur
`.glb` dono formats mein rakhein — OBJ har jagah chalta hai, GLB modern
pipeline (Blender/web/Resolve Fusion) ke liye behtar hai.

## Rules
- Scale: meters mein, object ~1–2 units; origin center, ground par base
- saaf topology: overlap faces nahi, normals bahir ki taraf
- GLB export mein textures embed karein (packed), warna saath folder rakho
- File size chhota: video props ke liye < 5 MB/model kaafi hai

## Generator
`git-train/tools/generate_models.py` (trimesh) — box/crate, coin, arrow,
play-button plaque, podium banata hai, OBJ + GLB dono export karta hai aur
watertight/normals report deta hai. Blender mein khud banana ho to
`integrations/blender/make_basic_models.py`.

## Free sources (CC0/CC-BY)
Poly Haven models, Quaternius (CC0 game assets), Kenney.nl (CC0),
Khronos glTF samples — `registry/FREE_SOURCES.md`. CC-BY ho to video
description mein credit lazmi dein.
