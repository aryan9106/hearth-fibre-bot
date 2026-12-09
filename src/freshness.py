"""Detect superseded / out-of-date help centre articles automatically."""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import replace

from .models import Article

_STOPWORDS = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does",
    "for", "from", "get", "have", "how", "if", "in", "is", "it", "its",
    "may", "must", "not", "of", "on", "or", "per", "rs", "the", "this",
    "to", "under", "we", "what", "when", "will", "with", "you", "your",
})

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _tokenize(text: str) -> list[str]:
    tokens = _TOKEN_RE.findall(text.lower())
    return [t for t in tokens if t not in _STOPWORDS and len(t) > 1]


def _build_tfidf_vectors(articles: list[Article]) -> list[dict[str, float]]:
    """Build normalized TF-IDF vectors (title weighted 2.5x) for all articles."""
    docs: list[list[str]] = []
    df: Counter[str] = Counter()

    for art in articles:
        title_tokens = _tokenize(art.title)
        body_tokens = _tokenize(art.body)
        # Weight title terms higher because duplicate topics often share title terms.
        weighted = title_tokens * 3 + body_tokens
        docs.append(weighted)
        for tok in set(weighted):
            df[tok] += 1

    n_docs = len(articles)
    vectors: list[dict[str, float]] = []
    for weighted in docs:
        tf = Counter(weighted)
        vec: dict[str, float] = {}
        norm_sq = 0.0
        for tok, count in tf.items():
            idf = math.log((n_docs + 1) / (df[tok] + 1)) + 1.0
            val = (1.0 + math.log(count)) * idf
            vec[tok] = val
            norm_sq += val * val
        norm = math.sqrt(norm_sq) or 1.0
        vectors.append({tok: val / norm for tok, val in vec.items()})

    return vectors


def _cosine(vec_a: dict[str, float], vec_b: dict[str, float]) -> float:
    if len(vec_a) > len(vec_b):
        vec_a, vec_b = vec_b, vec_a
    return sum(val * vec_b.get(tok, 0.0) for tok, val in vec_a.items())


def resolve_article_freshness(
    articles: list[Article],
    similarity_threshold: float = 0.25,
    min_age_gap_days: int = 180,
) -> list[Article]:
    """Identify older articles superseded by newer ones on the same topic.

    Compares normalized TF-IDF similarity and requires a significant age gap
    (`min_age_gap_days`) so complementary same-period articles are not flagged.
    """
    vectors = _build_tfidf_vectors(articles)
    resolved: list[Article] = list(articles)

    for i, old_art in enumerate(articles):
        best_newer: tuple[float, Article] | None = None
        for j, new_art in enumerate(articles):
            if i == j:
                continue
            age_gap = (new_art.last_updated - old_art.last_updated).days
            if age_gap < min_age_gap_days:
                continue
            sim = _cosine(vectors[i], vectors[j])
            if sim >= similarity_threshold:
                if best_newer is None or (new_art.last_updated, sim) > (
                    best_newer[1].last_updated,
                    best_newer[0],
                ):
                    best_newer = (sim, new_art)

        if best_newer is not None:
            sim, newer = best_newer
            reason = (
                f"Superseded by {newer.article_id} ('{newer.title}', "
                f"updated {newer.last_updated.isoformat()} vs {old_art.last_updated.isoformat()}, "
                f"topic similarity {sim:.2f})"
            )
            resolved[i] = replace(
                old_art,
                superseded_by=newer.article_id,
                supersede_reason=reason,
            )

    return resolved
