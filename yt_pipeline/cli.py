"""Command-line entrypoint for local runs, mobile GitHub Actions triggers, and offline simulation."""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

from yt_pipeline.ai_analyzer import GeminiRestClient, GeminiVideoAnalyzer
from yt_pipeline.config import PipelineConfig
from yt_pipeline.drive_client import GoogleDriveClient
from yt_pipeline.media_inspector import inspect_video_quality
from yt_pipeline.orchestrator import (
    PipelineOrchestrator,
    run_doctor,
    validate_config_offline,
)
from yt_pipeline.retry import QuotaTracker, describe_error
from yt_pipeline.security import emit_annotation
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
    return parser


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

    # Standard pipeline run (live or dry_run)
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
    analyzer = GeminiVideoAnalyzer(config, gemini_client)
    uploader = None if config.dry_run else YouTubeAPIUploader(config, quota_tracker=quota)

    orchestrator = PipelineOrchestrator(
        config,
        drive=drive,
        analyzer=analyzer,
        uploader=uploader,
        quota_tracker=quota,
    )
    report = orchestrator.run()
    return 1 if report.failed_count > 0 else 0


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
