# 10 — CODE HANDOFF (for the GitHub agent)

**Read this if you are an AI agent working on the repository.**

This document maps the specification in this ZIP onto the existing codebase and
lists exactly what is already built, what is missing, and in what order to
build it.

---

# 1. The Repository Today

```
yt_pipeline/
├── config.py           channel config loading, env:NAME resolution
├── gemini_keys.py      multi-key rotation (K1..K6), quota-aware
├── ai_analyzer.py      Gemini inspection + scoring
├── orchestrator.py     the main run loop
├── drive_client.py     Drive listing, download, move, upload
├── youtube_client.py   upload, thumbnail, scheduled publishAt
├── ledger.py           published topics, SHA, dedupe
├── sequencer.py        slot assignment, pacing
├── reports.py          per-video guide, daily report
├── doctor.py           preflight checks
└── cli.py              entrypoint (--simulate, --once, --doctor)

config/channels.json    per-channel config
tests/                  pytest suite
.github/workflows/      run + doctor
```

## What is already working

| Capability | Status |
|---|---|
| Multi-key Gemini rotation | ✅ merged |
| Channel config with `env:` secrets indirection | ✅ |
| Drive discovery and download | ✅ |
| Score gate at 85 | ✅ |
| SHA-256 dedupe | ✅ |
| Slot scheduling with `publishAt` | ✅ |
| Thumbnail upload | ✅ |
| Frame-0 fallback | ✅ |
| Ledger commit to git | ✅ |
| Doctor workflow | ✅ |
| Simulation mode | ✅ |
| Security/hygiene tests | ✅ |

---

# 2. What This ZIP Adds

| New requirement | Where it is specified |
|---|---|
| `_INBOX/COMMAND.md` reader + `_OUTBOX/REPLY.md` writer | `04_FIXED_DOCUMENTS.md` |
| `INSTRUCTIONS_FOR_AGENT.md` standing orders | `04_FIXED_DOCUMENTS.md` §2 |
| `FIX_<VideoName>.md` writer per rejection | `04_FIXED_DOCUMENTS.md` §4 |
| `_CHANNEL_NOTES.md` write-back | `03_UPLOADER_SYSTEM.md` §11 |
| Frame-by-frame inspection with timestamps | `03_UPLOADER_SYSTEM.md` §4 |
| Rest day (Sunday) | `03_UPLOADER_SYSTEM.md` §6 |
| 30-day buffer monitor | `03_UPLOADER_SYSTEM.md` §8 |
| Per-channel daily quota split across projects | `03_UPLOADER_SYSTEM.md` §7.1 |
| Rejection re-check (modifiedTime > fix doc) | `03_UPLOADER_SYSTEM.md` §3.2 |
| Branding gate (warn, never block) | `03_UPLOADER_SYSTEM.md` §9.2 |
| Per-channel isolation / state machine | `14_CHANNEL_MANAGEMENT.md` §3, §7 |
| Channel ranking and narrative fit | `14_CHANNEL_MANAGEMENT.md` §4 |
| `_TOMORROW.md` per-channel instruction | `14_CHANNEL_MANAGEMENT.md` §9 |

---

# 3. Build Order

Do them in this order. Each step leaves the system runnable.

## Step 1 — `docs/` reconciliation (30 min, no code)

The existing `docs/agents/` folder describes the old `_INSTRUCTIONS/<name>.md`
command channel. It contradicts the fixed-name contract.

```
docs/agents/C_CONTROLLER_SYSTEM.md      → rewrite to _INBOX/COMMAND.md
docs/agents/G_AUTOMATION_INSTRUCTIONS.md → delete, superseded by 03/04
docs/agents/05_COMMAND_REFERENCE.md     → reconcile the FIX_ filename
```

**The FIX filename rule:**

```
FIX_ + <video base name> + <video extension> + ".md"

Why_Banks_Hate_Cash_03.mp4  →  FIX_Why_Banks_Hate_Cash_03.mp4.md
```

Update every place that says otherwise. The tests in
`tests/test_security_and_hygiene.py` check doc coverage — keep them passing.

## Step 2 — `instructions.py` (new module, ~200 lines)

Reads `_INBOX/` and returns a structured instruction set.

```python
@dataclass
class Instructions:
    command: Command | None           # COMMAND.md
    standing: str | None              # INSTRUCTIONS_FOR_AGENT.md
    flags: dict[str, bool]            # pause, resume, report
    per_channel: dict[str, ChannelFlag]
    warnings: list[str]               # unrecognised files


def load_instructions(drive, inbox_folder_id) -> Instructions
def mark_applied(drive, file_id, archive_folder_id)   # move to _applied/
def write_reply(drive, outbox_id, reply: Reply)       # REPLY.md
```

