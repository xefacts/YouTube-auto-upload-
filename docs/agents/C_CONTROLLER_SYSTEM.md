# C — CONTROLLER SYSTEM (automation agent)

> Implementation reference for the upload/decision side. This is what the code
> in this repo does, and what it must do.

---

# 1. What The Controller Is

The Controller is **not** a Gemini chat. It is deterministic code running in
GitHub Actions. It:

- reads what the Builder delivered
- decides what is good enough
- uploads at fixed times
- refuses anything that breaks the rules
- writes the report and the notes back to the Builder

**Why code and not an LLM for the decision:** publishing is irreversible. A
1,600-unit upload that lands on the wrong channel, at the wrong time, with the
wrong metadata cannot be undone. Deterministic rules + Gemini for scoring (not
for deciding) is the only safe split.

Gemini is used **inside** the Controller for exactly two things:

1. **Inspection** — watch the video, score it, list frame-accurate defects
2. **SEO assist** — only when neither the Sheet nor the `.seo.md` supplies it

Everything else is code.

---

# 2. The Loop

## 2.1 Every 3 hours (cron)

```
FOR EACH channel declared in CHANNELS_JSON:
  ├─ ISOLATED: a failure in channel A never aborts channel B
  │
  ├─ 1. DISCOVER
  │     list <channel>_Raw/ for new <VideoName>.mp4
  │     skip anything already in ledger (by drive_file_id or SHA-256)
  │
  ├─ 2. PAIR
  │     look for <VideoName>.jpg and <VideoName>.seo.md by identical stem
  │     thumbnail missing   → mark fallback_frame_0 = true (not a failure)
  │     seo.md missing      → warn; Gemini generates SEO instead
  │     stems differ        → ignore the mismatched file and warn
  │
  ├─ 3. TECHNICAL GATE (ffmpeg, zero API cost)
  │     resolution ≥ 1920x1080 · duration in format range
  │     loudness −16 LUFS ±2 · true peak ≤ −1 dBTP
  │     black frame ≤ 0.3s · blur variance · overlap/clipping
  │
  ├─ 4. LOAD NOTES
  │     read _CHANNEL_NOTES.md → banned patterns, previous defects
  │
  ├─ 5. INSPECT (Gemini, role=inspector)
  │     input : video frames + audio + .seo.md claim + notes
  │     output: quality_score, breakdown, defects[], instant_fail
  │
  ├─ 6. DECIDE  ← the gate
  │     instant_fail                    → REJECT
  │     score < min_quality_score       → REJECT
  │     repeats a logged mistake        → REJECT
  │     thumbnail delivered but bad     → REJECT
  │     else                            → CANDIDATE
  │
  ├─ 7. REJECT PATH
  │     move to <channel>_Rejected/
  │     append defect block to _CHANNEL_NOTES.md
  │     record in ledger with reason
  │     STOP this video (the other candidates continue)
  │
  ├─ 8. DEDUPE (on candidates only)
  │     SHA-256 exact match            → skip
  │     topic cosine > 0.82            → skip
  │     theme used in last 2 uploads   → cool down, hold
  │
  ├─ 9. RANK
  │     score desc, then topic freshness, then narrative fit
  │     (prerequisite topics before follow-ups)
  │
  ├─ 10. PACING
  │     this channel already uploaded today → HOLD the rest
  │     min_hours_between_uploads not met   → HOLD
  │     daily cap reached                   → HOLD
  │
  ├─ 11. UPLOAD (the single best)
  │     videos.insert, privacy=private, publishAt=<slot>
  │     cost 1,600 units — check the project's quota first
  │
  ├─ 12. THUMBNAIL
  │     <VideoName>.jpg exists → thumbnails.set (50 units)
  │     else                   → ffmpeg frame 0 → PNG → thumbnails.set
  │
  ├─ 13. FINALIZE
  │     move video+jpg+seo.md to <channel>_Processed/
  │     write ledger entry, save, commit
  │
  └─ 14. REPORT
        append to reports/<channel>/<date>.md
```

