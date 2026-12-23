# MapChorus — Channel Setup Sheet (Two-Token Flow)

> One-channel configuration. **Two OAuth refresh tokens: one for YouTube
> uploads (the channel account) and one dedicated token for Drive (the folder
> account).** Naming convention: every channel-owned secret is prefixed with
> the channel name in upper case (`MAPCHORUS_*`), so secrets are selected by
> channel name in the GitHub Secrets tab. All channel fields in
> `CHANNELS_JSON` reference secrets with `env:` indirection — no token is
> ever pasted into JSON.

## 1. Accounts and tokens

| Role | Account | What it owns | Secret |
|---|---|---|---|
| Gmail A (channel) | the gmail that owns the YouTube channel **MapChorus** | YouTube channel | `MAPCHORUS_YT_REFRESH_TOKEN` |
| Gmail B (storage) | the gmail that owns the Drive folder **MapChorus Videos** | the raw-videos folder the pipeline reads/writes | `MAPCHORUS_DRIVE_REFRESH_TOKEN` |

**Each token carries its own scope:**

- `MAPCHORUS_YT_REFRESH_TOKEN` — minted with `youtube.upload` scope
- `MAPCHORUS_DRIVE_REFRESH_TOKEN` — minted with `drive` scope

The pipeline's Drive client prefers the dedicated Drive token
(`google_drive_refresh_token`) over the YouTube token; the YouTube uploader
only ever sees the YouTube token. One shared OAuth client pair is fine when
both tokens were minted from the same GCP OAuth client (the usual case); the
Drive token's own client pair is only needed when it came from a different
GCP project.

Requirements:

1. The Drive token's gmail must be able to see the folder (it owns it, so by
   definition it can — no sharing needed).
2. The YouTube token's gmail must own the channel.
3. No service account is needed; if `GOOGLE_SERVICE_ACCOUNT_JSON` is absent,
   Drive auth falls through to the dedicated Drive token automatically.

## 2. Naming — what to save where

### Folder (Drive)

```
Folder name:  MapChorus Videos
```

Folder ID — copy from the folder URL
`https://drive.google.com/drive/folders/<THIS_PART>`:

```env
MAPCHORUS_FOLDER_ID=PASTE_FOLDER_ID_HERE
```

### Secrets (GitHub → Settings → Secrets and variables → Actions →
### Repository secrets → New repository secret)

```env
MAPCHORUS_FOLDER_ID=PASTE_FOLDER_ID_HERE
MAPCHORUS_YT_CLIENT_ID=PASTE_OAUTH_CLIENT_ID.apps.googleusercontent.com
MAPCHORUS_YT_CLIENT_SECRET=PASTE_OAUTH_CLIENT_SECRET
MAPCHORUS_YT_REFRESH_TOKEN=PASTE_REFRESH_TOKEN_YOUTUBE_SCOPE
MAPCHORUS_DRIVE_REFRESH_TOKEN=PASTE_REFRESH_TOKEN_DRIVE_SCOPE
```

Global (shared by every channel, save once):

```env
GEMINI_API_KEY=...            # or GEMINI_API_KEYS for the 6-key rotation
CHANNELS_JSON=                # the JSON in section 3
```

| Secret name | Meaning | Which account mints it |
|---|---|---|
| `MAPCHORUS_YT_REFRESH_TOKEN` | YouTube uploads (`youtube.upload` scope) | **Gmail A** (channel owner) |
| `MAPCHORUS_DRIVE_REFRESH_TOKEN` | Drive access (`drive` scope) | **Gmail B** (folder owner) |
| `MAPCHORUS_YT_CLIENT_ID` | OAuth client id (shared pair) | GCP project |
| `MAPCHORUS_YT_CLIENT_SECRET` | OAuth client secret (shared pair) | same GCP project |
| `MAPCHORUS_FOLDER_ID` | `MapChorus Videos` folder ID | — (ID only, no minting) |

Optional — only when the Drive token was minted from a **different** OAuth
client than the YouTube token:

```env
MAPCHORUS_DRIVE_CLIENT_ID=PASTE_DRIVE_OAUTH_CLIENT_ID
MAPCHORUS_DRIVE_CLIENT_SECRET=PASTE_DRIVE_OAUTH_CLIENT_SECRET
```

## 3. CHANNELS_JSON

Save as the repository secret named exactly `CHANNELS_JSON`:

