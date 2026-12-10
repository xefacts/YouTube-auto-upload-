# 13 — CHANNEL BRANDING

**Every channel is created complete: name, handle, profile picture, banner,
description, keywords. Right the first time.**

---

# 1. Why This Matters First

A viewer who lands on a bare channel does not subscribe — no matter how good
the video was. The channel page is the second sale, and most creators never
make it.

Three things decide it in under 3 seconds:

```
1. Does the profile picture look credible at 98px?
2. Does the banner say what this channel is, without reading a paragraph?
3. Does the handle look like a real brand?
```

Get all three right and the channel converts. Get one wrong and you lose the
click you already paid for.

---

# 2. Channel Name & Handle

## 2.1 The naming rules

| Rule | Detail |
|---|---|
| Length | 2-4 words, 8-22 characters |
| Pronounceable | a stranger can say it after hearing it once |
| Searchable | returns results when typed into YouTube |
| No numbers | `MoneyLab` not `MoneyLab247` |
| No years | dates age a brand instantly |
| No "Official" / "TV" / "HD" | reads amateur |
| Niche signal | the name hints at the subject |
| Available | the handle must be free |

## 2.2 The availability check — mandatory

Before a name is accepted, check **all five**:

```
[ ] youtube.com/@<handle>        → must 404
[ ] google.com/search?q=<name>   → no major channel with that name
[ ] trademark check              → not a registered brand in this niche
[ ] <handle>.com                 → note whether taken (not required to be free)
[ ] spoken test                  → three people repeat it back correctly
```

**If the handle is taken, the name is rejected. No exceptions.**
"Almost available" is not available. A suffixed handle (`@MoneyLabOfficial`)
loses trust before the first video.

## 2.3 The handle format

```
@ChannelName           preferred
@Channel_Name          acceptable
@ChannelNameHQ         acceptable, only if the plain handle is taken by an
                       unrelated dormant account
@ChannelName1234       ✗ never
```

## 2.4 The naming patterns that work

| Pattern | Example | Feel |
|---|---|---|
| **Noun + Lab** | MoneyLab, MindLab, DataLab | modern, credible |
| **Noun + Desk** | The Money Desk | editorial, professional |
| **Adjective + Noun** | Quiet Wealth | premium, niche |
| **Verb phrase** | Follow The Money | journalistic |
| **Single strong noun** | Ledger, Vault, Ledgerline | minimal, brandable |
| **Noun + Files** | The Finance Files | documentary |

## 2.5 The naming patterns that fail

```
✗ MoneyGuruOfficial        "Official" is amateur
✗ FinanceHub247            numbers age badly
✗ BestMoneyChannel         "best" is meaningless
✗ MrMoneyHD                "HD" was dated in 2012
✗ MoneyTubeTV              borrowed platform name
✗ DailyFinanceTips         reads like a content farm
```

## 2.6 Output — the name block

The Builder delivers this in the first branding task:

```
CHANNEL NAME:   MoneyLab
HANDLE:         @MoneyLab
AVAILABILITY:   handle free ✓ · no trademark conflict ✓ · no major channel ✓
BACKUP 1:       @TheMoneyLab
BACKUP 2:       @MoneyDesk
```

---

# 3. Profile Picture

## 3.1 Specifications

| Property | Value |
|---|---|
| Upload size | **800 × 800 px** |
| Display size | 98 × 98 px (channel page), 24 px (comments) |
| Format | PNG or JPG |
| Max size | 4 MB |
| Shape | circular crop — **corners are cut off** |
| Safe area | inner **80%** of a circle (672 px diameter) |

> ⚠️ YouTube crops to a **circle**. Anything outside the inscribed circle is
> deleted. Design inside a 640 px circle at the centre of an 800 px canvas.

## 3.2 The design rules

```
✓ ONE mark. A letter, a symbol, or a simple shape. Nothing else.
✓ Solid background — brand colour.
✓ High contrast between mark and background.
✓ Readable at 24 px (comment size). If it is not, it is too detailed.
✗ No text longer than 2 characters.
✗ No gradients.
✗ No photographs of people.
✗ No fine detail, hair lines, or small icons.
✗ No white background with thin dark lines (disappears in dark mode).
```

## 3.3 The 24px test

Shrink the design to 24 × 24 px. If you cannot identify it, simplify:

```
Step 1  remove any second element
Step 2  increase stroke weight until it is visible at 24px
Step 3  if still invisible, use a single letter
```

## 3.4 Palettes per channel type

| Niche | Background | Mark |
|---|---|---|
| Finance | `#0F1A2E` navy | `#FFB020` amber |
| Tech | `#0A0A0A` black | `#00E5A0` green |
| History | `#F5F0E8` paper | `#C0392B` red |
| Health | `#FFFFFF` white | `#1A73E8` blue |
| Mystery | `#14100C` charcoal | `#E8A33D` gold |
| Gaming | `#0A0A0A` black | `#8B5CF6` violet |

