# 04 — FIXED DOCUMENT NAMES

**Char naam. Bas. Inhe kabhi na badlein.**

---

# The Contract

| Name | Where | Written by | Read by |
|---|---|---|---|
| **`COMMAND.md`** | `_INBOX/` | **You** | Builder + Uploader |
| **`REPLY.md`** | `_OUTBOX/` | Uploader | **You** |
| **`FIX_<VideoName>.md`** | `<channel>_Rejected/` | Uploader | Builder |
| **`_SYSTEM_BRIEF.md`** | `<channel>_Raw/` | **You** | Builder |

Plus one standing-instruction file:

| Name | Where | Meaning |
|---|---|---|
| **`INSTRUCTIONS_FOR_AGENT.md`** | `_INBOX/` | Standing orders. Obeyed until replaced. |

---

# 1. `COMMAND.md` — you talk to the system

## Location
```
YT_Studio/_INBOX/COMMAND.md
```

## Format
```markdown
# COMMAND
Date: 2026-11-29T20:15:00Z
Channel: all
Priority: normal

<your message here>
```

| Field | Required | Meaning |
|---|---|---|
| `Date:` | ✅ | Orders commands; the newest wins |
| `Channel:` | ⬜ | `all` (default) or a channel id |
| `Priority:` | ⬜ | `normal` (default) or `urgent` |
| Body | ✅ | What you want |

## Example — ask for data
```markdown
# COMMAND
Date: 2026-11-29T20:15:00Z
Channel: all
Priority: normal

Mujhe kal ki har channel ki performance chahiye:
views, CTR, AVD, subs — aur kaunsi thumbnail best chali.

Reply me table banao.
```

## Example — fix a video
```markdown
# COMMAND
Date: 2026-11-29T20:15:00Z
Channel: finance
Priority: urgent

Why_Banks_Hate_Cash_03.mp4 ki jo galtiyan hain na,
woh usi video ke naam se document me likh do.
Builder ko bhi bata do ke wo fix kare.
```

## Example — pause a channel
```markdown
# COMMAND
Date: 2026-11-29T20:15:00Z
Channel: gaming
Priority: urgent

Gaming channel ke uploads kal tak band rakho.
Thumbnails off-brand aa rahi hain.
```

---

# 2. `INSTRUCTIONS_FOR_AGENT.md` — standing orders

## Location
```
YT_Studio/_INBOX/INSTRUCTIONS_FOR_AGENT.md
```

Unlike `COMMAND.md` (one-shot), this file stays in force **until you replace
it**. Both the Builder and the Uploader read it at STEP 5.

## Format
```markdown
# INSTRUCTIONS FOR AGENT
Version: 2
Updated: 2026-11-29T20:00:00Z
Applies to: all channels

## Upload rules
1. Never publish more than 1 long-form per channel per day.
2. Sunday is a rest day. No uploads.
3. Minimum score to publish is 85. Do not lower it.

## Content rules
4. No background music. No instruments. This is absolute.
5. Every video must be monetization-ready.
6. Thumbnails must be readable at phone size.

## Reporting
7. Write the daily summary to _OUTBOX/REPLY.md by 23:30 PKT.
8. Flag any channel with 3 consecutive days of declining views.

## Do not
9. Do not read another channel's folder to make decisions.
10. Do not publish before the inspector scores 85+.
```

Bump `Version:` every time you change it. Agents compare versions and
re-read on change.

---

# 3. `REPLY.md` — the system talks back

## Location
```
YT_Studio/_OUTBOX/REPLY.md
```

Always the latest reply. Older replies move to `_OUTBOX/archive/REPLY_<date>.md`.

## Format
```markdown
# REPLY
Re: COMMAND dated 2026-11-29T20:15:00Z
Answered: 2026-11-29T20:22:00Z
Channel: all

## Answer

<direct answer>

## Data

| Channel | Views 24h | CTR | AVD | Subs |
| --- | --- | --- | --- | --- |
| finance | 4,120 | 5.1% | 4:12 | +12 |
| gaming | 890 | 2.1% | 1:40 | -3 |

## Actions taken

- ✅ Report generated
- ✅ FIX document created for Why_Banks_Hate_Cash_03.mp4
- ⬜ Awaiting your approval on slot change
```

---

# 4. `FIX_<VideoName>.md` — per-video repair list

**The Uploader writes this automatically on every rejection.**

## Location
```
YT_Studio/<channel>_Rejected/
├── Why_Banks_Hate_Cash_03.mp4
├── Why_Banks_Hate_Cash_03.jpg
├── Why_Banks_Hate_Cash_03.seo.md
└── FIX_Why_Banks_Hate_Cash_03.mp4.md      ← this
```

