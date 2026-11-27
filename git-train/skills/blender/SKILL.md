# SKILL: Blender — 3D Models, Textures, Green-Screen & Turntable Renders

## Role
3D side ka kaam: models banana/import, PBR textures lagana, product/object
shots render karna, aur YouTube ke liye 3D green-screen / transparent renders.

## Standard Settings
- Render engine: **Eevee** (speed) previews ke liye, **Cycles** final ke liye
  (128–256 samples, denoise ON)
- Resolution: 1920×1080 minimum, 4K final jahan object hero ho; fps project jaisa
- Color management: Filmic/AgX, exposure scene ke hisaab se
- Output: PNG sequence ya EXR (alpha ke liye), video FFmpeg H.264 CRF ≤ 14

## Workflow
1. **Models**: `media-assets/assets/3d-models/` se `.obj/.glb` import
   (File → Import). Scale apply (Ctrl+A), origin center. Khud banayein to
   `git-train/integrations/blender/make_basic_models.py` se starter models.
2. **Textures**: `media-assets/assets/textures/` — har texture ke saath
   `_normal` map bhi hai. Shader Editor: Image Texture (Color Space:
   Albedo = sRGB, Normal/Roughness = Non-Color) → Principled BSDF.
   Seamless hain, Mapping scale se size adjust karein.
3. **Lighting**: 3-point (Key Area Light 800W, Fill 300W, Rim 500W) ya HDRI.
   Background shots ke liye world strength 0.6–1.0.
4. **Green-screen render**: World color pure green (0,1,0) RGB, film
   transparent OFF, object ko green par render — बिल्कुल hamari
   `media-assets/assets/green-screen/` standard par. Alpha chahiye to
   Film → Transparent ON + PNG RGBA.
   Script: `git-train/integrations/blender/render_green_screen.py`
5. **Turntable**: object ke gird 360° camera, 120 frames @30fps —
   `git-train/integrations/blender/render_turntable.py`.
6. **Export model**: dusre editors ke liye `.glb` (File → Export → glTF),
   textures packed.

## Sources (registry → blender)
- UvSquares (vendored, UV saaf karne ke liye), BlenderGIS, ucupaint
  (texture layers), Epic BlenderTools. Downloads: blender.org (free/GPL).
- Free textures/models: Poly Haven (CC0), ambientCG (CC0) — list
  `git-train/registry/FREE_SOURCES.md` mein.

## Checklist
- [ ] Normals sahi (koi ulta face/black patch nahi)
- [ ] Texture seam nazar nahi (seamless tiling test: texture 3×3 repeat)
- [ ] Alpha/green render mein object edges par green spill ho to despill editor mein
- [ ] Final render resolution/fps project se match
