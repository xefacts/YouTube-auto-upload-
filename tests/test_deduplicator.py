"""Tests for multi-layer topic & content deduplication (exact, lexical, queued, and embeddings)."""

from __future__ import annotations

from yt_pipeline.deduplicator import (
    build_local_semantic_embedding,
    check_duplicate_topic,
    normalize_canonical_topic,
)


def _record(
    fid: str,
    topic: str,
    *,
    theme: str = "personal-finance",
    angle: str = "practical walkthrough",
    keywords: list[str] | None = None,
    subtopics: list[str] | None = None,
    sha: str = "",
    embedding: list[float] | None = None,
) -> dict:
    kws = keywords or topic.split()
    subs = subtopics or []
    emb = (
        embedding
        if embedding is not None
        else build_local_semantic_embedding(
            canonical_topic=topic,
            theme_cluster=theme,
            angle=angle,
            subtopics=subs,
            keywords=kws,
        )
    )
    return {
        "drive_file_id": fid,
        "file_sha256": sha,
        "canonical_topic": topic,
        "theme_cluster": theme,
        "angle": angle,
        "subtopics": subs,
        "keywords": kws,
        "embedding": emb,
    }


def test_exact_file_id_and_sha256_duplicates_are_blocked():
    existing = [("published", _record("drive-1", "budgeting basics", sha="abcdef123456"))]

    by_id = check_duplicate_topic(_record("drive-1", "completely different topic", sha="other"), existing)
    assert by_id.is_duplicate is True
    assert by_id.match_type == "exact_file"

    by_sha = check_duplicate_topic(_record("drive-9", "renamed video topic", sha="abcdef123456"), existing)
    assert by_sha.is_duplicate is True
    assert by_sha.match_type == "exact_file"


def test_canonical_topic_normalization_catches_case_punctuation_and_stemming():
    assert normalize_canonical_topic("How to Start Budgeting: 5 Basics!") == normalize_canonical_topic(
        "start budgets 5 beginners"
    )
    existing = [("published", _record("drive-1", "How to Build an Emergency Fund!"))]
    cand = _record("drive-2", "building emergency funds")
    res = check_duplicate_topic(cand, existing)
    assert res.is_duplicate is True
    assert res.match_type in {"canonical_topic", "lexical_overlap", "embedding_similarity"}


def test_rephrased_duplicate_topic_is_caught_against_published_and_queued():
    published_emergency = _record(
        "drive-1",
        "emergency fund basics for beginners",
        theme="personal-savings",
        keywords=["emergency fund", "cash reserve", "high yield savings", "6 months expenses", "safety net"],
        subtopics=["calculating essential monthly expenses", "dedicated high yield savings"],
    )
    rephrased = _record(
        "drive-2",
        "how to build a 6 month emergency cash reserve",
        theme="personal-savings",
        keywords=["emergency fund", "cash reserve", "savings account", "6 months expenses", "financial safety net"],
        subtopics=["monthly expenses buffer", "high yield savings account"],
    )

    res_pub = check_duplicate_topic(rephrased, [("published", published_emergency)])
    assert res_pub.is_duplicate is True
    assert res_pub.matched_source == "published"

    res_queue = check_duplicate_topic(rephrased, [("queued", published_emergency)])
    assert res_queue.is_duplicate is True
    assert res_queue.matched_source == "queued"


def test_dense_embedding_similarity_catches_zero_word_overlap_semantic_duplicate():
    # Simulated dense neural embeddings pointing in nearly identical semantic direction
    vec_a = [0.6, 0.8, 0.0, 0.0]
    vec_b = [0.62, 0.784, 0.01, 0.0]
    existing = [
        ("published", _record("d1", "rainy day liquidity cushion", keywords=["liquidity"], embedding=vec_a))
    ]
    cand = _record("d2", "six month household safety stash", keywords=["household"], embedding=vec_b)

    res = check_duplicate_topic(cand, existing, embedding_threshold=0.86)
    assert res.is_duplicate is True
    assert res.match_type == "embedding_similarity"
    assert res.confidence >= 0.99


def test_distinct_topics_even_in_same_niche_and_theme_are_allowed():
    existing = [
        (
            "published",
            _record(
                "d1",
                "emergency fund basics for beginners",
                theme="personal-savings",
                keywords=["emergency fund", "monthly expenses", "financial safety net", "cash cushion"],
                subtopics=["calculating 3 to 6 months expenses"],
            ),
        )
    ]

    # Distinct topic in a different theme
    distinct_theme = _record(
        "d2",
        "roth ira vs traditional ira tax brackets",
        theme="retirement-investing",
        keywords=["roth ira", "traditional ira", "tax brackets", "retirement accounts", "compound growth"],
        subtopics=["marginal vs effective tax rates"],
    )
    assert check_duplicate_topic(distinct_theme, existing).is_duplicate is False

    # Distinct topic inside the SAME theme cluster
    same_theme_distinct = _record(
        "d3",
        "treasury bill ladder vs certificate of deposit yields",
        theme="personal-savings",
        keywords=["treasury bills", "t-bill ladder", "certificate of deposit", "state tax exemption", "maturity"],
        subtopics=["4 week vs 13 week auctions", "early withdrawal penalty"],
    )
    assert check_duplicate_topic(same_theme_distinct, existing).is_duplicate is False
