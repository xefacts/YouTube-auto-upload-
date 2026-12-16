"""Per-channel preflight diagnostics for multi-channel setups.

``--doctor`` historically only checked the single env-driven channel, so a user
with four channels saw one green tick even when three tokens were expired. This
module runs the existing checks once per declared channel and returns a table
row per channel plus the problems that must fail the run.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from yt_pipeline.channels import ChannelDefinition, load_channels
from yt_pipeline.config import PipelineConfig
from yt_pipeline.security import redact_secrets


@dataclass
class ChannelDoctorResult:
    """Result of checking one channel's non-network prerequisites."""

    channel_id: str
    name: str
    checks: list[tuple[str, str, str]]  # (component, status, detail)

    @property
    def fatal(self) -> bool:
        return any(status == "FAIL" for _, status, _ in self.checks)

    def status(self) -> str:
        if self.fatal:
            return "FAIL"
        if any(status == "WARN" for _, status, _ in self.checks):
            return "WARN"
        return "PASS"

    def row(self) -> str:
        """One Markdown table row for the Job Summary."""
        failed = [f"{comp}: {det}" for comp, status, det in self.checks if status == "FAIL"]
        detail = "; ".join(failed) if failed else "all prerequisites present"
        return (
            f"| `{self.channel_id}` ({self.name}) | `{self.status()}` | "
            f"{redact_secrets(detail).replace('|', '/')} |"
        )


def _check_channel(
    channel: ChannelDefinition,
    base: PipelineConfig,
) -> ChannelDoctorResult:
    """Structural (zero-network) checks for one channel overlay."""
    cfg = channel.to_config(base)
    checks: list[tuple[str, str, str]] = []

    # Drive inbox is mandatory and was already validated by load_channels().
    checks.append(("Drive folder", "PASS", f"id set ({len(cfg.drive_folder_id)} chars)"))

    # Every channel MUST resolve to its own YouTube refresh token. Falling back
    # to the global token would silently upload to the wrong channel.
    token = cfg.youtube_refresh_token.strip()
    if token:
        own = bool(channel.youtube_refresh_token) or bool(
            str(channel.raw.get("youtube_oauth_json") or "").strip()
        )
        if own:
            checks.append(("YouTube token", "PASS", "channel-specific credential"))
        else:
            checks.append(
                (
                    "YouTube token",
                    "WARN",
                    "falling back to the global YOUTUBE_REFRESH_TOKEN — every channel "
                    "would upload to the SAME account; set youtube_refresh_token in CHANNELS_JSON",
                )
            )
    else:
        checks.append(("YouTube token", "FAIL", "no refresh token resolved"))

    if not cfg.youtube_client_id.strip() or not cfg.youtube_client_secret.strip():
        checks.append(
            (
                "OAuth client",
                "FAIL",
                "youtube_client_id / youtube_client_secret missing (set YOUTUBE_CLIENT_ID "
                "and YOUTUBE_CLIENT_SECRET or per-channel values)",
            )
        )
    else:
        checks.append(("OAuth client", "PASS", "client id + secret present"))

    # Drive credentials are shared. Service account or OAuth fallback both work.
    has_sa = bool(cfg.google_service_account_json.strip()) or Path(
        cfg.google_service_account_file
    ).exists()
    if has_sa:
        checks.append(("Drive auth", "PASS", "service account"))
    elif cfg.google_drive_refresh_token.strip():
        checks.append(("Drive auth", "PASS", "user OAuth (dedicated drive token)"))
    elif token:
        checks.append(("Drive auth", "PASS", "user OAuth fallback"))
    else:
        checks.append(("Drive auth", "FAIL", "no service account and no OAuth token"))

    if not cfg.gemini_api_key.strip():
        checks.append(("Gemini", "FAIL", "GEMINI_API_KEY missing"))
    else:
        checks.append(("Gemini", "PASS", f"niche={cfg.channel_niche or 'default'}"))

    if cfg.seo_sheet_id:
        checks.append(
            ("SEO sheet", "PASS", f"tab='{cfg.seo_sheet_tab or 'SEO'}'")
        )

    # Which YouTube channel does this token actually own? A mismatch here means
    # every upload lands on the wrong account, so it is worth one quota unit.
    if cfg.expected_channel_id.strip() and token:
        try:
            from yt_pipeline.channel_identity import verify_channel_identity

            ok, result = verify_channel_identity(
                cfg, expected_channel_id=cfg.expected_channel_id, timeout=15
            )
            if ok:
                from yt_pipeline.channel_identity import describe_identity_for_logs

                checks.append(
                    ("Channel identity", "PASS", describe_identity_for_logs(result))
                )
            else:
                from yt_pipeline.channel_identity import describe_identity_for_logs

                checks.append(
                    ("Channel identity", "FAIL", describe_identity_for_logs(result))
                )
        except Exception as exc:  # noqa: BLE001
            checks.append(("Channel identity", "WARN", f"check skipped: {exc}"))
    elif not cfg.expected_channel_id.strip():
        checks.append(
            (
                "Channel identity",
                "WARN",
                "no youtube_channel_id pinned in CHANNELS_JSON — a wrong token would "
                "upload to another channel unnoticed",
            )
        )

    hours = ",".join(str(h) for h in cfg.schedule_slot_hours)
    checks.append(
        ("Schedule", "PASS", f"{cfg.schedule_timezone} @ {hours}")
    )

    return ChannelDoctorResult(channel_id=channel.channel_id, name=channel.name, checks=checks)


def doctor_channels(base: PipelineConfig) -> tuple[list[ChannelDoctorResult], list[str]]:
    """Check every channel declared in ``CHANNELS_JSON``.

    Returns ``(results, problems)``. ``problems`` holds ``CHANNELS_JSON`` parse
    issues so the caller can surface them as warnings exactly like the CLI does.
    """
    channels, problems = load_channels()
    results = [_check_channel(ch, base) for ch in channels]
    return results, problems


def render_channel_doctor_table(results: list[ChannelDoctorResult]) -> str:
    """Markdown block appended to the doctor report when channels exist."""
    if not results:
        return ""
    bad = [r for r in results if r.fatal]
    lines = [
        "",
        f"### Per-channel preflight ({len(results)} configured)",
        "",
        f"{len(results) - len(bad)} ready · {len(bad)} with problems",
        "",
        "| Channel | Status | Detail |",
        "| --- | --- | --- |",
    ]
    lines.extend(r.row() for r in results)

    # Spotlight the most common multi-channel mistake: shared tokens.
    shared = [
        r.channel_id
        for r in results
        if any(
            comp == "YouTube token" and status == "WARN"
            for comp, status, _ in r.checks
        )
    ]
    if shared:
        lines.extend(
            [
                "",
                "> ⚠️ **Duplicate target channels:** "
                + ", ".join(f"`{c}`" for c in shared)
                + " have no `youtube_refresh_token`, so they inherit `YOUTUBE_REFRESH_TOKEN` "
                "and would all upload to the same YouTube channel. Add one token per "
                "channel using the `env:SECRET_NAME` form.",
            ]
        )
    return "\n".join(lines) + "\n"