```json
{
  "channels": [
    {
      "id": "mapchorus",
      "name": "MapChorus",
      "drive_folder_id": "env:MAPCHORUS_FOLDER_ID",
      "youtube_client_id": "env:MAPCHORUS_YT_CLIENT_ID",
      "youtube_client_secret": "env:MAPCHORUS_YT_CLIENT_SECRET",
      "youtube_refresh_token": "env:MAPCHORUS_YT_REFRESH_TOKEN",
      "drive_refresh_token": "env:MAPCHORUS_DRIVE_REFRESH_TOKEN",
      "youtube_channel_id": "PASTE_UC_CHANNEL_ID",
      "channel_niche": "maps, geography, countries, borders",
      "channel_language": "en",
      "privacy_status": "private",
      "schedule_timezone": "Asia/Karachi",
      "schedule_slots_hours": "02",
      "max_uploads_per_run": 1,
      "max_uploads_per_day": 2,
      "min_hours_between_uploads": 12,
      "min_quality_score": 85
    }
  ]
}
```

`youtube_channel_id` is a safety pin: the pipeline refuses to upload if the
token belongs to a different channel.

## 4. Schedule

The workflow runs once per night at **02:00 PKT** (`0 21 * * *` UTC). This
run both uploads and commits the state ledgers ("save"). Manual runs stay
available via **Run workflow** (workflow_dispatch) and repository_dispatch.

### Publish slots (PKT)

Every upload is **private first** and publishes later via a booked slot.
Defaults: **2:00 PM Pakistan time (`Asia/Karachi`)**, one video per day.
Override any time with repo variables (no secrets involved):

```bash
gh variable set SCHEDULE_TIMEZONE --body "Asia/Karachi"
gh variable set SCHEDULE_SLOTS_HOURS --body "14,20"
```

- `SCHEDULE_TIMEZONE` — IANA timezone for the slots (default `Asia/Karachi`).
- `SCHEDULE_SLOTS_HOURS` — comma-separated publish hours, 24h local time
  (default `14` = 2:00 PM PKT). Multiple hours publish multiple videos per
  day, e.g. `14,20` = 2:00 PM and 8:00 PM PKT.

### Long videos, first-frame thumbnails & description packs

The MapChorus channel can now receive **long-form videos** from a **new Drive
folder** (content change): paste the new folder id into `MAPCHORUS_FOLDER_ID`
— nothing else changes.

- Every video **longer than 60 seconds** gets a custom thumbnail cut from
  its **first frame** (the designed thumbnail lives there). Daily Shorts
  (60s or less) are untouched. Threshold: `LONG_VIDEO_MIN_SEC` (default 60).
- Ship a **description pack** next to each video (same filename, `.txt`):
  `Title:` first line (optional), `Tags:` line (optional), everything else
  becomes the description. Without a pack, Gemini generates SEO as before.
  Full format: `docs/channels/UNSEALEDWORLD_SETUP.md` section 4.
- Second channel "Unsealed World" runs beside MapChorus through the
  `CHANNELS_JSON` secret: see `docs/channels/UNSEALEDWORLD_SETUP.md`.

### Views report

After every live run the pipeline appends a **public views/likes report**
(no OAuth scopes needed) to the run page and writes `state/views_report.json`
(ledger-committed). On demand: dispatch with `mode=views-report`, or run
`python main.py --views-report` anywhere.

## 5. Test

Run the preflight doctor from the Actions tab (mode = `doctor`) or:

```
gh workflow run youtube_pipeline.yml --ref main -f mode=doctor
```

It prints a secret inventory (SET / MISSING), then live-probes Drive,
Gemini and the YouTube token — zero uploads. **PASS on "Drive access"
with this token is the proof the single-token flow works.**

## 6. Links

| What | URL |
|---|---|
| Secrets tab | https://github.com/xefacts/YouTube-auto-upload-/settings/secrets/actions |
| Variables tab | https://github.com/xefacts/YouTube-auto-upload-/settings/variables/actions |
| Actions (run the pipeline) | https://github.com/xefacts/YouTube-auto-upload-/actions/workflows/youtube_pipeline.yml |

## 7. Checklist

- [ ] `MapChorus Videos` folder exists and is shared with Gmail A (Editor)
      — or lives under Gmail A
- [ ] `MAPCHORUS_FOLDER_ID` saved
- [ ] `MAPCHORUS_YT_CLIENT_ID` / `MAPCHORUS_YT_CLIENT_SECRET` saved
- [ ] `MAPCHORUS_YT_REFRESH_TOKEN` saved — minted by **Gmail A** with
      `youtube.upload` scope, consent screen in Production
- [ ] `MAPCHORUS_DRIVE_REFRESH_TOKEN` saved — minted by **Gmail B** with
      `drive` scope
- [ ] `CHANNELS_JSON` saved (section 3)
- [ ] `GEMINI_API_KEY` (or `GEMINI_API_KEYS`) saved
- [ ] Doctor run shows `Drive access .... PASS` (section 5)
- [ ] Workflow runs at 02:00 PKT green
