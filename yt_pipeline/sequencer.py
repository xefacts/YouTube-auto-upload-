"""Smart narrative sequencing, channel health pacing, and peak-slot scheduler.

Ensures the channel flows naturally instead of spamming uploads or jumping erratically:
  - Enforces minimum cooldown hours between uploads & daily upload cap (low noise)
  - Orders foundational -> intermediate -> advanced progression per theme cluster
  - Defers videos whose prerequisite_topics are waiting in the queue to publish first
  - Boosts natural follow-up videos matching the latest video's next_logical_topics
  - Prevents repetitive back-to-back monotony via theme diversity cooldown
  - Assigns optional US peak-traffic YouTube publishAt slots cleanly without collisions
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Any, Iterable

import pytz

from yt_pipeline.config import PipelineConfig
from yt_pipeline.deduplicator import normalize_canonical_topic, tokenize
from yt_pipeline.models import (
    DIFFICULTY_ORDER,
    CandidatePackage,
    SequencedPick,
    SequencingPlan,
)


def parse_iso_utc(raw: str) -> datetime | None:
    text = (raw or "").strip()
    if not text:
        return None
    try:
        if text.endswith("Z"):
            return datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        dt = datetime.fromisoformat(text)
        return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


_MODIFIER_TOKENS: frozenset[str] = frozenset(
    {"basic", "intermediate", "advanced", "strategy", "plan", "system", "framework"}
)


def _core_topic_tokens(text: str) -> set[str]:
    tokens = set(tokenize(text))
    core = tokens - _MODIFIER_TOKENS
    return core if core else tokens


def _topic_matches_any(topic_text: str, targets: Iterable[str]) -> bool:
    cand_tokens = _core_topic_tokens(topic_text)
    if not cand_tokens:
        return False
    for target in targets:
        target_tokens = _core_topic_tokens(target)
        if not target_tokens:
            continue
        shared = len(cand_tokens & target_tokens)
        if shared == 0:
            continue
        dice = (2.0 * shared) / (len(cand_tokens) + len(target_tokens))
        if dice >= 0.72:
            return True
        # Allow a concise 2+ word target phrase that appears completely inside a longer descriptor
        if len(target_tokens) >= 2 and target_tokens.issubset(cand_tokens):
            return True
    return False


def _difficulty_rank(level: str) -> int:
    return DIFFICULTY_ORDER.get((level or "").strip().lower(), 0)


def slot_key(moment: datetime) -> str:
    return f"{moment.strftime('%Y-%m-%d')} {moment.hour:02d}"


def to_rfc3339_utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def compute_next_publish_slots(
    count: int,
    *,
    now_utc: datetime,
    tz_name: str = "America/New_York",
    slot_hours: tuple[int, ...] = (14, 20),
    max_per_day: int = 2,
    booked_slots: Iterable[str] = (),
    min_lead_minutes: int = 15,
) -> list[datetime]:
    """Select the next open peak publish slots in the configured timezone."""
    if count <= 0:
        return []
    tz = pytz.timezone(tz_name)
    now_local = now_utc.astimezone(tz)
    booked = {str(s).strip() for s in booked_slots if str(s).strip()}
    per_day = Counter(s.split(" ")[0] for s in booked if " " in s)
    hours = tuple(sorted(set(slot_hours))) or (14, 20)

    picks: list[datetime] = []
    for day_offset in range(14):
        day = now_local.date() + timedelta(days=day_offset)
        day_iso = day.strftime("%Y-%m-%d")
        used = per_day.get(day_iso, 0)
        remaining_day = max(0, max_per_day - used)
        if remaining_day <= 0:
            continue
        for hour in hours:
            candidate_slot = tz.localize(datetime(day.year, day.month, day.day, hour, 0, 0))
            if slot_key(candidate_slot) in booked:
                continue
            if candidate_slot <= now_local + timedelta(minutes=min_lead_minutes):
                continue
            picks.append(candidate_slot)
            booked.add(slot_key(candidate_slot))
            remaining_day -= 1
            if remaining_day <= 0 or len(picks) >= count:
                break
        if len(picks) >= count:
            break
    return picks[:count]


def _check_pacing_capacity(
    published_history: list[dict[str, Any]],
    now_utc: datetime,
    config: PipelineConfig,
) -> tuple[int, str]:
    """Determine how many videos can safely upload right now without spamming the channel."""
    recent_24h = 0
    latest_ts: datetime | None = None
    # One YouTube video = one upload, even when it was stitched from several
    # part files (each part is its own ledger entry with the same video id).
    counted_video_ids: set[str] = set()

    for entry in published_history:
        ts = parse_iso_utc(str(entry.get("published_at") or ""))
        if ts is None:
            continue
        if latest_ts is None or ts > latest_ts:
            latest_ts = ts
        if (now_utc - ts) < timedelta(hours=24) and ts <= now_utc + timedelta(minutes=5):
            video_id = str(entry.get("youtube_video_id") or "")
            if video_id:
                if video_id in counted_video_ids:
                    continue
                counted_video_ids.add(video_id)
            recent_24h += 1

    remaining_daily = max(0, config.max_uploads_per_day - recent_24h)
    if remaining_daily <= 0:
        return (
            0,
            f"Daily pacing cap reached ({recent_24h}/{config.max_uploads_per_day} uploads in last 24h); "
            "approved videos held cleanly in queue.",
        )

    if latest_ts is not None and config.min_hours_between_uploads > 0:
        hours_since = (now_utc - latest_ts).total_seconds() / 3600.0
        if 0 <= hours_since < config.min_hours_between_uploads:
            remaining_wait = config.min_hours_between_uploads - hours_since
            return (
                0,
                f"Channel pacing cooldown active (last upload {hours_since:.1f}h ago; "
                f"waiting {remaining_wait:.1f}h more to reach {config.min_hours_between_uploads:.1f}h spacing).",
            )

    allowed = min(config.max_uploads_per_run, remaining_daily)
    return (
        allowed,
        f"Pacing healthy: up to {allowed} upload(s) eligible this run "
        f"({recent_24h}/{config.max_uploads_per_day} used in last 24h).",
    )


def _score_candidate(
    candidate: CandidatePackage,
    remaining_pool: list[CandidatePackage],
    virtual_history: list[dict[str, Any]],
    now_utc: datetime,
    config: PipelineConfig,
) -> tuple[bool, float, list[str], str]:
    """Evaluate one candidate's narrative fit against current channel history and sibling queue.

    Returns (blocked_by_prereq, score, rationale_list, hold_reason_if_not_picked).
    """
    rationale: list[str] = []
    score = 0.0

    published_topics = [
        str(e.get("canonical_topic") or "")
        for e in virtual_history
        if str(e.get("canonical_topic") or "").strip()
    ]
    sibling_topics = [
        other.canonical_topic
        for other in remaining_pool
        if other.drive_file_id != candidate.drive_file_id
    ]

    # 1. Prerequisite enforcement: if a prerequisite is NOT published yet AND is waiting in queue,
    #    defer this video so the foundational prerequisite goes first!
    missing_queued_prereqs: list[str] = []
    for prereq in candidate.prerequisite_topics:
        if not prereq.strip():
            continue
        already_covered = _topic_matches_any(prereq, published_topics)
        available_in_pool = _topic_matches_any(prereq, sibling_topics)
        if not already_covered and available_in_pool:
            missing_queued_prereqs.append(prereq)

    if missing_queued_prereqs:
        return (
            True,
            -1000.0,
            [f"Deferred: prerequisite '{missing_queued_prereqs[0]}' is waiting in queue first"],
            f"Held for narrative order: prerequisite '{missing_queued_prereqs[0]}' publishes first.",
        )

    # 2. Difficulty progression within the candidate's theme cluster
    cand_theme = normalize_canonical_topic(candidate.theme_cluster)
    cand_diff = _difficulty_rank(candidate.difficulty_level)

    theme_difficulties = [
        _difficulty_rank(str(e.get("difficulty_level") or "foundational"))
        for e in virtual_history
        if normalize_canonical_topic(str(e.get("theme_cluster") or "")) == cand_theme and cand_theme
    ]

    if not theme_difficulties:
        # Starting a fresh theme cluster (or brand-new channel)
        if cand_diff == 0:
            score += 35.0
            rationale.append("Foundational entry point for theme cluster (+35)")
        elif cand_diff == 1:
            score += 10.0
            rationale.append("Intermediate entry on new theme (+10)")
        else:
            score -= 35.0
            rationale.append("Advanced topic penalized before foundational coverage (-35)")
    else:
        max_pub_diff = max(theme_difficulties)
        if cand_diff == min(2, max_pub_diff + 1):
            score += 28.0
            rationale.append(
                f"Natural next difficulty step ({candidate.difficulty_level}) for theme (+28)"
            )
        elif cand_diff <= max_pub_diff:
            score += 12.0
            rationale.append(f"Reinforces established {candidate.difficulty_level} level (+12)")
        else:
            # Skipping intermediate straight to advanced
            score -= 20.0
            rationale.append("Skips intermediate step in theme progression (-20)")

    # 3. Direct narrative continuity with the most recent published video
    if virtual_history:
        last_video = virtual_history[-1]
        next_targets = list(last_video.get("next_logical_topics") or [])
        cand_descriptor = " ".join([candidate.canonical_topic] + list(candidate.keywords[:5]))
        if next_targets and _topic_matches_any(cand_descriptor, next_targets):
            score += 32.0
            rationale.append(
                f"Direct logical follow-up to '{last_video.get('canonical_topic', 'last video')}' (+32)"
            )

    # 4. Theme diversity / anti-repetition cooldown
    consecutive_same_theme = 0
    if cand_theme:
        for entry in reversed(virtual_history):
            if normalize_canonical_topic(str(entry.get("theme_cluster") or "")) == cand_theme:
                consecutive_same_theme += 1
            else:
                break

    other_themes_available = any(
        normalize_canonical_topic(other.theme_cluster) != cand_theme
        for other in remaining_pool
        if other.drive_file_id != candidate.drive_file_id
    )

    if consecutive_same_theme >= config.max_consecutive_same_theme and other_themes_available:
        score -= 45.0
        rationale.append(
            f"Theme cooldown: {consecutive_same_theme} consecutive '{candidate.theme_cluster}' videos (-45)"
        )
    elif consecutive_same_theme == 0 and virtual_history:
        score += 8.0
        rationale.append("Fresh theme rotation for channel variety (+8)")

    # 5. Quality score & gentle queue-age tie-breaker (prevents starvation)
    quality_bonus = round(candidate.quality_score * 0.20, 2)
    score += quality_bonus
    rationale.append(f"Quality score {candidate.quality_score}/100 (+{quality_bonus:.1f})")

    queued_dt = parse_iso_utc(candidate.queued_at)
    if queued_dt is not None:
        age_days = max(0.0, (now_utc - queued_dt).total_seconds() / 86400.0)
        age_bonus = round(min(10.0, age_days * 2.0), 2)
        if age_bonus > 0:
            score += age_bonus
            rationale.append(f"Queue wait age {age_days:.1f}d (+{age_bonus:.1f})")

    return False, round(score, 2), rationale, "Held for upcoming slot (lower sequence priority than selected video)."


def build_sequencing_plan(
    candidates: list[CandidatePackage],
    published_history: list[dict[str, Any]],
    config: PipelineConfig,
    *,
    now_utc: datetime | None = None,
    booked_slots: Iterable[str] = (),
) -> SequencingPlan:
    """Rank candidates into natural channel sequence and pick up to pacing capacity."""
    now = now_utc or datetime.now(timezone.utc)
    if not candidates:
        return SequencingPlan(selected=[], held=[], pacing_note="No approved candidates to sequence.")

    capacity, pacing_note = _check_pacing_capacity(published_history, now, config)
    if capacity <= 0:
        held: list[CandidatePackage] = []
        for cand in candidates:
            cand.hold_reason = pacing_note
            held.append(cand)
        return SequencingPlan(selected=[], held=held, pacing_note=pacing_note)

    remaining = list(candidates)
    virtual_history = list(published_history)
    picks: list[SequencedPick] = []
    initial_prereq_deferrals: dict[str, str] = {}

    while remaining and len(picks) < capacity:
        scored: list[tuple[bool, float, CandidatePackage, list[str], str]] = []
        for cand in remaining:
            blocked, score, rationale, hold_reason = _score_candidate(
                cand, remaining, virtual_history, now, config
            )
            if blocked and cand.drive_file_id not in initial_prereq_deferrals:
                initial_prereq_deferrals[cand.drive_file_id] = hold_reason
            scored.append((blocked, score, cand, rationale, hold_reason))

        # Prefer non-blocked candidates first; fall back only if cyclic prerequisites exist
        unblocked = [item for item in scored if not item[0]]
        pool_to_choose = unblocked if unblocked else scored
        pool_to_choose.sort(
            key=lambda item: (
                item[1],  # sequence score desc
                item[2].quality_score,  # quality desc
                -_difficulty_rank(item[2].difficulty_level),  # foundational first on tie
                item[2].filename,
            ),
            reverse=True,
        )
        _, best_score, winner, best_rationale, _ = pool_to_choose[0]

        picks.append(
            SequencedPick(
                candidate=winner,
                sequence_score=best_score,
                rationale=best_rationale,
            )
        )
        remaining = [c for c in remaining if c.drive_file_id != winner.drive_file_id]
        virtual_history.append(
            {
                "canonical_topic": winner.canonical_topic,
                "theme_cluster": winner.theme_cluster,
                "difficulty_level": winner.difficulty_level,
                "next_logical_topics": list(winner.next_logical_topics),
                "published_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
            }
        )

    # Annotate hold reasons for any remaining candidates kept in queue
    held_list: list[CandidatePackage] = []
    for cand in remaining:
        blocked, _, _, hold_reason = _score_candidate(cand, remaining, virtual_history, now, config)
        if blocked:
            cand.hold_reason = hold_reason
        elif cand.drive_file_id in initial_prereq_deferrals:
            cand.hold_reason = initial_prereq_deferrals[cand.drive_file_id]
        else:
            cand.hold_reason = (
                f"Queued for next cycle (run cap {capacity} reached; preserves channel pacing)."
            )
        held_list.append(cand)

    # Optionally assign future peak publish slots for scheduled private uploads
    if config.enable_scheduled_publish and config.youtube_privacy_status == "private":
        slots = compute_next_publish_slots(
            len(picks),
            now_utc=now,
            tz_name=config.schedule_timezone,
            slot_hours=config.schedule_slot_hours,
            max_per_day=config.max_uploads_per_day,
            booked_slots=booked_slots,
        )
        for pick, slot_dt in zip(picks, slots):
            pick.scheduled_publish_at_utc = to_rfc3339_utc(slot_dt)
            pick.scheduled_label = slot_dt.strftime("%Y-%m-%d %H:%M %Z")

    return SequencingPlan(selected=picks, held=held_list, pacing_note=pacing_note)
