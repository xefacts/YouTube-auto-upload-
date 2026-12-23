"""YouTube Data API v3 resumable uploader with OAuth diagnostics and quota guard."""

from __future__ import annotations

import re
import time
from pathlib import Path
from typing import Any, Protocol

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials as UserCredentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

from yt_pipeline.config import PipelineConfig
from yt_pipeline.models import SEOMetadata
from yt_pipeline.retry import (
    RETRYABLE_HTTP_CODES,
    QuotaExhaustedError,
    QuotaTracker,
    describe_error,
    retry_with_backoff,
)
from yt_pipeline.security import (
    diagnose_youtube_oauth_shape,
    extract_oauth_fields,
    fingerprint,
    parse_json_secret,
)

YOUTUBE_UPLOAD_SCOPES: tuple[str, ...] = ("https://www.googleapis.com/auth/youtube.upload",)

INVALID_GRANT_GUIDE = (
    "Google returned invalid_grant. Common fixes (no PC needed): "
    "(1) Ensure the refresh token was minted with the EXACT same OAuth Client ID & Secret "
    "(in OAuth 2.0 Playground, open the gear icon and check 'Use your own OAuth credentials' BEFORE authorizing); "
    "(2) If your Google Cloud OAuth Consent Screen is in 'Testing' status, refresh tokens expire after 7 days — "
    "publish the consent screen to 'Production' or re-mint the refresh token; "
    "(3) Verify the token was not revoked at https://myaccount.google.com/permissions."
)


class YouTubeUploaderProtocol(Protocol):
    """Interface implemented by YouTubeAPIUploader and DryRun/Mock uploaders."""

    def upload(
        self,
        *,
        video_path: Path,
        seo: SEOMetadata,
        privacy_status: str,
        publish_at_rfc3339: str = "",
        made_for_kids: bool = False,
    ) -> str: ...


def build_youtube_upload_body(
    *,
    seo: SEOMetadata,
    privacy_status: str,
    publish_at_rfc3339: str = "",
    made_for_kids: bool = False,
) -> dict[str, Any]:
    """Build a compliant YouTube Data API v3 videos.insert snippet + status payload."""
    effective_privacy = privacy_status.strip().lower()
    if publish_at_rfc3339:
        # YouTube Data API requires privacyStatus='private' whenever publishAt is set
        effective_privacy = "private"

    status_block: dict[str, Any] = {
        "privacyStatus": effective_privacy,
        "selfDeclaredMadeForKids": bool(made_for_kids),
    }
    if publish_at_rfc3339:
        status_block["publishAt"] = publish_at_rfc3339

    return {
        "snippet": {
            "title": seo.title[:100],
            "description": seo.description[:5000],
            "tags": list(seo.tags),
            "categoryId": str(seo.category_id or "27"),
            "defaultLanguage": seo.language or "en",
            "defaultAudioLanguage": seo.language or "en",
        },
        "status": status_block,
    }


def load_youtube_oauth_payload(config: PipelineConfig) -> dict[str, Any] | None:
    raw = config.youtube_oauth_json.strip()
    if raw:
        return parse_json_secret(raw, "YOUTUBE_OAUTH_JSON")
    if config.youtube_oauth_file:
        path = Path(config.youtube_oauth_file)
        if path.exists():
            return parse_json_secret(path.read_text(encoding="utf-8"), str(path))
    return None


def build_bounded_auth_request(timeout: int = 25) -> Request:
    """Backwards-compatible re-export; implemented in yt_pipeline.retry."""
    from yt_pipeline.retry import build_bounded_auth_request as _impl

    return _impl(timeout)


