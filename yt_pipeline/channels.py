"""Multi-channel orchestration: one repo, many YouTube channels, many Drive folders.

Design goals
------------
* **Backwards compatible** -- a repo with no ``CHANNELS_JSON`` keeps working exactly as
  before (single channel, env-driven ``PipelineConfig``).
* **Mobile friendly** -- channels are declared in one JSON secret/variable, so nothing
  has to be edited in code from a phone.
* **Isolated state** -- every channel owns its own ledger file, Drive folders, OAuth
  token, Gemini niche, pacing rules and publish slots. One channel failing must never
  stop the others.

``CHANNELS_JSON`` shape (all keys optional except ``id`` and ``long_folder_id``)::

    {
      "channels": [
        {
          "id": "finance",
          "name": "Money Matters",
          "long_folder_id": "...",
          "shorts_folder_id": "...",
          "thumbnails_folder_id": "...",
          "seo_folder_id": "...",
          "drive_processed_folder_id": "...",
          "drive_rejected_folder_id": "...",
          "youtube_client_id": "env:YOUTUBE_CLIENT_ID",
          "youtube_client_secret": "env:YOUTUBE_CLIENT_SECRET",
          "youtube_refresh_token": "env:YOUTUBE_REFRESH_TOKEN_FINANCE",
          "channel_niche": "personal finance",
          "privacy_status": "private",
          "schedule_timezone": "Asia/Karachi",
          "schedule_slots_hours": "09,15,21",
          "seo_sheet_id": "...",
          "seo_sheet_tab": "SEO"
        }
      ]
    }
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Mapping

from yt_pipeline.config import PipelineConfig
from yt_pipeline.security import parse_json_secret

_CHANNEL_ID_RE = re.compile(r"[^a-z0-9_-]+")
_ENV_REF_PREFIX = "env:"


@dataclass(frozen=True)
class ChannelDefinition:
    """One logical channel: a Drive inbox bound to one YouTube account and one ledger."""

    channel_id: str
    name: str
    drive_folder_id: str  # long-video folder (parts); also the legacy single folder
    youtube_client_id: str = ""
    youtube_client_secret: str = ""
    youtube_refresh_token: str = ""
    # Optional dedicated Drive OAuth token (folder on a different account).
    drive_client_id: str = ""
    drive_client_secret: str = ""
    drive_refresh_token: str = ""
    drive_processed_folder_id: str = ""
    drive_rejected_folder_id: str = ""
    shorts_folder_id: str = ""
    thumbnails_folder_id: str = ""
    seo_folder_id: str = ""
    channel_niche: str = ""
    channel_language: str = ""
    privacy_status: str = ""
    schedule_timezone: str = ""
    schedule_slots_hours: str = ""
    max_uploads_per_run: int = 0
    max_uploads_per_day: int = 0
    min_hours_between_uploads: float = -1.0
    min_quality_score: int = -1
    seo_sheet_id: str = ""
    seo_sheet_tab: str = ""
    # Optional safety pin: the YouTube channel id this token must upload to.
    youtube_channel_id: str = ""
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    def to_config(self, base: PipelineConfig) -> PipelineConfig:
        """Overlay this channel onto a base config loaded from the environment."""
        overrides: dict[str, Any] = {
            "drive_folder_id": self.drive_folder_id,
            "shorts_folder_id": self.shorts_folder_id,
            "thumbnails_folder_id": self.thumbnails_folder_id,
            "seo_folder_id": self.seo_folder_id,
            "google_service_account_file": "",
            "youtube_client_id": self.youtube_client_id or base.youtube_client_id,
            "youtube_client_secret": self.youtube_client_secret or base.youtube_client_secret,
            "youtube_refresh_token": self.youtube_refresh_token or base.youtube_refresh_token,
            "google_drive_client_id": self.drive_client_id or base.google_drive_client_id,
            "google_drive_client_secret": self.drive_client_secret
            or base.google_drive_client_secret,
            "google_drive_refresh_token": self.drive_refresh_token
            or base.google_drive_refresh_token,
            # Never share a YouTube token blob across channels: it belongs to one account.
            "youtube_oauth_json": "",
            "youtube_oauth_file": "",
            # One ledger per channel keeps dedupe + pacing perfectly isolated.
            "state_ledger_path": base.state_ledger_path.parent
            / f"published_history_{self.channel_id}.json",
            "channel_id": self.channel_id,
        }

        oauth_blob = str(self.raw.get("youtube_oauth_json") or "").strip()
        if oauth_blob:
            overrides["youtube_oauth_json"] = _resolve_value(oauth_blob)

        if self.drive_processed_folder_id:
            overrides["drive_processed_folder_id"] = self.drive_processed_folder_id
        if self.drive_rejected_folder_id:
            overrides["drive_rejected_folder_id"] = self.drive_rejected_folder_id
        if self.channel_niche:
            overrides["channel_niche"] = self.channel_niche
        if self.channel_language:
            overrides["channel_language"] = self.channel_language
        if self.privacy_status:
            overrides["youtube_privacy_status"] = self.privacy_status
        if self.schedule_timezone:
            overrides["schedule_timezone"] = self.schedule_timezone
        if self.schedule_slots_hours:
            hours: list[int] = []
            for part in self.schedule_slots_hours.split(","):
                part = part.strip()
                if part.isdigit() and 0 <= int(part) <= 23:
                    hours.append(int(part))
            if hours:
                overrides["schedule_slot_hours"] = tuple(sorted(set(hours)))
        if self.max_uploads_per_run > 0:
            overrides["max_uploads_per_run"] = self.max_uploads_per_run
        if self.max_uploads_per_day > 0:
            overrides["max_uploads_per_day"] = self.max_uploads_per_day
        if self.min_hours_between_uploads >= 0:
            overrides["min_hours_between_uploads"] = self.min_hours_between_uploads
        if self.min_quality_score >= 0:
            overrides["min_quality_score"] = self.min_quality_score
        if self.seo_sheet_id:
            overrides["seo_sheet_id"] = self.seo_sheet_id
            overrides["seo_sheet_tab"] = self.seo_sheet_tab or "SEO"
        if self.youtube_channel_id:
            overrides["expected_channel_id"] = self.youtube_channel_id
        # Per-channel work dir keeps concurrent downloads from colliding.
        overrides["work_dir"] = base.work_dir / self.channel_id

        return replace(base, **overrides)


def _resolve_value(raw: str, env: Mapping[str, str] | None = None) -> str:
    """Resolve ``env:NAME`` indirection so secrets stay out of the JSON blob."""
    text = (raw or "").strip()
    if text.lower().startswith(_ENV_REF_PREFIX):
        source = os.environ if env is None else env
        name = text[len(_ENV_REF_PREFIX) :].strip()
        # The explicit mapping wins; the process environment stays the fallback
        # so single secret names work in both tests and Actions.
        return (source.get(name) or os.environ.get(name, "") or "").strip()
    return text


def _slugify(value: str, fallback: str = "channel") -> str:
    slug = _CHANNEL_ID_RE.sub("-", (value or "").strip().lower()).strip("-")
    return slug or fallback


def _as_int(raw: Any, default: int = 0) -> int:
    try:
        return int(str(raw).strip())
    except (TypeError, ValueError):
        return default


def _as_float(raw: Any, default: float = -1.0) -> float:
    try:
        return float(str(raw).strip())
    except (TypeError, ValueError):
        return default


def ledger_channels(config: PipelineConfig) -> list[str]:
    """Ids of channels that already have a ledger on disk."""
    directory = config.state_ledger_path.parent
    if not directory.exists():
        return []
    return sorted(
        path.stem.removeprefix("published_history_")
        for path in directory.glob("published_history_*.json")
        if path.stem.startswith("published_history_")
    )


def load_channels(
    env: Mapping[str, str] | None = None,
) -> tuple[list[ChannelDefinition], list[str]]:
    """Load channel definitions from ``CHANNELS_JSON`` (or ``CHANNELS_FILE``).

    Returns ``(channels, problems)``. An empty ``channels`` list means the repository
    is still single-channel, which is the backwards-compatible default.
    """
    source = os.environ if env is None else env
    problems: list[str] = []

    raw_json = (source.get("CHANNELS_JSON") or "").strip()
    if not raw_json:
        file_path = (source.get("CHANNELS_FILE") or "").strip()
        if file_path:
            path = Path(file_path)
            if path.exists():
                raw_json = path.read_text(encoding="utf-8").strip()
            else:
                problems.append(f"CHANNELS_FILE points to a missing file: {file_path}")

    if not raw_json:
        return [], problems

    try:
        payload = parse_json_secret(raw_json, "CHANNELS_JSON")
    except ValueError as exc:
        return [], [f"CHANNELS_JSON is not valid JSON: {exc}"]

    entries = payload.get("channels") if isinstance(payload, dict) else payload
    if not isinstance(entries, list):
        return [], ["CHANNELS_JSON must contain a 'channels' array."]

    channels: list[ChannelDefinition] = []
    seen_ids: set[str] = set()

    for index, entry in enumerate(entries):
        if not isinstance(entry, dict):
            problems.append(f"channels[{index}] is not an object; skipped.")
            continue

        resolved: dict[str, Any] = {}
        missing_env: list[str] = []
        for key, val in entry.items():
            if isinstance(val, str):
                text = val.strip()
                if text.lower().startswith(_ENV_REF_PREFIX):
                    env_name = text[len(_ENV_REF_PREFIX) :].strip()
                    value = _resolve_value(text, source)
                    if not value:
                        missing_env.append(env_name or text)
                    resolved[key] = value
                else:
                    resolved[key] = val
            else:
                resolved[key] = val

        name = str(resolved.get("name") or "").strip()
        channel_id = _slugify(
            str(resolved.get("id") or resolved.get("channel_id") or name or ""),
            fallback=f"channel-{index + 1}",
        )
        if channel_id in seen_ids:
            problems.append(f"Duplicate channel id '{channel_id}'; skipped.")
            continue

        # A channel whose declared env: secret resolved empty must NEVER fall
        # back to the base account's token — that would upload to the wrong
        # YouTube channel. Skip it loudly instead.
        if missing_env:
            problems.append(
                f"Channel '{channel_id}' skipped: secret(s) missing or empty: "
                f"{', '.join(sorted(set(missing_env)))} — it will not upload to "
                "another channel's account."
            )
            continue

        # Long folder: "long_folder_id" or the legacy "drive_folder_id". A
        # shorts-only channel (no long folder) uses its shorts folder as the
        # single inbox, so its shorts + their .txt packs are processed there.
        shorts_folder = str(resolved.get("shorts_folder_id") or "").strip()
        drive_folder_id = str(
            resolved.get("long_folder_id") or resolved.get("drive_folder_id") or shorts_folder or ""
        ).strip()
        if not drive_folder_id:
            problems.append(
                f"Channel '{channel_id}' has no long_folder_id or shorts_folder_id; skipped."
            )
            continue

        seen_ids.add(channel_id)
        channels.append(
            ChannelDefinition(
                channel_id=channel_id,
                name=name or channel_id.replace("-", " ").title(),
                drive_folder_id=drive_folder_id,
                youtube_client_id=str(resolved.get("youtube_client_id") or "").strip(),
                youtube_client_secret=str(resolved.get("youtube_client_secret") or "").strip(),
                youtube_refresh_token=str(resolved.get("youtube_refresh_token") or "").strip(),
                drive_client_id=str(resolved.get("drive_client_id") or "").strip(),
                drive_client_secret=str(resolved.get("drive_client_secret") or "").strip(),
                drive_refresh_token=str(resolved.get("drive_refresh_token") or "").strip(),
                drive_processed_folder_id=str(
                    resolved.get("drive_processed_folder_id") or ""
                ).strip(),
                drive_rejected_folder_id=str(
                    resolved.get("drive_rejected_folder_id") or ""
                ).strip(),
                shorts_folder_id=str(resolved.get("shorts_folder_id") or "").strip(),
                thumbnails_folder_id=str(resolved.get("thumbnails_folder_id") or "").strip(),
                seo_folder_id=str(resolved.get("seo_folder_id") or "").strip(),
                channel_niche=str(resolved.get("channel_niche") or "").strip(),
                channel_language=str(resolved.get("channel_language") or "").strip(),
                privacy_status=str(resolved.get("privacy_status") or "").strip().lower(),
                schedule_timezone=str(resolved.get("schedule_timezone") or "").strip(),
                schedule_slots_hours=str(resolved.get("schedule_slots_hours") or "").strip(),
                max_uploads_per_run=_as_int(resolved.get("max_uploads_per_run"), 0),
                max_uploads_per_day=_as_int(resolved.get("max_uploads_per_day"), 0),
                min_hours_between_uploads=_as_float(
                    resolved.get("min_hours_between_uploads"), -1.0
                ),
                min_quality_score=_as_int(resolved.get("min_quality_score"), -1),
                seo_sheet_id=str(resolved.get("seo_sheet_id") or "").strip(),
                seo_sheet_tab=str(resolved.get("seo_sheet_tab") or "").strip(),
                youtube_channel_id=str(
                    resolved.get("youtube_channel_id") or ""
                ).strip(),
                raw=dict(entry),
            )
        )

    return channels, problems


def compact_json(payload: Any) -> str:
    """Small helper used by docs/tests to build CHANNELS_JSON strings."""
    return json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
