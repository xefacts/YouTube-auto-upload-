"""Google Sheets SEO override: review SEO in a spreadsheet, fall back to Gemini.

The spreadsheet is the *first* source of truth for title/description/tags. When a row
matches the video (by exact filename, or by a case-insensitive stem match) the uploaded
metadata uses the Sheet's wording. When nothing matches, the normal Gemini pipeline
fills the SEO -- so the sheet can stay partially filled without blocking uploads.

Expected layout (``SEO`` tab by default, header row required)::

    filename | title | description | tags | category_id | language

Column order does not matter: the header row is mapped by name, and aliases are accepted
(``file``/``video``/``file_name``, ``seo_title``, ``desc``, ``tag``, ...).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

from yt_pipeline.config import PipelineConfig
from yt_pipeline.models import ChapterMarker, SEOMetadata
from yt_pipeline.retry import build_bounded_auth_request, describe_error, retry_with_backoff

SHEETS_SCOPES: tuple[str, ...] = ("https://www.googleapis.com/auth/spreadsheets.readonly",)
SHEETS_API = "https://sheets.googleapis.com/v4/spreadsheets"

_FILENAME_KEYS = ("filename", "file", "file_name", "video", "video_name", "name")
_TITLE_KEYS = ("title", "seo_title", "youtube_title")
_DESCRIPTION_KEYS = ("description", "desc", "seo_description")
_TAGS_KEYS = ("tags", "tag", "keywords", "seo_tags")
_CATEGORY_KEYS = ("category_id", "category", "categoryid")
_LANGUAGE_KEYS = ("language", "lang", "default_language")


@dataclass
class SheetSEORow:
    """One usable SEO override row from the spreadsheet."""

    filename: str
    title: str = ""
    description: str = ""
    tags: list[str] = field(default_factory=list)
    category_id: str = ""
    language: str = ""

    def merge_into(self, seo: SEOMetadata) -> SEOMetadata:
        """Overlay only the fields the sheet actually provides."""
        return SEOMetadata(
            title=self.title or seo.title,
            description=self.description or seo.description,
            tags=list(self.tags) or list(seo.tags),
            category_id=self.category_id or seo.category_id,
            category_name=seo.category_name,
            chapters=list(seo.chapters),
            language=self.language or seo.language,
        )


def _norm_key(raw: str) -> str:
    return "".join(ch for ch in (raw or "").strip().lower() if ch.isalnum() or ch == "_")


def _pick(row: dict[str, str], keys: Iterable[str]) -> str:
    for key in keys:
        val = row.get(key, "")
        if val:
            return val
    return ""


def _split_tags(raw: str) -> list[str]:
    """Accept ``a, b, c`` or ``a;b;c`` or newline separated tag lists."""
    if not raw:
        return []
    parts: list[str] = []
    for chunk in raw.replace(";", ",").replace("\n", ",").split(","):
        tag = chunk.strip().strip("#").strip()
        if tag and tag not in parts:
            parts.append(tag)
    return parts


def parse_rows(values: list[list[str]]) -> list[SheetSEORow]:
    """Map raw sheet values (header + rows) into :class:`SheetSEORow` objects."""
    if not values:
        return []
    header = [_norm_key(cell) for cell in values[0]]
    rows: list[SheetSEORow] = []
    for raw_row in values[1:]:
        if not any(str(cell).strip() for cell in raw_row):
            continue
        record = {
            header[i]: str(raw_row[i]).strip()
            for i in range(min(len(header), len(raw_row)))
            if header[i]
        }
        filename = _pick(record, _FILENAME_KEYS)
        if not filename:
            continue
        rows.append(
            SheetSEORow(
                filename=filename,
                title=_pick(record, _TITLE_KEYS),
                description=_pick(record, _DESCRIPTION_KEYS),
                tags=_split_tags(_pick(record, _TAGS_KEYS)),
                category_id=_pick(record, _CATEGORY_KEYS),
                language=_pick(record, _LANGUAGE_KEYS),
            )
        )
    return rows


def find_row(rows: list[SheetSEORow], filename: str) -> SheetSEORow | None:
    """Match by exact filename, then by case-insensitive stem (without extension)."""
    target = (filename or "").strip()
    if not target:
        return None
    for row in rows:
        if row.filename == target:
            return row
    target_stem = Path(target).stem.strip().lower()
    for row in rows:
        if Path(row.filename).stem.strip().lower() == target_stem:
            return row
    return None


def load_sheet_rows(config: PipelineConfig, credentials=None) -> tuple[list[SheetSEORow], str]:
    """Fetch + parse the SEO sheet. Returns ``(rows, note)`` and never raises."""
    if not config.seo_sheet_id:
        return [], "No SEO_SHEET_ID configured; Gemini SEO will be used."

    try:
        import requests

        if credentials is None:
            from yt_pipeline.drive_client import load_drive_credentials

            credentials = load_drive_credentials(config)
        credentials.refresh(build_bounded_auth_request(timeout=25))
        token = getattr(credentials, "token", "")
        if not token:
            return [], "Could not obtain an access token for Google Sheets; using Gemini SEO."

        tab = (config.seo_sheet_tab or "SEO").strip()
        rng = (config.seo_sheet_range or "A:Z").strip()
        url = f"{SHEETS_API}/{config.seo_sheet_id}/values/{tab}!{rng}"

        def _call() -> dict[str, Any]:
            resp = requests.get(
                url,
                headers={"Authorization": f"Bearer {token}"},
                params={"majorDimension": "ROWS", "valueRenderOption": "FORMATTED_VALUE"},
                timeout=30,
            )
            if resp.status_code >= 400:
                raise RuntimeError(f"HTTP {resp.status_code}: {resp.text[:300]}")
            return resp.json()

        payload = retry_with_backoff(
            _call, label="sheets seo read", max_attempts=2, base_delay=2.0
        )
        rows = parse_rows(payload.get("values") or [])
        return rows, f"SEO sheet loaded: {len(rows)} row(s) from '{tab}'."
    except Exception as exc:  # noqa: BLE001
        return [], (
            "Could not read the SEO sheet "
            f"({describe_error(exc)}); falling back to Gemini SEO for this run."
        )


def apply_sheet_override(
    seo: SEOMetadata | None,
    rows: list[SheetSEORow],
    filename: str,
) -> tuple[SEOMetadata | None, str]:
    """Apply a matching sheet row on top of Gemini SEO.

    Returns ``(seo, note)``. When no row matches, ``seo`` is returned untouched.
    """
    row = find_row(rows, filename)
    if row is None:
        return seo, ""
    if seo is None:
        if not row.title:
            return None, f"SEO sheet row for '{filename}' has no title; ignoring it."
        merged = SEOMetadata(
            title=row.title,
            description=row.description,
            tags=list(row.tags),
            category_id=row.category_id or "27",
            language=row.language or "en",
            chapters=[],
        )
        return merged, f"SEO taken from Google Sheet row '{row.filename}'."
    return row.merge_into(seo), f"SEO overridden by Google Sheet row '{row.filename}'."
