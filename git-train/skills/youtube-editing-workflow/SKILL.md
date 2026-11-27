# SKILL: YouTube Editing Workflow — Is Repo Ki Pipeline Ke Saath

## Poora Flow (repo ke maujood tools se bandha hua)
1. **Assets**: jo chahiye `media-assets/` se lo (catalog: `media-assets/CATALOG.md`).
   Na mile to pehle wahan add karo — `media-assets/tools/add_asset.py`
   (quality gate pass lazmi).
2. **3D/textures chahiye** → Blender skill; models/textures pehle
   `git-train/tools/generate_*.py` se banao ya FREE_SOURCES se CC0 le lo.
3. **Edit**: Resolve (main) / Premiere / CapCut — unki SKILL.md ke standard
   settings par. Green screen aur LUT ke steps unhi files mein hain.
4. **Rough processing server par** → FFmpeg recipes (resize, key, loudnorm).
5. **Export**: 1080p/4K H.264, -14 LUFS. Filename final title ka slug.
6. **Upload**: is repo ki main pipeline (`main.py`) — Drive `Raw_Videos`
   ya `videos/` mein file rakho; baaki (quality score, SEO metadata,
   scheduling 14:00/20:00 ET) pipeline khud karti hai. Rules repo ke
   root `README.md` mein hain.
7. **Thumbnail**: `media-assets/assets/images/thumbnails/` se art +
   first-frame match; text ≤ 4 alfaaz, mobile par parha jaye.

## Retention Editing Rules (har edit mein)
- Pehle 3 sec: sab se strong frame/claim (hook)
- Har 3–7 sec mein visual change (cut, overlay, zoom, SFX)
- Pattern interrupt har ~30 sec (angle/B-roll/graphic change)
- SFX sirf transitions/emphasis par — har cut par nahi

## Pre-Publish Checklist
- [ ] Quality gate: `python media-assets/tools/check_quality.py` (agar naye assets add kiye)
- [ ] -14 LUFS, captions, green fringe nahi
- [ ] Title/description/tags Gemini se (pipeline khud karti hai)
- [ ] Thumbnail text mobile-readable, video ke pehle frame se match
