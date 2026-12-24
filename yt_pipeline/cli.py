"""Command-line entrypoint for local runs, mobile GitHub Actions triggers, and offline simulation."""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

from yt_pipeline.ai_analyzer import GeminiRestClient, GeminiVideoAnalyzer
from yt_pipeline.channel_report import ChannelOutcome, render_multi_channel_rollup
from yt_pipeline.channels import load_channels
from yt_pipeline.config import PipelineConfig
from yt_pipeline.drive_client import GoogleDriveClient
from yt_pipeline.media_inspector import inspect_video_quality
from yt_pipeline.orchestrator import (
    PipelineOrchestrator,
    run_doctor,
    validate_config_offline,
)
from yt_pipeline.retry import QuotaTracker, describe_error
from yt_pipeline.security import emit_annotation, write_step_summary
from yt_pipeline.simulation import run_offline_simulation
from yt_pipeline.youtube_uploader import YouTubeAPIUploader


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="yt-pipeline",
        description="Autonomous Google Drive -> Multimodal AI Review & Deep SEO -> YouTube Pipeline",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--simulate",
        action="store_true",
        help="Run full offline end-to-end simulation with synthetic MP4 files (zero secrets required)",
    )
    mode.add_argument(
        "--validate-config",
        action="store_true",
        help="Offline validation of config, credential JSON shapes, ffmpeg, and ledger schema",
    )
    mode.add_argument(
        "--doctor",
        action="store_true",
        help="Live preflight check of Google Drive, Gemini API, YouTube OAuth, disk, and ledger",
    )
    mode.add_argument(
        "--inspect",
        metavar="VIDEO_PATH",
        help="Run local zero-API technical A/V quality gate on a single video file",
    )

    run_flag = parser.add_mutually_exclusive_group()
    run_flag.add_argument("--dry-run", action="store_true", help="Force dry-run mode (no YouTube upload)")
    run_flag.add_argument("--live", action="store_true", help="Force live upload mode")

    mode.add_argument(
        "--set-private",
        metavar="VIDEO_ID",
        help="Cancel scheduled publishing for one video and keep it private",
    )
    mode.add_argument(
        "--delete",
        dest="delete_video",
        metavar="VIDEO_ID",
        help="Permanently delete one uploaded video (irreversible).",
    )
    mode.add_argument(
        "--views-report",
        action="store_true",
        help="Fetch public view/like stats for every published video (no credentials needed).",
    )
    parser.add_argument(
        "--channel",
        metavar="ID",
        help="Run only this channel id from CHANNELS_JSON (default: every configured channel)",
    )
    parser.add_argument(
        "--list-channels",
        action="store_true",
        help="Print every channel id discovered in CHANNELS_JSON and exit",
    )
    return parser


