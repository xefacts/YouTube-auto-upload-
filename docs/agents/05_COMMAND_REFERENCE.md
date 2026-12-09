# 05 — FIXED DOCUMENT NAMES (Command Contract)

**Ye hi naam use karna hai. Bas.**

---

# The 4 Fixed Names

| Name | Kaun likhta | Kaun padhta | Kaam |
|---|---|---|---|
| **`COMMAND.md`** | **Aap** | Controller + Builder | Koi bhi message, order, request |
| **`REPLY.md`** | Controller | Aap | Jawab, data, report |
| **`FIX_<VideoName>.md`** | Controller | Builder | Us video ki galtiyan |
| **`_SYSTEM_BRIEF.md`** | Aap | Builder | Channel ka constitution |

> 🔴 **Ye naam bilkul exact likhna hai** — capital letters, underscore, extension. Ek letter ka farq = agent ignore karega.

---

# 1. `COMMAND.md` — Aapka Message

## Kahan rakhein

```
Drive/
└── YT_Studio/
    └── _INBOX/
        └── COMMAND.md        ← yahan
```

## Format

```markdown
# COMMAND
Date: 2026-11-29T20:15:00Z
Channel: all
Priority: normal

<apna message yahan — jo bhi kehna hai>
```

| Field | Zaroori? | Matlab |
|---|---|---|
| `Date:` | ✅ Haan | Agent isse order karta hai |
| `Channel:` | ⬜ Nahi | `all` (default) ya `finance`, `gaming` |
| `Priority:` | ⬜ Nahi | `normal` (default) ya `urgent` |
| Body | ✅ Haan | Aapki baat |

## Misaal — data maangna

```markdown
# COMMAND
Date: 2026-11-29T20:15:00Z
Channel: all
Priority: normal

Mujhe kal ki har channel ki performance chahiye:
views, CTR, AVD, subs — aur kaunsi thumbnail best chali.

Reply me table banao.
```

## Misaal — video theek karwana

```markdown
# COMMAND
Date: 2026-11-29T20:15:00Z
Channel: finance
Priority: urgent

Why_Banks_Hate_Cash_03.mp4 ki jo galtiyan hain na,
woh usi video ke naam se document me likh do.
Builder ko bhi bata do ke wo fix kare.
```

## Misaal — kuch band karna

```markdown
# COMMAND
Date: 2026-11-29T20:15:00Z
Channel: gaming
Priority: urgent

Gaming channel ke uploads kal tak band rakho.
Thumbnails off-brand aa rahi hain.
Resume ke liye alag command aayegi.
```

---

# 2. `REPLY.md` — Agent Ka Jawab

## Kahan milega

```
Drive/
└── YT_Studio/
    └── _OUTBOX/
        └── REPLY.md          ← agent likhta hai
```

**Yeh hamesha latest jawab hota hai.** Purane jawab `_OUTBOX/archive/` me chale jate hain — naam `REPLY_<date>.md`.

## Format

```markdown
# REPLY
Re: COMMAND dated 2026-11-29T20:15:00Z
Answered: 2026-11-29T20:22:00Z
Channel: all

## Answer

<seedha jawab yahan>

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

# 3. `FIX_<VideoName>.md` — Per-Video Fix List

**Yeh Controller khud banata hai jab video reject hoti hai.** Aapko kuch nahi karna — sab automatic hai.

## Kahan milega

```
Drive/
└── <channel>_Rejected/
    ├── Why_Banks_Hate_Cash_03.mp4
    ├── Why_Banks_Hate_Cash_03.jpg
    ├── Why_Banks_Hate_Cash_03.seo.md
    └── FIX_Why_Banks_Hate_Cash_03.md      ← yeh
```

> 💡 **Naam ka rule:** `FIX_` + video ka exact base name + `.md`

## Format

```markdown
# FIX — Why_Banks_Hate_Cash_03.mp4

| | |
| --- | --- |
| Channel | finance |
| Score | 72/100 (bar: 85) |
| Rejected | 2026-11-29T21:04:00Z |
| Controller run | #48211138468 |

## Blocking defects

### 1. `00:12` · AUDIO · CRITICAL
**Problem:** Cash-register SFX voice se 5 dB upar hai. Voice dab jaati hai.
**Fix:** SFX ko −20 dB par set karo, ya voice ko 3 dB upar karo.
**Verify:** Voice kam az kam 8 dB upar honi chahiye.

### 2. `03:22` · SOUND · CRITICAL
**Problem:** Transition par 0.8 second dead air hai.
**Fix:** Cut par whoosh lagao (`whoosh_light_01.wav`).
**Verify:** Koi bhi dead air 2 second se zyada na ho.

## Minor defects

### 3. `01:47` · VISUAL · MINOR
**Problem:** "SAVINGS" card right edge se bahar nikal raha hai (2 frames).
**Fix:** Card ko 40px andar kheencho. Safe area 90%.

## What was good

- Hook strong hai (first 3s)
- Narration `.seo.md` se match karti hai
- Thumbnail phone par readable hai

## After fixing

