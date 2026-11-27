# SKILL: FFmpeg — Fully Automatic Video Processing (no GUI)

## Role
Server/CI par bina kisi editor ke video kaam: transcode, resize, green-screen
keying (chromakey), LUT lagana, loudness normalize, thumbnails, GIF/previews.
Ye is sandbox mein asal mein chalta hai — baaki apps ke scripts user ki
machine par chalte hain, lekin FFmpeg wali pipeline yahin automate hoti hai.

## Golden Rules
- Quality: H.264 CRF ≤ 18 final, green screen ke liye CRF ≤ 14 + `yuv444p`
- Audio: AAC 320k ya loudnorm `-14 LUFS, TP -1`
- Kabhi bhi original ko overwrite nahi — output `_out` suffix ke saath

## Recipes (integrations/ffmpeg/ mein ready scripts)
| Kaam | Script / Command |
| --- | --- |
| Green screen key → transparent | `chromakey=0x00FF00:0.12:0.05,format=rgba` → `.mov` (qtrle/ProRes) |
| Green screen ko background par composite | `overlay` filter (script: `key_and_composite.sh`) |
| LUT lagana | `lut3d=media-assets/assets/video-editing/luts/teal-orange-cinematic.cube` |
| Loudness normalize | `loudnorm=I=-14:TP=-1:LRA=11` (two-pass behtar) |
| 4K → 1080p | `scale=1920:-2:flags=lanczos` |
| Vertical Shorts | `crop=ih*9/16:ih,scale=1080:1920` |
| Pehla frame / poster | `-frames:v 1` (hamari pipeline OCR isi par karti hai) |
| Preview GIF | `fps=12,scale=480:-1:flags=lanczos,palettegen/paletteuse` |

## Green Screen Keying (tafseel)
```
ffmpeg -i green.mp4 -i bg.jpg -filter_complex \
"[0:v]chromakey=0x00FF00:0.12:0.05[keyed];[1:v][keyed]overlay=0:0,format=yuv420p" \
-c:v libx264 -crf 14 out.mp4
```
0.12 similarity hamari pure-green files ke liye kaafi hai; asli footage
(shadow/gradient wali) par 0.2–0.3 + `despill` lagayein.

## Sources
FFmpeg (LGPL/GPL), LosslessCut, MoneyPrinterTurbo — `registry/SOURCES.md`.
Is repo mein ffmpeg binary Python `imageio-ffmpeg` se milta hai
(`media-assets/tools/generate_sample_assets.py` yahi use karta hai).
