# MapChorus — Channel Setup Sheet

> One-channel configuration for the pipeline. Naming convention: every
> channel-owned secret is prefixed with the channel name in upper case
> (`MAPCHORUS_*`), so secrets are selected by channel name in the GitHub
> Secrets tab. All channel fields in `CHANNELS_JSON` reference secrets with
> `env:` indirection — no token is ever pasted into JSON.

## 1. Accounts

| Role | Account | What it owns |
|---|---|---|
| Gmail A (channel) | the gmail that owns the YouTube channel **MapChorus** | YouTube channel + its OAuth refresh token |
| Gmail B (storage) | the gmail that owns the Drive folder **MapChorus Videos** | the raw-videos folder the pipeline reads/writes |

**Important:** the pipeline uses ONE OAuth triple per channel for YouTube, and
prefers a Service Account for Drive. Two supported options:

- **Option 1 (recommended) — Service Account for Drive.** Share the
  `MapChorus Videos` folder (Gmail B) with the service account's
  `client_email` (role: **Editor**). Gmail B's refresh token is then not
  needed at all.
- **Option 2 — share the folder with Gmail A.** Share `MapChorus Videos`
  with Gmail A (role: **Editor**). The Gmail A token covers Drive + YouTube.

If you still want to keep the folder gmail's token, save it as
`MAPCHORUS_DRIVE_REFRESH_TOKEN` (Gmail B). Note: today's code does not read
it separately — Drive auth is Service Account first, then the per-channel
YouTube OAuth triple. Ask the code agent to wire a separate
`drive_refresh_token` field if you need strict two-account isolation.

## 2. Naming — what to save where

### Folder (Gmail B, Drive)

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
MAPCHORUS_YT_REFRESH_TOKEN=PASTE_REFRESH_TOKEN_FROM_GMAIL_A
```

Optional (only if you keep the folder-gmail token):

```env
MAPCHORUS_DRIVE_REFRESH_TOKEN=PASTE_REFRESH_TOKEN_FROM_GMAIL_B
```

Global (shared by every channel, save once):

```env
GEMINI_API_KEY=...            # or GEMINI_API_KEYS for the 6-key rotation
GOOGLE_SERVICE_ACCOUNT_JSON=  # the full service-account JSON (Option 1)
CHANNELS_JSON=                # the JSON in section 3
```

| Secret name | Meaning | Which gmail mints it |
|---|---|---|
| `MAPCHORUS_YT_REFRESH_TOKEN` | YouTube upload token | **Gmail A** (channel owner) |
| `MAPCHORUS_YT_CLIENT_ID` | OAuth client id | GCP project (any gmail) |
| `MAPCHORUS_YT_CLIENT_SECRET` | OAuth client secret | same GCP project |
| `MAPCHORUS_FOLDER_ID` | `MapChorus Videos` folder ID | — (ID only, no minting) |
| `MAPCHORUS_DRIVE_REFRESH_TOKEN` | folder access token (optional) | **Gmail B** (folder owner) |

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

## 5. Links

| What | URL |
|---|---|
| Secrets tab | https://github.com/xefacts/YouTube-auto-upload-/settings/secrets/actions |
| Variables tab | https://github.com/xefacts/YouTube-auto-upload-/settings/variables/actions |
| Actions (run the pipeline) | https://github.com/xefacts/YouTube-auto-upload-/actions/workflows/youtube_pipeline.yml |

## 6. Checklist

- [ ] `MapChorus Videos` folder created (Gmail B) and shared with the
      service account `client_email` (Editor) — or with Gmail A (Editor)
- [ ] `MAPCHORUS_FOLDER_ID` saved
- [ ] `MAPCHORUS_YT_CLIENT_ID` / `MAPCHORUS_YT_CLIENT_SECRET` saved
- [ ] `MAPCHORUS_YT_REFRESH_TOKEN` saved (minted by **Gmail A**, with
      YouTube + Drive scopes, consent screen in Production)
- [ ] `GOOGLE_SERVICE_ACCOUNT_JSON` saved (Option 1)
- [ ] `CHANNELS_JSON` saved (section 3)
- [ ] `GEMINI_API_KEY` (or `GEMINI_API_KEYS`) saved
- [ ] Workflow run at 02:00 PKT shows green (or "paused until setup"
      notice until the secrets above are filled)
