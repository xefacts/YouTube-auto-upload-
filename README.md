# Autonomous YouTube Auto-Upload Pipeline

A modular, public-repository-safe, mobile-first automation system powered by **GitHub Actions (free public runners)**, **Google Drive API v3**, **OpenCV + FFmpeg technical A/V quality gates**, **Gemini Multimodal AI**, **semantic topic deduplication**, **narrative sequencing**, and **YouTube Data API v3**.

> **Zero PC required:** Configure secrets and trigger `simulate` / `doctor` / `dry_run` / `live` runs straight from a mobile browser or the GitHub Mobile app. See [`docs/STEP_BY_STEP_ROMAN_URDU.md`](docs/STEP_BY_STEP_ROMAN_URDU.md) (Roman Urdu) or [`docs/MOBILE_SETUP_CHECKLIST.md`](docs/MOBILE_SETUP_CHECKLIST.md) (English).

> **Running a 15-channel agent studio?** See [`docs/agents/00_ARCHITECTURE.md`](docs/agents/00_ARCHITECTURE.md) — two Gemini agents (a **Builder** per channel that produces videos, and a **Controller** that scores, schedules and publishes), four shared documents, and a Drive-based command channel.

> **Planning 15+ channels with a production team?** See [`docs/MASTER_SYSTEM_DESIGN.md`](docs/MASTER_SYSTEM_DESIGN.md) for the full multi-agent architecture and [`docs/prompts/`](docs/prompts/) for the copy-paste master prompts (Video Generator, Inspector, SEO, Thumbnail, Director).

> **Multiple channels?** One `CHANNELS_JSON` secret drives an unlimited number of YouTube channels, each with its own Drive folder, OAuth token, ledger, niche, and publish schedule. See [`docs/MULTI_CHANNEL_AND_SHEETS.md`](docs/MULTI_CHANNEL_AND_SHEETS.md).

> **Review SEO in a spreadsheet?** Set `SEO_SHEET_ID` and the pipeline uses your Sheet's title/description/tags first, falling back to Gemini for anything you leave blank.

---

## Architecture Overview

```text
Google Drive Folder (watched inbox)
        │
        ▼
[1] Streamed Ephemeral Download (1 video on disk at a time; immediate cleanup in finally)
        │
        ▼
[2] Local Technical A/V Quality Gate (Zero API cost)
    ├─ Corrupt / truncated container check + SHA-256 duplicate binary check
    ├─ Duration & resolution guard
    ├─ Multi-point black/blank frame ratio + Laplacian blur + frozen stream check
    └─ FFmpeg audio track presence, silence (-55 dB), and clipping distortion check
        │ (extracts timestamp-labeled storyboard + keyframes + compact audio)
        ▼
[3] Multimodal Gemini Review & Deep Video-Specific SEO
    ├─ Visual + audio content quality score (0-100) & off-topic/incomplete rejection
    ├─ Deep video-grounded title, description, verified chapters, tags & category
    ├─ Programmatic Anti-Generic SEO Guard (+ automatic 1-shot grounded repair)
    └─ Topic intelligence (canonical topic, theme cluster, difficulty, prereqs, next topics)
        │
        ▼
[4] Multi-Layer Topic Deduplication (against published + queued + current batch)
    └─ File ID · SHA-256 · normalized canonical topic · lexical/keyword cosine · semantic embeddings
        │
        ▼
[5] Smart Narrative Sequencer & Channel Pacing
    ├─ Cooldown hours & daily upload cap (quality + consistency over spam)
    ├─ Foundational -> Intermediate -> Advanced progression & prerequisite ordering
    ├─ Logical continuity boost (next_logical_topics) & theme diversity anti-repetition
    └─ Peak-slot scheduling (optional RFC3339 publishAt)
        │
        ▼
[6] YouTube Data API v3 Resumable Upload + Atomic State Ledger Update
    ├─ Daily quota guard + exponential backoff retries
    ├─ Immediate atomic write to state/published_history.json (committed with [skip ci])
    ├─ Optional Drive move to Processed / Rejected folders
    └─ Immediate deletion of all temporary media + Mobile Markdown Job Summary
```

---

## Repository Structure

