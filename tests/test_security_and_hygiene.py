"""Tests for public-repo secret hygiene, log redaction, and credential diagnostics."""

from __future__ import annotations

import json
import re
from pathlib import Path

from yt_pipeline.config import PipelineConfig
from yt_pipeline.security import (
    diagnose_youtube_oauth_shape,
    extract_oauth_fields,
    fingerprint,
    key_paths,
    redact_secrets,
    validate_service_account_shape,
)

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_redact_secrets_strips_env_values_and_token_patterns():
    env = {
        "GEMINI_API_KEY": "secret-gemini-value-123456",
        "YOUTUBE_OAUTH_JSON": json.dumps({"refresh_token": "my-secret-refresh-token-999"}),
    }
    raw = (
        "Error calling Gemini with key secret-gemini-value-123456, "
        "token my-secret-refresh-token-999, "
        "raw key AIzaSyD0123456789abcdefghijkLMNOPQRST, "
        "oauth ya29.a0AfH6SMBxYz1234567890abcdef, "
        "rtok 1//0gAbCdEfGhIjKlMnOpQrStUvWxYz0123456"
    )
    sanitized = redact_secrets(raw, env=env)
    assert "secret-gemini-value-123456" not in sanitized
    assert "my-secret-refresh-token-999" not in sanitized
    assert "AIzaSyD0123" not in sanitized
    assert "ya29.a0AfH6" not in sanitized
    assert "1//0gAbCdEf" not in sanitized
    assert sanitized.count("[REDACTED]") >= 5


def test_fingerprint_is_deterministic_and_non_reversible():
    secret = "1//0g-super-secret-refresh-token"
    fp1 = fingerprint(secret)
    fp2 = fingerprint(f"  {secret}\n")
    assert len(fp1) == 12
    assert fp1 == fp2
    assert secret not in fp1
    assert fp1 != fingerprint(secret + "x")


def test_key_paths_exposes_only_field_names():
    paths = key_paths({"installed": {"client_secret": "TOP_SECRET_VALUE"}})
    assert "installed.client_secret" in paths
    assert "TOP_SECRET_VALUE" not in json.dumps(paths)


def test_service_account_shape_validation():
    ok, msg = validate_service_account_shape(
        {
            "type": "service_account",
            "project_id": "demo-proj",
            "client_email": "bot@demo-proj.iam.gserviceaccount.com",
            "private_key": "-----BEGIN PRIVATE KEY-----\nabc\n-----END PRIVATE KEY-----",
            "token_uri": "https://oauth2.googleapis.com/token",
        }
    )
    assert ok is True
    assert "bot***@demo-proj.iam.gserviceaccount.com" in msg

    ok_bad, msg_bad = validate_service_account_shape({"type": "authorized_user"})
    assert ok_bad is False
    assert "service_account" in msg_bad


def test_youtube_oauth_diagnostics_handle_all_shapes():
    # Nested installed client secret + alias refreshToken
    nested = {"installed": {"client_id": "cid-1", "client_secret": "csec-1"}, "refreshToken": "rtok-1"}
    fields = extract_oauth_fields(nested)
    assert fields["client_id"] == "cid-1"
    assert fields["client_secret"] == "csec-1"
    assert fields["refresh_token"] == "rtok-1"

    ok, msg = diagnose_youtube_oauth_shape(nested, live_required=True)
    assert ok is True
    assert "fp:" in msg
    assert "rtok-1" not in msg

    # Split secrets override
    ok_split, _ = diagnose_youtube_oauth_shape(
        None,
        client_id_override="cid",
        client_secret_override="csec",
        refresh_token_override="rtok",
        live_required=True,
    )
    assert ok_split is True

    # Service account mistakenly put in YOUTUBE_OAUTH_JSON
    ok_sa, msg_sa = diagnose_youtube_oauth_shape({"type": "service_account"}, live_required=True)
    assert ok_sa is False
    assert "service_account" in msg_sa

    # Missing OAuth allowed in dry-run, blocked in live
    assert diagnose_youtube_oauth_shape(None, live_required=False)[0] is True
    assert diagnose_youtube_oauth_shape(None, live_required=True)[0] is False


