"""Tests for the public views/likes scraper used by --views-report."""

from __future__ import annotations

import json

from yt_pipeline.views_report import (
    VideoStats,
    collect_video_stats,
    fetch_video_stats,
    format_stats_report,
    load_ledger_video_ids,
    parse_stats_page,
    write_stats_snapshot,
)

_PUBLIC_PAGE = """
<html><head><title>Where Famous Car Brands Come From - YouTube</title>
<meta itemprop="interactionCount" content="32">
</head><body>
"viewCount":"999","label":"like this video along with 1 other people"
</body></html>
"""

_PRIVATE_PAGE = "<html><head><title>Private video - YouTube</title></head></html>"

_UNAVAILABLE_PAGE = "<html><head><title>Video unavailable - YouTube</title></head></html>"

_FALLBACK_PAGE = """
<html><head><title>Fallback Title - YouTube</title></head>
<body>"viewCount":"41","label":"Like this video along with 2,345 other people"</body>
"""


def test_parse_public_page_reads_views_likes_and_title() -> None:
    stats = parse_stats_page(_PUBLIC_PAGE, "abc123", fallback_title="ignored")
    assert stats.status == "public"
    assert stats.views == 32  # metadata tag wins over the JSON fallback
    assert stats.likes == 1
    assert stats.title == "Where Famous Car Brands Come From"


def test_parse_private_and_unavailable_pages() -> None:
    private = parse_stats_page(_PRIVATE_PAGE, "p1")
    assert (private.status, private.views, private.likes) == ("private", 0, 0)
    gone = parse_stats_page(_UNAVAILABLE_PAGE, "g1")
    assert (gone.status, gone.views) == ("unavailable", 0)


def test_parse_falls_back_to_json_view_count_and_grouped_likes() -> None:
    stats = parse_stats_page(_FALLBACK_PAGE, "f1")
    assert stats.views == 41
    assert stats.likes == 2345


def test_collect_video_stats_never_raises_on_network_errors(monkeypatch) -> None:
    def boom(request, timeout=None):  # noqa: ANN001
        raise OSError("network down")

    monkeypatch.setattr("urllib.request.urlopen", boom)
    monkeypatch.setattr("yt_pipeline.views_report.time.sleep", lambda *_: None)
    rows = collect_video_stats([("bad1", "Some title")])
    assert len(rows) == 1
    row = rows[0]
    assert (row.video_id, row.status, row.views) == ("bad1", "error", 0)
    assert "network down" in row.error


def test_fetch_video_stats_parses_fetched_html(monkeypatch) -> None:
    class _FakeResponse:
        def read(self):  # noqa: ANN202
            return _PUBLIC_PAGE.encode("utf-8")

        def __enter__(self):  # noqa: ANN202
            return self

        def __exit__(self, *exc):  # noqa: ANN002
            return False

    monkeypatch.setattr("urllib.request.urlopen", lambda req, timeout=None: _FakeResponse())
    stats = fetch_video_stats("abc123")
    assert stats.views == 32 and stats.status == "public"


def test_parse_singular_like_label_and_accessibility_text() -> None:
    page = (
        '<html><head><title>One Like - YouTube</title>'
        '<meta itemprop="interactionCount" content="33">'
        '</head><body>"accessibilityText":"like this video along with 1 other person"'
        '</body></html>'
    )
    stats = parse_stats_page(page, "s1")
    assert stats.views == 33
    assert stats.likes == 1


def test_format_stats_report_totals_and_empty_state() -> None:
    rows = [
        VideoStats("a1", "First", "public", 10, 1),
        VideoStats("a2", "Second", "private", 0, 0),
    ]
    report = format_stats_report(rows)
    assert "TOTAL: 10 views, 1 likes across 2 video(s)" in report
    assert "a1" in report and "private" in report
    assert "no published videos" in format_stats_report([])


def test_ledger_loader_and_snapshot_roundtrip(tmp_path) -> None:
    ledger = {
        "published": [
            {"youtube_video_id": "v1", "seo_title": "Title One"},
            {"youtube_video_id": "v1", "seo_title": "dupe ignored"},
            {"youtube_video_id": "v2", "filename": "file2.mp4"},
            {"seo_title": "no id skipped"},
        ]
    }
    (tmp_path / "published_history.json").write_text(json.dumps(ledger))
    (tmp_path / "published_history_ch1.json").write_text(
        json.dumps({"published": [{"youtube_video_id": "v3", "seo_title": "Three"}]})
    )
    entries = load_ledger_video_ids(tmp_path)
    assert entries == [("v1", "Title One"), ("v2", "file2.mp4"), ("v3", "Three")]

    # Deleted entries are skipped so reports stop counting them.
    (tmp_path / "published_history.json").write_text(
        json.dumps(
            {"published": [{"youtube_video_id": "v1", "deleted": True}, {"youtube_video_id": "v2"}]}
        )
    )
    assert load_ledger_video_ids(tmp_path) == [("v2", ""), ("v3", "Three")]

    snapshot = tmp_path / "views_report.json"
    write_stats_snapshot([VideoStats("v1", "Title One", "public", 5, 1)], snapshot)
    payload = json.loads(snapshot.read_text())
    assert payload["rows"][0]["views"] == 5
    assert payload["generated_at"]
