"""Full end-to-end pipeline integration, dry-run, failure-recovery, and CLI verification tests."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import Mock

from yt_pipeline.cli import main as cli_main
from yt_pipeline.config import PipelineConfig
from yt_pipeline.models import DriveVideo, MultimodalAnalysis, SEOMetadata
from yt_pipeline.orchestrator import PipelineOrchestrator
from yt_pipeline.retry import QuotaTracker
from yt_pipeline.simulation import (
    MockDriveProvider,
    MockMultimodalAnalyzer,
    MockYouTubeUploader,
    create_synthetic_mp4,
    run_offline_simulation,
)
from yt_pipeline.state_ledger import StateLedger


def test_full_two_cycle_offline_simulation_passes_cleanly():
    ok, reports = run_offline_simulation()
    assert ok is True
    assert len(reports) == 2
    assert reports[0].failed_count == 0
    assert reports[1].failed_count == 0


def test_dry_run_never_uploads_never_mutates_ledger_and_cleans_temp_media(tmp_path: Path):
    drive_dir = tmp_path / "drive"
    work_dir = tmp_path / "work"
    ledger_path = tmp_path / "state" / "published_history.json"

    good_mp4 = create_synthetic_mp4(drive_dir / "ep1.mp4", variant="good", duration_sec=6.0)
    drive = MockDriveProvider(
        {"d1": (DriveVideo(file_id="d1", name="ep1.mp4", size_bytes=good_mp4.stat().st_size), good_mp4)}
    )
    quota = QuotaTracker()
    catalog = {
        "ep1.mp4": MultimodalAnalysis(
            is_usable=True,
            quality_score=91,
            canonical_topic="compound interest fundamentals",
            theme_cluster="index-investing",
            angle="visual exponential growth timeline",
            subtopics=["rule of 72"],
            keywords=["compound interest", "rule of 72", "exponential growth", "long term investing"],
            difficulty_level="foundational",
            prerequisite_topics=[],
            next_logical_topics=["index fund expense ratios"],
            observed_moments=["00:02 Rule of 72 doubling chart"],
            summary="Shows how compound interest accelerates using the Rule of 72.",
            seo=SEOMetadata(
                title="Compound Interest and the Rule of 72 Explained Visually",
                description=(
                    "Walkthrough of the Rule of 72 doubling chart shown at 00:02 demonstrating why "
                    "starting long term investing early beats chasing higher returns later.\n\n"
                    "#CompoundInterest #RuleOf72 #Investing"
                ),
                tags=["compound interest", "rule of 72", "long term investing", "exponential growth"],
                category_id="27",
            ),
        )
    }
    analyzer = MockMultimodalAnalyzer(catalog, quota)
    uploader = Mock()

    cfg = PipelineConfig(
        drive_folder_id="raw",
        dry_run=True,
        state_ledger_path=ledger_path,
        work_dir=work_dir,
        min_free_disk_mb=64,
    )
    report = PipelineOrchestrator(cfg, drive=drive, analyzer=analyzer, uploader=uploader, quota_tracker=quota).run()

    assert report.dry_run_ready_count == 1
    assert report.uploaded_count == 0
    uploader.upload.assert_not_called()
    assert not ledger_path.exists(), "Dry run must not mutate production ledger on disk"
    assert not work_dir.exists(), "Dry run must clean up all temporary media"


def test_identical_binary_reupload_is_blocked_before_spending_gemini_quota(tmp_path: Path):
    drive_dir = tmp_path / "drive"
    work_dir = tmp_path / "work"
    ledger_path = tmp_path / "state" / "published_history.json"

    mp4 = create_synthetic_mp4(drive_dir / "original.mp4", variant="good", duration_sec=6.0)
    copy_mp4 = drive_dir / "renamed_reupload.mp4"
    copy_mp4.write_bytes(mp4.read_bytes())

    drive = MockDriveProvider(
        {
            "d1": (DriveVideo(file_id="d1", name="original.mp4", size_bytes=mp4.stat().st_size), mp4),
            "d2": (DriveVideo(file_id="d2", name="renamed_reupload.mp4", size_bytes=copy_mp4.stat().st_size), copy_mp4),
        }
    )
    quota = QuotaTracker()
    analysis = MultimodalAnalysis(
        is_usable=True,
        quality_score=90,
        canonical_topic="dollar cost averaging basics",
        theme_cluster="index-investing",
        angle="monthly automated investing",
        subtopics=["volatility smoothing"],
        keywords=["dollar cost averaging", "automated investing", "volatility", "monthly contributions"],
        difficulty_level="foundational",
        prerequisite_topics=[],
        next_logical_topics=["rebalancing bands"],
        observed_moments=["00:01 Automated monthly chart"],
        summary="Explains automated monthly dollar cost averaging.",
        seo=SEOMetadata(
            title="Dollar Cost Averaging Explained: Why Automated Monthly Investing Works",
            description=(
                "See how automated monthly contributions smooth market volatility using the timeline "
                "chart at 00:01 without trying to time market tops and bottoms.\n\n#DCA #Investing"
            ),
            tags=["dollar cost averaging", "automated investing", "market volatility", "index funds"],
            category_id="27",
        ),
    )
    analyzer = MockMultimodalAnalyzer({"original.mp4": analysis, "renamed_reupload.mp4": analysis}, quota)
    uploader = MockYouTubeUploader(quota)

    cfg = PipelineConfig(
        drive_folder_id="raw",
        dry_run=False,
        state_ledger_path=ledger_path,
        work_dir=work_dir,
        min_free_disk_mb=64,
    )
    report = PipelineOrchestrator(cfg, drive=drive, analyzer=analyzer, uploader=uploader, quota_tracker=quota).run()

    assert report.uploaded_count == 1
    assert report.rejected_duplicate_count == 1
    # Only ONE Gemini call spent (the identical binary copy was caught by SHA-256 before Gemini!)
    assert quota.gemini_calls_used == 1
    assert not work_dir.exists()


def test_ai_quality_rejection_and_upload_failure_recovery(tmp_path: Path):
    drive_dir = tmp_path / "drive"
    work_dir = tmp_path / "work"
    ledger_path = tmp_path / "state" / "published_history.json"

    mp4_bad_ai = create_synthetic_mp4(drive_dir / "offtopic.mp4", variant="good", duration_sec=6.0, label_text="RANDOM")
    mp4_good = create_synthetic_mp4(drive_dir / "good.mp4", variant="good", duration_sec=6.0, label_text="TAXES")

    drive = MockDriveProvider(
        {
            "d-ai-bad": (DriveVideo(file_id="d-ai-bad", name="offtopic.mp4"), mp4_bad_ai),
            "d-good": (DriveVideo(file_id="d-good", name="good.mp4"), mp4_good),
        }
    )
    quota = QuotaTracker()
    catalog = {
        "offtopic.mp4": MultimodalAnalysis(
            is_usable=False,
            quality_score=52,
            rejection_reason="Off-topic unfinished vlog clip with abrupt cut mid-sentence.",
            canonical_topic="unfinished vlog test",
            theme_cluster="off-topic",
        ),
        "good.mp4": MultimodalAnalysis(
            is_usable=True,
            quality_score=91,
            canonical_topic="marginal vs effective tax rate",
            theme_cluster="tax-strategy",
            angle="progressive tax bracket myth debunked",
            subtopics=["federal tax brackets"],
            keywords=["marginal tax rate", "effective tax rate", "tax brackets", "pay raise myth"],
            difficulty_level="foundational",
            prerequisite_topics=[],
            next_logical_topics=["standard vs itemized deduction"],
            observed_moments=["00:02 Marginal tax bracket step diagram"],
            summary="Explains why a raise never lowers your take-home pay across progressive tax brackets.",
            seo=SEOMetadata(
                title="Marginal vs Effective Tax Rate: Why a Raise Never Costs You Money",
                description=(
                    "Using the federal tax bracket step diagram shown at 00:02, see the exact math "
                    "separating your marginal tax rate from your effective tax rate.\n\n#TaxBrackets #Finance"
                ),
                tags=["marginal tax rate", "effective tax rate", "tax brackets explained", "personal finance"],
                category_id="27",
            ),
        ),
    }
    analyzer = MockMultimodalAnalyzer(catalog, quota)
    failing_uploader = Mock()
    failing_uploader.upload.side_effect = RuntimeError("temporary YouTube outage")

    cfg = PipelineConfig(
        drive_folder_id="raw",
        dry_run=False,
        state_ledger_path=ledger_path,
        work_dir=work_dir,
        min_free_disk_mb=64,
    )
    report = PipelineOrchestrator(
        cfg,
        drive=drive,
        analyzer=analyzer,
        uploader=failing_uploader,
        quota_tracker=quota,
        now_utc=datetime(2026, 11, 29, 15, 0, tzinfo=timezone.utc),
    ).run()

    assert report.rejected_quality_count == 1
    assert report.failed_count == 1
    assert not work_dir.exists(), "Temp video must be cleaned up even when upload crashes"

    # Good video must stay safely queued for retry while off-topic video stays permanently rejected
    ledger = StateLedger(ledger_path)
    assert len(ledger.rejected) == 1
    assert ledger.rejected[0]["category"] == "QUALITY_AI"
    assert len(ledger.queued) == 1
    assert ledger.queued[0]["drive_file_id"] == "d-good"


def test_cli_simulate_and_inspect_commands(tmp_path: Path):
    assert cli_main(["--simulate"]) == 0

    good = create_synthetic_mp4(tmp_path / "cli_good.mp4", variant="good", duration_sec=6.0)
    blurry = create_synthetic_mp4(tmp_path / "cli_blur.mp4", variant="blurry", duration_sec=6.0)
    assert cli_main(["--inspect", str(good)]) == 0
    assert cli_main(["--inspect", str(blurry)]) == 1


def test_quota_exhaustion_stops_gracefully_and_preserves_queue(tmp_path: Path):
    from yt_pipeline.retry import QuotaExhaustedError

    drive_dir = tmp_path / "drive"
    work_dir = tmp_path / "work"
    ledger_path = tmp_path / "state" / "published_history.json"

    mp4_a = create_synthetic_mp4(drive_dir / "a.mp4", variant="good", duration_sec=6.0, label_text="A")
    mp4_b = create_synthetic_mp4(drive_dir / "b.mp4", variant="good", duration_sec=6.0, label_text="B")
    drive = MockDriveProvider(
        {
            "d1": (DriveVideo(file_id="d1", name="a.mp4"), mp4_a),
            "d2": (DriveVideo(file_id="d2", name="b.mp4"), mp4_b),
        }
    )

    analyzer = Mock()
    analyzer.analyze.side_effect = QuotaExhaustedError("Gemini 429 daily quota reached")

    cfg = PipelineConfig(
        drive_folder_id="raw",
        dry_run=False,
        state_ledger_path=ledger_path,
        work_dir=work_dir,
        min_free_disk_mb=64,
    )
    report = PipelineOrchestrator(
        cfg,
        drive=drive,
        analyzer=analyzer,
        uploader=Mock(),
        quota_tracker=QuotaTracker(),
    ).run()

    # Stops immediately after first quota error instead of hammering API on video 2
    assert analyzer.analyze.call_count == 1
    assert len(report.warnings) == 1
    assert report.failed_count == 0
    assert not work_dir.exists()

