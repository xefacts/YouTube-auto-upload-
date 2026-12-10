# 14 — CHANNEL MANAGEMENT

**How the Uploading Agent runs 15 channels, 24 hours a day, without you doing
anything.**

---

# 1. The Mental Model

You are not running 15 channels. You are running **one factory** with 15
production lines.

```
        ┌──────────────────────────────────────┐
        │        THE FACTORY (YT BOOST)        │
        │                                      │
        │  one schedule · one gate · one brain │
        └──┬────┬────┬────┬────┬────┬────┬─────┘
           │    │    │    │    │    │    │
         fin  gam  hea  tec  his  spo  bus  ...15
```

Every channel is identical in process and unique in content. That is why one
agent can run all of them: **the rules are the same, only the files differ.**

---

# 2. What The Agent Does Every Run (3 hours)

```
┌──────────────────────────────────────────────────────────────┐
│  RUN START                                                   │
├──────────────────────────────────────────────────────────────┤
│  1. READ _INBOX/                                             │
│     COMMAND.md · INSTRUCTIONS_FOR_AGENT.md · flags           │
│                                                              │
│  2. READ THE CALENDAR                                        │
│     today's date · day of week · rest day? · slots used?     │
│                                                              │
│  3. FOR EACH CHANNEL (15 times)                              │
│     ├─ discover new triples in <channel>_Raw/                │
│     ├─ technical gate (ffmpeg)                               │
│     ├─ inspect (Gemini)                                      │
│     ├─ score and decide                                      │
│     ├─ dedupe and rank                                       │
│     ├─ check pacing and quota                                │
│     ├─ upload + set thumbnail + publishAt                    │
│     ├─ write the upload guide                                │
│     ├─ move to Processed/ or Rejected/                       │
│     └─ on reject: write FIX_*.md + append notes              │
│                                                              │
│  4. WRITE THE RUN REPORT                                     │
│  5. COMMIT THE LEDGER                                        │
│  6. WRITE _OUTBOX/REPLY.md (if a command was waiting)        │
│  7. MOVE PROCESSED COMMANDS TO _INBOX/_applied/              │
└──────────────────────────────────────────────────────────────┘
```

**One channel failing never stops the others.** Each channel is wrapped in its
own error boundary.

---

# 3. The Channel State Machine

Every channel is always in exactly one state. The agent checks the state
before doing anything.

```
                 ┌──────────┐
                 │  IDLE    │  no new files
                 └────┬─────┘
                      │ new triple found
                      ▼
                 ┌──────────┐
                 │INSPECTING│
                 └────┬─────┘
              ┌───────┴────────┐
        fail  │                │ pass
              ▼                ▼
        ┌──────────┐     ┌──────────┐
        │ REJECTED │     │  SCORED  │
        └──────────┘     └────┬─────┘
                              │
                    ┌─────────┼──────────┐
              dup   │         │          │ quota/pacing
                    ▼         ▼          ▼
              ┌──────────┐ ┌────────┐ ┌────────┐
              │ DUPLICATE│ │QUEUED  │ │ HELD   │
              └──────────┘ └───┬────┘ └────────┘
                               │ slot available + not rest day
                               ▼
                          ┌──────────┐
                          │ UPLOADED │
                          └──────────┘
```

| State | Where the file is | Who acts next |
|---|---|---|
| IDLE | `_Raw/` (nothing new) | waiting |
| INSPECTING | in memory | agent |
| REJECTED | `_Rejected/` + `FIX_*.md` | Builder |
| SCORED | `_Raw/` | agent |
| DUPLICATE | `_Rejected/` (dedupe note) | Builder |
| QUEUED | `_Processed/`, publishAt set | YouTube |
| HELD | `_Raw/`, untouched | agent (next run) |
| UPLOADED | `_Processed/` | nobody |

---

# 4. Choosing What To Upload

When a channel has several scored videos and one slot, the agent ranks:

```
1. quality_score          desc     ← the gate already applied
2. topic freshness        desc     ← never repeat a theme
3. narrative fit          desc     ← prerequisites first
4. file age               asc      ← oldest unwatched first
5. format match           —        ← slot A = long, B/C = shorts
```

## 4.1 The narrative fit rule

If video B is a follow-up to video A ("part 2"), **A publishes first** even if
B scored higher. Publishing part 2 before part 1 confuses the audience and
wastes the better video.

The `.seo.md` declares this:

```markdown
## Series
Follows: Why_Banks_Hate_Cash_01
```

## 4.2 The format match rule

| Slot | Accepts |
|---|---|
| A (07:00 ET) | long-form only |
| B (12:00 ET) | short only |
| C (18:00 ET) | short only |

A long-form video waiting for slot A does not take a short's slot.

---

# 5. Pacing & Quota

## 5.1 Per-channel limits (hard)

```json
"max_uploads_per_run": 1,
"max_uploads_per_day": 2,
"min_hours_between_uploads": 6,
"rest_day": "sunday"
```

## 5.2 The quota ledger

Each channel is assigned a **cloud project**. The agent tracks units per
project per day.

