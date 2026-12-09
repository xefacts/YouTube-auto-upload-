# 🏛 AGENT SYSTEM — Architecture

**Two Gemini agents. One builds. One decides. Neither borrows from the other.**

---

# Part 1 — The Two Agents

| | **BUILDER** (Gemini Task) | **CONTROLLER** (Gemini Automation) |
|---|---|---|
| **What it is** | A Gemini Chat task you activate on a schedule | Code in this repo, running in GitHub Actions |
| **What it does** | Picks topics, writes scripts, makes videos + thumbnails + notes | Scores videos, decides publish, schedules, reports |
| **Where it works** | 15 chats (one per channel) | GitHub Actions runners |
| **Touches YouTube?** | **No** | **Yes** |
| **Touches Drive?** | **Yes** — writes only | **Yes** — reads + moves |
| **Runs when** | Daily, at a fixed time you set | Every 3 hours (cron) |

```
        ┌──────────────────────────────────────────────┐
        │  BUILDER  (Gemini Chat × 15)                 │
        │                                              │
        │  09:00  activate task                        │
        │    ↓                                         │
        │  research trends → pick topic → script       │
        │    ↓                                         │
        │  render video + thumbnail + note             │
        │    ↓                                         │
        │  write 3 files to Drive/<channel>_Raw/       │
        └───────────────────┬──────────────────────────┘
                            │  files appear on Drive
                            ▼
        ┌──────────────────────────────────────────────┐
        │  CONTROLLER  (this repo, GitHub Actions)     │
        │                                              │
        │  every 3 hours:                              │
        │    ↓                                         │
        │  discover → inspect → score → decide         │
        │    ↓                                         │
        │  ≥85 + best of the day → upload to YouTube   │
        │  <85 → reject + note back to Drive           │
        │    ↓                                         │
        │  schedule at the fixed US-time slot          │
        │    ↓                                         │
        │  nightly: report + brief for tomorrow        │
        └──────────────────────────────────────────────┘
```

---

# Part 1.5 — FIXED DOCUMENT NAMES

Four names, never changed. Full contract in `05_COMMAND_REFERENCE.md`.

| Name | Where | Who writes | Who reads |
|---|---|---|---|
| `COMMAND.md` | `_INBOX/` | You | Controller + Builder |
| `REPLY.md` | `_OUTBOX/` | Controller | You |
| `FIX_<VideoName>.md` | `<channel>_Rejected/` | Controller | Builder |
| `_SYSTEM_BRIEF.md` | `<channel>_Raw/` | You | Builder |

```
Drive/YT_Studio/
├── _INBOX/
│   └── COMMAND.md                    ← you write here
├── _OUTBOX/
│   ├── REPLY.md                      ← agent writes here
│   └── archive/
│       └── REPLY_2026-11-28.md
├── Finance_Raw/
│   ├── _SYSTEM_BRIEF.md              ← you fill, Builder reads
│   ├── _CHANNEL_NOTES.md             ← Controller writes, Builder reads
│   ├── Why_Banks_Hate_Cash_04.mp4
│   ├── Why_Banks_Hate_Cash_04.jpg
│   └── Why_Banks_Hate_Cash_04.seo.md
├── Finance_Rejected/
│   ├── Why_Banks_Hate_Cash_03.mp4
│   └── FIX_Why_Banks_Hate_Cash_03.mp4.md   ← Controller writes, Builder reads
└── Sound_Effects/
```

---

# Part 2 — The 4 Documents

Everything the two agents know lives in 4 files. Each has exactly one job.

| Document | Owner | Written by | Read by | Purpose |
|---|---|---|---|---|
| **`SYSTEM_BRIEF.md`** | Both | You (once) | Both | Channel identity, niche, audience, rules |
| **`CHANNEL_NOTES.md`** | Controller → Builder | Controller | Builder | "Don't do this again" — rejections and fixes |
| **`<VideoName>.seo.md`** | Builder | Builder | Controller | What the video claims to be |
| **`REPORT.md`** | Controller | Controller | You | What happened, what to fix |

---

## Document 1 — `SYSTEM_BRIEF.md`

