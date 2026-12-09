# B — DAILY TASK MESSAGE (paste into every Builder chat, every day)

> **How to use:** once each day at your chosen time, paste the block below into
> each of the 15 channel chats. Only the first line changes per channel.

```
DAILY TASK — <CHANNEL_ID> — <YYYY-MM-DD>

PRODUCE
  1 long-form video   (6-15 min, 16:9, 1080p minimum)
  2 short videos      (30-58 sec, 9:16, 1080x1920)

QUALITY BAR
  Every video must pass the 18-point self-check in your system prompt.
  A delivered video that fails will be rejected by the Controller and will
  be logged against you in _CHANNEL_NOTES.md.

READ FIRST — in this exact order
  1. _SYSTEM_BRIEF.md                     — who this channel is
  2. _CHANNEL_NOTES.md                    — every logged mistake; do not repeat
  3. every FIX_<VideoName>.md             — per-video repairs, apply all
  4. _INBOX/COMMAND.md                    — my message; obey if it names you
  5. only then research

These files may have changed since your last run. Read the CURRENT contents,
not what you remember. New documents that appeared are part of your
instructions, not noise.

RESEARCH
  Use Google Trends and YouTube trending for this niche. Report the signals
  you used. A topic without demand evidence will not be accepted.

DO NOT
  • Do not read anything from another channel's folder or chat.
  • Do not use default or built-in sound effects.
  • Do not add background music or any instrument.
  • Do not deliver fewer than 3 files, and do not deliver 4.
  • Do not upload anywhere. Delivery is writing files to Drive.

DELIVER TO
  Drive › <CHANNEL_ID>_Raw/

  <VideoName>.mp4
  <VideoName>.jpg       1280x720, under 2 MB
  <VideoName>.seo.md    exact format from section 7 of your system prompt

All three files must share the identical base name.

FINISH WITH
  The response format from section 15 of your system prompt.
  Include the SELF-CHECK line and the NOTES FOR THE CONTROLLER line.
```

---

## Variations

### When you want a different output mix

```
PRODUCE
  1 long-form video (10-14 min) — no shorts today
```

or

```
PRODUCE
  4 shorts (30-58 sec each) — no long-form today
```

### When the Controller sent back a specific fix

```
DAILY TASK — <CHANNEL_ID> — <YYYY-MM-DD>

PRIORITY FIX
  The Controller rejected your last video. Read _CHANNEL_NOTES.md first.
  Today's videos must specifically prove you fixed:
    • <defect 1>
    • <defect 2>

PRODUCE
  1 long-form video   (6-15 min)
  2 shorts            (30-58 sec)

Everything else follows your system prompt unchanged.
```

### When you want a specific topic

```
DAILY TASK — <CHANNEL_ID> — <YYYY-MM-DD>

TOPIC LOCK
  Do not research or select a topic. Produce this one:
    LONG:  <topic>
    ANGLE: <angle>

PRODUCE
  1 long-form video   (6-15 min)
  1 short             derived from the long-form's central claim
                       (standalone — not a clip)

Everything else follows your system prompt unchanged.
```

### When output is too slow — reduce scope

```
DAILY TASK — <CHANNEL_ID> — <YYYY-MM-DD>

REDUCED SCOPE
  Produce 1 short video only (30-58 sec). Highest quality possible.
  No long-form today.

Everything else follows your system prompt unchanged.
```

---

## Timing

| What | When | Why |
|---|---|---|
| Paste daily message | 09:00 PKT | Builder has the whole day |
| Builder delivers | by ~14:00 PKT | 4-5 hours is realistic for 3 videos |
| Controller discovers | next cron (every 3h) | Picks up new files automatically |
| Controller uploads | at the fixed US slots | 17:00 / 22:00 / 04:00 PKT |

> 💡 You do **not** need to tell the Controller that files arrived. It scans
> Drive on its own every 3 hours.

---

## Tracking sheet (optional)

Keep one sheet so you know which chats were run:

| Date | finance | gaming | health | tech | history | ... |
|---|---|---|---|---|---|---|
| 2026-11-29 | ✅ | ✅ | ⬜ | ✅ | ⬜ | |

`✅` = message pasted and delivery confirmed
`⬜` = not run (no upload that day — that's fine, the schedule holds)

Missing a day is safe. The Controller's buffer means gaps don't create holes in
the publish schedule.
