"""Local zero-API-cost technical A/V quality gate & multimodal artifact extractor.

Inspects downloaded videos BEFORE spending any Gemini API quota:
  - Corrupt / unreadable / truncated file detection
  - File size, duration, and resolution checks
  - Multi-point frame sampling across the full timeline
  - Black/blank frame ratio detection
  - Resolution-normalized Laplacian blur detection
  - Frozen / stuck video stream detection
  - Audio presence, silence, and extreme clipping distortion checks via ffmpeg
  - Timestamp-labeled storyboard contact sheet + downsampled mono audio extraction
"""

from __future__ import annotations

import hashlib
import math
import re
import shutil
import subprocess
from pathlib import Path

import cv2
import numpy as np

from yt_pipeline.config import PipelineConfig
from yt_pipeline.models import TechnicalQualityReport

_VOL_MEAN_RE = re.compile(r"mean_volume:\s*(-?\d+(?:\.\d+)?)\s*dB")
_VOL_MAX_RE = re.compile(r"max_volume:\s*(-?\d+(?:\.\d+)?)\s*dB")
_AUDIO_STREAM_RE = re.compile(r"Stream\s+#\d+:\d+.*Audio:", re.IGNORECASE)
_DURATION_RE = re.compile(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)")


def resolve_ffmpeg_executable() -> str | None:
    """Locate system ffmpeg or fall back to imageio-ffmpeg bundled binary."""
    system_bin = shutil.which("ffmpeg")
    if system_bin:
        return system_bin
    try:
        import imageio_ffmpeg  # type: ignore[import-not-found]

        bundled = imageio_ffmpeg.get_ffmpeg_exe()
        if bundled and Path(bundled).exists():
            return bundled
    except Exception:  # noqa: BLE001
        return None
    return None


def compute_file_sha256(path: Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def format_timestamp(seconds: float) -> str:
    total = max(0, int(round(seconds)))
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    if hours > 0:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def _probe_audio_and_duration_ffmpeg(
    video_path: Path,
    ffmpeg_bin: str | None,
) -> tuple[bool, float | None, float | None, float | None, str]:
    """Return (has_audio, mean_db, max_db, ffmpeg_duration_sec, warning)."""
    if not ffmpeg_bin:
        return False, None, None, None, "ffmpeg binary unavailable; audio inspection skipped"

    cmd = [
        ffmpeg_bin,
        "-hide_banner",
        "-nostats",
        "-i",
        str(video_path),
        "-vn",
        "-af",
        "volumedetect",
        "-f",
        "null",
        "-",
    ]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=120,
            check=False,
        )
    except (subprocess.TimeoutExpired, OSError) as exc:
        return False, None, None, None, f"ffmpeg audio probe failed: {exc}"

    stderr = proc.stderr or ""
    duration_sec: float | None = None
    dur_match = _DURATION_RE.search(stderr)
    if dur_match:
        h, m, s = dur_match.groups()
        duration_sec = int(h) * 3600 + int(m) * 60 + float(s)

    has_audio = bool(_AUDIO_STREAM_RE.search(stderr))
    if not has_audio:
        return False, None, None, duration_sec, ""

    mean_match = _VOL_MEAN_RE.search(stderr)
    max_match = _VOL_MAX_RE.search(stderr)
    mean_db = float(mean_match.group(1)) if mean_match else None
    max_db = float(max_match.group(1)) if max_match else None
    return True, mean_db, max_db, duration_sec, ""


