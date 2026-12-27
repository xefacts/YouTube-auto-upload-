"""End-to-end autonomous pipeline orchestrator, preflight doctor, and mobile Markdown reporter."""

from __future__ import annotations

import os
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from yt_pipeline.ai_analyzer import (
    GeminiRestClient,
    GeminiVideoAnalyzer,
    VideoAnalyzerProtocol,
)
from dataclasses import replace

from yt_pipeline.config import PipelineConfig
from yt_pipeline.deduplicator import check_duplicate_topic
from yt_pipeline.drive_client import DriveProviderProtocol, GoogleDriveClient
from yt_pipeline.media_cleanup import (
    CleanupStats,
    check_free_disk_space,
    purge_work_directory,
    temporary_video_workspace,
)
from yt_pipeline.media_inspector import (
    inspect_video_quality,
    resolve_ffmpeg_executable,
)
from yt_pipeline.models import (
    ActionRecord,
    CandidatePackage,
    DriveVideo,
    RunReport,
)
from yt_pipeline.retry import QuotaExhaustedError, QuotaTracker, describe_error
from yt_pipeline.security import (
    diagnose_youtube_oauth_shape,
    emit_annotation,
    fingerprint,
    parse_json_secret,
    redact_secrets,
    validate_service_account_shape,
    write_step_summary,
)
from yt_pipeline.sequencer import build_sequencing_plan, slot_key
from yt_pipeline.state_ledger import StateLedger, utc_now_iso
from yt_pipeline.youtube_uploader import (
    YouTubeAPIUploader,
    YouTubeUploaderProtocol,
    load_youtube_oauth_payload,
    resolve_youtube_credentials,
)
from yt_pipeline.part_stitcher import group_video_parts, stitch_parts
from yt_pipeline.thumbnail import extract_first_frame, is_long_video


def _format_bytes_mb(num_bytes: int) -> str:
    return f"{num_bytes / (1024 * 1024):.2f} MB"


def render_markdown_report(report: RunReport) -> str:
    """Render a crisp, mobile-friendly Markdown summary for GitHub Actions Job Summary."""
    lines = [
        f"## YouTube Auto-Upload Pipeline Report (`{report.mode}`)",
        "",
        "| Metric | Value |",
        "| --- | --- |",
        f"| Mode | `{report.mode}` |",
        f"| Discovered in Drive | {report.discovered_count} |",
        f"| Already Tracked (Skipped) | {report.already_tracked_count} |",
        f"| Newly Analyzed | {report.analyzed_count} |",
        f"| Uploaded | {report.uploaded_count} |",
        f"| Dry-Run Ready | {report.dry_run_ready_count} |",
        f"| Held in Sequencing Queue | {report.queued_count} |",
        f"| Rejected (Quality) | {report.rejected_quality_count} |",
        f"| Rejected (Duplicate Topic) | {report.rejected_duplicate_count} |",
        f"| Failed | {report.failed_count} |",
        f"| Temp Media Cleaned | {_format_bytes_mb(report.bytes_cleaned_up)} |",
        f"| API Quota Used | Gemini: {report.quota_calls_gemini} calls · YouTube: {report.quota_used_youtube} units |",
        "",
    ]
    if report.pacing_note:
        lines.append(f"**Channel Pacing:** {report.pacing_note}")
        lines.append("")

    if report.records:
        lines.extend(
            [
                "### Video Decisions",
                "",
                "| File | Outcome | Score | Topic / Title | Notes |",
                "| --- | --- | --- | --- | --- |",
            ]
        )
        for rec in report.records:
            score_str = f"{rec.quality_score}/100" if rec.quality_score is not None else "—"
            topic_or_title = rec.title or rec.topic or "—"
            note = rec.reason
            if rec.youtube_video_id:
                note = f"https://youtu.be/{rec.youtube_video_id}" + (
                    f" ({rec.scheduled_label})" if rec.scheduled_label else ""
                )
            elif rec.scheduled_label:
                note = f"{rec.scheduled_label} — {note}"
            safe_file = redact_secrets(rec.filename).replace("|", "/")
            safe_title = redact_secrets(topic_or_title)[:65].replace("|", "/")
            safe_note = redact_secrets(note)[:140].replace("|", "/")
            lines.append(
                f"| `{safe_file}` | `{rec.outcome}` | {score_str} | {safe_title} | {safe_note} |"
            )
        lines.append("")

    if report.warnings:
        lines.append("### Warnings")
        for w in report.warnings:
            lines.append(f"- {redact_secrets(w)}")
        lines.append("")

    if report.errors:
        lines.append("### Errors")
        for e in report.errors:
            lines.append(f"- {redact_secrets(e)}")
        lines.append("")

    return "\n".join(lines).strip() + "\n"


def validate_config_offline(config: PipelineConfig) -> tuple[bool, list[str], list[str]]:
    """Offline structural check of required config & secrets (zero network calls, zero secret leaks)."""
    checks_ok: list[str] = []
    problems: list[str] = []

    if config.drive_folder_id:
        checks_ok.append("GOOGLE_DRIVE_FOLDER_ID is configured.")
    else:
        problems.append("GOOGLE_DRIVE_FOLDER_ID is missing.")

    if config.gemini_api_key:
        checks_ok.append("GEMINI_API_KEY is configured.")
    else:
        problems.append("GEMINI_API_KEY is missing.")

    # Drive credentials check
    sa_raw = config.google_service_account_json.strip()
    if not sa_raw and Path(config.google_service_account_file).exists():
        sa_raw = Path(config.google_service_account_file).read_text(encoding="utf-8").strip()
    if sa_raw:
        try:
            payload = parse_json_secret(sa_raw, "GOOGLE_SERVICE_ACCOUNT_JSON")
            ok, msg = validate_service_account_shape(payload)
            if ok:
                checks_ok.append(f"Drive auth: {msg}")
            else:
                problems.append(f"Drive auth invalid: {msg}")
        except ValueError as exc:
            problems.append(str(exc))
    else:
        # Check if OAuth fallback is present
        yt_payload = None
        try:
            yt_payload = load_youtube_oauth_payload(config)
        except ValueError as exc:
            problems.append(str(exc))
        ok_oauth, _ = diagnose_youtube_oauth_shape(
            yt_payload,
            client_id_override=config.youtube_client_id,
            client_secret_override=config.youtube_client_secret,
            refresh_token_override=config.youtube_refresh_token,
            live_required=True,
        )
        if ok_oauth:
            checks_ok.append("Drive auth: will fall back to User OAuth credentials.")
        else:
            problems.append("GOOGLE_SERVICE_ACCOUNT_JSON is missing.")

    # YouTube OAuth check
    try:
        yt_payload = load_youtube_oauth_payload(config)
        ok_yt, msg_yt = diagnose_youtube_oauth_shape(
            yt_payload,
            client_id_override=config.youtube_client_id,
            client_secret_override=config.youtube_client_secret,
            refresh_token_override=config.youtube_refresh_token,
            live_required=not config.dry_run,
        )
        if ok_yt:
            checks_ok.append(f"YouTube OAuth: {msg_yt}")
        else:
            problems.append(f"YouTube OAuth: {msg_yt}")
    except ValueError as exc:
        problems.append(str(exc))

    # Ledger readability check
    try:
        ledger = StateLedger(config.state_ledger_path, niche=config.channel_niche)
        checks_ok.append(
            f"State ledger valid ({len(ledger.published)} published, "
            f"{len(ledger.queued)} queued, {len(ledger.rejected)} rejected)."
        )
    except Exception as exc:  # noqa: BLE001
        problems.append(f"State ledger invalid ({config.state_ledger_path}): {describe_error(exc)}")

    ffmpeg_bin = resolve_ffmpeg_executable()
    if ffmpeg_bin:
        checks_ok.append(f"ffmpeg available ({Path(ffmpeg_bin).name}).")
    else:
        problems.append("ffmpeg binary not found (install ffmpeg or imageio-ffmpeg).")

    return len(problems) == 0, checks_ok, problems


