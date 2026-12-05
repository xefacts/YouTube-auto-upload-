"""Real binary MP4 tests for the zero-API-cost technical A/V quality gate."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from yt_pipeline.config import PipelineConfig
from yt_pipeline.media_inspector import inspect_video_quality
from yt_pipeline.simulation import create_synthetic_mp4


@pytest.fixture()
def base_config(tmp_path: Path) -> PipelineConfig:
    return PipelineConfig(
        min_duration_sec=5.0,
        min_short_edge_px=360,
        max_black_frame_ratio=0.60,
        min_blur_variance=25.0,
        require_audio=True,
        min_audio_mean_db=-55.0,
        work_dir=tmp_path / "work",
    )


def test_good_hd_video_with_audio_passes_and_extracts_artifacts(tmp_path: Path, base_config: PipelineConfig):
    vid = create_synthetic_mp4(tmp_path / "good.mp4", variant="good", duration_sec=6.0, width=640, height=360)
    artifacts = tmp_path / "artifacts"

    report = inspect_video_quality(vid, artifacts, base_config, extract_artifacts_on_pass=True)

    assert report.passed is True, report.failure_reasons
    assert report.width == 640 and report.height == 360
    assert report.duration_sec >= 5.5
    assert report.black_frame_ratio == 0.0
    assert report.median_blur_variance > 100.0
    assert report.has_audio is True
    assert report.audio_mean_db is not None and report.audio_mean_db > -40.0
    assert report.file_sha256 and len(report.file_sha256) == 64
    assert report.storyboard_path is not None and report.storyboard_path.exists()
    assert len(report.keyframe_paths) >= 1
    assert report.audio_sample_path is not None and report.audio_sample_path.exists()


def test_severely_blurred_video_is_rejected(tmp_path: Path, base_config: PipelineConfig):
    vid = create_synthetic_mp4(tmp_path / "blurry.mp4", variant="blurry", duration_sec=6.0)
    report = inspect_video_quality(vid, tmp_path / "art", base_config, extract_artifacts_on_pass=False)

    assert report.passed is False
    assert "SEVERE_BLUR" in report.failure_codes
    assert report.median_blur_variance < base_config.min_blur_variance


def test_black_frame_video_is_rejected(tmp_path: Path, base_config: PipelineConfig):
    vid = create_synthetic_mp4(tmp_path / "black.mp4", variant="black", duration_sec=6.0)
    report = inspect_video_quality(vid, tmp_path / "art", base_config, extract_artifacts_on_pass=False)

    assert report.passed is False
    assert "EXCESSIVE_BLACK_FRAMES" in report.failure_codes
    assert report.black_frame_ratio >= 0.9


def test_silent_audio_video_is_rejected(tmp_path: Path, base_config: PipelineConfig):
    vid = create_synthetic_mp4(tmp_path / "silent.mp4", variant="silent", duration_sec=6.0)
    report = inspect_video_quality(vid, tmp_path / "art", base_config, extract_artifacts_on_pass=False)

    assert report.passed is False
    assert "SILENT_OR_UNUSABLE_AUDIO" in report.failure_codes
    assert report.audio_mean_db is not None and report.audio_mean_db <= -55.0


def test_missing_audio_track_rejected_when_required_and_allowed_when_optional(
    tmp_path: Path, base_config: PipelineConfig
):
    vid = create_synthetic_mp4(tmp_path / "no_audio.mp4", variant="no_audio", duration_sec=6.0)

    strict_report = inspect_video_quality(vid, tmp_path / "art1", base_config, extract_artifacts_on_pass=False)
    assert strict_report.passed is False
    assert "NO_AUDIO_TRACK" in strict_report.failure_codes

    relaxed = replace(base_config, require_audio=False)
    relaxed_report = inspect_video_quality(vid, tmp_path / "art2", relaxed, extract_artifacts_on_pass=False)
    assert relaxed_report.passed is True


def test_corrupt_and_truncated_files_are_rejected(tmp_path: Path, base_config: PipelineConfig):
    corrupt = create_synthetic_mp4(tmp_path / "corrupt.mp4", variant="corrupt")
    report = inspect_video_quality(corrupt, tmp_path / "art", base_config, extract_artifacts_on_pass=False)
    assert report.passed is False
    assert "CORRUPT_FILE" in report.failure_codes

    tiny = tmp_path / "tiny.mp4"
    tiny.write_bytes(b"00")
    tiny_report = inspect_video_quality(tiny, tmp_path / "art2", base_config, extract_artifacts_on_pass=False)
    assert tiny_report.passed is False
    assert "CORRUPT_FILE" in tiny_report.failure_codes


def test_too_short_and_low_resolution_videos_are_rejected(tmp_path: Path, base_config: PipelineConfig):
    short_vid = create_synthetic_mp4(tmp_path / "short.mp4", variant="good", duration_sec=2.0)
    short_report = inspect_video_quality(short_vid, tmp_path / "art1", base_config, extract_artifacts_on_pass=False)
    assert short_report.passed is False
    assert "TOO_SHORT" in short_report.failure_codes

    low_res = create_synthetic_mp4(
        tmp_path / "lowres.mp4", variant="good", duration_sec=6.0, width=240, height=180
    )
    res_report = inspect_video_quality(low_res, tmp_path / "art2", base_config, extract_artifacts_on_pass=False)
    assert res_report.passed is False
    assert "LOW_RESOLUTION" in res_report.failure_codes


def test_frozen_long_video_is_rejected(tmp_path: Path, base_config: PipelineConfig):
    frozen = create_synthetic_mp4(tmp_path / "frozen.mp4", variant="frozen", duration_sec=16.0, fps=6)
    report = inspect_video_quality(frozen, tmp_path / "art", base_config, extract_artifacts_on_pass=False)

    assert report.passed is False
    assert "FROZEN_VIDEO" in report.failure_codes
    assert report.mean_frame_diff < 0.25
