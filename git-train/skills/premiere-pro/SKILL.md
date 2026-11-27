# SKILL: Adobe Premiere Pro — Professional Timeline Editing

## Role
Resolve ka alternative pro editor. Hamare assets (LUT, overlays, green
screens) Premiere-first projects mein yahan use hote hain.

## Standard Settings
- Sequence: 1920×1080 (ya 4K), fps source jaisa; audio 48 kHz
- Export (Media Encoder): H.264, VBR 2-pass, 1080p 16–25 Mbps / 4K 45–68 Mbps,
  AAC 320 kbps; YouTube ke liye 4K upload (VP9) preferred

## Workflow
1. **Import bins**: Footage / Green Screen / Overlays / SFX — hamari
   `media-assets` folder structure jaisi hi bins banao.
2. **Green screen**: clip → Effects → **Ultra Key** → Key Color green →
   Pedestal/Highlights adjust, Spill Suppression ON. (Lumetri se pehle key karo.)
3. **Color**: Lumetri Color → Input LUT → `media-assets/.../teal-orange-cinematic.cube`,
   intensity ~70%, phir wheels se skin tone theek.
4. **Lower thirds**: alpha PNGs nest karke 3–5 sec, Essential Graphics se text.
5. **Audio**: Essential Sound → Dialogue loudness auto-match -14 LUFS.

## Automation
- **Pymiere** (vendored `git-train/vendor/pymiere`, GPL-3.0): Python se
  Premiere ko control — project banana, clips timeline par lagana, markers.
  Premiere khula hona lazmi hai (ExtendScript bridge).
  Example: `git-train/integrations/premiere-pro/pymiere_build_timeline.py`
- ExtendScript (.jsx): File → Scripts → Run Script File.

## Registry sources
Pymiere, Premiere MCP servers, Adobe_Premiere_Pro_MCP — `registry/SOURCES.md`.
