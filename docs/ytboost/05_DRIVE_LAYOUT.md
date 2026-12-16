# 05 — DRIVE LAYOUT

**Exactly this. No variations.**

---

# The Tree

```
Drive/
└── YT_Studio/                            ← root, share with service account
    │
    ├── ★_MASTER_INDEX.md                 ← start here
    ├── 00_START_HERE/                    ← system docs
    ├── 01_BUILDER_PROMPTS/               ← paste into Gemini
    ├── 02_UPLOADER/                      ← reference for the code
    ├── 03_TEMPLATES/                     ← copy and fill
    │
    ├── _INBOX/                           ← YOU write here
    │   ├── COMMAND.md
    │   ├── INSTRUCTIONS_FOR_AGENT.md
    │   └── _applied/                     ← processed commands
    │
    ├── _OUTBOX/                          ← system writes here
    │   ├── REPLY.md
    │   └── archive/
    │
    ├── Sound_Effects/                    ← the ONLY approved SFX
    │   ├── impacts/
    │   ├── transitions/
    │   ├── documents/
    │   └── ui/
    │
    ├── Finance_Raw/
    │   ├── _SYSTEM_BRIEF.md              ← YOU fill
    │   ├── _CHANNEL_NOTES.md             ← Uploader writes
    │   ├── _TOMORROW.md                  ← Uploader writes nightly
    │   ├── _BRANDING/                    ← Builder writes once
    │   │   ├── _BRAND.txt
    │   │   ├── profile_800.png
    │   │   └── banner_2560x1440.png
    │   ├── The_10k_Rule.mp4
    │   ├── The_10k_Rule.jpg
    │   ├── The_10k_Rule.seo.md
    │   └── ...
    ├── Finance_Processed/                ← published
    ├── Finance_Rejected/                 ← rejected + FIX_*.md
    │
    ├── Gaming_Raw/
    ├── Gaming_Processed/
    ├── Gaming_Rejected/
    │
    └── ... × 15 channels
```

---

# Per-Channel Folders

Every channel needs **three** folders.

| Folder | Purpose | Who writes |
|---|---|---|
| `<channel>_Raw/` | Inbox — new videos land here | Builder |
| `<channel>_Processed/` | Published videos move here | Uploader |
| `<channel>_Rejected/` | Rejected videos + FIX docs | Uploader |

## Naming

```
finance   →  Finance_Raw/    Finance_Processed/    Finance_Rejected/
gaming    →  Gaming_Raw/     Gaming_Processed/     Gaming_Rejected/
health    →  Health_Raw/     Health_Processed/     Health_Rejected/
```

Capital first letter. Underscore separator. `_Raw` / `_Processed` / `_Rejected`
exactly.

> The channel id in `CHANNELS_JSON` is lowercase (`finance`). The folder name is
> capitalised (`Finance_Raw`). The Uploader matches by the `drive_folder_id`,
> not by name, so the case does not matter — but keeping it consistent helps
> you navigate on a phone.

---

# The Three Files Per Video

```
Finance_Raw/
├── Why_Banks_Hate_Cash_04.mp4       video
├── Why_Banks_Hate_Cash_04.jpg       thumbnail      ← SAME base name
└── Why_Banks_Hate_Cash_04.seo.md    SEO pack       ← SAME base name
```

**Base name = filename without the extension.**

```
Why_Banks_Hate_Cash_04.mp4
                        └─ base name: Why_Banks_Hate_Cash_04
```

Rules:

| Rule | Detail |
|---|---|
| Same base name | `.mp4`, `.jpg`, `.seo.md` — identical stem |
| No spaces | use `_` |
| No special characters | `a-z A-Z 0-9 _ -` only |
| Descriptive | the name should tell you what the video is |
| Unique per channel | never reuse a name, even after a rejection |

> ⚠️ Renaming a video makes the Uploader treat it as a **new** video. Its
> previous FIX document is orphaned. Keep names stable.

---