## 3.5 Prompt template for the Builder

```
Create a 800x800 profile picture for a YouTube channel.

Channel: <name>
Niche: <niche>
Palette: background <hex>, mark <hex>

Requirements:
- ONE mark only: <a single letter | a simple symbol>
- Mark centred, occupying 55-65% of the frame width
- Solid <hex> background, no gradient, no texture
- High contrast, thick strokes, flat vector style
- Must remain legible when scaled to 24x24 px
- All content inside a centred circle of 640px diameter
- No text beyond <1-2 characters>, no people, no photographs
- Clean, modern, premium — not playful, not clip-art

Output: 800x800 PNG.
```

---

# 4. Banner

## 4.1 Specifications — exact

| Property | Value |
|---|---|
| Upload size | **2560 × 1440 px** |
| Safe area (all devices) | **1546 × 423 px** |
| Desktop visible | 2560 × 423 px |
| Mobile visible | 1546 × 423 px |
| TV visible | 2560 × 1440 px |
| Format | PNG or JPG |
| Max size | 6 MB |
| Position | safe area is **centred** both horizontally and vertically |

> ⚠️ **The 1546 × 423 safe area is the only part guaranteed visible on every
> device.** Put every element that matters inside it. Everything outside is
> decoration for TV screens only.

## 4.2 The three-zone layout

```
┌─────────────────────── 2560 × 1440 ────────────────────────┐
│                                                            │
│        ┌──────────── 1546 × 423 SAFE AREA ────────────┐   │
│        │                                              │   │
│        │   CHANNEL NAME          one-line promise      │   │
│        │   (large, bold)         (smaller, regular)   │   │
│        │                                              │   │
│        │   upload schedule · niche tag                │   │
│        └──────────────────────────────────────────────┘   │
│                                                            │
└────────────────────────────────────────────────────────────┘
```

## 4.3 The content rules

| Element | Rule |
|---|---|
| Channel name | 48-96 px bold, inside the safe area |
| Promise line | one sentence, max 8 words |
| Schedule | `New videos every day` or `Mon / Wed / Fri` |
| Visual | one abstract shape, or one subject — never a collage |
| Text count | **maximum 3 text elements** |
| Contrast | text must be readable on a phone at 30% zoom |

## 4.4 What never works

```
✗ A paragraph of text
✗ The full description pasted onto the banner
✗ Important content outside the safe area (it gets cropped)
✗ Rainbow gradients
✗ Small icons and multiple subjects
✗ Stock photos of people shaking hands
✗ "SUBSCRIBE" in giant letters
```

## 4.5 Prompt template for the Builder

```
Create a 2560x1440 YouTube channel banner.

Channel: <name>
Promise: <one line, max 8 words>
Niche: <niche>
Palette: background <hex>, accent <hex>

Layout requirements:
- All essential content inside the centred 1546x423 px safe area
- Channel name in bold geometric sans, 3 words max
- One short promise line beneath it
- A subtle schedule line or niche tag at the bottom of the safe area
- Background: solid or very subtle texture, no gradient bands
- One abstract geometric element on the left or right, low contrast,
  decorative only — must not compete with the text
- Outer area (outside the safe area): same background, empty or faint pattern

Style: clean, premium, editorial, minimal. Not busy, not clip-art.

Output: 2560x1440 PNG.
```

---

# 5. Channel Description

## 5.1 The structure

```
PARAGRAPH 1  (2 sentences)   what this channel does, for whom
PARAGRAPH 2  (2 sentences)   what makes it different
LINE         upload schedule
LINE         contact
LINE         keywords (for channel search)
```

## 5.2 Template

```
<Channel name> explains <niche> in a way that respects your time.
Every video takes one thing that feels complicated and makes it obvious.

No hype. No filler. Just the mechanism, the numbers, and what to do next.

New videos every day.

Business enquiries: xefacts1@gmail.com

<keyword list>
```

> 🔑 **The contact email must be `xefacts1@gmail.com`** in every channel
> description. This is required and is part of the delivery contract.

## 5.3 Character limits

| Field | Limit |
|---|---|
| Channel description | 1,000 characters |
| Channel keywords | 500 characters total |
| Keyword | max 30 characters each |

## 5.4 Channel keywords

15-20 comma-separated phrases. Real search terms, not hashtags.

```
personal finance, money explained, banking explained, how banks work,
savings account explained, bank fees, withdrawal limits, financial
literacy, money basics, banking rules, cash reporting, personal budgeting,
finance for beginners, money tips, bank explained
```

---

# 6. Links & Contact

| Field | Value |
|---|---|
| Email | **`xefacts1@gmail.com`** |
| Website | optional |
| Links | up to 5 — keep them all internal until you have a site |

The email goes in two places:

```
1. The channel description (see 5.2)
2. Settings → Channel → Basic info → Contact info
```

---

# 7. The Branding Delivery Files

