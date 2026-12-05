"""Tests for narrative sequencing, prerequisite ordering, theme diversity, pacing, and slot scheduling."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from yt_pipeline.config import PipelineConfig
from yt_pipeline.models import CandidatePackage, SEOMetadata
from yt_pipeline.sequencer import (
    build_sequencing_plan,
    compute_next_publish_slots,
    to_rfc3339_utc,
)


def _cand(
    fid: str,
    topic: str,
    *,
    theme: str = "index-investing",
    difficulty: str = "foundational",
    score: int = 88,
    prereqs: list[str] | None = None,
    next_topics: list[str] | None = None,
    keywords: list[str] | None = None,
    queued_at: str = "2026-11-29T12:00:00Z",
) -> CandidatePackage:
    return CandidatePackage(
        drive_file_id=fid,
        filename=f"{fid}.mp4",
        file_sha256=f"sha-{fid}",
        duration_sec=120.0,
        quality_score=score,
        canonical_topic=topic,
        theme_cluster=theme,
        angle="walkthrough",
        subtopics=[],
        keywords=keywords or topic.split(),
        difficulty_level=difficulty,
        prerequisite_topics=prereqs or [],
        next_logical_topics=next_topics or [],
        summary=f"Summary for {topic}",
        seo=SEOMetadata(title=f"Title for {topic}", description="Description", tags=["a", "b", "c"]),
        queued_at=queued_at,
    )


def test_foundational_beats_higher_scoring_advanced_on_new_channel():
    cfg = PipelineConfig(max_uploads_per_run=1, max_uploads_per_day=2, min_hours_between_uploads=12.0)
    now = datetime(2026, 11, 29, 15, 0, tzinfo=timezone.utc)

    adv = _cand("adv", "options hedging collars", theme="index-investing", difficulty="advanced", score=98)
    found = _cand("found", "index fund basics", theme="index-investing", difficulty="foundational", score=86)

    plan = build_sequencing_plan([adv, found], [], cfg, now_utc=now)
    assert len(plan.selected) == 1
    assert plan.selected[0].candidate.drive_file_id == "found"
    assert [c.drive_file_id for c in plan.held] == ["adv"]


def test_prerequisite_topic_strictly_defers_dependent_video():
    cfg = PipelineConfig(max_uploads_per_run=1, max_uploads_per_day=2)
    now = datetime(2026, 11, 29, 15, 0, tzinfo=timezone.utc)

    dependent = _cand(
        "part2",
        "tax loss harvesting mechanics",
        theme="tax-strategy",
        difficulty="foundational",
        score=99,
        prereqs=["capital gains tax basics"],
    )
    prereq = _cand(
        "part1",
        "capital gains tax basics",
        theme="tax-strategy",
        difficulty="foundational",
        score=84,
    )

    plan = build_sequencing_plan([dependent, prereq], [], cfg, now_utc=now)
    assert plan.selected[0].candidate.drive_file_id == "part1"
    assert plan.held[0].drive_file_id == "part2"
    assert "prerequisite" in plan.held[0].hold_reason.lower()


def test_next_logical_topic_gets_continuity_boost_after_last_video():
    cfg = PipelineConfig(max_uploads_per_run=1, max_uploads_per_day=2, min_hours_between_uploads=12.0)
    now = datetime(2026, 11, 29, 18, 0, tzinfo=timezone.utc)

    history = [
        {
            "canonical_topic": "emergency fund basics",
            "theme_cluster": "personal-savings",
            "difficulty_level": "foundational",
            "next_logical_topics": ["index fund investing for beginners"],
            "published_at": (now - timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
    ]
    unrelated = _cand("u1", "credit card points valuation", theme="credit-cards", difficulty="foundational", score=92)
    followup = _cand("f1", "index fund investing for beginners", theme="index-investing", difficulty="intermediate", score=88)

    plan = build_sequencing_plan([unrelated, followup], history, cfg, now_utc=now)
    assert plan.selected[0].candidate.drive_file_id == "f1"
    assert any("follow-up" in r.lower() for r in plan.selected[0].rationale)


def test_theme_diversity_cooldown_avoids_three_back_to_back_same_theme():
    cfg = PipelineConfig(
        max_uploads_per_run=1,
        max_uploads_per_day=2,
        min_hours_between_uploads=12.0,
        max_consecutive_same_theme=2,
    )
    now = datetime(2026, 11, 29, 18, 0, tzinfo=timezone.utc)
    history = [
        {
            "canonical_topic": "sp500 basics",
            "theme_cluster": "index-investing",
            "difficulty_level": "foundational",
            "published_at": (now - timedelta(hours=48)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        },
        {
            "canonical_topic": "international etf allocation",
            "theme_cluster": "index-investing",
            "difficulty_level": "intermediate",
            "published_at": (now - timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        },
    ]

    third_same = _cand("same3", "dividend vs growth index funds", theme="index-investing", difficulty="intermediate", score=95)
    fresh_theme = _cand("fresh", "roth ira tax rules", theme="tax-strategy", difficulty="foundational", score=88)

    plan = build_sequencing_plan([third_same, fresh_theme], history, cfg, now_utc=now)
    assert plan.selected[0].candidate.drive_file_id == "fresh"


def test_pacing_cooldown_and_daily_cap_hold_videos_cleanly():
    cfg = PipelineConfig(max_uploads_per_run=1, max_uploads_per_day=2, min_hours_between_uploads=12.0)
    now = datetime(2026, 11, 29, 18, 0, tzinfo=timezone.utc)
    cand = _cand("c1", "debt avalanche method", theme="debt-payoff")

    # Last upload only 3 hours ago -> cooldown active
    too_recent = [{"canonical_topic": "old", "published_at": (now - timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M:%SZ")}]
    plan_cool = build_sequencing_plan([cand], too_recent, cfg, now_utc=now)
    assert plan_cool.selected == []
    assert len(plan_cool.held) == 1
    assert "cooldown" in plan_cool.pacing_note.lower()

    # 2 uploads in last 24h -> daily cap reached
    daily_full = [
        {"canonical_topic": "old1", "published_at": (now - timedelta(hours=20)).strftime("%Y-%m-%dT%H:%M:%SZ")},
        {"canonical_topic": "old2", "published_at": (now - timedelta(hours=13)).strftime("%Y-%m-%dT%H:%M:%SZ")},
    ]
    plan_cap = build_sequencing_plan([cand], daily_full, cfg, now_utc=now)
    assert plan_cap.selected == []
    assert "daily pacing cap" in plan_cap.pacing_note.lower()


def test_peak_slot_scheduling_respects_dst_and_booked_slots():
    # Daylight saving time (EDT = UTC-4): 14:00 EDT = 18:00Z, 20:00 EDT = 00:00Z next day
    now_summer = datetime(2026, 7, 15, 16, 0, tzinfo=timezone.utc)  # 12:00 EDT
    slots = compute_next_publish_slots(
        2,
        now_utc=now_summer,
        tz_name="America/New_York",
        slot_hours=(14, 20),
        max_per_day=2,
        booked_slots={"2026-07-15 14"},
    )
    assert [to_rfc3339_utc(s) for s in slots] == ["2026-07-16T00:00:00Z", "2026-07-16T18:00:00Z"]
