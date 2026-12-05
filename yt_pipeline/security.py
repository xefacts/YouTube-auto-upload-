"""Public-repo security hygiene: secret redaction, credential diagnostics, and safe CI logging."""

from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any, Iterable, Mapping

SECRET_ENV_NAMES: tuple[str, ...] = (
    "GEMINI_API_KEY",
    "GOOGLE_SERVICE_ACCOUNT_JSON",
    "GOOGLE_CREDENTIALS_JSON",
    "YOUTUBE_OAUTH_JSON",
    "YOUTUBE_TOKEN_JSON",
    "YOUTUBE_CLIENT_ID",
    "YOUTUBE_CLIENT_SECRET",
    "YOUTUBE_REFRESH_TOKEN",
    "YOUTUBE_ACCESS_TOKEN",
    "GH_TOKEN",
    "GITHUB_TOKEN",
)

# Regex patterns that catch leaked Google/OAuth secrets even when not present in env
_SECRET_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"AIza[0-9A-Za-z\-_]{20,}"),
    re.compile(r"ya29\.[0-9A-Za-z\-_.]{20,}"),
    re.compile(r"1//[0-9A-Za-z\-_.]{20,}"),
    re.compile(r"GOCSPX-[0-9A-Za-z\-_]{16,}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----"),
)


SENSITIVE_JSON_KEYS: frozenset[str] = frozenset(
    {
        "private_key",
        "private_key_id",
        "client_secret",
        "refresh_token",
        "access_token",
        "token",
        "api_key",
        "apikey",
        "secret",
        "password",
    }
)


def _iter_sensitive_json_strings(node: Any) -> Iterable[str]:
    if isinstance(node, dict):
        for key, val in node.items():
            low = str(key).lower()
            if isinstance(val, str) and len(val) >= 8 and (
                low in SENSITIVE_JSON_KEYS or "secret" in low or "token" in low or "key" in low
            ):
                yield val
            elif isinstance(val, (dict, list, tuple)):
                yield from _iter_sensitive_json_strings(val)
    elif isinstance(node, (list, tuple)):
        for val in node:
            yield from _iter_sensitive_json_strings(val)


def collect_known_secrets(
    env: Mapping[str, str] | None = None,
    extra_secrets: Iterable[str] = (),
) -> list[str]:
    """Gather all literal secret strings currently loaded so they can be redacted."""
    source = os.environ if env is None else env
    values: set[str] = set()
    for name in SECRET_ENV_NAMES:
        val = (source.get(name) or "").strip()
        if len(val) >= 8:
            values.add(val)
            try:
                parsed = json.loads(val)
            except (json.JSONDecodeError, TypeError):
                parsed = None
            if parsed is not None:
                values.update(_iter_sensitive_json_strings(parsed))
    for item in extra_secrets:
        if item and len(item) >= 8:
            values.add(item)
    return sorted(values, key=len, reverse=True)


def redact_secrets(
    text: Any,
    *,
    env: Mapping[str, str] | None = None,
    extra_secrets: Iterable[str] = (),
) -> str:
    """Replace any known secret values or credential patterns with [REDACTED]."""
    out = str(text)
    for secret in collect_known_secrets(env=env, extra_secrets=extra_secrets):
        out = out.replace(secret, "[REDACTED]")
    for pattern in _SECRET_PATTERNS:
        out = pattern.sub("[REDACTED]", out)
    return out


def fingerprint(value: str) -> str:
    """Non-reversible 12-char SHA-256 fingerprint for safe secret verification in CI logs."""
    cleaned = (value or "").strip()
    if not cleaned:
        return "empty"
    return hashlib.sha256(cleaned.encode("utf-8", "replace")).hexdigest()[:12]


def key_paths(node: Any, prefix: str = "") -> list[str]:
    """Return JSON field names only (never values) for safe credential debugging."""
    paths: list[str] = []
    if isinstance(node, dict):
        for k, v in node.items():
            path = f"{prefix}.{k}" if prefix else str(k)
            paths.append(path)
            paths.extend(key_paths(v, path))
    elif isinstance(node, (list, tuple)):
        for item in node:
            paths.extend(key_paths(item, f"{prefix}[]"))
    return paths


def parse_json_secret(raw: str, label: str) -> dict[str, Any]:
    """Parse a JSON credential blob without exposing secret values on syntax errors."""
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"{label} is not valid JSON ({exc.msg} at char {exc.pos}).") from None
    if not isinstance(parsed, dict):
        raise ValueError(f"{label} must be a JSON object, got {type(parsed).__name__}.")
    return parsed


def emit_annotation(level: str, title: str, message: str) -> None:
    """Emit a redacted GitHub Actions workflow annotation (or plain log outside CI)."""
    safe = redact_secrets(message)
    if os.getenv("GITHUB_ACTIONS") == "true" and os.getenv("PIPELINE_QUIET_ANNOTATIONS") != "1":
        escaped = safe.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
        print(f"::{level} title={title}::{escaped}")
    else:
        print(f"[{level.upper()}] {title}: {safe}")


def write_step_summary(markdown: str) -> None:
    """Append redacted Markdown summary to GITHUB_STEP_SUMMARY when running in GitHub Actions."""
    summary_path = os.getenv("GITHUB_STEP_SUMMARY", "").strip()
    if not summary_path:
        return
    safe_md = redact_secrets(markdown)
    with Path(summary_path).open("a", encoding="utf-8") as fh:
        fh.write(safe_md.rstrip() + "\n\n")