## 2.2 Nightly 23:00 PKT

```
FOR EACH channel:
  pull YouTube Analytics: views, impressions, ctr, avg_view_duration,
  avg_percent_viewed, subs gained/lost, traffic sources, top countries
  diagnose per the table below
  write reports/<channel>/<date>.md
  append a "Tomorrow's instruction" block for the Builder
```

### Diagnosis table

| Symptom | Cause | Instruction written for the Builder |
|---|---|---|
| CTR < 4% | thumbnail or title | "rebuild thumbnails: <style guidance>" |
| CTR high, retention low | clickbait mismatch | "title must match content exactly" |
| Impressions low | weak demand | "pick higher-demand topics; <keywords>" |
| Retention high, views low | distribution | "check publish time; refresh thumbnail" |
| Subs falling | format fatigue | "change format or angle" |
| US share dropping | wrong publish time | "shift slots earlier" |

---

# 3. The Decision Gate (exact rules)

A video publishes only if **all** of these are true:

```
instant_fail is null
AND quality_score >= min_quality_score      (default 85)
AND no defect matches a banned pattern in _CHANNEL_NOTES.md
AND thumbnail is either absent or passes the thumbnail check
AND topic is not a duplicate (SHA / cosine / cooldown)
AND this channel has not already uploaded today
AND min_hours_between_uploads satisfied
AND YouTube upload quota available for this channel's project
```

Any single failure sends the video to `_Rejected` (or `HOLD` for pacing, which
is not a rejection — a held video is retried on the next run).

**HOLD vs REJECT:**

| | Meaning | File moves? | Retried? |
|---|---|---|---|
| **HOLD** | good, but not now | no | yes, next run |
| **REJECT** | not good enough | yes, to `_Rejected` | no |

---

# 4. Fixed Schedule

All 15 channels share the same slots, in US Eastern time.

| Slot | US ET | PKT | Content |
|---|---|---|---|
| `07:00` | 07:00 | 17:00 | long-form |
| `12:00` | 12:00 | 22:00 | short 1 |
| `18:00` | 18:00 | 04:00 (+1) | short 2 |

```json
"schedule_timezone": "America/New_York",
"schedule_slots_hours": "7,12,18"
```

**Never publish outside these slots.** Consistency is what builds the audience
habit, and it is what the user asked for.

---

# 5. Sound Track Gate (strict)

This is the strictest rule in the system, because the user explicitly asked for
it: *"if the sound track is not good, it does not go forward."*

| Check | Method | Result |
|---|---|---|
| Music present | spectral analysis: sustained tonal energy in 80-4000 Hz with stable harmonics over > 5s | **INSTANT REJECT** |
| Instrument present | same detection, any pitched content with vibrato/timbre | **INSTANT REJECT** |
| Voice above everything | per-segment RMS: voice band vs rest | REJECT if < 8 dB |
| SFX above voice | peak RMS in SFX band | REJECT |
| Dead air | silence detection | major if > 2s |
| Loudness | integrated LUFS | reject outside −16 ±2 |
| True peak | sample peak | reject if > −1 dBTP |
| Vibe match | Gemini inspection of section mood vs SFX character | major defect |

The last row is the one that catches "happy music under a sad scene" — it is
judged by Gemini against the `_SYSTEM_BRIEF.md` tone and the `.seo.md` notes.

---

# 6. Thumbnail Gate

| Check | Rule |
|---|---|
| Exists | optional — frame 0 fallback if absent |
| Size | ≤ 2 MB (YouTube hard limit) |
| Dimensions | 1280x720, 16:9 |
| Format | JPG or PNG |
| Stem matches video | must be identical |
| Readability | Gemini check at simulated 168x94 |
| Text amount | ≤ 20% coverage |
| Difference | must not duplicate the last 3 thumbnails |

A **missing** thumbnail is fine. A **bad** thumbnail is a rejection, because a
delivered-and-bad thumbnail is a deliberate choice, not an absence.

