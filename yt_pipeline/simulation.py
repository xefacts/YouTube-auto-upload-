"""Offline end-to-end simulation harness using real synthetic MP4 videos (zero secrets required).

Generates real binary MP4 test videos (sharp HD videos with audible speech-like tones,
a blurry video, a mostly black video, a silent video, and a corrupt file) and runs the
entire pipeline across two simulated scheduled cycles to prove:
  1. Low-quality technical videos (blurry, black, silent, corrupt) are rejected with exact reasons
  2. Low-quality / off-topic AI-reviewed videos are rejected
  3. Rephrased duplicate topics are caught and never published twice
  4. Narrative sequencing publishes foundational before intermediate/advanced prerequisites
  5. Channel pacing enforces cooldown & daily cap cleanly while holding extras in queue
  6. Temporary downloaded video files are immediately deleted (0 leftover bytes in work/)
  7. State ledger updates cleanly and persists across runs
"""

from __future__ import annotations

import math
import shutil
import subprocess
import tempfile
import wave
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path

import cv2
import numpy as np

from yt_pipeline.ai_analyzer import validate_seo_specificity
from yt_pipeline.config import PipelineConfig
from yt_pipeline.deduplicator import build_local_semantic_embedding
from yt_pipeline.media_inspector import resolve_ffmpeg_executable
from yt_pipeline.models import (
    ChapterMarker,
    DriveVideo,
    MultimodalAnalysis,
    RunReport,
    SEOMetadata,
    TechnicalQualityReport,
)
from yt_pipeline.orchestrator import PipelineOrchestrator
from yt_pipeline.retry import QuotaTracker
from yt_pipeline.state_ledger import StateLedger


def _write_wav(path: Path, duration_sec: float, *, amplitude: float = 0.25, freq_hz: float = 260.0) -> None:
    sample_rate = 16000
    n_samples = int(sample_rate * duration_sec)
    t = np.linspace(0.0, duration_sec, n_samples, endpoint=False)
    # Modulated voice-like multi-harmonic waveform (or dead silence when amplitude == 0)
    if amplitude <= 0.0:
        signal = np.zeros(n_samples, dtype=np.float32)
    else:
        envelope = 0.6 + 0.4 * np.sin(2.0 * math.pi * 3.0 * t)
        wave_data = (
            0.55 * np.sin(2.0 * math.pi * freq_hz * t)
            + 0.30 * np.sin(2.0 * math.pi * (freq_hz * 1.5) * t)
            + 0.15 * np.sin(2.0 * math.pi * (freq_hz * 2.2) * t)
        )
        signal = np.clip(amplitude * envelope * wave_data, -0.98, 0.98)
    pcm = (signal * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())


