"""Tests for first-frame thumbnails and sidecar description packs."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import Mock

import pytest

from yt_pipeline.config import PipelineConfig
from yt_pipeline.description_packs import (
    match_pack,
    normalize_stem,
    parse_description_pack,
    sidecar_stem,
)
from yt_pipeline.thumbnail import extract_first_frame, is_long_video


def test_is_long_video_threshold() -> None:
    assert is_long_video(61.0) is True
    assert is_long_video(60.0) is False  # Shorts are <= 60s here
    assert is_long_video(31.0) is False
    assert is_long_video(3600.0) is True
    assert is_long_video(0.0) is False


def test_extract_first_frame_runs_ffmpeg_and_checks_output(monkeypatch, tmp_path) -> None:
    video = tmp_path / "clip.mp4"
    video.write_bytes(b"fake")
    out = tmp_path / "thumb.jpg"
    seen = {}

    def fake_run(command, check, capture_output, timeout):  # noqa: ANN001
        seen["command"] = command
        Path(command[-1]).write_bytes(b"jpeg-bytes")
        return Mock(returncode=0)

    monkeypatch.setattr("yt_pipeline.thumbnail.resolve_ffmpeg_executable", lambda: "ffmpeg")
    monkeypatch.setattr("yt_pipeline.thumbnail.subprocess.run", fake_run)
    result = extract_first_frame(video, out)
    assert result == out and out.read_bytes() == b"jpeg-bytes"
    assert "-frames:v" in seen["command"] and "1" in seen["command"]


def test_extract_first_frame_without_ffmpeg_raises(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr("yt_pipeline.thumbnail.resolve_ffmpeg_executable", lambda: None)
    with pytest.raises(RuntimeError):
        extract_first_frame(tmp_path / "a.mp4", tmp_path / "t.jpg")


def test_extract_first_frame_raises_on_empty_output(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr("yt_pipeline.thumbnail.resolve_ffmpeg_executable", lambda: "ffmpeg")
    monkeypatch.setattr("yt_pipeline.thumbnail.subprocess.run", lambda *a, **k: Mock(returncode=0))
    with pytest.raises(RuntimeError):
        extract_first_frame(tmp_path / "a.mp4", tmp_path / "t.jpg")


def test_set_thumbnail_calls_thumbnails_set(tmp_path) -> None:
    from yt_pipeline.youtube_uploader import YouTubeAPIUploader

    image = tmp_path / "thumb.jpg"
    image.write_bytes(b"jpeg")
    fake_service = Mock()
    uploader = YouTubeAPIUploader(PipelineConfig(), service=fake_service)
    result = uploader.set_thumbnail("Kk7tXiRKqOM", image)
    assert result == {"video_id": "Kk7tXiRKqOM", "thumbnail_set": True}
    kwargs = fake_service.thumbnails.return_value.set.call_args.kwargs
    assert kwargs["videoId"] == "Kk7tXiRKqOM"
    assert kwargs["media_body"].mimetype() == "image/jpeg"


def test_set_thumbnail_rejects_bad_ids_and_missing_files(tmp_path) -> None:
    from yt_pipeline.youtube_uploader import YouTubeAPIUploader

    uploader = YouTubeAPIUploader(PipelineConfig(), service=Mock())
    with pytest.raises(ValueError):
        uploader.set_thumbnail("bad id!", tmp_path / "t.jpg")
    with pytest.raises(FileNotFoundError):
        uploader.set_thumbnail("Kk7tXiRKqOM", tmp_path / "missing.jpg")


def test_pack_stem_matching() -> None:
    assert normalize_stem("My Long Video.mp4") == "my long video"
    assert sidecar_stem("My Long Video.txt") == "my long video"
    assert sidecar_stem("My Long Video.description.txt") == "my long video"
    assert sidecar_stem("My Long Video.seo.md") == "my long video"
    assert sidecar_stem("video.mp4") == ""  # videos are not packs
    packs = {"my long video": "file-123"}
    assert match_pack("My Long Video.mp4", packs) == "file-123"
    assert match_pack("Other Video.mp4", packs) == ""


def test_parse_description_pack_title_tags_and_body() -> None:
    text = "Title: Where Brands Come From\nTags: brands, map, history\n\nLine one.\nLine two."
    title, description, tags = parse_description_pack(text, "fallback")
    assert title == "Where Brands Come From"
    assert description == "Line one.\nLine two."
    assert tags == ["brands", "map", "history"]


def test_parse_description_pack_without_title_uses_fallback() -> None:
    title, description, tags = parse_description_pack("Just a description.", "My_Video_Name")
    assert title == "My Video Name"
    assert description == "Just a description."
    assert tags == []


def test_config_default_long_video_threshold() -> None:
    cfg = PipelineConfig.from_env({})
    assert cfg.long_video_min_sec == 60.0
    cfg2 = PipelineConfig.from_env({"LONG_VIDEO_MIN_SEC": "90"})
    assert cfg2.long_video_min_sec == 90.0
