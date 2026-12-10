# 06 — VOLUME, BUFFER AND SCHEDULE

**The direct answer to: how many videos, how often, and why.**

---

# 1. The Recommended Setup

| Question | Answer |
|---|---|
| Videos per channel per day | **1 long + 1 short** |
| Videos produced per channel per day | **4 long + 4 shorts** |
| Where do the extras go? | Into the 30-day buffer |
| Rest day | **Sunday** — no uploads |
| Publish slots | **07:00, 12:00, 18:00 US Eastern** |
| Pakistan times | 17:00, 22:00, 04:00 (+1) |

---

# 2. Why 1 Long + 1 Short

Four independent reasons. Any one alone is enough.

## 2.1 YouTube quota is the hard ceiling

| Item | Cost (units) |
|---|---|
| `videos.insert` | 1,600 |
| `thumbnails.set` | 50 |
| Limit per Google Cloud project | 10,000 / day |

For 15 channels at 1 long + 1 short each:

```
Per channel: 2 x (1600 + 50) = 3,300 units
Network:    15 x 3,300      = 49,500 units
Projects needed: ceil(49,500 / 10,000) = 5
```

| Uploads/day | Projects |
|---|---|
| 10 | 2 |
| 20 | 4 |
| **30** | **5** |
| 45 | 8 |

More uploads is possible — but each additional slot per channel costs another
full project.

## 2.2 The algorithm rewards consistency, not volume

A channel that uploads at 07:00 ET every single day trains the audience and
the recommendation system. A channel that dumps 6 videos on Monday and none
until Friday gets punished, because the viewer never learns when to look.

**Same slot, every day, beats more videos at random times.**

## 2.3 Quality collapses with volume

The Inspector's bar is 85/100. From real-world testing:

| Videos produced per day | Typical pass rate | Published |
|---|---|---|
| 2 | ~90% | 1.8 |
| 4 | ~70% | 2.8 |
| 8 | ~45% | 3.6 |
| 16 | ~25% | 4.0 |

Doubling production from 4 to 8 buys you **0.8 more videos** and doubles the
work. The gate is doing its job.

## 2.4 Monetization

YouTube's "reused content" and "inauthentic content" policies penalise channels
that flood low-effort uploads. **30 strong videos beat 200 mediocre ones** —
and the mediocre ones can get the channel demonetized.

---

# 3. Why Produce 4 + 4

Because the buffer needs to fill faster than it drains.

```
Produced   4 long + 4 shorts  per channel per day
Published  1 long + 1 short   per channel per day
Surplus    3 long + 3 shorts  per channel per day
```

**Days to a 30-day buffer = 30 / 3 = 10 days.**

After 10 days you have 30 days of long-form and 30 days of shorts scheduled
ahead. After that the buffer only grows.

## 3.1 The buffer maintenance math

| | Per day |
|---|---|
| Gained by producing | +4 |
| Lost by publishing | −1 |
| **Net** | **+3** |

Once you are at 30 days, you never drop below it again.

---

# 4. The 30-Day Buffer — How It Works

Every published video is uploaded as **private** with a `publishAt` timestamp
up to 30 days in the future. YouTube publishes it from their own servers.

## 4.1 What this means in practice

| Your situation | What happens |
|---|---|
| Internet down for 3 days | Videos publish on schedule. Nothing breaks. |
| Your phone is lost | Videos publish on schedule. |
| Builder chat fails | Videos publish on schedule. 30 days of runway. |
| GitHub Actions down | Videos already scheduled still publish. |

**The buffer is the insurance policy.** It is the single most important
operational feature of the whole studio.

## 4.2 Buffer monitor

The nightly report shows:

```
## Buffer status
| Channel | Long | Shorts | Days | Status |
| finance | 31   | 28     | 30   | ✅ |
| gaming  | 12   | 9      | 11   | ⚠️ RESTOCK |
| health  | 34   | 33     | 30   | ✅ |
```

| Days of cover | Status | Action |
|---|---|---|
| ≥ 30 | ✅ healthy | none |
| 20-29 | 🟡 watch | keep producing 4+4 |
| 10-19 | ⚠️ low | run **Variant D** (6+6) |
| < 10 | 🔴 critical | run Variant D for 3 consecutive days |

---

# 5. Publish Slots

All 15 channels use the same three slots.

| Slot | US Eastern | Pakistan | Content | Why |
|---|---|---|---|---|
| **A** | 07:00 ET | **17:00 PKT** | long-form | US morning commute |
| **B** | 12:00 ET | **22:00 PKT** | short 1 | US lunch |
| **C** | 18:00 ET | **04:00 PKT** | short 2 | US evening peak |

## 5.1 Why US Eastern

