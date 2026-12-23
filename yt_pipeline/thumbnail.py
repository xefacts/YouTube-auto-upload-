"""First-frame custom thumbnails for long videos.

Long videos (>60s by default) carry their designed thumbnail in frame 0, so
after a successful upload the first frame is cut out with ffmpeg and set as
the custom thumbnail via thumbnails.set. Daily Shorts never get a custom
thumbnail — the rule only applies to long-form uploads.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from yt_pipeline.media_inspector import resolve_ffmpeg_executable

LONG_VIDEO_MIN_SEC = 60.0


def is_long_video(duration_sec: float, threshold_sec: float = LONG_VIDEO_MIN_SEC) -> bool:
    """True when a video counts as long-form (Shorts are <= 60s here)."""
    return float(duration_sec or 0.0) > float(threshold_sec)


def extract_first_frame(video_path: Path, out_path: Path) -> Path:
    """Cut frame 0 of a video into a JPEG for use as a custom thumbnail.

    Raises RuntimeError when ffmpeg is unavailable or produces no image so
    the caller can warn and continue without failing the upload.
    """
    ffmpeg_bin = resolve_ffmpeg_executable()
    if not ffmpeg_bin:
        raise RuntimeError("ffmpeg binary not found (install ffmpeg or imageio-ffmpeg).")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    command = [
        ffmpeg_bin,
        "-y",
        "-loglevel",
        "error",
        "-i",
        str(video_path),
        "-frames:v",
        "1",
        "-q:v",
        "2",
        str(out_path),
    ]
    subprocess.run(command, check=True, capture_output=True, timeout=120)
    if not out_path.is_file() or out_path.stat().st_size == 0:
        raise RuntimeError(f"First-frame extraction produced no image for {video_path.name}")
    return out_path
