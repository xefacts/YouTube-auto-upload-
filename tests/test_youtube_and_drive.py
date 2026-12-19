"""Tests for retry/backoff, quota guard, YouTube upload, Drive client, and ephemeral media cleanup."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import Mock, patch

import pytest
import requests
from google.auth.exceptions import RefreshError
from googleapiclient.errors import HttpError

from yt_pipeline.config import PipelineConfig
from yt_pipeline.drive_client import GoogleDriveClient
from yt_pipeline.media_cleanup import CleanupStats, temporary_video_workspace
from yt_pipeline.models import SEOMetadata
from yt_pipeline.retry import QuotaExhaustedError, QuotaTracker, retry_with_backoff
from yt_pipeline.youtube_uploader import (
    YouTubeAPIUploader,
    build_youtube_upload_body,
    resolve_youtube_credentials,
)


class _FakeHttpResp:
    def __init__(self, status: int, reason: str = "Error") -> None:
        self.status = status
        self.reason = reason


def test_retry_with_backoff_retries_transient_errors_only():
    attempts = {"n": 0}

    def flaky():
        attempts["n"] += 1
        if attempts["n"] < 3:
            raise requests.ConnectionError("reset")
        return "ok"

    assert retry_with_backoff(flaky, label="flaky", sleep_fn=lambda _: None) == "ok"
    assert attempts["n"] == 3

    # Permanent 400 and 429 must NOT be retried
    for code in (400, 429):
        cnt = {"n": 0}

        def fail_once():
            cnt["n"] += 1
            raise HttpError(_FakeHttpResp(code), b"err")

        with pytest.raises(HttpError):
            retry_with_backoff(fail_once, label="perm", sleep_fn=lambda _: None)
        assert cnt["n"] == 1


def test_quota_tracker_enforces_youtube_and_gemini_limits():
    qt = QuotaTracker(youtube_daily_limit=3200, youtube_upload_cost=1600, max_gemini_calls=2)
    qt.consume_youtube_upload()
    qt.consume_youtube_upload()
    assert qt.can_consume_youtube_upload() is False
    with pytest.raises(QuotaExhaustedError):
        qt.consume_youtube_upload()

    qt.consume_gemini_call()
    qt.consume_gemini_call()
    with pytest.raises(QuotaExhaustedError):
        qt.consume_gemini_call()


def test_youtube_upload_payload_and_chunk_retry(tmp_path: Path):
    video = tmp_path / "ready.mp4"
    video.write_bytes(b"video-bytes")
    seo = SEOMetadata(
        title="How Index Funds Compound Over 20 Years",
        description="Grounded description...",
        tags=["index funds", "compound interest", "investing"],
        category_id="27",
    )

    body = build_youtube_upload_body(
        seo=seo,
        privacy_status="public",
        publish_at_rfc3339="2026-12-01T19:00:00Z",
    )
    # Scheduled publishAt must force privacyStatus='private'
    assert body["status"]["privacyStatus"] == "private"
    assert body["status"]["publishAt"] == "2026-12-01T19:00:00Z"

    req = Mock()
    req.next_chunk.side_effect = [
        HttpError(_FakeHttpResp(503, "Unavailable"), b"transient"),
        (None, {"id": "yt-9876"}),
    ]
    yt_service = Mock()
    yt_service.videos.return_value.insert.return_value = req

    qt = QuotaTracker()
    uploader = YouTubeAPIUploader(PipelineConfig(), quota_tracker=qt, service=yt_service, sleep_fn=lambda _: None)
    with patch("yt_pipeline.youtube_uploader.MediaFileUpload"):
        yt_id = uploader.upload(video_path=video, seo=seo, privacy_status="private")

    assert yt_id == "yt-9876"
    assert qt.youtube_units_used == 1600


def test_youtube_upload_maps_403_quota_exceeded_to_quota_error(tmp_path: Path):
    video = tmp_path / "ready.mp4"
    video.write_bytes(b"video-bytes")
    seo = SEOMetadata(title="Title", description="Desc", tags=["a", "b", "c"])

    req = Mock()
    req.next_chunk.side_effect = HttpError(_FakeHttpResp(403, "Forbidden"), b"quotaExceeded")
    yt_service = Mock()
    yt_service.videos.return_value.insert.return_value = req

    uploader = YouTubeAPIUploader(PipelineConfig(), service=yt_service, sleep_fn=lambda _: None)
    with patch("yt_pipeline.youtube_uploader.MediaFileUpload"):
        with pytest.raises(QuotaExhaustedError):
            uploader.upload(video_path=video, seo=seo, privacy_status="private")


def test_invalid_grant_gives_actionable_mobile_guidance_without_leaking_token():
    cfg = PipelineConfig(
        youtube_client_id="cid-abc",
        youtube_client_secret="csec-xyz",
        youtube_refresh_token="1//0gSUPERSECRETTOKEN1234567890",
    )
    fake_creds = Mock()
    fake_creds.token = None
    fake_creds.expired = True
    fake_creds.refresh_token = cfg.youtube_refresh_token
    fake_creds.refresh.side_effect = RefreshError("invalid_grant: Bad Request")

    with patch("yt_pipeline.youtube_uploader.UserCredentials", return_value=fake_creds):
        with pytest.raises(RuntimeError) as ctx:
            resolve_youtube_credentials(cfg)

    msg = str(ctx.value)
    assert "invalid_grant" in msg
    assert "Use your own OAuth credentials" in msg
    assert "1//0gSUPERSECRETTOKEN" not in msg
    assert "fp:" in msg


def test_drive_client_lists_only_videos_across_pages():
    fake_service = Mock()
    fake_service.files.return_value.list.return_value.execute.side_effect = [
        {
            "nextPageToken": "page2",
            "files": [
                {"id": "v1", "name": "lesson1.mp4", "mimeType": "video/mp4", "size": "1024"},
                {"id": "d1", "name": "notes.pdf", "mimeType": "application/pdf", "size": "500"},
            ],
        },
        {
            "files": [
                {"id": "v2", "name": "lesson2.mov", "mimeType": "application/octet-stream", "size": "2048"},
            ]
        },
    ]

    client = GoogleDriveClient(PipelineConfig(drive_folder_id="folder-123"), service=fake_service)
    videos = client.list_videos()
    assert [v.file_id for v in videos] == ["v1", "v2"]
    assert videos[1].size_bytes == 2048


def test_temporary_video_workspace_always_cleans_up_even_on_exception(tmp_path: Path):
    stats = CleanupStats()
    created_ws: Path | None = None

    with pytest.raises(RuntimeError, match="simulated crash"):
        with temporary_video_workspace(tmp_path, "vid-crash", min_free_disk_mb=1, stats=stats) as ws:
            created_ws = ws
            big_file = ws / "downloaded.mp4"
            big_file.write_bytes(b"X" * 65536)
            raise RuntimeError("simulated crash")

    assert created_ws is not None
    assert not created_ws.exists(), "Workspace MUST be deleted even after crash"
    assert stats.workspaces_cleaned == 1
    assert stats.total_bytes_freed >= 65536


def test_drive_client_move_and_download(tmp_path: Path):
    fake_service = Mock()
    fake_service.files.return_value.update.return_value.execute.return_value = {"id": "v1"}
    fake_service.files.return_value.get_media.return_value = Mock()

    client = GoogleDriveClient(PipelineConfig(drive_folder_id="raw-id"), service=fake_service)
    client.move_video("v1", "proc-id")
    fake_service.files.return_value.update.assert_called_once()

    fake_downloader = Mock()
    fake_downloader.next_chunk.side_effect = [(Mock(progress=lambda: 0.5), False), (None, True)]
    dest = tmp_path / "dl.mp4"
    with patch("yt_pipeline.drive_client.MediaIoBaseDownload", return_value=fake_downloader):
        from yt_pipeline.models import DriveVideo

        out = client.download_video(DriveVideo(file_id="v1", name="dl.mp4"), dest)
    assert out == dest
    assert dest.exists()


def test_drive_client_surfaces_actionable_account_not_found_error():
    fake_service = Mock()
    fake_service.files.return_value.list.return_value.execute.side_effect = RuntimeError(
        "invalid_grant: Invalid grant: account not found"
    )
    client = GoogleDriveClient(PipelineConfig(drive_folder_id="raw-id"), service=fake_service)
    with pytest.raises(RuntimeError) as ctx:
        client.list_videos()
    msg = str(ctx.value)
    assert "account not found" in msg.lower()
    assert "client_email" in msg


def test_run_doctor_tests_gemini_even_when_drive_folder_id_missing(tmp_path: Path):
    from yt_pipeline.orchestrator import run_doctor

    cfg = PipelineConfig(
        gemini_api_key="AIzaSyFakeDoctorKey1234567890",
        drive_folder_id="",
        google_service_account_json="",
        youtube_oauth_json="",
        dry_run=True,
        work_dir=tmp_path / "work",
        state_ledger_path=tmp_path / "state" / "published_history.json",
    )
    fake_client = Mock()
    fake_client.resolve_model.return_value = "gemini-3.8-flash"
    fake_client.generate_text.return_value = '{"status":"ok"}'

    with patch("yt_pipeline.orchestrator.GeminiRestClient", return_value=fake_client):
        rc = run_doctor(cfg)

    assert rc == 1  # missing folder/SA still fails overall doctor
    fake_client.generate_text.assert_called_once()  # Gemini was still probed!




def test_load_drive_credentials_falls_back_to_youtube_oauth_for_drive_scope():
    """One OAuth token minted with Drive + YouTube scopes can serve both integrations."""
    from yt_pipeline.drive_client import load_drive_credentials

    cfg = PipelineConfig(
        google_service_account_json="",
        youtube_client_id="cid.apps.googleusercontent.com",
        youtube_client_secret="csecret",
        youtube_refresh_token="1//refresh-token-value",
    )

    fake_creds = Mock()
    fake_creds.refresh = Mock()
    with patch(
        "yt_pipeline.drive_client.UserCredentials", return_value=fake_creds
    ) as cred_ctor:
        assert load_drive_credentials(cfg) is fake_creds

    kwargs = cred_ctor.call_args.kwargs
    assert kwargs["refresh_token"] == "1//refresh-token-value"
    # No forced scopes: passing them makes Google reject the refresh grant with
    # 'invalid_scope' when the minted token carries a different scope set.
    assert "scopes" not in kwargs
    fake_creds.refresh.assert_called_once()


def test_drive_invalid_scope_error_explains_the_exact_fix():
    from yt_pipeline.drive_client import _describe_drive_error

    err = _describe_drive_error(Exception("invalid_scope: Bad Request"))
    assert err is not None
    msg = str(err)
    assert "oauthplayground" in msg
    assert "YOUTUBE_REFRESH_TOKEN" in msg


def test_bounded_auth_request_forces_short_timeout():
    from yt_pipeline.retry import build_bounded_auth_request

    seen: dict[str, object] = {}
    req = build_bounded_auth_request(timeout=17)

    class _Resp:
        status = 200

        def __init__(self, **kwargs):
            seen.update(kwargs)

    original = req.__class__.__mro__[1]
    with patch.object(original, "__call__", lambda self, *a, **kw: _Resp(**kw)):
        req("https://oauth2.googleapis.com/token", method="POST", body=b"")

    assert seen["timeout"] == 17


def test_load_drive_credentials_falls_back_to_oauth_when_service_account_is_dead():
    """A leftover deleted Service Account key must not block Drive when OAuth works."""
    from google.auth.exceptions import RefreshError

    from yt_pipeline.drive_client import load_drive_credentials

    dead_sa = (
        '{"type":"service_account","project_id":"p","private_key":"-----BEGIN PRIVATE KEY-----\\n'
        'MIIBOgIBAAJBAK\\n-----END PRIVATE KEY-----\\n","client_email":"bot@p.iam.gserviceaccount.com",'
        '"token_uri":"https://oauth2.googleapis.com/token"}'
    )
    cfg = PipelineConfig(
        google_service_account_json=dead_sa,
        youtube_client_id="cid.apps.googleusercontent.com",
        youtube_client_secret="csecret",
        youtube_refresh_token="1//refresh-token-value",
    )

    dead_creds = Mock()
    dead_creds.refresh.side_effect = RefreshError(
        "invalid_grant: Invalid grant: account not found"
    )
    good_creds = Mock()
    good_creds.refresh = Mock()

    with (
        patch(
            "yt_pipeline.drive_client.service_account.Credentials.from_service_account_info",
            return_value=dead_creds,
        ),
        patch("yt_pipeline.drive_client.UserCredentials", return_value=good_creds) as oauth_ctor,
    ):
        assert load_drive_credentials(cfg) is good_creds

    assert oauth_ctor.call_args.kwargs["refresh_token"] == "1//refresh-token-value"


def test_youtube_oauth_refresh_does_not_force_scopes_and_explains_unauthorized_client():
    """Scope forcing breaks tokens minted for a different scope set; error must name the fix."""
    from yt_pipeline.youtube_uploader import resolve_youtube_credentials

    cfg = PipelineConfig(
        youtube_client_id="cid.apps.googleusercontent.com",
        youtube_client_secret="csecret",
        youtube_refresh_token="1//refresh",
    )
    fake_creds = Mock()
    fake_creds.token = None
    fake_creds.expired = True
    fake_creds.refresh_token = "1//refresh"
    fake_creds.refresh.side_effect = RefreshError("unauthorized_client: Unauthorized")

    with patch("yt_pipeline.youtube_uploader.UserCredentials", return_value=fake_creds) as ctor:
        with pytest.raises(RuntimeError) as ctx:
            resolve_youtube_credentials(cfg)

    assert "scopes" not in ctor.call_args.kwargs
    msg = str(ctx.value)
    assert "unauthorized_client" in msg
    assert "oauthplayground" in msg


def test_drive_unauthorized_client_error_names_the_exact_fix():
    from yt_pipeline.drive_client import _describe_drive_error

    err = _describe_drive_error(Exception("unauthorized_client: Unauthorized"))
    assert err is not None
    msg = str(err)
    assert "oauthplayground" in msg
    assert "YOUTUBE_CLIENT_ID" in msg


def test_drive_404_error_echoes_the_truncated_id_and_says_how_to_re_copy():
    from yt_pipeline.drive_client import _describe_drive_error

    err = _describe_drive_error(
        RuntimeError(
            '<HttpError 404 ... returned "File not found: YtW4xKp1qg1TzebJI5qlIjNKzuo_r_J.">'
        )
    )
    assert err is not None
    msg = str(err)
    assert "YtW4xKp1qg1TzebJI5qlIjNKzuo_r_J" in msg
    assert "GOOGLE_DRIVE_FOLDER_ID" in msg
    assert "Copy link" in msg


def test_load_drive_credentials_prefers_dedicated_drive_token():
    """A dedicated Drive-scope token (folder account) wins over the YouTube token."""
    from yt_pipeline.drive_client import load_drive_credentials

    cfg = PipelineConfig(
        google_service_account_json="",
        youtube_client_id="cid.apps.googleusercontent.com",
        youtube_client_secret="csecret",
        youtube_refresh_token="1//youtube-token",
        google_drive_refresh_token="1//drive-token",
    )

    fake_creds = Mock()
    fake_creds.refresh = Mock()
    with patch(
        "yt_pipeline.drive_client.UserCredentials", return_value=fake_creds
    ) as cred_ctor:
        assert load_drive_credentials(cfg) is fake_creds

    kwargs = cred_ctor.call_args.kwargs
    assert kwargs["refresh_token"] == "1//drive-token"
    # Client pair falls back to the YouTube OAuth client (same GCP project).
    assert kwargs["client_id"] == "cid.apps.googleusercontent.com"
    fake_creds.refresh.assert_called_once()


def test_load_drive_credentials_uses_dedicated_drive_client_pair():
    """A Drive token minted from a different OAuth client keeps its own client pair."""
    from yt_pipeline.drive_client import load_drive_credentials

    cfg = PipelineConfig(
        google_service_account_json="",
        youtube_client_id="yt-cid.apps.googleusercontent.com",
        youtube_client_secret="yt-secret",
        youtube_refresh_token="1//youtube-token",
        google_drive_client_id="drive-cid.apps.googleusercontent.com",
        google_drive_client_secret="drive-secret",
        google_drive_refresh_token="1//drive-token",
    )

    fake_creds = Mock()
    fake_creds.refresh = Mock()
    with patch(
        "yt_pipeline.drive_client.UserCredentials", return_value=fake_creds
    ) as cred_ctor:
        assert load_drive_credentials(cfg) is fake_creds

    kwargs = cred_ctor.call_args.kwargs
    assert kwargs["refresh_token"] == "1//drive-token"
    assert kwargs["client_id"] == "drive-cid.apps.googleusercontent.com"
    assert kwargs["client_secret"] == "drive-secret"


def test_set_video_private_clears_scheduled_publish():
    """Cancelling the schedule sends privacyStatus=private and publishAt=null."""
    from yt_pipeline.youtube_uploader import YouTubeAPIUploader

    fake_service = Mock()
    update_call = fake_service.videos.return_value.update.return_value
    update_call.execute.return_value = {
        "id": "Kk7tXiRKqOM",
        "status": {"privacyStatus": "private"},
    }
    list_call = fake_service.videos.return_value.list.return_value
    list_call.execute.return_value = {
        "items": [{"id": "Kk7tXiRKqOM", "status": {"privacyStatus": "private"}}]
    }

    uploader = YouTubeAPIUploader(PipelineConfig(), service=fake_service)
    result = uploader.set_video_private("Kk7tXiRKqOM")

    body = fake_service.videos.return_value.update.call_args.kwargs["body"]
    assert body == {
        "id": "Kk7tXiRKqOM",
        "status": {"privacyStatus": "private", "publishAt": None},
    }
    assert result["privacy_status"] == "private"
    assert result["scheduled"] is False


def test_set_video_private_rejects_bad_video_ids():
    from yt_pipeline.youtube_uploader import YouTubeAPIUploader

    uploader = YouTubeAPIUploader(PipelineConfig(), service=Mock())
    with pytest.raises(ValueError):
        uploader.set_video_private("bad id!; not-a-video")


def test_delete_video_removes_it_and_verifies_it_is_gone():
    """videos.delete runs, then a list call must show zero items."""
    from yt_pipeline.youtube_uploader import YouTubeAPIUploader

    fake_service = Mock()
    delete_call = fake_service.videos.return_value.delete.return_value
    delete_call.execute.return_value = ""
    list_call = fake_service.videos.return_value.list.return_value
    list_call.execute.return_value = {"items": []}

    uploader = YouTubeAPIUploader(PipelineConfig(), service=fake_service)
    result = uploader.delete_video("Kk7tXiRKqOM")

    assert fake_service.videos.return_value.delete.call_args.kwargs["id"] == "Kk7tXiRKqOM"
    assert result == {"video_id": "Kk7tXiRKqOM", "deleted": True, "verified_gone": True}


def test_delete_video_rejects_bad_video_ids():
    from yt_pipeline.youtube_uploader import YouTubeAPIUploader

    uploader = YouTubeAPIUploader(PipelineConfig(), service=Mock())
    with pytest.raises(ValueError):
        uploader.delete_video("../../etc/passwd")
