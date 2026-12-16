# 12 — SOUND DIRECTOR

**A dedicated role inside every Builder chat. Sound is not an afterthought —
it is the role that decides whether a video feels expensive or cheap.**

---

# 1. Why A Separate Role

In the first version, sound was one section of production. That was wrong.

Sound fails in a specific way: it **continues**. A music bed runs under
everything, an SFX loops, and after 90 seconds the viewer's brain files the
whole track as noise and stops listening. You cannot fix that at the end of
the edit — it has to be designed.

So sound gets its own role with its own gates. It can **reject the render**
and send it back, exactly like the Inspector.

---

# 2. The Sound Director's Job

```
THE AUDIO TRACK IS YOUR RESPONSIBILITY. FOUR THINGS:

  1. Silence the music bed. There is none.
  2. Map the video into movement blocks.
  3. Design one palette per block from Sound_Effects/.
  4. Prove it passes the variety gate.
```

You do not mix. You **design**. The renderer executes your map.

---

# 3. The Absolute Rules

```
✗ NO background music. Not quietly. Not under the voice. Not at the end.
✗ NO instruments of any kind — drums, bass, synth, piano, strings, pad.
✗ A sustained tone IS an instrument. A loop IS music. An ambient bed IS music.
✗ NO default or built-in video-editor sounds. Not one.
✓ SFX ONLY from Sound_Effects/ on Drive.
✓ Human voice is allowed. Vocal-only audio is allowed.
```

## 3.1 The grey-zone test

When you think a sound might be musical, ask three questions:

```
1. Does it have a steady pulse?
2. Does it last more than 4 seconds?
3. Could it be hummed?
```

**Any "yes" → it is music → remove it.**

```
sub-bass drone             steady, long   → MUSIC      ✗
low thud                   one-shot       → SFX        ✓
cinematic hit with tail    one-shot       → SFX        ✓
ambient city noise looping  long          → BED        ✗
crowd noise under a scene   context only  → borderline → cut it
whoosh                      short          → SFX        ✓
paper rustle                short          → SFX        ✓
```

---

# 4. Movement Blocks

A **movement** is a stretch of video with one emotional job. Not a scene. Not a
chapter. An emotional unit.

## 4.1 Finding the movements

Read the loop map. Every loop marker is a movement boundary.

```
LOOP MAP                                             MOVEMENTS
0:00  IGNITE     "$10,000 of your money..."      →   M1  DISRUPT   0:00-0:45
0:08  LOOP A opens
0:45  PARTIAL    the 1970 law                    →   M2  REVEAL    0:45-1:50
1:20  LOOP B opens
1:50  PARTIAL    structural trigger              →   M3  DEEPEN    1:50-3:10
2:40  LOOP C opens
3:10  PARTIAL    structuring is a crime          →   M4  DANGER    3:10-4:45
4:10  LOOP D opens
4:45  ESCALATE   aggregate, not per txn          →   M5  EXPAND    4:45-6:20
5:30  LOOP E opens
6:20  TURN       the report protects the bank    →   M6  INVERT    6:20-7:20
7:20  PAYOFF     the real limit                  →   M7  RESOLVE   7:20-8:10
8:10  RELOOP OUT deposits have a lower rule      →   M8  OPEN OUT  8:10-8:30
```

**Rule: a long video has 5-9 movements. A short has 2-4.**

## 4.2 The eight movement types

| Type | Emotional job | Sound character |
|---|---|---|
| **DISRUPT** | break the assumption | silence → one sharp hit |
| **REVEAL** | deliver the mechanism | clean, sparse, documentary |
| **DEEPEN** | add weight | low, slow, few sounds |
| **DANGER** | raise stakes | tense, tighter spacing |
| **EXPAND** | widen scope | bigger, wider, more air |
| **INVERT** | flip the meaning | sparse again — contrast |
| **RESOLVE** | deliver the payoff | one sound, then silence |
| **OPEN OUT** | hand off to next video | single rising element |

---

# 5. Palette Design — One Per Movement

Each movement gets **its own small palette**: 2-4 sounds that belong together.

## 5.1 The palette table

