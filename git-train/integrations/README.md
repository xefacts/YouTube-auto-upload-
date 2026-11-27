# Integrations — Har App Ke Ready Scripts

| App | Script | Kahan chalta hai | Test status |
| --- | --- | --- | --- |
| FFmpeg | `ffmpeg/key_and_composite.sh`, `ffmpeg/apply_lut_and_loudnorm.sh` | kahin bhi (server/CI bhi) | ✅ composite asal test pass |
| CapCut/JianYing | `capcut/make_draft.py` (`pip install pymediainfo` lazmi) | user machine, draft app mein khulta hai | ✅ draft generate pass |
| DaVinci Resolve | `davinci-resolve/import_media_assets.py` | Resolve Studio khula ho | script ready (module Resolve ke saath aata hai) |
| Premiere Pro | `premiere-pro/pymiere_build_timeline.py` | Premiere khula ho | script ready (vendored pymiere) |
| Blender | `blender/*.py` (bpy) | Blender / `blender -b -P` | script ready |

Desktop apps (Resolve/Premiere/Blender/CapCut) is server par install nahi
hosakte — ye paid/GUI apps hain. Un ke scripts aap ki machine par un apps
ke andar chalte hain; FFmpeg aur CapCut-draft wala hissa yahin verify ho gaya hai.
