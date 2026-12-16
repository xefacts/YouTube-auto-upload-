# 02 — DAILY TASK MESSAGE

> **Paste this into every channel chat, every day at 09:00 PKT.**
> Only the date and channel id change.

---

## The Standard Message (copy this)

```
DAILY TASK — <CHANNEL_ID> — <YYYY-MM-DD>

PRODUCE TODAY
  4 long-form videos   (6-15 min, 16:9, 1920x1080 minimum)
  4 short videos       (30-58 sec, 9:16, 1080x1920)

WHY 4 + 4
  The Uploader publishes only 2 per day (1 long + 1 short).
  The other 6 go into the 30-day buffer.
  This is how we always stay 30 days ahead.

QUALITY BAR
  Every video must pass the 24-point self-check in your system prompt.
  A delivered video that fails is rejected by the Uploader and logged
  against you in _CHANNEL_NOTES.md. Do not deliver "almost".

READ FIRST — in this exact order
  1. _SYSTEM_BRIEF.md                    — who this channel is
  2. _CHANNEL_NOTES.md                   — every logged mistake; obey it
  3. every FIX_<VideoName>.md            — per-video repairs, apply all
  4. _INBOX/COMMAND.md                   — my message; obey if it names you
  5. _INBOX/INSTRUCTIONS_FOR_AGENT.md    — standing instructions

These files may have changed since your last run. Read the CURRENT
contents, not what you remember.

RESEARCH
  Use Google Trends and YouTube trending for this niche.
  Report the signals you used — a topic without demand evidence is rejected.

DO NOT
  • Read anything from another channel's folder or chat
  • Use default or built-in sound effects
  • Add background music or any instrument
  • Deliver fewer than 12 files (4 videos × 3 files)
  • Upload anywhere — delivery means writing files to Drive

DELIVER TO
  Drive › <CHANNEL_ID>_Raw/

  For each of the 8 videos:
    <VideoName>.mp4
    <VideoName>.jpg       1280x720, under 2 MB
    <VideoName>.seo.md    exact format from Section 8

  All three files of a video must share the identical base name.

THUMBNAIL RULE
  If a video's first frame is genuinely stronger than anything you could
  design, write THUMBNAIL NOTE in its .seo.md and skip the .jpg.
  The Uploader will use frame 0. This is allowed and encouraged when true.

FINISH WITH
  The response format from Section 16 of your system prompt.
  Include SELF-CHECK, COMMAND READ, and NOTES FOR THE UPLOADER.
```

---

# Day 0 — Branding Task (run once, before any video)

```
BRANDING TASK — <CHANNEL_ID> — <YYYY-MM-DD>

This is a one-time task. Run it before the first video, then never again
unless I ask.

PRODUCE A COMPLETE BRANDING PACK

1. CHANNEL NAME + HANDLE
   Give me 3 candidates. For each:
     - the channel name (2-4 words, 8-22 characters)
     - the handle @<name>
     - CHECK: does youtube.com/@<handle> return 404?
     - CHECK: any major channel already using it?
     - CHECK: any trademark conflict in this niche?
   If a handle is taken, that candidate is rejected. Do not add
   "Official" or a number to save a taken handle.
   Pick the strongest. Name 2 backups.

2. PROFILE PICTURE — 800x800 PNG
   One mark only (a letter, a symbol, a simple shape).
   Solid brand colour. All content inside the centre 640px circle.
   Must be identifiable at 24x24 px.
   Palette from _SYSTEM_BRIEF.md.

3. BANNER — 2560x1440 PNG
   EVERY element that matters must sit inside the centred
   1546x423 px safe area.
   Maximum 3 text elements: channel name, one promise line
   (max 8 words), schedule line.
   One abstract decorative element outside the safe area only.

4. DESCRIPTION — under 1000 characters, exactly this shape
   - what the channel does, and for whom (2 sentences)
   - what makes it different (2 sentences)
   - "New videos every day."
   - "Business enquiries: xefacts1@gmail.com"
   - 15-20 keywords
   THE EMAIL xefacts1@gmail.com MUST BE PRESENT. Not optional.

5. CHANNEL KEYWORDS — 15-20 real search phrases, under 500 chars total.

DELIVER TO
  Drive › <CHANNEL_ID>_Raw/_BRANDING/
    _BRAND.txt
    profile_800.png
    banner_2560x1440.png

_BRAND.txt must state the availability result for every candidate, and
confirm the exact pixel sizes, the safe area, and the email line.

Run the 22-point branding checklist from Section 17 of your system prompt.
Full specification: 13_CHANNEL_BRANDING.md.
```

---

# Variations You Will Need

## Variant A — Reduced scope (early days, one channel)

