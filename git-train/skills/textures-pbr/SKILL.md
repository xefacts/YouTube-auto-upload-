# SKILL: Textures (PBR) — Seamless Albedo + Normal Maps

## Role
Blender/3D aur background design ke liye seamless textures. Hamari generated
textures `media-assets/assets/textures/` mein hain — albedo ke saath `_normal`
bhi, taake Blender mein seedha Principled BSDF par lag jayein.

## Rules
- **Seamless lazmi**: 3×3 tile karke dekho, edge par line nahi aani chahiye
  (procedural generation mein periodic noise is ka khayal rakhta hai)
- Size: 2048×2048 standard (4K hero surfaces ke liye 4096)
- Color spaces: Albedo = sRGB, Normal/Roughness = **Non-Color** (ye ghalti sab se aam hai)
- Normal map Blender/OpenGL format (Y+); DirectX wali ho to green channel invert

## Generator
`git-train/tools/generate_textures.py` — brick, wood, brushed metal, marble,
carbon fiber, grunge. Height map se Sobel normal map khud banta hai.
Nayi texture add karne par `media-assets/tools/check_quality.py` size +
(normal ke liye) file pair check karta hai.

## Free sources (CC0 — bina tension use)
Poly Haven, ambientCG, cgbookcase — poori list `registry/FREE_SOURCES.md`.
GitHub procedural tools: TextureLab, Material Maker (registry → textures).
License hamesha asset ke page par dobara confirm karein.