def _build_storyboard(
    frames_with_ts: list[tuple[float, np.ndarray]],
    dest_path: Path,
    *,
    tile_width: int = 480,
) -> Path | None:
    """Create a timestamp-labeled contact sheet so Gemini can produce verified YouTube chapters."""
    if not frames_with_ts:
        return None
    selected = frames_with_ts[:6]
    cols = 3 if len(selected) >= 3 else len(selected)
    rows = math.ceil(len(selected) / cols)

    # Normalize aspect ratio to first frame
    h0, w0 = selected[0][1].shape[:2]
    tile_height = max(180, int(round(tile_width * (h0 / max(1, w0)))))

    tiles: list[np.ndarray] = []
    for ts_sec, frame in selected:
        resized = cv2.resize(frame, (tile_width, tile_height), interpolation=cv2.INTER_AREA)
        label = format_timestamp(ts_sec)
        # Draw high-contrast timestamp pill in top-left corner
        cv2.rectangle(resized, (8, 8), (118, 40), (15, 15, 15), thickness=-1)
        cv2.putText(
            resized,
            label,
            (16, 32),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.75,
            (255, 255, 255),
            2,
            cv2.LINE_AA,
        )
        tiles.append(resized)

    while len(tiles) < rows * cols:
        tiles.append(np.zeros((tile_height, tile_width, 3), dtype=np.uint8))

    grid_rows = [
        np.hstack(tiles[r * cols : (r + 1) * cols])
        for r in range(rows)
    ]
    sheet = np.vstack(grid_rows)
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    ok = cv2.imwrite(str(dest_path), sheet, [int(cv2.IMWRITE_JPEG_QUALITY), 84])
    return dest_path if ok and dest_path.exists() else None


def _extract_audio_sample(
    video_path: Path,
    dest_path: Path,
    ffmpeg_bin: str | None,
    *,
    max_seconds: int = 180,
) -> Path | None:
    """Extract compact mono 16kHz MP3 (or WAV fallback) for Gemini multimodal inspection."""
    if not ffmpeg_bin:
        return None
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg_bin,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(video_path),
        "-t",
        str(max_seconds),
        "-vn",
        "-ac",
        "1",
        "-ar",
        "16000",
        "-b:a",
        "32k",
        str(dest_path),
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, timeout=180, check=False)
        if proc.returncode == 0 and dest_path.exists() and dest_path.stat().st_size > 0:
            return dest_path
    except (subprocess.TimeoutExpired, OSError):
        pass

    # Fallback to WAV if libmp3lame is unavailable in a minimal ffmpeg build
    wav_path = dest_path.with_suffix(".wav")
    cmd_wav = [
        ffmpeg_bin,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(video_path),
        "-t",
        str(min(max_seconds, 60)),
        "-vn",
        "-ac",
        "1",
        "-ar",
        "16000",
        str(wav_path),
    ]
    try:
        proc = subprocess.run(cmd_wav, capture_output=True, timeout=180, check=False)
        if proc.returncode == 0 and wav_path.exists() and wav_path.stat().st_size > 0:
            return wav_path
    except (subprocess.TimeoutExpired, OSError):
        pass
    return None


