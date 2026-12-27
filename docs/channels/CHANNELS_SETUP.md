# Channel setup: 2 channels × 4 Drive folders

## Channels

| Channel | Channel id | Secret prefix |
|---|---|---|
| Born by Broke (existing MapChorus channel) | `mapchorus` | `BORNBYBROKE_` |
| No Bit Cell Science 1 | `nobitcell1` | `NOBITCELL1_` |

The channel id keeps the existing ledger file (`state/published_history_mapchorus.json`).

## Secrets (repository → Settings → Secrets and variables → Actions)

**Shared by both channels (one Google account for Drive):**

| Secret | Purpose |
|---|---|
| `GEMINI_API_KEY` | AI analysis |
| `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET` | YouTube OAuth app |
| `GOOGLE_DRIVE_CLIENT_ID`, `GOOGLE_DRIVE_CLIENT_SECRET` | Drive OAuth app |
| `MAPCHORUS_DRIVE_REFRESH_TOKEN` | Drive account token (reads all folders) |
| `GOOGLE_DRIVE_PROCESSED_FOLDER_ID` | Optional: where finished files move |

**Born by Broke:**

| Secret | Folder / purpose |
|---|---|
| `BORNBYBROKE_YT_REFRESH_TOKEN` | YouTube token for this channel |
| `BORNBYBROKE_LONG_FOLDER_ID` | Long videos (parts) |
| `BORNBYBROKE_SHORTS_FOLDER_ID` | Shorts (+ their `.txt` SEO pack) |
| `BORNBYBROKE_THUMBNAILS_FOLDER_ID` | Thumbnails for long videos |
| `BORNBYBROKE_SEO_FOLDER_ID` | SEO packs for long videos |

**No Bit Cell Science 1:**

| Secret | Folder / purpose |
|---|---|
| `NOBITCELL1_YT_REFRESH_TOKEN` | YouTube token for this channel |
| `NOBITCELL1_LONG_FOLDER_ID` | Long videos (parts) |
| `NOBITCELL1_SHORTS_FOLDER_ID` | Shorts (+ their `.txt` SEO pack) |
| `NOBITCELL1_THUMBNAILS_FOLDER_ID` | Thumbnails for long videos |
| `NOBITCELL1_SEO_FOLDER_ID` | SEO packs for long videos |

## CHANNELS_JSON (secret)

```json
{
  "channels": [
    {
      "id": "mapchorus",
      "name": "Born by Broke",
      "long_folder_id": "env:BORNBYBROKE_LONG_FOLDER_ID",
      "shorts_folder_id": "env:BORNBYBROKE_SHORTS_FOLDER_ID",
      "thumbnails_folder_id": "env:BORNBYBROKE_THUMBNAILS_FOLDER_ID",
      "seo_folder_id": "env:BORNBYBROKE_SEO_FOLDER_ID",
      "youtube_client_id": "env:YOUTUBE_CLIENT_ID",
      "youtube_client_secret": "env:YOUTUBE_CLIENT_SECRET",
      "youtube_refresh_token": "env:BORNBYBROKE_YT_REFRESH_TOKEN",
      "drive_client_id": "env:GOOGLE_DRIVE_CLIENT_ID",
      "drive_client_secret": "env:GOOGLE_DRIVE_CLIENT_SECRET",
      "drive_refresh_token": "env:MAPCHORUS_DRIVE_REFRESH_TOKEN",
      "privacy_status": "private",
      "schedule_timezone": "Asia/Karachi",
      "schedule_slots_hours": "14"
    },
    {
      "id": "nobitcell1",
      "name": "No Bit Cell Science 1",
      "long_folder_id": "env:NOBITCELL1_LONG_FOLDER_ID",
      "shorts_folder_id": "env:NOBITCELL1_SHORTS_FOLDER_ID",
      "thumbnails_folder_id": "env:NOBITCELL1_THUMBNAILS_FOLDER_ID",
      "seo_folder_id": "env:NOBITCELL1_SEO_FOLDER_ID",
      "youtube_client_id": "env:YOUTUBE_CLIENT_ID",
      "youtube_client_secret": "env:YOUTUBE_CLIENT_SECRET",
      "youtube_refresh_token": "env:NOBITCELL1_YT_REFRESH_TOKEN",
      "drive_client_id": "env:GOOGLE_DRIVE_CLIENT_ID",
      "drive_client_secret": "env:GOOGLE_DRIVE_CLIENT_SECRET",
      "drive_refresh_token": "env:MAPCHORUS_DRIVE_REFRESH_TOKEN",
      "privacy_status": "private",
      "schedule_timezone": "Asia/Karachi",
      "schedule_slots_hours": "14"
    }
  ]
}
```

A channel whose `env:` secret is empty is skipped, so it never uploads to another channel's account.

## Behaviour

- Long folder: parts are stitched in order into one 1920×1080 video, then uploaded.
- Shorts folder: each `.mp4` uploads as is. Its `.txt` must be in the same folder.
- Thumbnails folder: `<name>.jpg` becomes the custom thumbnail of the video with the same name.
- SEO folder: `<name>.txt` is the title, tags and description of the long video with the same name.
- Quality gate is OFF (`QUALITY_GATE_ENABLED=false`).
