"""Google Drive v3 folder watcher, chunked downloader, and optional folder organizer."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from google.oauth2 import service_account
from google.oauth2.credentials import Credentials as UserCredentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload

from yt_pipeline.config import PipelineConfig
from yt_pipeline.models import DriveVideo
from yt_pipeline.retry import (
    build_bounded_auth_request,
    describe_error,
    retry_with_backoff,
)
from yt_pipeline.security import (
    extract_oauth_fields,
    parse_json_secret,
    validate_service_account_shape,
)

DRIVE_SCOPES: tuple[str, ...] = ("https://www.googleapis.com/auth/drive",)
VIDEO_EXTENSIONS: frozenset[str] = frozenset({".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v"})
TEXT_EXTENSIONS: frozenset[str] = frozenset({".txt", ".md", ".text"})
IMAGE_EXTENSIONS: frozenset[str] = frozenset({".jpg", ".jpeg", ".png", ".webp"})


class DriveProviderProtocol(Protocol):
    """Interface implemented by GoogleDriveClient and MockDriveProvider."""

    def list_videos(self) -> list[DriveVideo]: ...

    def list_text_files(self) -> list[DriveVideo]: ...

    def list_image_files(self) -> list[DriveVideo]: ...

    def download_video(self, video: DriveVideo, dest_path: Path) -> Path: ...

    def move_video(self, file_id: str, dest_folder_id: str) -> None: ...


def _read_service_account_json(config: PipelineConfig) -> str:
    raw_sa = config.google_service_account_json.strip()
    if not raw_sa and config.google_service_account_file:
        sa_path = Path(config.google_service_account_file)
        if sa_path.exists():
            raw_sa = sa_path.read_text(encoding="utf-8").strip()
    return raw_sa


def _read_oauth_payload(config: PipelineConfig) -> dict | None:
    raw_oauth = config.youtube_oauth_json.strip()
    if not raw_oauth and config.youtube_oauth_file:
        oauth_path = Path(config.youtube_oauth_file)
        if oauth_path.exists():
            raw_oauth = oauth_path.read_text(encoding="utf-8").strip()
    return parse_json_secret(raw_oauth, "YOUTUBE_OAUTH_JSON") if raw_oauth else None


def _drive_oauth_overrides(config: PipelineConfig) -> tuple[str, str, str]:
    """OAuth triple used for Drive authentication.

    A dedicated Drive token (``google_drive_refresh_token``) wins when present:
    the Drive folder may live on a different Google account than the YouTube
    channel. The OAuth client pair falls back to the YouTube client, because
    both tokens are usually minted from the same GCP OAuth client.
    """
    client_id = config.google_drive_client_id.strip() or config.youtube_client_id
    client_secret = config.google_drive_client_secret.strip() or config.youtube_client_secret
    refresh_token = config.google_drive_refresh_token.strip() or config.youtube_refresh_token
    return client_id, client_secret, refresh_token


def _has_oauth_credentials(config: PipelineConfig) -> bool:
    drive_client_id, drive_client_secret, drive_refresh_token = _drive_oauth_overrides(config)
    fields = extract_oauth_fields(
        _read_oauth_payload(config),
        client_id_override=drive_client_id,
        client_secret_override=drive_client_secret,
        refresh_token_override=drive_refresh_token,
    )
    return bool(
        fields.get("refresh_token") and fields.get("client_id") and fields.get("client_secret")
    )


def _build_service_account_credentials(raw_sa: str):
    payload = parse_json_secret(raw_sa, "GOOGLE_SERVICE_ACCOUNT_JSON")
    ok, msg = validate_service_account_shape(payload)
    if not ok:
        raise ValueError(f"Invalid Google Service Account JSON: {msg}")
    return service_account.Credentials.from_service_account_info(
        payload, scopes=list(DRIVE_SCOPES)
    )


def _build_oauth_credentials(config: PipelineConfig):
    drive_client_id, drive_client_secret, drive_refresh_token = _drive_oauth_overrides(config)
    fields = extract_oauth_fields(
        _read_oauth_payload(config),
        client_id_override=drive_client_id,
        client_secret_override=drive_client_secret,
        refresh_token_override=drive_refresh_token,
    )
    if not (
        fields.get("refresh_token") and fields.get("client_id") and fields.get("client_secret")
    ):
        return None
    # NOTE: deliberately no ``scopes=`` here. google-auth puts those scopes into the
    # refresh_token grant, and Google answers ``invalid_scope`` when the minted token
    # does not carry them (e.g. YouTube-only token). The access token inherits whatever
    # scopes the refresh token already has, so we simply leave it unset.
    creds = UserCredentials(
        token=fields.get("token"),
        refresh_token=fields["refresh_token"],
        token_uri=fields.get("token_uri") or "https://oauth2.googleapis.com/token",
        client_id=fields["client_id"],
        client_secret=fields["client_secret"],
    )
    try:
        retry_with_backoff(
            lambda: creds.refresh(build_bounded_auth_request(timeout=25)),
            label="drive oauth token refresh",
            max_attempts=2,
        )
    except Exception as exc:  # noqa: BLE001
        friendly = _describe_drive_error(exc)
        if friendly is not None:
            raise friendly from exc
        raise
    return creds


def load_drive_credentials(config: PipelineConfig):
    """Build Google Drive credentials.

    Order of preference:
    1. Service Account JSON, if it actually authenticates.
    2. User OAuth (YouTube client ID/secret + refresh token) that also carries the Drive scope.

    Service Account takes priority, but if it is deleted/revoked (``invalid_grant:
    account not found``) we transparently fall back to the OAuth token so a stale
    leftover secret never blocks the whole run.
    """
    raw_sa = _read_service_account_json(config)
    oauth_available = _has_oauth_credentials(config)

    if raw_sa:
        try:
            creds = _build_service_account_credentials(raw_sa)
            # Prove the key still works (deleted keys only fail on the network call).
            creds.refresh(build_bounded_auth_request(timeout=20))
            return creds
        except ValueError:
            raise  # structurally invalid JSON must always be surfaced to the user
        except Exception as exc:  # noqa: BLE001
            if not oauth_available:
                raise (_describe_drive_error(exc) or exc) from exc
            print(
                "  [WARN] Service Account auth failed "
                f"({describe_error(exc)}); falling back to YouTube OAuth credentials for Drive.",
                flush=True,
            )

    if oauth_available:
        return _build_oauth_credentials(config)

    raise RuntimeError(
        "No Google Drive credentials configured. Set GOOGLE_SERVICE_ACCOUNT_JSON (Service Account JSON) "
        "OR provide OAuth credentials (YOUTUBE_CLIENT_ID / YOUTUBE_CLIENT_SECRET / "
        "YOUTUBE_REFRESH_TOKEN, or a dedicated GOOGLE_DRIVE_REFRESH_TOKEN) whose refresh token was minted with the Drive scope "
        "(https://www.googleapis.com/auth/drive). See docs/MOBILE_SETUP_CHECKLIST.md."
    )


def _describe_drive_error(exc: Exception) -> RuntimeError | None:
    """Return a mobile-friendly RuntimeError for known Google Service Account auth failures."""
    text = str(exc).lower()
    if "account not found" in text:
        return RuntimeError(
            "Google Drive Service Account authentication failed ('Invalid grant: account not found'). "
            "The Service Account inside GOOGLE_SERVICE_ACCOUNT_JSON / GOOGLE_CREDENTIALS_JSON was "
            "deleted or its Google Cloud project was removed. Create a new Service Account JSON key "
            "in Google Cloud Console, update the GitHub Secret, and share your Drive folder with its "
            "client_email (Editor). See docs/MOBILE_SETUP_CHECKLIST.md."
        )
    if "unauthorized_client" in text:
        return RuntimeError(
            "Google Drive auth failed with 'unauthorized_client': the refresh token does not belong to "
            "the OAuth Client ID configured in YOUTUBE_CLIENT_ID, or that OAuth client was deleted/"
            "recreated. Fix from your phone: open https://developers.google.com/oauthplayground -> gear "
            "icon -> tick 'Use your own OAuth credentials' -> paste the EXACT Client ID + Client Secret "
            "saved in GitHub -> Step 1 paste BOTH scopes https://www.googleapis.com/auth/youtube.upload "
            "and https://www.googleapis.com/auth/drive -> Authorize APIs with the same Google account -> "
            "Exchange authorization code for tokens -> update YOUTUBE_REFRESH_TOKEN (or GOOGLE_DRIVE_REFRESH_TOKEN). "
            "See docs/MOBILE_SETUP_CHECKLIST.md."
        )
    if "file not found" in text or "404" in text:
        # Google's message echoes the ID it was given, so we can spot a truncated/typo ID.
        import re as _re

        m = _re.search(r"file not found:?\s+([^\s.\]]+)", str(exc), _re.IGNORECASE)
        shown = (m.group(1) if m else "").strip()
        detail = (
            f" The Drive API echoed the ID as '{shown}' ({len(shown)} characters)." if shown else ""
        )
        return RuntimeError(
            "Google Drive folder not found (HTTP 404). Two possible causes:" + detail +
            " (1) GOOGLE_DRIVE_FOLDER_ID is wrong or truncated — Drive folder IDs are usually 20-45 "
            "characters and often start with '1-' or '1'. Re-copy it from your phone: open the folder in "
            "the Google Drive app -> 3 dots -> Copy link -> the ID is the part right after /folders/ "
            "and before '?'. (2) The folder exists but is not shared with the Google account/token in "
            "use — share it as Editor with that account. See docs/MOBILE_SETUP_CHECKLIST.md."
        )
    if "invalid_scope" in text or "insufficient" in text or ("scope" in text and "drive" in text):
        return RuntimeError(
            "Google Drive permission missing: the refresh token does not include the Drive scope. "
            "Fix (2 minutes, phone only): open https://developers.google.com/oauthplayground -> gear icon "
            "-> tick 'Use your own OAuth credentials' -> paste your Client ID + Secret -> in Step 1 paste "
            "BOTH scopes: https://www.googleapis.com/auth/drive AND "
            "https://www.googleapis.com/auth/youtube.upload -> Authorize APIs -> Exchange authorization code "
            "for tokens -> copy the new 1// refresh token into the GOOGLE_DRIVE_REFRESH_TOKEN (or YOUTUBE_REFRESH_TOKEN) GitHub secret. "
            "See docs/MOBILE_SETUP_CHECKLIST.md."
        )
    return None


class GoogleDriveClient:
    """Watches a designated Google Drive folder and streams video files safely."""

    def __init__(self, config: PipelineConfig, service=None) -> None:
        self.config = config
        if not config.drive_folder_id:
            raise ValueError(
                "GOOGLE_DRIVE_FOLDER_ID is not set. Configure it in GitHub Secrets or Variables."
            )
        if service is None:
            creds = load_drive_credentials(config)
            service = build("drive", "v3", credentials=creds, cache_discovery=False)
        self.service = service

    def verify_folder_access(self, folder_id: str | None = None) -> dict:
        target = folder_id or self.config.drive_folder_id
        try:
            return retry_with_backoff(
                lambda: self.service.files()
                .get(
                    fileId=target,
                    fields="id, name, mimeType, capabilities(canListChildren, canAddChildren)",
                    supportsAllDrives=True,
                )
                .execute(),
                label=f"drive folder check ({target[:8]}...)",
            )
        except Exception as exc:  # noqa: BLE001
            friendly = _describe_drive_error(exc)
            if friendly is not None:
                raise friendly from exc
            raise

    def list_videos(self) -> list[DriveVideo]:
        query = (
            f"'{self.config.drive_folder_id}' in parents "
            "and trashed = false "
            "and mimeType != 'application/vnd.google-apps.folder'"
        )
        videos: list[DriveVideo] = []
        page_token: str | None = None
        while True:
            try:
                resp = retry_with_backoff(
                    lambda tok=page_token: self.service.files()
                    .list(
                        q=query,
                        pageSize=100,
                        orderBy="createdTime asc",
                        fields=(
                            "nextPageToken, "
                            "files(id, name, mimeType, size, createdTime, modifiedTime, md5Checksum)"
                        ),
                        pageToken=tok,
                        supportsAllDrives=True,
                        includeItemsFromAllDrives=True,
                    )
                    .execute(),
                    label="drive list folder videos",
                )
            except Exception as exc:  # noqa: BLE001
                friendly = _describe_drive_error(exc)
                if friendly is not None:
                    raise friendly from exc
                raise
            for item in resp.get("files") or []:
                name = str(item.get("name") or "")
                mime = str(item.get("mimeType") or "")
                ext = Path(name).suffix.lower()
                if not (mime.startswith("video/") or ext in VIDEO_EXTENSIONS):
                    continue
                try:
                    size_bytes = int(item.get("size") or 0)
                except (TypeError, ValueError):
                    size_bytes = 0
                videos.append(
                    DriveVideo(
                        file_id=str(item["id"]),
                        name=name,
                        mime_type=mime or "video/mp4",
                        size_bytes=size_bytes,
                        created_time=str(item.get("createdTime") or ""),
                        modified_time=str(item.get("modifiedTime") or ""),
                        md5_checksum=str(item.get("md5Checksum") or ""),
                    )
                )
            page_token = resp.get("nextPageToken")
            if not page_token:
                break
        return videos

    def list_text_files(self) -> list[DriveVideo]:
        """List sidecar description/text files (packs) in the inbox folder.

        Same listing call as list_videos, filtered to plain-text documents so
        they can be matched to their videos by filename stem.
        """
        service = self._service()
        texts: list[DriveVideo] = []
        page_token: str | None = None
        while True:
            resp = (
                service.files()
                .list(
                    q=f"'{self.config.drive_folder_id}' in parents and trashed = false"
                    " and mimeType != 'application/vnd.google-apps.folder'",
                    spaces="drive",
                    fields="nextPageToken, files(id, name, mimeType, size, createdTime, modifiedTime, md5Checksum)",
                    pageSize=100,
                    pageToken=page_token,
                )
                .execute()
            )
            for item in resp.get("files") or []:
                name = str(item.get("name") or "")
                mime = str(item.get("mimeType") or "")
                ext = Path(name).suffix.lower()
                if not (mime.startswith("text/") or ext in TEXT_EXTENSIONS):
                    continue
                texts.append(
                    DriveVideo(
                        file_id=str(item["id"]),
                        name=name,
                        mime_type=mime or "text/plain",
                        size_bytes=int(item.get("size") or 0),
                        created_time=str(item.get("createdTime") or ""),
                        modified_time=str(item.get("modifiedTime") or ""),
                        md5_checksum=str(item.get("md5Checksum") or ""),
                    )
                )
            page_token = resp.get("nextPageToken")
            if not page_token:
                break
        return texts

    def list_image_files(self) -> list[DriveVideo]:
        """List thumbnail image files shipped next to their videos."""
        service = self._service()
        images: list[DriveVideo] = []
        page_token: str | None = None
        while True:
            resp = (
                service.files()
                .list(
                    q=f"'{self.config.drive_folder_id}' in parents and trashed = false"
                    " and mimeType != 'application/vnd.google-apps.folder'",
                    spaces="drive",
                    fields="nextPageToken, files(id, name, mimeType, size, createdTime, modifiedTime, md5Checksum)",
                    pageSize=100,
                    pageToken=page_token,
                )
                .execute()
            )
            for item in resp.get("files") or []:
                name = str(item.get("name") or "")
                mime = str(item.get("mimeType") or "")
                ext = Path(name).suffix.lower()
                if not (mime.startswith("image/") or ext in IMAGE_EXTENSIONS):
                    continue
                images.append(
                    DriveVideo(
                        file_id=str(item["id"]),
                        name=name,
                        mime_type=mime or "image/jpeg",
                        size_bytes=int(item.get("size") or 0),
                        created_time=str(item.get("createdTime") or ""),
                        modified_time=str(item.get("modifiedTime") or ""),
                        md5_checksum=str(item.get("md5Checksum") or ""),
                    )
                )
            page_token = resp.get("nextPageToken")
            if not page_token:
                break
        return images

    def download_video(self, video: DriveVideo, dest_path: Path) -> Path:
        """Download one Drive file to dest_path."""
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        request = self.service.files().get_media(fileId=video.file_id, supportsAllDrives=True)
        with dest_path.open("wb") as fh:
            downloader = MediaIoBaseDownload(fh, request, chunksize=8 * 1024 * 1024)
            done = False
            while not done:
                status, done = retry_with_backoff(
                    downloader.next_chunk,
                    label=f"drive download chunk ({video.name})",
                    max_attempts=4,
                    base_delay=2.0,
                )
                if status and int(status.progress() * 100) in {25, 50, 75, 100}:
                    print(f"    [drive] download {int(status.progress() * 100)}%")
        return dest_path

    def move_video(self, file_id: str, dest_folder_id: str) -> None:
        if not dest_folder_id:
            return
        retry_with_backoff(
            lambda: self.service.files()
            .update(
                fileId=file_id,
                addParents=dest_folder_id,
                removeParents=self.config.drive_folder_id,
                fields="id, parents",
                supportsAllDrives=True,
            )
            .execute(),
            label="drive move file",
        )
