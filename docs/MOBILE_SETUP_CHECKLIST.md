# Mobile-First Setup & GitHub Secrets Checklist (No PC Required)

Everything in this checklist is designed to be completed from a **phone browser (Chrome/Safari)** and the **GitHub Mobile app**. Zero PC, zero local installs, and zero secrets committed to Git!

---

## Step 0: Confirm Public Repository (Free Unlimited GitHub Actions)

Public repositories receive free GitHub Actions minutes on standard Ubuntu runners.

- **Option A (Use this repo directly):** `xefacts/YouTube-auto-upload-` is already **Public**. Merge this branch's PR into `main`, then continue to Step 1.
- **Option B (Create a brand-new standalone Public repo from your phone):**
  1. Open `https://github.com/new/import` in your phone browser.
  2. Paste this repository URL (`https://github.com/xefacts/YouTube-auto-upload-`), pick a new repository name (e.g., `yt-auto-upload-v2`), select **Public**, and tap **Begin import**.
  3. Enable Actions under the new repo's **Actions** tab.

> **Public Repo Safety Rule:** Never paste API keys, JSON credentials, or private videos into code files or commit messages. Put ALL secrets strictly inside **Settings -> Secrets and variables -> Actions -> Secrets**.

---

## Step 1: Google Drive Folder ID (2 minutes)

1. Open **Google Drive** on your phone.
2. Create a folder for new videos (example: `YouTube_Inbox`).
   - *(Optional)* Create `YouTube_Processed` and `YouTube_Rejected` folders if you want the bot to auto-sort files after processing.
3. Tap the **3 dots** next to `YouTube_Inbox` -> **Copy link**.
4. The link looks like:
   `https://drive.google.com/drive/folders/1AbCdEfGhIjKlMnOpQrStUvWxYz?usp=sharing`
5. The part right after `/folders/` (before `?`) is your **`GOOGLE_DRIVE_FOLDER_ID`**. Save it in your phone's Notes app temporarily.

---

## Step 2: Google Cloud Project + APIs + Service Account (5 minutes)

Open `https://console.cloud.google.com` in your phone browser (tip: turn on **Desktop site** in Chrome/Safari menu if a button is clipped).

1. **Create a project** (example: `yt-auto-pipeline`).
2. **Enable 2 APIs** (**APIs & Services -> Library**):
   - Search **Google Drive API** -> tap **Enable**
   - Search **YouTube Data API v3** -> tap **Enable**
3. **Create a Service Account** (for Google Drive reading/moving):
   - Go to **IAM & Admin -> Service Accounts -> Create Service Account**.
   - Name: `drive-watcher` -> **Create and Continue -> Done**.
   - Tap the new service account email -> **Keys -> Add Key -> Create new key -> JSON**.
   - Your phone downloads a `.json` file. Open it in a text viewer and copy its full contents -> this becomes **`GOOGLE_SERVICE_ACCOUNT_JSON`**.
   - Copy the `client_email` inside it (looks like `drive-watcher@your-project.iam.gserviceaccount.com`).