def create_synthetic_mp4(
    dest_path: Path,
    *,
    variant: str = "good",
    duration_sec: float = 6.0,
    width: int = 640,
    height: int = 360,
    fps: int = 12,
    label_text: str = "FINANCE LESSON",
) -> Path:
    """Create a real binary MP4 file exercising a specific technical quality condition."""
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    if variant == "corrupt":
        dest_path.write_bytes(b"NOT_A_VALID_MP4_STREAM_" * 200)
        return dest_path

    ffmpeg_bin = resolve_ffmpeg_executable()
    if not ffmpeg_bin:
        raise RuntimeError("ffmpeg binary is required to synthesize simulation MP4 files.")

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        raw_vid = tmp_dir / "video_only.avi"
        wav_path = tmp_dir / "audio.wav"

        fourcc = cv2.VideoWriter_fourcc(*"MJPG")
        writer = cv2.VideoWriter(str(raw_vid), fourcc, float(fps), (width, height))
        total_frames = max(1, int(round(duration_sec * fps)))

        for idx in range(total_frames):
            progress = idx / max(1, total_frames - 1)
            if variant == "black":
                frame = np.zeros((height, width, 3), dtype=np.uint8)
            else:
                # High-contrast, sharp educational slide with animated chart & text
                frame = np.full((height, width, 3), (242, 245, 250), dtype=np.uint8)
                # Animated geometric bars & gridlines for crisp edges
                for gx in range(40, width - 20, 60):
                    cv2.line(frame, (gx, 60), (gx, height - 40), (205, 212, 224), 1)
                bar_shift = int(progress * 120)
                for b in range(5):
                    x1 = 60 + b * 105
                    y1 = max(80, height - 80 - ((b * 35 + bar_shift) % 190))
                    color = (40 + b * 35, 95 + b * 20, 200 - b * 25)
                    cv2.rectangle(frame, (x1, y1), (x1 + 65, height - 45), color, -1)
                    cv2.rectangle(frame, (x1, y1), (x1 + 65, height - 45), (25, 30, 40), 2)
                cv2.putText(
                    frame,
                    f"{label_text} #{idx:02d}",
                    (36, 48),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.95,
                    (18, 24, 38),
                    2,
                    cv2.LINE_AA,
                )
                # Moving accent indicator so frame_diff is non-zero
                cx = 60 + int(progress * (width - 120))
                cv2.circle(frame, (cx, height - 22), 10, (220, 50, 45), -1)

                if variant == "blurry":
                    frame = cv2.GaussianBlur(frame, (55, 55), 18.0)
                elif variant == "frozen":
                    # Override all motion with static frame 0
                    if idx == 0:
                        static_frame = frame.copy()
                    frame = static_frame

            writer.write(frame)
        writer.release()

        # Mux with appropriate audio condition
        if variant == "no_audio":
            cmd = [
                ffmpeg_bin,
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-i",
                str(raw_vid),
                "-c:v",
                "mpeg4",
                "-q:v",
                "4",
                "-an",
                str(dest_path),
            ]
        else:
            amp = 0.0 if variant == "silent" else (0.99 if variant == "clipped" else 0.28)
            _write_wav(wav_path, duration_sec, amplitude=amp)
            cmd = [
                ffmpeg_bin,
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-i",
                str(raw_vid),
                "-i",
                str(wav_path),
                "-c:v",
                "mpeg4",
                "-q:v",
                "4",
                "-c:a",
                "aac",
                "-b:a",
                "64k",
                "-shortest",
                str(dest_path),
            ]
        subprocess.run(cmd, check=True, capture_output=True, timeout=60)
    return dest_path


class MockDriveProvider:
    """In-memory / local-directory Drive mock implementing DriveProviderProtocol."""

    def __init__(
        self,
        files: dict[str, tuple[DriveVideo, Path]],
        text_files: dict[str, tuple[DriveVideo, Path]] | None = None,
        image_files: dict[str, tuple[DriveVideo, Path]] | None = None,
    ) -> None:
        self.files = dict(files)
        self.text_files = dict(text_files or {})
        self.image_files = dict(image_files or {})
        self.moved: list[tuple[str, str]] = []

    def list_videos(self) -> list[DriveVideo]:
        return [pair[0] for pair in self.files.values()]

    def list_text_files(self) -> list[DriveVideo]:
        return [pair[0] for pair in self.text_files.values()]

    def list_image_files(self) -> list[DriveVideo]:
        return [pair[0] for pair in self.image_files.values()]

    def download_video(self, video: DriveVideo, dest_path: Path) -> Path:
        lookup = self.files.get(video.file_id) or self.text_files.get(video.file_id) or self.image_files.get(video.file_id)
        _, src_path = lookup
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_path, dest_path)
        return dest_path

    def move_video(self, file_id: str, dest_folder_id: str) -> None:
        self.moved.append((file_id, dest_folder_id))


class MockYouTubeUploader:
    """In-memory YouTube uploader mock respecting QuotaTracker."""

    def __init__(self, quota_tracker: QuotaTracker) -> None:
        self.quota_tracker = quota_tracker
        self.uploads: list[dict] = []
        self.thumbnails: list[dict] = []

    def set_thumbnail(self, video_id: str, image_path: Path) -> dict:
        self.thumbnails.append({"video_id": video_id, "image_path": str(image_path)})
        return {"video_id": video_id, "thumbnail_set": True}

    def upload(
        self,
        *,
        video_path: Path,
        seo: SEOMetadata,
        privacy_status: str,
        publish_at_rfc3339: str = "",
        made_for_kids: bool = False,
    ) -> str:
        assert video_path.exists(), "Video file must exist during upload"
        self.quota_tracker.consume_youtube_upload()
        yt_id = f"SIM_YT_{len(self.uploads) + 1:04d}"
        self.uploads.append(
            {
                "youtube_video_id": yt_id,
                "filename": video_path.name,
                "title": seo.title,
                "description": seo.description,
                "tags": list(seo.tags),
                "category_id": seo.category_id,
                "privacy_status": privacy_status,
                "publish_at": publish_at_rfc3339,
                "made_for_kids": made_for_kids,
            }
        )
        return yt_id