## Naming rule
`FIX_` + the video's **exact base name including the extension** + `.md`

Video `Why_Banks_Hate_Cash_03.mp4` → `FIX_Why_Banks_Hate_Cash_03.mp4.md`

## Format
```markdown
# FIX — Why_Banks_Hate_Cash_03.mp4

| | |
| --- | --- |
| Channel | finance |
| Score | 72/100 (bar: 85) |
| Rejected | 2026-11-29T21:04:00Z |

## Blocking defects

### 1. `00:12` · AUDIO · CRITICAL
**Problem:** Cash-register SFX sits 5 dB above the voice.
**Fix:** Set the SFX to −20 dB, or raise the voice by 3 dB.
**Verify:** Voice must be at least 8 dB above everything else.

### 2. `03:22` · SOUND · CRITICAL
**Problem:** 0.8 second dead air at the transition.
**Fix:** Add a whoosh on the cut (`whoosh_light_01.wav`).
**Verify:** No dead air over 2 seconds anywhere.

## Minor defects

### 3. `01:47` · VISUAL · MINOR
**Problem:** "SAVINGS" card overflows the right edge for 2 frames.
**Fix:** Pull the card in by 40px. Safe area is 90%.

## What was good

- Hook is strong (first 3s)
- Narration matches the .seo.md
- Thumbnail is readable on a phone

## After fixing

1. Put the fixed video back in `Finance_Raw/`
2. **Keep the same file name** — `Why_Banks_Hate_Cash_03.mp4`
3. The Uploader re-inspects it automatically on the next run
4. A score of 85+ publishes it

> ⚠️ Changing the name makes the Uploader treat it as a NEW video, and the
> old fix document is orphaned. Keep the name.
```

---

# 5. `_SYSTEM_BRIEF.md` — channel constitution

## Location
```
YT_Studio/<channel>_Raw/_SYSTEM_BRIEF.md
```

One per channel. You fill it once. The Builder reads it before every video.

Template: `templates/_SYSTEM_BRIEF.md`

---

# 6. The Flow, In One Picture

```
         YOU                          SYSTEM
          │                              │
          │  COMMAND.md                  │
          │  → _INBOX/                   │
          │                              │
          │                              ├─ reads it
          │                              ├─ does the work
          │                              │
          │        REPLY.md  ←───────────┤ writes the answer
          │  reads in _OUTBOX/           │
          │                              │
          │                              ├─ video rejected
          │                              │
          │  FIX_<Video>.md ←────────────┤ writes the repair list
          │  (in _Rejected/)             │
          │                              │
          │                              └─ Builder fixes it next build
```

---

# 7. Naming Rules — Exact

| Thing | Exact | Wrong (ignored) |
|---|---|---|
| Command | `COMMAND.md` | `command.md`, `Command.md`, `COMMAND.txt` |
| Standing orders | `INSTRUCTIONS_FOR_AGENT.md` | `instructions.md`, `INSTRUCTION.md` |
| Reply | `REPLY.md` | `reply.md` |
| Fix | `FIX_MyVideo.mp4.md` | `FIX_myvideo.md`, `MyVideo_FIX.md` |
| Brief | `_SYSTEM_BRIEF.md` | `SYSTEM_BRIEF.md`, `system-brief.md` |
| Notes | `_CHANNEL_NOTES.md` | `CHANNEL_NOTES.md` |

**Mistakes are safe.** A wrong name is ignored with a warning; nothing breaks.

---

# 8. What Happens If A Name Is Wrong

| Situation | Behaviour |
|---|---|
| `command.md` (lowercase) | Ignored + warning |
| `COMMAND.txt` | Ignored (needs `.md`) |
| `COMMAND.md` without `Date:` | Accepted; file modified time used |
| `FIX_` name mismatch | Ignored; Uploader writes a new one |
| Two `COMMAND.md` files | Only `_INBOX/` is read |

---

# 9. Quick Reference Card

```
┌──────────────────────────────────────────────────┐
│            FIXED NAMES — SAVE THIS               │
├──────────────────────────────────────────────────┤
│                                                  │
│  YOU WRITE:                                      │
│    _INBOX/COMMAND.md                             │
│    _INBOX/INSTRUCTIONS_FOR_AGENT.md              │
│    <channel>_Raw/_SYSTEM_BRIEF.md                │
│                                                  │
│  SYSTEM WRITES:                                  │
│    _OUTBOX/REPLY.md                              │
│    <channel>_Rejected/FIX_<VideoName>.md         │
│    <channel>_Raw/_CHANNEL_NOTES.md               │
│    <channel>_Raw/<VideoName>.seo.md              │
│                                                  │
└──────────────────────────────────────────────────┘
```
