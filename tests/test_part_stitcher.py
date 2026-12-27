"""Tests for part-based videos, thumbnail images and the quality-gate switch."""

from __future__ import annotations

from pathlib import Path

from yt_pipeline.config import PipelineConfig
from yt_pipeline.models import DriveVideo, MultimodalAnalysis, SEOMetadata
from yt_pipeline.part_stitcher import (
    group_video_parts,
    split_part_name,
    stitch_parts,
    strip_part_suffix,
)
from yt_pipeline.state_ledger import StateLedger
from yt_pipeline.description_packs import image_stem, match_pack, normalize_stem
from yt_pipeline.simulation import (
    MockDriveProvider,
    MockMultimodalAnalyzer,
    MockYouTubeUploader,
    create_synthetic_mp4,
)


def _seo(title: str) -> SEOMetadata:
    if len(title) < 15:
        title = f"{title} — Full Visual Breakdown Explained"
    return SEOMetadata(
        title=f"{title} — part stitching demo",
        description=(
            "A concrete walkthrough of part stitching with video automation: the key "
            "moments shown on screen, the takeaways per section, and how the parts "
            "become one finished long video.\n\n"
            "#PartStitching #VideoAutomation #MapChorus"
        ),
        tags=["part stitching", "video automation", "youtube upload", "map channel"],
    )


def _analysis(title: str, score: int = 90) -> MultimodalAnalysis:
    return MultimodalAnalysis(
        is_usable=True,
        quality_score=score,
        canonical_topic="part stitching demo",
        theme_cluster="video automation",
        angle="how parts become one long video",
        subtopics=[],
        keywords=["part stitching", "video automation"],
        difficulty_level="foundational",
        prerequisite_topics=[],
        next_logical_topics=[],
        observed_moments=[],
        summary="Test.",
        seo=_seo(title),
    )


def test_split_part_name() -> None:
    assert split_part_name("My Video part 2.mp4") == ("My Video", 2)
    assert split_part_name("My Video PART 10.MP4") == ("My Video", 10)
    assert split_part_name("My Video part 01.mp4") == ("My Video", 1)
    assert split_part_name("My Video.mp4") is None
    assert split_part_name("part 1.mp4") is None  # empty base rejected
    assert split_part_name("Movie part one.mp4") == ("Movie", 1)
    assert split_part_name("Movie Part Twelve.mp4") == ("Movie", 12)
    assert split_part_name("Movie chapter 3.mp4") == ("Movie", 3)
    assert split_part_name("Movie part review.mp4") is None  # not a number


def test_strip_part_suffix_and_pack_matching() -> None:
    assert strip_part_suffix("My Video part 2") == "My Video"
    assert normalize_stem("My Video part 2.mp4") == "my video"
    assert match_pack("My Video part 2.mp4", {"my video": "t1"}) == "t1"
    assert match_pack("My Video.mp4", {"my video": "t1"}) == "t1"


def test_image_stem_matching() -> None:
    assert image_stem("My Video.jpg") == "my video"
    assert image_stem("My Video.PNG") == "my video"
    assert image_stem("My Video part 2.jpg") == "my video"
    assert image_stem("My Video.txt") == ""
    assert match_pack("My Video part 2.mp4", {"my video": "img1"}) == "img1"


def test_group_video_parts_and_contiguity() -> None:
    videos = [
        DriveVideo(file_id="a1", name="My Video part 2.mp4"),
        DriveVideo(file_id="a2", name="My Video part 1.mp4"),
        DriveVideo(file_id="a3", name="My Video part 3.mp4"),
        DriveVideo(file_id="b1", name="Broken part 2.mp4"),
        DriveVideo(file_id="b2", name="Broken part 4.mp4"),
        DriveVideo(file_id="c1", name="Standalone.mp4"),
    ]
    groups, standalone = group_video_parts(videos)
    assert len(groups) == 2
    assert [v.name for v in standalone] == ["Standalone.mp4"]

    my = next(g for g in groups if g.base_name == "My Video")
    assert my.contiguous is True
    assert my.part_numbers == [1, 2, 3]

    broken = next(g for g in groups if g.base_name == "Broken")
    assert broken.contiguous is False
    assert broken.part_numbers == [2, 4]


def test_stitch_parts_real_ffmpeg(tmp_path: Path) -> None:
    p1 = create_synthetic_mp4(tmp_path / "a part 1.mp4", duration_sec=3.0)
    p2 = create_synthetic_mp4(tmp_path / "a part 2.mp4", duration_sec=3.0)
    out = tmp_path / "stitched.mp4"
    result = stitch_parts([p1, p2], out)
    assert result == out and out.stat().st_size > 0
    # ffmpeg must be present here (imageio-ffmpeg in dev env, apt in CI).
    from yt_pipeline.media_inspector import resolve_ffmpeg_executable

    assert resolve_ffmpeg_executable()


