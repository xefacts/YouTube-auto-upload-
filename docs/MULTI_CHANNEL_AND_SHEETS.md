# 🌐 Multi-Channel + Google Sheets SEO — Complete Guide

Do naye systems, dono **sirf mobile se** configure hote hain. Koi code edit nahi.

---

# Part 1 — 📊 Google Sheets SEO Override

## Kaam kaise karta hai

```
Video Download → Technical Gate → Gemini AI analysis
                                      ↓
                          Google Sheet me row dhoondo
                             ↓                    ↓
                        Row mili            Row nahi mili
                             ↓                    ↓
                   Sheet ka title/tags      Gemini ka SEO
                   use karo (verbatim)      use karo
```

**Sheet pehle, Gemini fallback** — jaisa aapne chuna. Agar Sheet khaali ho ya row match na ho, pipeline rukti nahi; Gemini se SEO ban kar upload ho jati hai.

## Sheet banayein (2 minute)

1. Kholein **https://sheets.google.com** aur naya spreadsheet banayein
2. Naam dein: `SEO_Metadata`
3. **Tab ka naam** `SEO` rakhein (ya jaisa chahein — baad me variable me bata denge)
4. **Pehli row (header)** bilkul yeh likhein:

| A | B | C | D | E | F |
|---|---|---|---|---|---|
| `filename` | `title` | `description` | `tags` | `category_id` | `language` |

5. Ab har video ke liye ek row:

| filename | title | description | tags |
|---|---|---|---|
| `composed_4k (35).mp4` | Why Being 'Very Good' Makes You Go Broke | Incremental quality is invisible... | purple cow, seth godin, brand differentiation |
| `composed_4k (42).mp4` | The 5/25 Rule That Saves Portfolios | Most investors rebalance wrong... | rebalancing, portfolio strategy |

> 💡 **Column order ahem nahi** — header row se naam padhe jate hain. `title` ko `seo_title`, `description` ko `desc`, `tags` ko `keywords` bhi likh sakte hain.
>
> 💡 **Tags** comma ya semicolon se alag karein: `a, b, c` ya `a;b;c`
>
> 💡 **Sirf title dena kafi hai** — baqi fields Gemini se aa jayengi.

## Sheet ID nikalna

URL dekhein:
```
https://docs.google.com/spreadsheets/d/1AbCdEfGhIjKlMnOpQrStUvWxYz123456789/edit
                                     └──────────── yeh hai SHEET_ID ────────────┘
```

## Sheet ko share karein

| Kisko | Kyun |
|---|---|
| **Service Account** ka `client_email` | Drive ke liye (agar Service Account use kar rahe hain) |
| **Ya** apna Google account | OAuth use kar rahe hain to kuch nahi karna — owner aap hi hain |

Service Account: Sheet par **Share** → `client_email` paste → **Viewer** → Send

## GitHub me set karein

```
Settings → Secrets and variables → Actions
```

**Variables tab** (zaroori nahi secret ho):
| Name | Value |
|---|---|
| `SEO_SHEET_ID` | Sheet ID (upar wala) |
| `SEO_SHEET_TAB` | `SEO` (ya aapka tab naam) |

Bas. Agli run me har video pehle Sheet me dhoondi jayegi.

## Multi-channel ke sath

Har channel ka **apna** Sheet ho sakta hai — `CHANNELS_JSON` me `seo_sheet_id` daal dein:

```json
{
  "id": "finance",
  "seo_sheet_id": "1AbCdEf...",
  "seo_sheet_tab": "Finance SEO"
}
```

---

# Part 2 — 🌐 Multi-Channel System

## Kaise kaam karta hai

```
                    ┌─────────────────────────────┐
                    │      CHANNELS_JSON          │
                    │  (ek secret, sab channels)  │
                    └──────────────┬──────────────┘
                                   │
        ┌──────────────────────────┼──────────────────────────┐
        ▼                          ▼                          ▼
  ┌───────────┐             ┌───────────┐              ┌───────────┐
  │ FINANCE   │             │  GAMING   │              │  HEALTH   │
  │ Drive A   │             │ Drive B   │              │ Drive C   │
  │ Token A   │             │ Token B   │              │ Token C   │
  │ Ledger A  │             │ Ledger B  │              │ Ledger C  │
  │ Niche A   │             │ Niche B   │              │ Niche C   │
  └───────────┘             └───────────┘              └───────────┘
```

