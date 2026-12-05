"""Tests for atomic persistent JSON state ledger management."""

from __future__ import annotations

import json
from pathlib import Path

from yt_pipeline.models import CandidatePackage, SEOMetadata
from yt_pipeline.state_ledger import StateLedger


def _sample_candidate(fid: str = "drive-1") -> CandidatePackage:
    return CandidatePackage(
        drive_file_id=fid,
        filename="budgeting.mp4",
        file_sha256="a" * 64,
        duration_sec=95.0,
        quality_score=91,
        canonical_topic="zero based budgeting system",
        theme_cluster="personal-budgeting",
        angle="monthly allocation template",
        subtopics=["fixed expenses", "sinking funds"],
        keywords=["zero based budget", "monthly cash flow", "sinking funds"],
        difficulty_level="foundational",
        prerequisite_topics=[],
        next_logical_topics=["emergency fund sizing"],
        summary="Explains zero-based budgeting step by step.",
        seo=SEOMetadata(
            title="Zero-Based Budgeting Explained With Real Monthly Numbers",
            description="Detailed walkthrough...",
            tags=["zero based budget", "monthly budget", "sinking funds"],
            category_id="27",
        ),
        embedding=[0.1, 0.2, 0.3],
    )


def test_ledger_atomic_persistence_and_tracking(tmp_path: Path):
    ledger_path = tmp_path / "state" / "published_history.json"
    ledger = StateLedger(ledger_path, niche="personal finance")

    cand = _sample_candidate("drive-01")
    ledger.upsert_queued(cand)
    assert ledger.is_drive_file_tracked("drive-01") is True
    assert len(ledger.queued) == 1

    ledger.record_published(
        cand,
        youtube_video_id="yt_abc123",
        privacy_status="private",
        scheduled_publish_at="2026-11-30T19:00:00Z",
        scheduled_slot_key="2026-11-30 14",
    )
    ledger.record_rejected(
        drive_file_id="drive-02",
        filename="bad.mp4",
        category="QUALITY_TECHNICAL",
        reason="Severe blur detected; leaked key AIzaSyD0123456789abcdefghijkLMNOPQRST",
        metrics={"blur": 4.2},
    )
    ledger.record_run_stats(mode="live", summary="uploaded=1 rejected=1")
    ledger.save()

    # Reload from disk and verify integrity & secret redaction
    reloaded = StateLedger(ledger_path)
    assert len(reloaded.published) == 1
    assert len(reloaded.queued) == 0
    assert len(reloaded.rejected) == 1
    assert reloaded.published[0]["youtube_video_id"] == "yt_abc123"
    assert reloaded.booked_schedule_slots() == {"2026-11-30 14"}
    assert "AIzaSyD0123" not in reloaded.rejected[0]["reason"]
    assert "[REDACTED]" in reloaded.rejected[0]["reason"]

    raw_json = json.loads(ledger_path.read_text(encoding="utf-8"))
    assert raw_json["schema_version"] == 2
    assert raw_json["run_stats"]["total_runs"] == 1