def test_config_quality_gate_switch() -> None:
    assert PipelineConfig.from_env({}).quality_gate_enabled is True
    assert PipelineConfig.from_env({"QUALITY_GATE_ENABLED": "false"}).quality_gate_enabled is False
    assert PipelineConfig.from_env({"QUALITY_GATE_ENABLED": "0"}).quality_gate_enabled is False
    assert PipelineConfig.from_env({"QUALITY_GATE_ENABLED": "true"}).quality_gate_enabled is True


def _parts_fixture(tmp_path: Path):
    """Two real part mp4s + description pack + thumbnail image sharing one base name."""
    drive_dir = tmp_path / "drive"
    part1 = create_synthetic_mp4(drive_dir / "My Video part 1.mp4", duration_sec=4.0)
    part2 = create_synthetic_mp4(drive_dir / "My Video part 2.mp4", duration_sec=4.0)
    pack = drive_dir / "My Video.txt"
    pack.write_text("Title: My Custom Title\nTags: a, b\n\nDescription body here.", encoding="utf-8")
    thumb = drive_dir / "My Video.jpg"
    thumb.write_bytes(b"\xff\xd8\xff\xe0fakejpeg")
    drive = MockDriveProvider(
        {
            "p1": (DriveVideo(file_id="p1", name="My Video part 1.mp4"), part1),
            "p2": (DriveVideo(file_id="p2", name="My Video part 2.mp4"), part2),
        },
        text_files={"t1": (DriveVideo(file_id="t1", name="My Video.txt"), pack)},
        image_files={"i1": (DriveVideo(file_id="i1", name="My Video.jpg"), thumb)},
    )
    return drive


def test_parts_are_stitched_pack_applied_thumbnail_set_and_never_reuploaded(tmp_path: Path) -> None:
    from yt_pipeline.retry import QuotaTracker

    drive = _parts_fixture(tmp_path)
    quota = QuotaTracker()
    catalog = {"My Video.mp4": _analysis("ignored by pack")}
    analyzer = MockMultimodalAnalyzer(catalog, quota)
    uploader = MockYouTubeUploader(quota)

    cfg = PipelineConfig(
        drive_folder_id="raw",
        dry_run=False,
        state_ledger_path=tmp_path / "state" / "published_history.json",
        work_dir=tmp_path / "work",
        min_free_disk_mb=64,
    )
    from yt_pipeline.orchestrator import PipelineOrchestrator

    orch = PipelineOrchestrator(cfg, drive=drive, analyzer=analyzer, uploader=uploader, quota_tracker=quota)
    report = orch.run()

    assert report.uploaded_count == 1
    assert len(uploader.uploads) == 1
    # Pack wins over the AI title.
    assert uploader.uploads[0]["title"] == "My Custom Title"
    assert uploader.uploads[0]["description"].startswith("Description body here.")
    # Thumbnail image file was set on the uploaded video.
    assert len(uploader.thumbnails) == 1
    assert uploader.thumbnails[0]["image_path"].endswith("thumbnail.jpg")
    # Both parts recorded in the ledger -> second run uploads nothing.
    ledger = StateLedger(cfg.state_ledger_path)
    assert ledger.is_drive_file_tracked("p1") and ledger.is_drive_file_tracked("p2")

    report2 = orch.run()
    assert len(uploader.uploads) == 1
    assert report2.uploaded_count == 0


def test_incomplete_part_set_waits_for_missing_parts(tmp_path: Path) -> None:
    from yt_pipeline.retry import QuotaTracker

    drive_dir = tmp_path / "drive"
    part1 = create_synthetic_mp4(drive_dir / "Broken part 1.mp4", duration_sec=4.0)
    part3 = create_synthetic_mp4(drive_dir / "Broken part 3.mp4", duration_sec=4.0)
    pack = drive_dir / "Broken.txt"
    pack.write_text("Title: Broken\n\nBody.", encoding="utf-8")
    drive = MockDriveProvider(
        {
            "b1": (DriveVideo(file_id="b1", name="Broken part 1.mp4"), part1),
            "b3": (DriveVideo(file_id="b3", name="Broken part 3.mp4"), part3),
        },
        text_files={"t1": (DriveVideo(file_id="t1", name="Broken.txt"), pack)},
    )
    quota = QuotaTracker()
    analyzer = MockMultimodalAnalyzer({}, quota)
    uploader = MockYouTubeUploader(quota)
    cfg = PipelineConfig(
        drive_folder_id="raw",
        dry_run=False,
        state_ledger_path=tmp_path / "state" / "published_history.json",
        work_dir=tmp_path / "work",
        min_free_disk_mb=64,
    )
    from yt_pipeline.orchestrator import PipelineOrchestrator

    report = PipelineOrchestrator(cfg, drive=drive, analyzer=analyzer, uploader=uploader, quota_tracker=quota).run()
    assert len(uploader.uploads) == 0
    assert report.uploaded_count == 0