def resolve_youtube_credentials(config: PipelineConfig, *, timeout: int = 25) -> UserCredentials:
    """Resolve and refresh YouTube OAuth 2.0 user credentials with clear error diagnosis."""
    payload = load_youtube_oauth_payload(config)
    usable, msg = diagnose_youtube_oauth_shape(
        payload,
        client_id_override=config.youtube_client_id,
        client_secret_override=config.youtube_client_secret,
        refresh_token_override=config.youtube_refresh_token,
        live_required=True,
    )
    if not usable:
        raise RuntimeError(msg)

    fields = extract_oauth_fields(
        payload,
        client_id_override=config.youtube_client_id,
        client_secret_override=config.youtube_client_secret,
        refresh_token_override=config.youtube_refresh_token,
    )
    # NOTE: no forced scopes. Google rejects the refresh grant with 'invalid_scope' /
    # 'unauthorized_client' when the token was minted for a different scope set.
    creds = UserCredentials(
        token=fields.get("token"),
        refresh_token=fields.get("refresh_token"),
        token_uri=fields.get("token_uri") or "https://oauth2.googleapis.com/token",
        client_id=fields.get("client_id"),
        client_secret=fields.get("client_secret"),
    )
    if not creds.token or creds.expired:
        if not creds.refresh_token:
            raise RuntimeError("YouTube access token is expired and no refresh_token is configured.")
        try:
            auth_req = build_bounded_auth_request(timeout=timeout)
            retry_with_backoff(
                lambda: creds.refresh(auth_req),
                label="youtube oauth refresh",
                max_attempts=2,
            )
        except Exception as exc:  # noqa: BLE001
            detail = describe_error(exc)
            low = str(exc).lower()
            if "invalid_grant" in low:
                hint = f" {INVALID_GRANT_GUIDE}"
            elif "unauthorized_client" in low:
                hint = (
                    " Google returned unauthorized_client: this refresh token does NOT belong to the "
                    "OAuth Client ID in YOUTUBE_CLIENT_ID (or that Client ID was deleted/recreated). "
                    "Fix from your phone: open https://developers.google.com/oauthplayground -> gear icon "
                    "-> tick 'Use your own OAuth credentials' -> paste the EXACT Client ID + Client Secret "
                    "that are saved in GitHub -> in Step 1 paste BOTH scopes "
                    "https://www.googleapis.com/auth/youtube.upload and "
                    "https://www.googleapis.com/auth/drive -> Authorize APIs with the SAME Google account "
                    "-> Exchange authorization code for tokens -> copy the new 1// token into "
                    "YOUTUBE_REFRESH_TOKEN."
                )
            elif "invalid_scope" in low:
                hint = (
                    " Google returned invalid_scope: the refresh token lacks a required scope. Re-mint it "
                    "in OAuth Playground with BOTH https://www.googleapis.com/auth/youtube.upload and "
                    "https://www.googleapis.com/auth/drive."
                )
            else:
                hint = ""
            raise RuntimeError(
                f"YouTube OAuth refresh failed ({detail}; "
                f"client_id=fp:{fingerprint(str(fields.get('client_id', '')))}, "
                f"refresh_token=fp:{fingerprint(str(fields.get('refresh_token', '')))}).{hint}"
            ) from None
    return creds