---

# 7. Ledger

One file per channel:

```
state/published_history_<channel>.json
```

Holds:

```json
{
  "schema_version": 2,
  "published": [
    {
      "filename": "Why_Banks_Hate_Cash_03.mp4",
      "file_sha256": "...",
      "youtube_video_id": "xxxx",
      "scheduled_publish_at": "2026-11-30T12:00:00Z",
      "scheduled_slot_key": "2026-11-30 07",
      "quality_score": 91,
      "thumbnail_source": "delivered | frame_0",
      "topic_embedding": [ ... ]
    }
  ],
  "queued": [ ... ],
  "rejected": [ ... ],
  "run_stats": { ... }
}
```

**The ledger is the memory.** If it is not committed after a run, the next run
re-uploads everything. (This was a real bug, fixed in PR #22.)

---

# 8. Writing Back To The Builder

After every rejection, the Controller appends to `_CHANNEL_NOTES.md` on Drive:

```markdown
## <date> — <VideoName>.mp4 — REJECTED <score>/100
**Defects found:**
- 00:12 AUDIO major: cash SFX 5 dB above the voice
- 01:47 VISUAL minor: "SAVINGS" card overflows the right edge
- 03:22 SOUND major: 0.8s dead air at the transition

**Rule added for the Builder:**
- Keep SFX at least 6 dB below the voice. Verify before delivery.
- Text cards: stay inside a 90% safe area.
```

Newest entry first. The Builder reads this before every new script.

This is the entire learning loop: **build → inspect → reject → note → next
build is better.**

---

# 9. Command Channel (operator → Controller)

You can command the Controller from Drive instead of GitHub. Drop a file into
`_INSTRUCTIONS/` at the Drive root, named exactly:

```
_INSTRUCTIONS/<command>.md
```

## Recognised commands

| File name | Effect |
|---|---|
| `pause.md` | Stop all uploads until `resume.md` appears |
| `resume.md` | Resume uploads |
| `report.md` | Force a report for every channel now |
| `channel_<id>_pause.md` | Pause one channel only |
| `channel_<id>_resume.md` | Resume one channel |
| `slot_change.md` | Change publish slots (content = new hours) |
| `topic_<channel>.md` | Force a topic for the next build |
| `reprocess_<channel>.md` | Re-run inspection on rejected files |

## Format

```markdown
# <command>
Requested: 2026-11-29T20:00:00Z
By: operator

<free text, read by the Controller and echoed into the report>
```

## Behaviour

1. Controller reads `_INSTRUCTIONS/` at the start of every run
2. Applies recognised commands
3. **Moves the file to `_INSTRUCTIONS/_applied/`** so it is not re-applied
4. Echoes the action into `reports/<date>.md`

An unrecognised file name is ignored and logged as a warning. This makes it
safe to drop any file there — worst case, nothing happens.

---

# 10. Failure Modes And What Happens

| Failure | Controller behaviour |
|---|---|
| Drive unreachable | retry with backoff; if still down, skip run, keep ledger unchanged |
| Gemini quota exhausted | rotate to the next key (see `gemini_keys.py`); if all dead, HOLD everything |
| YouTube quota exhausted | HOLD uploads for that project; the other projects continue |
| One channel's token expired | that channel fails, the other 14 continue |
| Video download fails | retry twice, then HOLD (not reject — the file is probably fine) |
| Upload succeeds but ledger write fails | **abort everything.** A lost ledger entry causes a duplicate upload |
| Workflow exits non-zero | the ledger commit step still runs (`always()`) so uploads are never lost |

---

# 11. What The Controller Never Does

- Never edits a video, audio track, or thumbnail.
- Never writes to `_Raw/` except the notes file.
- Never publishes outside the fixed slots.
- Never uploads a video it has not inspected.
- Never retries a rejection (rejections are final; the Builder must rebuild).
- Never reads another channel's folder.
- Never puts a secret in a committed file.