```
project A  used 8,100 / 10,000  → 1 upload left
project B  used 3,300 / 10,000  → 3 uploads left
```

Before uploading, the agent checks:

```
units_used_today + 1650 <= 10000
```

If not, the video becomes **HELD** — not rejected. It uploads tomorrow.

## 5.3 Why HELD is not a punishment

A HELD video is good. The system is just busy. It stays in `_Raw/` untouched
and is retried automatically. **Nothing is lost.**

---

# 6. Publishing

## 6.1 The upload call

```
videos.insert
  privacyStatus: "private"
  publishAt:     "<next slot, ISO 8601 with offset>"
  title:         from .seo.md
  description:   from .seo.md + chapters
  tags:          from .seo.md
  categoryId:    from the channel brief
  madeForKids:   false
```

## 6.2 Why private + publishAt

A video uploaded as `public` publishes **immediately**, outside the slot. A
video uploaded as `private` with `publishAt` publishes **exactly at the slot**
on YouTube's servers — even if your phone is off.

**Every upload is private + scheduled. Always.**

## 6.3 The slot calculation

```
today = 2026-11-29 (Saturday)
rest_day = sunday

next_slot:
  if hour < 7   → today 07:00 ET
  if hour < 12  → today 12:00 ET
  if hour < 18  → today 18:00 ET
  else          → tomorrow 07:00 ET

if tomorrow is rest day → skip to the day after
```

**Never publish on a rest day.** The sequencer pushes to the next working day.

---

# 7. Handling Failures Per Channel

Every channel is isolated. This table is the whole error policy.

| Failure | Scope | Behaviour |
|---|---|---|
| Drive listing fails | one channel | skip channel, log, retry next run |
| Download fails | one video | retry ×2, then HOLD |
| ffmpeg fails | one video | HOLD (file may be corrupt, agent cannot fix) |
| Gemini quota | global | rotate key 1→2→3→4→5→6 |
| All Gemini keys dead | global | HOLD everything, write a REPLY note |
| Upload quota | one project | HOLD that project's channels |
| Token expired | one channel | skip channel, flag it in the report |
| Upload succeeds, ledger fails | critical | **ABORT the run** |
| Thumbnail fails | one video | log, continue (video keeps frame 0) |
| Drive move fails | one video | log, retry next run (it will re-inspect — dedupe stops re-upload) |

## 7.1 The abort rule

```
IF videos.insert succeeded AND ledger write failed → ABORT.
```

A missing ledger entry causes a **duplicate upload** on the next run, which is
a policy risk and wastes quota. Aborting is always safer.

---

# 8. The Daily Report

Written at 23:00 PKT, one section per channel.

```markdown
# YT BOOST — Daily Report — 2026-11-29

## Network
| Metric | Value |
|---|---|
| Channels active | 15 |
| Videos discovered | 112 |
| Passed inspection | 74 |
| Rejected | 38 |
| Published | 28 |
| Held | 8 |
| Buffer, median | 26 days |

## Per channel

### finance — ✅ healthy
| Videos | Score | Decision |
|---|---|---|
| Why_Banks_Hate_Cash_04.mp4 | 91 | ✅ published 07:00 ET |
| Budget_Apps_2026.mp4 | 74 | ❌ rejected |
| Cash_vs_Card_short.mp4 | 88 | ✅ published 12:00 ET |

Buffer: 31 long / 28 shorts = **30 days** ✅

### gaming — ⚠️ attention
| Videos | Score | Decision |
|---|---|---|
| Boss_Run_07.mp4 | 82 | ❌ rejected — 3rd time on thumbnail legibility |

Buffer: 12 long / 9 shorts = **11 days** ⚠️ RESTOCK REQUESTED

## Rejections by cause
| Cause | Count |
|---|---|
| thumbnail legibility | 11 |
| SFX above voice | 9 |
| dead air | 6 |
| pacing | 5 |
| other | 7 |

## Tomorrow's instructions
- gaming: rebuild thumbnails at 24px legibility, run Variant D (6+6)
- finance: follow "Why Banks Hate Cash" with the withdrawal-splitting video
```

## 8.1 Rejection cause aggregation

This is the most valuable part of the report. A pattern across channels is a
**systemic defect**, not a channel defect.

```
If "thumbnail legibility" is #1 for three channels in a row → fix the
thumbnail prompt in 08_THUMBNAIL_PSYCHOLOGY.md, not the channels.
```

---

# 9. What The Agent Tells Each Channel

Every night, each channel gets a one-line instruction in its own folder:

```
Finance_Raw/_TOMORROW.md
```

```markdown
# Tomorrow — 2026-11-30

PRIORITY: follow the cash series
TOPIC: How To Split A Withdrawal Without Flagging
AVOID: thumbnails with more than two elements
BUFFER: 30 days, no restock needed
```

The Builder reads this at STEP 2.5 (after notes, before research).

## 9.1 Why a file and not a chat message

The Builder is a Gemini chat. It cannot receive messages from the agent. The
**file is the channel** — everything the Builder needs to know arrives as a
document.

