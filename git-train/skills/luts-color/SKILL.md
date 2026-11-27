# SKILL: LUTs & Color Grading

## Role
Ek jaisa cinematic look har video par. Hamari LUT:
`media-assets/assets/video-editing/luts/teal-orange-cinematic.cube` (size 32).

## Order of Operations (har editor mein yahi)
1. **Correction pehle**: exposure, white balance, contrast — LUT ghalat
   exposure ko theek nahi karti
2. Log footage ho to pehle CST/technical transform Rec.709 mein
3. **LUT** intensity 60–85% (100% aksar zyada hota hai)
4. Skin tones check: vectorscope ki skin-tone line; teal shadows skin par na aayein
5. Halki vignette/grain aakhir mein (optional)

## LUT Lagana
| App | Jagah |
| --- | --- |
| DaVinci Resolve | Color page → node right-click → LUT / Gallery |
| Premiere | Lumetri Color → Creative/Input LUT |
| CapCut | Adjust → Filter/LUT import |
| FFmpeg | `lut3d=file.cube` filter |
| Blender | Color management — sirf render look ke liye, video LUT nahi |

## Khud LUT banana
Resolve mein grade karke Timeline → Generate LUT (33pt) export karein.
`.cube` format har jagah chalta hai. Nayi LUT library mein add karte waqt
checker `LUT_3D_SIZE ≥ 16` verify karta hai.

Registry: open-display-transform, godot LUT shader — `registry/SOURCES.md`.
