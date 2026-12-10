# 🎬 YT BOOST — MASTER SYSTEM

**Complete studio package for 15+ YouTube channels**

Version 1.0 · 2026-11-29

---

# ⚡ START HERE

New to this? Read in this order:

| # | File | Time | Why |
|---|---|---|---|
| 1 | **`00_COMPLETE_SYSTEM.md`** | 15 min | The whole picture |
| 2 | **`09_SETUP_GUIDE.md`** | — | Do this first, literally |
| 3 | `01_BUILDER_SYSTEM_PROMPT.md` | 5 min | Paste into Gemini |
| 4 | `02_BUILDER_DAILY_TASK.md` | 2 min | Paste daily at 09:00 |
| 5 | `03_UPLOADER_SYSTEM.md` | 20 min | How the automation thinks |
| 6 | `04_FIXED_DOCUMENTS.md` | 10 min | The three fixed names |
| 7 | `05_DRIVE_LAYOUT.md` | 10 min | Folder structure |
| 8 | `06_VOLUME_AND_SCHEDULE.md` | 15 min | How much, when, why |
| 9 | `07_SOUND_DESIGN.md` | 10 min | No music. Per-moment SFX. |
| 10 | `08_THUMBNAIL_PSYCHOLOGY.md` | 10 min | The click decision |

**In a hurry?** Read `00_COMPLETE_SYSTEM.md` only. It links everything else.

---

# 📦 What's In This ZIP

```
ytboost/
│
├── 00_MASTER_INDEX.md              ← you are here
├── 00_COMPLETE_SYSTEM.md           the whole system in one doc
├── 01_BUILDER_SYSTEM_PROMPT.md     paste once into each Gemini chat
├── 02_BUILDER_DAILY_TASK.md        paste every day at 09:00
├── 03_UPLOADER_SYSTEM.md           the automation's full spec
├── 04_FIXED_DOCUMENTS.md           COMMAND / REPLY / FIX contract
├── 05_DRIVE_LAYOUT.md              folder structure + naming
├── 06_VOLUME_AND_SCHEDULE.md       volume, buffer, slots, rest day
├── 07_SOUND_DESIGN.md              the sound rules (most important)
├── 08_THUMBNAIL_PSYCHOLOGY.md      the click decision
├── 09_SETUP_GUIDE.md               zero to first upload
│
└── templates/
    ├── _SYSTEM_BRIEF.md            channel constitution
    ├── _VIDEO.seo.md               per-video SEO pack
    └── _CHANNEL_NOTES.md           the learning file
```

---

# 🧭 The System In 60 Seconds

```
15 Gemini chats (one per channel)   →   produce 4 long + 4 shorts/day each
                    ↓
              Drive / <channel>_Raw/
                    ↓
        YT BOOST (GitHub Actions)   →   inspect → score → decide
                    ↓
              publish 1 long + 1 short per channel per day
                    ↓
              30-day rolling buffer
```

**Two systems. One builds. One decides. Nothing crosses.**

---

# 🎯 The Direct Answers

## How many videos per channel per day?

**Publish: 1 long + 1 short.**
**Produce: 4 long + 4 shorts.**
The surplus (3+3) fills the 30-day buffer in 10 days, then grows forever.

*Full reasoning: `06_VOLUME_AND_SCHEDULE.md` §2*

## When do they publish?

| Slot | US Eastern | Pakistan | Content |
|---|---|---|---|
| A | 07:00 ET | 17:00 PKT | long-form |
| B | 12:00 ET | 22:00 PKT | short 1 |
| C | 18:00 ET | 04:00 (+1) | short 2 |

**Sunday: no uploads.** Production and inspection continue.

*Full reasoning: `06_VOLUME_AND_SCHEDULE.md` §5-6*

## How does the 30-day buffer work?

```
Produce 4  −  publish 1  =  +3 per day
30 ÷ 3 = 10 days to a full buffer
```

Every published video is uploaded **private** with `publishAt` up to 30 days
ahead. YouTube publishes on their servers. **Your internet is irrelevant.**