def test_public_repo_static_hygiene_audit():
    """Verify zero hardcoded secrets or private IDs exist in pipeline code, workflows, or ledger."""
    secret_patterns = [
        re.compile(r"AIza[0-9A-Za-z\-_]{25,}"),
        re.compile(r"GOCSPX-[0-9A-Za-z\-_]{16,}"),
        re.compile(r"ya29\.[0-9A-Za-z\-_.]{20,}"),
        re.compile(r"1//[0-9A-Za-z\-_.]{25,}"),
        re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
        # Ensure legacy hardcoded Drive/Sheet IDs from earlier versions are completely gone
        re.compile(r"15jAt6HUoOrucNA-79y8u7hunq7vUUIBMrTOOeiG-618"),
        re.compile(r"1-YtW4xKp1qg1TzebJI5qlIjNKzuo_r_J"),
        re.compile(r"1ftCj1FCSAEdE3qD2HM_1R83zhCwUIiOf"),
    ]

    targets: list[Path] = [
        REPO_ROOT / "main.py",
        REPO_ROOT / ".env.example",
        REPO_ROOT / "state" / "published_history.json",
        REPO_ROOT / "README.md",
        REPO_ROOT / "docs" / "MOBILE_SETUP_CHECKLIST.md",
        REPO_ROOT / "docs" / "STEP_BY_STEP_ROMAN_URDU.md",
        REPO_ROOT / "docs" / "MULTI_CHANNEL_AND_SHEETS.md",
        REPO_ROOT / "docs" / "MASTER_SYSTEM_DESIGN.md",
        REPO_ROOT / "docs" / "agents" / "00_ARCHITECTURE.md",
        REPO_ROOT / "docs" / "agents" / "A_BUILDER_CHANNEL_TASK.md",
        REPO_ROOT / "docs" / "agents" / "C_CONTROLLER_SYSTEM.md",
    ]
    targets.extend((REPO_ROOT / "yt_pipeline").glob("*.py"))
    targets.extend((REPO_ROOT / ".github" / "workflows").glob("*.yml"))

    for path in targets:
        text = path.read_text(encoding="utf-8")
        for pat in secret_patterns:
            assert not pat.search(text), f"Potential hardcoded secret/private ID in {path}: {pat.pattern}"

    # Verify PipelineConfig defaults contain zero private IDs or secrets
    cfg = PipelineConfig.from_env(env={})
    assert cfg.drive_folder_id == ""
    assert cfg.gemini_api_key == ""
    assert cfg.google_service_account_json == ""
    assert cfg.youtube_oauth_json == ""
    assert cfg.dry_run is True

    # Verify .gitignore covers all critical public-repo protections
    gitignore = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
    for required_pattern in (".env", "*.mp4", "work/", "client_secret*.json", "youtube_token*.json"):
        assert required_pattern in gitignore, f".gitignore missing required rule: {required_pattern}"


def test_redact_secrets_preserves_public_service_account_metadata():
    """Public metadata like universe_domain='googleapis.com' must not scramble hostnames in logs."""
    sa_blob = json.dumps(
        {
            "type": "service_account",
            "universe_domain": "googleapis.com",
            "private_key": "-----BEGIN PRIVATE KEY-----\nTOPSECRETKEYDATA\n-----END PRIVATE KEY-----\n",
            "private_key_id": "secretkeyid123456",
            "client_email": "bot@proj.iam.gserviceaccount.com",
        }
    )
    msg = "Timeout connecting to generativelanguage.googleapis.com with key secretkeyid123456"
    redacted = redact_secrets(msg, env={"GOOGLE_SERVICE_ACCOUNT_JSON": sa_blob})
    assert "generativelanguage.googleapis.com" in redacted
    assert "secretkeyid123456" not in redacted



def test_diagnose_catches_client_id_and_secret_swapped():
    from yt_pipeline.security import diagnose_youtube_oauth_shape

    ok, msg = diagnose_youtube_oauth_shape(
        None,
        client_id_override="GOCSPX-SomethingLooksLikeSecret",
        client_secret_override="abc.apps.googleusercontent.com",
        refresh_token_override="1//refresh",
    )
    assert ok is False
    assert "GOCSPX-" in msg


def test_diagnose_names_missing_client_id_with_actionable_hint():
    from yt_pipeline.security import diagnose_youtube_oauth_shape

    ok, msg = diagnose_youtube_oauth_shape(
        None,
        client_id_override="",
        client_secret_override="GOCSPX-realSecret",
        refresh_token_override="1//refresh",
    )
    assert ok is False
    assert "missing client_id" in msg
    assert "apps.googleusercontent.com" in msg
