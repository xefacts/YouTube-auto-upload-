# 🎛 6 Gemini Keys — Role Map & Start Here

**Aap 6 API keys denge. Har key ka ek hi kaam hoga — poore network ke liye.**

---

## Key → Role Map

| Key | Role | Kaam | Output |
|---|---|---|---|
| **K1** | 🧠 **TOPIC STRATEGIST** | 15 channels ke liye topics chunta hai, repeat rokta hai | 10 ranked topics per channel |
| **K2** | ✍️ **SCRIPT + VIDEO SPEC** | Chuna hua topic → poori script + shot list + SFX map | `.seo.md` + production spec |
| **K3** | 🔍 **INSPECTOR** | Video dekh kar galtiyan dhoondta hai, score deta hai | defects + report |
| **K4** | 🎯 **SEO AGENT** | Title, description, tags, chapters | YouTube metadata |
| **K5** | 🖼 **THUMBNAIL AGENT** | Thumbnail design brief banata hai | design spec + image prompt |
| **K6** | 📊 **DIRECTOR** | Raat ko analytics padh kar har channel ko brief deta hai | daily report |

> 💡 **Role-based, channel-based nahi.** K1 sab 15 channels ke topics banata hai, K2 sab ki scripts, waghaira. Isse har key par load barabar rehta hai.

---

## Ek Video Ka Poora Safar

```
   ┌─────────────────────────────────────────────────┐
   │  K1  TOPIC STRATEGIST                           │
   │  "15 topics ready, repeat check done"           │
   └──────────────────┬──────────────────────────────┘
                      │  topic + angle
                      ▼
   ┌─────────────────────────────────────────────────┐
   │  K2  SCRIPT + VIDEO SPEC                        │
   │  voice-over script + shot list + SFX map        │
   │  → produces  <Video>.seo.md                     │
   └──────────────────┬──────────────────────────────┘
                      │  .seo.md  +  team makes video
                      ▼
   ┌─────────────────────────────────────────────────┐
   │  K3  INSPECTOR                                  │
   │  score 87/100 · 4 defects · PASS                │
   └──────────────────┬──────────────────────────────┘
                      │  PASS (≥85)
                      ▼
   ┌─────────────────────────────────────────────────┐
   │  K4  SEO AGENT   →  title/desc/tags/chapters    │
   │  K5  THUMBNAIL   →  design brief + image prompt │
   └──────────────────┬──────────────────────────────┘
                      │
                      ▼
              ┌───────────────┐
              │  UPLOAD       │  (GitHub Actions pipeline)
              └───────┬───────┘
                      │  analytics
                      ▼
   ┌─────────────────────────────────────────────────┐
   │  K6  DIRECTOR  →  roz 11 baje har channel brief │
   └─────────────────────────────────────────────────┘
```

---

## Kaise Use Karein (3 steps)

### 1. Har key ko alag chat me kholo
```
aistudio.google.com  →  New chat  →  Key 1 paste
aistudio.google.com  →  New chat  →  Key 2 paste
... (6 chats)
```

> ⚠️ **Ek chat me ek hi key.** Warna quota mix ho jayega.

### 2. Us chat me us key ka prompt paste karo

Is folder me files:

| File | Kaunsa chat |
|---|---|
| `01_TOPIC_STRATEGIST.md` | K1 |
| `02_SCRIPT_VIDEO_SPEC.md` | K2 |
| `03_INSPECTOR.md` | K3 |
| `04_SEO_AGENT.md` | K4 |
| `05_THUMBNAIL_AGENT.md` | K5 |
| `06_DIRECTOR.md` | K6 |

Har file me ek hi bada code block hai — poora copy karke chat me paste kar dein.

### 3. Chat ko naam de do

```
"STRATEGIST — Finance"
"SCRIPT — Finance"
```

Best: **role + channel** ka naam. Isse aap 15 channels × 6 roles = 90 chats manage kar sakte ho, ya ek chat me `CHANNEL: finance` likh kar switch kar sakte ho.

---

## Har Prompt Ka Common Structure

Har agent ka prompt in 7 hisson me hai:

| # | Hissa | Kya |
|---|---|---|
| 1 | **WHO YOU ARE** | Role + limits |
| 2 | **YOUR INPUT** | Kya aayega |
| 3 | **YOUR OUTPUT** | Exact format |
| 4 | **SHARED CONTRACT** | Drive naming, seo.md, Islamic rules |
| 5 | **RULES** | Kya kabhi na karo |
| 6 | **REFUSALS** | Kab kaam se inkaar karo |
| 7 | **HANDOFF** | Agla agent kaun |

---

## Shared Contract (sab prompts me hai)

```
DRIVE NAMING — 3 files, same base name:
  <VideoName>.mp4       video
  <VideoName>.jpg       thumbnail 1280x720 <2MB
  <VideoName>.seo.md    SEO pack

ISLAMIC COMPLIANCE — no exceptions:
  • No background music. No instruments. None.
  • Allowed: human voice, vocal-only, SFX.
  • No alcohol/gambling/immodest/idol imagery.
  • No riba/haram promotion.

YOUTUBE LIMITS:
  title ≤100 · desc ≤5000 · tags 6-15 · real category id
```

---

## 🔄 Key Rotation — Limit Khatam Ho To Agli Key

Yeh **code me bana diya hai** (`yt_pipeline/gemini_keys.py`).

### Kaam kaise karta hai

```
K1 quota khatam  →  [keys] GEMINI_KEY_1 exhausted (quota); rotating...
                 →  K2 automatically use hoti hai
K2 khatam        →  K3
K3 khatam        →  K4
...
Sab khatam       →  Video queue me rukti hai, agle run me retry
```

**Kuch loss nahi hota** — wahi request nayi key par retry hoti hai.

### GitHub me set karna

```
Settings → Secrets and variables → Actions → Secrets

GEMINI_API_KEYS  = key1,key2,key3,key4,key5,key6
```

Aur role binding (Variables me):

```
GEMINI_KEY_ROLES = strategist:1,script:2,inspector:3,seo:4,thumbnail:5,director:6
```

| Syntax | Matlab |
|---|---|
| `inspector:3` | Inspector role → Key 3 |
| `inspector:3\|1\|2` | Key 3 pehle, phir 1, phir 2 |
| (khali chhoro) | Sab roles sab keys use kar sakte hain |

### Doctor me dikhega

```
Gemini key pool: 6 key(s) · roles: director=1, inspector=1, ...
  [READY    ] GEMINI_KEY_1 -> strategist
  [READY    ] GEMINI_KEY_2 -> script
  [EXHAUSTED] GEMINI_KEY_3 -> inspector
  [READY    ] GEMINI_KEY_4 -> seo
  [READY    ] GEMINI_KEY_5 -> thumbnail
  [READY    ] GEMINI_KEY_6 -> director
```

### Purana single key bhi chalta rahega

```
GEMINI_API_KEYS khaali → GEMINI_API_KEY use hoti hai (purana behaviour)
```

Kuch tootta nahi. ✅

---

## Pipeline Side — Status

| Cheez | Status |
|---|---|
| 6 keys, automatic rotation | ✅ **Bana diya** |
| Role binding (GEMINI_KEY_ROLES) | ✅ **Bana diya** |
| Doctor me key table | ✅ **Bana diya** |
| Backward compatible (1 key) | ✅ |
| 5 role prompts (yeh folder) | ✅ **Ready** |
| Role-based Gemini **calls** (strategist actually called by pipeline) | ⏳ **Baqi** — abhi pipeline sirf `analyze` role use karti hai |