def test_quality_gate_off_uploads_short_videos_that_would_be_rejected(tmp_path: Path) -> None:
    from yt_pipeline.retry import QuotaTracker

    drive_dir = tmp_path / "drive"
    short = create_synthetic_mp4(drive_dir / "tiny.mp4", duration_sec=2.0)  # below 5s minimum
    drive = MockDriveProvider(
        {"d1": (DriveVideo(file_id="d1", name="tiny.mp4"), short)}
    )
    catalog = {"tiny.mp4": _analysis("Tiny Video")}
    quota = QuotaTracker()
    analyzer = MockMultimodalAnalyzer(catalog, quota)
    uploader = MockYouTubeUploader(quota)
    cfg = PipelineConfig(
        drive_folder_id="raw",
        dry_run=False,
        state_ledger_path=tmp_path / "state" / "published_history.json",
        work_dir=tmp_path / "work",
        min_free_disk_mb=64,
        quality_gate_enabled=False,
    )
    from yt_pipeline.orchestrator import PipelineOrchestrator

    report = PipelineOrchestrator(cfg, drive=drive, analyzer=analyzer, uploader=uploader, quota_tracker=quota).run()
    assert report.uploaded_count == 1
    assert len(uploader.uploads) == 1


def test_four_folder_layout_routes_each_role_to_its_folder(tmp_path: Path) -> None:
    """Long parts + SEO pack + thumbnails folder; shorts + its own pack in the shorts folder."""
    from yt_pipeline.orchestrator import PipelineOrchestrator
    from yt_pipeline.retry import QuotaTracker

    drive_dir = tmp_path / "drive"
    long_p1 = create_synthetic_mp4(drive_dir / "Big Story part One.mp4", duration_sec=3.0)
    long_p2 = create_synthetic_mp4(drive_dir / "Big Story part Two.mp4", duration_sec=3.0)
    short = create_synthetic_mp4(drive_dir / "Quick Fact.mp4", duration_sec=4.0)
    short_pack = drive_dir / "Quick Fact.txt"
    short_pack.write_text("Title: Quick Fact Title\nTags: a, b\n\nShort body.", encoding="utf-8")
    seo_pack = drive_dir / "Big Story.txt"
    seo_pack.write_text("Title: Big Story Title\nTags: x, y\n\nLong body.", encoding="utf-8")
    thumb = drive_dir / "Big Story.jpg"
    thumb.write_bytes(b"\xff\xd8\xff\xe0thumb")

    long_drive = MockDriveProvider(
        {
            "l1": (DriveVideo(file_id="l1", name="Big Story part One.mp4"), long_p1),
            "l2": (DriveVideo(file_id="l2", name="Big Story part Two.mp4"), long_p2),
        }
    )
    shorts_drive = MockDriveProvider(
        {"s1": (DriveVideo(file_id="s1", name="Quick Fact.mp4"), short)},
        text_files={"st": (DriveVideo(file_id="st", name="Quick Fact.txt"), short_pack)},
    )
    seo_drive = MockDriveProvider({}, text_files={"sg": (DriveVideo(file_id="sg", name="Big Story.txt"), seo_pack)})
    thumbs_drive = MockDriveProvider({}, image_files={"th": (DriveVideo(file_id="th", name="Big Story.jpg"), thumb)})

    quota = QuotaTracker()
    analyzer = MockMultimodalAnalyzer(
        {"Big Story.mp4": _analysis("Big Story"), "Quick Fact.mp4": _analysis("Quick Fact")}, quota
    )
    uploader = MockYouTubeUploader(quota)
    cfg = PipelineConfig(
        drive_folder_id="LONG",
        shorts_folder_id="SHORTS",
        seo_folder_id="SEO",
        thumbnails_folder_id="THUMBS",
        dry_run=False,
        state_ledger_path=tmp_path / "state" / "published_history.json",
        work_dir=tmp_path / "work",
        min_free_disk_mb=64,
        quality_gate_enabled=False,
        min_hours_between_uploads=0.0,
        max_uploads_per_day=5,
    )
    orch = PipelineOrchestrator(
        cfg,
        drive=long_drive,
        analyzer=analyzer,
        uploader=uploader,
        quota_tracker=quota,
        folder_drives={"SHORTS": shorts_drive, "SEO": seo_drive, "THUMBS": thumbs_drive},
    )
    report = orch.run()

    titles = sorted(u["title"] for u in uploader.uploads)
    assert titles == ["Big Story Title", "Quick Fact Title"]
    assert report.uploaded_count == 2
    # Only the long video gets the custom thumbnail from the thumbnails folder.
    assert len(uploader.thumbnails) == 1
    assert uploader.thumbnails[0]["image_path"].endswith("thumbnail.jpg")
