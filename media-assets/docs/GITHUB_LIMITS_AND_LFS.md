# GitHub Limits aur Git LFS — bari HQ files kaise push karein

## GitHub ki asal limits (2026)

| Cheez | Limit |
| --- | --- |
| Ek file, normal git push | **100 MB hard block**, 50 MB par warning |
| Ek file, Git LFS ke saath | **5 GB tak** |
| Browser se upload | 25 MB |
| Repo size (recommended) | < 5 GB ideal, 10 GB ke baad GitHub support tang karta hai |
| Git LFS free quota | 10 GB storage + 10 GB/month bandwidth (GitHub Free) — plan ke hisaab se badhta hai |

Matlab: 4K images aur chhoti green screens aaram se jayengi, lekin lambi
ProRes/RAW files ke liye ya to LFS quota chahiye ya Google Drive (jo is repo
mein pehle se use ho raha hai). Rule of thumb:

- **Final HQ exports (images, green screens ≤ 500 MB, overlays, SFX)** → yahan GitHub + LFS
- **Raw footage / bohat bari ProRes masters** → Google Drive, yahan sirf final version

## Setup (ek dafa, har machine par)

```bash
# 1) Git LFS install karein: https://git-lfs.com  (ya)
#    Windows: Git ke saath aata hai | macOS: brew install git-lfs | Linux: sudo apt install git-lfs
git lfs install

# 2) Repo clone/pull — LFS files khud download ho jayengi
git pull
```

Is library ki `media-assets/.gitattributes` pehle se tamam media extensions
(`.png .jpg .mp4 .mov .wav .ttf …`) ko LFS par set karti hai — aap ko
`git lfs track` dobara chalane ki zaroorat nahi. Naya extension add karna ho
to wahi file edit karein.

## Roz ka workflow

```bash
# asset add (quality gate ke saath)
python media-assets/tools/add_asset.py path/to/asset.mp4 --category green-screen

git add media-assets
git status        # LFS files "Git LFS" objects ke tor par dikhengi
git commit -m "assets: add subscribe green screen 4k"
git push
```

## Yaqeen kaise ho ke file LFS par gayi?

```bash
git lfs ls-files          # LFS se tracked files ki list
git check-attr filter -- media-assets/assets/green-screen/xyz.mp4   # filter => lfs
```

Agar koi bari file ghalati se bina LFS ke commit ho gayi ho to push 100 MB
par reject hoga — file ko `git lfs migrate import --include="*.mp4"` se
convert karein ya commit undo karke dobara add karein.

## Agar LFS na use karna chahein?

Chhoti library (< 50 MB/file, total < 1 GB) ke liye `.gitattributes` hata kar
normal git bhi chal sakta hai — lekin 4K PNGs aur green screens jaldi repo
ko phula dengi aur clones slow ho jayenge. Isi liye default **LFS ON** hai.
