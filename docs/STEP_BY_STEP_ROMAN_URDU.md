# 🚀 Step-by-Step Setup Guide (Roman Urdu) — Sirf Mobile Se

> **Maqsad:** 30–40 minute me poora YouTube auto-upload system chalu ho jaye — **bina PC, bina koi software install** ke.
> **Zaroorat:** Sirf aapka phone (Chrome/Safari) + GitHub Mobile app.

---

## ⚠️ Pehle 3 Golden Rules (Yaad Rakhna)

1. **Koi bhi API key / JSON / password kabhi code file me nahi likhna.** Sirf **Settings → Secrets and variables → Actions** me daalna hai.
2. Is repo (`xefacts/YouTube-auto-upload-`) ko **Public** hi rehna hai — warna GitHub Actions ke free minutes khatam ho jayenge.
3. Jab bhi setup badlein, tesT is order me karein: **`simulate` → `doctor` → `dry_run` → `live`** (kabhi seedha `live` na chalayein).

---

## 📍 Part 0 — Pehle Repo Ko Main Branch Par Layein (2 minute)

Aapka naya code abhi **PR #15** (branch `arena/938b1642-youtube-auto-upload`) par hai, `main` par nahi. Jab tak merge nahi hoga, workflow `main` par update nahi hoga.

**Karna kya hai:**
1. Phone browser me kholein:
   `https://github.com/xefacts/YouTube-auto-upload-/pull/15`
2. Neeche **`Merge pull request`** (green button) → phir **`Confirm merge`** dabayein.
3. **`Delete branch`** na dabayein (Arena branch ko track karta hai).

**Check:** `https://github.com/xefacts/YouTube-auto-upload-/actions` kholein aur
**`CI Tests & Offline Simulation`** workflow par **green tick ✅** aa jaye (1–2 minute).

> 💡 Ya phir mujhe chat me likh dein: **"merge kr do"** — main khud merge kar dunga.

---

## 📍 Part 1 — Google Drive Folder ID Nikalein (3 minute)

Aapke paas pehle se folders hain (`YouTube_Automation` ke andar `Raw_Videos` aur `Processed_Videos`).

**Karna kya hai:**
1. Phone me **Google Drive app** ya `https://drive.google.com` kholein.
2. `YouTube_Automation` → **`Raw_Videos`** folder khol lein.
3. Folder name ke sath **⋮ (3 dots)** → **`Copy link`** dabayein.
4. Link aisa hoga:
   `https://drive.google.com/drive/folders/1ABCDefGhIJKlmnOPqrSTuvWXyz123?usp=sharing`
5. Bas `/folders/` ke baad wala hissa (jahan se `?` shuru ho) = **FOLDER ID**.
   - Usi tarah **`Processed_Videos`** ka bhi ID nikal lein.
6. Dono IDs phone ke **Notes** app me likh lein (baad me paste karna hai).

---

## 📍 Part 2 — Google Cloud Project + 2 APIs Enable (5 minute)

> Sirf **ek dafa** karna hai.

1. Phone browser me kholein: **`https://console.cloud.google.com`**
   - Chrome me menu → **"Desktop site"** on kar lein, buttons tab poori tarah nazar aate hain.
2. Top bar me project dropdown → **`New Project`**:
   - Name: `yt-auto-pipeline` → **`Create`** → 30 second wait → project select kar lein.
3. Ab **2 APIs** enable karein (`APIs & Services` → `Library`):
   - Search: **`Google Drive API`** → **`Enable`**
   - Wapas Library → Search: **`YouTube Data API v3`** → **`Enable`**

✅ Dono ke aage **`Manage`** likha aa jaye = enable ho gaye.

---

## 📍 Part 3 — YouTube Upload Permission (OAuth) — Sabse Ahem Step (10 minute)

> Google **Service Account se YouTube upload allow nahi karta**, isliye user OAuth refresh token chahiye.

### 3.1 — OAuth Consent Screen

