"""Sidecar description packs: user-provided title/description next to a video.

A "pack" is a plain text file uploaded to the Drive inbox next to its video,
sharing the same stem:

    My Long Video.mp4            <- video
    My Long Video.txt            <- pack (or .md / .description.txt / .seo.txt)

Pack format (plain text, all sections optional except the body):

    Title: Optional first line — otherwise the video filename is used
    Tags: optional comma-separated tags line
    Everything else becomes the YouTube description.

When a pack exists it wins over Gemini-generated SEO. When it does not, the
normal AI-generated title/description path runs unchanged.
"""

from __future__ import annotations

from pathlib import Path

_SIDECAR_SUFFIXES = (".description", ".desc", ".seo")


def normalize_stem(name: str) -> str:
    """Lowercase stem of a filename with known sidecar suffixes stripped."""
    stem = Path(name or "").stem.strip().lower()
    for suffix in _SIDECAR_SUFFIXES:
        if stem.endswith(suffix):
            stem = stem[: -len(suffix)].strip()
    return stem


def sidecar_stem(pack_filename: str) -> str:
    """Normalised video stem a pack file belongs to ('' when not a pack)."""
    suffix = Path(pack_filename or "").suffix.lower()
    if suffix not in (".txt", ".md", ".text"):
        return ""
    return normalize_stem(pack_filename)


def match_pack(video_filename: str, packs: dict[str, str]) -> str:
    """Return the pack file_id matching a video filename, or '' if none."""
    return packs.get(normalize_stem(video_filename), "")


def parse_description_pack(text: str, fallback_title: str) -> tuple[str, str, list[str]]:
    """Parse pack text into (title, description, tags)."""
    lines = (text or "").splitlines()
    title = (fallback_title or "").replace("_", " ").strip() or "Video"
    tags: list[str] = []
    body_lines: list[str] = []

    for index, raw_line in enumerate(lines):
        line = raw_line.strip()
        lowered = line.lower()
        if index == 0 and lowered.startswith("title:"):
            candidate = line[len("title:") :].strip()
            if candidate:
                title = candidate
            continue
        if lowered.startswith("tags:"):
            parsed = [part.strip() for part in line[len("tags:") :].split(",")]
            tags = [tag for tag in parsed if tag]
            continue
        body_lines.append(raw_line)

    description = "\n".join(body_lines).strip()
    return title, description, tags
