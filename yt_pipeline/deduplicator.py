"""Multi-layer topic & content deduplication engine.

Prevents publishing multiple videos covering the same topic/angle by checking:
  1. Exact Drive file ID or SHA-256 content hash
  2. Normalized canonical topic (stopword-stripped & lightly stemmed)
  3. Weighted token cosine similarity + keyword Jaccard + fuzzy sequence similarity
  4. Semantic embedding cosine similarity (remote Gemini embeddings or deterministic local vector)

Checks against already-published history, currently queued videos, AND earlier
candidates accepted inside the same batch.
"""

from __future__ import annotations

import hashlib
import math
import re
import unicodedata
from collections import Counter
from difflib import SequenceMatcher
from typing import Any, Iterable, Sequence

from yt_pipeline.models import DeduplicationResult

STOPWORDS: frozenset[str] = frozenset(
    {
        "the", "a", "an", "of", "and", "or", "to", "in", "on", "for", "with",
        "your", "you", "my", "our", "how", "why", "what", "when", "where", "who",
        "this", "that", "these", "those", "is", "are", "was", "were", "be", "been",
        "from", "by", "about", "into", "over", "after", "before", "guide", "video",
        "tips", "explained", "complete", "ultimate", "best", "top", "new", "make",
        "using", "should", "need", "know", "really", "actually", "simple", "easy",
    }
)

# Light domain-neutral synonym normalization to catch rephrased duplicates offline
_SYNONYM_MAP: dict[str, str] = {
    "savings": "save",
    "saving": "save",
    "reserve": "fund",
    "reserves": "fund",
    "cushion": "fund",
    "investing": "invest",
    "investment": "invest",
    "investments": "invest",
    "investor": "invest",
    "investors": "invest",
    "budgeting": "budget",
    "budgets": "budget",
    "budgeted": "budget",
    "taxes": "tax",
    "taxation": "tax",
    "taxed": "tax",
    "beginner": "basic",
    "beginners": "basic",
    "basics": "basic",
    "starter": "basic",
    "foundations": "basic",
    "foundational": "basic",
    "mistakes": "mistake",
    "errors": "mistake",
    "pitfalls": "mistake",
    "strategies": "strategy",
    "habits": "habit",
    "accounts": "account",
    "funds": "fund",
    "stocks": "stock",
    "shares": "stock",
    "bonds": "bond",
    "expenses": "expense",
    "spending": "expense",
    "incomes": "income",
    "earnings": "income",
    "debts": "debt",
    "loans": "loan",
    "credits": "credit",
    "scores": "score",
    "automating": "automate",
    "automation": "automate",
    "automated": "automate",
}


def stem_token(token: str) -> str:
    """Lightweight deterministic normalizer/stemmer (no heavy NLP dependency required)."""
    t = token.lower().strip()
    if not t:
        return ""
    if t in _SYNONYM_MAP:
        return _SYNONYM_MAP[t]
    if len(t) > 5 and t.endswith("ing"):
        t = t[:-3]
    elif len(t) > 5 and t.endswith("ies"):
        t = t[:-3] + "y"
    elif len(t) > 4 and t.endswith("ed"):
        t = t[:-2]
    elif len(t) > 4 and t.endswith("es") and not t.endswith(("ses", "xes", "zes")):
        t = t[:-1]
    elif len(t) > 3 and t.endswith("s") and not t.endswith("ss"):
        t = t[:-1]
    return _SYNONYM_MAP.get(t, t)


def tokenize(text: str) -> list[str]:
    norm = unicodedata.normalize("NFKD", text or "").lower()
    raw_tokens = re.findall(r"[a-z0-9]+", norm)
    out: list[str] = []
    for tok in raw_tokens:
        if tok in STOPWORDS or len(tok) <= 1:
            continue
        stemmed = stem_token(tok)
        if stemmed and stemmed not in STOPWORDS:
            out.append(stemmed)
    return out


def normalize_canonical_topic(text: str) -> str:
    return " ".join(tokenize(text)[:10])


def build_local_semantic_embedding(
    *,
    canonical_topic: str,
    theme_cluster: str = "",
    angle: str = "",
    subtopics: Sequence[str] = (),
    keywords: Sequence[str] = (),
    summary: str = "",
    dims: int = 128,
) -> list[float]:
    """Build a compact, deterministic L2-normalized hashed feature vector (zero API cost)."""
    vec = [0.0] * dims

    def _add_feature(feature: str, weight: float) -> None:
        digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
        idx = int.from_bytes(digest[:4], "little") % dims
        sign = 1.0 if (digest[4] & 1) == 0 else -1.0
        vec[idx] += sign * weight

    weighted_sections = [
        (canonical_topic, 3.0),
        (" ".join(keywords), 2.2),
        (" ".join(subtopics), 1.8),
        (angle, 1.4),
        (theme_cluster, 1.0),
        (summary, 0.7),
    ]
    for text, weight in weighted_sections:
        tokens = tokenize(text)
        for tok in tokens:
            _add_feature(f"w:{tok}", weight)
            if len(tok) >= 4:
                for i in range(len(tok) - 3):
                    _add_feature(f"c:{tok[i : i + 4]}", weight * 0.25)
        for i in range(len(tokens) - 1):
            _add_feature(f"b:{tokens[i]}_{tokens[i + 1]}", weight * 0.8)

    norm = math.sqrt(sum(v * v for v in vec))
    if norm <= 1e-12:
        return [0.0] * dims
    return [round(v / norm, 5) for v in vec]