Rules from the spec:

| Rule | Detail |
|---|---|
| Exact names only | `COMMAND.md`, not `command.md` |
| Unrecognised → warning | never an exception |
| Processed files → `_INBOX/_applied/` | never deleted |
| `REPLY.md` is overwritten | archive the previous one first |
| `Date:` field orders commands | file `modifiedTime` if absent |

## Step 3 — `fixdocs.py` (new module, ~150 lines)

Writes `FIX_<VideoName>.md` on every rejection.

```python
def write_fix_doc(drive, rejected_folder_id, video, inspection, score) -> str
def list_fix_docs(drive, folder_ids) -> list[FixDoc]
def is_resubmission(drive, video, fix_doc) -> bool   # modifiedTime compare
```

Format is in `04_FIXED_DOCUMENTS.md` §4. Must include:

- score and bar
- blocking defects with timestamp + problem + fix + verify
- minor defects
- what was good
- the re-submission steps (keep the same filename!)

## Step 4 — `notes.py` (new module, ~120 lines)

Appends to `_CHANNEL_NOTES.md` on rejection.

```python
def append_rejection_notes(drive, raw_folder_id, video, inspection) -> None
def extract_banned_patterns(notes_text) -> list[Pattern]
def is_known_mistake(inspection, patterns) -> Defect | None
```

**Critical:** never rewrite the `## Standing rules` section. Append below the
`<!-- The Uploader appends below this line. -->` marker.

`extract_banned_patterns` turns past defects into checks for the next video.
That is what makes the learning loop real rather than decorative.

## Step 5 — Inspector upgrade (~300 lines)

`ai_analyzer.py` must return defects with timestamps.

```python
@dataclass
class Defect:
    timestamp: str      # "00:12"
    layer: str          # visual | audio | text | content | compliance
    severity: str       # blocking | major | minor
    problem: str
    fix: str

@dataclass
class Inspection:
    score: int
    breakdown: dict[str, int]
    defects: list[Defect]
    instant_fail: str | None
    summary: str
```

Prompt additions:

- give Gemini the `.seo.md` so it checks against the claim
- give it `_CHANNEL_NOTES.md` so it checks against known mistakes
- demand the defect format with timestamps
- ask for `observed_moments` so the report can cite what it saw

## Step 6 — `schedule.py` upgrades (~80 lines)

| Feature | Config key |
|---|---|
| Rest day | `rest_day: "sunday"` |
| Buffer monitor | computed from the ledger |
| Per-project quota split | `quota_project` per channel |

## Step 7 — `buffer.py` (new, ~120 lines)

```python
def days_of_cover(ledger, channel, slots_per_day) -> int
def needs_restock(days: int) -> bool          # < 20
def restock_priority(days: int) -> str        # normal | low | critical
```

Wire into the nightly report. Any channel under 20 days gets a RESTOCK note in
`REPLY.md`.

## Step 8 — `branding.py` (new, ~180 lines)

Verifies a channel's branding pack on its first upload. **Warns, never blocks.**

```python
@dataclass
class BrandingCheck:
    has_pack: bool
    name_available: bool | None
    profile_ok: bool
    banner_ok: bool
    description_ok: bool
    email_present: bool
    keywords_ok: bool
    warnings: list[str]


def check_branding(drive, raw_folder_id) -> BrandingCheck
def parse_brand_text(text: str) -> dict
def png_dimensions(bytes) -> tuple[int, int]
```

Checks:

```
profile_800.png        == 800x800, <= 4 MB
banner_2560x1440.png   == 2560x1440, <= 6 MB
_BRAND.txt             contains "xefacts1@gmail.com"
                       contains a 404/available result line
                       contains 15-20 comma-separated keywords
description            <= 1000 characters
```

Add to the nightly report under `## Branding`:

```
| Channel | Pack | DP | Banner | Email | Status |
| finance | ✅   | ✅ | ✅     | ✅    | ok     |
| gaming  | ✅   | ✅ | ❌     | ✅    | banner missing 2560x1440 |
```

## Step 9 — `channel_state.py` (new, ~200 lines)

The state machine from `14_CHANNEL_MANAGEMENT.md` §3.

```python
class State(Enum):
    IDLE = "idle"
    INSPECTING = "inspecting"
    REJECTED = "rejected"
    SCORED = "scored"
    DUPLICATE = "duplicate"
    QUEUED = "queued"
    HELD = "held"
    UPLOADED = "uploaded"

def rank_candidates(videos, slots) -> list[Candidate]
def check_quota(project, units_needed) -> bool
def next_slot(now, channel_cfg) -> datetime   # honours rest_day
```

