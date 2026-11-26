# Quality Standard — kya "high quality" matlab hai yahan

Har asset `tools/quality_rules.json` ke rules se check hota hai
(`tools/check_quality.py`, aur GitHub Actions mein bhi). Fail = push rok do,
pehle fix karo.

## Images

| Cheez | Minimum (fail is se neeche) | Recommended |
| --- | --- | --- |
| Backgrounds | 1920×1080 | **3840×2160 (4K)** PNG ya JPG quality ≥ 90 |
| Thumbnails | 1920×1080 | 2560×1440 / 4K source, export 1280×720 ya 1920×1080 |
| Alpha overlays | 1920×1080 PNG **with alpha** | 4K PNG, saaf edges (koi white fringe nahi) |

- Screenshot ko upscale karke "4K" na banao — checker sirf size dekhta hai,
  lekin viewer ko blur nazar aata hai. Hamesha original resolution par export karo.
- Text baked-in images mein font kam az kam itna bara ho ke mobile par parha jaye.

## Green Screen Videos

| Cheez | Minimum | Recommended |
| --- | --- | --- |
| Resolution | 1920×1080 | 3840×2160 (4K) |
| FPS | 30 | 30/60 (project ke fps se match) |
| Background | **pure green** — corners checker se verify hote hain (≥95% green pixels) | RGB (0, 255, 0) ya (0, 177, 64) |
| Codec / quality | H.264 CRF ≤ 18 | CRF ≤ 14, `yuv444p` ya ProRes 422 (chroma key saaf aata hai) |
| Duration | jitni zaroorat | loopable ho to ideal |

- Green par **koi shadow, gradient, text ya watermark nahi** — subject ke
  ilawa har pixel aik hi green ho, warna key ganda aayega.
- Subject green se takraye nahi: subject mein green kapray/props na hon.

## Video Editing Assets

- Overlays/transitions: 1920×1080 minimum, project fps par.
- Alpha video chahiye to `.mov` (ProRes 4444 / qtrle) — `.mp4` alpha support
  nahi karta. Alpha PNG sequence bhi acceptable hai.
- Luma transitions grayscale `.mp4` (black→white), editor mein Luma Key /
  Gradient Wipe laga kar use hote hain.
- LUTs: `.cube`, `LUT_3D_SIZE` ≥ 16 (recommended 32/33).
- SFX/music: WAV 48 kHz 16-bit preferred; MP3 ho to 320 kbps, ≥ 44.1 kHz.

## File Size / GitHub

- GitHub hard limit: **100 MB per file** (bina LFS ke push reject ho jata hai).
- 50 MB+ par GitHub warning deta hai — isi liye media yahan Git LFS se jata hai.
- Behtareen practice: har asset **< 500 MB**. Us se bari raw/ProRes files
  Google Drive par rakho, yahan sirf final HQ export push karo.

Checker chalao:

```bash
python media-assets/tools/check_quality.py
```