1. `APIs & Services` → **`OAuth consent screen`**
2. **`External`** select karein → **`Create`**
3. Bhar dein:
   - App name: `YT Auto Upload`
   - User support email: aapki Gmail
   - Developer contact email: aapki Gmail
4. **`Save and Continue`** × 3 (Scopes aur Test users wale page par **`Add users`** me apni khud ki Gmail add kar lein).
5. **`Publishing status`** dekhein:
   - Agar **`Testing`** likha hai → neeche **`Publish App`** dabayein.
   - **Kyun?** Testing mode me refresh token **har 7 din baad expire** ho jata hai → `invalid_grant` error. Production me aisa nahi hota.

> ⚠️ Agar `Publish App` par Google verification maange, toh "Testing" hi rehne dein — phir **har 7 din baad Step 3.4 dobara** karna hoga (sirf refresh token). Neeche Part 6 me aise hi error ka fix likha hai.

### 3.2 — OAuth Client ID banayein

1. `APIs & Services` → **`Credentials`** → **`+ Create Credentials`** → **`OAuth client ID`**
2. **Application type:** **`Web application`**
3. **Name:** `yt-uploader`
4. **`Authorized redirect URIs`** → **`+ Add URI`** → bilkul yeh paste karein:
   ```
   https://developers.google.com/oauthplayground
   ```
5. **`Create`** dabayein.
6. Ab screen par do cheezein aayengi — dono copy kar ke Notes me rakhein:
   - **`Client ID`** → yeh GitHub me **`YOUTUBE_CLIENT_ID`** banega
   - **`Client secret`** → yeh GitHub me **`YOUTUBE_CLIENT_SECRET`** banega

### 3.3 — Authorized redirect URI check

`Credentials` → apne `yt-uploader` client par tap → ensure karein `https://developers.google.com/oauthplayground` **exactly** waisa hi likha ho (aage `/` ya space na ho).

### 3.4 — Refresh Token banayein (OAuth Playground)

1. Phone browser me kholein: **`https://developers.google.com/oauthplayground`**
2. **Top-right ⚙️ (gear icon)** → ✅ **`Use your own OAuth credentials`** tick karein
   → apna **Client ID** aur **Client secret** paste karein → close kar dein.
   > ❗ Yeh step skip karna hi `invalid_grant` ka sabse bada sabab hai.
3. **Step 1** ke box me (jahan "Input your own scopes" likha hai) yeh **do scopes** paste karein:
   ```
   https://www.googleapis.com/auth/youtube.upload
   https://www.googleapis.com/auth/drive
   ```
   > 💡 Dono scopes isliye, taake **ek hi token** Drive aur YouTube dono ke liye chal jaye (Part 4B dekh lein).
4. **`Authorize APIs`** → apna **YouTube channel wala Google account** select karein.
   - Agar "Google hasn't verified this app" aaye → **`Advanced`** → **`Go to YT Auto Upload (unsafe)`** → **`Allow`**.
5. **Step 2** me **`Exchange authorization code for tokens`** dabayein.
6. **`Refresh token`** (jo `1//...` se shuru hota hai) copy karein → yeh **`YOUTUBE_REFRESH_TOKEN`** hai.

---

## 📍 Part 4 — Google Drive Credentials (2 raste — koi ek chunein)

### 🅰️ Path A — Service Account (Recommended: kabhi expire nahi hota)

> Fayda: key kabhi expire nahi hoti. Nuqsan: folder **share** karna padta hai.

1. `https://console.cloud.google.com` → **`IAM & Admin`** → **`Service Accounts`** → **`+ Create Service Account`**
2. Name: `drive-watcher` → **`Create and Continue`** → **`Done`**
3. List me naya account tap karein → upar **`Keys`** tab → **`Add Key`** → **`Create new key`** → **`JSON`** → **`Create`**
   - Phone me ek `.json` file download hogi.