class YouTubeAPIUploader:
    """Production resumable uploader for YouTube Data API v3."""

    def __init__(
        self,
        config: PipelineConfig,
        *,
        quota_tracker: QuotaTracker | None = None,
        service=None,
        sleep_fn=time.sleep,
    ) -> None:
        self.config = config
        self.quota_tracker = quota_tracker or QuotaTracker(
            youtube_daily_limit=config.youtube_daily_quota_limit,
            youtube_upload_cost=config.youtube_upload_quota_cost,
        )
        self._sleep = sleep_fn
        if service is None:
            creds = resolve_youtube_credentials(config)
            service = build("youtube", "v3", credentials=creds, cache_discovery=False)
        self.service = service

    def set_video_private(self, video_id: str) -> dict[str, Any]:
        """Cancel scheduled publishing for one video and keep it private.

        A scheduled video auto-publishes at ``publishAt`` even after the upload
        run has finished, so "keep it private" requires an active videos.update
        that clears the schedule. In the Data API an explicit ``null`` clears an
        optional field; the follow-up list call verifies the result.
        """
        if not re.fullmatch(r"[A-Za-z0-9_-]{6,24}", video_id or ""):
            raise ValueError(f"Invalid YouTube video id: {video_id!r}")

        response = (
            self.service.videos()
            .update(
                part="status",
                body={
                    "id": video_id,
                    "status": {"privacyStatus": "private", "publishAt": None},
                },
            )
            .execute()
        )
        listed = self.service.videos().list(part="status", id=video_id).execute()
        items = listed.get("items") or []
        status = (items[0].get("status") if items else {}) or {}
        merged = {**(response.get("status") or {}), **status}
        return {
            "video_id": video_id,
            "privacy_status": str(merged.get("privacyStatus") or ""),
            "publish_at": str(merged.get("publishAt") or ""),
            "scheduled": bool(merged.get("publishAt")),
        }

    def delete_video(self, video_id: str) -> dict[str, Any]:
        """Permanently delete one uploaded video. Irreversible.

        videos.delete needs the youtube.force-ssl scope (the upload-only
        scope is not enough). The follow-up list call verifies the video is
        really gone instead of trusting the 204 response.
        """
        if not re.fullmatch(r"[A-Za-z0-9_-]{6,24}", video_id or ""):
            raise ValueError(f"Invalid YouTube video id: {video_id!r}")

        self.service.videos().delete(id=video_id).execute()
        listed = self.service.videos().list(part="status", id=video_id).execute()
        gone = not (listed.get("items") or [])
        return {
            "video_id": video_id,
            "deleted": True,
            "verified_gone": gone,
        }

    def set_thumbnail(self, video_id: str, image_path: Path) -> dict[str, Any]:
        """Upload a custom thumbnail for a video (thumbnails.set).

        Covered by the youtube.upload scope used for videos.insert, so no
        extra consent is needed.
        """
        if not re.fullmatch(r"[A-Za-z0-9_-]{6,24}", video_id or ""):
            raise ValueError(f"Invalid YouTube video id: {video_id!r}")
        if not Path(image_path).is_file():
            raise FileNotFoundError(f"Thumbnail image not found: {image_path}")
        media = MediaFileUpload(str(image_path), mimetype="image/jpeg", resumable=False)
        self.service.thumbnails().set(videoId=video_id, media_body=media).execute()
        return {"video_id": video_id, "thumbnail_set": True}

    def upload(
        self,
        *,
        video_path: Path,
        seo: SEOMetadata,
        privacy_status: str,
        publish_at_rfc3339: str = "",
        made_for_kids: bool = False,
    ) -> str:
        if not video_path.exists():
            raise FileNotFoundError(f"Cannot upload missing video file: {video_path}")

        # Enforce daily YouTube Data API v3 quota guard BEFORE starting upload
        self.quota_tracker.consume_youtube_upload()

        body = build_youtube_upload_body(
            seo=seo,
            privacy_status=privacy_status,
            publish_at_rfc3339=publish_at_rfc3339,
            made_for_kids=made_for_kids,
        )
        media = MediaFileUpload(str(video_path), chunksize=8 * 1024 * 1024, resumable=True)
        request = self.service.videos().insert(part="snippet,status", body=body, media_body=media)

        response = None
        retries = 0
        while response is None:
            try:
                status, response = request.next_chunk()
            except HttpError as exc:
                code = getattr(exc.resp, "status", None)
                if code == 403 and "quotaExceeded" in str(exc):
                    raise QuotaExhaustedError(
                        "YouTube Data API v3 daily quota exceeded (HTTP 403 quotaExceeded)."
                    ) from None
                if code in RETRYABLE_HTTP_CODES and retries < 5:
                    retries += 1
                    delay = min(30.0, 2.0 ** retries)
                    print(
                        f"    [youtube] transient upload error ({describe_error(exc)}); "
                        f"retry {retries}/5 in {delay:.0f}s"
                    )
                    self._sleep(delay)
                    continue
                raise
            if status:
                pct = int(status.progress() * 100)
                if pct in {25, 50, 75, 100}:
                    print(f"    [youtube] upload progress {pct}%")

        video_id = str((response or {}).get("id") or "").strip()
        if not video_id:
            raise RuntimeError("YouTube API returned an upload response without a video ID.")
        return video_id
