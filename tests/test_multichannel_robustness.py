"""Regression tests for multi-channel robustness fixes.

Each test here pins a bug that would have shipped silently:

* per-channel ledgers were never committed (duplicate uploads on the next run),
* ``--doctor`` only checked one channel,
* a channel crash was invisible in the Job Summary,
* a duplicate ``id`` silently dropped a channel without an actionable message.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from yt_pipeline.channel_doctor import doctor_channels, render_channel_doctor_table
from yt_pipeline.channel_report import ChannelOutcome, render_multi_channel_rollup
from yt_pipeline.channels import load_channels
from yt_pipeline.config import PipelineConfig
from yt_pipeline.models import ActionRecord, RunReport


def _base_config(**overrides) -> PipelineConfig:
    base = {
        "drive_folder_id": "drive-root",
        "state_ledger_path": Path("state/published_history.json"),
        "work_dir": Path("work"),
        "gemini_api_key": "gem-key",
        "youtube_client_id": "client-id",
        "youtube_client_secret": "client-secret",
        "youtube_refresh_token": "global-refresh-token",
    }
    base.update(overrides)
    return PipelineConfig(**base)


def _channels_json(monkeypatch, channels: list[dict]) -> None:
    monkeypatch.setenv("CHANNELS_JSON", json.dumps({"channels": channels}))


# ---------------------------------------------------------------------------
# Bug: per-channel ledgers were never staged for commit
# ---------------------------------------------------------------------------


def test_every_channel_gets_its_own_ledger_path() -> None:
    """Each channel must write a distinct ledger file, else dedupe leaks across channels."""
    base = _base_config()
    monkeypatch_env = {
        "CHANNELS_JSON": json.dumps(
            {
                "channels": [
                    {"id": "finance", "drive_folder_id": "d1"},
                    {"id": "gaming", "drive_folder_id": "d2"},
                    {"id": "health", "drive_folder_id": "d3"},
                ]
            }
        )
    }
    channels, problems = load_channels(monkeypatch_env)
    assert problems == []
    assert len(channels) == 3

    paths = {ch.to_config(base).state_ledger_path for ch in channels}
    assert len(paths) == 3, f"channels share a ledger path: {paths}"
    assert all(p.name.startswith("published_history_") for p in paths)

    # The same directory, so the workflow's `state/` glob always finds them.
    assert {p.parent for p in paths} == {base.state_ledger_path.parent}


def test_ledger_glob_matches_every_channel_file(tmp_path: Path) -> None:
    """The workflow stages `state/published_history*.json`; our names must match."""
    state = tmp_path / "state"
    state.mkdir()
    (state / "published_history.json").write_text("{}", encoding="utf-8")
    for cid in ("finance", "gaming", "health"):
        (state / f"published_history_{cid}.json").write_text("{}", encoding="utf-8")

    matched = sorted(p.name for p in state.glob("published_history*.json"))
    assert matched == [
        "published_history.json",
        "published_history_finance.json",
        "published_history_gaming.json",
        "published_history_health.json",
    ]


# ---------------------------------------------------------------------------
# Bug: --doctor only checked one channel
# ---------------------------------------------------------------------------


def test_doctor_checks_every_configured_channel(monkeypatch) -> None:
    _channels_json(
        monkeypatch,
        [
            {
                "id": "finance",
                "drive_folder_id": "d1",
                "youtube_refresh_token": "env:FINANCE_TOKEN",
            },
            {
                "id": "gaming",
                "drive_folder_id": "d2",
                "youtube_refresh_token": "env:GAMING_TOKEN",
            },
        ],
    )
    monkeypatch.setenv("FINANCE_TOKEN", "fin-token")
    monkeypatch.setenv("GAMING_TOKEN", "game-token")

    results, problems = doctor_channels(_base_config())
    assert problems == []
    assert [r.channel_id for r in results] == ["finance", "gaming"]
    assert all(not r.fatal for r in results)

    table = render_channel_doctor_table(results)
    assert "`finance`" in table and "`gaming`" in table


def test_doctor_flags_channels_that_share_the_global_token(monkeypatch) -> None:
    """A channel without its own token uploads to the wrong account — must warn."""
    _channels_json(
        monkeypatch,
        [
            {"id": "finance", "drive_folder_id": "d1"},  # no token -> inherits global
            {
                "id": "gaming",
                "drive_folder_id": "d2",
                "youtube_refresh_token": "game-token",
            },
        ],
    )
    results, _ = doctor_channels(_base_config())

    finance = next(r for r in results if r.channel_id == "finance")
    assert finance.status() == "WARN"
    token_check = next(c for c in finance.checks if c[0] == "YouTube token")
    assert token_check[1] == "WARN"

    gaming = next(r for r in results if r.channel_id == "gaming")
    # gaming owns its token, so the token check itself must pass (the separate
    # "no youtube_channel_id pinned" advisory is covered by its own test).
    gaming_token = next(c for c in gaming.checks if c[0] == "YouTube token")
    assert gaming_token[1] == "PASS"
    assert gaming_token[2] == "channel-specific credential"

    table = render_channel_doctor_table(results)
    assert "would all upload to the same YouTube channel" in table


def test_doctor_is_single_channel_safe(monkeypatch) -> None:
    """No CHANNELS_JSON => no per-channel table, and never a crash."""
    monkeypatch.delenv("CHANNELS_JSON", raising=False)
    monkeypatch.delenv("CHANNELS_FILE", raising=False)
    results, problems = doctor_channels(_base_config())
    assert results == []
    assert problems == []
    assert render_channel_doctor_table(results) == ""


# ---------------------------------------------------------------------------
# Bug: a crashed channel was invisible in the Job Summary
# ---------------------------------------------------------------------------


def _report(**kw) -> RunReport:
    report = RunReport(mode="live", started_at="2026-01-01T00:00:00Z")
    for key, value in kw.items():
        setattr(report, key, value)
    return report


def test_rollup_lists_every_channel_even_when_one_crashed() -> None:
    outcomes = [
        ChannelOutcome(
            channel_id="finance",
            name="Money Matters",
            report=_report(
                discovered_count=3,
                uploaded_count=1,
                records=[
                    ActionRecord(
                        filename="composed_4k (35).mp4",
                        drive_file_id="f1",
                        outcome="UPLOADED",
                        youtube_video_id="abc123",
                        scheduled_label="2026-12-05 14:00",
                    )
                ],
            ),
        ),
        ChannelOutcome(
            channel_id="gaming",
            name="Gaming Lab",
            error="Channel 'gaming' crashed: invalid_grant",
        ),
    ]
    md = render_multi_channel_rollup(outcomes)

    assert "2 channel(s)" in md
    assert "1 uploaded" in md
    assert "`finance`" in md and "`gaming`" in md
    assert "💥" in md
    assert "https://youtu.be/abc123" in md
    # The failure reason must be visible, not buried.
    assert "invalid_grant" in md


def test_rollup_marks_partial_failure_as_failed() -> None:
    outcomes = [
        ChannelOutcome(
            channel_id="finance",
            name="Money Matters",
            report=_report(uploaded_count=1, failed_count=1),
        )
    ]
    md = render_multi_channel_rollup(outcomes)
    assert "⚠️" in md
    assert "Channels needing attention" in md
    assert outcomes[0].ok is False


def test_crashed_channel_counts_as_one_failure() -> None:
    """A crash must fail the run even though there is no RunReport."""
    outcome = ChannelOutcome(channel_id="x", name="X", error="boom")
    assert outcome.crashed is True
    assert outcome.failed == 1
    assert outcome.ok is False
    assert outcome.status_label() == "CRASHED"


def test_healthy_channel_reports_ok() -> None:
    outcome = ChannelOutcome(
        channel_id="finance", name="Money Matters", report=_report(discovered_count=2)
    )
    assert outcome.ok is True
    assert outcome.failed == 0
    assert outcome.status_label() == "OK"


# ---------------------------------------------------------------------------
# Bug: duplicate ids silently vanished
# ---------------------------------------------------------------------------


def test_duplicate_channel_id_is_reported_not_silently_dropped(monkeypatch) -> None:
    channels, problems = load_channels(
        {
            "CHANNELS_JSON": json.dumps(
                {
                    "channels": [
                        {"id": "finance", "drive_folder_id": "d1"},
                        {"id": "finance", "drive_folder_id": "d2"},
                    ]
                }
            )
        }
    )
    assert len(channels) == 1
    assert any("Duplicate channel id" in p for p in problems)


# ---------------------------------------------------------------------------
# Bug: a wrong refresh token silently uploaded to the wrong channel
# ---------------------------------------------------------------------------


def test_channel_definition_exposes_the_expected_youtube_channel_id() -> None:
    channels, problems = load_channels(
        {
            "CHANNELS_JSON": json.dumps(
                {
                    "channels": [
                        {
                            "id": "finance",
                            "drive_folder_id": "d1",
                            "youtube_channel_id": "UC_finance_123",
                        }
                    ]
                }
            )
        }
    )
    assert problems == []
    cfg = channels[0].to_config(_base_config())
    assert cfg.expected_channel_id == "UC_finance_123"


def test_expected_channel_id_defaults_to_empty_so_single_channel_is_unchanged() -> None:
    assert _base_config().expected_channel_id == ""


def test_verify_channel_identity_passes_when_ids_match(monkeypatch) -> None:
    from yt_pipeline import channel_identity

    monkeypatch.setattr(
        channel_identity,
        "fetch_channel_identity",
        lambda cfg, timeout=20: channel_identity.ChannelIdentity(
            channel_id="UC_finance_123", title="Money Matters", custom_url="moneymatters"
        ),
    )
    ok, identity = channel_identity.verify_channel_identity(
        _base_config(), expected_channel_id="UC_finance_123"
    )
    assert ok is True
    assert identity.title == "Money Matters"
    assert "@moneymatters" in identity.label()


def test_verify_channel_identity_blocks_a_mismatched_token(monkeypatch) -> None:
    """The whole point: a gaming token configured for the finance channel must abort."""
    from yt_pipeline import channel_identity

    monkeypatch.setattr(
        channel_identity,
        "fetch_channel_identity",
        lambda cfg, timeout=20: channel_identity.ChannelIdentity(
            channel_id="UC_gaming_999", title="Gaming Lab"
        ),
    )
    ok, message = channel_identity.verify_channel_identity(
        _base_config(), expected_channel_id="UC_finance_123"
    )
    assert ok is False
    assert "WRONG CHANNEL" in str(message)
    assert "UC_gaming_999" in str(message)


def test_verify_channel_identity_is_advisory_when_no_channel_is_pinned(monkeypatch) -> None:
    from yt_pipeline import channel_identity

    monkeypatch.setattr(
        channel_identity,
        "fetch_channel_identity",
        lambda cfg, timeout=20: channel_identity.ChannelIdentity(
            channel_id="UC_whatever", title="Some Channel"
        ),
    )
    ok, identity = channel_identity.verify_channel_identity(_base_config(), expected_channel_id="")
    assert ok is True
    assert identity.title == "Some Channel"


def test_verify_channel_identity_never_raises(monkeypatch) -> None:
    from yt_pipeline import channel_identity

    def boom(cfg, timeout=20):
        raise RuntimeError("network down")

    monkeypatch.setattr(channel_identity, "fetch_channel_identity", boom)
    ok, message = channel_identity.verify_channel_identity(
        _base_config(), expected_channel_id="UC_x"
    )
    assert ok is False
    assert "network down" in str(message)


def test_cli_blocks_a_live_run_on_channel_mismatch(monkeypatch) -> None:
    """An unpinned mismatch is a warning, a pinned mismatch blocks a live run."""
    from yt_pipeline import cli, channel_identity

    monkeypatch.setattr(
        channel_identity,
        "fetch_channel_identity",
        lambda cfg, timeout=20: channel_identity.ChannelIdentity(
            channel_id="UC_wrong", title="Wrong Channel"
        ),
    )

    live_cfg = _base_config(expected_channel_id="UC_expected", dry_run=False)
    blocked = cli._verify_target_channel(live_cfg, "finance")
    assert blocked and "WRONG CHANNEL" in blocked

    dry_cfg = _base_config(expected_channel_id="UC_expected", dry_run=True)
    assert cli._verify_target_channel(dry_cfg, "finance") == ""


def test_cli_skips_identity_lookup_when_no_channel_is_pinned() -> None:
    from yt_pipeline import cli

    assert cli._verify_target_channel(_base_config(), "finance") == ""


# ---------------------------------------------------------------------------
# Doctor surfaces the identity gap for every channel
# ---------------------------------------------------------------------------


def test_doctor_warns_when_a_channel_does_not_pin_its_youtube_channel(monkeypatch) -> None:
    _channels_json(
        monkeypatch,
        [
            {
                "id": "finance",
                "drive_folder_id": "d1",
                "youtube_refresh_token": "fin-token",
            }
        ],
    )
    results, _ = doctor_channels(_base_config())
    identity_check = next(
        c for c in results[0].checks if c[0] == "Channel identity"
    )
    assert identity_check[1] == "WARN"
    assert "youtube_channel_id" in identity_check[2]
