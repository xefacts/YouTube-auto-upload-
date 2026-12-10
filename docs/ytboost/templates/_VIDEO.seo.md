# _VIDEO.seo.md

> Template for `<VideoName>.seo.md`. Save beside the mp4 and jpg.
> All three files must share the identical base name.

---

# Video: `<working title>`

## Language

`English (US)`

## Format

`Long-form, 16:9, 1920x1080, <runtime>` — or — `Short, 9:16, 1080x1920, <runtime>`

## Voice-over (full script)

<The EXACT word-for-word narration. No stage directions. No [pause] tags.
No sound-effect notes. This is the reference the Uploader compares the audio
against — if the audio does not match, the video is rejected.>

## Loop map

| Time | Beat | Content |
|---|---|---|
| 0:00 | IGNITE | `<the opening line>` |
| 0:08 | LOOP A opens | `<the question>` |
| 0:45 | PARTIAL | `<60% answer>` |
| 1:20 | LOOP B opens | `<bigger question>` |
| ... | | |

## Sound design

- **Background music:** none (voice only)
- **Instruments:** none
- **Source:** `Sound_Effects/` only

### Movement map

| Movement | Time | Type | Palette |
|---|---|---|---|
| M1 | 0:00-0:45 | DISRUPT | `impact_low_01`, `riser_short_02` |
| M2 | 0:45-1:50 | REVEAL | `paper_rustle_01`, `stamp_01` |
| M3 | 1:50-3:10 | DEEPEN | `tone_low_01`, `thud_soft_02` |

### Cue list

| Time | File | Level | Purpose |
|---|---|---|---|
| 0:00 | `impact_low_01.wav` | -14 dB | ignite hit |
| 0:07 | `riser_short_02.wav` | -16 dB | into the loop |

### Silence map

| Time | Duration | Reason |
|---|---|---|
| 0:06 | 0.5s | before the loop question |

### Compliance

- Vocals only · No instruments · No music
- Integrated: -16.0 LUFS · True peak: -1.2 dBTP

## Series

- Follows: `<previous VideoName, or "none">`
- Next: `<next VideoName, or "none">`

## Target audience

`<country / region, age range, income level, what they care about>`

Example: `US, 28-45, middle income, worried about savings and bank fees`

## Key points for SEO

- `<point 1 — a specific claim the video actually makes>`
- `<point 2>`
- `<point 3>`
- `<point 4>`

## Topic keywords

`<6-12 real search phrases a viewer would type. Not hashtags.>`

Example: `bank withdrawal limit`, `why banks report 10000`,
`cash reporting rule`, `how to split a withdrawal`

## Chapters

```
00:00 <The Question Nobody Asks>
01:12 <Where Your Money Actually Goes>
02:44 <The $10k Line>
04:10 <What To Do Instead>
```

Rules: first chapter must be `00:00`. Every chapter at least 10 seconds.

## Thumbnail note

<Optional. DELETE this whole section if you are delivering a .jpg.>

`THUMBNAIL NOTE: first frame is stronger — reason: <one line>.`

## Inspector's final score

`<n>/100 — <PASS|FAIL>`

`Blocking: <n> · Major: <n> · Minor: <n>`

`<one-line summary of the inspection>`

---

# Checklist before saving this file

```
[ ] The loop map is present and the loops escalate
[ ] The voice-over section is the exact audio transcript
[ ] Every movement has its own palette of 2-4 sounds
[ ] Adjacent movements share 50% or less
[ ] No SFX used more than 4 times
[ ] Every SFX listed actually appears at the listed timestamp
[ ] All SFX names exist in Sound_Effects/
[ ] Chapters start at 00:00, all >= 10 seconds
[ ] Keywords are real search phrases
[ ] Either a .jpg is delivered OR the thumbnail note is present
[ ] Score is >= 85
```