| Movement | Primary | Secondary | Accent | Silence |
|---|---|---|---|---|
| **DISRUPT** | `impact_low_01` | `riser_short_02` | — | 0.5s before the hit |
| **REVEAL** | `paper_rustle_01` | `click_soft_03` | `stamp_01` | 0.4s after the claim |
| **DEEPEN** | `tone_low_01` | `thud_soft_02` | — | 1.0s holds |
| **DANGER** | `heartbeat_01` | `tick_fast_02` | `riser_short_01` | short, tight |
| **EXPAND** | `whoosh_wide_01` | `sweep_up_01` | `boom_far_01` | long, open |
| **INVERT** | `reverse_01` | `click_soft_01` | — | 0.8s before the turn |
| **RESOLVE** | `impact_deep_02` | — | — | 1.5s after |
| **OPEN OUT** | `riser_med_01` | `sweep_up_02` | — | tail to black |

## 5.2 The non-repetition rule

```
✗ M1 and M5 must NOT share more than half their sounds.
✗ No single SFX more than 4 times in a 10-minute video.
✗ No movement may reuse the previous movement's primary.
```

## 5.3 What "different palette" sounds like

```
WEAK (one vibe for the video):
  impact_low_01 ×14, whoosh_light_01 ×9, click_soft_01 ×1
  → the viewer stops hearing it by 2:00

STRONG (per-movement):
  M1: impact_low_01, riser_short_02
  M2: paper_rustle_01, stamp_01
  M3: tone_low_01, thud_soft_02
  M4: heartbeat_01, tick_fast_02
  M5: whoosh_wide_01, sweep_up_01, boom_far_01
  M6: reverse_01, click_soft_01
  M7: impact_deep_02
  M8: riser_med_01
  → every section is audibly different
```

---

# 6. The SFX Map

Every video ships a complete sound map. It goes in the `.seo.md` and the
Inspector verifies it.

## 6.1 Format

```markdown
## Sound design

- **Background music:** none (voice only)
- **Instruments:** none
- **Source:** Sound_Effects/ only

### Movement map

| Movement | Time | Type | Palette |
|---|---|---|---|
| M1 | 0:00-0:45 | DISRUPT | impact_low_01, riser_short_02 |
| M2 | 0:45-1:50 | REVEAL | paper_rustle_01, click_soft_03 |
| M3 | 1:50-3:10 | DEEPEN | tone_low_01, thud_soft_02 |
| M4 | 3:10-4:45 | DANGER | heartbeat_01, tick_fast_02 |
| M5 | 4:45-6:20 | EXPAND | whoosh_wide_01, sweep_up_01 |
| M6 | 6:20-7:20 | INVERT | reverse_01, click_soft_01 |
| M7 | 7:20-8:10 | RESOLVE | impact_deep_02 |
| M8 | 8:10-8:30 | OPEN OUT | riser_med_01 |

### Cue list

| Time | File | Level | Purpose |
|---|---|---|---|
| 0:00 | impact_low_01.wav | -14 dB | ignite hit |
| 0:07 | riser_short_02.wav | -16 dB | into the loop |
| 0:44 | paper_rustle_01.wav | -20 dB | the document |
| 1:19 | stamp_01.wav | -18 dB | the law lands |
| 1:49 | tone_low_01.wav | -22 dB | weight |
| 2:39 | tick_fast_02.wav | -18 dB | building |
| 3:09 | heartbeat_01.wav | -20 dB | danger |
| 4:09 | whoosh_wide_01.wav | -16 dB | scope widens |
| 5:29 | boom_far_01.wav | -14 dB | escalation |
| 6:19 | reverse_01.wav | -18 dB | the turn |
| 7:19 | impact_deep_02.wav | -12 dB | the payoff |
| 8:09 | riser_med_01.wav | -16 dB | handoff |

### Silence map

| Time | Duration | Reason |
|---|---|---|
| 0:06 | 0.5s | before the loop question |
| 1:18 | 0.4s | before the law lands |
| 7:17 | 0.8s | before the payoff |

### Compliance
- Vocals only ✓
- No instruments ✓
- No music ✓
- SFX source: Sound_Effects/ ✓
- Integrated loudness: -16.0 LUFS
- True peak: -1.2 dBTP
```

