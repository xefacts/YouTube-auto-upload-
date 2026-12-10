# 09 — SETUP GUIDE

**From zero to first upload. In order. Do not skip.**

---

# Phase 0 — What You Need

| Thing | Where it comes from |
|---|---|
| A Google Drive `YT_Studio/` root | You create it |
| 1 Google Cloud project **per 2 channels** | console.cloud.google.com |
| YouTube Data API v3 enabled | per project |
| YouTube Analytics API enabled | per project |
| OAuth client (Desktop) | per project |
| Refresh token with `youtube.upload` + `yt-analytics.readonly` | per channel |
| 2-4 Gemini API keys | aistudio.google.com |
| A service account for Drive | per project |
| This GitHub repo | already yours |

---

# Phase 1 — Create The Drive Structure (30 min)

## 1.1 Create the root

1. Open Drive on your phone or desktop.
2. New folder → `YT_Studio`.
3. Open it. That folder ID goes into `CHANNELS_JSON` later.

## 1.2 Create these folders **inside** `YT_Studio`

```
_INBOX/
_OUTBOX/
_OUTBOX/archive/
Sound_Effects/
Sound_Effects/impacts/
Sound_Effects/transitions/
Sound_Effects/documents/
Sound_Effects/ui/
```

## 1.3 For each of your 15 channels, create three folders

```
<Channel>_Raw/          ← Builder delivers here
<Channel>_Processed/    ← published videos move here
<Channel>_Rejected/     ← rejected + FIX docs
```

> ⚠️ Create them **inside** `YT_Studio/`. They inherit sharing automatically.
> Separate top-level folders do not.

## 1.4 Upload your sound effects

Put your high-quality SFX into `Sound_Effects/<family>/`. Nothing musical.

**Minimum:** 20 one-shot WAV files across the four families.

## 1.5 Copy `_SYSTEM_BRIEF.md` into every `_Raw` folder

Open `03_TEMPLATES/_SYSTEM_BRIEF.md`, fill it for that channel, save as
`<Channel>_Raw/_SYSTEM_BRIEF.md`.

## 1.6 Put `COMMAND.md` and `INSTRUCTIONS_FOR_AGENT.md` into `_INBOX/`

Templates are in `04_FIXED_DOCUMENTS.md`. Write them once; update the
standing orders by bumping `Version:`.

---

# Phase 2 — Google Cloud (per project, ~20 min)

> **How many projects?** 10,000 units/day per project. 1 long + 1 short per
> channel per day = 3,300 units. **One project covers 2 channels.**
> For 15 channels: **5 projects**.

## 2.1 Create the project

1. console.cloud.google.com → New Project → `yt-boost-a`
2. Repeat: `yt-boost-b`, `-c`, `-d`, `-e`

## 2.2 Enable the APIs

In **each** project:

1. APIs & Services → Library
2. Search **YouTube Data API v3** → Enable
3. Search **YouTube Analytics API** → Enable

## 2.3 OAuth consent screen

1. APIs & Services → OAuth consent screen
2. User type: **External**
3. App name: `YT Boost`, support email: yours
4. Scopes: `youtube.upload`, `youtube`, `yt-analytics.readonly`
5. Test users: add **every Google account that owns a channel**
6. Publishing status: **Testing** is fine while you set up. Move to
   **In Production** once a week of uploads works — otherwise tokens expire
   every 7 days.

> ⚠️ Testing mode tokens expire in 7 days. This is the #1 setup mistake. Move
> to Production before you scale past one channel.

## 2.4 Create the OAuth client

1. Credentials → Create Credentials → OAuth client ID
2. Application type: **Desktop app**
3. Name: `yt-boost-desktop`
4. Copy the **Client ID** and **Client Secret**

## 2.5 Get a refresh token per channel

For each channel's owner account, open the repo's helper on a computer:

```
https://developers.google.com/oauthplayground
  → ⚙️  Use your own OAuth credentials → paste Client ID + Secret
  → Step 1: select youtube.upload and yt-analytics.readonly → Authorize
  → sign in with the account that owns that channel
  → Step 2: Exchange authorization code for tokens
  → copy the refresh_token
```

One refresh token = one channel. If two channels are under the same Google
account, use **brand accounts** and authorise each separately.

> 🔒 The refresh token goes into **GitHub Secrets only**. Never into a file,
> never into chat, never into chat memory.

## 2.6 Create a Drive service account

1. APIs & Services → Enable **Google Drive API**
2. Credentials → Create Credentials → **Service account**
3. Name: `yt-boost-drive`
4. Keys → Add key → JSON → download
5. Copy the `client_email` — it looks like
   `yt-boost-drive@yt-boost-a.iam.gserviceaccount.com`
6. **Share `YT_Studio/` with that email as Editor**

Repeat for one service account per project, and share the root with each.

---

# Phase 3 — Gemini Keys (5 min)

Get 2-4 keys from aistudio.google.com.

```
GEMINI_API_KEY_1=...
GEMINI_API_KEY_2=...
GEMINI_API_KEY_3=...      (optional)
GEMINI_API_KEY_4=...      (optional)
```

