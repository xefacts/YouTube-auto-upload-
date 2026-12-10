# 07 — SOUND DESIGN

**No music. No instruments. Per-movement design. This is the highest-leverage
quality decision in the entire system.**

---

# 1. The Rule

```
NO BACKGROUND MUSIC. NO INSTRUMENTS. EVER.
SFX ONLY FROM Sound_Effects/. NO DEFAULTS.
```

## 1.1 Why this is a hard rule

**Islamic compliance.** Instrumental music is not permitted. This is not a
preference and cannot be overridden by a command.

**Quality.** A single music bed running under a 10-minute video is the #1
reason AI-made videos feel cheap. The viewer's brain stops registering the
audio after 90 seconds, and everything feels the same.

Removing music forces per-moment sound design — which is what professional
documentaries actually do.

## 1.2 What is allowed

| Layer | Contents |
|---|---|
| **Voice** | Narration. Always dominant. |
| **SFX** | Impacts, whooshes, risers, paper, clicks, ticks, sub hits |
| **Silence** | Deliberate. 0.4-0.8s before a key claim. |
| **Vocal** | Human voice only, no instruments. |

## 1.3 What is banned

```
✗ Any music track, bed, drone, pad, or loop
✗ Any instrument: drums, piano, guitar, strings, synth, bass
✗ Singing with instrumental backing
✗ Default/built-in SFX from the video editor
✗ Royalty-free music libraries
✗ "Just a quiet ambience under the voice"
```

> ⚠️ A sub-bass drone **is** an instrument. A looping ambience **is** music.
> If you have to ask, remove it.

---

# 2. The Three-Layer Model

```
┌─────────────────────────────────────────────┐
│  LAYER 1 — VOICE                            │
│  the narration · always loudest             │
│  −16 LUFS integrated                        │
├─────────────────────────────────────────────┤
│  LAYER 2 — SFX                              │
│  from Sound_Effects/ only                   │
│  −18 to −12 dB relative · never above voice │
├─────────────────────────────────────────────┤
│  LAYER 3 — SILENCE                          │
│  deliberate · the most underused tool       │
│  0.4-0.8s before a revelation               │
└─────────────────────────────────────────────┘
```

## 2.1 Levels

| Element | Level | Note |
|---|---|---|
| Voice | −16 LUFS integrated | the reference |
| SFX | −18 to −12 dB relative | never above the voice |
| True peak | ≤ −1 dBTP | no clipping |
| Voice vs everything | ≥ 8 dB gap | hard gate |
| Silence | −∞ | deliberate gaps only |

## 2.2 The 8 dB rule

At every moment of the video, the voice must sit at least **8 dB above every
other element**.

The Inspector measures this per segment. A single segment where an SFX
overpowers the voice is a **major defect** — because on a phone speaker, at
the gym, that 3 seconds is where the viewer leaves.

---

# 3. The Per-Movement Decision Table

**Match the moment, not the mood.** This is the core teaching.

Before placing any sound, identify what is happening on screen. Then:

| On screen | SFX | Silence | Why |
|---|---|---|---|
| A revelation or twist | riser, then impact | 0.5s before | anticipation → release |
| A hard fact lands | low thud | 0.3s after | weight |
| A document or evidence | paper rustle | — | authenticity |
| A scene transition | whoosh | — | momentum |
| A point being explained | soft click per point | — | rhythm |
| An emotional low beat | one low tone | 1s hold | space |
| A fast list being read | rapid clicks, even | — | pace |
| A number appearing | tick or pop | — | attention |
| A question being asked | reverse whoosh | 0.4s after | openness |

**If a moment is not in the table:** choose the closest match and justify it
in the SEO pack. Never invent a new vibe.

---

# 4. The Variety Rule

This is where past videos failed.

## 4.1 The rule

```
Section 1 and Section 4 must not share more than half their SFX.
Open with at most 3 distinct sounds.
Do not front-load the library.
```

## 4.2 Why

A video that uses `impact_low_02` for the first reveal, then again at 4:00,
then again at 7:30, trains the viewer to ignore it. By the third time it has
zero emotional effect.

Professional sound design uses **different sounds for different emotional
beats**. A reveal sounds different from a threat, which sounds different from
a resolution.

## 4.3 The distribution test

Count how many times each SFX is used:

```
impact_low_02.wav    ×14   ← overused, replace 8 of them
whoosh_light_01.wav  ×9
paper_rustle_03.wav  ×2
click_soft_04.wav    ×1
```

**Rule: no single SFX more than 4 times in a 10-minute video.** If you need
more rhythm than that, use silence and cuts instead.

## 4.4 The library size problem

If `Sound_Effects/` has only 6 usable sounds, you cannot design 10 minutes
without repetition. Two solutions:

1. **Add sounds** — 20-40 high-quality one-shots is the minimum for a
   10-minute video.
2. **Use silence** — the cheapest fix. More silence means less repetition.

> 💡 Silence costs nothing and sounds expensive. A closing line delivered
> over 2 seconds of nothing is more powerful than any SFX.