```
PRODUCE TODAY
  1 long-form video   (6-15 min)
  1 short video       (30-58 sec)

Quality over quantity today. Everything else follows your system prompt.
```

## Variant B — Priority fix day

```
DAILY TASK — <CHANNEL_ID> — <YYYY-MM-DD>

PRIORITY FIX
  The Uploader rejected your last video(s). Read _CHANNEL_NOTES.md and
  every FIX_*.md before anything else.

  Today's videos must specifically prove you fixed:
    • <defect 1>  (from FIX_<Video>.md)
    • <defect 2>

PRODUCE TODAY
  4 long-form videos
  4 short videos

Everything else follows your system prompt unchanged.
```

## Variant C — Topic lock

```
DAILY TASK — <CHANNEL_ID> — <YYYY-MM-DD>

TOPIC LOCK — do not research or select
  LONG 1: <topic> — angle: <angle>
  LONG 2: <topic> — angle: <angle>
  LONG 3: <topic> — angle: <angle>
  LONG 4: <topic> — angle: <angle>

PRODUCE TODAY
  4 long-form videos   (the four above)
  4 short videos       (each derived from one long's central claim,
                        standalone — never a clip)

Everything else follows your system prompt unchanged.
```

## Variant D — Restock after a holiday

```
DAILY TASK — <CHANNEL_ID> — <YYYY-MM-DD>

RESTOCK MODE
  Our buffer dropped below 30 days. Produce extra today.

PRODUCE TODAY
  6 long-form videos
  6 short videos

Prioritise quality over volume. If a video would score below 87, do not
deliver it — a rejected video costs more than a missing one.

Everything else follows your system prompt unchanged.
```

## Variant E — Shorts only

```
PRODUCE TODAY
  6 short videos   (30-58 sec each)
  No long-form today.

Everything else follows your system prompt unchanged.
```

---

# Timing

| Step | Time (PKT) | What |
|---|---|---|
| Paste message | **09:00** | All 15 chats |
| Research + write | 09:00-10:30 | Builder working |
| Render | 10:30-13:30 | Builder working |
| Self-inspect + fix | 13:30-14:00 | Builder rejects its own bad takes |
| Deliver to Drive | **~14:00** | 24 files land |
| Uploader discovers | next 3-hour cron | Automatic |

> 💡 You do **not** tell the Uploader anything. It scans Drive on its own.

---

# The Task Tracking Sheet

Keep one row per day so you know which chats ran.

| Date | finance | gaming | health | tech | history | sports | business | mystery |
|---|---|---|---|---|---|---|---|---|
| 2026-11-29 | ✅ | ✅ | ✅ | ⬜ | ✅ | ⬜ | ✅ | ✅ |
| 2026-11-30 | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |

`✅` = message pasted, 24 files confirmed
`⬜` = not run — safe, the buffer absorbs it

> Missing a day is fine. Missing two in a row means the buffer is shrinking;
> run Variant D on the third day.

---

# What The Builder Sends Back

```
CHANNEL: finance
DATE: 2026-11-29

DOCUMENTS READ
  brief=yes notes=yes fixes=2 command=no

RESEARCH
  Google Trends: "bank withdrawal limit" +38% (30d)
  YouTube trending in Education: 3 of top 10 were banking explainers
  Autocomplete: "why do banks report 10000"
  → demand is real, angle is not covered at the top

TOPICS CONSIDERED
  1. The $10k Reporting Rule         — high demand / medium competition — CHOSEN
  2. Why Banks Invest Your Deposits  — high / high — rejected, saturated
  3. How To Split A Withdrawal       — medium / low — CHOSEN (follow-up)
  ...

SELECTED
  LONG 1: The $10k Rule Nobody Explains    (9:12)
  LONG 2: How To Split A Withdrawal Legally (7:40)
  ...
  SHORT 1: The Number Banks Watch For      (0:44)
  ...

PRODUCED
  The_10k_Rule.mp4        184 MB
  The_10k_Rule.jpg        410 KB
  The_10k_Rule.seo.md       6 KB
  ...
  (24 files)

INSPECTION
  The_10k_Rule        91/100  — 0 blocking, 1 minor
  How_To_Split        88/100  — 0 blocking, 2 minor
  ...
  (one line per video)

DELIVERED
  8 triples → Finance_Raw/

SELF-CHECK: 24/24 passed
COMMAND READ: no applicable command this run.
FIXES APPLIED: FIX_Why_Banks_Hate_Cash_03.mp4.md — SFX re-levelled

NOTES FOR THE UPLOADER
  The_10k_Rule.jpg uses a new warm palette; flagging in case it clashes
  with the last three thumbnails.
```
