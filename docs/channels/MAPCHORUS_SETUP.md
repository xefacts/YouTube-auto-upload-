# MapChorus — Channel Setup Sheet (Single-Token Flow)

> One-channel configuration. **One Google account, one OAuth refresh token,
> used for BOTH YouTube upload and Drive.** Naming convention: every
> channel-owned secret is prefixed with the channel name in upper case
> (`MAPCHORUS_*`), so secrets are selected by channel name in the GitHub
> Secrets tab. All channel fields in `CHANNELS_JSON` reference secrets with
> `env:` indirection — no token is ever pasted into JSON.

## 1. Accounts and token

| Role | Account | What it owns |
|---|---|---|
| Gmail A (the only account) | the gmail that owns the YouTube channel **MapChorus** | YouTube channel + the `MapChorus Videos` Drive folder + its OAuth refresh token |

**The single token covers both jobs.** The pipeline's Drive client uses the
same per-channel OAuth triple (`youtube_client_id` / `youtube_client_secret` /
`youtube_refresh_token`) when no service account is configured — this is the
supported fallback and needs no code changes.

Two hard requirements for the single token:

1. **Mint it with BOTH scopes** — YouTube scope **and** Drive scope
   (`https://www.googleapis.com/auth/drive` included in the OAuth consent).
   A YouTube-only token will fail the Drive probe with "insufficient
   permissions".
2. **The folder must be visible to that gmail.** Either create
   `MapChorus Videos` under Gmail A, or share the folder with Gmail A
   (role: **Editor**). A folder that lives on some other gmail and is not
   shared cannot be accessed by this token.

No service account is needed. If `GOOGLE_SERVICE_ACCOUNT_JSON` is absent,
Drive auth falls through to the token automatically.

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
MAPCHORUS_YT_REFRESH_TOKEN=PASTE_REFRESH_TOKEN_YOUTUBE_PLUS_DRIVE_SCOPES
```

Global (shared by every channel, save once):

```env
GEMINI_API_KEY=...            # or GEMINI_API_KEYS for the 6-key rotation
CHANNELS_JSON=                # the JSON in section 3
```

| Secret name | Meaning | Which account mints it |
|---|---|---|
| `MAPCHORUS_YT_REFRESH_TOKEN` | **the one token** — YouTube upload + Drive | Gmail A (YouTube + Drive scopes) |
| `MAPCHORUS_YT_CLIENT_ID` | OAuth client id | GCP project |
| `MAPCHORUS_YT_CLIENT_SECRET` | OAuth client secret | same GCP project |
| `MAPCHORUS_FOLDER_ID` | `MapChorus Videos` folder ID | — (ID only, no minting) |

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

## 5. Test

Run the preflight doctor from the Actions tab (mode = `doctor`) or:

```
gh workflow run youtube_pipeline.yml --ref arena/38ba943d-youtube-auto-upload -f mode=doctor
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
      YouTube **and** Drive scopes, consent screen in Production
- [ ] `CHANNELS_JSON` saved (section 3)
- [ ] `GEMINI_API_KEY` (or `GEMINI_API_KEYS`) saved
- [ ] Doctor run shows `Drive access .... PASS` (section 5)
- [ ] Workflow runs at 02:00 PKT green