Har channel ka **apna**:
- ✅ Drive folder (videos kahan se aayen)
- ✅ YouTube OAuth token (kis channel par upload ho)
- ✅ Ledger file (`published_history_<id>.json`)
- ✅ Gemini niche (AI ka focus)
- ✅ Schedule timezone + slots
- ✅ Quality threshold, pacing rules
- ✅ Optional Sheets SEO

**Ek channel fail ho to baqi chalte rehte hain.**

---

## Step 1 — Har channel ka OAuth token banayein

⚠️ **Ahem:** Har YouTube channel ka **alag** refresh token chahiye. Ek token sirf ek channel par kaam karta hai.

Har channel ke liye:

1. Apne us channel wale Google account se **https://developers.google.com/oauthplayground** kholein
2. ⚙️ gear → ✅ **"Use your own OAuth credentials"** → Client ID + Secret
3. Step 1 me dono scopes:
   ```
   https://www.googleapis.com/auth/youtube.upload
   https://www.googleapis.com/auth/drive
   ```
4. **Authorize APIs** → **us channel** ka Google account chunein → Allow
5. **Exchange authorization code for tokens** → `1//...` copy karein

---

## Step 2 — Har token ko alag secret me daalein

```
Settings → Secrets and variables → Actions → Secrets
```

| Secret Name | Value |
|---|---|
| `YOUTUBE_REFRESH_TOKEN_FINANCE` | Finance channel ka `1//...` |
| `YOUTUBE_REFRESH_TOKEN_GAMING` | Gaming channel ka `1//...` |
| `YOUTUBE_REFRESH_TOKEN_HEALTH` | Health channel ka `1//...` |
| `YOUTUBE_CLIENT_ID` | **Same** client ID (sab me ek hi chalega) |
| `YOUTUBE_CLIENT_SECRET` | **Same** client secret |

> 💡 Client ID/Secret **same** reh sakte hain — bas refresh token alag hone chahiye (kyunki token us account se bandha hota hai jis se authorize kiya).

---

## Step 3 — `CHANNELS_JSON` banayein

Yeh **ek hi secret** me poora channel map hai.

```
Settings → Secrets → New repository secret
Name:  CHANNELS_JSON
Value: (neeche wala JSON)
```

### 3 channels ki misaal

```json
{
  "channels": [
    {
      "id": "finance",
      "name": "Money Matters",
      "drive_folder_id": "PASTE_FINANCE_FOLDER_ID",
      "drive_processed_folder_id": "PASTE_FINANCE_PROCESSED_ID",
      "youtube_client_id": "env:YOUTUBE_CLIENT_ID",
      "youtube_client_secret": "env:YOUTUBE_CLIENT_SECRET",
      "youtube_refresh_token": "env:YOUTUBE_REFRESH_TOKEN_FINANCE",
      "channel_niche": "personal finance and investing",
      "channel_language": "en",
      "privacy_status": "private",
      "schedule_timezone": "Asia/Karachi",
      "schedule_slots_hours": "09,15,21",
      "max_uploads_per_run": 1,
      "max_uploads_per_day": 2,
      "min_hours_between_uploads": 8,
      "min_quality_score": 85,
      "seo_sheet_id": "PASTE_FINANCE_SHEET_ID"
    },
    {
      "id": "gaming",
      "name": "Gaming Lab",
      "drive_folder_id": "PASTE_GAMING_FOLDER_ID",
      "youtube_client_id": "env:YOUTUBE_CLIENT_ID",
      "youtube_client_secret": "env:YOUTUBE_CLIENT_SECRET",
      "youtube_refresh_token": "env:YOUTUBE_REFRESH_TOKEN_GAMING",
      "channel_niche": "gaming and esports",
      "privacy_status": "private",
      "schedule_timezone": "Asia/Karachi",
      "schedule_slots_hours": "18,22",
      "min_quality_score": 80
    },
    {
      "id": "health",
      "name": "Healthy Living",
      "drive_folder_id": "PASTE_HEALTH_FOLDER_ID",
      "youtube_client_id": "env:YOUTUBE_CLIENT_ID",
      "youtube_client_secret": "env:YOUTUBE_CLIENT_SECRET",
      "youtube_refresh_token": "env:YOUTUBE_REFRESH_TOKEN_HEALTH",
      "channel_niche": "health and fitness",
      "schedule_timezone": "Asia/Karachi",
      "schedule_slots_hours": "07,19",
      "min_quality_score": 85
    }
  ]
}
```