4. Us file ko kisi text viewer me khol kar **poora content copy** karein (curly brackets `{` se `}` tak) → yeh **`GOOGLE_SERVICE_ACCOUNT_JSON`** hai.
5. Usi JSON ke andar **`"client_email"`** dhundein — aisa dikhega:
   `drive-watcher@yt-auto-pipeline.iam.gserviceaccount.com`
6. Ab **Google Drive app** me:
   - `Raw_Videos` → **⋮** → **`Manage access`** (ya `Share`) → **`Add people`**
   - Woh `client_email` paste karein → permission **`Editor`** → **`Send`**
   - **`Processed_Videos`** ke sath bhi bilkul yehi karein.

### 🅱️ Path B — Wahi OAuth Token Drive Ke Liye Bhi Use Karein (Aasan, lekin 7-din ka chakkar)

Agar aapne Part 3.4 me **dono scopes** (drive + youtube.upload) chune the, toh Service Account ki zaroorat **nahi**. Bot aapke apne Google account se Drive padhega (aap owner ho, isliye koi sharing nahi chahiye).

- Bas Part 5 me `GOOGLE_SERVICE_ACCOUNT_JSON` **khali** chhor dein.
- ⚠️ Testing mode me refresh token 7 din me expire hoga → Part 6 ka fix.

> **Mera mashwara:** Path A + Path B **dono** kar lein. Bot pehle Service Account use karega; agar woh fail ho to OAuth par chala jayega.

---

## 📍 Part 5 — GitHub Secrets Add Karein (5 minute)

**Jagah:** `https://github.com/xefacts/YouTube-auto-upload-/settings/secrets/actions`

> Exact path: GitHub repo → **`Settings`** (⚙️) → sidebar me **`Secrets and variables`** → **`Actions`**

### 5.1 — `Secrets` tab → `New repository secret` (har ek alag banayein)

| # | Name (exactly yeh) | Value |
|---|---|---|
| 1 | `GEMINI_API_KEY` | ✅ **pehle se working hai — chhedna nahi** |
| 2 | `GOOGLE_SERVICE_ACCOUNT_JSON` | Part 4A ka poora JSON (Path B me skip) |
| 3 | `GOOGLE_DRIVE_FOLDER_ID` | Part 1 ka `Raw_Videos` ID |
| 4 | `YOUTUBE_CLIENT_ID` | Part 3.2 ka Client ID |
| 5 | `YOUTUBE_CLIENT_SECRET` | Part 3.2 ka Client Secret |
| 6 | `YOUTUBE_REFRESH_TOKEN` | Part 3.4 ka `1//...` token |

> Purane galat values ko **update** karna hai → secret ke naam par tap → **`Update`** → naya value paste → **`Save`**.
> Naya banane ke liye har dafa **`New repository secret`** dabana hoga.

### 5.2 — `Variables` tab → `New repository variable` (sirf settings, koi secret nahi)

| Name | Value |
|---|---|
| `GOOGLE_DRIVE_PROCESSED_FOLDER_ID` | Part 1 ka `Processed_Videos` ID |
| `CHANNEL_NICHE` | `personal finance and business` (ya aapka niche) |
| `YOUTUBE_PRIVACY_STATUS` | `private` (test ke liye) |
| `MIN_QUALITY_SCORE` | `80` |

---

## 📍 Part 6 — Verify Karein Ke Sab Theek Hai (2 minute)

**Jagah:** `https://github.com/xefacts/YouTube-auto-upload-/actions`

1. Left sidebar me **`YouTube Auto-Upload Pipeline`** par tap.
2. Right side **`Run workflow`** (dropdown) dabayein.
3. **`mode:`** → **`doctor`** select karein → **`Run workflow`**.
4. 1–2 minute wait → run par tap → **`Execute pipeline`** step khol kar dekhein:

```
[OK]   GEMINI_API_KEY is configured.
[OK]   Google Drive: folder 'Raw_Videos' reachable (4 video(s))
[OK]   YouTube OAuth refresh succeeded.
Doctor result: ALL CHECKS PASSED
```

Aur neeche **`Summary`** tab me ek sundar table bhi mil jayega.