def validate_service_account_shape(payload: dict[str, Any]) -> tuple[bool, str]:
    """Offline structural check for Google Service Account JSON (never logs private keys)."""
    kind = str(payload.get("type", "")).strip()
    if kind != "service_account":
        return False, f"Expected type='service_account', found type={kind!r}."
    required = {"client_email", "private_key", "token_uri"}
    missing = sorted(required - set(payload.keys()))
    if missing:
        return False, f"Service account JSON missing required fields: {', '.join(missing)}."
    email = str(payload.get("client_email", ""))
    masked = f"{email[:3]}***@{email.split('@', 1)[1]}" if "@" in email else "(invalid email)"
    return True, f"Valid service account (project={payload.get('project_id', '?')}, email={masked})"


def extract_oauth_fields(
    payload: dict[str, Any] | None,
    *,
    client_id_override: str = "",
    client_secret_override: str = "",
    refresh_token_override: str = "",
) -> dict[str, Any]:
    """Extract OAuth fields from authorized-user JSON, nested installed/web JSON, or split secrets."""
    aliases: dict[str, tuple[str, ...]] = {
        "client_id": ("client_id", "clientid", "oauth_client_id"),
        "client_secret": ("client_secret", "clientsecret", "oauth_client_secret"),
        "refresh_token": ("refresh_token", "refreshtoken", "refresh_token_value"),
        "token": ("token", "access_token", "accesstoken"),
        "token_uri": ("token_uri", "tokenuri"),
        "scopes": ("scopes", "scope"),
    }

    def _find(node: Any, names: tuple[str, ...]) -> Any:
        target = {n.replace("-", "_").lower() for n in names}
        if isinstance(node, dict):
            for k, v in node.items():
                if str(k).replace("-", "_").lower() in target:
                    if isinstance(v, str) and v.strip():
                        return v.strip()
                    if isinstance(v, (list, tuple)) and v:
                        return list(v)
            for v in node.values():
                hit = _find(v, names)
                if hit is not None:
                    return hit
        elif isinstance(node, (list, tuple)):
            for item in node:
                hit = _find(item, names)
                if hit is not None:
                    return hit
        return None

    found: dict[str, Any] = {}
    if payload:
        for field_name, field_aliases in aliases.items():
            val = _find(payload, field_aliases)
            if val is not None:
                found[field_name] = val

    if client_id_override.strip():
        found["client_id"] = client_id_override.strip()
    if client_secret_override.strip():
        found["client_secret"] = client_secret_override.strip()
    if refresh_token_override.strip():
        found["refresh_token"] = refresh_token_override.strip()
    found.setdefault("token_uri", "https://oauth2.googleapis.com/token")
    return found


def diagnose_youtube_oauth_shape(
    payload: dict[str, Any] | None,
    *,
    client_id_override: str = "",
    client_secret_override: str = "",
    refresh_token_override: str = "",
    live_required: bool = True,
) -> tuple[bool, str]:
    """Offline check of YouTube OAuth credential shape (no network call, no secrets leaked)."""
    if payload and str(payload.get("type", "")).lower() == "service_account":
        return (
            False,
            "YOUTUBE_OAUTH_JSON contains a service_account key. YouTube Data API v3 uploads require "
            "a User OAuth refresh token (service accounts cannot upload to YouTube).",
        )
    fields = extract_oauth_fields(
        payload,
        client_id_override=client_id_override,
        client_secret_override=client_secret_override,
        refresh_token_override=refresh_token_override,
    )
    has_all = bool(
        fields.get("refresh_token") and fields.get("client_id") and fields.get("client_secret")
    )
    client_id_val = str(fields.get("client_id") or "")
    client_secret_val = str(fields.get("client_secret") or "")

    # Catch the most common copy/paste mistake BEFORE declaring the credentials ready:
    # the Client Secret pasted into the Client ID slot (or vice versa).
    if client_id_val.upper().startswith("GOCSPX-"):
        return (
            False,
            "YOUTUBE_CLIENT_ID contains a value starting with 'GOCSPX-' — that is the Client SECRET. "
            "Move it to YOUTUBE_CLIENT_SECRET and put the '...apps.googleusercontent.com' value in "
            "YOUTUBE_CLIENT_ID. See docs/MOBILE_SETUP_CHECKLIST.md.",
        )
    if client_secret_val.lower().endswith(".apps.googleusercontent.com"):
        return (
            False,
            "YOUTUBE_CLIENT_SECRET contains a value ending with '.apps.googleusercontent.com' — that is "
            "the Client ID. Move it to YOUTUBE_CLIENT_ID and put the 'GOCSPX-...' value in "
            "YOUTUBE_CLIENT_SECRET. See docs/MOBILE_SETUP_CHECKLIST.md.",
        )

    if has_all:
        return (
            True,
            "YouTube OAuth ready "
            f"(client_id=fp:{fingerprint(fields['client_id'])}, "
            f"refresh_token=fp:{fingerprint(fields['refresh_token'])})",
        )
    if fields.get("token"):
        return (
            True,
            "YouTube access_token only (no refresh_token) — works temporarily until expiry.",
        )
    if not live_required:
        return True, "No YouTube OAuth configured (permitted in dry-run/simulate mode)."
    present = sorted(k for k in ("client_id", "client_secret", "refresh_token") if fields.get(k))
    missing = sorted({"client_id", "client_secret", "refresh_token"} - set(present))

    # Point at the exact missing piece so the fix needs no guesswork on a phone.
    hint = ""
    if "client_id" in missing and present:
        hint = (
            " The Client ID is the only missing piece: open Google Cloud Console -> APIs & Services "
            "-> Credentials -> your OAuth client and copy the value ending in "
            "'.apps.googleusercontent.com' into the YOUTUBE_CLIENT_ID secret."
        )

    return (
        False,
        f"Incomplete YouTube OAuth credentials: missing {', '.join(missing)} "
        f"(present: {', '.join(present) or 'none'}).{hint} "
        "See docs/MOBILE_SETUP_CHECKLIST.md.",
    )