> 🔐 **`env:` indirection kyun?** Isliye ke tokens JSON blob me na likhein — sirf naam likhein, asli value GitHub Secret se aayegi. Isse `CHANNELS_JSON` ko **variable** banana safe ho jata hai (secret nahi).

---

## Step 4 — Test karein

### 4.1 Channels list dekhein
```
Actions → YouTube Auto-Upload Pipeline → Run workflow → mode: doctor
```

`Execute pipeline` step me aisa dikhega:
```
[CHANNELS] 3 channel(s) configured:
  - finance  (Money Matters)  drive=1AbC...
  - gaming   (Gaming Lab)     drive=1XyZ...
  - health   (Healthy Living) drive=1PqR...
```

### 4.1b Multi-channel roll-up (naya)

Run ke aakhir me ek table aata hai — phone par foran samajh aata hai:

```
## Multi-Channel Run Summary

**3 channel(s)** · 1 uploaded · 4 queued · 1 failed

| Channel | Status | Discovered | Uploaded | Queued | Rejected | Failed |
| --- | --- | --- | --- | --- | --- | --- |
| `finance` (Money Matters) | 🎬 `UPLOADED` | 4 | 1 | 2 | 0 | 0 |
| `gaming` (Gaming Lab) | ✅ `OK` | 2 | 0 | 2 | 0 | 0 |
| `health` (Healthy Living) | 💥 `CRASHED` | 0 | 0 | 0 | 0 | 1 |
```

**Status ka matlab:**

| Symbol | Status | Matlab |
|---|---|---|
| 🎬 | `UPLOADED` | Is run me is channel par video gayi |
| ✅ | `OK` | Sab theek, is run me kuch upload nahi hua |
| ⚠️ | `FAILED` | Upload try hua lekin fail |
| 💥 | `CRASHED` | Channel shuru hi nahi ho paya (credential/config issue) |

### 4.2 Dry run (kuch upload nahi)
```
mode: dry_run
```

Output:
```
####################################################################
# CHANNEL: finance (Money Matters)
####################################################################
[discover] Found 4 video file(s) in Drive folder.
...
####################################################################
# CHANNEL: gaming (Gaming Lab)
####################################################################
...
[CHANNELS] Finished 3 channel(s); 0 reported failures.
```

### 4.3 Live upload
```
mode: live
```

Har channel par uske apne pacing rules ke mutabiq upload hoga.

---

## Sirf ek channel test karna

Local testing ke liye:
```bash
python main.py --channel finance --dry-run
python main.py --channel gaming --live
python main.py --list-channels
```

---

## Channel settings ki poori list

| Field | Type | Misaal | Matlab |
|---|---|---|---|
| `id` | string | `"finance"` | Unique ID (slug). Ledger ka naam isi se banta hai |
| `name` | string | `"Money Matters"` | Insaani naam (logs me) |
| `drive_folder_id` | **required** | `"1AbC..."` | Videos ka inbox folder |
| `drive_processed_folder_id` | optional | `"1XyZ..."` | Upload ke baad yahan move |
| `drive_rejected_folder_id` | optional | `"1PqR..."` | Reject hone par yahan move |
| `youtube_client_id` | optional | `"env:YOUTUBE_CLIENT_ID"` | OAuth client |
| `youtube_client_secret` | optional | `"env:YOUTUBE_CLIENT_SECRET"` | OAuth secret |
| `youtube_refresh_token` | optional | `"env:YOUTUBE_REFRESH_TOKEN_FINANCE"` | Us channel ka token |
| `youtube_oauth_json` | optional | `"env:OAUTH_JSON_FINANCE"` | Poore OAuth JSON agar alag client hai |
| `channel_niche` | optional | `"gaming"` | Gemini ka focus |
| `channel_language` | optional | `"ur"` | SEO language |
| `privacy_status` | optional | `"private"` | private / unlisted / public |
| `schedule_timezone` | optional | `"Asia/Karachi"` | Publish slot timezone |
| `schedule_slots_hours` | optional | `"09,15,21"` | Publish hours (comma separated) |
| `max_uploads_per_run` | optional | `1` | Per run limit |
| `max_uploads_per_day` | optional | `2` | Per day limit |
| `min_hours_between_uploads` | optional | `8` | Cooldown |
| `min_quality_score` | optional | `85` | AI quality bar (0-100) |
| `seo_sheet_id` | optional | `"1Sheet..."` | Per-channel SEO sheet |
| `seo_sheet_tab` | optional | `"SEO"` | Sheet tab name |
| `youtube_channel_id` | **recommended** | `"UCxxxx..."` | Safety pin: token isi channel ka hona chahiye |

