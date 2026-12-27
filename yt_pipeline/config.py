"""Typed environment-driven configuration with zero hardcoded secrets or private IDs."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping


def _env_str(env: Mapping[str, str], *names: str, default: str = "") -> str:
    for name in names:
        val = env.get(name)
        if val is not None and val.strip() != "":
            return val.strip()
    return default


def _env_int(env: Mapping[str, str], name: str, default: int) -> int:
    raw = env.get(name, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise ValueError(f"Environment variable {name} must be an integer, got {raw!r}") from exc


def _env_float(env: Mapping[str, str], name: str, default: float) -> float:
    raw = env.get(name, "").strip()
    if not raw:
        return default
    try:
        return float(raw)
    except ValueError as exc:
        raise ValueError(f"Environment variable {name} must be a number, got {raw!r}") from exc


def _env_bool(env: Mapping[str, str], name: str, default: bool) -> bool:
    raw = env.get(name, "").strip().lower()
    if not raw:
        return default
    if raw in {"1", "true", "yes", "on"}:
        return True
    if raw in {"0", "false", "no", "off"}:
        return False
    raise ValueError(f"Environment variable {name} must be boolean (true/false), got {raw!r}")


def _env_int_tuple(env: Mapping[str, str], name: str, default: tuple[int, ...]) -> tuple[int, ...]:
    raw = env.get(name, "").strip()
    if not raw:
        return default
    hours: list[int] = []
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        hour = int(part)
        if not (0 <= hour <= 23):
            raise ValueError(f"{name} hour {hour} must be between 0 and 23")
        hours.append(hour)
    return tuple(sorted(set(hours))) or default


@dataclass(frozen=True)
class PipelineConfig:
    """All runtime parameters for the YouTube automation pipeline."""

    # Google Drive source & optional destination folders (MUST come from env/secrets; never hardcoded)
    drive_folder_id: str = ""
    drive_processed_folder_id: str = ""
    drive_rejected_folder_id: str = ""
    # Per-role Drive folders (multi-folder channels). Empty = the single
    # drive_folder_id is used for every role (legacy single-folder layout).
    shorts_folder_id: str = ""
    thumbnails_folder_id: str = ""
    seo_folder_id: str = ""

    # Credentials (provided via GitHub Secrets / env or local gitignored file paths)
    google_service_account_json: str = ""
    google_service_account_file: str = "client_secret.json"
    youtube_oauth_json: str = ""
    youtube_oauth_file: str = "youtube_token.json"
    youtube_client_id: str = ""
    youtube_client_secret: str = ""
    youtube_refresh_token: str = ""
    # Dedicated Drive OAuth token (optional). When the Drive folder lives on a
    # different Google account than the YouTube channel, mint a Drive-scope
    # refresh token for that account; the Drive client prefers it over the
    # YouTube token. The OAuth client pair falls back to the YouTube client.
    google_drive_client_id: str = ""
    google_drive_client_secret: str = ""
    google_drive_refresh_token: str = ""
    gemini_api_key: str = ""
    # Comma-separated key list for rotation; falls back to gemini_api_key.
    gemini_api_keys: str = ""
    # "role:key|key, role:key" (1-based key positions or GEMINI_KEY_N labels).
    gemini_key_roles: str = ""

    # Channel identity (multi-channel runs set this per channel; single-channel stays "")
    channel_id: str = ""

    # Google Sheets SEO override (Sheet first, Gemini fallback)
    seo_sheet_id: str = ""
    seo_sheet_tab: str = "SEO"
    seo_sheet_range: str = "A:Z"

    # Channel & YouTube metadata defaults
    # Pins the YouTube channel this token must resolve to (empty = do not enforce).
    expected_channel_id: str = ""
    channel_niche: str = "personal finance and business"
    channel_language: str = "en"
    default_youtube_category_id: str = "27"
    youtube_privacy_status: str = "private"  # private | unlisted | public
    made_for_kids: bool = False

    # Pacing & narrative sequencing
    max_uploads_per_run: int = 1
    max_uploads_per_day: int = 2
    min_hours_between_uploads: float = 12.0
    max_consecutive_same_theme: int = 2
    schedule_timezone: str = "Asia/Karachi"
    schedule_slot_hours: tuple[int, ...] = (14, 20)
    enable_scheduled_publish: bool = True

    # Technical + AI quality gates
    min_quality_score: int = 80
    min_duration_sec: float = 5.0
    # Videos longer than this count as long-form: they get a first-frame
    # custom thumbnail. Daily Shorts (<=60s) keep YouTube's auto thumbnail.
    long_video_min_sec: float = 60.0
    # Master switch for ALL quality rejections (technical gate + AI score).
    # False = never reject on quality; analyse for SEO and upload whatever arrives.
    quality_gate_enabled: bool = True
    max_duration_sec: float = 7200.0
    min_short_edge_px: int = 360
    max_black_frame_ratio: float = 0.60
    min_blur_variance: float = 25.0
    require_audio: bool = True
    min_audio_mean_db: float = -55.0
    reject_frozen_video: bool = True
    max_video_file_mb: int = 2048
    sample_frame_count: int = 8
    max_audio_extract_sec: int = 180

    # Deduplication thresholds
    dedup_lexical_threshold: float = 0.62
    dedup_embedding_threshold: float = 0.86

    # Gemini API controls
    gemini_model: str = "auto"
    gemini_api_base: str = "https://generativelanguage.googleapis.com"
    gemini_api_version: str = "v1beta"
    gemini_use_files_api: bool = False
    gemini_max_files_api_mb: int = 100
    max_gemini_model_attempts: int = 3
    enable_remote_embeddings: bool = False

    # Quota awareness
    youtube_daily_quota_limit: int = 10000
    youtube_upload_quota_cost: int = 1600
    max_gemini_calls_per_run: int = 15

    # Runtime & storage hygiene
    dry_run: bool = True
    state_ledger_path: Path = field(default_factory=lambda: Path("state/published_history.json"))
    work_dir: Path = field(default_factory=lambda: Path("work"))
    min_free_disk_mb: int = 512

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "PipelineConfig":
        source = os.environ if env is None else env
        privacy = _env_str(source, "YOUTUBE_PRIVACY_STATUS", default="private").lower()
        if privacy not in {"private", "unlisted", "public"}:
            raise ValueError(
                f"YOUTUBE_PRIVACY_STATUS must be private, unlisted, or public; got {privacy!r}"
            )
        return cls(
            drive_folder_id=_env_str(source, "GOOGLE_DRIVE_FOLDER_ID", "RAW_FOLDER_ID"),
            drive_processed_folder_id=_env_str(
                source, "GOOGLE_DRIVE_PROCESSED_FOLDER_ID", "PROCESSED_FOLDER_ID"
            ),
            drive_rejected_folder_id=_env_str(
                source, "GOOGLE_DRIVE_REJECTED_FOLDER_ID", "REJECTED_FOLDER_ID"
            ),
            google_service_account_json=_env_str(
                source, "GOOGLE_SERVICE_ACCOUNT_JSON", "GOOGLE_CREDENTIALS_JSON"
            ),
            google_service_account_file=_env_str(
                source, "GOOGLE_CREDENTIALS_FILE", default="client_secret.json"
            ),
            youtube_oauth_json=_env_str(source, "YOUTUBE_OAUTH_JSON", "YOUTUBE_TOKEN_JSON"),
            youtube_oauth_file=_env_str(source, "YOUTUBE_TOKEN_FILE", default="youtube_token.json"),
            youtube_client_id=_env_str(source, "YOUTUBE_CLIENT_ID"),
            youtube_client_secret=_env_str(source, "YOUTUBE_CLIENT_SECRET"),
            youtube_refresh_token=_env_str(source, "YOUTUBE_REFRESH_TOKEN"),
            google_drive_client_id=_env_str(source, "GOOGLE_DRIVE_CLIENT_ID"),
            google_drive_client_secret=_env_str(source, "GOOGLE_DRIVE_CLIENT_SECRET"),
            google_drive_refresh_token=_env_str(source, "GOOGLE_DRIVE_REFRESH_TOKEN"),
            gemini_api_key=_env_str(source, "GEMINI_API_KEY"),
            gemini_api_keys=_env_str(source, "GEMINI_API_KEYS"),
            gemini_key_roles=_env_str(source, "GEMINI_KEY_ROLES"),
            channel_id=_env_str(source, "CHANNEL_ID"),
            seo_sheet_id=_env_str(source, "SEO_SHEET_ID"),
            seo_sheet_tab=_env_str(source, "SEO_SHEET_TAB", default="SEO"),
            seo_sheet_range=_env_str(source, "SEO_SHEET_RANGE", default="A:Z"),
            expected_channel_id=_env_str(source, "YOUTUBE_CHANNEL_ID", default=""),
            channel_niche=_env_str(source, "CHANNEL_NICHE", default="personal finance and business"),
            channel_language=_env_str(source, "CHANNEL_LANGUAGE", default="en"),
            default_youtube_category_id=_env_str(
                source, "DEFAULT_YOUTUBE_CATEGORY_ID", default="27"
            ),
            youtube_privacy_status=privacy,
            made_for_kids=_env_bool(source, "MADE_FOR_KIDS", False),
            max_uploads_per_run=max(1, _env_int(source, "MAX_UPLOADS_PER_RUN", 1)),
            max_uploads_per_day=max(1, _env_int(source, "MAX_UPLOADS_PER_DAY", 2)),
            min_hours_between_uploads=max(
                0.0, _env_float(source, "MIN_HOURS_BETWEEN_UPLOADS", 12.0)
            ),
            max_consecutive_same_theme=max(1, _env_int(source, "MAX_CONSECUTIVE_SAME_THEME", 2)),
            schedule_timezone=_env_str(source, "SCHEDULE_TIMEZONE", default="Asia/Karachi"),
            schedule_slot_hours=_env_int_tuple(source, "SCHEDULE_SLOTS_HOURS", (14,)),
            enable_scheduled_publish=_env_bool(source, "ENABLE_SCHEDULED_PUBLISH", True),
            min_quality_score=max(0, min(100, _env_int(source, "MIN_QUALITY_SCORE", 80))),
            min_duration_sec=max(1.0, _env_float(source, "MIN_DURATION_SEC", 5.0)),
            long_video_min_sec=max(1.0, _env_float(source, "LONG_VIDEO_MIN_SEC", 60.0)),
            quality_gate_enabled=_env_bool(source, "QUALITY_GATE_ENABLED", True),
            max_duration_sec=max(10.0, _env_float(source, "MAX_DURATION_SEC", 7200.0)),
            min_short_edge_px=max(120, _env_int(source, "MIN_SHORT_EDGE_PX", 360)),
            max_black_frame_ratio=max(
                0.05, min(1.0, _env_float(source, "MAX_BLACK_FRAME_RATIO", 0.60))
            ),
            min_blur_variance=max(0.0, _env_float(source, "MIN_BLUR_VARIANCE", 25.0)),
            require_audio=_env_bool(source, "REQUIRE_AUDIO", True),
            min_audio_mean_db=_env_float(source, "MIN_AUDIO_MEAN_DB", -55.0),
            reject_frozen_video=_env_bool(source, "REJECT_FROZEN_VIDEO", True),
            max_video_file_mb=max(10, _env_int(source, "MAX_VIDEO_FILE_MB", 2048)),
            sample_frame_count=max(3, min(16, _env_int(source, "SAMPLE_FRAME_COUNT", 8))),
            max_audio_extract_sec=max(15, min(600, _env_int(source, "MAX_AUDIO_EXTRACT_SEC", 180))),
            dedup_lexical_threshold=_env_float(source, "DEDUP_LEXICAL_THRESHOLD", 0.62),
            dedup_embedding_threshold=_env_float(source, "DEDUP_EMBEDDING_THRESHOLD", 0.86),
            gemini_model=_env_str(source, "GEMINI_MODEL", default="auto"),
            gemini_api_base=_env_str(
                source, "GEMINI_API_BASE", default="https://generativelanguage.googleapis.com"
            ),
            gemini_api_version=_env_str(source, "GEMINI_API_VERSION", default="v1beta"),
            gemini_use_files_api=_env_bool(source, "GEMINI_USE_FILES_API", False),
            gemini_max_files_api_mb=max(5, _env_int(source, "GEMINI_MAX_FILES_API_MB", 100)),
            max_gemini_model_attempts=max(1, _env_int(source, "MAX_GEMINI_MODEL_ATTEMPTS", 3)),
            enable_remote_embeddings=_env_bool(source, "ENABLE_REMOTE_EMBEDDINGS", False),
            youtube_daily_quota_limit=max(
                1600, _env_int(source, "YOUTUBE_DAILY_QUOTA_LIMIT", 10000)
            ),
            youtube_upload_quota_cost=max(1, _env_int(source, "YOUTUBE_UPLOAD_QUOTA_COST", 1600)),
            max_gemini_calls_per_run=max(1, _env_int(source, "MAX_GEMINI_CALLS_PER_RUN", 15)),
            dry_run=_env_bool(source, "DRY_RUN", True),
            state_ledger_path=Path(
                _env_str(source, "STATE_LEDGER_PATH", default="state/published_history.json")
            ),
            work_dir=Path(_env_str(source, "WORK_DIR", default="work")),
            min_free_disk_mb=max(64, _env_int(source, "MIN_FREE_DISK_MB", 512)),
        )