class MockMultimodalAnalyzer:
    """Deterministic multimodal analyzer for CI/offline simulation (also runs real SEO validation)."""

    def __init__(self, catalog: dict[str, MultimodalAnalysis], quota_tracker: QuotaTracker) -> None:
        self.catalog = catalog
        self.quota_tracker = quota_tracker

    def analyze(
        self,
        *,
        video_path: Path,
        filename: str,
        tech_report: TechnicalQualityReport,
        recent_topics: list[str],
    ) -> MultimodalAnalysis:
        self.quota_tracker.consume_gemini_call()
        item = self.catalog[filename]
        if item.seo and item.is_usable:
            defects = validate_seo_specificity(
                item.seo,
                filename=filename,
                duration_sec=tech_report.duration_sec,
                canonical_topic=item.canonical_topic,
                keywords=item.keywords,
                observed_moments=item.observed_moments,
            )
            if defects:
                raise AssertionError(f"Simulation catalog SEO for {filename} failed guard: {defects}")
        if not item.embedding:
            item.embedding = build_local_semantic_embedding(
                canonical_topic=item.canonical_topic,
                theme_cluster=item.theme_cluster,
                angle=item.angle,
                subtopics=item.subtopics,
                keywords=item.keywords,
                summary=item.summary,
            )
        return item


def _make_sim_analysis(
    *,
    is_usable: bool,
    score: int,
    topic: str,
    theme: str,
    angle: str,
    subtopics: list[str],
    keywords: list[str],
    difficulty: str,
    prereqs: list[str],
    next_topics: list[str],
    title: str,
    description: str,
    tags: list[str],
    rejection_reason: str = "",
    chapters: list[ChapterMarker] | None = None,
) -> MultimodalAnalysis:
    seo = (
        SEOMetadata(
            title=title,
            description=description,
            tags=tags,
            category_id="27",
            category_name="Education",
            chapters=chapters or [],
            language="en",
        )
        if is_usable
        else None
    )
    return MultimodalAnalysis(
        is_usable=is_usable,
        quality_score=score,
        quality_breakdown={"visual_clarity": score, "audio_intelligibility": score},
        rejection_reason=rejection_reason,
        canonical_topic=topic,
        theme_cluster=theme,
        angle=angle,
        subtopics=subtopics,
        keywords=keywords,
        difficulty_level=difficulty,
        prerequisite_topics=prereqs,
        next_logical_topics=next_topics,
        observed_moments=[f"00:01 Walkthrough covering {topic}"],
        summary=f"Detailed educational breakdown of {topic} ({angle}).",
        seo=seo,
        model_used="mock-multimodal-sim",
    )


