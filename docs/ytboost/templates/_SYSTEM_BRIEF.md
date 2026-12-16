# _SYSTEM_BRIEF.md

> Fill this once per channel. Save to `<Channel>_Raw/_SYSTEM_BRIEF.md`.
> The Builder reads it before every video. It is the channel's constitution.

---

# Channel Identity

| Field | Value |
| --- | --- |
| Channel ID | `<channel_id>` |
| Channel name | `<Display Name>` |
| Handle | `@<handle>` |
| Niche | `<e.g. personal finance for beginners>` |
| Language | `English (US)` |
| Target audience | `<country, age, income level>` |
| Upload cadence | 1 long + 1 short per day |
| Rest day | Sunday |

# What This Channel Is

<2-4 sentences. The promise the channel makes to its audience. What a viewer
should feel after watching one video.>

Example:
> Money Matters makes personal finance feel obvious. Every video takes one
> thing that feels confusing — a bank rule, a tax line, an investment product
> — and explains it in ten minutes so the viewer can act today. No hype, no
> jargon, no "get rich quick". Calm, specific, and useful.

# Format Contract

| Field | Value |
| --- | --- |
| Long-form duration | 6-15 minutes |
| Shorts duration | 30-58 seconds |
| Long-form resolution | 1920x1080 minimum (prefer 3840x2160) |
| Short resolution | 1080x1920 |
| Frame rate | 30 fps |
| Aspect (long) | 16:9 |
| Aspect (short) | 9:16 |
| Thumbnail | 1280x720 JPG under 2 MB |
| Audio | -16 LUFS, true peak <= -1 dBTP, vocals only |

# Visual Identity

## Palette

| Role | Hex | Notes |
| --- | --- | --- |
| Background | `#0F1A2E` | midnight navy |
| Text | `#F5F5F5` | near-white |
| Accent | `#FFB020` | amber, used once per frame |
| Secondary | `#4A5A7A` | muted blue-grey |

## Typography

| Use | Font | Weight | Size |
| --- | --- | --- | --- |
| On-screen headline | Inter | 800 | 72-110px |
| Numbers / stats | Inter | 900 | 90-140px |
| Supporting label | Inter | 500 | 40-56px |

## Motion rules

- Visual change every 20-30 seconds
- Pattern break every 60-90 seconds
- Safe area: outer 10% never carries important content
- No stock footage of real identifiable people

# Sound Identity

| Element | Rule |
| --- | --- |
| Background music | none |
| Instruments | none |
| SFX source | `Sound_Effects/` only |
| Preferred SFX families | impacts, documents, transitions |
| Sparse, deliberate silence before claims | 0.4-0.8s |

# Content Rules

## Always

- Open with the surprising fact, never a greeting.
- Every claim gets a number, an example, or a source.
- The video delivers exactly what the title promises.
- End on the payoff, then one clean sentence.

## Never

- "In this video" / "Let's dive in" / "As you know"
- "Hey guys" / "Welcome back" / "Smash that like"
- "You won't believe" / "INSANE" / "CRAZY"
- Unqualified financial, medical or legal claims
- Any copyrighted music, clip or image

# Banned Topics

<List topics that are off-limits for this channel. Leave empty if none.>

# Compliance

| Setting | Value |
| --- | --- |
| Made for kids | No |
| Monetization eligible | Yes, required |
| Religion-specific rules | Vocals only, no instruments, no riba promotion |
| Sensitive subjects | `<e.g. no political content, no medical advice>` |

# The Learning Loop

The Uploader writes `_CHANNEL_NOTES.md` beside this file every time a video
is rejected. Those notes override this brief where they conflict. Read them
first, every day.

# Change Log

| Date | Change |
| --- | --- |
| `<YYYY-MM-DD>` | Initial version |