# Sound_Effects Folder

```
Sound_Effects/
├── impacts/           low thud, deep boom, sub hit
├── transitions/       whoosh, swish, riser, reverse
├── documents/         paper rustle, page turn, stamp
└── ui/                click, tick, pop, notification
```

## Rules

| Rule | Why |
|---|---|
| High quality only | default libraries are the #1 quality killer |
| WAV 48 kHz preferred | MP3 artifacts are audible |
| One-shots only | no loops, no beds, no music |
| Descriptive filenames | `impact_low_02.wav`, not `sound1.wav` |
| Shared by all channels | read-only for the Builder |

> ❌ **No music files in this folder.** No drums, no loops, no ambient beds.
> If a file would be recognised as musical, it does not belong here.

---

# The `_SYSTEM_BRIEF.md` File

One per channel, in that channel's `_Raw` folder.

```
Finance_Raw/_SYSTEM_BRIEF.md
Gaming_Raw/_SYSTEM_BRIEF.md
...
```

Template: `templates/_SYSTEM_BRIEF.md`

**You fill this once.** The Builder reads it before every video. It is the
channel's constitution:

- who the audience is
- the tone and palette
- the format contract
- what the channel never does
- compliance settings

If you change it, the Builder picks up the new version on its next run.

---

# The `_CHANNEL_NOTES.md` File

One per channel, created by the Uploader on the first rejection.

```
Finance_Raw/_CHANNEL_NOTES.md
```

**You do not write this.** The Uploader appends every rejection with the rule
the Builder must follow. The Builder reads it before every script.

You *may* add rules under a `## Standing rules` heading at the top — the
Uploader never rewrites that section.

---

# Sharing

The service account in GitHub Secrets must have **Editor** access to
`YT_Studio/`. That grants access to every child folder.

```
YT_Studio/  →  Share  →  paste service account client_email  →  Editor
```

If a channel folder is created later, either:

1. create it **inside** `YT_Studio/` (inherits the permission), or
2. share it individually

Option 1 is strongly preferred.

---

# Quick Setup Checklist

```
[ ] Create YT_Studio/ in Drive root
[ ] Share YT_Studio/ with the service account (Editor)
[ ] Create _INBOX/ and _OUTBOX/ inside
[ ] Create Sound_Effects/ with the four subfolders
[ ] Upload your high-quality SFX into those subfolders
[ ] For each channel: create <Channel>_Raw, _Processed, _Rejected
[ ] In each <Channel>_Raw: add _SYSTEM_BRIEF.md (from the template)
[ ] Each channel: run the branding task (_BRANDING/ with 2 PNGs)
[ ] Copy each folder's ID into CHANNELS_JSON
```

## Getting a folder ID

Open the folder, look at the URL:

```
https://drive.google.com/drive/folders/1AbCdEfGhIjKlMnOpQrStUvWxYz
                                      └────────── this is the ID ──────┘
```

---

# CHANNELS_JSON Example

```json
{
  "channels": [
    {
      "id": "finance",
      "name": "Money Matters",
      "drive_folder_id": "1AbCdEf...",
      "drive_processed_folder_id": "1XyZaBc...",
      "drive_rejected_folder_id": "1PqRsTu...",
      "youtube_client_id": "env:YOUTUBE_CLIENT_ID_A",
      "youtube_client_secret": "env:YOUTUBE_CLIENT_SECRET_A",
      "youtube_refresh_token": "env:YOUTUBE_REFRESH_TOKEN_FINANCE",
      "youtube_channel_id": "UCxxxx",
      "channel_niche": "personal finance for beginners",
      "channel_language": "en",
      "privacy_status": "private",
      "schedule_timezone": "America/New_York",
      "schedule_slots_hours": "7,12,18",
      "rest_day": "sunday",
      "max_uploads_per_run": 1,
      "max_uploads_per_day": 2,
      "min_hours_between_uploads": 6,
      "min_quality_score": 85
    }
  ]
}
```