def _mark_ledger_entry_deleted(state_dir: Path, video_id: str) -> None:
    """Flag a ledger entry as deleted so reports stop counting it."""
    import json as _json

    for ledger_path in sorted(state_dir.glob("published_history*.json")):
        try:
            data = _json.loads(ledger_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        changed = False
        for item in data.get("published", []):
            if item.get("youtube_video_id") == video_id and not item.get("deleted"):
                item["deleted"] = True
                changed = True
        if changed:
            ledger_path.write_text(_json.dumps(data, indent=2), encoding="utf-8")
            print(f"Ledger updated: {ledger_path}", flush=True)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    config = PipelineConfig.from_env()
    if args.dry_run:
        config = replace(config, dry_run=True)
    elif args.live:
        config = replace(config, dry_run=False)

    if args.simulate:
        ok, _ = run_offline_simulation()
        return 0 if ok else 1

    if args.validate_config:
        ok, ok_items, problems = validate_config_offline(config)
        for item in ok_items:
            print(f"[OK] {item}")
        for prob in problems:
            print(f"[FAIL] {prob}")
            emit_annotation("error", "Config validation", prob)
        return 0 if ok else 1

    if args.doctor:
        return run_doctor(config)

    if args.views_report:
        from yt_pipeline.views_report import (
            collect_video_stats,
            format_stats_report,
            load_ledger_video_ids,
            write_stats_snapshot,
        )

        state_dir = Path(config.state_ledger_path).parent
        entries = load_ledger_video_ids(state_dir)
        rows = collect_video_stats(entries)
        report = format_stats_report(rows)
        print(report, flush=True)
        for row in rows:
            note = f" — {row.error}" if row.error else ""
            emit_annotation(
                "notice",
                "Views",
                f"{row.video_id}: {row.views} views, {row.likes} likes "
                f"({row.status}){note}",
            )
        snapshot = state_dir / "views_report.json"
        write_stats_snapshot(rows, snapshot)
        print(f"Wrote {snapshot}", flush=True)
        return 0

    if args.delete_video is not None:
        from yt_pipeline.security import redact_secrets
        from yt_pipeline.youtube_uploader import YouTubeAPIUploader

        # Like set-private: an empty id must fail loudly, never fall through.
        if not args.delete_video:
            msg = "delete: no video id received (client_payload.video_id)"
            print(msg, flush=True)
            emit_annotation("error", "Delete video", msg)
            return 1
        try:
            uploader = YouTubeAPIUploader(config)
            result = uploader.delete_video(args.delete_video)
        except Exception as exc:  # noqa: BLE001
            msg = redact_secrets(f"delete failed: {type(exc).__name__}: {exc}")
            print(msg, flush=True)
            emit_annotation("error", "Delete video", msg)
            return 1
        _mark_ledger_entry_deleted(
            Path(config.state_ledger_path).parent, args.delete_video
        )
        state = "verified gone" if result["verified_gone"] else "deleted (not yet verified)"
        msg = f"Deleted video {result['video_id']} — {state}"
        print(msg, flush=True)
        emit_annotation("notice", "Delete video", msg)
        return 0

    if args.set_private is not None:
        from yt_pipeline.security import redact_secrets
        from yt_pipeline.youtube_uploader import YouTubeAPIUploader

        # Never fall through to the full pipeline from this mode: an empty id
        # must fail loudly instead of starting a surprise live run.
        if not args.set_private:
            msg = "set-private: no video id received (client_payload.video_id)"
            print(msg, flush=True)
            emit_annotation("error", "Set private", msg)
            return 1
        try:
            uploader = YouTubeAPIUploader(config)
            result = uploader.set_video_private(args.set_private)
        except Exception as exc:  # noqa: BLE001
            msg = redact_secrets(f"set-private failed: {type(exc).__name__}: {exc}")
            print(msg, flush=True)
            emit_annotation("error", "Set private", msg)
            return 1
        state = "still-scheduled" if result["scheduled"] else "unscheduled"
        msg = (
            f"Video {result['video_id']}: privacy={result['privacy_status'] or '?'} "
            f"publishAt={result['publish_at'] or '(none)'} -> {state}"
        )
        print(msg, flush=True)
        emit_annotation("notice", "Set private", msg)
        return 0 if result["privacy_status"] == "private" and not result["scheduled"] else 1

    if args.inspect:
        target = Path(args.inspect)
        with tempfile.TemporaryDirectory() as tmp:
            tech = inspect_video_quality(
                target, Path(tmp), config, extract_artifacts_on_pass=False
            )
        payload = {
            "file": str(target),
            "passed": tech.passed,
            "duration_sec": tech.duration_sec,
            "resolution": f"{tech.width}x{tech.height}",
            "fps": tech.fps,
            "black_frame_ratio": tech.black_frame_ratio,
            "median_blur_variance": tech.median_blur_variance,
            "mean_frame_diff": tech.mean_frame_diff,
            "has_audio": tech.has_audio,
            "audio_mean_db": tech.audio_mean_db,
            "audio_max_db": tech.audio_max_db,
            "failure_codes": tech.failure_codes,
            "failure_reasons": tech.failure_reasons,
            "warnings": tech.warnings,
        }
        print(json.dumps(payload, indent=2))
        return 0 if tech.passed else 1

    # ---------------------------------------------------------------
    # Multi-channel dispatch (CHANNELS_JSON). Empty list => single channel.
    # ---------------------------------------------------------------
    channels, channel_problems = load_channels()
    for problem in channel_problems:
        print(f"[CHANNELS] {problem}")
        emit_annotation("warning", "CHANNELS_JSON", problem)
    if channels:
        emit_annotation(
            "notice",
            "Channels configured",
            f"{len(channels)} channel(s): " + ", ".join(ch.channel_id for ch in channels),
        )
    elif not channel_problems:
        emit_annotation(
            "notice",
            "Channels configured",
            "CHANNELS_JSON not set — single-channel mode.",
        )

    if args.list_channels:
        if not channels:
            print("[CHANNELS] No CHANNELS_JSON configured (single-channel mode).")
            return 0
        print(f"[CHANNELS] {len(channels)} channel(s) configured:")
        for ch in channels:
            print(f"  - {ch.channel_id}  ({ch.name})  drive={ch.drive_folder_id}")
        return 0

    if channels:
        selected = channels
        if args.channel:
            wanted = args.channel.strip().lower()
            selected = [ch for ch in channels if ch.channel_id == wanted]
            if not selected:
                msg = f"Channel '{args.channel}' not found in CHANNELS_JSON."
                print(f"[FATAL] {msg}")
                emit_annotation("error", "Channel selection", msg)
                return 1

        # One channel crashing must never stop the others. Each outcome is
        # collected so the roll-up can be printed once, at the end.
        outcomes: list[ChannelOutcome] = []
        for index, channel in enumerate(selected, start=1):
            print("")
            print("#" * 68)
            print(f"# CHANNEL {index}/{len(selected)}: {channel.channel_id} ({channel.name})")
            print("#" * 68)
            channel_config = channel.to_config(config)
            if args.dry_run:
                channel_config = replace(channel_config, dry_run=True)
            elif args.live:
                channel_config = replace(channel_config, dry_run=False)
            # Safety gate: refuse to upload to the wrong channel. Only enforced
            # when the channel pins `youtube_channel_id`; a lookup failure is
            # fatal for live runs and a warning for dry runs.
            blocked = _verify_target_channel(channel_config, channel.channel_id)
            if blocked:
                outcomes.append(
                    ChannelOutcome(
                        channel_id=channel.channel_id,
                        name=channel.name,
                        error=blocked,
                    )
                )
                continue

            try:
                report = _run_single_channel(channel_config)
                outcomes.append(
                    ChannelOutcome(
                        channel_id=channel.channel_id,
                        name=channel.name,
                        report=report,
                    )
                )
            except Exception as exc:  # noqa: BLE001
                err = f"Channel '{channel.channel_id}' crashed: {describe_error(exc)}"
                print(f"[ERROR] {err}")
                emit_annotation("error", f"Channel {channel.channel_id}", err)
                outcomes.append(
                    ChannelOutcome(
                        channel_id=channel.channel_id,
                        name=channel.name,
                        error=err,
                    )
                )

        failed_channels = sum(1 for o in outcomes if not o.ok)
        rollup = render_multi_channel_rollup(outcomes)
        print("")
        print(rollup)
        write_step_summary(rollup)
        print(
            f"[CHANNELS] Finished {len(outcomes)} channel(s); "
            f"{failed_channels} reported failures."
        )
        return 1 if failed_channels else 0

    report = _run_single_channel(config)
    return 1 if report.failed_count > 0 else 0


def _verify_target_channel(config: PipelineConfig, channel_id: str) -> str:
    """Return an error string when uploads must be blocked, else ``""``.

    Catches the single most dangerous multi-channel mistake: a refresh token that
    belongs to a different YouTube account. Cost is 1 quota unit per channel.
    """
    if not config.expected_channel_id.strip():
        return ""
    try:
        from yt_pipeline.channel_identity import (
            describe_identity_for_logs,
            verify_channel_identity,
        )

        ok, result = verify_channel_identity(
            config, expected_channel_id=config.expected_channel_id
        )
    except Exception as exc:  # noqa: BLE001
        if config.dry_run:
            print(f"  [warn] Channel identity check skipped: {describe_error(exc)}")
            return ""
        return f"Channel identity check failed: {describe_error(exc)}"

    if ok:
        print(f"  [identity] token -> {describe_identity_for_logs(result)}")
        return ""

    msg = describe_identity_for_logs(result)
    print(f"  [BLOCKED] {msg}")
    emit_annotation("error", f"Channel {channel_id}", msg)
    if config.dry_run:
        # A dry run publishes nothing, so surfacing the mismatch is enough.
        return ""
    return msg


def build_key_pool(config: PipelineConfig) -> "KeyPool":
    """Build the shared Gemini key pool from config (multi-key rotation)."""
    from yt_pipeline.gemini_keys import KeyPool

    return KeyPool.from_env(
        {
            "GEMINI_API_KEY": config.gemini_api_key,
            "GEMINI_API_KEYS": config.gemini_api_keys,
            "GEMINI_KEY_ROLES": config.gemini_key_roles,
        }
    )


def _run_single_channel(config: PipelineConfig) -> "object":
    """Build the client stack for one channel config and run a single pipeline pass."""
    quota = QuotaTracker(
        youtube_daily_limit=config.youtube_daily_quota_limit,
        youtube_upload_cost=config.youtube_upload_quota_cost,
        max_gemini_calls=config.max_gemini_calls_per_run,
    )
    drive = GoogleDriveClient(config)
    gemini_client = GeminiRestClient(
        config.gemini_api_key,
        model=config.gemini_model,
        api_base=config.gemini_api_base,
        api_version=config.gemini_api_version,
        max_model_attempts=config.max_gemini_model_attempts,
        quota_tracker=quota,
    )
    # Multi-key rotation: one pool shared by every role in this run.
    pool = build_key_pool(config)
    gemini_client.key_pool = pool
    if pool:
        try:
            gemini_client.api_key = pool.next_key(gemini_client.role)
            gemini_client.session.headers["x-goog-api-key"] = gemini_client.api_key
        except Exception as exc:  # noqa: BLE001
            print(f"  [keys] could not select a key: {describe_error(exc)}")
    analyzer = GeminiVideoAnalyzer(config, gemini_client)
    uploader = None if config.dry_run else YouTubeAPIUploader(config, quota_tracker=quota)

    orchestrator = PipelineOrchestrator(
        config,
        drive=drive,
        analyzer=analyzer,
        uploader=uploader,
        quota_tracker=quota,
    )
    return orchestrator.run()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001
        msg = describe_error(exc)
        print(f"[FATAL] Pipeline crashed: {msg}", file=sys.stderr)
        emit_annotation("error", "Pipeline fatal error", msg)
        raise SystemExit(1)