def run_doctor(config: PipelineConfig) -> int:
    """Live preflight diagnostics for Drive, Gemini, YouTube OAuth, disk space, and ledger.

    Tests every configured integration independently so a single missing variable
    (like GOOGLE_DRIVE_FOLDER_ID) never hides the live status of Gemini or YouTube OAuth.
    """
    print("=" * 68)
    print(f"Preflight Doctor | mode={'DRY_RUN' if config.dry_run else 'LIVE'}")
    print("=" * 68)
    fatal = 0
    summary_rows: list[tuple[str, str, str]] = []

    # Secret inventory (booleans only — never values). Makes "which secret is missing"
    # obvious right at the top of the Job Summary on a phone screen.
    inventory = [
        ("GEMINI_API_KEY", bool(config.gemini_api_key.strip())),
        (
            "GOOGLE_SERVICE_ACCOUNT_JSON",
            bool(config.google_service_account_json.strip())
            or Path(config.google_service_account_file).exists(),
        ),
        ("GOOGLE_DRIVE_FOLDER_ID", bool(config.drive_folder_id.strip())),
        ("GOOGLE_DRIVE_REFRESH_TOKEN", bool(config.google_drive_refresh_token.strip())),
        ("GOOGLE_DRIVE_PROCESSED_FOLDER_ID", bool(config.drive_processed_folder_id.strip())),
        ("YOUTUBE_CLIENT_ID", bool(config.youtube_client_id.strip())),
        ("YOUTUBE_CLIENT_SECRET", bool(config.youtube_client_secret.strip())),
        ("YOUTUBE_REFRESH_TOKEN", bool(config.youtube_refresh_token.strip())),
        # Named per-channel secrets (presence only — never values). This is
        # the ground truth for "have the channel secrets been added yet?".
        ("CHANNELS_JSON", bool(os.environ.get("CHANNELS_JSON", "").strip())),
        ("MAPCHORUS_FOLDER_ID", bool(os.environ.get("MAPCHORUS_FOLDER_ID", "").strip())),
        ("MAPCHORUS_YT_REFRESH_TOKEN", bool(os.environ.get("MAPCHORUS_YT_REFRESH_TOKEN", "").strip())),
        ("MAPCHORUS_DRIVE_REFRESH_TOKEN", bool(os.environ.get("MAPCHORUS_DRIVE_REFRESH_TOKEN", "").strip())),
        ("UNSEALEDWORLD_FOLDER_ID", bool(os.environ.get("UNSEALEDWORLD_FOLDER_ID", "").strip())),
        ("UNSEALEDWORLD_YT_REFRESH_TOKEN", bool(os.environ.get("UNSEALEDWORLD_YT_REFRESH_TOKEN", "").strip())),
        ("UNSEALEDWORLD_DRIVE_REFRESH_TOKEN", bool(os.environ.get("UNSEALEDWORLD_DRIVE_REFRESH_TOKEN", "").strip())),
    ]

    # Safe fingerprints help spot a swapped/updated secret across runs without leaking values.
    fp_lines: list[str] = []
    for name, value in (
        ("YOUTUBE_CLIENT_ID", config.youtube_client_id),
        ("YOUTUBE_CLIENT_SECRET", config.youtube_client_secret),
        ("YOUTUBE_REFRESH_TOKEN", config.youtube_refresh_token),
        ("GOOGLE_DRIVE_REFRESH_TOKEN", config.google_drive_refresh_token),
        ("GOOGLE_DRIVE_FOLDER_ID", config.drive_folder_id),
    ):
        if value.strip():
            fp_lines.append(f"{name}=fp:{fingerprint(value.strip())}")
    if fp_lines:
        print("  fingerprint: " + " · ".join(fp_lines), flush=True)
    print("Secret inventory (set / not set):", flush=True)
    for name, present in inventory:
        print(f"  {'[SET]   ' if present else '[MISSING]'} {name}", flush=True)
    # Surface the inventory as an annotation too, so "which secret is missing"
    # is visible on the run page (phone friendly) without downloading logs.
    set_names = [name for name, present in inventory if present]
    missing_names = [name for name, present in inventory if not present]
    emit_annotation(
        "notice",
        "Secret inventory",
        "SET: " + (", ".join(set_names) or "none")
        + " || MISSING: " + (", ".join(missing_names) or "none"),
    )

    # Multi-key Gemini pool: show every key as a label + its bound role. A dead
    # key silently failing over is fine; a user who cannot see WHICH key is dead
    # cannot top up the right account.
    key_rows: list[tuple[str, str, str]] = []
    try:
        from yt_pipeline.gemini_keys import KeyPool, describe_pool

        pool = KeyPool.from_env(
            {
                "GEMINI_API_KEY": config.gemini_api_key,
                "GEMINI_API_KEYS": config.gemini_api_keys,
                "GEMINI_KEY_ROLES": config.gemini_key_roles,
            }
        )
        if pool:
            print(f"Gemini key pool: {describe_pool(pool)}", flush=True)
            for label, role, state in pool.status_rows():
                print(f"  [{state.upper():9s}] {label} -> {role}", flush=True)
            key_rows = pool.status_rows()
    except Exception as exc:  # noqa: BLE001
        print(f"  [WARN] Key pool inspection skipped: {describe_error(exc)}", flush=True)

    ok_offline, ok_list, prob_list = validate_config_offline(config)
    for item in ok_list:
        print(f"  [OK] {item}")
    for item in prob_list:
        print(f"  [FAIL] {item}")
        emit_annotation("error", "Doctor: Config", item)
        summary_rows.append(("Config", "FAIL", item))
        fatal += 1

    # Disk space check
    try:
        free_mb = check_free_disk_space(config.work_dir, config.min_free_disk_mb)
        print(f"  [OK] Free runner disk space: {free_mb} MB")
        summary_rows.append(("Runner Disk", "OK", f"{free_mb} MB free"))
    except OSError as exc:
        print(f"  [FAIL] {exc}")
        summary_rows.append(("Runner Disk", "FAIL", str(exc)))
        fatal += 1

    # 1. Gemini live check (independent of Drive/YouTube; fast bounded timeout)
    if config.gemini_api_key:
        try:
            quota = QuotaTracker(max_gemini_calls=4)
            client = GeminiRestClient(
                config.gemini_api_key,
                model=config.gemini_model,
                api_base=config.gemini_api_base,
                api_version=config.gemini_api_version,
                max_model_attempts=min(3, config.max_gemini_model_attempts),
                quota_tracker=quota,
                request_timeout=30,
                max_retries=1,
            )
            model = client.resolve_model()
            try:
                reply = client.generate_text(
                    [{"text": "Reply with the single word: OK"}],
                    json_mode=False,
                    max_output_tokens=512,
                )
                probe_detail = f"reply={redact_secrets(reply)[:40]!r}"
            except Exception as probe_exc:  # noqa: BLE001
                if "returned empty text" in str(probe_exc):
                    probe_detail = "model answered (thinking tokens filled tiny probe budget)"
                else:
                    raise
            info = f"model={model}, {probe_detail}"
            print(f"  [OK] Gemini reachable ({info})", flush=True)
            emit_annotation("notice", "Doctor: Gemini", f"PASS — {info}")
            summary_rows.append(("Gemini API", "PASS", info))
        except Exception as exc:  # noqa: BLE001
            msg = f"Gemini check failed: {describe_error(exc)}"
            print(f"  [FAIL] {msg}", flush=True)
            emit_annotation("error", "Doctor: Gemini", msg)
            summary_rows.append(("Gemini API", "FAIL", msg))
            fatal += 1
    else:
        summary_rows.append(("Gemini API", "SKIP", "GEMINI_API_KEY not set"))

    # 2. Google Drive live check (Service Account JSON, or YouTube OAuth fallback with Drive scope)
    has_sa = bool(config.google_service_account_json.strip()) or Path(
        config.google_service_account_file
    ).exists()
    has_oauth = bool(
        config.youtube_refresh_token.strip() or config.youtube_oauth_json.strip()
    ) or Path(config.youtube_oauth_file).exists()
    if has_sa or has_oauth:
        try:
            from yt_pipeline.drive_client import load_drive_credentials
            from yt_pipeline.retry import build_bounded_auth_request

            creds = load_drive_credentials(config)
            creds.refresh(build_bounded_auth_request(timeout=20))
            if config.drive_folder_id:
                drive = GoogleDriveClient(config)
                meta = drive.verify_folder_access()
                vids = drive.list_videos()
                info = f"folder '{meta.get('name', '?')}' reachable ({len(vids)} video(s))"
                print(f"  [OK] Google Drive: {info}", flush=True)
                emit_annotation("notice", "Doctor: Google Drive", f"PASS — {info}")
                summary_rows.append(("Google Drive", "PASS", info))
                if config.drive_processed_folder_id:
                    pmeta = drive.verify_folder_access(config.drive_processed_folder_id)
                    print(f"  [OK] Processed folder '{pmeta.get('name', '?')}' reachable.", flush=True)
            else:
                info = "Service account authenticated cleanly; set GOOGLE_DRIVE_FOLDER_ID to list videos."
                print(f"  [WARN] Google Drive: {info}", flush=True)
                emit_annotation("warning", "Doctor: Google Drive", info)
                summary_rows.append(("Google Drive", "WARN", info))
        except Exception as exc:  # noqa: BLE001
            raw_err = str(exc)
            hint = ""
            if "account not found" in raw_err.lower():
                hint = (
                    " (The Google Service Account in GOOGLE_SERVICE_ACCOUNT_JSON / GOOGLE_CREDENTIALS_JSON "
                    "was deleted or its Cloud project was removed — create a new Service Account JSON key "
                    "and share your Drive folder with its client_email.)"
                )
            msg = f"Google Drive check failed: {describe_error(exc)}{hint}"
            print(f"  [FAIL] {msg}", flush=True)
            emit_annotation("error", "Doctor: Google Drive", msg)
            summary_rows.append(("Google Drive", "FAIL", msg))
            fatal += 1
    else:
        summary_rows.append(
            (
                "Google Drive",
                "SKIP",
                "No Drive credentials: set GOOGLE_SERVICE_ACCOUNT_JSON or YouTube OAuth secrets",
            )
        )

    # 3. YouTube OAuth live refresh check
    try:
        resolve_youtube_credentials(config, timeout=20)
        print("  [OK] YouTube OAuth refresh succeeded.", flush=True)
        emit_annotation("notice", "Doctor: YouTube OAuth", "PASS — OAuth refresh token authenticated.")
        summary_rows.append(("YouTube OAuth", "PASS", "OAuth refresh token authenticated"))
    except Exception as exc:  # noqa: BLE001
        msg = f"YouTube OAuth check failed: {describe_error(exc)}"
        if config.dry_run:
            print(f"  [WARN] {msg} (non-fatal in DRY_RUN mode)", flush=True)
            emit_annotation("warning", "Doctor: YouTube OAuth", msg)
            summary_rows.append(("YouTube OAuth", "WARN (FAIL FOR LIVE)", msg))
        else:
            print(f"  [FAIL] {msg}", flush=True)
            emit_annotation("error", "Doctor: YouTube OAuth", msg)
            summary_rows.append(("YouTube OAuth", "FAIL", msg))
            fatal += 1

    # Write mobile-readable Markdown summary
    md_lines = [
        "## Preflight Doctor Report",
        "",
        "| Component | Status | Details |",
        "| --- | --- | --- |",
    ]
    for comp, st, det in summary_rows:
        md_lines.append(f"| {comp} | `{st}` | {redact_secrets(det).replace('|', '/')} |")

    if fp_lines:
        md_lines.extend(
            ["", "### Credential fingerprints (safe hashes, not values)", "", "| Name | Fingerprint |", "| --- | --- |"]
        )
        for line in fp_lines:
            name, _, fp = line.partition("=")
            md_lines.append(f"| `{name}` | `{fp}` |")

    md_lines.extend(["", "### Secret inventory", "", "| Secret / Variable | State |", "| --- | --- |"])
    for name, present in inventory:
        md_lines.append(f"| `{name}` | {'✅ set' if present else '❌ MISSING'} |")

    if key_rows:
        md_lines.extend(
            [
                "",
                f"### Gemini key pool ({len(key_rows)} keys)",
                "",
                "| Key | Role | State |",
                "| --- | --- | --- |",
            ]
        )
        for label, role, state in key_rows:
            icon = "✅" if state == "ready" else "🔥"
            md_lines.append(f"| `{label}` | {role} | {icon} {state} |")

    # Per-channel preflight. A four-channel setup with three expired tokens used
    # to show a single green tick; now every channel is checked and listed.
    try:
        from yt_pipeline.channel_doctor import doctor_channels, render_channel_doctor_table

        ch_results, ch_problems = doctor_channels(config)
        for problem in ch_problems:
            emit_annotation("warning", "CHANNELS_JSON", problem)
            print(f"  [WARN] {problem}", flush=True)
        table = render_channel_doctor_table(ch_results)
        if table:
            print(table, flush=True)
            md_lines.append(table.rstrip())
            for res in ch_results:
                for comp, status, detail in res.checks:
                    if status == "FAIL":
                        emit_annotation("error", f"Doctor: {res.channel_id}", f"{comp}: {detail}")
                        fatal += 1
                    elif status == "WARN":
                        emit_annotation("warning", f"Doctor: {res.channel_id}", f"{comp}: {detail}")
        if ch_results:
            emit_annotation(
                "notice",
                "Channels configured",
                f"{len(ch_results)} channel(s): " + ", ".join(r.channel_id for r in ch_results),
            )
            # LIVE per-channel probes: each channel's own YouTube token and
            # Drive folder are exercised end-to-end (the base-config probes
            # above only cover the primary channel).
            from yt_pipeline.channels import load_channels as _load_channels

            ch_defs, _ch_load_problems = _load_channels()
            for ch in ch_defs:
                ch_cfg = ch.to_config(config)
                try:
                    resolve_youtube_credentials(ch_cfg, timeout=20)
                    emit_annotation(
                        "notice",
                        f"Channel {ch.channel_id}: YouTube",
                        "PASS — OAuth token authenticated.",
                    )
                    summary_rows.append((f"Channel {ch.channel_id}: YouTube", "PASS", "token authenticated"))
                except Exception as exc:  # noqa: BLE001
                    msg = f"FAIL — {describe_error(exc)}"
                    emit_annotation("error", f"Channel {ch.channel_id}: YouTube", msg)
                    summary_rows.append((f"Channel {ch.channel_id}: YouTube", "FAIL", msg))
                    fatal += 1
                try:
                    from yt_pipeline.drive_client import GoogleDriveClient as _GDC

                    ch_drive = _GDC(ch_cfg)
                    meta = ch_drive.verify_folder_access()
                    vids = ch_drive.list_videos()
                    info = f"folder '{meta.get('name', '?')}' reachable ({len(vids)} video(s))"
                    emit_annotation("notice", f"Channel {ch.channel_id}: Drive", f"PASS — {info}")
                    summary_rows.append((f"Channel {ch.channel_id}: Drive", "PASS", info))
                except Exception as exc:  # noqa: BLE001
                    msg = f"FAIL — {describe_error(exc)}"
                    emit_annotation("error", f"Channel {ch.channel_id}: Drive", msg)
                    summary_rows.append((f"Channel {ch.channel_id}: Drive", "FAIL", msg))
                    fatal += 1
    except Exception as exc:  # noqa: BLE001
        # Doctor must never crash because of a diagnostic helper.
        print(f"  [WARN] Per-channel preflight skipped: {describe_error(exc)}", flush=True)

    write_step_summary("\n".join(md_lines) + "\n")

    print("=" * 68)
    print("Doctor result: FAILED" if fatal else "Doctor result: ALL CHECKS PASSED")
    print("=" * 68)
    return 1 if fatal else 0