**One per channel. Lives in the channel's Drive folder as `_SYSTEM_BRIEF.md`.**

This is the channel's constitution. The Builder reads it before every video. It answers: who is this channel for, what tone, what's banned.

```markdown
# SYSTEM BRIEF — finance

## Identity
Channel: Money Matters
Niche: personal finance for beginners
Audience: US/UK, 25-45, middle income, sceptical of banks
Tone: calm authority, never hype, never "guru"
Language: English (US)

## Format contract
Long-form: 6-15 min, 16:9
Shorts: 30-58 sec, 9:16
Daily output: 1 long + 2 shorts

## Visual identity
Palette: charcoal #14161A, off-white #F4F1EA, accent amber #FFC400
Type: bold geometric sans for headlines, regular sans for body
Motion: slow push-ins, hard cuts, no bounce

## What this channel NEVER does
- No hype words: "insane", "crazy", "you won't believe"
- No faces on thumbnails
- No music of any kind (Islamic compliance)
- No stock footage of people
- No claims without a number or a source

## YouTube compliance
- Monetization-ready: original narration, original visuals
- No misleading titles
- Advertiser-friendly: no shocking imagery
```

---

## Document 2 — `CHANNEL_NOTES.md`

**One per channel. Lives as `_CHANNEL_NOTES.md` in the channel folder.**

The Controller appends to this every time a video is rejected. **The Builder must read it before writing a new script.** This is how the system learns.

```markdown
# CHANNEL NOTES — finance
_Appended automatically by the Controller. Newest first._

## 2026-11-29 — Why_Banks_Hate_Cash_02.mp4 — REJECTED 72/100
**Defects found:**
- 00:12 AUDIO major: cash SFX 5 dB above the voice
- 01:47 VISUAL minor: "SAVINGS" card overflows the right edge
- 03:22 SOUND major: 0.8s dead air at the transition

**Rule added for the Builder:**
- Keep SFX at least 6 dB below the voice. Verify before delivery.
- Text cards: stay inside a 90% safe area.

## 2026-11-28 — Inflation_Explained_01.mp4 — REJECTED 61/100
**Defects found:**
- Entire video: background music present (instant fail)

**Rule added for the Builder:**
- NEVER add a music bed. Voice + SFX only. This is non-negotiable.
```

---

## Document 3 — `<VideoName>.seo.md`

**One per video. Written by the Builder, read by the Controller.**

This is the claim. The Controller checks the video against it. If the video doesn't match its own note, it's rejected.

See `SEO_PACK_TEMPLATE.md` in this folder for the exact format.

**Critical rule:** the `Voice-over (full script)` section must be the **exact** narration, word for word. The Controller compares the audio transcript against it.

---

## Document 4 — `REPORT.md`

**One per channel per day. Written by the Controller.**

Written to the repo at `reports/<channel>/YYYY-MM-DD.md` and committed. Public-safe (no secrets, no private URLs).

```markdown
# Controller Report — finance — 2026-11-29

## Discovered
| File | Score | Decision |
|---|---|---|
| Why_Banks_Hate_Cash_03.mp4 | 91 | ✅ UPLOADED |
| Budget_Apps_2026.mp4 | 74 | ❌ REJECTED |
| Cash_vs_Card_short.mp4 | 88 | ✅ UPLOADED |

## Published
| Video | URL | Slot (US Eastern) |
|---|---|---|
| Why_Banks_Hate_Cash_03 | https://youtu.be/xxxx | 2026-11-30 07:00 |
| Cash_vs_Card_short | https://youtu.be/yyyy | 2026-11-30 12:00 |

## Rejected — notes sent back to Builder
- Budget_Apps_2026.mp4 (74/100): thumbnails unreadable at phone size;
  topic overlaps with 2026-11-14 upload.

## Tomorrow's instruction for the Builder
Topic: the follow-up to "Why Banks Hate Cash" — "How To Structure
Withdrawals Legally". Avoid: any thumbnail with more than two elements.
```

---

# Part 3 — The Builder's Daily Task

**Same task message every day, at a fixed time, in every one of the 15 chats.**

