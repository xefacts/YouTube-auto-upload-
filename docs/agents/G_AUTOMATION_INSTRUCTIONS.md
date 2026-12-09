# G — AUTOMATION INSTRUCTIONS (you → Controller)

> **This is how you command the system without opening GitHub.**
> Drop a file into `_INSTRUCTIONS/` at the Drive root. The Controller reads it
> on its next run, applies it, and moves the file to `_INSTRUCTIONS/_applied/`.

---

# 1. Setup

Create one folder at your Drive root:

```
_INSTRUCTIONS/
├── _applied/          ← the Controller moves handled files here
├── pause.md           ← your command files live here
└── ...
```

Share it with the same service account that owns the channel folders, with
**Editor** access (the Controller must be able to move files out).

---

# 2. The Command File Format

Every command is one Markdown file. The **filename** is the command. The
**content** is context.

```markdown
# pause
Requested: 2026-11-29T20:15:00Z

Pausing everything while I re-shoot the finance batch.
Resume when I drop resume.md.
```

| Part | Rule |
|---|---|
| Filename | exactly one of the names in the table below, `.md` |
| First heading | repeat the command name, for human readers |
| `Requested:` | ISO timestamp — the Controller uses it to order commands |
| Body | free text, copied into the daily report |

**Safety:** a file with an unrecognised name is ignored and logged as a
warning. Nothing breaks. You cannot accidentally command something destructive
with a typo.

---

# 3. Command Reference

## 3.1 Pause / resume

| Filename | Effect |
|---|---|
| `pause.md` | Stop **all** uploads. Discovery and inspection continue. |
| `resume.md` | Resume uploads |
| `channel_finance_pause.md` | Pause one channel only |
| `channel_finance_resume.md` | Resume one channel |

```markdown
# channel_gaming_pause
Requested: 2026-11-29T20:15:00Z

Gaming thumbnails are off-brand this week. Hold uploads until I say so.
```

Paused uploads are **HOLD**, not reject. Videos stay in `_Raw` and are picked
up the moment you resume.

---

## 3.2 Reports

| Filename | Effect |
|---|---|
| `report.md` | Force a fresh report for every channel right now |
| `report_finance.md` | Force a report for one channel |
| `summary_week.md` | 7-day roll-up across all channels |

```markdown
# summary_week
Requested: 2026-11-29T20:15:00Z

Include CTR by thumbnail style so I can see which design is winning.
```

---

## 3.3 Schedule changes

| Filename | Effect |
|---|---|
| `slot_change.md` | Change the publish hours for all channels |
| `channel_finance_slot_change.md` | Change one channel's hours |

```markdown
# slot_change
Requested: 2026-11-29T20:15:00Z

New hours (US Eastern): 08,13,19
Reason: testing whether an 08:00 ET long-form gets higher AVD.
```

Content is parsed for a comma-separated list of hours in 0-23. If the parse
fails, the Controller logs a warning and leaves the schedule unchanged.

---

## 3.4 Topic control

| Filename | Effect |
|---|---|
| `topic_finance.md` | Force the next finance build onto one topic |
| `block_topic_finance.md` | Ban a topic across the channel |

```markdown
# topic_finance
Requested: 2026-11-29T20:15:00Z

LONG: The $10k Bank Reporting Rule
ANGLE: what actually happens when you withdraw $10,000
```

The Controller copies this into the Builder's daily message under "TOPIC LOCK"
and appends a note so the Builder does not research a different one.

---

## 3.5 Reprocessing

| Filename | Effect |
|---|---|
| `reprocess_finance.md` | Re-inspect every rejected finance file |
| `reprocess_all.md` | Re-inspect every rejected file on the network |

```markdown
# reprocess_finance
Requested: 2026-11-29T20:15:00Z

I fixed the SFX levels in three videos. Re-inspect them and un-reject
anything that now scores 85+.
```

Re-inspection **can** flunk a file that was previously held and now scores
worse — the gate is always applied fresh.

---

## 3.6 Emergency

| Filename | Effect |
|---|---|
| `stop_all.md` | Halt the Controller entirely. It will not even inspect. |
| `override_reject.md` | Publish one specific file despite a rejection |

```markdown
# override_reject
Requested: 2026-11-29T20:15:00Z

File: Why_Banks_Hate_Cash_03.mp4
Channel: finance
Reason: the inspector flagged dead air at 03:22 but the pause is intentional
        and I have listened to it three times.

I accept full responsibility for this upload.
```

`override_reject.md` requires all three fields: `File:`, `Channel:`, `Reason:`.
Without them it is ignored. The override is logged permanently in the report
and in the ledger with `"overridden_by_operator": true`.

> ⚠️ This is the only way a rejected video reaches YouTube. Use it rarely.

---

# 4. What The Controller Reports Back

Every applied command is echoed into `reports/<date>.md`:

```markdown
## Operator commands applied

| File | Command | Action | Result |
|---|---|---|---|
| `pause.md` | pause | uploads halted | ✅ |
| `channel_gaming_pause.md` | channel pause | gaming only | ✅ |
| `slot_chage.md` | slot_change | — | ⚠️ unrecognised filename |
```

---

# 5. Quick Reply Commands (short, phone-friendly)

For when you are on your phone and do not want to type a full document. Create
the file, put one line inside.

| File | One line inside |
|---|---|
| `pause.md` | `pause` |
| `resume.md` | `resume` |
| `report.md` | `report all` |
| `channel_finance_pause.md` | `pause finance` |

The Controller reads the body if present, otherwise uses the filename.

---

# 6. Error Handling

| Situation | Behaviour |
|---|---|
| Unreadable file | logged as warning, file left in place |
| Unknown filename | logged as warning, moved to `_applied/` |
| `override_reject.md` missing fields | ignored, logged as error |
| Two conflicting commands | the later `Requested:` timestamp wins |
| Drive write fails on move | retried 3x, then the file stays and is re-applied next run (commands are idempotent) |

---

# 7. Idempotency

Every command is written to be safe to apply twice:

| Command | Applied twice |
|---|---|
| `pause` | still paused |
| `resume` | still running |
| `report` | extra report written (harmless) |
| `slot_change` | same slots set |
| `override_reject` | the second run finds the video already published and skips |

This is why the Controller can retry a failed move without risk.