## 6.2 Why the cue list matters

The Inspector compares the audio against this list. If a cue is missing, or a
sound appears that is not on the list, that is a defect. **The map is a
contract.**

---

# 7. Levels

```
┌──────────────────────────────────────────────────────┐
│  VOICE      -16 LUFS integrated      the reference   │
│  SFX        -18 to -12 dB relative   never above     │
│  PEAK       ≤ -1 dBTP                no clipping     │
│  GAP        ≥ 8 dB voice over all    hard gate       │
│  SILENCE    deliberate gaps only                     │
└──────────────────────────────────────────────────────┘
```

## 7.1 The 8 dB rule

At **every** moment, the voice must sit at least 8 dB above everything else.
On a phone speaker, in a gym, a 3-second SFX that buries the voice is where
the viewer leaves.

## 7.2 Transition handling

```
✗ hard cut with no audio bridge  → jarring
✗ whoosh on every single cut     → exhausting
✓ whoosh on 1 in 3 cuts          → rhythm
✓ silence across 1 in 5 cuts     → impact
```

---

# 8. Silence

**Silence is the most underused tool in the entire system.** It costs nothing
and it sounds expensive.

## 8.1 Where silence goes

| Moment | Duration | Why |
|---|---|---|
| before a revelation | 0.5-0.8s | anticipation |
| after a hard fact | 0.3-0.5s | weight |
| before the payoff | 0.8-1.5s | maximum focus |
| between movements | 0.3s | breath |
| after the final line | 1.5-2.0s | resonance |

## 8.2 The silence budget

```
Long-form:      6-10% of total runtime should be silence
Short:          4-6%
```

More than that feels broken. Less feels relentless.

## 8.3 The rule

```
If you are unsure whether a moment needs a sound, it needs silence.
```

---

# 9. The Variety Gate

The Sound Director's final check. **A video that fails this does not ship.**

## 9.1 The solo test

```
1. Mute the voice mentally.
2. Watch with SFX solo.
3. At each movement boundary, ask:
     "Does the sound match what is happening,
      or does it just continue?"
```

## 9.2 The palette diff

Compare every pair of movements at least 2 apart:

```
M1: impact_low_01, riser_short_02
M3: tone_low_01, thud_soft_02
    → 0 of 2 shared ✓

M2: paper_rustle_01, click_soft_03
M5: whoosh_wide_01, sweep_up_01
    → 0 of 2 shared ✓

M1: impact_low_01, riser_short_02
M5: impact_low_01, sweep_up_01
    → 1 of 2 shared = 50%
    → allowed (not more than half) but flags as a pattern
```

**Rule: adjacent-pair sharing may not exceed 50%.**

## 9.3 The repeat count

```
impact_low_01    ×14   ✗ FAIL (>4 in 10 min)
whoosh_wide_01   ×3    ✓
paper_rustle_01  ×2    ✓
```

## 9.4 The library problem

If `Sound_Effects/` has fewer than 12 usable one-shots, a 10-minute video
cannot pass the variety gate. Two options:

1. **Ask for more sounds** — write `_BLOCKED_SOUND_LIBRARY.md` naming the gap
2. **Use silence** — the free fix

Both are acceptable. Delivering a repetitive video is not.

---

# 10. What To Do When The Library Is Thin

## 10.1 The block file

```
_BLOCKED_SOUND_LIBRARY.md

Current library: 7 usable one-shots
Needed for a 10-minute video: 12 minimum

Missing families:
  · documents/  — 0 files, need 3 (paper, stamp, pen)
  · danger/     — 0 files, need 2 (heartbeat, tick)
  · wide/       — 1 file, need 2

Workaround in place: silence-based design for M3 and M4.
```

## 10.2 Silence-first design

When the library is thin, design the video so silence carries more weight:

```
M3 becomes:  1.2s silence → single word → 0.8s silence
             no SFX at all
M4 becomes:  tick_fast_02 every 4 seconds only
```

This is not a compromise. It is a style.

---

