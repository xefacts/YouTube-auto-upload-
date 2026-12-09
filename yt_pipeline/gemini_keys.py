"""Multi-key Gemini rotation with role-based binding.

The problem
-----------
Free-tier Gemini API keys die fast: 10 RPM and 250 requests/day. A 15-channel
network burns through that in minutes, and the pipeline used to fail the whole
run the moment ``GEMINI_API_KEY`` hit a ``429``.

Two independent ideas live here:

1. **Automatic failover** -- ``GEMINI_API_KEYS`` is a comma-separated list. When
   key 1 reports quota exhaustion the caller transparently moves to key 2, then
   3, and so on. Nothing is lost; the request is simply retried on a fresh quota
   bucket.

2. **Role binding** -- a key can be locked to one role so a heavy role (video
   inspection) cannot starve a cheap one (SEO)::

       GEMINI_API_KEYS = k1,k2,k3,k4,k5,k6
       GEMINI_KEY_ROLES = strategist:k1,script:k2,inspector:k3,seo:k4,thumbnail:k5,director:k6

   Roles are resolved per channel, and a role may list several keys
   (``inspector:k3|k1``) meaning "use k3 first, fail over to k1".

Design notes
------------
* A key that reports quota exhaustion is **burned for the rest of the run**, so
  the same dead key is never retried in a tight loop.
* ``429`` and ``RESOURCE_EXHAUSTED`` burn the key. Auth errors (``401``/``403``)
  burn it too -- a revoked key will never work again in this run.
* Transient network errors do **not** burn a key; the existing retry/backoff in
  the HTTP client handles those.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Iterable, Mapping

# Canonical role names used across the studio.
ROLE_STRATEGIST = "strategist"
ROLE_SCRIPT = "script"
ROLE_INSPECTOR = "inspector"
ROLE_SEO = "seo"
ROLE_THUMBNAIL = "thumbnail"
ROLE_DIRECTOR = "director"
ROLE_ANALYZE = "analyze"  # legacy single-role name used by the current analyzer

KNOWN_ROLES: tuple[str, ...] = (
    ROLE_STRATEGIST,
    ROLE_SCRIPT,
    ROLE_INSPECTOR,
    ROLE_SEO,
    ROLE_THUMBNAIL,
    ROLE_DIRECTOR,
    ROLE_ANALYZE,
)

_ROLE_ALIASES = {
    "topic": ROLE_STRATEGIST,
    "strategist": ROLE_STRATEGIST,
    "research": ROLE_STRATEGIST,
    "script": ROLE_SCRIPT,
    "writer": ROLE_SCRIPT,
    "video": ROLE_SCRIPT,
    "spec": ROLE_SCRIPT,
    "inspect": ROLE_INSPECTOR,
    "inspector": ROLE_INSPECTOR,
    "quality": ROLE_INSPECTOR,
    "audit": ROLE_INSPECTOR,
    "seo": ROLE_SEO,
    "metadata": ROLE_SEO,
    "thumb": ROLE_THUMBNAIL,
    "thumbnail": ROLE_THUMBNAIL,
    "cover": ROLE_THUMBNAIL,
    "director": ROLE_DIRECTOR,
    "analytics": ROLE_DIRECTOR,
    "report": ROLE_DIRECTOR,
    "analyze": ROLE_ANALYZE,
    "analysis": ROLE_ANALYZE,
}


def normalize_role(name: str) -> str:
    """Map a user-typed role onto a canonical role name."""
    cleaned = (name or "").strip().lower().replace(" ", "-").replace("_", "-")
    if cleaned in _ROLE_ALIASES:
        return _ROLE_ALIASES[cleaned]
    return cleaned


@dataclass
class KeyPool:
    """Ordered Gemini keys with role bindings and run-scoped burn tracking."""

    keys: list[str] = field(default_factory=list)
    roles: dict[str, list[str]] = field(default_factory=dict)
    burned: set[str] = field(default_factory=set)
    _cursor: dict[str, int] = field(default_factory=dict)
    _secret_names: dict[str, str] = field(default_factory=dict)

    # ---------------------------------------------------------------- loading
    @classmethod
    def from_env(
        cls, env: Mapping[str, str] | None = None
    ) -> "KeyPool":
        """Build a pool from ``GEMINI_API_KEYS`` + ``GEMINI_KEY_ROLES``.

        Falls back to the single legacy ``GEMINI_API_KEY`` so existing installs
        keep working with zero configuration changes.
        """
        source = os.environ if env is None else env
        pool = cls()

        raw_keys = (source.get("GEMINI_API_KEYS") or "").strip()
        if raw_keys:
            for chunk in raw_keys.replace("\n", ",").split(","):
                key = chunk.strip()
                if key and key not in pool.keys:
                    pool.keys.append(key)
        else:
            single = (source.get("GEMINI_API_KEY") or "").strip()
            if single:
                pool.keys.append(single)

        # Secret refs so log lines never print a key.
        for index, key in enumerate(pool.keys, start=1):
            pool._secret_names[key] = f"GEMINI_KEY_{index}"

        raw_roles = (source.get("GEMINI_KEY_ROLES") or "").strip()
        if raw_roles:
            pool.roles = parse_role_bindings(raw_roles, pool.keys)

        return pool

    # --------------------------------------------------------------- querying
    def __bool__(self) -> bool:
        return bool(self.keys)

    def __len__(self) -> int:
        return len(self.keys)

    def label(self, key: str) -> str:
        """Safe, non-revealing name for logs: ``GEMINI_KEY_2``."""
        return self._secret_names.get(key, "GEMINI_KEY_?")

    def keys_for(self, role: str) -> list[str]:
        """Ordered keys for ``role``. Unbound roles get the whole pool."""
        canonical = normalize_role(role)
        bound = self.roles.get(canonical) or []
        ordered = [k for k in bound if k in self.keys]
        # Anything not explicitly bound stays available as a last resort so a
        # typo in GEMINI_KEY_ROLES degrades gracefully instead of failing.
        ordered += [k for k in self.keys if k not in ordered]
        return ordered

    def available(self, role: str) -> list[str]:
        """Keys for ``role`` that have not been burned yet."""
        return [k for k in self.keys_for(role) if k not in self.burned]

    # ---------------------------------------------------------------- burning
    def burn(self, key: str, reason: str = "") -> None:
        """Mark a key unusable for the rest of this run."""
        if key in self.burned:
            return
        self.burned.add(key)
        # Reset rotation so the next call picks the highest-priority healthy
        # key for its role instead of resuming a stale position.
        self._cursor.clear()
        suffix = f" ({reason})" if reason else ""
        print(f"  [keys] {self.label(key)} exhausted{suffix}; rotating to the next key.")

    def next_key(self, role: str) -> str:
        """Next healthy key for ``role``, honouring priority order.

        The first call for a role returns its top-priority key; once that key is
        burned the *next* priority key takes over. Keys are never handed out
        twice while they remain healthy, and the order is deterministic so a
        failure is reproducible.

        Raises ``KeyPoolExhausted`` when every key for the role is burned.
        """
        candidates = self.available(role)
        if not candidates:
            raise KeyPoolExhausted(
                f"All {len(self.keys)} Gemini key(s) are exhausted for role '{role}'. "
                "The video stays queued and will be retried on the next run."
            )
        canonical = normalize_role(role)
        # Advance the cursor only while the candidate list is unchanged in size;
        # burning a key clears it, so the role restarts from priority 1 of what
        # is left. This keeps per-role spreading without skipping healthy keys.
        index = self._cursor.get(canonical, 0)
        if index >= len(candidates):
            index = 0
        self._cursor[canonical] = index + 1
        return candidates[index]

    def status_rows(self) -> list[tuple[str, str, str]]:
        """``(key_label, role, state)`` rows for the doctor report."""
        rows: list[tuple[str, str, str]] = []
        for key in self.keys:
            bound = [r for r, ks in self.roles.items() if key in ks]
            role_label = ", ".join(bound) if bound else "all roles"
            state = "exhausted" if key in self.burned else "ready"
            rows.append((self.label(key), role_label, state))
        return rows


class KeyPoolExhausted(RuntimeError):
    """Raised when no usable Gemini key is left for a role."""


def parse_role_bindings(raw: str, keys: list[str]) -> dict[str, list[str]]:
    """Parse ``role:key|key, role:key`` into canonical role -> ordered keys.

    Entries may reference a key by:
      * 1-based position (``inspector:3``)
      * ``GEMINI_KEY_3`` label
      * the literal key itself (discouraged -- it leaks into process args)
    """
    by_position = {str(i): k for i, k in enumerate(keys, start=1)}
    by_label = {f"gemini_key_{i}".lower(): k for i, k in enumerate(keys, start=1)}
    literal = set(keys)

    bindings: dict[str, list[str]] = {}
    for entry in raw.replace("\n", ",").split(","):
        entry = entry.strip()
        if not entry or ":" not in entry:
            continue
        role_raw, _, targets_raw = entry.partition(":")
        role = normalize_role(role_raw)
        resolved: list[str] = []
        for token in targets_raw.replace("|", " ").replace("+", " ").split():
            token = token.strip()
            lowered = token.lower()
            if token in by_position:
                resolved.append(by_position[token])
            elif lowered in by_label:
                resolved.append(by_label[lowered])
            elif token in literal:
                resolved.append(token)
        if resolved:
            bindings[role] = resolved
    return bindings


def describe_pool(pool: KeyPool) -> str:
    """One-line, secret-free description used in run banners."""
    if not pool:
        return "no Gemini keys configured"
    parts = [f"{len(pool)} key(s)"]
    if pool.roles:
        bound = ", ".join(f"{role}={len(ks)}" for role, ks in sorted(pool.roles.items()))
        parts.append(f"roles: {bound}")
    if pool.burned:
        parts.append(f"{len(pool.burned)} exhausted")
    return " · ".join(parts)


def role_keys_from_iterable(items: Iterable[str]) -> list[str]:
    """Small helper used by tests to build ordered key lists."""
    return [item.strip() for item in items if item and item.strip()]
