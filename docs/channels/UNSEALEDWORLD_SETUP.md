# Unsealed World — Channel Setup Sheet (Long Videos, Two-Channel Flow)

Second YouTube channel on the same automation. Long-form videos with a
custom thumbnail cut from the first frame. Same two-token pattern as
MapChorus; nothing else in the repo changes.

## 1. Secrets to create (names are fixed — paste exactly)

Create these three secrets in
[the Actions secrets tab](https://github.com/xefacts/YouTube-auto-upload-/settings/secrets/actions):

```text
UNSEALEDWORLD_FOLDER_ID          = Drive folder id of "Unsealed World"
UNSEALEDWORLD_YT_REFRESH_TOKEN   = 1//... refresh token of the Unsealed World channel
UNSEALEDWORLD_DRIVE_REFRESH_TOKEN = 1//... Drive refresh token that can see the folder
```

The OAuth client app is shared with MapChorus — no new client id/secret is
needed (`YOUTUBE_CLIENT_ID` / `YOUTUBE_CLIENT_SECRET` are reused).

### Minting the two refresh tokens (same as MapChorus)

1. Open https://developers.google.com/oauthplayground → ⚙️ → use your own
   OAuth credentials (the same client id/secret as MapChorus).
2. `UNSEALEDWORLD_YT_REFRESH_TOKEN`: authorize with the **Unsealed World
   channel's Google account**, scope `https://www.googleapis.com/auth/youtube.upload`,
   then **Exchange authorization code for tokens** and copy `1//...`.
3. `UNSEALEDWORLD_DRIVE_REFRESH_TOKEN`: authorize with the Google account
   that owns the "Unsealed World" Drive folder, scope
   `https://www.googleapis.com/auth/drive`, exchange, copy `1//...`.
   Shortcut: if the folder lives on the **same Google account as the
   MapChorus folder**, you may skip this token and reference
   `env:MAPCHORUS_DRIVE_REFRESH_TOKEN` instead (see CHANNELS_JSON below).

### The Drive folder

Create a Drive folder named exactly `Unsealed World`, upload the long videos
there, and paste its id (from the folder URL) into `UNSEALEDWORLD_FOLDER_ID`.

## 2. CHANNELS_JSON — one secret runs both channels

Add a new secret named `CHANNELS_JSON` with exactly this content (both
channels are declared here; each points at its own secrets by name):

```json
{
  "channels": [
    {
      "id": "mapchorus",
      "name": "MapChorus",
      "drive_folder_id": "env:MAPCHORUS_FOLDER_ID",
      "youtube_client_id": "env:YOUTUBE_CLIENT_ID",
      "youtube_client_secret": "env:YOUTUBE_CLIENT_SECRET",
      "youtube_refresh_token": "env:MAPCHORUS_YT_REFRESH_TOKEN",
      "drive_client_id": "env:GOOGLE_DRIVE_CLIENT_ID",
      "drive_client_secret": "env:GOOGLE_DRIVE_CLIENT_SECRET",
      "drive_refresh_token": "env:MAPCHORUS_DRIVE_REFRESH_TOKEN",
      "privacy_status": "private",
      "schedule_timezone": "Asia/Karachi",
      "schedule_slots_hours": "14"
    },
    {
      "id": "unsealedworld",
      "name": "Unsealed World",
      "drive_folder_id": "env:UNSEALEDWORLD_FOLDER_ID",
      "youtube_client_id": "env:YOUTUBE_CLIENT_ID",
      "youtube_client_secret": "env:YOUTUBE_CLIENT_SECRET",
      "youtube_refresh_token": "env:UNSEALEDWORLD_YT_REFRESH_TOKEN",
      "drive_client_id": "env:GOOGLE_DRIVE_CLIENT_ID",
      "drive_client_secret": "env:GOOGLE_DRIVE_CLIENT_SECRET",
      "drive_refresh_token": "env:UNSEALEDWORLD_DRIVE_REFRESH_TOKEN",
      "privacy_status": "private",
      "schedule_timezone": "Asia/Karachi",
      "schedule_slots_hours": "14"
    }
  ]
}
```

Notes:

- Every `env:NAME` reference resolves to the secret of that name — tokens
  never live inside the JSON.
- Each channel keeps its own ledger (`state/published_history_mapchorus.json`,
  `state/published_history_unsealed-world.json`), its own Drive folder and
  its own publish slots. One channel failing never stops the other.
- The MapChorus ledger is pre-migrated to `state/published_history_mapchorus.json`
  so already-uploaded videos are never re-uploaded after the switch.
- Same-account shortcut: change `drive_refresh_token` of unsealedworld to
  `"env:MAPCHORUS_DRIVE_REFRESH_TOKEN"` if both folders share one Google account.

## 3. Long videos — first-frame thumbnail rule

Every video **longer than 60 seconds** (long-form) gets a custom thumbnail
cut from its **first frame** — the designed thumbnail lives there. Daily
Shorts (60s or less) are untouched and keep YouTube's auto thumbnail.

- Threshold: `LONG_VIDEO_MIN_SEC` variable (default `60`).
- The thumbnail is set right after upload; if it fails the upload still
  succeeds and a warning is emitted on the run page.
- Long landscape videos pass the technical gate exactly like Shorts do
  (5s–2h, ≥360p short edge, blur/black-frame checks).

## 4. Part-based long videos + quality gate (2026-12 update)

Videos may now arrive as numbered parts — the pipeline stitches them in
order and uploads one long video. Full delivery spec for the generation
agent: **`docs/VIDEO_GENERATION_PROMPT.md`**.

- `<BaseName> part 1.mp4`, `<BaseName> part 2.mp4`, ... — stitched into one
  video once the matching `<BaseName>.txt` pack appears (pack last = delivery
  complete signal). Parts must be numbered `1..N` with no gaps.
- `<BaseName>.jpg` (or .png) — thumbnail image, same base name — is set as
  the custom thumbnail; without it, long videos (>60s) get their first frame.
- **Quality gate OFF** — the workflow sets `QUALITY_GATE_ENABLED: false`, so
  no technical or AI-quality rejections happen: stitch and upload whatever
  arrives. Set the variable to `true` to bring the gate back.

## 5. Description packs (optional, recommended)

Ship each video together with a plain-text description pack sharing its
filename:

```text
My Long Video.mp4          <- video
My Long Video.txt          <- description pack
```

Pack format:

```text
Title: Optional first line — otherwise the video filename is used
Tags: optional, comma, separated

Everything else becomes the YouTube description (hashtags, chapters, links).
```

Supported pack names: `.txt`, `.md`, `.text` and the suffixes
`.description`, `.desc`, `.seo` (e.g. `My Long Video.description.txt`).
When a pack exists it wins over the AI-generated title/description; without
a pack the normal Gemini SEO generation runs unchanged.

## 6. Test

Run the preflight doctor from the Actions tab (mode = `doctor`) or dispatch
`{"mode":"doctor"}`. It prints a secret inventory (SET / MISSING), probes
Drive/Gemini/YouTube per channel and uploads nothing.

Then drop one long video (plus a pack if you want) into the
`Unsealed World` folder and dispatch `mode=live` — the run page shows the
upload, the `[thumbnail] first frame set` line and the views report.

## 7. Links

| What | URL |
|---|---|
| Secrets tab | https://github.com/xefacts/YouTube-auto-upload-/settings/secrets/actions |
| Variables tab | https://github.com/xefacts/YouTube-auto-upload-/settings/variables/actions |
| Actions (run the pipeline) | https://github.com/xefacts/YouTube-auto-upload-/actions/workflows/youtube_pipeline.yml |