class PipelineOrchestrator:
    """Coordinates Drive -> Technical Gate -> Multimodal AI & SEO -> Dedupe -> Sequencer -> Upload."""

    def __init__(
        self,
        config: PipelineConfig,
        *,
        drive: DriveProviderProtocol,
        analyzer: VideoAnalyzerProtocol,
        uploader: YouTubeUploaderProtocol | None = None,
        ledger: StateLedger | None = None,
        quota_tracker: QuotaTracker | None = None,
        now_utc: datetime | None = None,
        persist_ledger_in_dry_run: bool = False,
        folder_drives: dict[str, DriveProviderProtocol] | None = None,
    ) -> None:
        self.config = config
        self.drive = drive
        # Drive providers for the shorts/thumbnails/SEO folders (keyed by folder id).
        self._folder_drives: dict[str, DriveProviderProtocol] = dict(folder_drives or {})
        # Which provider listed each file id, so downloads/moves reach the right folder.
        self._file_routes: dict[str, DriveProviderProtocol] = {}
        self.analyzer = analyzer
        self.uploader = uploader
        self.ledger = ledger or StateLedger(config.state_ledger_path, niche=config.channel_niche)
        self.quota_tracker = quota_tracker or QuotaTracker(
            youtube_daily_limit=config.youtube_daily_quota_limit,
            youtube_upload_cost=config.youtube_upload_quota_cost,
            max_gemini_calls=config.max_gemini_calls_per_run,
        )
        self.now_utc = now_utc
        self.persist_ledger_in_dry_run = persist_ledger_in_dry_run
        self.cleanup_stats = CleanupStats()
        # Loaded lazily on the first run so constructing an orchestrator stays cheap.
        self._seo_rows: list = []
        self._seo_rows_loaded = False

    def _drive_for_folder(self, folder_id: str) -> DriveProviderProtocol:
        """Provider bound to one Drive folder (the main provider for the long folder)."""
        if not folder_id or folder_id == self.config.drive_folder_id:
            return self.drive
        if folder_id not in self._folder_drives:
            self._folder_drives[folder_id] = GoogleDriveClient(
                replace(self.config, drive_folder_id=folder_id)
            )
        return self._folder_drives[folder_id]

    def _provider_for_file(self, file_id: str) -> DriveProviderProtocol:
        return self._file_routes.get(file_id, self.drive)

    def _download(self, video: DriveVideo, dest_path: Path) -> Path:
        return self._provider_for_file(video.file_id).download_video(video, dest_path)

    def _current_utc(self) -> datetime:
        return self.now_utc or datetime.now(timezone.utc)

    def _collect_existing_dedup_records(
        self, batch_accepted: list[CandidatePackage]
    ) -> list[tuple[str, dict[str, Any]]]:
        records: list[tuple[str, dict[str, Any]]] = []
        for entry in self.ledger.published:
            records.append(("published", entry))
        for entry in self.ledger.queued:
            records.append(("queued", entry))
        for cand in batch_accepted:
            records.append(("batch", cand.to_queue_dict()))
        return records

    def _recent_topics(self) -> list[str]:
        topics = [
            str(e.get("canonical_topic") or "")
            for e in self.ledger.published[-12:]
            if str(e.get("canonical_topic") or "").strip()
        ]
        topics.extend(
            str(e.get("canonical_topic") or "")
            for e in self.ledger.queued[-6:]
            if str(e.get("canonical_topic") or "").strip()
        )
        return topics

    def _process_part_groups(
        self,
        part_groups: list,
        description_packs: dict[str, str],
        thumbnail_images: dict[str, str],
        report: RunReport,
        should_mutate_ledger: bool,
    ) -> None:
        """Stitch '<BaseName> part N' groups into one long video and upload it.

        A group is processed only when its parts are contiguous 1..N and the
        matching '<BaseName>.txt' description pack exists — the pack is the
        delivery-complete signal. Each part is recorded in the ledger so the
        same set is never stitched or uploaded twice.
        """
        from yt_pipeline.description_packs import (
            match_pack,
            parse_description_pack,
        )
        from yt_pipeline.models import CandidatePackage as _CandidatePackage
        from yt_pipeline.models import SEOMetadata as _SEOMetadata
        from yt_pipeline.sequencer import compute_next_publish_slots, to_rfc3339_utc

        for group in part_groups:
            base = group.base_name
            parts = group.sorted_parts()
            tracked = [self.ledger.is_drive_file_tracked(v.file_id) for _, v in parts]
            if all(tracked):
                continue
            if any(tracked):
                warn = (
                    f"Part set '{base}' is partially tracked in the ledger; skipped "
                    "to avoid a double upload."
                )
                print(f"  [parts] {warn}")
                report.warnings.append(warn)
                continue
            if not group.contiguous:
                print(
                    f"  [parts] '{base}' not complete yet (parts {group.part_numbers}); "
                    "waiting for the missing parts."
                )
                continue
            pack_id = match_pack(f"{base}.mp4", description_packs)
            if not pack_id:
                print(
                    f"  [parts] '{base}' has {len(parts)} part(s) but no description pack "
                    f"yet — waiting for '{base}.txt' (delivery signal)."
                )
                continue
            if not self.quota_tracker.can_consume_youtube_upload():
                warn = f"YouTube quota guard reached before stitching '{base}'."
                report.warnings.append(warn)
                continue

            print(f"\n[parts] Stitching '{base}' from {len(parts)} part(s): {[v.name for _, v in parts]}")
            try:
                label = re.sub(r"[^A-Za-z0-9_-]+", "_", base).strip("_")[:40] or "video"
                with temporary_video_workspace(
                    self.config.work_dir,
                    f"parts_{label}",
                    min_free_disk_mb=self.config.min_free_disk_mb,
                    stats=self.cleanup_stats,
                ) as workspace:
                    part_paths: list[Path] = []
                    for _, part_video in parts:
                        local_part = workspace / (
                            Path(part_video.name).name or f"part_{part_video.file_id}.mp4"
                        )
                        self._download(part_video, local_part)
                        part_paths.append(local_part)

                    stitched_path = workspace / f"{base}.mp4"
                    stitch_parts(part_paths, stitched_path)
                    print(f"  [parts] stitched into {stitched_path.name}")

                    tech = inspect_video_quality(
                        stitched_path,
                        workspace / "artifacts",
                        self.config,
                        extract_artifacts_on_pass=False,
                    )
                    analysis = self.analyzer.analyze(
                        video_path=stitched_path,
                        filename=stitched_path.name,
                        tech_report=tech,
                        recent_topics=self._recent_topics(),
                    )

                    # The description pack provides the final title/description.
                    pack_local = workspace / "description_pack.txt"
                    self._download(
                        DriveVideo(file_id=pack_id, name="description_pack.txt"),
                        pack_local,
                    )
                    pack_text = pack_local.read_text(encoding="utf-8", errors="replace")
                    pack_title, pack_description, pack_tags = parse_description_pack(
                        pack_text, base.replace("_", " ").strip()
                    )
                    base_seo = analysis.seo
                    analysis.seo = _SEOMetadata(
                        title=pack_title,
                        description=pack_description,
                        tags=pack_tags or (base_seo.tags if base_seo else []),
                        category_id=base_seo.category_id if base_seo else "27",
                        category_name=base_seo.category_name if base_seo else "Education",
                        chapters=base_seo.chapters if base_seo else [],
                        language=base_seo.language if base_seo else "en",
                    )
                    analysis.is_usable = True

                    # Publish slot (same PKT slot system as single videos).
                    now = self._current_utc()
                    publish_at = ""
                    slot_key_val = ""
                    if (
                        self.config.enable_scheduled_publish
                        and self.config.youtube_privacy_status == "private"
                    ):
                        slots = compute_next_publish_slots(
                            1,
                            now_utc=now,
                            tz_name=self.config.schedule_timezone,
                            slot_hours=self.config.schedule_slot_hours,
                            max_per_day=self.config.max_uploads_per_day,
                            booked_slots=self.ledger.booked_schedule_slots(),
                        )
                        if slots:
                            publish_at = to_rfc3339_utc(slots[0])
                            slot_key_val = slot_key(
                                slots[0]
                            )

                    if not self.config.dry_run and self.uploader is None:
                        raise RuntimeError("Live mode requires a configured YouTube uploader.")
                    if self.uploader is None:
                        report.uploaded_count += 1
                        print(f"  [dry-run] would upload stitched '{base}'")
                        continue

                    yt_id = self.uploader.upload(
                        video_path=stitched_path,
                        seo=analysis.seo,
                        privacy_status=self.config.youtube_privacy_status,
                        publish_at_rfc3339=publish_at,
                        made_for_kids=self.config.made_for_kids,
                    )
                    print(f"  [uploaded] stitched video ID={yt_id} (https://youtu.be/{yt_id})")

                    # Thumbnail: '<BaseName>.jpg' image wins; long videos without
                    # one get their first frame.
                    thumb_image_id = match_pack(f"{base}.mp4", thumbnail_images)
                    try:
                        if thumb_image_id:
                            thumb_local = workspace / "thumbnail.jpg"
                            self._download(
                                DriveVideo(file_id=thumb_image_id, name="thumbnail.jpg"),
                                thumb_local,
                            )
                            self.uploader.set_thumbnail(yt_id, thumb_local)
                            print(f"  [thumbnail] image file set for {yt_id}")
                        elif is_long_video(tech.duration_sec, self.config.long_video_min_sec):
                            frame_path = workspace / "thumbnail.jpg"
                            extract_first_frame(stitched_path, frame_path)
                            self.uploader.set_thumbnail(yt_id, frame_path)
                            print(f"  [thumbnail] first frame set for long video {yt_id}")
                    except Exception as exc:  # noqa: BLE001
                        warn = f"Thumbnail failed for '{base}': {describe_error(exc)}"
                        print(f"  [thumbnail] WARNING {warn}")
                        report.warnings.append(warn)

                    # Record every part in the ledger so this set is never
                    # stitched or uploaded again.
                    if should_mutate_ledger:
                        for _, part_video in parts:
                            cand = _CandidatePackage(
                                drive_file_id=part_video.file_id,
                                filename=part_video.name,
                                file_sha256=tech.file_sha256,
                                duration_sec=tech.duration_sec,
                                quality_score=analysis.quality_score,
                                canonical_topic=analysis.canonical_topic,
                                theme_cluster=analysis.theme_cluster,
                                angle=analysis.angle,
                                subtopics=list(analysis.subtopics),
                                keywords=list(analysis.keywords),
                                difficulty_level=analysis.difficulty_level,
                                prerequisite_topics=list(analysis.prerequisite_topics),
                                next_logical_topics=list(analysis.next_logical_topics),
                                summary=analysis.summary,
                                seo=analysis.seo,
                                embedding=[],
                                queued_at=now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                                model_used=analysis.model_used,
                            )
                            self.ledger.record_published(
                                cand,
                                youtube_video_id=yt_id,
                                privacy_status=(
                                    "private" if publish_at else self.config.youtube_privacy_status
                                ),
                                published_at=now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                                scheduled_publish_at=publish_at,
                                scheduled_slot_key=slot_key_val,
                            )
                        self.ledger.save()

                    # Move parts + pack + thumbnail out of the inbox.
                    if not self.config.dry_run:
                        for _, part_video in parts:
                            self._move_drive_safe(
                                part_video.file_id, self.config.drive_processed_folder_id, report
                            )
                        self._move_drive_safe(
                            pack_id, self.config.drive_processed_folder_id, report
                        )
                        if thumb_image_id:
                            self._move_drive_safe(
                                thumb_image_id, self.config.drive_processed_folder_id, report
                            )

                    report.uploaded_count += 1
                    report.records.append(
                        ActionRecord(
                            filename=f"{base}.mp4",
                            drive_file_id=parts[0][1].file_id,
                            outcome="UPLOADED",
                            topic=analysis.canonical_topic,
                            title=analysis.seo.title,
                            quality_score=analysis.quality_score,
                            youtube_video_id=yt_id,
                            reason=f"stitched from {len(parts)} part(s)",
                        )
                    )
            except QuotaExhaustedError as exc:
                warn = f"API quota limit reached while stitching '{base}': {describe_error(exc)}"
                report.warnings.append(warn)
                print(f"  [quota] {warn} — stopping part processing for this run.")
                break
            except Exception as exc:  # noqa: BLE001
                err = f"Part stitching failed for '{base}': {describe_error(exc)}"
                report.errors.append(err)
                report.failed_count += 1
                report.records.append(
                    ActionRecord(
                        filename=f"{base}.mp4",
                        drive_file_id=parts[0][1].file_id,
                        outcome="FAILED",
                        reason=err,
                    )
                )
                print(f"  [error] {err}")


    def _move_drive_safe(self, file_id: str, dest_folder_id: str, report: RunReport) -> None:
        if not dest_folder_id:
            return
        try:
            self._provider_for_file(file_id).move_video(file_id, dest_folder_id)
        except Exception as exc:  # noqa: BLE001
            warn = f"Could not move Drive file {file_id}: {describe_error(exc)}"
            report.warnings.append(warn)
            print(f"  [warn] {warn}")

    def run(self, *, mode_label: str | None = None) -> RunReport:
        mode = mode_label or ("dry_run" if self.config.dry_run else "live")
        report = RunReport(mode=mode, started_at=utc_now_iso())

        print("=" * 68)
        channel_label = f" | channel={self.config.channel_id}" if self.config.channel_id else ""
        print(
            f"YouTube Auto-Upload Pipeline | mode={mode}{channel_label} "
            f"| niche={self.config.channel_niche}"
        )
        print("=" * 68)

        if not self._seo_rows_loaded:
            self._seo_rows_loaded = True
            if self.config.seo_sheet_id:
                from yt_pipeline.sheets_client import load_sheet_rows

                self._seo_rows, sheet_note = load_sheet_rows(self.config)
                print(f"[seo-sheet] {sheet_note}")
                report.warnings.append(sheet_note) if not self._seo_rows else None

        if not self.config.dry_run and self.uploader is None:
            raise RuntimeError("Live mode requires a configured YouTube uploader.")

        try:
            long_provider = self._drive_for_folder(self.config.drive_folder_id)
            discovered = long_provider.list_videos()
            for video in discovered:
                self._file_routes[video.file_id] = long_provider
        except Exception as exc:
            err = f"Failed to list Google Drive folder: {describe_error(exc)}"
            report.errors.append(err)
            report.failed_count += 1
            report.finished_at = utc_now_iso()
            emit_annotation("error", "Drive discovery failed", err)
            return report

        # Shorts folder (separate from the long folder when configured).
        shorts_videos: list[DriveVideo] = []
        if self.config.shorts_folder_id and self.config.shorts_folder_id != self.config.drive_folder_id:
            try:
                shorts_provider = self._drive_for_folder(self.config.shorts_folder_id)
                shorts_videos = shorts_provider.list_videos()
                for video in shorts_videos:
                    self._file_routes[video.file_id] = shorts_provider
                print(f"[discover] Shorts folder: {len(shorts_videos)} video(s).")
            except Exception as exc:  # noqa: BLE001
                warn = f"Shorts folder could not be listed: {describe_error(exc)}"
                print(f"[discover] {warn}")
                report.warnings.append(warn)

        report.discovered_count = len(discovered) + len(shorts_videos)
        part_groups, standalone_long = group_video_parts(discovered)
        standalone_discovered = standalone_long + shorts_videos
        drive_by_id: dict[str, DriveVideo] = {v.file_id: v for v in standalone_discovered}
        print(
            f"[discover] Found {len(discovered)} long-folder file(s) "
            f"and {len(shorts_videos)} shorts file(s)."
        )
        if part_groups:
            print(
                f"[discover] {len(part_groups)} part-based video(s): "
                + ", ".join(f"'{g.base_name}' x{len(g.parts)}" for g in part_groups)
            )

        # Description packs: '<Name>.txt' beside the video. Long videos use the
        # SEO folder, shorts keep their pack inside the shorts folder. Best-effort.
        description_packs: dict[str, str] = {}
        pack_folders = [
            self.config.drive_folder_id,
            self.config.seo_folder_id,
            self.config.shorts_folder_id,
        ]
        try:
            from yt_pipeline.description_packs import sidecar_stem

            for folder_id in dict.fromkeys(f for f in pack_folders if f):
                provider = self._drive_for_folder(folder_id)
                for text_file in provider.list_text_files():
                    stem = sidecar_stem(text_file.name)
                    if stem:
                        description_packs[stem] = text_file.file_id
                        self._file_routes.setdefault(text_file.file_id, provider)
            if description_packs:
                print(f"[packs] Found {len(description_packs)} description pack(s) in Drive.")
        except Exception as exc:  # noqa: BLE001
            warn = f"Description packs could not be listed: {describe_error(exc)}"
            print(f"[packs] {warn}")
            report.warnings.append(warn)

        # Thumbnail images: '<Name>.jpg' from the thumbnails folder (or the long folder).
        thumbnail_images: dict[str, str] = {}
        try:
            from yt_pipeline.description_packs import image_stem

            thumb_provider = self._drive_for_folder(
                self.config.thumbnails_folder_id or self.config.drive_folder_id
            )
            for image_file in thumb_provider.list_image_files():
                stem = image_stem(image_file.name)
                if stem:
                    thumbnail_images[stem] = image_file.file_id
                    self._file_routes.setdefault(image_file.file_id, thumb_provider)
            if thumbnail_images:
                print(f"[images] Found {len(thumbnail_images)} thumbnail image(s) in Drive.")
        except Exception as exc:  # noqa: BLE001
            warn = f"Thumbnail images could not be listed: {describe_error(exc)}"
            print(f"[images] {warn}")
            report.warnings.append(warn)

        # Reconcile previously queued items: keep only those still present in Drive
        existing_queued: list[CandidatePackage] = []
        for q_cand in self.ledger.queued_candidates():
            if q_cand.drive_file_id in drive_by_id:
                existing_queued.append(q_cand)
            else:
                print(
                    f"  [queue] Pruning stale queued video no longer in Drive: {q_cand.filename}"
                )

        # Filter fresh Drive videos (skip already published, queued, or permanently rejected)
        fresh_videos: list[DriveVideo] = []
        for vid in standalone_discovered:
            if self.ledger.is_drive_file_tracked(vid.file_id):
                report.already_tracked_count += 1
                continue
            fresh_videos.append(vid)

        print(
            f"[state] Published={len(self.ledger.published)} | ActiveQueued={len(existing_queued)} "
            f"| Rejected={len(self.ledger.rejected)} | FreshToInspect={len(fresh_videos)}"
        )

        newly_accepted: list[CandidatePackage] = []
        should_mutate_ledger = (not self.config.dry_run) or self.persist_ledger_in_dry_run

        # ------------------------------------------------------------------
        # PHASE 1: Stream-Inspect & Analyze each fresh video (1 file on disk at a time!)
        # ------------------------------------------------------------------
        for video in fresh_videos:
            print(f"\n[inspect] Processing: {video.name} (id={video.file_id})")
            try:
                with temporary_video_workspace(
                    self.config.work_dir,
                    video.file_id,
                    min_free_disk_mb=self.config.min_free_disk_mb,
                    stats=self.cleanup_stats,
                ) as workspace:
                    local_video = workspace / (Path(video.name).name or f"{video.file_id}.mp4")
                    self._download(video, local_video)

                    # Step 1A: Zero-API-cost technical A/V quality gate
                    tech = inspect_video_quality(
                        local_video,
                        workspace / "artifacts",
                        self.config,
                        extract_artifacts_on_pass=True,
                    )
                    report.analyzed_count += 1

                    # Fast binary duplicate check (catches re-uploaded identical file before Gemini!)
                    if tech.file_sha256:
                        existing_records = self._collect_existing_dedup_records(newly_accepted)
                        sha_check = check_duplicate_topic(
                            {
                                "drive_file_id": video.file_id,
                                "file_sha256": tech.file_sha256,
                                "canonical_topic": "",
                            },
                            existing_records,
                        )
                        if sha_check.is_duplicate:
                            print(f"  [duplicate-binary] {sha_check.reason}")
                            report.rejected_duplicate_count += 1
                            report.records.append(
                                ActionRecord(
                                    filename=video.name,
                                    drive_file_id=video.file_id,
                                    outcome="REJECTED_DUPLICATE",
                                    reason=sha_check.reason,
                                )
                            )
                            if should_mutate_ledger:
                                self.ledger.record_rejected(
                                    drive_file_id=video.file_id,
                                    filename=video.name,
                                    category="DUPLICATE_TOPIC",
                                    reason=sha_check.reason,
                                    file_sha256=tech.file_sha256,
                                )
                            continue

                    if not tech.passed and not self.config.quality_gate_enabled:
                        print(
                            f"  [gate-off] technical gate bypassed ({tech.summary_reason()})"
                        )
                    elif not tech.passed:
                        reason = tech.summary_reason()
                        print(f"  [reject-tech] {reason}")
                        report.rejected_quality_count += 1
                        report.records.append(
                            ActionRecord(
                                filename=video.name,
                                drive_file_id=video.file_id,
                                outcome="REJECTED_QUALITY",
                                reason=f"Technical gate: {reason}",
                            )
                        )
                        if should_mutate_ledger:
                            self.ledger.record_rejected(
                                drive_file_id=video.file_id,
                                filename=video.name,
                                category="QUALITY_TECHNICAL",
                                reason=reason,
                                file_sha256=tech.file_sha256,
                                metrics={
                                    "codes": tech.failure_codes,
                                    "duration_sec": tech.duration_sec,
                                    "resolution": f"{tech.width}x{tech.height}",
                                    "black_frame_ratio": tech.black_frame_ratio,
                                    "median_blur_variance": tech.median_blur_variance,
                                    "audio_mean_db": tech.audio_mean_db,
                                },
                            )
                            if not self.config.dry_run:
                                self._move_drive_safe(
                                    video.file_id, self.config.drive_rejected_folder_id, report
                                )
                        continue

                    print(
                        f"  [tech-ok] {tech.width}x{tech.height} {tech.duration_sec:.1f}s "
                        f"blur={tech.median_blur_variance:.1f} black={tech.black_frame_ratio*100:.0f}% "
                        f"audio={tech.audio_mean_db}dB"
                    )

                    # Step 1B: Multimodal Gemini review & deep video-specific SEO
                    analysis = self.analyzer.analyze(
                        video_path=local_video,
                        filename=video.name,
                        tech_report=tech,
                        recent_topics=self._recent_topics(),
                    )

                    # Step 1B1: User description pack (sidecar text file wins over Gemini)
                    from yt_pipeline.description_packs import (
                        match_pack,
                        parse_description_pack,
                    )
                    from yt_pipeline.models import SEOMetadata as _SEOMetadata

                    pack_file_id = match_pack(video.name, description_packs)
                    if pack_file_id:
                        try:
                            pack_local = workspace / "description_pack.txt"
                            self._download(
                                DriveVideo(file_id=pack_file_id, name="description_pack.txt"),
                                pack_local,
                            )
                            pack_text = pack_local.read_text(encoding="utf-8", errors="replace")
                            fallback_title = Path(video.name).stem.replace("_", " ").strip()
                            pack_title, pack_description, pack_tags = parse_description_pack(
                                pack_text, fallback_title
                            )
                            base_seo = analysis.seo
                            analysis.seo = _SEOMetadata(
                                title=pack_title,
                                description=pack_description,
                                tags=pack_tags or (base_seo.tags if base_seo else []),
                                category_id=base_seo.category_id if base_seo else "27",
                                category_name=base_seo.category_name if base_seo else "Education",
                                chapters=base_seo.chapters if base_seo else [],
                                language=base_seo.language if base_seo else "en",
                            )
                            analysis.is_usable = True
                            print(f"  [pack] description pack applied for {video.name}")
                        except Exception as exc:  # noqa: BLE001
                            warn = f"Description pack failed for {video.name}: {describe_error(exc)}"
                            print(f"  [pack] WARNING {warn}")
                            report.warnings.append(warn)

                    # Step 1B2: Google Sheets SEO override (Sheet wins, Gemini is fallback)
                    if self._seo_rows:
                        from yt_pipeline.sheets_client import apply_sheet_override

                        merged_seo, sheet_note = apply_sheet_override(
                            analysis.seo, self._seo_rows, video.name
                        )
                        if sheet_note:
                            print(f"  [sheet] {sheet_note}")
                            analysis.seo = merged_seo
                            if merged_seo is not None:
                                analysis.is_usable = True

                    if (
                        not self.config.quality_gate_enabled
                        and analysis.seo is not None
                        and not analysis.is_usable
                    ):
                        analysis.is_usable = True
                        print(
                            f"  [gate-off] AI quality gate bypassed (score={analysis.quality_score})"
                        )

                    if not analysis.is_usable or analysis.seo is None:
                        reason = analysis.rejection_reason or (
                            f"AI quality score {analysis.quality_score}/100 below {self.config.min_quality_score}."
                        )
                        print(f"  [reject-ai] score={analysis.quality_score} | {reason}")
                        report.rejected_quality_count += 1
                        report.records.append(
                            ActionRecord(
                                filename=video.name,
                                drive_file_id=video.file_id,
                                outcome="REJECTED_QUALITY",
                                topic=analysis.canonical_topic,
                                quality_score=analysis.quality_score,
                                reason=f"AI review: {reason}",
                            )
                        )
                        if should_mutate_ledger:
                            self.ledger.record_rejected(
                                drive_file_id=video.file_id,
                                filename=video.name,
                                category="QUALITY_AI",
                                reason=reason,
                                file_sha256=tech.file_sha256,
                                canonical_topic=analysis.canonical_topic,
                                quality_score=analysis.quality_score,
                                metrics=analysis.quality_breakdown,
                            )
                            if not self.config.dry_run:
                                self._move_drive_safe(
                                    video.file_id, self.config.drive_rejected_folder_id, report
                                )
                        continue

                    candidate = CandidatePackage(
                        drive_file_id=video.file_id,
                        filename=video.name,
                        file_sha256=tech.file_sha256,
                        duration_sec=tech.duration_sec,
                        quality_score=analysis.quality_score,
                        canonical_topic=analysis.canonical_topic,
                        theme_cluster=analysis.theme_cluster,
                        angle=analysis.angle,
                        subtopics=list(analysis.subtopics),
                        keywords=list(analysis.keywords),
                        difficulty_level=analysis.difficulty_level,
                        prerequisite_topics=list(analysis.prerequisite_topics),
                        next_logical_topics=list(analysis.next_logical_topics),
                        summary=analysis.summary,
                        seo=analysis.seo,
                        embedding=list(analysis.embedding),
                        queued_at=self._current_utc().strftime("%Y-%m-%dT%H:%M:%SZ"),
                        model_used=analysis.model_used,
                    )

                    # Step 1C: Multi-layer semantic topic deduplication
                    dedup = check_duplicate_topic(
                        candidate.to_queue_dict(),
                        self._collect_existing_dedup_records(newly_accepted),
                        lexical_threshold=self.config.dedup_lexical_threshold,
                        embedding_threshold=self.config.dedup_embedding_threshold,
                    )
                    if dedup.is_duplicate:
                        print(f"  [reject-dup] {dedup.reason}")
                        report.rejected_duplicate_count += 1
                        report.records.append(
                            ActionRecord(
                                filename=video.name,
                                drive_file_id=video.file_id,
                                outcome="REJECTED_DUPLICATE",
                                topic=candidate.canonical_topic,
                                title=candidate.seo.title,
                                quality_score=candidate.quality_score,
                                reason=dedup.reason,
                            )
                        )
                        if should_mutate_ledger:
                            self.ledger.record_rejected(
                                drive_file_id=video.file_id,
                                filename=video.name,
                                category="DUPLICATE_TOPIC",
                                reason=dedup.reason,
                                file_sha256=tech.file_sha256,
                                canonical_topic=candidate.canonical_topic,
                                quality_score=candidate.quality_score,
                                metrics={
                                    "match_type": dedup.match_type,
                                    "matched_topic": dedup.matched_topic,
                                    "matched_source": dedup.matched_source,
                                    "confidence": dedup.confidence,
                                },
                            )
                        continue

                    print(
                        f"  [approved] score={candidate.quality_score} "
                        f"level={candidate.difficulty_level} theme={candidate.theme_cluster} "
                        f"topic={candidate.canonical_topic!r}"
                    )
                    newly_accepted.append(candidate)

            except QuotaExhaustedError as exc:
                warn = f"API quota limit reached while analyzing {video.name}: {describe_error(exc)}"
                report.warnings.append(warn)
                print(f"  [quota] {warn} — stopping new inspections for this run.")
                break
            except Exception as exc:  # noqa: BLE001
                err = f"Analysis failed for {video.name}: {describe_error(exc)}"
                report.errors.append(err)
                report.failed_count += 1
                report.records.append(
                    ActionRecord(
                        filename=video.name,
                        drive_file_id=video.file_id,
                        outcome="FAILED",
                        reason=err,
                    )
                )
                print(f"  [error] {err}")

        # ------------------------------------------------------------------
        # PHASE 1.5: Stitch & upload part-based long videos
        # ------------------------------------------------------------------
        if part_groups:
            self._process_part_groups(
                part_groups,
                description_packs,
                thumbnail_images,
                report,
                should_mutate_ledger,
            )

        # ------------------------------------------------------------------
        # PHASE 2: Narrative Sequencing & Channel Pacing
        # ------------------------------------------------------------------
        all_candidates = existing_queued + newly_accepted
        now = self._current_utc()
        plan = build_sequencing_plan(
            all_candidates,
            self.ledger.published,
            self.config,
            now_utc=now,
            booked_slots=self.ledger.booked_schedule_slots(),
        )
        report.pacing_note = plan.pacing_note
        print(f"\n[sequence] {plan.pacing_note}")
        print(
            f"[sequence] Selected={len(plan.selected)} | Held in queue={len(plan.held)}"
        )

        # Persist queue before attempting uploads so Gemini analysis is never wasted on transient crash
        if should_mutate_ledger:
            self.ledger.replace_queue([p.candidate for p in plan.selected] + list(plan.held))
            self.ledger.save()

        # ------------------------------------------------------------------
        # PHASE 3: Upload Approved Picks (1 file downloaded & immediately deleted at a time!)
        # ------------------------------------------------------------------
        remaining_queue = list(plan.held)
        for held_cand in plan.held:
            report.queued_count += 1
            report.records.append(
                ActionRecord(
                    filename=held_cand.filename,
                    drive_file_id=held_cand.drive_file_id,
                    outcome="QUEUED",
                    topic=held_cand.canonical_topic,
                    title=held_cand.seo.title,
                    quality_score=held_cand.quality_score,
                    reason=held_cand.hold_reason,
                )
            )

        for pick in plan.selected:
            cand = pick.candidate
            rationale_str = "; ".join(pick.rationale[:3])
            print(
                f"\n[publish] Picked '{cand.seo.title}' "
                f"(score={pick.sequence_score}, {rationale_str})"
            )

            if self.config.dry_run:
                report.dry_run_ready_count += 1
                report.records.append(
                    ActionRecord(
                        filename=cand.filename,
                        drive_file_id=cand.drive_file_id,
                        outcome="DRY_RUN_READY",
                        topic=cand.canonical_topic,
                        title=cand.seo.title,
                        quality_score=cand.quality_score,
                        scheduled_label=pick.scheduled_label,
                        reason=f"Dry run — would upload ({rationale_str})",
                    )
                )
                continue

            # Live Upload path
            if not self.quota_tracker.can_consume_youtube_upload():
                warn = (
                    f"YouTube quota guard reached before uploading {cand.filename}; "
                    "holding in queue for next run."
                )
                report.warnings.append(warn)
                cand.hold_reason = warn
                remaining_queue.append(cand)
                report.queued_count += 1
                report.records.append(
                    ActionRecord(
                        filename=cand.filename,
                        drive_file_id=cand.drive_file_id,
                        outcome="QUEUED",
                        topic=cand.canonical_topic,
                        title=cand.seo.title,
                        quality_score=cand.quality_score,
                        reason=warn,
                    )
                )
                continue

            drive_video = drive_by_id.get(cand.drive_file_id) or DriveVideo(
                file_id=cand.drive_file_id, name=cand.filename
            )
            assert self.uploader is not None

            try:
                with temporary_video_workspace(
                    self.config.work_dir,
                    f"upload_{cand.drive_file_id}",
                    min_free_disk_mb=self.config.min_free_disk_mb,
                    stats=self.cleanup_stats,
                ) as upload_ws:
                    upload_path = upload_ws / (Path(cand.filename).name or f"{cand.drive_file_id}.mp4")
                    self._download(drive_video, upload_path)

                    yt_id = self.uploader.upload(
                        video_path=upload_path,
                        seo=cand.seo,
                        privacy_status=self.config.youtube_privacy_status,
                        publish_at_rfc3339=pick.scheduled_publish_at_utc,
                        made_for_kids=self.config.made_for_kids,
                    )
                    print(f"  [uploaded] YouTube video ID={yt_id} (https://youtu.be/{yt_id})")

                    # Custom thumbnail: '<name>.jpg' image file wins; long-form
                    # videos without one get their first frame. Shorts keep
                    # YouTube's auto thumbnail.
                    from yt_pipeline.description_packs import match_pack as _match_pack

                    thumb_image_id = _match_pack(cand.filename, thumbnail_images)
                    if thumb_image_id or is_long_video(cand.duration_sec, self.config.long_video_min_sec):
                        try:
                            if thumb_image_id:
                                thumb_local = upload_ws / "thumbnail.jpg"
                                self._download(
                                    DriveVideo(file_id=thumb_image_id, name="thumbnail.jpg"),
                                    thumb_local,
                                )
                                self.uploader.set_thumbnail(yt_id, thumb_local)
                                print(f"  [thumbnail] image file set for {yt_id}")
                            else:
                                frame_path = upload_ws / "thumbnail.jpg"
                                extract_first_frame(upload_path, frame_path)
                                self.uploader.set_thumbnail(yt_id, frame_path)
                                print(f"  [thumbnail] first frame set for long video {yt_id}")
                        except Exception as exc:  # noqa: BLE001
                            warn = (
                                f"Thumbnail failed for {cand.filename}: "
                                f"{describe_error(exc)}"
                            )
                            print(f"  [thumbnail] WARNING {warn}")
                            report.warnings.append(warn)

                    # Persist ledger IMMEDIATELY upon upload success (prevents duplicate upload on later failure)
                    computed_slot_key = ""
                    if pick.scheduled_publish_at_utc:
                        from yt_pipeline.sequencer import parse_iso_utc
                        import pytz

                        parsed_utc = parse_iso_utc(pick.scheduled_publish_at_utc)
                        if parsed_utc:
                            computed_slot_key = slot_key(
                                parsed_utc.astimezone(pytz.timezone(self.config.schedule_timezone))
                            )

                    self.ledger.record_published(
                        cand,
                        youtube_video_id=yt_id,
                        privacy_status=(
                            "private" if pick.scheduled_publish_at_utc else self.config.youtube_privacy_status
                        ),
                        published_at=now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                        scheduled_publish_at=pick.scheduled_publish_at_utc,
                        scheduled_slot_key=computed_slot_key,
                    )
                    self.ledger.save()

                    self._move_drive_safe(
                        cand.drive_file_id, self.config.drive_processed_folder_id, report
                    )

                    report.uploaded_count += 1
                    report.records.append(
                        ActionRecord(
                            filename=cand.filename,
                            drive_file_id=cand.drive_file_id,
                            outcome="UPLOADED",
                            topic=cand.canonical_topic,
                            title=cand.seo.title,
                            quality_score=cand.quality_score,
                            youtube_video_id=yt_id,
                            scheduled_label=pick.scheduled_label,
                            reason=rationale_str,
                        )
                    )
            except QuotaExhaustedError as exc:
                warn = f"YouTube quota exhausted while uploading {cand.filename}: {describe_error(exc)}"
                report.warnings.append(warn)
                cand.hold_reason = warn
                remaining_queue.append(cand)
                report.queued_count += 1
                report.records.append(
                    ActionRecord(
                        filename=cand.filename,
                        drive_file_id=cand.drive_file_id,
                        outcome="QUEUED",
                        topic=cand.canonical_topic,
                        title=cand.seo.title,
                        quality_score=cand.quality_score,
                        reason=warn,
                    )
                )
                break
            except Exception as exc:  # noqa: BLE001
                err = f"Upload failed for {cand.filename}: {describe_error(exc)}"
                report.errors.append(err)
                report.failed_count += 1
                # Keep candidate in queue so next run can retry without re-spending Gemini tokens
                cand.hold_reason = f"Retryable upload failure: {describe_error(exc)}"
                remaining_queue.append(cand)
                report.records.append(
                    ActionRecord(
                        filename=cand.filename,
                        drive_file_id=cand.drive_file_id,
                        outcome="FAILED",
                        topic=cand.canonical_topic,
                        title=cand.seo.title,
                        quality_score=cand.quality_score,
                        reason=err,
                    )
                )
                print(f"  [error] {err}")

        # Finalize queue & cleanup safety sweep
        extra_freed = purge_work_directory(self.config.work_dir)
        report.bytes_cleaned_up = self.cleanup_stats.total_bytes_freed + extra_freed
        report.quota_calls_gemini = self.quota_tracker.gemini_calls_used
        report.quota_used_youtube = self.quota_tracker.youtube_units_used
        report.finished_at = utc_now_iso()

        if should_mutate_ledger:
            if not self.config.dry_run:
                self.ledger.replace_queue(remaining_queue)
            self.ledger.record_run_stats(
                mode=mode,
                summary=(
                    f"discovered={report.discovered_count} uploaded={report.uploaded_count} "
                    f"queued={report.queued_count} rejected_quality={report.rejected_quality_count} "
                    f"rejected_dup={report.rejected_duplicate_count}"
                ),
            )
            self.ledger.save()

        md = render_markdown_report(report)
        print("\n" + md)
        write_step_summary(md)
        return report