*Full reasoning: `06_VOLUME_AND_SCHEDULE.md` §4*

## Why no music?

Islamic compliance **and** quality. A single music bed under a 10-minute video
is the #1 reason AI-made videos feel cheap. Remove it and you must design
sound per moment — which is what documentaries actually do.

*Full reasoning: `07_SOUND_DESIGN.md` §1*

## What happens when a video is bad?

```
score < 85  →  REJECT  →  moves to _Rejected/
                       →  FIX_<VideoName>.md written
                       →  Builder reads it next day
                       →  rebuild with the fix applied
```

Nothing is ever deleted. Nothing is silently ignored.

*Full reasoning: `03_UPLOADER_SYSTEM.md` §3, §11*

## How do I talk to the automation?

Write `_INBOX/COMMAND.md` on Drive. It answers in `_OUTBOX/REPLY.md`.

It **never** reads a chat message. Only Drive documents.

*Full reasoning: `04_FIXED_DOCUMENTS.md`*

## How many Google Cloud projects?

| Uploads/day | Projects |
|---|---|
| 10 | 2 |
| 20 | 4 |
| **30 (15 ch × 2)** | **5** |

One upload = 1,600 of 10,000 daily units.

*Full reasoning: `06_VOLUME_AND_SCHEDULE.md` §2.1*

---

# 🚦 Today's Plan (Day 0)

```
20:00-21:00 PKT   start the Builder chats
21:00 PKT         the count task announces 4 long + 4 shorts

TODAY:  production only. No uploads.
TOMORROW:  uploads begin at 17:00 PKT.
```

---

# ⚠️ The Five Rules That Matter Most

```
1.  NO BACKGROUND MUSIC. NO INSTRUMENTS. EVER.
2.  SFX ONLY FROM Sound_Effects/. NO DEFAULTS.
3.  THREE FILES, IDENTICAL BASE NAMES.
4.  NO CROSS-CHAT DATA. EACH CHANNEL IS AN ISLAND.
5.  SCORE ≥ 85 OR IT DOES NOT PUBLISH.
```

---

# 📋 Recommended Reading Order By Role

## If you are setting this up
```
00 → 09 → 05 → 06 → 04
```

## If you are the Builder (pasting into Gemini)
```
01 → 02 → 07 → 08
```

## If you are working on the code
```
03 → 04 → 05 → 06 → templates/
```

## If you are reviewing the strategy
```
00 → 06 → 08 → 07
```

---

# 🔗 Live System Pointers

| Thing | Where |
|---|---|
| The code | this GitHub repo |
| The Drive root | `YT_Studio/` |
| The operator inbox | `_INBOX/COMMAND.md` |
| The system reply | `_OUTBOX/REPLY.md` |
| The learning file | `<channel>_Raw/_CHANNEL_NOTES.md` |
| The repair list | `<channel>_Rejected/FIX_<VideoName>.md` |

---

# ✅ First-Day Checklist

```
[ ] YT_Studio/ created in Drive
[ ] Shared with the service account (Editor)
[ ] _INBOX/ _OUTBOX/ Sound_Effects/ created
[ ] 20+ high-quality SFX uploaded (no music)
[ ] 15 channels × 3 folders created
[ ] _SYSTEM_BRIEF.md filled for each channel
[ ] 5 Google Cloud projects created, APIs enabled
[ ] OAuth apps moved to Production (not Testing)
[ ] Refresh token per channel in GitHub Secrets
[ ] 2-4 Gemini keys in GitHub Secrets
[ ] config/channels.json filled
[ ] Doctor workflow green
[ ] 01_BUILDER_SYSTEM_PROMPT pasted into all 15 chats
[ ] All 15 replied "BUILDER READY"
[ ] Daily task scheduled for 09:00 PKT
[ ] Production started 20:00-21:00 PKT
```

---

**That is the entire system.**

If you can read only one file: `00_COMPLETE_SYSTEM.md`.
If you can read only one section: The Five Rules above.
