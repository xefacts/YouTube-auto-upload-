"""Tests for multi-channel configuration and Google Sheets SEO override."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from yt_pipeline.channels import (
    ChannelDefinition,
    compact_json,
    load_channels,
    ledger_channels,
)
from yt_pipeline.config import PipelineConfig
from yt_pipeline.models import ChapterMarker, SEOMetadata
from yt_pipeline.sheets_client import (
    SheetSEORow,
    apply_sheet_override,
    find_row,
    parse_rows,
)


# ---------------------------------------------------------------------------
# Multi-channel
# ---------------------------------------------------------------------------


def _channels_payload() -> str:
    return compact_json(
        {
            "channels": [
                {
                    "id": "finance",
                    "name": "Money Matters",
                    "drive_folder_id": "drive-finance",
                    "youtube_client_id": "cid-finance",
                    "youtube_client_secret": "secret-finance",
                    "youtube_refresh_token": "1//finance",
                    "channel_niche": "personal finance",
                    "privacy_status": "private",
                    "schedule_timezone": "Asia/Karachi",
                    "schedule_slots_hours": "9,15,21",
                    "max_uploads_per_run": 2,
                    "min_quality_score": 88,
                    "seo_sheet_id": "sheet-finance",
                },
                {
                    "id": "gaming",
                    "name": "Gaming Lab",
                    "drive_folder_id": "drive-gaming",
                    "youtube_client_id": "cid-gaming",
                    "youtube_client_secret": "secret-gaming",
                    "youtube_refresh_token": "1//gaming",
                    "channel_niche": "gaming",
                },
            ]
        }
    )


def test_load_channels_returns_every_configured_channel():
    channels, problems = load_channels(env={"CHANNELS_JSON": _channels_payload()})
    assert problems == []
    assert [c.channel_id for c in channels] == ["finance", "gaming"]
    assert channels[0].name == "Money Matters"
    assert channels[1].drive_folder_id == "drive-gaming"


def test_load_channels_is_empty_for_single_channel_repos():
    assert load_channels(env={}) == ([], [])


def test_load_channels_reports_bad_json_without_crashing():
    channels, problems = load_channels(env={"CHANNELS_JSON": "{not json"})
    assert channels == []
    assert problems and "not valid JSON" in problems[0]


def test_load_channels_skips_entries_without_a_drive_folder():
    payload = compact_json(
        {"channels": [{"id": "a", "long_folder_id": "d"}, {"id": "b"}]}
    )
    channels, problems = load_channels(env={"CHANNELS_JSON": payload})
    assert [c.channel_id for c in channels] == ["a"]
    assert any("long_folder_id" in p for p in problems)


def test_load_channels_supports_env_indirection_for_tokens(monkeypatch):
    monkeypatch.setenv("YOUTUBE_REFRESH_TOKEN_FINANCE", "1//from-secret")
    payload = compact_json(
        {
            "channels": [
                {
                    "id": "finance",
                    "drive_folder_id": "d",
                    "youtube_refresh_token": "env:YOUTUBE_REFRESH_TOKEN_FINANCE",
                }
            ]
        }
    )
    channels, problems = load_channels(env={"CHANNELS_JSON": payload})
    assert problems == []
    assert channels[0].youtube_refresh_token == "1//from-secret"


def test_channel_config_isolation_uses_its_own_ledger_and_work_dir():
    base = PipelineConfig(
        state_ledger_path=Path("state/published_history.json"),
        work_dir=Path("work"),
        drive_folder_id="legacy",
        channel_niche="default niche",
    )
    channel = ChannelDefinition(
        channel_id="finance",
        name="Money Matters",
        drive_folder_id="drive-finance",
        channel_niche="personal finance",
        schedule_timezone="Asia/Karachi",
        schedule_slots_hours="9,21",
        min_quality_score=88,
        seo_sheet_id="sheet-1",
    )
    cfg = channel.to_config(base)

    assert cfg.drive_folder_id == "drive-finance"
    assert cfg.channel_id == "finance"
    assert cfg.channel_niche == "personal finance"
    assert cfg.schedule_timezone == "Asia/Karachi"
    assert cfg.schedule_slot_hours == (9, 21)
    assert cfg.min_quality_score == 88
    assert cfg.seo_sheet_id == "sheet-1"
    assert cfg.seo_sheet_tab == "SEO"
    # Per-channel isolation
    assert str(cfg.state_ledger_path).endswith("published_history_finance.json")
    assert str(cfg.work_dir).endswith("finance")
    # Shared defaults survive
    assert cfg.dedup_lexical_threshold == base.dedup_lexical_threshold


def test_channel_config_never_reuses_another_channels_youtube_blob():
    base = PipelineConfig(youtube_oauth_json='{"client_id":"x"}')
    channel = ChannelDefinition(
        channel_id="gaming", name="Gaming", drive_folder_id="d", youtube_refresh_token="1//g"
    )
    cfg = channel.to_config(base)
    assert cfg.youtube_oauth_json == ""
    assert cfg.youtube_refresh_token == "1//g"


def test_ledger_channels_discovers_existing_per_channel_ledgers(tmp_path: Path):
    state = tmp_path / "state"
    state.mkdir()
    (state / "published_history_finance.json").write_text("{}", encoding="utf-8")
    (state / "published_history_gaming.json").write_text("{}", encoding="utf-8")
    (state / "published_history.json").write_text("{}", encoding="utf-8")

    assert ledger_channels(PipelineConfig(state_ledger_path=state / "published_history.json")) == [
        "finance",
        "gaming",
    ]


# ---------------------------------------------------------------------------
# Google Sheets SEO override
# ---------------------------------------------------------------------------


def _sheet_values() -> list[list[str]]:
    return [
        ["filename", "title", "description", "tags", "category_id", "language"],
        [
            "composed_4k (35).mp4",
            "Sheet Title Wins",
            "Sheet description text.",
            "tag one, tag two;tag three",
            "27",
            "en",
        ],
    ]


def test_parse_rows_maps_headers_by_name_and_splits_tags():
    rows = parse_rows(_sheet_values())
    assert len(rows) == 1
    row = rows[0]
    assert row.filename == "composed_4k (35).mp4"
    assert row.title == "Sheet Title Wins"
    assert row.tags == ["tag one", "tag two", "tag three"]


def test_parse_rows_accepts_aliased_headers_and_any_column_order():
    values = [
        ["Video", "SEO_Title", "Desc"],
        ["clip.mp4", "Aliased Title", "Aliased description"],
    ]
    rows = parse_rows(values)
    assert rows[0].title == "Aliased Title"
    assert rows[0].description == "Aliased description"


def test_find_row_matches_exact_then_stem():
    rows = parse_rows(_sheet_values())
    assert find_row(rows, "composed_4k (35).mp4") is not None
    # Stem match (case-insensitive, extension-insensitive)
    rows2 = [SheetSEORow(filename="Episode_01", title="T")]
    assert find_row(rows2, "episode_01.mp4") is rows2[0]
    assert find_row(rows, "unknown.mp4") is None


def test_apply_sheet_override_replaces_gemini_fields_that_the_sheet_provides():
    gemini = SEOMetadata(
        title="Gemini Title",
        description="Gemini description",
        tags=["gemini"],
        category_id="24",
        language="en",
        chapters=[ChapterMarker(timestamp="00:00", title="Intro")],
    )
    rows = parse_rows(_sheet_values())
    merged, note = apply_sheet_override(gemini, rows, "composed_4k (35).mp4")

    assert merged is not None
    assert merged.title == "Sheet Title Wins"
    assert merged.description == "Sheet description text."
    assert merged.tags == ["tag one", "tag two", "tag three"]
    # Chapters are not in the sheet, so Gemini's survive
    assert merged.chapters[0].title == "Intro"
    assert "Sheet" in note


def test_apply_sheet_override_is_a_noop_when_no_row_matches():
    gemini = SEOMetadata(title="Gemini Title", description="d")
    merged, note = apply_sheet_override(gemini, parse_rows(_sheet_values()), "other.mp4")
    assert merged is gemini
    assert note == ""


def test_apply_sheet_override_can_rescue_a_run_without_gemini_seo():
    rows = parse_rows(_sheet_values())
    merged, note = apply_sheet_override(None, rows, "composed_4k (35).mp4")
    assert merged is not None
    assert merged.title == "Sheet Title Wins"
    assert "Sheet" in note


def test_apply_sheet_override_ignores_rows_without_a_title():
    rows = [SheetSEORow(filename="clip.mp4", description="only description")]
    merged, note = apply_sheet_override(None, rows, "clip.mp4")
    assert merged is None
    assert "no title" in note


def test_load_sheet_rows_without_a_sheet_id_uses_gemini_fallback():
    from yt_pipeline.sheets_client import load_sheet_rows

    rows, note = load_sheet_rows(PipelineConfig(seo_sheet_id=""))
    assert rows == []
    assert "Gemini SEO" in note


def test_config_reads_sheet_settings_from_env():
    cfg = PipelineConfig.from_env(
        env={
            "SEO_SHEET_ID": "sheet-abc",
            "SEO_SHEET_TAB": "Metadata",
            "CHANNEL_ID": "finance",
        }
    )
    assert cfg.seo_sheet_id == "sheet-abc"
    assert cfg.seo_sheet_tab == "Metadata"
    assert cfg.channel_id == "finance"


def test_config_defaults_have_no_channel_id_or_sheet():
    cfg = PipelineConfig.from_env(env={})
    assert cfg.channel_id == ""
    assert cfg.seo_sheet_id == ""


def test_channel_definition_maps_dedicated_drive_token() -> None:
    """CHANNELS_JSON can bind a separate Drive token for the folder account."""
    from yt_pipeline.config import PipelineConfig

    payload = compact_json(
        {
            "channels": [
                {
                    "id": "mapchorus",
                    "name": "MapChorus",
                    "drive_folder_id": "env:MAPCHORUS_FOLDER_ID",
                    "youtube_refresh_token": "env:MAPCHORUS_YT_REFRESH_TOKEN",
                    "drive_refresh_token": "env:MAPCHORUS_DRIVE_REFRESH_TOKEN",
                }
            ]
        }
    )
    channels, problems = load_channels(
        env={
            "CHANNELS_JSON": payload,
            "MAPCHORUS_FOLDER_ID": "folder-123",
            "MAPCHORUS_YT_REFRESH_TOKEN": "1//yt",
            "MAPCHORUS_DRIVE_REFRESH_TOKEN": "1//drive",
        }
    )
    assert not problems
    cfg = channels[0].to_config(PipelineConfig())
    assert cfg.google_drive_refresh_token == "1//drive"
    assert cfg.youtube_refresh_token == "1//yt"


def test_channel_with_missing_env_secret_is_skipped_never_falls_back():
    """An env: ref that resolves empty must skip the channel, not reuse base tokens."""
    env = {
        "CHANNELS_JSON": json.dumps(
            {
                "channels": [
                    {
                        "id": "unsealedworld",
                        "name": "Unsealed World",
                        "drive_folder_id": "env:UNSEALEDWORLD_FOLDER_ID",
                        "youtube_refresh_token": "env:UNSEALEDWORLD_YT_REFRESH_TOKEN",
                    }
                ]
            }
        ),
        "YOUTUBE_REFRESH_TOKEN": "base-token-must-not-be-used",
    }
    channels, problems = load_channels(env)
    assert channels == []
    assert any("UNSEALEDWORLD_FOLDER_ID" in p and "skipped" in p for p in problems)


def test_cli_emits_channels_configured_notice(monkeypatch, capsys) -> None:
    """Every run announces how many channels CHANNELS_JSON declares (or that it is unset)."""
    import yt_pipeline.cli as cli

    captured: list[tuple[str, str, str]] = []
    monkeypatch.setattr(
        cli,
        "emit_annotation",
        lambda level, title, message: captured.append((level, title, message)),
    )
    monkeypatch.setenv(
        "CHANNELS_JSON",
        json.dumps(
            {
                "channels": [
                    {
                        "id": "mapchorus",
                        "name": "MapChorus",
                        "drive_folder_id": "folder-a",
                        "youtube_refresh_token": "tok-a",
                    },
                    {
                        "id": "unsealedworld",
                        "name": "Unsealed World",
                        "drive_folder_id": "folder-b",
                        "youtube_refresh_token": "tok-b",
                    },
                ]
            }
        ),
    )
    assert cli.main(["--list-channels"]) == 0
    notices = [msg for level, title, msg in captured if title == "Channels configured"]
    assert notices == ["2 channel(s): mapchorus, unsealedworld"]

    captured.clear()
    monkeypatch.delenv("CHANNELS_JSON", raising=False)
    assert cli.main(["--list-channels"]) == 0
    notices = [msg for level, title, msg in captured if title == "Channels configured"]
    assert notices == ["CHANNELS_JSON not set — single-channel mode."]


def test_load_channels_reads_four_folder_roles_and_legacy_drive_folder_alias():
    payload = compact_json(
        {
            "channels": [
                {
                    "id": "bornbybroke",
                    "name": "Born by Broke",
                    "long_folder_id": "L",
                    "shorts_folder_id": "S",
                    "thumbnails_folder_id": "T",
                    "seo_folder_id": "E",
                },
                {"id": "legacy", "drive_folder_id": "D"},
            ]
        }
    )
    channels, problems = load_channels(env={"CHANNELS_JSON": payload})
    assert problems == []
    born, legacy = channels
    assert (born.drive_folder_id, born.shorts_folder_id, born.thumbnails_folder_id, born.seo_folder_id) == ("L", "S", "T", "E")
    assert legacy.drive_folder_id == "D" and legacy.shorts_folder_id == ""


def test_shorts_only_channel_uses_shorts_folder_as_inbox():
    payload = compact_json(
        {"channels": [{"id": "nobitcell1", "name": "No Bit Cell Science 1", "shorts_folder_id": "S"}]}
    )
    channels, problems = load_channels(env={"CHANNELS_JSON": payload})
    assert problems == []
    (cell,) = channels
    assert cell.drive_folder_id == "S" and cell.shorts_folder_id == "S"