---

## 📍 Part 7 — Pehla Safe Test Run (5 minute)

### Test 1 — `mode: simulate`
Zero internet, zero upload. Sirf check karta hai ke runner + logic sahi hai.
→ Green tick aana chahiye.

### Test 2 — `mode: dry_run`
Aapke asli 4 videos Drive se uthaye jayenge (download → quality check → AI SEO → duplicate check) **lekin kuch upload nahi hoga**.
→ **`Summary`** tab me report dekhein: kaunsi video pass hui, kaunsi reject, aur kyun, plus generated title/description.

### Test 3 — `mode: live`  (privacy_status: `private`)
Pehli asli upload. Video **private** rahegi — aap YouTube Studio me dekh kar khud public karein.

---

## 📍 Part 8 — Daily Automation Already On Hai 🎉

Workflow me schedule pehle se set hai:

```yaml
- cron: "0 12,23 * * *"   # 12:00 UTC aur 23:00 UTC = Pakistan time 5:00 PM aur 4:00 AM
```

- Roz **2 dafa** khud chalega.
- Ek run me max **1** video, ek din me max **2** (anti-spam limit).
- Har upload ke baad `state/published_history.json` khud commit ho jata hai.

> 🕒 Pakistan time me: **12:00 UTC = 5:00 PM PKT**, **23:00 UTC = 4:00 AM PKT**.

---

## 🆘 Troubleshooting — Error aur Exact Fix

| Error (Actions me dikhega) | Matlab | Fix (mobile se) |
|---|---|---|
| `invalid_grant: Invalid grant: account not found` | Service Account delete ho gaya / project remove ho gaya | Part 4A dobara karein (naya JSON key) → secret update |
| `invalid_grant: Bad Request` (YouTube) | Refresh token expire (7 din Testing) ya client mismatch | Part 3.4 dobara karein, **wahi** Client ID/Secret use karein |
| `Insufficient Permission` (Drive) | Token me `drive` scope nahi tha | Part 3.4 me **dono scopes** daal kar naya token banayein |
| `GOOGLE_DRIVE_FOLDER_ID is missing` | Folder ID secret set nahi | Part 5.1 #3 |
| `The user's Drive storage quota has been exceeded` | Service Account ki apni storage 0 hoti hai | Path B use karein (user OAuth) ya Service Account ke sath `Shared drive` |
| `403 quotaExceeded` (YouTube) | Din bhar ki YouTube API quota khatam | Agle din 12:00 UTC ka wait; ya `MAX_UPLOADS_PER_DAY=1` |
| `Gemini 429` | Free tier limit | `Variables` → `GEMINI_MODEL` = `gemini-2.5-flash-lite` |
| `Read timed out` | GHA runner ka network blip | Bas dobara run karein (bot khud model fallback karta hai) |

---

## ✅ Final Checklist (Tick Kar Lein)

- [ ] PR #15 `main` me merge ho gaya
- [ ] `Raw_Videos` aur `Processed_Videos` ke Folder IDs Notes me hain
- [ ] Google Drive API + YouTube Data API v3 enable hain
- [ ] OAuth Consent Screen **Production** mode me hai
- [ ] Redirect URI = `https://developers.google.com/oauthplayground`
- [ ] Refresh token **dono** scopes ke sath bana (`drive` + `youtube.upload`)
- [ ] Service Account JSON banaya + dono folders us ke `client_email` par **Editor** share
- [ ] GitHub me 6 secrets + 2 variables set
- [ ] `doctor` = ALL CHECKS PASSED
- [ ] `simulate` → `dry_run` → `live` teeno green
- [ ] YouTube Studio me pehli video private se public ki

---

> 📌 **Yaad rakhein:** `GEMINI_API_KEY` pehle se kaam kar raha hai — us ko bilkul na chhuein.
> Baqi 4 cheezein (Drive folder ID, Service Account, YouTube Client ID/Secret, Refresh token) hi update karni hain.