Ranking order (`§4`): score desc → freshness desc → narrative fit desc →
file age asc → format match.

`next_slot` must skip the rest day:

```
if candidate day is rest_day: advance to the next non-rest day
```

## Step 10 — `tomorrow.py` (new, ~90 lines)

Writes `<channel>_Raw/_TOMORROW.md` each night with one line of guidance:
priority, topic, avoid-list, buffer status. The Builder reads it at STEP 2.5.

## Step 11 — Tests (~500 lines)

Add to `tests/`:

```
test_instructions.py
  · exact filename matching
  · unrecognised file → warning, not exception
  · Date: ordering
  · applied files move to _applied/
  · reply archived before overwrite

test_fixdocs.py
  · FIX_ name == video base name + extension + .md
  · all required sections present
  · resubmission detected by modifiedTime

test_notes.py
  · standing rules section untouched
  · append-only
  · banned patterns extracted

test_buffer.py
  · 30 days of cover at 3/day surplus
  · restock triggered under 20

test_rest_day.py
  · no publish on Sunday
  · inspection still runs
  · queue rolls to Monday

test_branding.py
  · missing pack -> warning, upload still allowed
  · wrong PNG dimensions -> warning names the size
  · description without xefacts1@gmail.com -> warning
  · 800x800 and 2560x1440 accepted

test_channel_state.py
  · HELD is retried, REJECTED is not
  · ranking: score, then freshness, then narrative fit
  · one channel failing does not raise for the others
  · next_slot skips the rest day
```

Target: keep the suite above 120 tests and green.

---

# 4. Hard Constraints For Any Code Change

```
✗ Never put a credential in a committed file
✗ Never log a token, key, or secret
✗ Never delete or trash a Drive file
✗ Never publish outside the fixed slots
✗ Never publish on the rest day
✗ Never upload more than once per channel per day
✗ Never retry a rejection
✗ Never upload a video that was not inspected
✗ Never lose an upload ledger entry (abort on write failure)
```

## 4.1 The abort rule

If `videos.insert` succeeded but the ledger write failed, **abort the run**.
A missing ledger entry causes a duplicate upload on the next run. That is
worse than a missing day.

## 4.2 The simulation rule

Every feature must work under `--simulate` with no network. The CI runs
`pytest` and `yt-boost --simulate` on every PR.

---

# 5. Definition Of Done

A PR is done when:

```
[ ] pytest green, no regressions
[ ] --simulate passes
[ ] CI green
[ ] docs/ updated to match the code
[ ] no secret in the diff (hygiene test)
[ ] the feature works with 1 channel and with 15
[ ] failure paths tested (quota, missing token, unreachable Drive)
```

---

# 5.1 New modules at a glance

| Module | Lines | Depends on | Purpose |
|---|---|---|---|
| `instructions.py` | ~200 | drive | read `_INBOX/`, write `REPLY.md` |
| `fixdocs.py` | ~150 | drive | `FIX_<Video>.<ext>.md` |
| `notes.py` | ~120 | drive | `_CHANNEL_NOTES.md` write-back |
| `branding.py` | ~180 | drive, PIL | verify `_BRANDING/` |
| `channel_state.py` | ~200 | ledger, sequencer | state machine + ranking |
| `buffer.py` | ~120 | ledger | days of cover + restock |
| `tomorrow.py` | ~90 | drive, reports | per-channel daily hint |

Total: ~1,060 lines of new code, plus tests.

# 6. Where The Specification Lives

| Question | File |
|---|---|
| What should the agent do? | `03_UPLOADER_SYSTEM.md` |
| How do the files fit together? | `04_FIXED_DOCUMENTS.md` |
| What is the folder layout? | `05_DRIVE_LAYOUT.md` |
| What are the volume rules? | `06_VOLUME_AND_SCHEDULE.md` |
| What are the sound rules? | `07_SOUND_DESIGN.md` |
| What are the thumbnail rules? | `08_THUMBNAIL_PSYCHOLOGY.md` |
| How is it all configured? | `09_SETUP_GUIDE.md` |
| How are scripts written? | `11_SCRIPT_WRITING_ENGINE.md` |
| How is sound designed? | `12_SOUND_DIRECTOR.md` |
| How is a channel branded? | `13_CHANNEL_BRANDING.md` |
| How are channels managed? | `14_CHANNEL_MANAGEMENT.md` |

**This ZIP is the specification. The repository is the implementation.**

If they disagree, the ZIP wins, and the repository is updated to match.
