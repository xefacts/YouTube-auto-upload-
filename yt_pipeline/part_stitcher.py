"""Part stitching: numbered part files -> one HD long video.

Long videos arrive as numbered parts that share one base name. Both number
styles are recognised, with digits or number words, case-insensitive:

    Famous Brands by Country part 1.mp4
    Famous Brands by Country part Two.mp4
    Famous Brands by Country chapter 3.mp4

The pipeline stitches the parts in order into one video exported at 1920x1080
(H.264 + AAC, high quality). A group is ready when the parts are contiguous
starting at 1 AND the matching description pack '<BaseName>.txt' exists — the
pack is uploaded last and signals that every part has arrived.
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from yt_pipeline.media_inspector import resolve_ffmpeg_executable

EXPORT_WIDTH = 1920
EXPORT_HEIGHT = 1080

WORD_NUMBERS: dict[str, int] = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20,
}

_NUMBER_ALTERNATIVES = r"\d+|" + "|".join(sorted(WORD_NUMBERS, key=len, reverse=True))
PART_RE = re.compile(
    rf"^(?P<base>.+?)\s+(?:part|chapter)\s+(?P<num>{_NUMBER_ALTERNATIVES})\s*$",
    re.IGNORECASE,
)
# Trailing ' part N' / ' chapter N' on a stem, used to match packs and thumbnails.
PART_SUFFIX_RE = re.compile(
    rf"\s+(?:part|chapter)\s+(?:{_NUMBER_ALTERNATIVES})\s*$",
    re.IGNORECASE,
)


def _part_number(token: str) -> int | None:
    token = token.strip().lower()
    if token.isdigit():
        number = int(token)
        return number if number >= 1 else None
    return WORD_NUMBERS.get(token)


def split_part_name(filename: str) -> tuple[str, int] | None:
    """'My Video part 2.mp4' / 'My Video chapter Two.mp4' -> ('My Video', 2)."""
    stem = Path(filename or "").stem
    match = PART_RE.match(stem)
    if not match:
        return None
    base = match.group("base").strip()
    number = _part_number(match.group("num"))
    if not base or number is None:
        return None
    return base, number


def strip_part_suffix(stem: str) -> str:
    """'My Video part 2' -> 'My Video' (used to match packs/thumbnails)."""
    return PART_SUFFIX_RE.sub("", (stem or "").strip()).strip()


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
    """Concatenate parts in order and export one 1920x1080 H.264/AAC MP4.

    Every part is scaled and padded to 1920x1080 (keeping its aspect ratio),
    so parts of different sizes still join cleanly. Re-encoding at CRF 18
    keeps the export at high quality.
    """
    if len(part_paths) < 2:
        raise ValueError("stitch_parts needs at least two part files.")
    ffmpeg_bin = resolve_ffmpeg_executable()
    if not ffmpeg_bin:
        raise RuntimeError("ffmpeg binary not found (install ffmpeg or imageio-ffmpeg).")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    count = len(part_paths)
    inputs: list[str] = []
    filters: list[str] = []
    for idx, part in enumerate(part_paths):
        inputs += ["-i", str(part)]
        filters.append(
            f"[{idx}:v]scale={EXPORT_WIDTH}:{EXPORT_HEIGHT}:force_original_aspect_ratio=decrease,"
            f"pad={EXPORT_WIDTH}:{EXPORT_HEIGHT}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30,format=yuv420p[v{idx}]"
        )
        filters.append(f"[{idx}:a]aresample=48000,aformat=channel_layouts=stereo[a{idx}]")
    concat_inputs = "".join(f"[v{idx}][a{idx}]" for idx in range(count))
    filters.append(f"{concat_inputs}concat=n={count}:v=1:a=1[outv][outa]")

    cmd = [
        ffmpeg_bin, "-y", "-loglevel", "error",
        *inputs,
        "-filter_complex", ";".join(filters),
        "-map", "[outv]", "-map", "[outa]",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart",
        str(out_path),
    ]
    subprocess.run(cmd, check=True, capture_output=True, timeout=3600)

    if not out_path.is_file() or out_path.stat().st_size == 0:
        raise RuntimeError(f"Part stitching produced no video for {out_path.name}")
    return out_path