The Builder does 7 things in order:

```
1. READ      _SYSTEM_BRIEF.md  (who am I)
2. READ      _CHANNEL_NOTES.md (what did I get wrong)
3. RESEARCH  Google Trends + YouTube trending for this niche
4. SELECT    1 long + 2 shorts (no repeats, best demand/competition)
5. WRITE     script → shot list → SFX map
6. RENDER    video + thumbnail
7. DELIVER   3 files into the channel folder
```

If any step fails, the Builder writes a `_BLOCKED_<date>.md` note and stops. It never delivers a half-finished video.

---

# Part 4 — The Controller's Loop

```
EVERY 3 HOURS (GitHub Actions cron)
─────────────────────────────────────────────────────────────
1. For each channel (isolated, one failure never stops others):
2.   Discover new file triples on Drive
3.   Technical gate  (ffmpeg: resolution, loudness, black frames)
4.   Read <VideoName>.seo.md  → the claim
5.   Read _CHANNEL_NOTES.md   → the history
6.   Gemini inspect  → score + frame-accurate defects
7.   IF score < 85 or instant-fail:
       → move to <channel>_Rejected/
       → append defects to _CHANNEL_NOTES.md
       → STOP (no upload)
8.   Dedupe  (SHA-256 + topic embedding + theme cooldown)
9.   Rank all candidates by score
10.  IF this channel already uploaded today → hold the rest
11.  Upload the single best  → private + publishAt
12.  Set thumbnail:
       a. <VideoName>.jpg if delivered
       b. else frame 0 of the video
13.  Move to <channel>_Processed/
14.  Write ledger entry

NIGHTLY 23:00 PKT
─────────────────────────────────────────────────────────────
15. Pull YouTube Analytics for all 15 channels
16. Diagnose CTR / retention / impressions / subs
17. Write REPORT.md per channel
18. Append tomorrow's instruction for the Builder
```

---

# Part 5 — Fixed Schedule (US / Top-Tier Audience)

The audience is US/UK, so every channel publishes at the same slots in
**US Eastern time**. Pakistan runs these at fixed PKT times.

| Slot | US Eastern | Pakistan (PKT) | What publishes |
|---|---|---|---|
| **Morning** | 07:00 ET | 17:00 PKT | Long-form |
| **Midday** | 12:00 ET | 22:00 PKT | Short 1 |
| **Evening** | 18:00 ET | 04:00 PKT (+1) | Short 2 |

> ⏰ **All 15 channels use the same 3 slots.** That is 3 uploads per channel
> per day = 45 uploads/day network-wide. **See the quota blocker in
> `MASTER_SYSTEM_DESIGN.md` — 45 uploads needs 7 Google Cloud projects.**

## Realistic start

| Phase | Channels | Uploads/day | Projects |
|---|---|---|---|
| **Week 1-2** | 1 | 3 | 1 |
| **Week 3-4** | 5 | 15 | 2 |
| **Month 2** | 15 | 45 | 7 |

Start at 1 channel. Prove the loop. Then scale. A broken 15-channel loop costs
more than a slow 1-channel loop.

---

# Part 6 — Isolation Rules (never cross the streams)

The user's requirement: **each chat works on its own, takes nothing from another.**

| Rule | How it's enforced |
|---|---|
| One chat per channel | 15 separate Gemini chats, 15 separate system prompts |
| No shared context | Every prompt starts with `You receive nothing from other chats` |
| No shared Drive folder | Each channel has its own `<channel>_Raw/` |
| No shared ledger | `state/published_history_<channel>.json` |
| No shared errors | `_CHANNEL_NOTES.md` is per-channel |
| Independent failure | One channel crashing never stops the other 14 |

**Prompt line present in every Builder prompt:**

> You do not talk to, read from, or share state with any other channel's chat.
> You are the only agent responsible for channel `<id>`. If you need something
> another chat produced, you do not have it — work with what is in YOUR folder.

---

# Part 7 — Sound Design System

The user's core complaint: *"the agent picks one vibe and uses it for the whole
video, and the vibe doesn't match the scene."*

The Builder therefore gets an explicit **sound design decision table** instead
of free rein.