4. **Share your Drive folder(s) with the Service Account**:
   - In Google Drive, tap **Manage access / Share** on `YouTube_Inbox` (and optional `YouTube_Processed` / `YouTube_Rejected`).
   - Add that `client_email` as **Editor** (or **Viewer** if you don't use folder auto-move).

---

## Step 3: YouTube OAuth Refresh Token — Zero-PC Mobile Method (5 minutes)

> Google does **not** allow Service Accounts to upload YouTube videos. You need a User OAuth Refresh Token minted once on your phone browser.

1. In Google Cloud Console -> **APIs & Services -> OAuth consent screen**:
   - Choose **External** -> fill App name & your email -> Save.
   - Add your YouTube Google account under **Test users** (or tap **Publish App** to Production so refresh tokens don't expire every 7 days!).
2. Go to **APIs & Services -> Credentials -> Create Credentials -> OAuth client ID**:
   - Application type: **Web application**
   - Under **Authorized redirect URIs**, add:
     `https://developers.google.com/oauthplayground`
   - Tap **Create** and copy both:
     - **Client ID** -> **`YOUTUBE_CLIENT_ID`**
     - **Client Secret** -> **`YOUTUBE_CLIENT_SECRET`**
3. Mint the Refresh Token in your phone browser:
   - Open `https://developers.google.com/oauthplayground`
   - **CRITICAL:** Tap the **Gear icon (Settings)** at top-right -> check **"Use your own OAuth credentials"** -> paste your exact **Client ID** and **Client Secret** -> close settings.
   - In **Step 1 (Select & authorize APIs)**, select BOTH scopes (the same
     token drives YouTube uploads AND Drive):
     - `https://www.googleapis.com/auth/youtube.upload`
     - `https://www.googleapis.com/auth/drive`
   - Tap **Authorize APIs** -> sign in with your YouTube channel's Google account -> allow access.
   - In **Step 2 (Exchange authorization code for tokens)**, tap **Exchange authorization code for tokens**.
   - Copy the **Refresh token** (starts with `1//...`) -> **`YOUTUBE_REFRESH_TOKEN`**.

---

## Step 4: Gemini API Key (1 minute)

1. Open `https://aistudio.google.com/apikey` on your phone.
2. Tap **Create API key** -> copy it -> **`GEMINI_API_KEY`**.

---

## Step 5: Add GitHub Secrets & Variables from Your Phone (3 minutes)

Open your repository on GitHub (`https://github.com/<owner>/<repo>/settings/secrets/actions`):

### Required Repository Secrets (**Secrets** tab)

| Secret Name | Value | Required? |
| --- | --- | --- |
| `GEMINI_API_KEY` | Your Gemini API key from AI Studio | Yes |
| `GOOGLE_SERVICE_ACCOUNT_JSON` | Entire JSON file downloaded in Step 2 | Yes |
| `GOOGLE_DRIVE_FOLDER_ID` | Your Drive inbox folder ID from Step 1 | Yes |
| `YOUTUBE_CLIENT_ID` | OAuth Client ID from Step 3 | Yes (for Live uploads) |
| `YOUTUBE_CLIENT_SECRET` | OAuth Client Secret from Step 3 | Yes (for Live uploads) |
| `YOUTUBE_REFRESH_TOKEN` | Refresh token (`1//...`) from Step 3 | Yes (for Live uploads) |

*(Optional alternative: instead of the 3 split YouTube secrets, you may set a single `YOUTUBE_OAUTH_JSON` secret containing `{"client_id":"...","client_secret":"...","refresh_token":"..."}`.)*

### Optional Repository Variables (**Variables** tab)

| Variable Name | Default | Purpose |
| --- | --- | --- |
| `CHANNEL_NICHE` | `personal finance and business` | Sets AI quality & SEO niche focus |
| `GOOGLE_DRIVE_PROCESSED_FOLDER_ID` | *(blank)* | Moves uploaded Drive videos here |
| `GOOGLE_DRIVE_REJECTED_FOLDER_ID` | *(blank)* | Moves rejected Drive videos here |
| `YOUTUBE_PRIVACY_STATUS` | `private` | `private` (scheduled), `unlisted`, or `public` |
| `MAX_UPLOADS_PER_RUN` | `1` | Max videos uploaded per run |
| `MAX_UPLOADS_PER_DAY` | `2` | Daily anti-spam cap |
| `MIN_HOURS_BETWEEN_UPLOADS` | `12` | Cooldown hours between uploads |
| `MIN_QUALITY_SCORE` | `80` | AI quality score bar (0–100) |
| `GEMINI_MODEL` | `auto` | Pin a model (e.g. `gemini-2.5-flash-lite`) if desired |

---

## Step 6: Safe 4-Tap Verification Sequence on GitHub Mobile

Go to **Actions -> YouTube Auto-Upload Pipeline -> Run workflow**:

1. **Test 1 — `mode: simulate`**: Runs 100% offline with synthetic MP4s (proves runner & logic work).
2. **Test 2 — `mode: doctor`**: Verifies Drive folder access, Gemini API, YouTube OAuth refresh, ffmpeg, and ledger with zero uploads.
3. **Test 3 — `mode: dry_run`**: Scans your real Drive folder, inspects quality, generates deep SEO, checks deduplication & sequencing, and prints a mobile-friendly table — **never uploads**.
4. **Test 4 — `mode: live`** (`privacy_status: private` first!): Uploads 1 approved video safely as private/scheduled and commits the updated `state/published_history.json` automatically!

---

## Mobile Troubleshooting Cheat Sheet

- **`invalid_grant` on YouTube OAuth or Drive:** The refresh token is expired or revoked. The usual cause: the Consent Screen is still in **Testing** (refresh tokens die every 7 days). Fix: tap **Publish App** to Production on the OAuth consent screen, then re-mint the token in OAuth Playground (remember to check *"Use your own OAuth credentials"* and select BOTH `youtube.upload` and `drive` scopes) and update `YOUTUBE_REFRESH_TOKEN`.
- **Drive folder 404 / permission error:** Make sure you shared `YouTube_Inbox` with the Service Account's `client_email`.
- **Gemini 429 quota error:** Free-tier limits reset daily; set variable `GEMINI_MODEL` to `gemini-2.5-flash-lite` or reduce upload batch size.
- **Zero-panic state inspection:** Open `state/published_history.json` right in GitHub Mobile to see every published video, queued video (with hold reason), and rejected video (with exact blur/black/audio/duplicate metrics).
