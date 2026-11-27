# SKILL: DaVinci Resolve — Video Editing, Fusion Green Screen, Color

## Role
Is pipeline ka main finishing editor. Raw video → edit → green screen key →
color (LUT) → captions → YouTube-ready export. Quality standard
`media-assets/docs/QUALITY_STANDARD.md` se match lazmi hai.

## Standard Project Settings
- Timeline: **1920×1080 (ya source 4K ho to 3840×2160)**, fps = source fps (24/30/60 — mix na karein)
- Color science: DaVinci YRGB Color Managed, output Rec.709 Gamma 2.4
- Audio: -14 LUFS integrated, true peak ≤ -1 dBTP (YouTube standard)

## Workflow (har video)
1. **Media import**: `media-assets/` se assets lein; Resolve script
   `git-train/integrations/davinci-resolve/import_media_assets.py` media pool
   mein folders bana kar import karta hai.
2. **Edit page**: cuts pehle, phir B-roll/overlays upper tracks par.
   Jump cuts par 4–6 frame ka chhota cross dissolve ya morph cut.
3. **Green screen (Fusion page)**: clip select → Fusion → **Delta Keyer**
   (ya Ultra Keyer-style Primatte). Background color pick → Clean Foreground/
   Background noise sliders → despill lazmi. Hamari green screens pure
   (0,255,0) hain is liye key saaf aana chahiye; fringe aaye to despill badhao.
4. **Lower thirds / overlays**: `media-assets/assets/video-editing/lower-thirds/`
   PNGs ko video track par rakho, 3–5 sec, fade in/out 6 frames.
5. **Color page**: CST in (agar log) → exposure/WB → hamari LUT
   `media-assets/assets/video-editing/luts/teal-orange-cinematic.cube`
   (node par Input LUT, intensity 0.6–0.85) → halki contrast/S curve.
6. **Captions**: auto-subtitles (Studio) ya vendored **StoryToolkitAI**
   (`git-train/vendor/StoryToolkitAI`, GPL-3.0) se transcription; captions
   max 42 chars/line, 2 lines.
7. **Fairlight**: voice pehle (-14 LUFS), SFX (`media-assets/.../sfx/`) -18 dB
   se neeche, music ducking.
8. **Deliver page**: YouTube preset — H.264, resolution timeline jaisi,
   bitrate 1080p: 16–25 Mbps / 4K: 45–68 Mbps (VP9 ke liye 4K upload behtar),
   audio AAC 320 kbps. Filename = final title slug.

## Automation hooks
- Python scripting (Studio): Scripts → `Resolve.exe -script` / Fusion scripting.
  Console: `fusion = resolve.Fusion()`; hamara import script dekho.
- Registry sources (`git-train/registry/SOURCES.md` → davinci-resolve):
  StoryToolkitAI (AI transcription), auto-subs (subtitles), davincibox.

## Checklist (export se pehle)
- [ ] Koi frame black/flash nahi, green fringe nahi
- [ ] LUT ke baad skin tones natural (vectorscope skin-tone line)
- [ ] Audio -14 LUFS, captions synced
- [ ] Pehle 3 sec mein hook frame — thumbnail se match
