"""Verify *which* YouTube channel a refresh token actually uploads to.

The risk
--------
Multi-channel setups paste one refresh token per channel. A copy-paste slip --
or forgetting to add ``youtube_refresh_token`` for one channel -- means the run
silently uploads to the **wrong channel**. There is no undo for that: deleting a
video does not restore its watch time, and YouTube may flag the account.

The fix
-------
``channels.list?mine=true`` costs **1 quota unit** and returns the channel that
owns the token. Comparing it to the channel the user *intends* to target turns a
silent disaster into a loud, clearly-worded failure before any upload happens.

An optional ``youtube_channel_id`` field in ``CHANNELS_JSON`` pins the expected
channel. When it is absent we only *report* the resolved channel name, so
existing single-channel installs keep working unchanged.
"""

from __future__ import annotations

from dataclasses import dataclass

from yt_pipeline.config import PipelineConfig
from yt_pipeline.retry import build_bounded_auth_request, describe_error
from yt_pipeline.youtube_uploader import resolve_youtube_credentials

CHANNEL_INFO_URL = "https://www.googleapis.com/youtube/v3/channels"


class ChannelIdentityError(RuntimeError):
    """Raised when a token resolves to a channel the user did not intend to target."""


@dataclass(frozen=True)
class ChannelIdentity:
    """The YouTube channel owned by the current refresh token."""

    channel_id: str
    title: str
    custom_url: str = ""

    def label(self) -> str:
        handle = f" (@{self.custom_url})" if self.custom_url else ""
        return f"{self.title}{handle} [{self.channel_id}]"


def fetch_channel_identity(config: PipelineConfig, *, timeout: int = 20) -> ChannelIdentity:
    """Return the channel that ``config``'s OAuth token uploads to.

    Costs 1 quota unit. Raises on network/auth problems; callers decide whether
    that is fatal (live runs) or merely a warning (dry runs / doctor).
    """
    import requests

    creds = resolve_youtube_credentials(config, timeout=timeout)
    creds.refresh(build_bounded_auth_request(timeout=timeout))
    token = getattr(creds, "token", "")
    if not token:
        raise ChannelIdentityError("Could not obtain an access token for the YouTube channel check.")

    resp = requests.get(
        CHANNEL_INFO_URL,
        headers={"Authorization": f"Bearer {token}"},
        params={"part": "snippet", "mine": "true"},
        timeout=timeout,
    )
    if resp.status_code >= 400:
        raise ChannelIdentityError(
            f"YouTube channel lookup failed (HTTP {resp.status_code}): {resp.text[:200]}"
        )

    items = (resp.json() or {}).get("items") or []
    if not items:
        # A token minted for a Google account without a YouTube channel.
        raise ChannelIdentityError(
            "This OAuth token has no YouTube channel attached. Authorize while signed in "
            "to the Google account that owns the intended YouTube channel."
        )

    snippet = items[0].get("snippet") or {}
    return ChannelIdentity(
        channel_id=str(items[0].get("id") or ""),
        title=str(snippet.get("title") or ""),
        custom_url=str(snippet.get("customUrl") or ""),
    )


def verify_channel_identity(
    config: PipelineConfig,
    *,
    expected_channel_id: str = "",
    timeout: int = 20,
) -> tuple[bool, ChannelIdentity | str]:
    """Check the token against ``expected_channel_id`` when one is configured.

    Returns ``(ok, identity_or_error_message)`` and never raises, so the caller
    can choose to warn (dry run) or abort (live run).
    """
    try:
        identity = fetch_channel_identity(config, timeout=timeout)
    except Exception as exc:  # noqa: BLE001
        return False, describe_error(exc)

    expected = expected_channel_id.strip()
    if not expected:
        # Nothing pinned: reporting the name is still valuable ("am I about to
        # upload to the right channel?"), but never a failure.
        return True, identity

    if identity.channel_id != expected:
        return False, (
            f"WRONG CHANNEL: this token uploads to '{identity.label()}' but "
            f"CHANNELS_JSON expects channel id {expected}. Upload aborted before "
            "anything was published. Fix the youtube_refresh_token for this channel."
        )
    return True, identity


def describe_identity_for_logs(identity: ChannelIdentity | str) -> str:
    """Small helper so call sites do not repeat the isinstance dance."""
    if isinstance(identity, ChannelIdentity):
        return identity.label()
    return str(identity)
