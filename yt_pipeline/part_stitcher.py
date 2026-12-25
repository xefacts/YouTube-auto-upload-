"""Part stitching: '<BaseName> part N.mp4' files -> one long video.

Long videos are delivered as numbered parts sharing one base name:

    Famous Brands by Country part 1.mp4
    Famous Brands by Country part 2.mp4
    Famous Brands by Country part 3.mp4

The pipeline stitches them in order (ffmpeg concat) into a single video. A
group is ready to stitch when the parts are contiguous starting at 1 AND the
matching description pack '<BaseName>.txt' exists — the pack is uploaded last
by the generation agent and signals that every part has arrived.
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from yt_pipeline.media_inspector import resolve_ffmpeg_executable

PART_NAME_RE = re.compile(r"^(?P<base>.+?)\s+part\s+(?P<num>\d+)\s*$", re.IGNORECASE)
_PART_SUFFIX_RE = re.compile(r"\s+part\s+\d+\s*$", re.IGNORECASE)


def split_part_name(filename: str) -> tuple[str, int] | None:
    """'My Video part 2.mp4' -> ('My Video', 2). None when not a part file."""
    stem = Path(filename or "").stem
    match = PART_NAME_RE.match(stem)
    if not match:
        return None
    base = match.group("base").strip()
    if not base:
        return None
    return base, int(match.group("num"))


def strip_part_suffix(stem: str) -> str:
    """'My Video part 2' -> 'My Video' (used to match packs/thumbnails)."""
    return _PART_SUFFIX_RE.sub("", (stem or "").strip()).strip()


@dataclass
class PartGroup:
    """All parts belonging to one base video name."""

    base_name: str
    parts: list[tuple[int, object]] = field(default_factory=list)  # (num, DriveVideo)

    def sorted_parts(self) -> list[tuple[int, object]]:
        return sorted(self.parts, key=lambda pair: pair[0])

    @property
    def part_numbers(self) -> list[int]:
        return [num for num, _ in self.sorted_parts()]

    @property
    def contiguous(self) -> bool:
        """True when the parts are numbered 1..N with no gaps."""
        numbers = self.part_numbers
        return bool(numbers) and numbers == list(range(1, len(numbers) + 1))


def group_video_parts(videos: list) -> tuple[list[PartGroup], list]:
    """Split Drive videos into part groups and standalone videos."""
    groups: dict[str, PartGroup] = {}
    standalone: list = []
    for video in videos:
        parsed = split_part_name(video.name)
        if parsed is None:
            standalone.append(video)
            continue
        base, num = parsed
        key = base.lower()
        group = groups.get(key)
        if group is None:
            group = PartGroup(base_name=base)
            groups[key] = group
        group.parts.append((num, video))
    return list(groups.values()), standalone


def stitch_parts(part_paths: list[Path], out_path: Path) -> Path:
    """Concatenate part videos in order into one MP4.

    Tries a lossless stream copy first (fast — all parts share one codec per
    the delivery spec) and falls back to a full re-encode when the codecs
    differ.
    """
    if len(part_paths) < 2:
        raise ValueError("stitch_parts needs at least two part files.")
    ffmpeg_bin = resolve_ffmpeg_executable()
    if not ffmpeg_bin:
        raise RuntimeError("ffmpeg binary not found (install ffmpeg or imageio-ffmpeg).")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    list_file = out_path.parent / f"{out_path.stem}.concat.txt"
    list_file.write_text(
        "".join(f"file '{p.as_posix()}'\n" for p in part_paths),
        encoding="utf-8",
    )
    try:
        base_cmd = [ffmpeg_bin, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(list_file)]
        try:
            subprocess.run(base_cmd + ["-c", "copy", str(out_path)], check=True, capture_output=True, timeout=1800)
        except subprocess.CalledProcessError:
            # Codec mismatch between parts — re-encode everything to a common format.
            subprocess.run(
                base_cmd + ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", "-b:a", "192k", str(out_path)],
                check=True,
                capture_output=True,
                timeout=3600,
            )
    finally:
        list_file.unlink(missing_ok=True)

    if not out_path.is_file() or out_path.stat().st_size == 0:
        raise RuntimeError(f"Part stitching produced no video for {out_path.name}")
    return out_path