---

## 🛡️ Safety: `youtube_channel_id` (bohot zaroori)

**Masla:** Agar galti se `gaming` ka token `finance` channel me lag jaye, to videos **galat channel** par chali jayengi. Undo nahi hota.

**Hal:** Har channel me `youtube_channel_id` daal dein:

```json
{
  "id": "finance",
  "youtube_refresh_token": "env:YOUTUBE_REFRESH_TOKEN_FINANCE",
  "youtube_channel_id": "UC_x8QePqx4QLs4EYcOWpPTqcg"
}
```

Ab har run se **pehle** pipeline `channels.list?mine=true` call karti hai (sirf **1 quota unit**) aur verify karti hai ke token kis channel ka hai.

| Natija | Kya hota hai |
|---|---|
| ✅ Match | `[identity] token -> Money Matters (@moneymatters) [UC_x8Qe...]` |
| ❌ Mismatch (live) | **Upload ruk jata hai** — `WRONG CHANNEL: ... Upload aborted before anything was published` |
| ❌ Mismatch (dry-run) | Warning milti hai, kuch upload nahi hota |
| ⚪ Field nahi diya | Kuch block nahi hota (purana behaviour), doctor me `WARN` |

> 💡 **Channel ID kahan milega?**
> YouTube Studio → **Settings** → **Channel** → **Advanced settings** → **Channel ID** (`UC...` se shuru)
> Ya `https://www.youtube.com/@apka-handle` kholein → page source me `channelId` **UC...**

> 💡 Ye field **optional** hai lekin 4+ channels ke sath **bohot recommended**. Ek galti se bachne ke liye 1 quota unit sasti qeemat hai.

---

## Publish time kaise set hota hai

Aapki video ka ledger entry dekhein:
```json
"scheduled_publish_at": "2026-12-05T19:00:00Z",
"scheduled_slot_key": "2026-12-05 14"
```

**Kaise banta hai:**
1. `schedule_slots_hours` + `schedule_timezone` se next free slots niklate hain
2. Ledger ke `scheduled_slot_key` se takraav (collision) check hota hai
3. Video **private** upload hoti hai with `publishAt` set
4. YouTube **khud** us waqt publish kar deta hai

**Pakistan ke liye misaal:**
```json
"schedule_timezone": "Asia/Karachi",
"schedule_slots_hours": "09,15,21"
```
→ Roz 3 dafa: **9 AM, 3 PM, 9 PM PKT**

---

## Troubleshooting

| Problem | Wajah | Fix |
|---|---|---|
| `[CHANNELS] No CHANNELS_JSON configured` | Secret nahi bana | Step 3 |
| `CHANNELS_JSON is not valid JSON` | JSON me typo | https://jsonlint.com par check karein |
| `Channel 'x' has no drive_folder_id` | Required field missing | `drive_folder_id` add karein |
| `Duplicate channel id` | Do channels ka same `id` | IDs unique karein |
| Ek channel fail, baqi chal rahe | ✅ Yeh by design hai | Fail wale ka error dekhein |
| `invalid_grant` sirf ek channel par | Us token ki mushkil | `YOUTUBE_REFRESH_TOKEN_<ID>` dobara banayein |
| Sheet ka title use nahi hua | Filename match nahi | Sheet me **exact** filename likhein (extension ke sath) |
| `WRONG CHANNEL: ... Upload aborted` | Token doosre channel ka hai | Us channel ke `youtube_refresh_token` ko check karein, ya `youtube_channel_id` theek karein |
| Videos dobara upload ho rahi hain | Per-channel ledger commit nahi hua (fixed in latest) | Latest version pull karein; ledger ab `state/published_history_<id>.json` me jata hai |

---

## Security notes

- ❌ `CHANNELS_JSON` me **asli tokens mat likhein** — `env:NAME` indirection use karein
- ✅ `CHANNELS_JSON` ko **Variable** banana safe hai jab `env:` use karein
- ✅ Har channel ka ledger alag hai → ek channel ka dedupe doosre ko affect nahi karta
- ✅ `youtube_oauth_json` kabhi channels ke darmiyan share nahi hota (deliberate)