def inspect_video_quality(
    video_path: Path,
    artifact_dir: Path,
    config: PipelineConfig,
    *,
    extract_artifacts_on_pass: bool = True,
) -> TechnicalQualityReport:
    """Run full local A/V technical quality inspection on a downloaded video file."""
    report = TechnicalQualityReport(passed=False)

    if not video_path.exists() or not video_path.is_file():
        report.failure_codes.append("CORRUPT_FILE")
        report.failure_reasons.append(f"Video file does not exist: {video_path.name}")
        return report

    size_bytes = video_path.stat().st_size
    report.file_size_bytes = size_bytes
    if size_bytes < 1024:
        report.failure_codes.append("CORRUPT_FILE")
        report.failure_reasons.append(
            f"Video file is empty or truncated ({size_bytes} bytes)."
        )
        return report

    max_bytes = config.max_video_file_mb * 1024 * 1024
    if size_bytes > max_bytes:
        report.failure_codes.append("FILE_TOO_LARGE")
        report.failure_reasons.append(
            f"Video size {size_bytes / (1024 * 1024):.1f} MB exceeds limit {config.max_video_file_mb} MB."
        )
        return report

    report.file_sha256 = compute_file_sha256(video_path)

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        cap.release()
        report.failure_codes.append("CORRUPT_FILE")
        report.failure_reasons.append("OpenCV could not open video container (corrupt or unsupported codec).")
        return report

    try:
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
        fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
        frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)

        ffmpeg_bin = resolve_ffmpeg_executable()
        has_audio, mean_db, max_db, ffmpeg_dur, audio_warn = _probe_audio_and_duration_ffmpeg(
            video_path, ffmpeg_bin
        )
        if audio_warn:
            report.warnings.append(audio_warn)

        duration_sec = 0.0
        if fps > 0.0 and frame_count > 0:
            duration_sec = frame_count / fps
        elif ffmpeg_dur and ffmpeg_dur > 0:
            duration_sec = ffmpeg_dur

        report.width = width
        report.height = height
        report.fps = round(fps, 3)
        report.duration_sec = round(duration_sec, 2)
        report.has_audio = has_audio
        report.audio_mean_db = mean_db
        report.audio_max_db = max_db

        if width <= 0 or height <= 0:
            report.failure_codes.append("CORRUPT_FILE")
            report.failure_reasons.append("Video stream has invalid dimensions (0x0).")
            return report

        # Sample frames across [5%, 92%] of timeline
        n_samples = config.sample_frame_count
        if frame_count > 1:
            indices = sorted(
                set(
                    int(round(frac * (frame_count - 1)))
                    for frac in np.linspace(0.05, 0.92, n_samples)
                )
            )
        else:
            indices = [0]

        sampled: list[tuple[float, np.ndarray]] = []
        for idx in indices:
            cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
            ok, frame = cap.read()
            if ok and frame is not None and frame.size > 0:
                ts_sec = (idx / fps) if fps > 0 else 0.0
                sampled.append((ts_sec, frame))

        # Sequential fallback if container seek failed
        if not sampled:
            cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            for idx in range(min(30, max(1, n_samples * 3))):
                ok, frame = cap.read()
                if not ok or frame is None:
                    break
                if idx % 3 == 0:
                    ts_sec = (idx / fps) if fps > 0 else float(idx)
                    sampled.append((ts_sec, frame))

        if not sampled:
            report.failure_codes.append("CORRUPT_FILE")
            report.failure_reasons.append("Unable to decode any video frames from stream.")
            return report
    finally:
        cap.release()

    report.sampled_frames = len(sampled)

    # Check duration & resolution gates
    if report.duration_sec < config.min_duration_sec:
        report.failure_codes.append("TOO_SHORT")
        report.failure_reasons.append(
            f"Duration {report.duration_sec:.1f}s is shorter than minimum {config.min_duration_sec:.1f}s."
        )
    elif report.duration_sec > config.max_duration_sec:
        report.failure_codes.append("TOO_LONG")
        report.failure_reasons.append(
            f"Duration {report.duration_sec:.1f}s exceeds maximum {config.max_duration_sec:.1f}s."
        )

    short_edge = min(report.width, report.height)
    if short_edge < config.min_short_edge_px:
        report.failure_codes.append("LOW_RESOLUTION")
        report.failure_reasons.append(
            f"Resolution {report.width}x{report.height} is below minimum {config.min_short_edge_px}p."
        )

    # Compute visual metrics: black/blank ratio, Laplacian sharpness, frame-to-frame motion
    black_or_blank = 0
    blur_scores: list[float] = []
    small_grays: list[np.ndarray] = []

    for _, frame in sampled:
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        mean_luma = float(np.mean(gray))
        std_luma = float(np.std(gray))

        is_black = mean_luma < 14.0 or (mean_luma < 25.0 and std_luma < 4.5)
        is_flat_blank = std_luma < 2.0
        if is_black or is_flat_blank:
            black_or_blank += 1
        else:
            # Resolution-normalized Laplacian variance (normalize width to 640px)
            gh, gw = gray.shape[:2]
            if gw != 640:
                scale = 640.0 / float(max(1, gw))
                norm_gray = cv2.resize(
                    gray,
                    (640, max(64, int(round(gh * scale)))),
                    interpolation=cv2.INTER_AREA,
                )
            else:
                norm_gray = gray
            lap_var = float(cv2.Laplacian(norm_gray, cv2.CV_64F).var())
            blur_scores.append(lap_var)

        small_grays.append(cv2.resize(gray, (160, 90), interpolation=cv2.INTER_AREA))

    report.black_frame_ratio = round(black_or_blank / max(1, len(sampled)), 3)
    report.median_blur_variance = round(float(np.median(blur_scores)), 2) if blur_scores else 0.0

    diffs = [
        float(np.mean(cv2.absdiff(small_grays[i], small_grays[i - 1])))
        for i in range(1, len(small_grays))
    ]
    report.mean_frame_diff = round(float(np.mean(diffs)), 3) if diffs else 0.0

    if report.black_frame_ratio >= config.max_black_frame_ratio:
        report.failure_codes.append("EXCESSIVE_BLACK_FRAMES")
        report.failure_reasons.append(
            f"{report.black_frame_ratio * 100:.0f}% of sampled frames are black/blank "
            f"(limit: {config.max_black_frame_ratio * 100:.0f}%)."
        )
    elif blur_scores and report.median_blur_variance < config.min_blur_variance:
        report.failure_codes.append("SEVERE_BLUR")
        report.failure_reasons.append(
            f"Video appears severely blurred/out-of-focus "
            f"(Laplacian variance {report.median_blur_variance:.1f} < {config.min_blur_variance:.1f})."
        )

    if (
        config.reject_frozen_video
        and len(small_grays) >= 4
        and report.duration_sec >= 15.0
        and report.mean_frame_diff < 0.25
        and "EXCESSIVE_BLACK_FRAMES" not in report.failure_codes
    ):
        report.failure_codes.append("FROZEN_VIDEO")
        report.failure_reasons.append(
            f"Video stream appears completely frozen/static across {report.duration_sec:.0f}s "
            f"(mean frame diff {report.mean_frame_diff:.3f})."
        )

    # Audio gates
    if config.require_audio:
        if not report.has_audio:
            if not audio_warn:
                report.failure_codes.append("NO_AUDIO_TRACK")
                report.failure_reasons.append("No usable audio track found in video.")
        elif report.audio_mean_db is not None:
            if report.audio_mean_db <= config.min_audio_mean_db:
                report.failure_codes.append("SILENT_OR_UNUSABLE_AUDIO")
                report.failure_reasons.append(
                    f"Audio track is silent or nearly inaudible "
                    f"(mean {report.audio_mean_db:.1f} dB <= {config.min_audio_mean_db:.1f} dB)."
                )
            elif (
                report.audio_mean_db > -2.5
                and report.audio_max_db is not None
                and report.audio_max_db >= -0.1
            ):
                report.failure_codes.append("DISTORTED_AUDIO")
                report.failure_reasons.append(
                    f"Audio track is severely clipped/brickwalled noise "
                    f"(mean {report.audio_mean_db:.1f} dB, peak {report.audio_max_db:.1f} dB)."
                )

    report.passed = len(report.failure_codes) == 0

    if report.passed and extract_artifacts_on_pass:
        artifact_dir.mkdir(parents=True, exist_ok=True)
        report.storyboard_path = _build_storyboard(sampled, artifact_dir / "storyboard.jpg")

        # Save opening frame + midpoint frame at higher clarity for OCR/visual grounding
        key_indices = [0, len(sampled) // 2] if len(sampled) > 1 else [0]
        seen_idx: set[int] = set()
        for k_idx in key_indices:
            if k_idx in seen_idx:
                continue
            seen_idx.add(k_idx)
            _, kframe = sampled[k_idx]
            kh, kw = kframe.shape[:2]
            if kw > 960:
                scale = 960.0 / float(kw)
                kframe = cv2.resize(
                    kframe, (960, max(120, int(round(kh * scale)))), interpolation=cv2.INTER_AREA
                )
            out_img = artifact_dir / f"keyframe_{k_idx}.jpg"
            if cv2.imwrite(str(out_img), kframe, [int(cv2.IMWRITE_JPEG_QUALITY), 85]):
                report.keyframe_paths.append(out_img)

        if report.has_audio:
            ffmpeg_bin = resolve_ffmpeg_executable()
            report.audio_sample_path = _extract_audio_sample(
                video_path,
                artifact_dir / "audio_sample.mp3",
                ffmpeg_bin,
                max_seconds=config.max_audio_extract_sec,
            )

    return report