---

# 10. The Always-Running Loop

```
     ┌────────────────────────────────────────────┐
     │                                            │
     ▼                                            │
┌─────────┐   every 3h   ┌──────────┐             │
│  CRON   │─────────────▶│  RUN     │             │
└─────────┘              └────┬─────┘             │
                              │                    │
                    ┌─────────┴─────────┐          │
                    ▼                   ▼          │
            ┌──────────────┐    ┌─────────────┐    │
            │ YouTube OK   │    │  REPORT     │    │
            │ 28 published │    │ written     │    │
            └──────────────┘    └──────┬──────┘    │
                                       │           │
                                       └───────────┘
```

## 10.1 The schedule

| Time (PKT) | Job |
|---|---|
| Every 3 hours | **run** — discover, inspect, publish |
| 23:00 | **report** — daily summary + `REPLY.md` |
| 23:30 | **buffer check** — restock requests |
| 00:10 | **ledger commit** |

## 10.2 What "always running" actually means

You do not run anything. GitHub Actions runs on a cron. The loop continues
whether you are awake, asleep, or offline.

```
Your only job:   start the Builder chats each morning at 09:00
Everything else: automatic
```

---

# 11. Answering You

The agent never reads a chat. You write `_INBOX/COMMAND.md`; it answers in
`_OUTBOX/REPLY.md` within one run (≤ 3 hours).

## 11.1 What you can ask

| Ask | Example |
|---|---|
| status | "sab channels ka status batao" |
| performance | "kal ki views, CTR, subs" |
| fix a video | "Why_Banks_Hate_Cash_03 fix karo" |
| pause | "gaming kal band" |
| topic | "finance me is hafte sirf banking" |
| schedule | "slot 8 baje kar do" |
| buffer | "buffer kitna hai" |
| rejection reason | "gaming ko kya reject hua" |

## 11.2 Response time

| Priority | Response |
|---|---|
| `urgent` | next run (≤ 3 h) |
| `normal` | next run or nightly report |

## 11.3 What it will not do

```
✗ create a video
✗ edit a file
✗ upload a video that scored below 85
✗ publish on a rest day
✗ delete anything
```

---

# 12. The 15-Channel Dashboard

If you want a single view, the nightly report writes:

```
_OUTBOX/REPLY.md

## Network status
| Channel | State | Buffer | Today | 7-day views | Trend |
|---|---|---|---|---|---|
| finance | ✅ | 30d | 2 up | 28,410 | ↑ |
| gaming  | ⚠️ | 11d | 1 up 1 rej | 6,120 | ↓ |
| health  | ✅ | 32d | 2 up | 41,200 | ↑ |
| tech    | ✅ | 24d | 2 up | 19,840 | → |
| ...     |     |     |     |     |     |
```

One table. 15 rows. That is the entire operational picture.

---

# 13. The Operator's Daily Routine

```
MORNING
  09:00  paste the daily task into 15 chats (or use one scheduled reminder)
  09:05  check _OUTBOX/REPLY.md from last night
  09:10  fix anything flagged red

EVENING
  20:00  check the buffer table
  20:05  if any channel is under 20 days, send RESTOCK

WEEKLY
  Sunday  rest day, nothing publishes
  Monday  review the rejection-cause table
```

**Total time: under 10 minutes a day.**

---

# 14. Scaling From 1 To 15

```
WEEK 1   1 channel
         prove: produce → inspect → reject → fix → publish → report

WEEK 2   3 channels
         prove: isolation (one channel's failure does not touch others)

WEEK 3   5 channels
         prove: quota splitting across 2 projects

WEEK 4   10 channels
         prove: 4 projects, no quota collisions

WEEK 5+  15 channels
         steady state: 30 uploads/day, 5 projects
```

## 14.1 The gate before adding channels

```
[ ] the loop ran 5 consecutive days with zero manual intervention
[ ] at least 3 rejections produced FIX docs the Builder then fixed
[ ] ledger has no gaps
[ ] buffer is above 10 days
[ ] no channel is above 60% quota at 10:00
```

All five green → add the next batch.

---

# 15. Quick Reference

```
┌──────────────────────────────────────────────────────────────┐
│           CHANNEL MANAGEMENT — SAVE THIS                     │
├──────────────────────────────────────────────────────────────┤
│  LOOP         every 3h, automatic, no human needed           │
│  ISOLATION    one channel fails → 14 keep running            │
│  STATE        IDLE→INSPECTING→SCORED→QUEUED→UPLOADED          │
│  HELD         good video, busy system, retried automatically │
│  REJECTED     bad video, FIX doc, rebuilt by Builder         │
│  SLOTS        A 07:00 long · B 12:00 short · C 18:00 short   │
│  REST DAY     Sunday, no uploads, production continues       │
│  QUOTA        1,650 units/upload · 10,000/day/project        │
│  ABORT        upload ok + ledger fail → stop everything      │
│  YOUR JOB     09:00 paste · 09:05 read reply · 20:00 buffer  │
└──────────────────────────────────────────────────────────────┘
```
