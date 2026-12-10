# 🎬 YT BOOST — COMPLETE SYSTEM

**Version 1.0 · 2026-11-29**

Two AI systems. One builds. One decides. Nothing crosses.

---

# 📖 Table of Contents

1. [What This Is](#1-what-this-is)
2. [The Two Systems](#2-the-two-systems)
3. [The 8 Rules Nobody Breaks](#3-the-8-rules-nobody-breaks)
4. [Document Map](#4-document-map)
5. [The Daily Timeline](#5-the-daily-timeline)
6. [The Production Loop](#6-the-production-loop)
7. [The Upload Decision](#7-the-upload-decision)
8. [Upload Volume — What Actually Works](#8-upload-volume--what-actually-works)
9. [The 30-Day Buffer](#9-the-30-day-buffer)
10. [The Rest Day](#10-the-rest-day)
11. [Drive Layout](#11-drive-layout)
12. [The Command Files](#12-the-command-files)

---

# 1. What This Is

A complete studio for **15+ YouTube channels**, run by two AI systems:

```
┌──────────────────────────────────────────────────────────────┐
│  SYSTEM 1 — THE BUILDER TEAM                                 │
│  15 Gemini chats · one per channel · produce content         │
│                                                              │
│  researched topics → scripts → videos → thumbnails → SEO      │
│                                                              │
│  DOES NOT upload. Never touches YouTube.                     │
└───────────────────────────┬──────────────────────────────────┘
                            │ writes 3 files to Drive
                            ▼
┌──────────────────────────────────────────────────────────────┐
│  SYSTEM 2 — THE UPLOADING AGENT (YT BOOST)                   │
│  Runs in GitHub Actions · watches Drive · publishes          │
│                                                              │
│  inspects → scores → decides → schedules → uploads → reports │
│                                                              │
│  DOES NOT create. Never writes a script or a frame.          │
└──────────────────────────────────────────────────────────────┘
```

**Why two systems and not one?**
Publishing is irreversible. An upload costs 1,600 API units and cannot be
undone. Content creation is creative and needs an LLM. Mixing them means a
creative hallucination can publish to a live monetized channel. Separating them
means the Builder can be as creative as it wants and the Uploader still runs on
deterministic rules.

---

# 2. The Two Systems

## 2.1 SYSTEM 1 — The Builder Team

**Where:** Gemini chats. One chat per channel. 15 chats total.
**When:** Every day at **09:00 PKT** (set as a reminder; you paste the task message).
**Access:** Read/write its own channel folder. Nothing else.

### The 7 sub-agents inside each chat

| # | Agent | Job |
|---|---|---|
| 1 | **Researcher** | Google Trends + YouTube trending → picks a topic |
| 2 | **Writer** | The Ignite Loop: chained open questions, never a flat answer |
| 3 | **Sound Director** | One palette per movement, silence, variety gate |
| 4 | **Producer** | Shot list + render |
| 5 | **Inspector** | Watches frame by frame, finds mistakes |
| 6 | **SEO + Thumbnail** | Title, description, tags, chapters, 1280×720 cover |
| 7 | **Brand Manager** | Once per channel: name, DP, banner, description |

> These are not separate chats. They are **roles the same chat performs in
> sequence**, each with its own rules in the system prompt.

### What it produces — exactly 3 files per video

```
<VideoName>.mp4       the video
<VideoName>.jpg       1280x720 thumbnail, under 2 MB
<VideoName>.seo.md    SEO pack + transcript + SFX map
```

**Same base name. All three. Or none.**

### What it never does

- ❌ Upload to YouTube
- ❌ Schedule anything
- ❌ Read another channel's folder
- ❌ Read another channel's chat
- ❌ Use default sound effects
- ❌ Add background music or instruments

---

## 2.2 SYSTEM 2 — The Uploading Agent (YT BOOST)

**Where:** GitHub Actions in this repository.
**When:** Every 3 hours (cron) + nightly report at 23:00 PKT.
**Access:** Reads all channel folders, moves files, uploads to YouTube.

### What it does, in order

```
1.  DISCOVER    new file triples in <channel>_Raw/
2.  PAIR        video + thumbnail + seo.md by identical stem
3.  TECH GATE   ffmpeg: resolution, loudness, black frames
4.  INSPECT     Gemini watches the video frame by frame
5.  SCORE       0-100 across 5 dimensions
6.  DECIDE      score >= 85 AND no instant fail AND no repeated mistake
7.  DEDUPE      SHA-256 + topic similarity + theme cooldown
8.  RANK        best of the day per channel
9.  GATE        one upload per channel per day
10. UPLOAD      private + publishAt at the fixed US slot
11. THUMBNAIL   delivered .jpg, or frame 0 if missing
12. GUIDE       write the per-video upload guide
13. MOVE        to <channel>_Processed/ or <channel>_Rejected/
14. REPORT      append to reports/<channel>/<date>.md
15. NOTES       on reject, write FIX_<Video>.md back to Drive
```

### What it never does

- ❌ Create content
- ❌ Edit a video, audio track, or thumbnail
- ❌ Upload a video it has not inspected
- ❌ Retry a rejection
- ❌ Publish outside the fixed slots
- ❌ Put a secret in a committed file

---

# 3. The 8 Rules Nobody Breaks

These are absolute. No agent, no command, no override.

| # | Rule | Why |
|---|---|---|
| 1 | **No background music. No instruments. Ever.** | Islamic compliance + it is the #1 quality killer |
| 2 | **SFX only from `Sound_Effects/`.** No defaults. | Default libraries are low quality |
| 3 | **Three files, identical base names.** | Or the pair fails and the video is orphaned |
| 4 | **No cross-chat data.** Each channel is an island. | One channel's mistake must never infect another |
| 5 | **The Uploader never creates. The Builder never publishes.** | A creative hallucination must never reach a live channel |
| 6 | **Score ≥ 85 or it does not publish.** | 85 is the monetization-safe floor |
| 7 | **One upload per channel per day.** | Consistency beats volume for the algorithm |
| 8 | **No secrets in the repo.** Ever. | It is a public repository |

---

# 4. Document Map

Seven documents. Each has exactly one job.

| # | File | Read by | Purpose |
|---|---|---|---|
| 1 | `00_COMPLETE_SYSTEM.md` (this file) | You | The whole picture |
| 2 | `01_BUILDER_SYSTEM_PROMPT.md` | Gemini chats | Paste once per channel |
| 3 | `02_BUILDER_DAILY_TASK.md` | Gemini chats | Paste every day at 09:00 |
| 4 | `03_UPLOADER_SYSTEM.md` | Code / GitHub agent | The full decision engine |
| 5 | `04_FIXED_DOCUMENTS.md` | You + both | `COMMAND.md`, `REPLY.md`, `FIX_*.md` |
| 6 | `05_DRIVE_LAYOUT.md` | You | Folder structure + naming |
| 7 | `06_VOLUME_AND_SCHEDULE.md` | You | How much, when, why |
| 8 | `11_SCRIPT_WRITING_ENGINE.md` | Gemini chats | The Ignite Loop |
| 9 | `12_SOUND_DIRECTOR.md` | Gemini chats | Movement blocks + gate |
| 10 | `13_CHANNEL_BRANDING.md` | Gemini chats | Name, DP, banner, desc |
| 11 | `14_CHANNEL_MANAGEMENT.md` | Code / you | Running 15 channels |

Plus three templates in `templates/`:

| Template | Copy to |
|---|---|
| `_SYSTEM_BRIEF.md` | `<channel>_Raw/_SYSTEM_BRIEF.md` |
| `_VIDEO.seo.md` | `<channel>_Raw/<VideoName>.seo.md` |
| `_CHANNEL_NOTES.md` | auto-created by the Uploader |

---

# 5. The Daily Timeline

All times **Pakistan Standard Time (PKT, UTC+5)**.

| Time | What | Who |
|---|---|---|
| **08:00** | Production starts. Builder researches + writes. | Builder |
| **09:00** | Daily task message pasted into all 15 chats. | You |
| **09:00-14:00** | 4 long + 4 shorts produced per channel | Builder |
| **14:00** | Files land in `<channel>_Raw/` | Builder |
| **every 3h** | Uploader discovers, inspects, scores | Uploader |
| **17:00** | Long-form publishes (07:00 US Eastern) | YouTube |
| **22:00** | Short 1 publishes (12:00 US Eastern) | YouTube |
| **04:00 (+1)** | Short 2 publishes (18:00 US Eastern) | YouTube |
| **23:00** | Daily report written to `_OUTBOX/REPLY.md` | Uploader |

> 🕐 **Day 1 (today):** production only, no uploads. Uploads start tomorrow.

---

# 6. The Production Loop

Every video goes through 5 gates **inside the Builder chat** before it ever
reaches Drive.

```
  TOPIC
    │  Google Trends + YouTube trending
    │  reject if repeated or no demand evidence
    ▼
  SCRIPT
    │  150-160 wpm · hook in 3s · payoff at the end
    │  reject if any banned phrase appears
    ▼
  RENDER
    │  1080p+ · no black frame > 0.3s · visual change every 20-30s
    ▼
  INSPECTOR  ← this is the gate that matters
    │  watches frame by frame
    │  scores 5 dimensions
    │  lists defects with timestamps
    │  below 85 → fix and re-render, never deliver
    ▼
  SEO + THUMBNAIL
    │  title from the promise · thumbnail from the trigger
    ▼
  DELIVER 3 FILES
```

### The Inspector's output

```
00:12  AUDIO · major
       Cash-register SFX 5 dB above the voice.
       FIX: set the SFX to -20 dB, or raise the voice 3 dB.

01:47  VISUAL · minor
       "SAVINGS" card overflows the right edge for 2 frames.
       FIX: pull it in 40px.

03:22  SOUND · major
       0.8s dead air at the transition.
       FIX: add a whoosh on the cut.

BLOCKING: 0   MAJOR: 2   MINOR: 3
```

Rule: **never say "improve audio quality". Name the dB and the fix.**

---

# 7. The Upload Decision

The Uploader's gate. All must be true.

```
instant_fail is null
AND quality_score >= 85
AND no defect matches a banned pattern in _CHANNEL_NOTES.md
AND thumbnail is absent OR passes the thumbnail check
AND topic is not a duplicate (SHA / cosine > 0.82 / cooldown)
AND this channel has not uploaded today
AND min_hours_between_uploads satisfied
AND upload quota available for this channel's cloud project
```

### HOLD vs REJECT

| | Meaning | File moves? | Retried? |
|---|---|---|---|
| **HOLD** | good, but not now | ❌ stays in `_Raw` | ✅ next run |
| **REJECT** | not good enough | ✅ to `_Rejected` + `FIX_*.md` | ❌ Builder must rebuild |

### The variety gate (new)

| Check | Method | Result |
|---|---|---|
| Same palette all video | adjacent movements share > 50% | **BLOCKING** |
| One sound overused | any SFX more than 4× in 10 min | **BLOCKING** |
| Sustained tone | tonal energy stable > 4s | **INSTANT REJECT** |
| No silence | silence < 4% of runtime | major defect |

### The sound gate is the strictest

| Check | Method | Result |
|---|---|---|
| Music present | sustained tonal energy, stable harmonics > 5s | **INSTANT REJECT** |
| Instrument present | any pitched content | **INSTANT REJECT** |
| Voice above everything | per-segment RMS | REJECT if < 8 dB |
| Dead air | silence detection | major if > 2s |
| Vibe match | Gemini compares section mood to SFX character | major defect |

### Thumbnail

| Situation | Result |
|---|---|
| `.jpg` delivered and good | ✅ upload |
| `.jpg` missing | ✅ **frame 0 used** (fallback, not a failure) |
| `.jpg` delivered and bad | ❌ REJECT |

---

# 8. Upload Volume — What Actually Works

**You asked: how many long, how many shorts?**

## The honest answer depends on quota

YouTube gives **10,000 units/day per Google Cloud project**.
One upload = **1,600 units**. One thumbnail = **50 units**.

| Uploads/day | Units (with thumbs) | Projects needed |
|---|---|---|
| 6 | 9,900 | 1 |
| 15 | 24,750 | 3 |
| 45 | 74,250 | 8 |

### 🎯 Recommended plan for 15 channels

| Content | Per channel/day | Network/day | Units |
|---|---|---|---|
| 1 long-form | 1 | 15 | 24,000 |
| 1 short | 1 | 15 | 24,000 |
| **Total** | **2** | **30** | **48,000 → 5 projects** |

**That is the realistic ceiling without quota increases.**

### Start smaller

| Phase | Channels | Per day | Projects |
|---|---|---|---|
| **Week 1** | 1 | 1 long + 1 short | 1 |
| **Week 2-3** | 5 | 1 long + 1 short | 2 |
| **Month 2** | 15 | 1 long + 1 short | 5 |

> ⚠️ **Do not start at 15.** Prove the loop on one channel. A broken 15-channel
> setup costs more time than a slow 1-channel setup.

### Why 1 long + 1 short, not more

| Reason | Detail |
|---|---|
| **Algorithm** | Consistency beats volume. Same slot every day trains the audience. |
| **Quality** | 4 long + 4 shorts per day cannot all score 85+. The gate rejects them. |
| **Quota** | 2/channel/day already needs 5 cloud projects. |
| **Monetization** | A channel with 30 high-quality videos beats one with 200 mediocre ones. |

### What about the extra content?

The Builder produces **4 long + 4 shorts per channel per day** (as you asked).
Only the best 1+1 publishes that day. **The rest goes into the 30-day buffer.**

---

# 9. The 30-Day Buffer

Your requirement: **always keep 30 days of scheduled videos ahead.**

## How it works

```
DAY 1-30   Builder produces 4 long + 4 shorts per channel per day
           Uploader publishes 1 long + 1 short per channel per day
           Surplus = 3 long + 3 shorts per channel per day

           After 10 days: 30 long + 30 shorts in buffer per channel
           = 30 days of schedule ready ✅
```

## The math

| | Value |
|---|---|
| Produced per channel per day | 4 long + 4 shorts |
| Published per channel per day | 1 long + 1 short |
| Surplus | +3 long + 3 shorts |
| Days to fill a 30-day buffer | **10 days** |
| Days to fill a 30-day buffer (long only) | **10 days** |

## The maintenance rule

Once the buffer hits 30 days:

```
Publish 1 per day  →  buffer drops by 1
Produce 4 per day  →  buffer gains 4
Net: +3 per day
```

So the buffer only grows. You never have a gap.

## What happens on an internet outage

Every published video has `scheduled_publish_at` set **up to 30 days ahead**.
YouTube publishes it on its own servers. **Your internet is irrelevant.**

That is the whole point of the buffer.

---

# 10. The Rest Day

You said: **one day per week, no uploads.**

```
Sunday  →  no publishing
```

## What still happens on Sunday

| Activity | Runs? |
|---|---|
| Builder produces | ✅ yes (fills the buffer) |
| Uploader inspects | ✅ yes (scores and queues) |
| Uploader publishes | ❌ **no** |
| Reports | ✅ yes |

## How to configure

```json
"schedule_slots_hours": "7,12,18",
"rest_day": "sunday"
```

The sequencer skips Sunday and pushes everything to Monday's slots.

## Day 1 (today)

```
Today  →  Builder produces only. No uploads. (You said this.)
Tomorrow onwards  →  normal loop with Sunday rest.
```

---

# 11. Drive Layout

```
Drive/
└── YT_Studio/
    │
    ├── ★_MASTER_INDEX.md          ← start here
    ├── 00_START_HERE/             ← system docs
    ├── 01_BUILDER_PROMPTS/        ← paste into Gemini
    ├── 02_UPLOADER/               ← reference for the code
    ├── 03_TEMPLATES/              ← copy and fill
    │
    ├── _INBOX/
    │   └── COMMAND.md             ← YOU write here
    │
    ├── _OUTBOX/
    │   ├── REPLY.md               ← the Uploader writes here
    │   └── archive/
    │       └── REPLY_2026-11-28.md
    │
    ├── Sound_Effects/             ← high-quality SFX only
    │   ├── impacts/
    │   ├── transitions/
    │   ├── documents/
    │   └── ui/
    │
    ├── Finance_Raw/
    │   ├── _SYSTEM_BRIEF.md       ← YOU fill (channel constitution)
    │   ├── _CHANNEL_NOTES.md      ← Uploader writes (learned rules)
    │   ├── Why_Banks_Hate_Cash_04.mp4
    │   ├── Why_Banks_Hate_Cash_04.jpg
    │   ├── Why_Banks_Hate_Cash_04.seo.md
    │   └── ...
    │
    ├── Finance_Processed/         ← published videos
    ├── Finance_Rejected/          ← rejected + FIX_*.md
    │
    ├── Gaming_Raw/
    ├── Gaming_Processed/
    ├── Gaming_Rejected/
    │
    └── ... × 15 channels
```

---

# 12. The Command Files

Three fixed names. **Never changed.**

| File | Where | Written by | Read by |
|---|---|---|---|
| **`COMMAND.md`** | `_INBOX/` | **You** | Builder + Uploader |
| **`REPLY.md`** | `_OUTBOX/` | Uploader | **You** |
| **`FIX_<VideoName>.md`** | `<channel>_Rejected/` | Uploader | Builder |

## `COMMAND.md` — you talk to the system

```markdown
# COMMAND
Date: 2026-11-29T20:15:00Z
Channel: all
Priority: normal

Mujhe kal ki har channel ki performance chahiye.
Reply me table banao.
```

The Uploader also watches for **instruction documents**. If a file in
`_INBOX/` is named `INSTRUCTIONS_FOR_AGENT.md`, it is read as a standing
instruction set and obeyed until replaced.

## `REPLY.md` — the system talks back

```markdown
# REPLY
Re: COMMAND dated 2026-11-29T20:15:00Z
Answered: 2026-11-29T20:22:00Z

| Channel | Views 24h | CTR | AVD | Subs |
| --- | --- | --- | --- | --- |
| finance | 4,120 | 5.1% | 4:12 | +12 |
| gaming | 890 | 2.1% | 1:40 | -3 |
```

## `FIX_<VideoName>.md` — per-video repair list

```markdown
# FIX — Why_Banks_Hate_Cash_03.mp4

| Score | 72/100 (bar: 85) |

### 1. `00:12` · AUDIO · CRITICAL
**Problem:** Cash SFX voice se 5 dB upar hai.
**Fix:** SFX ko −20 dB par set karo.

## After fixing
1. Fixed video `Finance_Raw/` me wapas daalein
2. **Wahi naam rakhein**
3. Uploader khud dobara check karega
```

---

# 13. The Script Engine (summary)

```
IGNITE  →  OPEN LOOP  →  PARTIAL ANSWER  →  BIGGER QUESTION  →  PAYOFF
```

**Never fully answer. Each answer opens a better question.**

| Format | One new loop every | Total loops |
|---|---|---|
| Short (45s) | 8-10 seconds | 4-5 |
| Long (8 min) | 60-90 seconds | 6-8 |

At every moment, at least **two** loops are open.
Every reloop must climb the escalation ladder (distant→near, small→large,
abstract→concrete, known→hidden).

*Full engine: `11_SCRIPT_WRITING_ENGINE.md`*

---

# 14. Channel Branding (summary)

Every channel is created complete, before the first video:

| Item | Spec |
|---|---|
| Name + handle | 2-4 words, handle must return 404 |
| Profile picture | 800×800, circle-safe, legible at 24px |
| Banner | 2560×1440, essentials inside centred **1546×423** |
| Description | < 1000 chars, must contain **xefacts1@gmail.com** |
| Keywords | 15-20 real search phrases, < 500 chars |

*Full specification: `13_CHANNEL_BRANDING.md`*

---

# 15. Running 15 Channels

```
One factory. 15 production lines. Every channel isolated.
The agent loops every 3 hours, forever.
Your job: 10 minutes a day.
```

| Your action | Time |
|---|---|
| Paste the daily task into 15 chats | 09:00 |
| Read last night's reply | 09:05 |
| Check the buffer table | 20:00 |

*Full specification: `14_CHANNEL_MANAGEMENT.md`*

---

**End of system overview.**
Read `01_BUILDER_SYSTEM_PROMPT.md` next, then `03_UPLOADER_SYSTEM.md`.