1. Fixed video `Finance_Raw/` me wapas daal dein
2. **Wahi naam rakhein** — `Why_Banks_Hate_Cash_03.mp4`
3. Controller khud dobara check karega (agli run me)
4. Score 85+ aaya to upload ho jayegi

> ⚠️ Naam badla to Controller ise **nayi video** samjhega. Wahi naam rakhein.
```

---

# 4. `_SYSTEM_BRIEF.md` — Channel Ka Constitution

Har channel ke `_Raw` folder me:
```
Finance_Raw/_SYSTEM_BRIEF.md
Gaming_Raw/_SYSTEM_BRIEF.md
...
```

Template `templates/_SYSTEM_BRIEF.md` me hai. Fill karke wahi naam se save karein.

---

# 5. Builder Ko Naye Documents Padhne Ka Order

Ye **Builder prompt (file 02) ke section 2 me already likha hai**, lekin yahan plain Roman Urdu me:

> Builder har run par **3 documents** padhta hai:
>
> 1. `_SYSTEM_BRIEF.md` — channel kya hai
> 2. `_CHANNEL_NOTES.md` — pichli galtiyan
> 3. `FIX_<VideoName>.md` — agar koi video reject hui
>
> Aur agar `_INBOX/COMMAND.md` me **aapka koi message** hai jo us channel ko address karta hai, to woh bhi padhta hai.

**Prompt me literally likha hai:**

```
# 13. THE NOTES FILE — YOUR FEEDBACK LOOP
_CHANNEL_NOTES.md ... Read it at the start of every task.

# 13.1 THE FIX DOCUMENTS
Every rejected video generates FIX_<VideoName>.md beside it.
Read EVERY FIX_*.md in your channel folders before writing a new script.
Each one names a specific defect and the exact fix. Obey them.

# 13.2 THE COMMAND INBOX
_INBOX/COMMAND.md is written by the operator. If it addresses your channel
(or says Channel: all), it overrides your normal plan for today.
Read it after the notes and before research.
```

---

# 6. Poora Flow — Ek Nazar Me

```
        AAP                              AGENT
         │                                 │
         │  COMMAND.md likhein              │
         │  → _INBOX/ me rakhein            │
         │                                 │
         │                                 ├─ padhta hai
         │                                 ├─ kaam karta hai
         │                                 │
         │            REPLY.md  ←──────────┤ jawab likhta hai
         │  _OUTBOX/ me dekhein             │
         │                                 │
         │                                 ├─ video reject hui
         │                                 │
         │  FIX_<Video>.md ←───────────────┤ fix document banata hai
         │  (Rejected folder me)            │
         │                                 │
         │                                 └─ Builder agla video me fix karta hai
```

---

# 7. Naming Rules — Ek Table

| Cheez | Exact naam | Ghalat |
|---|---|---|
| Command | `COMMAND.md` | ❌ `command.md`, ❌ `Command.md`, ❌ `COMMAND.txt` |
| Reply | `REPLY.md` | ❌ `reply.md` |
| Fix (video) | `FIX_MyVideo.mp4.md` | ❌ `fix_myvideo.md`, ❌ `MyVideo_FIX.md` |
| Brief | `_SYSTEM_BRIEF.md` | ❌ `SYSTEM_BRIEF.md`, ❌ `system-brief.md` |
| Notes | `_CHANNEL_NOTES.md` | ❌ `CHANNEL_NOTES.md` |

> 💡 **`FIX_` wale naam me video ka base name exact hota hai** — `.mp4` included.
> Misaal: video `Why_Banks_Hate_Cash_03.mp4` hai to fix document `FIX_Why_Banks_Hate_Cash_03.mp4.md` hoga.

---

# 8. Agar Naam Ghalat Ho To?

| Situation | Kya hota |
|---|---|
| `command.md` (lowercase) | ❌ ignore + warning log |
| `COMMAND.txt` | ❌ ignore (extension `.md` chahiye) |
| `COMMAND.md` me `Date:` nahi | ⚠️ accept, lekin file ka modified time use hota hai |
| `FIX_` document ka naam mismatch | ❌ ignore, Controller khud naya bana dega |
| Do `COMMAND.md` files | ❌ sirf `_INBOX/` wali; baqi ignore |

**Kuch tootta nahi** — bas warning milti hai.

---

# 9. Quick Reference Card (phone ke liye save kar lein)

```
┌─────────────────────────────────────────────┐
│         FIXED NAMES — SAVE THIS             │
├─────────────────────────────────────────────┤
│                                             │
│  AAP LIKHTE HAIN:                           │
│    _INBOX/COMMAND.md                        │
│                                             │
│  AGENT LIKHTA HAI:                          │
│    _OUTBOX/REPLY.md                         │
│    <channel>_Rejected/FIX_<Video>.md        │
│                                             │
│  AAP BHARTE HAIN:                           │
│    <channel>_Raw/_SYSTEM_BRIEF.md           │
│                                             │
│  CONTROLLER LIKHTA HAI:                     │
│    <channel>_Raw/_CHANNEL_NOTES.md          │
│                                             │
│  BUILDER LIKHTA HAI:                        │
│    <channel>_Raw/<Video>.seo.md             │
│                                             │
└─────────────────────────────────────────────┘
```