```text
.
├── main.py                              # Clean CLI entrypoint
├── yt_pipeline/
│   ├── config.py                        # Typed env-driven config (zero hardcoded secrets/IDs)
│   ├── models.py                        # Dataclasses across all pipeline stages
│   ├── security.py                      # Secret redaction, credential diagnostics, safe SHA-256 fingerprints
│   ├── retry.py                         # Exponential backoff + jitter & API QuotaTracker
│   ├── media_cleanup.py                 # Guaranteed per-video temp workspace cleanup + disk guard
│   ├── media_inspector.py               # OpenCV + FFmpeg technical A/V quality gate & storyboard builder
│   ├── ai_analyzer.py                   # Gemini REST multimodal review + Deep SEO + Anti-Generic Guard
│   ├── state_ledger.py                  # Atomic Git-tracked state/published_history.json manager
│   ├── deduplicator.py                  # 4-layer exact + lexical + semantic embedding deduplication
│   ├── sequencer.py                     # Narrative progression, prerequisites, theme diversity & pacing
│   ├── drive_client.py                  # Google Drive v3 folder watcher & chunked downloader
│   ├── youtube_uploader.py              # YouTube Data API v3 OAuth + quota-guarded resumable uploader
│   ├── orchestrator.py                  # End-to-end streaming orchestrator + mobile Markdown summary
│   ├── simulation.py                    # Built-in zero-secret offline simulation with real synthetic MP4s
│   └── cli.py                           # CLI command router
├── state/
│   └── published_history.json           # Persistent public-safe channel ledger
├── .github/workflows/
│   ├── ci_tests.yml                     # Zero-secret CI: hygiene audit + unit/integration tests + simulation
│   └── youtube_pipeline.yml             # Scheduled & mobile-dispatched Drive -> YouTube pipeline
├── docs/
│   ├── STEP_BY_STEP_ROMAN_URDU.md       # Zero-PC setup guide in Roman Urdu (exact taps & links)
│   ├── MULTI_CHANNEL_AND_SHEETS.md      # Multi-channel CHANNELS_JSON + Google Sheets SEO override
│   └── MOBILE_SETUP_CHECKLIST.md        # Step-by-step no-PC setup & GitHub Secrets guide
├── tests/                               # Comprehensive unit, integration & binary media test suite
├── .env.example                         # Environment variable reference (placeholder values only)
└── .gitignore                           # Strict public-repo safety (blocks all secrets & video files)
```

---

## Public Repo Safety Guarantees

- **Zero hardcoded secrets or private folder IDs** anywhere in code or workflows (enforced by automated static secret-hygiene tests in CI).
- **Automatic log redaction** strips loaded secrets and Google key/token patterns (`AIza...`, `ya29...`, `1//...`, PEM private keys) from logs, errors, step summaries, and ledger entries.
- **Immediate ephemeral cleanup:** Only 1 video is downloaded onto the runner at a time inside an isolated temporary workspace that is deleted immediately in a `finally` block after inspection or upload — plus a final workflow cleanup sweep (`if: always()`).
- **Safe default triggers:** Manual `workflow_dispatch` defaults to `mode: dry_run` and `privacy_status: private`. Scheduled runs pause cleanly with a notice until your secrets are configured.

---

## Mobile GitHub Actions Controls

Open **Actions -> YouTube Auto-Upload Pipeline -> Run workflow**:

| Mode | Uploads to YouTube? | Mutates Ledger? | Purpose |
| --- | --- | --- | --- |
| `simulate` | No | No | Zero-secret end-to-end test using synthetic MP4 videos |
| `doctor` | No | No | Live check of Drive, Gemini, YouTube OAuth, ffmpeg, and disk |
| `dry_run` *(default)* | No | No | Full Drive + quality + AI SEO + dedupe + sequencing preview |
| `live` | **Yes** | **Yes** | Uploads approved picks and commits `state/published_history.json` |

---

## Local Commands (Optional)

```bash
pip install -r requirements-dev.txt
pytest -v                              # Run full unit + integration + hygiene test suite
python main.py --simulate              # Run 2-cycle offline E2E simulation on real synthetic MP4s
python main.py --inspect sample.mp4    # Inspect a single local video with the technical quality gate
python main.py --validate-config       # Offline check of secrets & ledger schema
DRY_RUN=true python main.py --doctor   # Preflight live API diagnostics
python main.py --views-report          # Public views/likes report for every published video (no credentials)
python main.py --set-private VIDEO_ID  # Cancel scheduled publishing and keep one video private
python main.py --delete VIDEO_ID       # Permanently delete one uploaded video (irreversible)
```

Long videos arrive as numbered parts (`<name> part 1.mp4`, `part 2.mp4`, ...)
and are stitched into one video automatically — full file-format spec for the
video generation agent: `docs/VIDEO_GENERATION_PROMPT.md`. The quality gate
can be switched off entirely with `QUALITY_GATE_ENABLED=false`.