def cosine_similarity(vec_a: Sequence[float], vec_b: Sequence[float]) -> float:
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(float(a) * float(b) for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(float(a) * float(a) for a in vec_a))
    norm_b = math.sqrt(sum(float(b) * float(b) for b in vec_b))
    if norm_a <= 1e-12 or norm_b <= 1e-12:
        return 0.0
    return max(-1.0, min(1.0, dot / (norm_a * norm_b)))


def _weighted_bag(record: dict[str, Any]) -> Counter[str]:
    bag: Counter[str] = Counter()
    sections = [
        (str(record.get("canonical_topic") or ""), 3.0),
        (" ".join(record.get("keywords") or []), 2.0),
        (" ".join(record.get("subtopics") or []), 1.6),
        (str(record.get("angle") or ""), 1.2),
    ]
    for text, weight in sections:
        for tok in tokenize(text):
            bag[tok] += weight
    return bag


def _bag_cosine(bag_a: Counter[str], bag_b: Counter[str]) -> float:
    if not bag_a or not bag_b:
        return 0.0
    shared = set(bag_a.keys()) & set(bag_b.keys())
    if not shared:
        return 0.0
    dot = sum(bag_a[k] * bag_b[k] for k in shared)
    norm_a = math.sqrt(sum(v * v for v in bag_a.values()))
    norm_b = math.sqrt(sum(v * v for v in bag_b.values()))
    if norm_a <= 1e-12 or norm_b <= 1e-12:
        return 0.0
    return dot / (norm_a * norm_b)


def _jaccard(set_a: set[str], set_b: set[str]) -> float:
    if not set_a or not set_b:
        return 0.0
    union = set_a | set_b
    return len(set_a & set_b) / len(union) if union else 0.0


def topic_similarity_metrics(
    candidate: dict[str, Any],
    existing: dict[str, Any],
) -> dict[str, float]:
    """Compute transparent multi-signal similarity metrics between two topic records."""
    cand_topic = normalize_canonical_topic(str(candidate.get("canonical_topic") or ""))
    exist_topic = normalize_canonical_topic(str(existing.get("canonical_topic") or ""))

    topic_tokens_a = set(cand_topic.split()) if cand_topic else set()
    topic_tokens_b = set(exist_topic.split()) if exist_topic else set()
    topic_jaccard = _jaccard(topic_tokens_a, topic_tokens_b)
    topic_fuzzy = (
        SequenceMatcher(None, cand_topic, exist_topic).ratio()
        if cand_topic and exist_topic
        else 0.0
    )

    kw_a = set(tokenize(" ".join(candidate.get("keywords") or [])))
    kw_b = set(tokenize(" ".join(existing.get("keywords") or [])))
    keyword_jaccard = _jaccard(kw_a, kw_b)

    bag_cos = _bag_cosine(_weighted_bag(candidate), _weighted_bag(existing))

    emb_a = candidate.get("embedding") or []
    emb_b = existing.get("embedding") or []
    emb_cos = cosine_similarity(emb_a, emb_b) if (emb_a and emb_b and len(emb_a) == len(emb_b)) else 0.0

    # Weighted lexical blend combining core topic overlap, fuzzy wording, and bag cosine
    lexical_blend = (
        0.45 * bag_cos
        + 0.30 * max(topic_jaccard, topic_fuzzy)
        + 0.25 * keyword_jaccard
    )

    return {
        "topic_jaccard": round(topic_jaccard, 4),
        "topic_fuzzy": round(topic_fuzzy, 4),
        "keyword_jaccard": round(keyword_jaccard, 4),
        "bag_cosine": round(bag_cos, 4),
        "embedding_cosine": round(emb_cos, 4),
        "lexical_blend": round(lexical_blend, 4),
    }


