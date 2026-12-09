"""Regression tests for multi-key Gemini rotation.

The behaviour that must never break:

* key 1 exhausted -> key 2 is used automatically (the run keeps going),
* role bindings keep a heavy role from starving a cheap one,
* an unbound role still works (graceful degradation, not a hard failure),
* every key burned -> a clear, actionable error instead of a silent hang,
* key values never appear in log output (public repo!).
"""

from __future__ import annotations

import pytest

from yt_pipeline.gemini_keys import (
    ROLE_DIRECTOR,
    ROLE_INSPECTOR,
    ROLE_SCRIPT,
    ROLE_SEO,
    ROLE_STRATEGIST,
    ROLE_THUMBNAIL,
    KeyPool,
    KeyPoolExhausted,
    describe_pool,
    normalize_role,
    parse_role_bindings,
)

SIX_KEYS = "k1,k2,k3,k4,k5,k6"
SIX_ROLES = (
    "strategist:1,script:2,inspector:3,seo:4,thumbnail:5,director:6"
)


def _pool(keys: str = SIX_KEYS, roles: str = SIX_ROLES) -> KeyPool:
    return KeyPool.from_env({"GEMINI_API_KEYS": keys, "GEMINI_KEY_ROLES": roles})


# --------------------------------------------------------------- loading


def test_pool_loads_all_six_keys_in_order() -> None:
    pool = _pool()
    assert len(pool) == 6
    assert pool.keys == ["k1", "k2", "k3", "k4", "k5", "k6"]


def test_pool_falls_back_to_the_legacy_single_key() -> None:
    """Existing installs with one GEMINI_API_KEY must keep working unchanged."""
    pool = KeyPool.from_env({"GEMINI_API_KEY": "legacy"})
    assert len(pool) == 1
    assert pool.keys_for(ROLE_INSPECTOR) == ["legacy"]


def test_pool_is_empty_without_any_key() -> None:
    pool = KeyPool.from_env({})
    assert not pool
    assert len(pool) == 0


def test_duplicate_keys_are_collapsed() -> None:
    pool = KeyPool.from_env({"GEMINI_API_KEYS": "k1,k1,k2"})
    assert pool.keys == ["k1", "k2"]


def test_newline_separated_keys_are_accepted() -> None:
    """Secrets pasted from a phone often arrive with trailing newlines."""
    pool = KeyPool.from_env({"GEMINI_API_KEYS": "k1\nk2\nk3\n"})
    assert pool.keys == ["k1", "k2", "k3"]


# --------------------------------------------------------------- roles


def test_each_role_resolves_to_its_own_key() -> None:
    pool = _pool()
    expected = {
        ROLE_STRATEGIST: "k1",
        ROLE_SCRIPT: "k2",
        ROLE_INSPECTOR: "k3",
        ROLE_SEO: "k4",
        ROLE_THUMBNAIL: "k5",
        ROLE_DIRECTOR: "k6",
    }
    for role, key in expected.items():
        assert pool.keys_for(role)[0] == key, f"{role} should start on {key}"


def test_role_aliases_are_normalised() -> None:
    assert normalize_role("Topic") == ROLE_STRATEGIST
    assert normalize_role("writer") == ROLE_SCRIPT
    assert normalize_role("quality") == ROLE_INSPECTOR
    assert normalize_role("metadata") == ROLE_SEO
    assert normalize_role("thumb") == ROLE_THUMBNAIL
    assert normalize_role("analytics") == ROLE_DIRECTOR


def test_unbound_role_gets_the_whole_pool_as_fallback() -> None:
    """A typo in GEMINI_KEY_ROLES must degrade gracefully, not fail."""
    pool = _pool(roles="strategist:1")
    assert pool.keys_for("some-new-role") == ["k1", "k2", "k3", "k4", "k5", "k6"]


def test_role_can_list_multiple_keys_in_priority_order() -> None:
    pool = _pool(roles="inspector:3|1|2")
    assert pool.keys_for(ROLE_INSPECTOR)[:3] == ["k3", "k1", "k2"]


def test_bindings_accept_key_labels_as_well_as_positions() -> None:
    bindings = parse_role_bindings("seo:GEMINI_KEY_4", ["k1", "k2", "k3", "k4"])
    assert bindings[ROLE_SEO] == ["k4"]


# --------------------------------------------------------------- rotation


def test_burning_key_one_rotates_to_key_two() -> None:
    """The whole point: key 1 dies, key 2 takes over, run continues."""
    pool = _pool()
    assert pool.next_key(ROLE_STRATEGIST) == "k1"

    pool.burn("k1", "quota")
    assert pool.next_key(ROLE_STRATEGIST) == "k2"


def test_rotation_walks_through_every_key_then_stops() -> None:
    pool = _pool(roles="")  # no bindings -> plain round robin over all keys
    seen: list[str] = []
    for _ in range(6):
        key = pool.next_key(ROLE_INSPECTOR)
        seen.append(key)
        pool.burn(key, "quota")

    assert seen == ["k1", "k2", "k3", "k4", "k5", "k6"]
    with pytest.raises(KeyPoolExhausted):
        pool.next_key(ROLE_INSPECTOR)


def test_a_burned_key_is_never_returned_again() -> None:
    pool = _pool()
    pool.burn("k1", "quota")
    for _ in range(10):
        assert pool.next_key(ROLE_STRATEGIST) != "k1"


def test_burn_affects_only_the_targeted_role_when_bound() -> None:
    """Burning the inspector key must not stall the SEO role."""
    pool = _pool()
    pool.burn("k3", "quota")
    assert pool.next_key(ROLE_SEO) == "k4"  # untouched
    assert pool.next_key(ROLE_INSPECTOR) == "k1"  # falls back to the pool


def test_exhaustion_message_is_actionable() -> None:
    pool = KeyPool.from_env({"GEMINI_API_KEYS": "only"})
    pool.burn("only", "quota")
    with pytest.raises(KeyPoolExhausted) as excinfo:
        pool.next_key(ROLE_SEO)
    message = str(excinfo.value)
    assert "exhausted" in message.lower()
    assert "next run" in message  # tells the user the video is not lost


# --------------------------------------------------------------- secrecy


def test_logs_only_ever_show_key_labels(capsys) -> None:
    """A public repo must never leak a key into Actions logs."""
    pool = KeyPool.from_env({"GEMINI_API_KEYS": "sk-secret-one,sk-secret-two"})
    pool.burn("sk-secret-one", "quota")
    captured = capsys.readouterr()
    assert "sk-secret-one" not in captured.out
    assert "GEMINI_KEY_1" in captured.out
    assert pool.label("sk-secret-two") == "GEMINI_KEY_2"


def test_describe_pool_is_secret_free() -> None:
    pool = _pool()
    pool.burn("k1", "quota")
    text = describe_pool(pool)
    assert "6 key(s)" in text
    assert "exhausted" in text
    assert "k1" not in text


def test_status_rows_report_each_key_and_its_roles() -> None:
    pool = _pool()
    pool.burn("k2", "quota")
    rows = pool.status_rows()
    assert len(rows) == 6
    labels = {row[0]: row for row in rows}
    assert labels["GEMINI_KEY_2"][2] == "exhausted"
    assert labels["GEMINI_KEY_1"][2] == "ready"
    assert "strategist" in labels["GEMINI_KEY_1"][1]
