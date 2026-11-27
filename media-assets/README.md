# HQ Media Assets Library — High Quality Images, Green Screens & Video Editing Assets

Ek hi jagah jahan se aap **high-quality images, green screen videos aur video
editing assets** GitHub par push / pull kar sakte hain — bilkul organized,
quality-checked aur catalog ke saath.

Ye library is repo (`YouTube-auto-upload-`) ke andar ek self-contained project
hai: `media-assets/`. Koi bhi asset daalne se pehle automatic quality gate se
guzarta hai, taake low-quality file kabhi push na ho.

---

## 📁 Structure

```
media-assets/
├── assets/
│   ├── images/
│   │   ├── 4k-backgrounds/     # 3840×2160 backgrounds (PNG/JPG)
│   │   ├── thumbnails/         # 1920×1080+ thumbnail art
│   │   └── overlays-alpha/     # transparent PNG overlays
├── textures/                   # seamless PBR textures 2048² (albedo + normal) — git-train se generated
├── 3d-models/                  # OBJ/GLB props (crate, coin, arrow, play plaque, podium)
│   ├── green-screen/           # 1080p/4K chroma-key videos (pure green)
│   └── video-editing/
│       ├── overlays/           # alpha overlays, frames, arrows
│       ├── transitions/        # luma-matte / wipe transitions
│       ├── lower-thirds/       # name/title plates (alpha PNG + video)
│       ├── luts/               # .cube color-grading LUTs
│       ├── sfx/                # whoosh, pop, click… (WAV 48 kHz)
│       ├── music/              # background loops
│       ├── fonts/              # sirf license-free fonts daalein
│       └── icons/              # SVG/PNG icons
├── previews/                   # har asset ki chhoti preview image (auto-generated)
├── tools/
│   ├── add_asset.py            # naya asset add + validate + catalog update
│   ├── check_quality.py        # saare assets ka quality gate (CI mein bhi chalta hai)
│   ├── build_catalog.py        # catalog.json + CATALOG.md dobara banata hai
│   └── generate_sample_assets.py  # sample HQ assets dobara generate karne ke liye
├── catalog.json                # machine-readable index (auto-generated)
├── CATALOG.md                  # human-readable index (auto-generated)
└── docs/
    ├── QUALITY_STANDARD.md     # kitni quality lazmi hai (rules)
    ├── GITHUB_LIMITS_AND_LFS.md# GitHub ki limits + Git LFS setup
    └── HOW_TO_ADD_ASSETS.md    # step-by-step: asset kaise daalein
```

## ✅ Quality Standard (short version)

| Type | Minimum | Recommended |
| --- | --- | --- |
| Image / background | 1920×1080 | **3840×2160 (4K)**, PNG ya JPG q≥90 |
| Thumbnail | 1920×1080 | 2560×1440 ya 4K source |
| Alpha overlay | 1920×1080 PNG (alpha lazmi) | 4K PNG |
| Green screen | 1920×1080, 30 fps, pure green corners | 4K, 60 fps, H.264 CRF ≤14 / ProRes |
| Editing video asset | 1920×1080, 30 fps | 4K |
| SFX / music | WAV/MP3, ≥44.1 kHz | WAV 48 kHz 16-bit |
| LUT | `.cube` (size ≥16) | size 32/33 |

Poori tafseel: [docs/QUALITY_STANDARD.md](docs/QUALITY_STANDARD.md)

## 🚀 Asset kaise add karein

```bash
# 1) Quality check ke saath asset library mein daalein
python media-assets/tools/add_asset.py path/to/my-green-screen.mp4 \
    --category green-screen --name subscribe-pop-green

# 2) Saari library dobara check karein
python media-assets/tools/check_quality.py

# 3) Catalog refresh karein (add_asset.py ye khud bhi kar deta hai)
python media-assets/tools/build_catalog.py
```

Dependencies (sirf tools ke liye, assets ke liye nahi):

```bash
pip install Pillow numpy opencv-python-headless
```

## 🗄️ Badi files ke liye Git LFS (lazmi parhein)

GitHub ek file ko **100 MB se upar direct push nahi** karne deta, aur 50 MB+
par warning deta hai. Is liye is library mein saari media files **Git LFS**
se track hoti hain (`media-assets/.gitattributes`). Setup sirf ek dafa:

```bash
git lfs install
git pull   # LFS files download ho jayengi
```

Tafseel aur limits: [docs/GITHUB_LIMITS_AND_LFS.md](docs/GITHUB_LIMITS_AND_LFS.md)

> Note: 100 MB se bari file (masalan lambi ProRes green screen) GitHub par
> LFS se bhi **5 GB per-file limit** tak ja sakti hai, lekin behtar hai ke
> har asset < 500 MB rakhein. Us se bari raw files Google Drive par rakhein
> aur yahan sirf final/exported HQ version push karein — bilkul is repo ke
> maujooda Drive workflow ki tarah.

## 🤖 Automation

- `.github/workflows/validate-media-assets.yml` — jab bhi `media-assets/**`
  push hota hai, GitHub Actions saare assets ka quality gate chalata hai.
  Low-quality asset push hoga to check **fail** ho jayega.
- `catalog.json` / `CATALOG.md` hamesha auto-generated hain — haath se edit
  na karein, `build_catalog.py` chalayein.

## 🎞️ Sample Assets

Library khaali nahi hai — `tools/generate_sample_assets.py` se banay gaye
ready-to-use HQ samples pehle se mojood hain (4K backgrounds, alpha overlays,
2 green screens, luma transition, LUT, SFX). List ke liye
[CATALOG.md](CATALOG.md) dekhein.