## Scene mood → sound treatment

| Scene mood | Music | SFX | Silence |
|---|---|---|---|
| Reveal / twist | none | riser → impact | 0.5s before |
| Hard fact | none | low thud | 0.3s after |
| Document / evidence | none | paper rustle | — |
| Transition | none | whoosh | — |
| Explanation | none | soft click on each point | — |
| Emotional low | none | single low tone | 1s hold |
| Fast list | none | rapid clicks, even spacing | — |

**Music is never an option.** Voice + SFX only. That is the Islamic compliance
rule and it also happens to make every video cleaner.

## SFX quality rules

| Rule | Why |
|---|---|
| Use ONLY files from `Sound_Effects/` on Drive | Default library sounds are low quality |
| Never use a built-in/default effect | "the default ones are banned" |
| Match SFX to the moment, not the mood | a click for a card flip, not for a sad moment |
| Vary the palette by section | Section 1 and Section 4 must not use the same 6 sounds |
| Levels: SFX −18 to −12 dB | never above voice |
| Cut on the visual cut, ±2 frames | otherwise it feels sloppy |

## How the Controller scores sound

| Check | Weight | Fail condition |
|---|---|---|
| Music present | instant fail | any sustained tonal bed |
| Instrument audible | instant fail | any pitched instrument |
| Voice clarity | 25% | voice < 8 dB above any other element |
| SFX placement | 15% | SFX > 2 frames off the cut |
| Silence usage | 5% | dead air > 2s |
| Vibe match | 15% | happy SFX under a serious claim |

**Strict gate:** if the sound track fails, the video does not proceed. No
exceptions. This is exactly what the user asked for.

---

# Part 8 — Final Delivery: 3 Files, Same Name

```
<channel>_Raw/
├── Why_Banks_Hate_Cash_03.mp4      ← video
├── Why_Banks_Hate_Cash_03.jpg      ← thumbnail, 1280x720, <2 MB
├── Why_Banks_Hate_Cash_03.seo.md   ← SEO + transcript + SFX map
└── _SYSTEM_BRIEF.md                ← channel constitution
└── _CHANNEL_NOTES.md               ← learned rules
```

**Naming rule:** the three per-video files share the **exact same base name**.
The Controller matches on the stem. A mismatch means the thumbnail or note is
ignored.

---

# Part 9 — What the Controller Verifies

| Check | Reads | Fails if |
|---|---|---|
| Video quality | the mp4 | score < 85 |
| Topic is good | `.seo.md` + ledger | duplicate topic (cosine > 0.82) |
| Script matches video | `.seo.md` transcript | narration deviates |
| Thumbnail quality | `.jpg` | text unreadable at 168x94, or missing entirely |
| Thumbnail matches name | filenames | stems differ |
| Sound design | audio track | music/instruments present |
| Notes respected | `_CHANNEL_NOTES.md` | a previously banned mistake repeats |
| Compliance | everything | any YouTube policy or Islamic rule broken |

If the thumbnail is missing → **frame 0 is used**. That is a fallback, never a
failure. But if a thumbnail is *delivered and bad*, that is a rejection.

---

# Part 10 — Files In This Folder

| File | For | Paste into |
|---|---|---|
| `A_BUILDER_CHANNEL_TASK.md` | Builder | Each of the 15 channel chats (once, as system prompt) |
| `B_BUILDER_DAILY_MESSAGE.md` | Builder | Each chat, daily at 09:00 |
| `C_CONTROLLER_SYSTEM.md` | Controller | This repo — implementation reference |
| `05_COMMAND_REFERENCE.md` | You + Builder | Fixed document names and formats |
| `G_AUTOMATION_INSTRUCTIONS.md` | You | How to command the Controller from Drive |
| `templates/_SYSTEM_BRIEF.md` | You | Fill per channel, save as `_SYSTEM_BRIEF.md` on Drive |
| `templates/_CHANNEL_NOTES.md` | Controller | Auto-appends; template for reference |
| `templates/_VIDEO.seo.md` | Builder | Fill per video, save as `<VideoName>.seo.md` |
