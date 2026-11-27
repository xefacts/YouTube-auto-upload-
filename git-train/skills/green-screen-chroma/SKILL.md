# SKILL: Green Screen / Chroma Key — Shoot, Key, Composite

## Golden Rules
1. Background **ek hi pure green** — (0,255,0) digital ke liye,
   asal shoot par even lighting (koi shadow/gradient nahi)
2. Subject green se door: green kapray/reflective cheezen nahi
3. Digital renders/upload ke liye H.264 CRF ≤ 14 ya `yuv444p` — 4:2:0 ki
   rangat key ko ganda karti hai, is liye hamari library ki green screens
   `yuv444p` hain (checker corners verify karta hai)

## Keying har app mein
| App | Tool |
| --- | --- |
| DaVinci Resolve | Fusion **Delta Keyer** / Qualifier 3D |
| Premiere | **Ultra Key** + Spill Suppression |
| CapCut | Cutout → **Chroma key** |
| Blender | Compositor **Keying node** / VSE chroma |
| FFmpeg | `chromakey` + `despill` filter (script ready hai) |
| OBS (live) | Chroma Key filter |

## Masle aur hal
- **Green fringe edges par** → despill badhao, edge erode/choke 1px
- **Wrinkles/shadow green mein** → shoot par do lights sirf screen ke liye;
  digital par similarity threshold badhao lekin edges kharab hon to reshoot/render
- **Transparent cheezen (glass, baal)** → Delta Keyer (Resolve) sab se behtar;
  warna rotoscope/mask madad

Checker: `python media-assets/tools/check_quality.py` green corner ratio
≥ 0.95 verify karta hai — fail matlab file library ke laiq nahi.
