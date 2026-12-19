"""Public YouTube stats scraper for published videos (no OAuth or API key).

Used by ``python main.py --views-report`` to summarise how every uploaded
video is performing after each pipeline run. It reads only public watch
pages: views come from the ``interactionCount`` metadata tag, likes from the
like button's accessibility label. A page that does not expose a value
degrades to a zero with ``status`` explaining why — the report never fails
the pipeline.
"""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

_WATCH_URL = "https://www.youtube.com/watch?v={video_id}&hl=en&gl=US"
_MOBILE_URL = "https://m.youtube.com/watch?v={video_id}&hl=en&gl=US"
_EMBED_URL = "https://www.youtube-nocookie.com/embed/{video_id}?hl=en"
_REQUEST_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "identity",
    "Cookie": "CONSENT=PENDING+987; SOCS=CAI",
    "Referer": "https://www.youtube.com/",
}
_VIEWS_META_RE = re.compile(r'<meta itemprop="interactionCount" content="(\d+)">')
_VIEWS_JSON_RE = re.compile(r'"viewCount":"(\d+)"')
_LIKES_LABEL_RE = re.compile(
    r'"(?:label|accessibilityText)":"[Ll]ike this video along with '
    r'([\d,]+) other (?:people|person)'
)
_TITLE_RE = re.compile(r"<title>(.*?)</title>", re.DOTALL)
_TIMEOUT_SECONDS = 15
_FETCH_PAUSE_SECONDS = 0.5
_FETCH_ATTEMPTS = 4
_RETRYABLE_STATUS = {429, 500, 502, 503, 504}


@dataclass(frozen=True)
class VideoStats:
    """Public statistics for one video id."""

    video_id: str
    title: str
    status: str  # "public" | "private" | "unavailable" | "error"
    views: int
    likes: int
    error: str = ""


def parse_stats_page(html: str, video_id: str, fallback_title: str = "") -> VideoStats:
    """Extract views/likes/status from a public YouTube watch page."""
    title = fallback_title
    match = _TITLE_RE.search(html)
    if match:
        page_title = re.sub(r"\s+", " ", match.group(1)).strip()
        # The page title carries a " - YouTube" suffix; drop it.
        page_title = re.sub(r"\s*-\s*YouTube\s*$", "", page_title)
        if page_title:
            title = page_title

    if "Video unavailable" in title or "This video isn't available" in html[:4000]:
        return VideoStats(video_id, title, "unavailable", 0, 0)
    if "Private video" in title:
        return VideoStats(video_id, title or fallback_title, "private", 0, 0)

    views = 0
    views_match = _VIEWS_META_RE.search(html)
    if not views_match:
        views_match = _VIEWS_JSON_RE.search(html)
    if views_match:
        views = int(views_match.group(1).replace(",", ""))

    likes = 0
    likes_match = _LIKES_LABEL_RE.search(html)
    if likes_match:
        likes = int(likes_match.group(1).replace(",", ""))

    return VideoStats(video_id, title or fallback_title, "public", views, likes)


def _fetch_html(url: str) -> str:
    """Fetch one URL with retries/backoff. Raises on persistent failure."""
    last_error: Exception | None = None
    for attempt in range(1, _FETCH_ATTEMPTS + 1):
        try:
            request = urllib.request.Request(url, headers=_REQUEST_HEADERS)
            with urllib.request.urlopen(request, timeout=_TIMEOUT_SECONDS) as response:
                return response.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as exc:
            last_error = exc
            if exc.code not in _RETRYABLE_STATUS or attempt == _FETCH_ATTEMPTS:
                raise
        except (urllib.error.URLError, OSError, ValueError) as exc:
            last_error = exc
            if attempt == _FETCH_ATTEMPTS:
                raise
        time.sleep(2.0 * attempt)
    raise OSError(str(last_error or "fetch failed"))


def fetch_video_stats(video_id: str, fallback_title: str = "") -> VideoStats:
    """Fetch a public watch page (embed fallback) and parse it. Never raises."""
    urls = [
        _WATCH_URL.format(video_id=video_id),
        _MOBILE_URL.format(video_id=video_id),
        _EMBED_URL.format(video_id=video_id),
    ]
    errors: list[str] = []
    for url in urls:
        try:
            html = _fetch_html(url)
        except (urllib.error.URLError, OSError, ValueError) as exc:
            errors.append(str(exc))
            continue
        stats = parse_stats_page(html, video_id, fallback_title=fallback_title)
        if stats.status != "public":
            return stats  # private / unavailable pages are authoritative
        has_counts = bool(_VIEWS_META_RE.search(html) or _VIEWS_JSON_RE.search(html))
        if has_counts:
            return stats  # genuine 0-view videos still carry a viewCount marker
        errors.append(f"{url.split('/')[2]}: no counts in page")
    return VideoStats(
        video_id, fallback_title, "error", 0, 0, error="; ".join(errors)[:300]
    )


def collect_video_stats(entries: list[tuple[str, str]]) -> list[VideoStats]:
    """Fetch stats for ``(video_id, fallback_title)`` pairs, politely paced."""
    rows: list[VideoStats] = []
    for video_id, fallback_title in entries:
        rows.append(fetch_video_stats(video_id, fallback_title))
        time.sleep(_FETCH_PAUSE_SECONDS)
    return rows


def format_stats_report(rows: list[VideoStats]) -> str:
    """Human-readable report table with a totals footer."""
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [f"VIDEO STATS ({stamp})"]
    if not rows:
        lines.append("  (no published videos in the ledger yet)")
        return "\n".join(lines)

    id_width = max(len(row.video_id) for row in rows)
    views_total = 0
    likes_total = 0
    for row in rows:
        views_total += row.views
        likes_total += row.likes
        note = f" — {row.error}" if row.error else ""
        lines.append(
            f"  {row.video_id:<{id_width}}  {row.views:>6} views  "
            f"{row.likes:>4} likes  {row.status:<11} {row.title}{note}"
        )
    lines.append(
        f"  TOTAL: {views_total} views, {likes_total} likes across {len(rows)} video(s)"
    )
    return "\n".join(lines)


def stats_as_dicts(rows: list[VideoStats]) -> list[dict]:
    """Serialise rows for JSON output."""
    return [asdict(row) for row in rows]


def load_ledger_video_ids(state_dir: Path) -> list[tuple[str, str]]:
    """Collect ``(video_id, title)`` from every published-history ledger."""
    entries: list[tuple[str, str]] = []
    seen: set[str] = set()
    for ledger_path in sorted(state_dir.glob("published_history*.json")):
        try:
            data = json.loads(ledger_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for item in data.get("published", []):
            if item.get("deleted"):
                continue
            video_id = str(item.get("youtube_video_id") or "").strip()
            if not video_id or video_id in seen:
                continue
            seen.add(video_id)
            title = str(item.get("seo_title") or item.get("filename") or "")
            entries.append((video_id, title))
    return entries


def write_stats_snapshot(rows: list[VideoStats], target: Path) -> None:
    """Write state/views_report.json so later reports can diff progress."""
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "rows": stats_as_dicts(rows),
    }
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, indent=2), encoding="utf-8")
