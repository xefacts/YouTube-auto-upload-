"""Tests for environment configuration loading and offline preflight validation."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from yt_pipeline.cli import main as cli_main
from yt_pipeline.config import PipelineConfig
from yt_pipeline.orchestrator import validate_config_offline


def test_config_from_env_parses_types_and_legacy_aliases():
    env = {
        "RAW_FOLDER_ID": "drive-folder-abc",
        "PROCESSED_FOLDER_ID": "drive-proc-xyz",
        "GOOGLE_CREDENTIALS_JSON": '{"type": "service_account"}',
        "YOUTUBE_TOKEN_JSON": '{"refresh_token": "r"}',
        "GEMINI_API_KEY": "key-123",
        "YOUTUBE_PRIVACY_STATUS": "unlisted",
        "MAX_UPLOADS_PER_RUN": "2",
        "MAX_UPLOADS_PER_DAY": "3",
        "MIN_HOURS_BETWEEN_UPLOADS": "8.5",
        "SCHEDULE_SLOTS_HOURS": "20, 14, 14",
        "DRY_RUN": "false",
        "REQUIRE_AUDIO": "no",
    }
    cfg = PipelineConfig.from_env(env)
    assert cfg.drive_folder_id == "drive-folder-abc"
    assert cfg.drive_processed_folder_id == "drive-proc-xyz"
    assert cfg.youtube_privacy_status == "unlisted"
    assert cfg.max_uploads_per_run == 2
    assert cfg.max_uploads_per_day == 3
    assert cfg.min_hours_between_uploads == 8.5
    assert cfg.schedule_slot_hours == (14, 20)
    assert cfg.dry_run is False
    assert cfg.require_audio is False


def test_config_from_env_rejects_invalid_values():
    with pytest.raises(ValueError, match="YOUTUBE_PRIVACY_STATUS"):
        PipelineConfig.from_env({"YOUTUBE_PRIVACY_STATUS": "secret_mode"})
    with pytest.raises(ValueError, match="integer"):
        PipelineConfig.from_env({"MAX_UPLOADS_PER_RUN": "abc"})
    with pytest.raises(ValueError, match="between 0 and 23"):
        PipelineConfig.from_env({"SCHEDULE_SLOTS_HOURS": "25"})
    with pytest.raises(ValueError, match="boolean"):
        PipelineConfig.from_env({"DRY_RUN": "maybe"})


def test_validate_config_offline_reports_missing_and_valid_configurations(tmp_path: Path):
    # Empty config -> fails cleanly listing missing items
    empty_cfg = PipelineConfig(state_ledger_path=tmp_path / "ledger.json")
    ok, ok_list, problems = validate_config_offline(empty_cfg)
    assert ok is False
    assert any("GOOGLE_DRIVE_FOLDER_ID" in p for p in problems)
    assert any("GEMINI_API_KEY" in p for p in problems)
    assert any("GOOGLE_SERVICE_ACCOUNT_JSON" in p for p in problems)

    # Fully configured dry-run config (no YouTube OAuth needed in dry run)
    sa_json = json.dumps(
        {
            "type": "service_account",
            "project_id": "test-proj",
            "client_email": "bot@test-proj.iam.gserviceaccount.com",
            "private_key": "-----BEGIN PRIVATE KEY-----\nfake\n-----END PRIVATE KEY-----",
            "token_uri": "https://oauth2.googleapis.com/token",
        }
    )
    dry_cfg = PipelineConfig(
        drive_folder_id="folder-1",
        gemini_api_key="test-key",
        google_service_account_json=sa_json,
        dry_run=True,
        state_ledger_path=tmp_path / "ledger.json",
    )
    ok_dry, ok_items, dry_problems = validate_config_offline(dry_cfg)
    assert ok_dry is True, dry_problems
    assert any("Drive auth" in item for item in ok_items)

    # Live mode requires YouTube OAuth too
    live_missing_yt = PipelineConfig(
        drive_folder_id="folder-1",
        gemini_api_key="test-key",
        google_service_account_json=sa_json,
        dry_run=False,
        state_ledger_path=tmp_path / "ledger.json",
    )
    ok_live, _, live_problems = validate_config_offline(live_missing_yt)
    assert ok_live is False
    assert any("YouTube OAuth" in p for p in live_problems)


def test_cli_validate_config_fails_cleanly_without_secrets(monkeypatch, tmp_path: Path):
    for var in (
        "GOOGLE_DRIVE_FOLDER_ID",
        "RAW_FOLDER_ID",
        "GEMINI_API_KEY",
        "GOOGLE_SERVICE_ACCOUNT_JSON",
        "GOOGLE_CREDENTIALS_JSON",
        "YOUTUBE_OAUTH_JSON",
        "YOUTUBE_TOKEN_JSON",
        "YOUTUBE_CLIENT_ID",
        "YOUTUBE_CLIENT_SECRET",
        "YOUTUBE_REFRESH_TOKEN",
    ):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("STATE_LEDGER_PATH", str(tmp_path / "ledger.json"))
    assert cli_main(["--validate-config"]) == 1