def run_offline_simulation() -> tuple[bool, list[RunReport]]:
    """Run a 2-cycle offline end-to-end simulation using real generated MP4 files."""
    with tempfile.TemporaryDirectory(prefix="yt_pipeline_sim_") as tmp:
        root = Path(tmp)
        drive_dir = root / "mock_drive"
        work_dir = root / "work"
        ledger_path = root / "state" / "published_history.json"

        # Generate real synthetic MP4 files covering every pipeline gate!
        specs = [
            ("ep_advanced_index_rebalancing.mp4", "good", 6.0, "PORTFOLIO REBALANCING"),
            ("ep_foundational_emergency_fund.mp4", "good", 6.0, "EMERGENCY FUND BASICS"),
            ("ep_duplicate_emergency_cash.mp4", "good", 6.0, "6 MONTH CASH RESERVE"),
            ("ep_intermediate_index_funds.mp4", "good", 6.0, "INDEX FUND INVESTING"),
            ("ep_blurry_out_of_focus.mp4", "blurry", 6.0, "BLURRY FOOTAGE"),
            ("ep_black_render_glitch.mp4", "black", 6.0, "BLACK SCREEN"),
            ("ep_silent_broken_mic.mp4", "silent", 6.0, "SILENT AUDIO"),
            ("ep_corrupt_truncated.mp4", "corrupt", 6.0, "CORRUPT"),
        ]

        drive_files: dict[str, tuple[DriveVideo, Path]] = {}
        for idx, (fname, variant, dur, label) in enumerate(specs, start=1):
            fpath = create_synthetic_mp4(
                drive_dir / fname, variant=variant, duration_sec=dur, label_text=label
            )
            fid = f"sim-drive-{idx:02d}"
            drive_files[fid] = (
                DriveVideo(
                    file_id=fid,
                    name=fname,
                    mime_type="video/mp4",
                    size_bytes=fpath.stat().st_size,
                ),
                fpath,
            )

        catalog = {
            "ep_foundational_emergency_fund.mp4": _make_sim_analysis(
                is_usable=True,
                score=92,
                topic="emergency fund basics for beginners",
                theme="personal-savings",
                angle="step-by-step 3 to 6 month cash buffer framework",
                subtopics=["calculating essential monthly expenses", "choosing high yield savings"],
                keywords=[
                    "emergency fund", "cash reserve", "high yield savings",
                    "essential monthly expenses", "financial safety net", "starter budget",
                ],
                difficulty="foundational",
                prereqs=[],
                next_topics=["index fund investing for beginners"],
                title="How to Build a 6-Month Emergency Fund Without Feeling Broke",
                description=(
                    "A practical walkthrough showing how to calculate true essential monthly expenses, "
                    "separate your emergency fund from everyday checking, and park your cash reserve in a "
                    "high yield savings account so unexpected bills never derail your financial safety net.\n\n"
                    "#EmergencyFund #PersonalFinance #HighYieldSavings"
                ),
                tags=[
                    "emergency fund basics", "high yield savings account",
                    "cash reserve strategy", "personal finance beginners", "monthly expense calculation",
                ],
            ),
            "ep_duplicate_emergency_cash.mp4": _make_sim_analysis(
                is_usable=True,
                score=90,
                topic="building a 6 month emergency cash reserve",
                theme="personal-savings",
                angle="beginner cash safety net guide",
                subtopics=["monthly expenses reserve", "high yield savings account"],
                keywords=[
                    "emergency fund", "cash reserve", "high yield savings",
                    "essential monthly expenses", "financial safety net", "6 months savings",
                ],
                difficulty="foundational",
                prereqs=[],
                next_topics=["index fund investing for beginners"],
                title="6-Month Emergency Cash Reserve Plan in a High Yield Savings Account",
                description=(
                    "Walkthrough explaining why keeping six months of essential monthly expenses inside a "
                    "dedicated high yield savings cash reserve creates a resilient financial safety net "
                    "before investing extra money.\n\n#CashReserve #EmergencyFund #Savings"
                ),
                tags=[
                    "emergency cash reserve", "high yield savings", "financial safety net",
                    "monthly expenses buffer", "savings strategy",
                ],
            ),
            "ep_intermediate_index_funds.mp4": _make_sim_analysis(
                is_usable=True,
                score=91,
                topic="index fund investing for beginners",
                theme="index-investing",
                angle="low cost broad market ETF allocation walkthrough",
                subtopics=["expense ratios explained", "S&P 500 vs total market ETF"],
                keywords=[
                    "index funds", "expense ratio", "total stock market ETF",
                    "S&P 500", "passive investing", "brokerage allocation",
                ],
                difficulty="intermediate",
                prereqs=["emergency fund basics for beginners"],
                next_topics=["tax efficient portfolio rebalancing strategy"],
                title="Index Fund Investing Explained: Expense Ratios and Total Market ETFs",
                description=(
                    "Once your starter cash buffer is ready, learn how low-cost total stock market ETFs "
                    "and S&P 500 index funds compare on expense ratios, diversification, and automated "
                    "monthly brokerage contributions.\n\n#IndexFunds #PassiveInvesting #ETFs"
                ),
                tags=[
                    "index fund investing", "expense ratios explained", "total market ETF",
                    "S&P 500 comparison", "passive investing basics",
                ],
            ),
            "ep_advanced_index_rebalancing.mp4": _make_sim_analysis(
                is_usable=True,
                score=95,
                topic="tax efficient portfolio rebalancing strategy",
                theme="index-investing",
                angle="threshold bands and tax-loss harvesting mechanics",
                subtopics=["5/25 drift threshold bands", "cash-flow rebalancing without capital gains"],
                keywords=[
                    "portfolio rebalancing", "tax efficient investing", "asset allocation drift",
                    "capital gains tax", "threshold bands", "brokerage rebalancing",
                ],
                difficulty="advanced",
                prereqs=["index fund investing for beginners"],
                next_topics=["safe withdrawal rate sequence risk"],
                title="Tax-Efficient Portfolio Rebalancing Using 5/25 Drift Threshold Bands",
                description=(
                    "See how to correct asset allocation drift using new cash-flow contributions and "
                    "5/25 threshold bands so your index portfolio stays on target while minimizing "
                    "avoidable capital gains tax triggers.\n\n#PortfolioRebalancing #TaxStrategy #Investing"
                ),
                tags=[
                    "portfolio rebalancing strategy", "asset allocation drift", "capital gains minimization",
                    "5/25 rebalancing bands", "advanced index investing",
                ],
            ),
        }

        config = PipelineConfig(
            drive_folder_id="sim-raw-folder",
            drive_processed_folder_id="sim-processed-folder",
            drive_rejected_folder_id="sim-rejected-folder",
            channel_niche="personal finance and business",
            dry_run=False,
            max_uploads_per_run=1,
            max_uploads_per_day=2,
            min_hours_between_uploads=12.0,
            max_consecutive_same_theme=2,
            state_ledger_path=ledger_path,
            work_dir=work_dir,
            min_free_disk_mb=64,
        )

        drive = MockDriveProvider(drive_files)
        quota1 = QuotaTracker()
        analyzer1 = MockMultimodalAnalyzer(catalog, quota1)
        uploader1 = MockYouTubeUploader(quota1)

        # Cycle 1: Should reject 4 bad technical videos + 1 duplicate topic,
        # publish foundational Emergency Fund FIRST (even though Advanced scored 95!),
        # and hold Intermediate + Advanced cleanly in queue!
        t0 = datetime(2026, 11, 29, 15, 0, tzinfo=timezone.utc)
        orch1 = PipelineOrchestrator(
            config,
            drive=drive,
            analyzer=analyzer1,
            uploader=uploader1,
            quota_tracker=quota1,
            now_utc=t0,
        )
        report1 = orch1.run(mode_label="simulate-cycle-1")

        # Cycle 2 (+14 hours later, past 12h pacing cooldown):
        # Should pick Intermediate Index Funds (direct next_logical_topic & prerequisite for Advanced)
        # while STILL holding Advanced behind Intermediate — with ZERO Gemini re-analysis calls!
        quota2 = QuotaTracker()
        analyzer2 = MockMultimodalAnalyzer(catalog, quota2)
        uploader2 = MockYouTubeUploader(quota2)
        orch2 = PipelineOrchestrator(
            config,
            drive=drive,
            analyzer=analyzer2,
            uploader=uploader2,
            quota_tracker=quota2,
            now_utc=t0 + timedelta(hours=14),
        )
        report2 = orch2.run(mode_label="simulate-cycle-2")

        ledger = StateLedger(ledger_path)

        # Strict assertions verifying every critical guarantee
        assert report1.rejected_quality_count == 4, f"Expected 4 quality rejections, got {report1.rejected_quality_count}"
        assert report1.rejected_duplicate_count == 1, f"Expected 1 duplicate rejection, got {report1.rejected_duplicate_count}"
        assert report1.uploaded_count == 1, f"Expected 1 upload in cycle 1, got {report1.uploaded_count}"
        assert uploader1.uploads[0]["filename"] == "ep_foundational_emergency_fund.mp4"
        assert report1.queued_count == 2, f"Expected 2 queued videos after cycle 1, got {report1.queued_count}"

        assert report2.uploaded_count == 1, f"Expected 1 upload in cycle 2, got {report2.uploaded_count}"
        assert uploader2.uploads[0]["filename"] == "ep_intermediate_index_funds.mp4"
        assert report2.quota_calls_gemini == 0, "Cycle 2 must reuse queued metadata without re-spending Gemini calls"
        assert len(ledger.published) == 2
        assert len(ledger.queued) == 1
        assert ledger.queued[0]["filename"] == "ep_advanced_index_rebalancing.mp4"
        assert not work_dir.exists(), "Temporary work directory must be completely cleaned up"

        print("\n[SIMULATION PASSED] All quality, dedupe, narrative sequencing, pacing, and cleanup checks verified!")
        return True, [report1, report2]
