"""Tests for Gemini REST client, multimodal analysis, anti-generic SEO guard, and chapter validation."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import Mock

import pytest

from yt_pipeline.ai_analyzer import (
    GeminiAPIError,
    GeminiRestClient,
    GeminiVideoAnalyzer,
    clean_youtube_tags,
    ensure_chapters_in_description,
    validate_seo_specificity,
)
from yt_pipeline.config import PipelineConfig
from yt_pipeline.models import ChapterMarker, SEOMetadata, TechnicalQualityReport
from yt_pipeline.retry import QuotaExhaustedError, QuotaTracker


def test_validate_seo_rejects_generic_cliches_raw_filenames_and_bad_chapters():
    generic_seo = SEOMetadata(
        title="VID_20261129",
        description="Welcome to my channel! In this video we talk about everything. Must watch video!",
        tags=["video", "youtube", "viral"],
        chapters=[
            ChapterMarker(timestamp="00:10", title="Wrong start"),
            ChapterMarker(timestamp="05:00", title="Past video end"),
        ],
    )
    # Clean tags strips filler tags leaving 0 tags
    generic_seo.tags = clean_youtube_tags(generic_seo.tags)

    defects = validate_seo_specificity(
        generic_seo,
        filename="VID_20261129.mp4",
        duration_sec=120.0,
        canonical_topic="roth ira contribution limits",
        keywords=["roth ira", "tax free growth", "income phaseout"],
        observed_moments=["00:15 IRS income phaseout table"],
    )

    joined = " | ".join(defects)
    assert "raw filename" in joined
    assert "generic filler SEO cliché" in joined
    assert "at least 3 specific" in joined
    assert "00:00" in joined
    assert "exceeds video duration" in joined


def test_validate_seo_accepts_grounded_video_specific_seo_with_verified_chapters():
    seo = SEOMetadata(
        title="Roth IRA Income Phaseouts Explained: Backdoor Conversion Steps",
        description=(
            "Walkthrough of the exact Roth IRA modified adjusted gross income phaseout chart shown "
            "at 00:15, how pro-rata tax rules affect existing traditional IRA balances, and the clean "
            "two-step backdoor conversion timeline.\n\n#RothIRA #TaxStrategy #RetirementInvesting"
        ),
        tags=[
            "roth ira income limits",
            "backdoor roth conversion",
            "pro rata rule explained",
            "tax free retirement growth",
        ],
        chapters=[
            ChapterMarker(timestamp="00:00", title="Roth IRA income limit chart"),
            ChapterMarker(timestamp="00:45", title="How the pro-rata rule works"),
            ChapterMarker(timestamp="01:40", title="Step-by-step backdoor conversion"),
        ],
    )
    ensure_chapters_in_description(seo)
    assert "00:00 Roth IRA income limit chart" in seo.description

    defects = validate_seo_specificity(
        seo,
        filename="clip_04.mp4",
        duration_sec=185.0,
        canonical_topic="roth ira backdoor conversion rules",
        keywords=["roth ira", "backdoor conversion", "pro rata rule", "income phaseout"],
        observed_moments=["00:15 IRS income phaseout chart"],
    )
    assert defects == []


def test_analyzer_auto_repairs_generic_seo_on_second_attempt(tmp_path: Path):
    video = tmp_path / "clip_99.mp4"
    video.write_bytes(b"0" * 100)
    tech = TechnicalQualityReport(passed=True, duration_sec=120.0, width=1280, height=720)

    generic_payload = {
        "is_usable": True,
        "quality_score": 88,
        "canonical_topic": "high yield savings vs treasury bills",
        "theme_cluster": "personal-savings",
        "angle": "after-tax yield comparison",
        "subtopics": ["state tax exemption on T-bills", "FDIC liquidity comparison"],
        "keywords": ["treasury bills", "high yield savings", "state tax exemption", "after tax yield"],
        "difficulty_level": "intermediate",
        "prerequisite_topics": [],
        "next_logical_topics": ["CD ladder cash management"],
        "observed_moments": ["00:10 After-tax yield comparison table for California residents"],
        "summary": "Compares high yield savings accounts against 4-week Treasury bills after state taxes.",
        "seo": {
            "title": "clip_99",
            "description": "Welcome to my channel! Best video ever!",
            "chapters": [],
            "tags": ["video", "viral"],
            "category_name": "Education",
            "category_id": "27",
        },
    }
    grounded_payload = dict(generic_payload)
    grounded_payload["seo"] = {
        "title": "High-Yield Savings vs 4-Week T-Bills: Real After-Tax Yield Math",
        "description": (
            "Using the state tax exemption chart shown at 00:10, see when 4-week Treasury bills beat "
            "a high yield savings account on real after-tax yield for high-tax states while preserving "
            "short-term cash liquidity.\n\n#TreasuryBills #HighYieldSavings #PersonalFinance"
        ),
        "chapters": [
            {"timestamp": "00:00", "title": "After-tax yield comparison table"},
            {"timestamp": "00:35", "title": "State tax exemption advantage on T-bills"},
            {"timestamp": "01:20", "title": "Liquidity and auto-reinvest trade-offs"},
        ],
        "tags": [
            "treasury bills vs high yield savings",
            "state tax exemption t-bills",
            "after tax cash yield",
            "4 week treasury bill guide",
        ],
        "category_name": "Education",
        "category_id": "27",
    }

    fake_client = Mock()
    fake_client.model = "gemini-2.5-flash"
    fake_client.generate_text.side_effect = [json.dumps(generic_payload), json.dumps(grounded_payload)]

    analyzer = GeminiVideoAnalyzer(PipelineConfig(), fake_client)
    result = analyzer.analyze(video_path=video, filename="clip_99.mp4", tech_report=tech, recent_topics=[])

    assert result.is_usable is True
    assert fake_client.generate_text.call_count == 2
    # Second prompt must include the explicit repair feedback
    second_prompt = fake_client.generate_text.call_args_list[1].args[0][0]["text"]
    assert "CRITICAL REPAIR REQUIRED" in second_prompt
    assert result.seo is not None
    assert "After-Tax Yield" in result.seo.title
    assert "00:00 After-tax yield comparison table" in result.seo.description


def test_gemini_client_429_tries_one_lighter_model_and_never_retries_same_model():
    class Fake429:
        status_code = 429
        text = "quota exceeded"

        def json(self):
            return {"error": {"code": 429, "message": "You exceeded your current quota"}}

    client = GeminiRestClient("test-key", model="gemini-2.5-flash", quota_tracker=QuotaTracker(max_gemini_calls=10))
    urls: list[str] = []

    def fake_req(method, url, json=None, timeout=None):
        urls.append(url)
        return Fake429()

    client.session.request = fake_req  # type: ignore[method-assign]

    with pytest.raises(QuotaExhaustedError):
        client.generate_text([{"text": "hi"}])

    assert len(urls) == 2
    assert "gemini-2.5-flash:" in urls[0]
    assert "gemini-2.5-flash-lite:" in urls[1]


def test_gemini_client_falls_back_on_503_and_handles_json_mode_rejection():
    client = GeminiRestClient("test-key", model="gemini-2.5-flash", quota_tracker=QuotaTracker(max_gemini_calls=10))
    calls: list[tuple[str, dict]] = []

    def fake_request_json(method, url, *, payload=None, label="", timeout=180):
        calls.append((url, payload or {}))
        if "gemini-2.5-flash:" in url:
            raise GeminiAPIError("Gemini API error (503): overloaded")
        if "responseMimeType" in (payload or {}).get("generationConfig", {}):
            raise GeminiAPIError("Gemini API error (400): responseMimeType unsupported")
        return {"candidates": [{"content": {"parts": [{"text": '{"ok": true}'}]}}]}

    client._request_json = fake_request_json  # type: ignore[method-assign]
    out = client.generate_text([{"text": "hi"}], json_mode=True)

    assert out == '{"ok": true}'
    assert client.model == "gemini-2.5-flash-lite"
    assert len(calls) == 3


def test_files_api_remote_file_is_always_deleted_even_on_error(tmp_path: Path):
    video = tmp_path / "sample.mp4"
    video.write_bytes(b"1234567890")
    tech = TechnicalQualityReport(passed=True, file_size_bytes=10, duration_sec=10.0)

    fake_client = Mock()
    fake_client.model = "gemini-2.5-flash"
    fake_client.upload_file_for_inspection.return_value = {
        "name": "files/abc123",
        "uri": "https://generativelanguage.googleapis.com/v1beta/files/abc123",
        "state": "ACTIVE",
    }
    fake_client.generate_text.side_effect = GeminiAPIError("boom")

    cfg = PipelineConfig(gemini_use_files_api=True, gemini_max_files_api_mb=100)
    analyzer = GeminiVideoAnalyzer(cfg, fake_client)

    with pytest.raises(GeminiAPIError):
        analyzer.analyze(video_path=video, filename="sample.mp4", tech_report=tech, recent_topics=[])

    fake_client.delete_uploaded_file.assert_called_once_with("files/abc123")


def test_analyzer_rejects_video_if_seo_remains_generic_after_repair(tmp_path: Path):
    video = tmp_path / "VID_001.mp4"
    video.write_bytes(b"0" * 100)
    tech = TechnicalQualityReport(passed=True, duration_sec=60.0, width=1280, height=720)

    bad_payload = json.dumps(
        {
            "is_usable": True,
            "quality_score": 89,
            "canonical_topic": "emergency fund savings",
            "theme_cluster": "savings",
            "angle": "basics",
            "keywords": ["emergency fund", "savings"],
            "observed_moments": ["00:05 chart"],
            "seo": {
                "title": "VID_001",
                "description": "Welcome to my channel! Best video ever!",
                "tags": ["video", "viral"],
                "chapters": [],
            },
        }
    )
    fake_client = Mock()
    fake_client.model = "gemini-2.5-flash"
    fake_client.generate_text.side_effect = [bad_payload, bad_payload]

    analyzer = GeminiVideoAnalyzer(PipelineConfig(), fake_client)
    res = analyzer.analyze(video_path=video, filename="VID_001.mp4", tech_report=tech, recent_topics=[])

    assert res.is_usable is False
    assert "specificity guard" in res.rejection_reason
    assert fake_client.generate_text.call_count == 2


def test_gemini_client_auto_discovers_model_and_embeds_text():
    client = GeminiRestClient("test-key", model="auto", quota_tracker=QuotaTracker(max_gemini_calls=5))
    client._request_json = Mock(  # type: ignore[method-assign]
        side_effect=[
            {
                "models": [
                    {"name": "models/gemini-2.0-flash", "supportedGenerationMethods": ["generateContent"]},
                    {"name": "models/gemini-2.5-flash", "supportedGenerationMethods": ["generateContent"]},
                ]
            },
            {"embedding": {"values": [0.123456, 0.654321]}},
        ]
    )

    assert client.resolve_model() == "gemini-2.5-flash"
    vec = client.embed_text("compound interest basics")
    assert vec == [0.12346, 0.65432]


def test_gemini_client_falls_back_to_next_model_on_read_timeout():
    import requests

    client = GeminiRestClient(
        "test-key",
        model="gemini-3.8-flash",
        quota_tracker=QuotaTracker(max_gemini_calls=5),
        max_retries=1,
        request_timeout=10,
    )
    seen_urls: list[str] = []

    class FakeOk:
        status_code = 200

        def json(self):
            return {"candidates": [{"content": {"parts": [{"text": "OK"}]}}]}

    def fake_req(method, url, json=None, timeout=None):
        seen_urls.append(url)
        if "gemini-3.8-flash:" in url:
            raise requests.ReadTimeout("timed out")
        return FakeOk()

    client.session.request = fake_req  # type: ignore[method-assign]
    out = client.generate_text([{"text": "hi"}], json_mode=False)
    assert out == "OK"
    assert len(seen_urls) == 2
    assert "gemini-3.8-flash:" in seen_urls[0]
    assert "gemini-3.7-flash:" in seen_urls[1]