The rotation is **flexible**: it reads however many `GEMINI_API_KEY_<n>` exist
(1-6) and cycles on quota errors. With 2 keys you have 2x the daily quota.

---

# Phase 4 — GitHub Secrets (15 min)

Settings → Secrets and variables → Actions → **New repository secret**.

## Per project (5 projects × 6 secrets)

```
DRIVE_FOLDER_ID_A          the YT_Studio folder ID (same for all)
GOOGLE_SERVICE_ACCOUNT_JSON_A    the full JSON from 2.6
YOUTUBE_CLIENT_ID_A        OAuth client id
YOUTUBE_CLIENT_SECRET_A    OAuth client secret
YOUTUBE_REFRESH_TOKEN_A    first channel on this project
YOUTUBE_CHANNEL_ID_A       UCxxxx for that channel
```

...and `_B`, `_C`, `_D`, `_E`.

## Per additional channel

```
YOUTUBE_REFRESH_TOKEN_FINANCE
YOUTUBE_REFRESH_TOKEN_GAMING
...
```

## Gemini

```
GEMINI_API_KEY_1
GEMINI_API_KEY_2
```

> ⚠️ **Never commit a secret.** The repo is public. The hygiene test in CI
> will fail the build if it finds key-shaped strings.

---

# Phase 5 — Configure Channels (20 min)

`config/channels.json`:

```json
{
  "channels": [
    {
      "id": "finance",
      "name": "Money Matters",
      "drive_folder_id": "<Finance_Raw id>",
      "drive_processed_folder_id": "<Finance_Processed id>",
      "drive_rejected_folder_id": "<Finance_Rejected id>",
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

**Getting a folder ID from a phone:** open the folder → Share → Copy link →
the ID is the last part of the URL.

```
https://drive.google.com/drive/folders/1AbCdEfGhIjKlMnOpQrStUvWxYz
                                      └──────── this is the ID ────────┘
```

---

# Phase 6 — Prove It Works (30 min)

## 6.1 Run the doctor

Actions → **Doctor** → Run workflow.

You want green on:

```
[ ] Python environment
[ ] Secrets present (counts only, no values)
[ ] Drive reachable
[ ] Gemini key rotation
[ ] Channel config valid
[ ] YouTube token refresh per channel
[ ] Quota estimate
```

Anything red, fix before continuing.

## 6.2 One channel only

Set `CHANNELS_JSON` to a single channel. Run a full day.

Verified loop:
```
Builder → 4 long + 4 shorts → Drive
Uploader → inspect → 1 publish → 1 rejection → FIX doc → report
```

## 6.3 The first live upload

Per your standing instruction, the first live upload is:

```
privacy_status = "private"
max_uploads_per_run = 1
```

Stay here until you have said otherwise in `COMMAND.md`.

---

# Phase 7 — Ramp

| Week | Channels | What you are verifying |
|---|---|---|
| 1 | 1 | the whole loop works end to end |
| 2 | 3 | parallel channels don't interfere |
| 3 | 5 | Drive pairing at scale |
| 4 | 10 | quota distribution |
| 5+ | 15 | steady state |

Full checklist in `06_VOLUME_AND_SCHEDULE.md` §8.1.

---

# Phase 8 — Tell The Builder

Once Drive is ready, paste into each of the 15 Gemini chats:

1. `01_BUILDER_SYSTEM_PROMPT.md` (with `<CHANNEL_ID>` replaced)
2. Wait for `BUILDER READY — <CHANNEL_ID>.`
3. `02_BUILDER_DAILY_TASK.md` (with the date and channel id)

## Today (Day 0)

```
Production only. No uploads today.
Production starts 20:00-21:00 PKT.
At 21:00 the day's long/short count task runs.
```

## Tomorrow (Day 1)

```
Uploads begin.
Slot A 17:00 PKT · Slot B 22:00 PKT · Slot C 04:00 PKT
```

---

# Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `invalid_grant` | refresh token expired (Testing mode) | publish the OAuth app to Production, re-authorise |
| `quotaExceeded` | 10,000 units used | spread channels over more projects |
| `403 insufficientPermissions` | missing `youtube.upload` scope | re-authorise with the right scopes |
| Drive 404 | folder deleted or not shared | re-share with the service account |
| Video inspected but never uploaded | HOLD (quota / pacing / rest day) | check the report's HOLD reason |
| Thumbnail not set | `.jpg` missing and frame 0 failed | check the video's first second |
| Builder says `_BLOCKED_` | could not produce all three files | read the block note, fix the cause |
| Repeated rejections for the same defect | the fix was not applied | the FIX doc says so explicitly |

---

# Security Checklist

```
[ ] No key, token, or client secret in any committed file
[ ] .env is in .gitignore
[ ] Channel configs reference secrets as "env:NAME", never literal values
[ ] Logs redact tokens
[ ] The Drive root is shared with a service account, not your personal email
[ ] Repository is public but contains zero credentials
```
