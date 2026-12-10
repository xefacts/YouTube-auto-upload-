# 🎬 YT BOOST — COMPLETE STUDIO PACKAGE

**A complete, production-ready system for running 15+ YouTube channels with two AI systems.**

Version 1.0 · 2026-11-29

---

## What This Is

Two systems that never overlap:

| | System 1 — **The Builder** | System 2 — **YT BOOST** |
|---|---|---|
| Where | 15 Gemini chats, one per channel | GitHub Actions |
| Does | researches, writes, renders, inspects, packages | inspects, scores, decides, publishes |
| Never | uploads anything | creates anything |
| Output | 3 files per video → Drive | published video + report |

**One builds. One decides. Nothing crosses.**

---

## Open These In Order

| Order | File | What |
|---|---|---|
| **1** | `00_MASTER_INDEX.md` | Navigation + the direct answers |
| **2** | `00_COMPLETE_SYSTEM.md` | The whole system in one document |
| 3 | `09_SETUP_GUIDE.md` | Zero to first upload |
| 4 | `01_BUILDER_SYSTEM_PROMPT.md` | Paste once per Gemini chat |
| 5 | `02_BUILDER_DAILY_TASK.md` | Paste daily at 09:00 PKT |
| 6 | `03_UPLOADER_SYSTEM.md` | The automation's full spec |
| 7 | `04_FIXED_DOCUMENTS.md` | COMMAND / REPLY / FIX |
| 8 | `05_DRIVE_LAYOUT.md` | Folder structure |
| 9 | `06_VOLUME_AND_SCHEDULE.md` | Volume, buffer, slots |
| 10 | `07_SOUND_DESIGN.md` | The sound rules |
| 11 | `08_THUMBNAIL_PSYCHOLOGY.md` | The click decision |
| 12 | `11_SCRIPT_WRITING_ENGINE.md` | The Ignite Loop |
| 13 | `12_SOUND_DIRECTOR.md` | Movement blocks + variety gate |
| 14 | `13_CHANNEL_BRANDING.md` | Name, DP, banner, description |
| 15 | `14_CHANNEL_MANAGEMENT.md` | 15 channels, 24/7 |
| 16 | `10_CODE_HANDOFF.md` | For the GitHub agent |

Plus `templates/` — three fill-in files.

---

## The Direct Answers

### How many videos per channel per day?

**Publish 1 long + 1 short. Produce 4 long + 4 shorts.**

The surplus builds a 30-day buffer in 10 days, then grows forever.

### When do they publish?

| Slot | US Eastern | Pakistan | Content |
|---|---|---|---|
| A | 07:00 | **17:00** | long-form |
| B | 12:00 | **22:00** | short 1 |
| C | 18:00 | **04:00 (+1)** | short 2 |

**Sunday: no uploads.** Production continues.

### Why a 30-day buffer?

```
Produce 4  −  publish 1  =  +3/day
30 ÷ 3 = 10 days to a full buffer
```

Every video uploads **private** with `publishAt` up to 30 days ahead.
YouTube publishes from their servers. **Your internet is irrelevant.**

### How is a script written?

**The Ignite Loop.** Never fully answer — every answer opens a bigger
question:

```
IGNITE → OPEN LOOP → PARTIAL ANSWER → BIGGER QUESTION → PAYOFF → LOOP OUT
```

Ignite in 8 seconds. A new loop every 60-90s (long) or 8-10s (short).
Two loops open at every moment.

### How is sound designed?

One **palette per movement**. 5-9 movements per long video, each with its own
2-4 sounds and its own silence. No music. No instruments. A video whose sound
"just continues" is rejected.

### How is a channel branded?

Name + handle (checked available), 800×800 profile picture, 2560×1440 banner
with everything inside the 1546×423 safe area, description containing
**xefacts1@gmail.com**, 15-20 keywords.

### How are 15 channels managed?

One factory, 15 production lines. Every channel isolated. The agent loops
every 3 hours, forever. Your job is 10 minutes a day.

### Why no music?

Islamic compliance **and** quality. A music bed under a 10-minute video is the
#1 reason AI videos feel cheap. Removing it forces per-moment sound design —
which is what real documentaries do.

### What happens to a bad video?

```
score < 85  →  REJECT  →  _Rejected/ + FIX_<VideoName>.md
                       →  Builder reads it next day
                       →  rebuild with the fix applied
```

Nothing deleted. Nothing ignored.

### How do I talk to the automation?

Write `_INBOX/COMMAND.md`. It answers in `_OUTBOX/REPLY.md`.
It never reads a chat message — only Drive documents.

---

## The Five Rules That Matter Most

```
1.  NO BACKGROUND MUSIC. NO INSTRUMENTS. EVER.
2.  SFX ONLY FROM Sound_Effects/. NO DEFAULTS.
3.  THREE FILES, IDENTICAL BASE NAMES.
4.  NO CROSS-CHAT DATA. EACH CHANNEL IS AN ISLAND.
5.  SCORE ≥ 85 OR IT DOES NOT PUBLISH.
```

---

## Folder Map

```
YT_BOOST_COMPLETE_SYSTEM/
├── README.md                      ← you are here
├── 00_MASTER_INDEX.md             navigation + quick answers
├── 00_COMPLETE_SYSTEM.md          the whole system
├── 01_BUILDER_SYSTEM_PROMPT.md    paste into Gemini
├── 02_BUILDER_DAILY_TASK.md       paste daily
├── 03_UPLOADER_SYSTEM.md          the automation spec
├── 04_FIXED_DOCUMENTS.md          COMMAND / REPLY / FIX
├── 05_DRIVE_LAYOUT.md             folders + naming
├── 06_VOLUME_AND_SCHEDULE.md      volume, buffer, slots, rest day
├── 07_SOUND_DESIGN.md             sound rules
├── 08_THUMBNAIL_PSYCHOLOGY.md     thumbnail rules
├── 09_SETUP_GUIDE.md              setup
├── 10_CODE_HANDOFF.md             for the code agent
├── 11_SCRIPT_WRITING_ENGINE.md    the Ignite Loop
├── 12_SOUND_DIRECTOR.md           movement blocks + variety gate
├── 13_CHANNEL_BRANDING.md         name, DP, banner, description
├── 14_CHANNEL_MANAGEMENT.md       15 channels, 24/7
└── templates/
    ├── _SYSTEM_BRIEF.md
    ├── _VIDEO.seo.md
    └── _CHANNEL_NOTES.md
```

---

## Today (Day 0)

```
20:00-21:00 PKT   start the Builder chats
21:00 PKT         the count task announces 4 long + 4 shorts

TODAY:     production only. No uploads.
TOMORROW:  uploads begin at 17:00 PKT.
```

---

## Before You Start

```
[ ] YT_Studio/ created in Drive, shared with the service account
[ ] Sound_Effects/ filled with 20+ high-quality one-shots (no music)
[ ] 15 channels × 3 folders (_Raw, _Processed, _Rejected)
[ ] _SYSTEM_BRIEF.md filled for each channel
[ ] Branding pack per channel (name checked, DP, banner, xefacts1@gmail.com)
[ ] 5 Google Cloud projects, YouTube APIs enabled
[ ] OAuth apps in Production (not Testing)
[ ] Refresh token per channel in GitHub Secrets
[ ] 2-4 Gemini keys in GitHub Secrets
[ ] config/channels.json filled
[ ] Doctor workflow green
```

Full detail: `09_SETUP_GUIDE.md`.