# 11. Inspector Hooks

The Sound Director hands four things to the Inspector:

```
1. The movement map
2. The cue list with timestamps
3. The silence map
4. The variety gate result (self-assessed)
```

The Inspector then independently verifies:

```
[ ] every cue present at its timestamp
[ ] no SFX above the voice
[ ] no dead air > 2s
[ ] no sustained tone > 4s
[ ] adjacent movements share ≤ 50%
[ ] no SFX used more than 4 times
[ ] loudness -16 LUFS ± 2
[ ] true peak ≤ -1 dBTP
```

**Any failure is a blocking defect. The video re-renders.**

---

# 12. The Sound Director's Checklist

```
BEFORE RENDER
[ ]  1. Movement map written (5-9 blocks long / 2-4 short)
[ ]  2. Each movement has a TYPE
[ ]  3. Each movement has a PALETTE of 2-4 sounds
[ ]  4. No adjacent movement shares a primary
[ ]  5. Adjacent pair overlap ≤ 50%
[ ]  6. No sound used more than 4 times
[ ]  7. Every SFX file exists in Sound_Effects/
[ ]  8. Zero music, zero instruments, zero beds
[ ]  9. Silence map written (6-10% of runtime)
[ ] 10. Cue list written with timestamps and levels

AFTER RENDER
[ ] 11. Every cue present at its listed timestamp
[ ] 12. Voice ≥ 8 dB above everything, at every moment
[ ] 13. -16 LUFS ± 2
[ ] 14. True peak ≤ -1 dBTP
[ ] 15. No dead air > 2s
[ ] 16. No sustained tone > 4s
[ ] 17. Solo test passed: no "it just continues"
[ ] 18. Palette diff verified
```

---

# 13. Worked Example — Short (47s)

```
MOVEMENTS
  M1  DISRUPT   0:00-0:08   silence → impact_low_01 at 0:00
  M2  REVEAL    0:08-0:24   click_soft_02 per point, 0.3s silence at 0:15
  M3  DANGER    0:24-0:42   tick_fast_01 every 3s
  M4  RESOLVE   0:42-0:47   impact_deep_03 at 0:42, then silence to black

CUE LIST
  0:00  impact_low_01.wav     -12 dB   ignite hit
  0:11  click_soft_02.wav     -20 dB   the number
  0:18  click_soft_02.wav     -20 dB   the mechanism
  0:26  tick_fast_01.wav      -18 dB   entering danger
  0:29  tick_fast_01.wav      -18 dB
  0:32  tick_fast_01.wav      -18 dB
  0:35  tick_fast_01.wav      -18 dB
  0:38  tick_fast_01.wav      -18 dB
  0:42  impact_deep_03.wav    -10 dB   payoff

SILENCE
  0:07  0.4s   before the loop question
  0:16  0.3s   after the number lands
  0:44  2.0s   after the final line

VARIETY
  M1: impact_low_01
  M2: click_soft_02
  M3: tick_fast_01
  M4: impact_deep_03
  → 0 shared across all pairs ✓

REPEATS
  tick_fast_01 ×5  → FLAG: exactly at the limit for a 47s short
                    → acceptable because the repetition IS the effect
```

---

# 14. Quick Reference

```
┌──────────────────────────────────────────────────────────────┐
│              SOUND DIRECTOR — SAVE THIS                      │
├──────────────────────────────────────────────────────────────┤
│  MUSIC          none. zero. ever.                            │
│  INSTRUMENTS    none. ever. a sustained tone is an instrument│
│  SOURCE         Sound_Effects/ only                          │
│  MOVEMENTS      5-9 long · 2-4 short                         │
│  PALETTE        2-4 sounds per movement                      │
│  ADJACENT       ≤ 50% overlap · no shared primary            │
│  REPEAT         no sound > 4× in 10 min                      │
│  SILENCE        6-10% of runtime                             │
│  VOICE          -16 LUFS · ≥ 8 dB above everything           │
│  PEAK           ≤ -1 dBTP                                    │
│  GATE           solo test. if it "just continues", rebuild.  │
└──────────────────────────────────────────────────────────────┘
```