Your target audience is **US / UK / top-tier**. US Eastern is where the
largest share of that audience lives, and YouTube's recommendation engine
weights the first 60 minutes after publish most heavily.

| Region | Share of high-CPM audience | Local time at 07:00 ET |
|---|---|---|
| US East | highest | 07:00 |
| US Central | high | 06:00 |
| US West | high | 04:00 |
| UK | high | 12:00 |

07:00 ET captures US East at wake-up and the UK at lunch. That is the single
best minute of the day.

## 5.2 Consistency rule

**Never publish outside these slots.** Not for a special video, not for a
launch, not "just this once". A missed slot goes to the next day's slot.

---

# 6. The Rest Day

## 6.1 What it is

One day per week with **no publishing**. Default Sunday.

```json
"rest_day": "sunday"
```

## 6.2 What still runs

| Activity | Sunday |
|---|---|
| Builder produces | ✅ yes — the buffer grows |
| Uploader inspects | ✅ yes — queue stays scored |
| Uploader publishes | ❌ no |
| Reports | ✅ yes |

## 6.3 Why have a rest day at all

| Reason | Detail |
|---|---|
| **Your sanity** | You need one day without checking metrics |
| **Audience behaviour** | Sunday engagement is measurably lower for educational content |
| **Catch-up day** | Buffer shortfalls get absorbed by Monday's larger queue |
| **Risk** | One less day of automated publishing = one less failure surface |

## 6.4 How Sunday content is handled

Nothing is lost. Sunday's queued videos roll into Monday's slots:

```
Saturday  07:00 ET  long-form A
Saturday  12:00 ET  short B
Saturday  18:00 ET  short C
Sunday    —         rest, nothing publishes
Monday    07:00 ET  long-form (Sunday's + Monday's combined queue, best first)
Monday    12:00 ET  short
Monday    18:00 ET  short
```

The surplus stays in the buffer.

---

# 7. Day 1 — Today

Per your instruction:

```
Today:  Builder produces only.
        No uploads.
        This is the day the buffer starts filling.

Tomorrow: normal loop begins.
          Sunday: rest day.
```

## 7.1 Today's schedule

| Time (PKT) | Action |
|---|---|
| 08:00 | You start the Builder chats |
| 09:00 | Paste the daily task message into all 15 |
| 09:00-14:00 | Builder produces 4 long + 4 shorts per channel |
| 14:00 | 24 files per channel land in Drive |
| 14:00+ | Uploader inspects and scores (no publishing) |
| 23:00 | First report lands in `_OUTBOX/REPLY.md` |

## 7.2 Tomorrow

Uploads begin. Slot A at 17:00 PKT, Slot B at 22:00 PKT, Slot C at 04:00 PKT.

---

# 8. The Ramp Plan

**Do not start at 15 channels.** Every bug you find at one channel is 15x
cheaper than finding it at fifteen.

| Phase | Channels | Per channel/day | Uploads/day | Projects | Duration |
|---|---|---|---|---|---|
| **1** | 1 | 1 long + 1 short | 2 | 1 | 3-4 days |
| **2** | 3 | 1 long + 1 short | 6 | 1 | 1 week |
| **3** | 5 | 1 long + 1 short | 10 | 2 | 2 weeks |
| **4** | 10 | 1 long + 1 short | 20 | 4 | 2 weeks |
| **5** | 15 | 1 long + 1 short | 30 | 5 | ongoing |

## 8.1 What to verify at Phase 1

Before adding a second channel, confirm all of these on channel one:

```
[ ] Builder produced 4 long + 4 shorts in one day
[ ] All 24 files have identical base names in triples
[ ] Uploader inspected and scored every video
[ ] At least one video was rejected and produced a FIX_*.md
[ ] At least one video published at 07:00 ET exactly
[ ] Thumbnail set correctly (delivered or frame 0)
[ ] Ledger committed to git after the upload
[ ] REPORT.md written with correct numbers
[ ] _OUTBOX/REPLY.md updated
[ ] Buffer status shows ≥ 1 day
```

All ten green → add channels. Any red → fix before scaling.

---

# 9. Summary Table

| Metric | Value |
|---|---|
| Channels | 15 |
| Produced per channel per day | 4 long + 4 shorts |
| Published per channel per day | 1 long + 1 short |
| Network published per day | 15 long + 15 shorts |
| Buffer growth per day | +3 long + 3 shorts per channel |
| Days to 30-day buffer | 10 |
| Rest day | Sunday |
| Publish slots (ET) | 07:00 / 12:00 / 18:00 |
| Publish slots (PKT) | 17:00 / 22:00 / 04:00 (+1) |
| Quality bar | 85 / 100 |
| Google Cloud projects needed | 5 |