---

# 5. The Vibe Test

**Run this before delivery. No exceptions.**

## 5.1 Procedure

```
1. Mute the narration mentally.
2. Watch the video with SFX solo.
3. At each section boundary, ask:
      "Does the sound match what is happening here,
       or does it just continue?"
```

## 5.2 Interpreting the answer

| Answer | Verdict |
|---|---|
| "It matches — the reveal has a riser" | ✅ pass |
| "It's the same thing throughout" | ❌ fails the variety rule |
| "It's quieter here" | 🟡 acceptable only if deliberate |
| "I can't tell what's happening" | ❌ redesign |

## 5.3 Common failures

| Failure | Symptom | Fix |
|---|---|---|
| **Palette lock** | same 3 sounds all video | distribute across library |
| **Front-loading** | everything happens in 0:00-1:00 | save the best for the payoff |
| **SFX over voice** | viewer loses words | drop SFX 6 dB |
| **No silence** | exhausting to watch | add 0.5s before key lines |
| **Constant low hum** | feels cheap | remove it — it's a bed |

> The Uploader rejects "same vibe throughout" as a **major** defect. It is the
> single most common quality failure and the hardest to fix after render.

---

# 6. SFX Library Requirements

## 6.1 Folder structure

```
Sound_Effects/
├── impacts/        low thud, deep boom, sub hit, punch
├── transitions/    whoosh, swish, riser, reverse, sweep
├── documents/      paper rustle, page turn, stamp, pen
└── ui/             click, tick, pop, notification, beep
```

## 6.2 Minimum library size

| Video length | Distinct SFX needed |
|---|---|
| Short (< 60s) | 4-6 |
| Long 6-10 min | 12-20 |
| Long 10-15 min | 20-30 |

## 6.3 Quality requirements

| Requirement | Detail |
|---|---|
| Format | WAV, 48 kHz, 24-bit preferred |
| Type | one-shots only — no loops, no beds |
| Filename | `impact_low_02.wav` — descriptive and numbered |
| Duration | impacts 0.5-2s, transitions 0.8-3s |
| Mastering | normalised, no clipping, no long tails |

## 6.4 What does NOT belong in this folder

```
✗ music loops ✗ drum beats ✗ ambient beds ✗ drones
✗ vocal clips ✗ copyrighted effects ✗ sound packs with instruments inside
```

If you are unsure whether a file is musical, it does not go in.

---

# 7. Implementation

## 7.1 The SFX map in the SEO pack

Every video must list its SFX with timestamps:

```markdown
## Sound design
- Background music: none (voice only)
- SFX used:
  - impact_low_02.wav @ 00:31
  - whoosh_light_01.wav @ 01:12
  - paper_rustle_03.wav @ 01:47
  - riser_short_03.wav @ 02:44
  - click_soft_04.wav @ 03:15
- Compliance: vocals-only, no instruments
```

The Inspector verifies that these sounds **actually appear** at those
timestamps. A mismatch is a defect.

## 7.2 The ffmpeg check

The Uploader's technical gate runs:

```bash
# Integrated loudness
ffmpeg -i video.mp4 -af loudnorm=print_format=json -f null -
# → input_i should be ≈ -16.0

# True peak
# → input_tp should be ≤ -1.0

# Silence detection (dead air > 2s)
ffmpeg -i video.mp4 -af silencedetect=noise=-40dB:d=2 -f null -

# Music detection (sustained tonal energy)
# → spectral analysis: stable harmonics lasting > 5s = music present
```

If music is detected, the video is an **instant reject**. No score, no repair.

---

# 8. Teaching This To The Builder

The Builder chat must understand *why*, not just *what*. Include this in its
system prompt (already in Section 7.2 of `01_BUILDER_SYSTEM_PROMPT.md`):

```
Before placing any SFX, identify what is on screen.
Use the decision table. Do not pick a "vibe" for the whole video.
Run the vibe test before delivery.
If the sound just continues, redo it.
```

## 8.1 The one-sentence version

> **"Different moments get different sounds, and the voice always wins."**

If a Builder chat understands only that one sentence, it will pass the gate.

---

# 9. Quick Reference

```
┌──────────────────────────────────────────────────────────┐
│                 SOUND — SAVE THIS                        │
├──────────────────────────────────────────────────────────┤
│  MUSIC          none. zero. ever.                        │
│  INSTRUMENTS    none. ever.                              │
│  SFX            Sound_Effects/ only, no defaults         │
│  VOICE          −16 LUFS, ≥8 dB above everything         │
│  SFX LEVEL      −18 to −12 dB relative                   │
│  TRUE PEAK      ≤ −1 dBTP                                │
│  SILENCE        0.4-0.8s before revelations              │
│  VARIETY        section 1 ≠ section 4                    │
│  MAX REPEAT     no SFX more than 4× in 10 min            │
│  VIBE TEST      run it. every time.                      │
└──────────────────────────────────────────────────────────┘
```
