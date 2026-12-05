"""Structured data models shared across every pipeline stage."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


DIFFICULTY_ORDER: dict[str, int] = {
    "foundational": 0,
    "intermediate": 1,
    "advanced": 2,
}

YOUTUBE_CATEGORIES: dict[str, str] = {
    "film": "1",
    "autos": "2",
    "music": "10",
    "pets": "15",
    "sports": "17",
    "travel": "19",
    "gaming": "20",
    "people": "22",
    "comedy": "23",
    "entertainment": "24",
    "news": "25",
    "howto": "26",
    "education": "27",
    "science": "28",
    "nonprofits": "29",
}


@dataclass(frozen=True)
class DriveVideo:
    """A video discovered in the watched Google Drive folder."""

    file_id: str
    name: str
    mime_type: str = "video/mp4"
    size_bytes: int = 0
    created_time: str = ""
    modified_time: str = ""
    md5_checksum: str = ""


@dataclass
class TechnicalQualityReport:
    """Result of local zero-API-cost technical A/V inspection."""

    passed: bool
    file_size_bytes: int = 0
    file_sha256: str = ""
    duration_sec: float = 0.0
    width: int = 0
    height: int = 0
    fps: float = 0.0
    sampled_frames: int = 0
    black_frame_ratio: float = 0.0
    median_blur_variance: float = 0.0
    mean_frame_diff: float = 0.0
    has_audio: bool = False
    audio_mean_db: float | None = None
    audio_max_db: float | None = None
    failure_codes: list[str] = field(default_factory=list)
    failure_reasons: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    storyboard_path: Path | None = None
    keyframe_paths: list[Path] = field(default_factory=list)
    audio_sample_path: Path | None = None

    def summary_reason(self) -> str:
        if self.passed:
            return "Technical A/V inspection passed"
        return "; ".join(self.failure_reasons) or ", ".join(self.failure_codes) or "Technical failure"


@dataclass
class ChapterMarker:
    """A single YouTube chapter timestamp grounded in the video."""

    timestamp: str
    title: str


@dataclass
class SEOMetadata:
    """Deep, video-specific YouTube metadata generated from multimodal inspection."""

    title: str
    description: str
    tags: list[str] = field(default_factory=list)
    category_id: str = "27"
    category_name: str = "Education"
    chapters: list[ChapterMarker] = field(default_factory=list)
    language: str = "en"

    def to_dict(self) -> dict[str, Any]:
        return {
            "title": self.title,
            "description": self.description,
            "tags": list(self.tags),
            "category_id": self.category_id,
            "category_name": self.category_name,
            "chapters": [{"timestamp": c.timestamp, "title": c.title} for c in self.chapters],
            "language": self.language,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SEOMetadata":
        chapters = [
            ChapterMarker(
                timestamp=str(ch.get("timestamp", "")).strip(),
                title=str(ch.get("title", "")).strip(),
            )
            for ch in (data.get("chapters") or [])
            if isinstance(ch, dict)
        ]
        return cls(
            title=str(data.get("title", "")).strip(),
            description=str(data.get("description", "")).strip(),
            tags=[str(t).strip() for t in (data.get("tags") or []) if str(t).strip()],
            category_id=str(data.get("category_id", "27")).strip() or "27",
            category_name=str(data.get("category_name", "Education")).strip() or "Education",
            chapters=chapters,
            language=str(data.get("language", "en")).strip() or "en",
        )


@dataclass
class MultimodalAnalysis:
    """Structured multimodal evaluation & topic intelligence for one video."""

    is_usable: bool
    quality_score: int
    quality_breakdown: dict[str, int] = field(default_factory=dict)
    rejection_reason: str = ""
    canonical_topic: str = ""
    theme_cluster: str = ""
    angle: str = ""
    subtopics: list[str] = field(default_factory=list)
    keywords: list[str] = field(default_factory=list)
    difficulty_level: str = "foundational"  # foundational | intermediate | advanced
    prerequisite_topics: list[str] = field(default_factory=list)
    next_logical_topics: list[str] = field(default_factory=list)
    observed_moments: list[str] = field(default_factory=list)
    summary: str = ""
    seo: SEOMetadata | None = None
    embedding: list[float] = field(default_factory=list)
    model_used: str = ""


@dataclass
class DeduplicationResult:
    """Decision and diagnostic breakdown from multi-layer topic deduplication."""

    is_duplicate: bool
    match_type: str = "none"  # none | exact_file | canonical_topic | lexical_overlap | embedding_similarity | theme_angle_overlap
    confidence: float = 0.0
    matched_id: str = ""
    matched_topic: str = ""
    matched_source: str = ""  # published | queued | batch
    reason: str = ""
    similarity_breakdown: dict[str, float] = field(default_factory=dict)


@dataclass
class CandidatePackage:
    """An approved, non-duplicate video candidate ready for narrative sequencing."""

    drive_file_id: str
    filename: str
    file_sha256: str
    duration_sec: float
    quality_score: int
    canonical_topic: str
    theme_cluster: str
    angle: str
    subtopics: list[str]
    keywords: list[str]
    difficulty_level: str
    prerequisite_topics: list[str]
    next_logical_topics: list[str]
    summary: str
    seo: SEOMetadata
    embedding: list[float] = field(default_factory=list)
    queued_at: str = ""
    model_used: str = ""
    hold_reason: str = ""

    def to_queue_dict(self) -> dict[str, Any]:
        return {
            "drive_file_id": self.drive_file_id,
            "filename": self.filename,
            "file_sha256": self.file_sha256,
            "duration_sec": round(self.duration_sec, 2),
            "quality_score": self.quality_score,
            "canonical_topic": self.canonical_topic,
            "theme_cluster": self.theme_cluster,
            "angle": self.angle,
            "subtopics": list(self.subtopics),
            "keywords": list(self.keywords),
            "difficulty_level": self.difficulty_level,
            "prerequisite_topics": list(self.prerequisite_topics),
            "next_logical_topics": list(self.next_logical_topics),
            "summary": self.summary,
            "seo": self.seo.to_dict(),
            "embedding": [round(float(v), 5) for v in self.embedding],
            "queued_at": self.queued_at,
            "model_used": self.model_used,
            "hold_reason": self.hold_reason,
        }

    @classmethod
    def from_queue_dict(cls, data: dict[str, Any]) -> "CandidatePackage":
        return cls(
            drive_file_id=str(data["drive_file_id"]),
            filename=str(data["filename"]),
            file_sha256=str(data.get("file_sha256", "")),
            duration_sec=float(data.get("duration_sec", 0.0)),
            quality_score=int(data.get("quality_score", 0)),
            canonical_topic=str(data.get("canonical_topic", "")),
            theme_cluster=str(data.get("theme_cluster", "")),
            angle=str(data.get("angle", "")),
            subtopics=list(data.get("subtopics") or []),
            keywords=list(data.get("keywords") or []),
            difficulty_level=str(data.get("difficulty_level", "foundational")),
            prerequisite_topics=list(data.get("prerequisite_topics") or []),
            next_logical_topics=list(data.get("next_logical_topics") or []),
            summary=str(data.get("summary", "")),
            seo=SEOMetadata.from_dict(data.get("seo") or {}),
            embedding=[float(v) for v in (data.get("embedding") or [])],
            queued_at=str(data.get("queued_at", "")),
            model_used=str(data.get("model_used", "")),
            hold_reason=str(data.get("hold_reason", "")),
        )


@dataclass
class SequencedPick:
    """One selected candidate with sequencing explanation and optional publish slot."""

    candidate: CandidatePackage
    sequence_score: float
    rationale: list[str] = field(default_factory=list)
    scheduled_publish_at_utc: str = ""
    scheduled_label: str = ""


@dataclass
class SequencingPlan:
    """Complete decision output from the narrative sequencer."""

    selected: list[SequencedPick] = field(default_factory=list)
    held: list[CandidatePackage] = field(default_factory=list)
    pacing_note: str = ""


@dataclass
class ActionRecord:
    """One item's final outcome in a pipeline run for mobile-readable reporting."""

    filename: str
    drive_file_id: str
    outcome: str  # UPLOADED | DRY_RUN_READY | QUEUED | REJECTED_QUALITY | REJECTED_DUPLICATE | FAILED
    topic: str = ""
    title: str = ""
    quality_score: int | None = None
    youtube_video_id: str = ""
    scheduled_label: str = ""
    reason: str = ""


@dataclass
class RunReport:
    """Structured summary of a full pipeline execution."""

    mode: str
    started_at: str
    finished_at: str = ""
    discovered_count: int = 0
    already_tracked_count: int = 0
    analyzed_count: int = 0
    uploaded_count: int = 0
    dry_run_ready_count: int = 0
    queued_count: int = 0
    rejected_quality_count: int = 0
    rejected_duplicate_count: int = 0
    failed_count: int = 0
    bytes_cleaned_up: int = 0
    quota_used_youtube: int = 0
    quota_calls_gemini: int = 0
    pacing_note: str = ""
    records: list[ActionRecord] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