def check_duplicate_topic(
    candidate: dict[str, Any],
    existing_records: Iterable[tuple[str, dict[str, Any]]],
    *,
    lexical_threshold: float = 0.62,
    embedding_threshold: float = 0.86,
) -> DeduplicationResult:
    """Check candidate against (source_label, record) pairs from published, queued, and batch.

    Returns the strongest duplicate match if any threshold triggers, else is_duplicate=False.
    """
    cand_id = str(candidate.get("drive_file_id") or "").strip()
    cand_sha = str(candidate.get("file_sha256") or "").strip().lower()
    cand_norm_topic = normalize_canonical_topic(str(candidate.get("canonical_topic") or ""))
    cand_theme = normalize_canonical_topic(str(candidate.get("theme_cluster") or ""))

    best_non_dup_score = 0.0
    best_breakdown: dict[str, float] = {}

    for source_label, existing in existing_records:
        exist_id = str(existing.get("drive_file_id") or "").strip()
        exist_sha = str(existing.get("file_sha256") or "").strip().lower()
        exist_topic_raw = str(existing.get("canonical_topic") or "")
        exist_norm_topic = normalize_canonical_topic(exist_topic_raw)
        exist_theme = normalize_canonical_topic(str(existing.get("theme_cluster") or ""))

        # Layer 1: Exact file ID or binary SHA-256 content hash
        if cand_id and exist_id and cand_id == exist_id:
            return DeduplicationResult(
                is_duplicate=True,
                match_type="exact_file",
                confidence=1.0,
                matched_id=exist_id,
                matched_topic=exist_topic_raw,
                matched_source=source_label,
                reason=f"Exact Drive file ID already exists in {source_label} ({exist_id}).",
                similarity_breakdown={"exact_file_id": 1.0},
            )
        if cand_sha and exist_sha and cand_sha == exist_sha:
            return DeduplicationResult(
                is_duplicate=True,
                match_type="exact_file",
                confidence=1.0,
                matched_id=exist_id,
                matched_topic=exist_topic_raw,
                matched_source=source_label,
                reason=f"Identical video binary (SHA-256 match) already in {source_label} ({exist_topic_raw!r}).",
                similarity_breakdown={"exact_sha256": 1.0},
            )

        # Layer 2: Identical normalized canonical topic
        if cand_norm_topic and exist_norm_topic and cand_norm_topic == exist_norm_topic:
            return DeduplicationResult(
                is_duplicate=True,
                match_type="canonical_topic",
                confidence=0.99,
                matched_id=exist_id,
                matched_topic=exist_topic_raw,
                matched_source=source_label,
                reason=f"Canonical topic matches existing {source_label} video: {exist_topic_raw!r}.",
                similarity_breakdown={"canonical_exact": 1.0},
            )

        # Layers 3 & 4: Lexical + Embedding similarity
        metrics = topic_similarity_metrics(candidate, existing)

        if metrics["embedding_cosine"] >= embedding_threshold:
            return DeduplicationResult(
                is_duplicate=True,
                match_type="embedding_similarity",
                confidence=metrics["embedding_cosine"],
                matched_id=exist_id,
                matched_topic=exist_topic_raw,
                matched_source=source_label,
                reason=(
                    f"High semantic embedding overlap ({metrics['embedding_cosine']:.2f} >= "
                    f"{embedding_threshold:.2f}) with {source_label} topic {exist_topic_raw!r}."
                ),
                similarity_breakdown=metrics,
            )

        # Strong lexical overlap across topic + keywords + subtopics
        if metrics["lexical_blend"] >= lexical_threshold or (
            metrics["bag_cosine"] >= max(0.72, lexical_threshold + 0.08)
            and metrics["topic_jaccard"] >= 0.45
        ):
            confidence = round(max(metrics["lexical_blend"], metrics["bag_cosine"]), 4)
            return DeduplicationResult(
                is_duplicate=True,
                match_type="lexical_overlap",
                confidence=confidence,
                matched_id=exist_id,
                matched_topic=exist_topic_raw,
                matched_source=source_label,
                reason=(
                    f"Topic/keyword overlap too high (lexical={metrics['lexical_blend']:.2f}, "
                    f"bag_cos={metrics['bag_cosine']:.2f}) with {source_label} topic {exist_topic_raw!r}."
                ),
                similarity_breakdown=metrics,
            )

        # Same theme cluster + high core topic overlap (catches narrow repackagings)
        if (
            cand_theme
            and exist_theme
            and cand_theme == exist_theme
            and metrics["topic_jaccard"] >= 0.60
            and metrics["bag_cosine"] >= 0.55
        ):
            return DeduplicationResult(
                is_duplicate=True,
                match_type="theme_angle_overlap",
                confidence=metrics["topic_jaccard"],
                matched_id=exist_id,
                matched_topic=exist_topic_raw,
                matched_source=source_label,
                reason=(
                    f"Same theme cluster ({cand_theme!r}) with overlapping core topic "
                    f"({metrics['topic_jaccard']:.2f}) already covered by {exist_topic_raw!r}."
                ),
                similarity_breakdown=metrics,
            )

        score = max(metrics["lexical_blend"], metrics["embedding_cosine"])
        if score > best_non_dup_score:
            best_non_dup_score = score
            best_breakdown = metrics

    return DeduplicationResult(
        is_duplicate=False,
        match_type="none",
        confidence=round(best_non_dup_score, 4),
        reason="Topic is distinct from published, queued, and current batch videos.",
        similarity_breakdown=best_breakdown,
    )
