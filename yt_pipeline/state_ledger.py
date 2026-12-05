"""Persistent public-safe JSON state ledger (state/published_history.json)."""

from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from yt_pipeline.models import CandidatePackage
from yt_pipeline.security import redact_secrets

SCHEMA_VERSION = 2


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def empty_ledger(niche: str = "") -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "updated_at": None,
        "channel": {
            "niche": niche or "configurable via CHANNEL_NICHE",
            "ledger_notes": (
                "Persistent public-safe state ledger tracking uploaded videos, semantic topics, "
                "queued videos, and rejected files. Zero secrets or private media are ever stored here."
            ),
        },
        "published": [],
        "queued": [],
        "rejected": [],
        "run_stats": {
            "total_runs": 0,
            "last_run_at": None,
            "last_run_mode": None,
            "last_run_summary": None,
        },
    }


class StateLedger:
    """Loads, queries, mutates, and atomically persists state/published_history.json."""

    def __init__(self, path: Path, *, niche: str = "") -> None:
        self.path = path
        self.niche = niche
        self.data: dict[str, Any] = self._load()

    def _load(self) -> dict[str, Any]:
        if not self.path.exists():
            return empty_ledger(self.niche)
        raw = self.path.read_text(encoding="utf-8")
        parsed = json.loads(raw)
        if not isinstance(parsed, dict):
            raise ValueError(f"State ledger {self.path} must be a JSON object.")
        base = empty_ledger(self.niche)
        base.update(parsed)
        base.setdefault("published", [])
        base.setdefault("queued", [])
        base.setdefault("rejected", [])
        base.setdefault("run_stats", empty_ledger(self.niche)["run_stats"])
        if self.niche:
            base.setdefault("channel", {})["niche"] = self.niche
        return base

    def save(self) -> None:
        """Atomically persist ledger to disk so interrupted runs never corrupt JSON."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.data["schema_version"] = SCHEMA_VERSION
        self.data["updated_at"] = utc_now_iso()
        serialized = json.dumps(self.data, indent=2, ensure_ascii=False) + "\n"
        # Atomic temp-file write + os.replace in the same directory
        fd, tmp_name = tempfile.mkstemp(
            dir=str(self.path.parent),
            prefix=f".{self.path.stem}_",
            suffix=".tmp",
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(serialized)
            os.replace(tmp_name, self.path)
        except Exception:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)
            raise

    # -- Queries -------------------------------------------------------------
    @property
    def published(self) -> list[dict[str, Any]]:
        return self.data["published"]

    @property
    def queued(self) -> list[dict[str, Any]]:
        return self.data["queued"]

    @property
    def rejected(self) -> list[dict[str, Any]]:
        return self.data["rejected"]

    def is_drive_file_tracked(self, drive_file_id: str) -> bool:
        """True if this exact Drive file ID is already published, queued, or rejected."""
        target = (drive_file_id or "").strip()
        if not target:
            return False
        for bucket in (self.published, self.queued, self.rejected):
            if any(str(item.get("drive_file_id", "")).strip() == target for item in bucket):
                return True
        return False

    def known_sha256_hashes(self) -> set[str]:
        hashes: set[str] = set()
        for bucket in (self.published, self.queued):
            for item in bucket:
                h = str(item.get("file_sha256", "")).strip().lower()
                if h:
                    hashes.add(h)
        return hashes

    def queued_candidates(self) -> list[CandidatePackage]:
        return [CandidatePackage.from_queue_dict(item) for item in self.queued]

    def booked_schedule_slots(self) -> set[str]:
        slots: set[str] = set()
        for entry in self.published:
            slot_key = str(entry.get("scheduled_slot_key", "")).strip()
            if slot_key:
                slots.add(slot_key)
        return slots

    # -- Mutations -----------------------------------------------------------
    def record_published(
        self,
        candidate: CandidatePackage,
        *,
        youtube_video_id: str,
        privacy_status: str,
        published_at: str | None = None,
        scheduled_publish_at: str = "",
        scheduled_slot_key: str = "",
    ) -> dict[str, Any]:
        # Remove from queue if previously queued
        self.remove_from_queue(candidate.drive_file_id)
        entry = {
            "drive_file_id": candidate.drive_file_id,
            "file_sha256": candidate.file_sha256,
            "filename": candidate.filename,
            "youtube_video_id": youtube_video_id,
            "youtube_url": f"https://youtu.be/{youtube_video_id}" if youtube_video_id else "",
            "privacy_status": privacy_status,
            "canonical_topic": candidate.canonical_topic,
            "theme_cluster": candidate.theme_cluster,
            "angle": candidate.angle,
            "subtopics": list(candidate.subtopics),
            "keywords": list(candidate.keywords),
            "difficulty_level": candidate.difficulty_level,
            "prerequisite_topics": list(candidate.prerequisite_topics),
            "next_logical_topics": list(candidate.next_logical_topics),
            "summary": candidate.summary,
            "embedding": [round(float(v), 5) for v in candidate.embedding],
            "quality_score": candidate.quality_score,
            "seo_title": candidate.seo.title,
            "category_id": candidate.seo.category_id,
            "tags": list(candidate.seo.tags),
            "published_at": published_at or utc_now_iso(),
            "scheduled_publish_at": scheduled_publish_at,
            "scheduled_slot_key": scheduled_slot_key,
            "model_used": candidate.model_used,
        }
        self.published.append(entry)
        return entry

    def upsert_queued(self, candidate: CandidatePackage) -> None:
        if not candidate.queued_at:
            candidate.queued_at = utc_now_iso()
        self.remove_from_queue(candidate.drive_file_id)
        self.queued.append(candidate.to_queue_dict())

    def replace_queue(self, candidates: list[CandidatePackage]) -> None:
        now = utc_now_iso()
        serialized: list[dict[str, Any]] = []
        for cand in candidates:
            if not cand.queued_at:
                cand.queued_at = now
            serialized.append(cand.to_queue_dict())
        self.data["queued"] = serialized

    def remove_from_queue(self, drive_file_id: str) -> None:
        self.data["queued"] = [
            item
            for item in self.queued
            if str(item.get("drive_file_id", "")) != drive_file_id
        ]

    def record_rejected(
        self,
        *,
        drive_file_id: str,
        filename: str,
        category: str,  # QUALITY_TECHNICAL | QUALITY_AI | DUPLICATE_TOPIC | SEO_INVALID
        reason: str,
        file_sha256: str = "",
        canonical_topic: str = "",
        quality_score: int | None = None,
        metrics: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        self.remove_from_queue(drive_file_id)
        # Replace prior rejection record for same file ID if re-evaluated
        self.data["rejected"] = [
            item
            for item in self.rejected
            if str(item.get("drive_file_id", "")) != drive_file_id
        ]
        entry = {
            "drive_file_id": drive_file_id,
            "file_sha256": file_sha256,
            "filename": filename,
            "category": category,
            "reason": redact_secrets(reason)[:500],
            "canonical_topic": canonical_topic,
            "quality_score": quality_score,
            "metrics": metrics or {},
            "rejected_at": utc_now_iso(),
        }
        self.rejected.append(entry)
        return entry

    def record_run_stats(self, *, mode: str, summary: str) -> None:
        stats = self.data.setdefault("run_stats", {})
        stats["total_runs"] = int(stats.get("total_runs") or 0) + 1
        stats["last_run_at"] = utc_now_iso()
        stats["last_run_mode"] = mode
        stats["last_run_summary"] = redact_secrets(summary)[:400]
