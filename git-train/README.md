# Git Train — Skills, GitHub Sources & App Integrations

Ye folder is repo ke "trained dimagh" hai: **har app (DaVinci Resolve,
Blender, CapCut, Premiere, FFmpeg) ki SKILL files**, GitHub ke best
open-source projects ki **live registry**, kuch selected repos ke **asal
clones**, aur har app ke liye **ready-to-run integration scripts**.
Pipeline aur editor inhi skills ke standard par kaam karte hain.

> Sach ye hai: DaVinci Resolve / Premiere jaise paid desktop apps ka
> "access" koi GitHub repo nahi de sakta — wo aap ki machine par install
> hote hain. Yahan un ke liye **scripting access** hai (Resolve Python,
> Premiere Pymiere, CapCut drafts, Blender bpy) jin se pipeline un apps ko
> control kar sakti hai. FFmpeg wala hissa server par asal mein chalta hai.

## 📚 Skills (pehle ye parhein)

| Skill | File | Kaam |
| --- | --- | --- |
| DaVinci Resolve | [skills/davinci-resolve/SKILL.md](skills/davinci-resolve/SKILL.md) | Editing, Fusion key, Color, Deliver settings |
| Blender | [skills/blender/SKILL.md](skills/blender/SKILL.md) | 3D, textures, green-screen/turntable render |
| CapCut | [skills/capcut/SKILL.md](skills/capcut/SKILL.md) | Shorts, captions, draft automation |
| Premiere Pro | [skills/premiere-pro/SKILL.md](skills/premiere-pro/SKILL.md) | Timeline, Ultra Key, Lumetri, Pymiere |
| FFmpeg | [skills/ffmpeg/SKILL.md](skills/ffmpeg/SKILL.md) | Server-side auto processing recipes |
| Textures (PBR) | [skills/textures-pbr/SKILL.md](skills/textures-pbr/SKILL.md) | Seamless albedo+normal, CC0 sources |
| 3D Models | [skills/3d-models/SKILL.md](skills/3d-models/SKILL.md) | OBJ/GLB rules, free model sources |
| Green Screen | [skills/green-screen-chroma/SKILL.md](skills/green-screen-chroma/SKILL.md) | Keying har app mein, masle/hal |
| LUTs & Color | [skills/luts-color/SKILL.md](skills/luts-color/SKILL.md) | Grading order, LUT use banana |
| YouTube Workflow | [skills/youtube-editing-workflow/SKILL.md](skills/youtube-editing-workflow/SKILL.md) | Asset → edit → upload end-to-end |

Machine-readable list: [skills/skills.json](skills/skills.json)

## 🌐 GitHub Registry (live information)

```bash
GH_TOKEN=$(gh auth token) python git-train/tools/fetch_github_registry.py
```

→ [registry/SOURCES.md](registry/SOURCES.md): 10 categories, top repos
(stars, license, size). Refresh kabhi bhi dobara chalane se ho jata hai.
Free (CC0) textures/models ki alag list: [registry/FREE_SOURCES.md](registry/FREE_SOURCES.md)

## 📦 Vendored Repos (selected clones — `tools/clone_selected.py`)

| Repo | Kaam | License |
| --- | --- | --- |
| `vendor/StoryToolkitAI` | Resolve ke liye AI transcription/search | GPL-3.0 |
| `vendor/pyJianYingDraft` | CapCut/JianYing drafts Python se | Apache-2.0 |
| `vendor/pymiere` | Premiere ko Python se control | GPL-3.0 |
| `vendor/UvSquares` | Blender UV addon | GPL-2.0 |
| `vendor/alpha-movie` | Alpha-channel video reference | Apache-2.0 |
| `vendor/ShortGPT` | Shorts automation framework | MIT |

Poora manifest (commit hashes ke saath): [vendor/VENDOR.md](vendor/VENDOR.md).
Har repo **apni LICENSE** ke tehet hai — reuse se pehle andar wali license parhein.

## 🔌 Integrations (ready-to-run)

- `integrations/ffmpeg/key_and_composite.sh` — green screen → background composite ✅ (tested)
- `integrations/ffmpeg/apply_lut_and_loudnorm.sh` — LUT + -14 LUFS
- `integrations/capcut/make_draft.py` — JianYing draft auto-generate ✅ (tested; `pip install pymediainfo` chahiye)
- `integrations/davinci-resolve/import_media_assets.py` — Resolve media pool import (Resolve Studio mein chalega)
- `integrations/premiere-pro/pymiere_build_timeline.py` — Premiere project/timeline (Premiere khula ho)
- `integrations/blender/` — `render_green_screen.py`, `render_turntable.py`, `make_basic_models.py` (Blender mein chalein ge)

## 🎨 Asset Generators (naye textures/models)

```bash
python git-train/tools/generate_textures.py   # 6 seamless PBR textures (albedo+normal, 2048²)
python git-train/tools/generate_models.py     # 5 models (OBJ+GLB): crate, coin, arrow, play plaque, podium
python media-assets/tools/build_catalog.py    # catalog refresh
python media-assets/tools/check_quality.py    # quality gate (35/35 pass chahiye)
```

Output seedha `media-assets/assets/textures/` aur `media-assets/assets/3d-models/`
mein jata hai — phir wahi purana flow: quality check → catalog → commit → push.