The Builder produces **one branding pack per channel**, delivered once.

```
<Channel>_Raw/_BRANDING/
├── _BRAND.txt              the text pack
├── profile_800.png         800x800 profile picture
└── banner_2560x1440.png    2560x1440 banner
```

## 7.1 `_BRAND.txt`

```
═══════════════════════════════════════════
BRANDING PACK — finance
Generated: 2026-11-29
═══════════════════════════════════════════

CHANNEL NAME
  MoneyLab
  Handle: @MoneyLab
  Availability: handle free ✓ · no trademark ✓ · no major channel ✓
  Backups: @TheMoneyLab · @MoneyDesk

PROFILE PICTURE
  File: profile_800.png
  800x800 · mark: "M" in #FFB020 on #0F1A2E
  Legible at 24px: yes

BANNER
  File: banner_2560x1440.png
  Safe area content: "MoneyLab" + "Money, made obvious"
  Schedule line: New videos every day
  All essentials inside 1546x423: yes

DESCRIPTION
  ---
  MoneyLab explains personal finance in a way that respects your time.
  Every video takes one thing that feels complicated and makes it obvious.

  No hype. No filler. Just the mechanism, the numbers, and what to do next.

  New videos every day.

  Business enquiries: xefacts1@gmail.com

  personal finance, money explained, banking explained, how banks work,
  savings account explained, bank fees, withdrawal limits, financial
  literacy, money basics, banking rules
  ---

CHANNEL KEYWORDS
  personal finance, money explained, banking explained, how banks work,
  savings account explained, bank fees, withdrawal limits, financial literacy

EMAIL
  xefacts1@gmail.com

CHECKLIST
  [x] handle checked available
  [x] profile 800x800, circle-safe, 24px legible
  [x] banner 2560x1440, essentials in 1546x423
  [x] description under 1000 chars
  [x] keywords under 500 chars
  [x] email present
```

---

# 8. The Branding Checklist

```
NAME
[ ]  1. 2-4 words, 8-22 characters
[ ]  2. Pronounceable after one hearing
[ ]  3. Handle @<name> returns 404 on youtube.com
[ ]  4. No trademark conflict in the niche
[ ]  5. No major existing channel with the name
[ ]  6. Two documented backups

PROFILE PICTURE
[ ]  7. 800x800 px
[ ]  8. One mark only
[ ]  9. All content inside the 640px centre circle
[ ] 10. Legible at 24x24 px
[ ] 11. High contrast, solid background, no gradient

BANNER
[ ] 12. 2560x1440 px
[ ] 13. Every essential element inside 1546x423
[ ] 14. Maximum 3 text elements
[ ] 15. Channel name readable at 30% zoom
[ ] 16. One prompt line, max 8 words
[ ] 17. Schedule line present

TEXT
[ ] 18. Description under 1000 characters
[ ] 19. Contains xefacts1@gmail.com
[ ] 20. 15-20 real search keywords
[ ] 21. Keywords under 500 characters total
[ ] 22. No banned phrases
```

---

# 9. The Prompt For The Builder Chat

Add this to the first daily task of a new channel:

```
BRANDING TASK — run once, before any video

Produce a complete branding pack for <CHANNEL_ID>:

1. CHANNEL NAME
   3 candidates, each with a handle.
   Verify the handle returns 404 on youtube.com/@<handle>.
   Reject any candidate whose handle is taken.
   Pick the strongest. Name two backups.

2. PROFILE PICTURE
   800x800 PNG. One mark. Inside the 640px circle.
   Must be legible at 24x24. Palette from _SYSTEM_BRIEF.md.

3. BANNER
   2560x1440 PNG. Every essential inside the centred 1546x423 safe area.
   Max 3 text elements. Channel name + one promise line + schedule.

4. DESCRIPTION
   Under 1000 characters. Must include: xefacts1@gmail.com
   Structure: what it does / what is different / schedule / contact / keywords.

5. CHANNEL KEYWORDS
   15-20 real search phrases. Under 500 characters total.

Deliver to <Channel>_Raw/_BRANDING/ as _BRAND.txt + both PNGs.
Report the availability check result explicitly.
```

---

# 10. Quick Reference

```
┌──────────────────────────────────────────────────────────────┐
│              BRANDING — SAVE THIS                            │
├──────────────────────────────────────────────────────────────┤
│  PROFILE    800x800 · circle crop · inner 640px · 24px test  │
│  BANNER     2560x1440 · essentials in 1546x423 · max 3 texts │
│  NAME       2-4 words · 8-22 chars · handle must 404         │
│  HANDLE     @ChannelName · no suffixes                       │
│  EMAIL      xefacts1@gmail.com · in description AND settings │
│  DESC       <1000 chars · 5-line structure                   │
│  KEYWORDS   15-20 real searches · <500 chars total           │
│  NEVER      numbers · years · "Official" · "HD" · gradients  │
└──────────────────────────────────────────────────────────────┘
```
