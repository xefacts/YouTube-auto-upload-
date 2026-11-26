# Asset Kaise Add Karein — Step by Step

## 1. Category chunein

| Aap ke paas hai… | Category |
| --- | --- |
| 4K background image | `4k-backgrounds` |
| Thumbnail art | `thumbnails` |
| Transparent PNG overlay | `overlays-alpha` |
| Green screen video | `green-screen` |
| Editor overlay / frame / arrow | `overlays` |
| Transition (luma/alpha) | `transitions` |
| Lower-third plate | `lower-thirds` |
| `.cube` LUT | `luts` |
| Sound effect | `sfx` |
| Music loop | `music` |
| Font (license-free) | `fonts` |
| Icon | `icons` |

## 2. Add karein (quality gate ke saath)

```bash
pip install Pillow numpy opencv-python-headless   # ek dafa
python media-assets/tools/add_asset.py /path/to/file.mp4 --category green-screen --name my-pop
```

- Quality fail ho to file **reject** ho jati hai aur wajah print hoti hai
  (masalan "video 1280x720 < minimum 1920x1080").
- Pass ho to file sahi folder mein copy + `catalog.json`/`CATALOG.md` update.

Manual tareeqa bhi hai: file seedha sahi folder mein rakho, phir:

```bash
python media-assets/tools/check_quality.py
python media-assets/tools/build_catalog.py
```

## 3. Naam ka tareeqa (naming)

`lowercase-kebab-case`, koi spaces nahi, naam se pata chale kya hai:

✅ `green-screen-subscribe-pop-4k.mp4` · `finance-chart-bg-4k.jpg` · `whoosh-soft.wav`
❌ `VID_2024 final FINAL (2).mp4` · `IMG_0091.png`

## 4. Commit + push

```bash
git add media-assets
git commit -m "assets: add subscribe pop green screen (4K)"
git push
```

GitHub Actions (`validate-media-assets.yml`) push par dobara quality gate
chalayega — wahan fail ho to file fix karke dobara push karein.

## 5. Editor mein use

- **Green screen:** Premiere/ CapCut / DaVinci mein clip ko timeline par
  rakho → Ultra Key / Chroma Key → green select → done. `yuv444p` wali files
  sab se saaf key dengi.
- **Luma transition:** clip ko video ke upar rakho → effect "Luma Key" ya
  transition "Gradient Wipe" lagao.
- **LUT:** Effects → Lumetri Color → Input LUT → `.cube` select.
- **Alpha PNG overlays:** seedha video track ke upar drag karo.
