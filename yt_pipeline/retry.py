"""Retry with exponential backoff + jitter and API quota tracking."""

from __future__ import annotations

import random
import time
from dataclasses import dataclass
from typing import Callable, TypeVar

import requests
from google.auth.transport.requests import Request
from googleapiclient.errors import HttpError

from yt_pipeline.security import redact_secrets

T = TypeVar("T")

RETRYABLE_HTTP_CODES: frozenset[int] = frozenset({408, 500, 502, 503, 504})


def build_bounded_auth_request(timeout: int = 25) -> Request:
    """Return a google-auth Request whose token HTTP calls always enforce a bounded timeout.

    google-auth defaults to a 120s timeout, so a stalled token endpoint can hang a whole
    GitHub Actions job. Wrapping it keeps credential refreshes fast and predictable.
    """
    base_req = Request()
    bound = max(5, int(timeout))

    class _BoundedRequest(Request):
        def __call__(self, url, method="GET", body=None, headers=None, timeout=bound, **kwargs):
            return base_req(
                url,
                method=method,
                body=body,
                headers=headers,
                timeout=bound,
                **kwargs,
            )

    return _BoundedRequest()


class PipelineAPIError(RuntimeError):
    """Base error for external API calls."""


class QuotaExhaustedError(PipelineAPIError):
    """Raised when an API quota/rate-budget is exhausted (never blindly retried)."""


def extract_http_status(exc: BaseException) -> int | None:
    if isinstance(exc, HttpError):
        return getattr(exc.resp, "status", None)
    if isinstance(exc, requests.HTTPError) and exc.response is not None:
        return exc.response.status_code
    return None


def describe_error(exc: BaseException) -> str:
    """Short, single-line, secret-redacted exception description."""
    msg = redact_secrets(str(exc)).replace("\n", " ").strip()
    status = extract_http_status(exc)
    if status is not None:
        return f"HTTP {status}: {msg[:350]}"
    return f"{type(exc).__name__}: {msg[:350]}" if msg else type(exc).__name__


def retry_with_backoff(
    fn: Callable[[], T],
    *,
    label: str,
    max_attempts: int = 4,
    base_delay: float = 1.5,
    max_delay: float = 30.0,
    retry_codes: frozenset[int] = RETRYABLE_HTTP_CODES,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> T:
    """Execute fn() with capped exponential backoff + small jitter on transient failures.

    Note: HTTP 429 is intentionally NOT in default retry_codes so free-tier quota
    exhaustion fails fast rather than burning more quota.
    """
    last_exc: BaseException | None = None
    for attempt in range(1, max(1, max_attempts) + 1):
        try:
            return fn()
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            status = extract_http_status(exc)
            is_transient_network = isinstance(
                exc, (requests.ConnectionError, requests.Timeout, TimeoutError, ConnectionResetError)
            )
            is_retryable = (status in retry_codes) or is_transient_network
            if not is_retryable or attempt >= max_attempts:
                raise
            delay = min(max_delay, base_delay * (2 ** (attempt - 1)))
            jitter = random.uniform(0.0, min(0.5, delay * 0.2))
            wait_sec = delay + jitter
            print(
                f"  [retry] {label}: transient error ({describe_error(exc)}); "
                f"attempt {attempt}/{max_attempts}, waiting {wait_sec:.1f}s"
            )
            sleep_fn(wait_sec)
    assert last_exc is not None
    raise last_exc


@dataclass
class QuotaTracker:
    """Tracks API usage within a single pipeline run to respect free-tier quotas."""

    youtube_daily_limit: int = 10000
    youtube_upload_cost: int = 1600
    max_gemini_calls: int = 15
    youtube_units_used: int = 0
    gemini_calls_used: int = 0

    def can_consume_youtube_upload(self) -> bool:
        return (self.youtube_units_used + self.youtube_upload_cost) <= self.youtube_daily_limit

    def consume_youtube_upload(self) -> None:
        if not self.can_consume_youtube_upload():
            raise QuotaExhaustedError(
                f"YouTube API quota guard: {self.youtube_units_used}/{self.youtube_daily_limit} "
                f"units used; upload requires {self.youtube_upload_cost} units."
            )
        self.youtube_units_used += self.youtube_upload_cost

    def consume_youtube_units(self, units: int) -> None:
        self.youtube_units_used += max(0, units)

    def can_call_gemini(self) -> bool:
        return self.gemini_calls_used < self.max_gemini_calls

    def consume_gemini_call(self) -> None:
        if not self.can_call_gemini():
            raise QuotaExhaustedError(
                f"Gemini per-run call guard reached ({self.gemini_calls_used}/{self.max_gemini_calls}). "
                "Remaining Drive files will be processed on the next scheduled run."
            )
        self.gemini_calls_used += 1
