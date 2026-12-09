"""BM25 + query expansion + cross-reference retriever for help centre articles."""

from __future__ import annotations

import math
import re
from collections import Counter

from .models import Article, RetrievalResult

_TOKEN_RE = re.compile(r"[a-z0-9]+")
_NUMBER_RE = re.compile(r"\b(\d+)\b")

_STOPWORDS = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "but", "by", "can", "do",
    "does", "for", "from", "get", "have", "how", "i", "if", "in", "is",
    "it", "its", "me", "my", "no", "not", "of", "on", "or", "our", "so",
    "that", "the", "there", "this", "to", "want", "was", "what", "when",
    "where", "which", "who", "why", "will", "with", "would", "you", "your",
})

# Lightweight domain synonyms to bridge customer phrasing to KB terminology.
_SYNONYMS: dict[str, list[str]] = {
    "wifi": ["wi", "fi", "router"],
    "wi-fi": ["wi", "fi", "router"],
    "moving": ["shift", "shifting", "city"],
    "move": ["shift", "shifting", "city"],
    "relocate": ["shift", "shifting"],
    "pause": ["vacation", "mode"],
    "hold": ["vacation", "mode"],
    "cancel": ["cancelling", "cancellation", "router", "refund"],
    "refund": ["refunds", "deposit", "working", "days"],
    "lost": ["missing", "damaged", "deposit", "router"],
    "missing": ["lost", "damaged", "deposit", "router"],
    "charge": ["charges", "fee", "cost", "price"],
    "charged": ["charges", "fee", "cost"],
    "cost": ["price", "prices", "fee", "rs"],
    "price": ["prices", "cost", "rs", "plan"],
    "gbps": ["max", "plan", "1", "broadband"],
    "mbps": ["speed", "plan", "broadband"],
    "speed": ["mbps", "gbps", "broadband", "plans"],
    "upgrade": ["upgrades", "changing", "change", "plan"],
    "limit": ["unlimited", "fair", "usage", "gb", "data"],
    "data": ["unlimited", "fair", "usage", "gb", "privacy"],
    "prepay": ["prepaid", "months"],
    "prepaid": ["prepay", "months"],
    "year": ["12", "months", "prepay"],
    "12": ["year", "months"],
    "late": ["overdue", "10th", "fee", "suspension"],
    "due": ["10th", "billing", "bill"],
    "invoice": ["invoices", "gst", "gstin", "billing"],
    "gstin": ["gst", "invoice", "invoices"],
    "tv": ["streaming", "offline", "password"],
    "complaint": ["complaints", "ticket", "grievance", "days"],
    "escalate": ["grievance", "officer", "7", "days"],
    "block": ["parental", "controls"],
    "son": ["parental", "controls", "device"],
    "child": ["parental", "controls", "device"],
    "wife": ["transfer", "transferring", "name"],
    "husband": ["transfer", "transferring", "name"],
    "office": ["business", "connections"],
    "business": ["office", "connections"],
    "deducted": ["failed", "payment", "reversed"],
    "cash": ["pay", "ways", "cheques"],
    "slow": ["speed", "cable", "router", "wired"],
    "privacy": ["personal", "data", "logs", "sell"],
    "address": ["serviceable", "areas", "documents", "kyc", "logs"],
    "ip": ["static", "logs", "authorities"],
    "outage": ["outages", "compensation", "network", "status"],
    "down": ["outage", "outages", "internet", "compensation"],
    "technician": ["visit", "installation", "300"],
    "documents": ["kyc", "aadhaar", "proof"],
    "refer": ["referral", "friend", "credit"],
    "referring": ["referral", "friend", "credit"],
    "senior": ["60", "discount", "age"],
    "discount": ["senior", "citizen", "10", "prepay"],
    "chat": ["support", "contact", "hours"],
    "support": ["contact", "1800", "chat"],
}


def _tokenize(text: str) -> list[str]:
    normalized = text.lower().replace("wi-fi", "wi fi")
    return [t for t in _TOKEN_RE.findall(normalized) if t not in _STOPWORDS]


def _expand_query(query: str) -> list[str]:
    base_tokens = _tokenize(query)
    expanded = list(base_tokens)
    for tok in base_tokens:
        expanded.extend(_SYNONYMS.get(tok, ()))

    # Age-aware expansion: ages 60+ may refer to senior citizen eligibility.
    for num_str in _NUMBER_RE.findall(query):
        num = int(num_str)
        if 60 <= num <= 120:
            expanded.extend(["senior", "citizen", "aged", "60", "discount"])

    return expanded


class ArticleRetriever:
    """BM25 retriever with cross-reference expansion over active articles."""

    def __init__(
        self,
        articles: list[Article],
        include_outdated: bool = False,
        k1: float = 1.5,
        b: float = 0.75,
    ) -> None:
        self.all_articles = articles
        self.active_articles = [
            a for a in articles if include_outdated or not a.is_outdated
        ]
        self._by_id = {a.article_id: a for a in self.active_articles}
        self._k1 = k1
        self._b = b
        self._doc_tokens: list[list[str]] = []
        self._doc_tf: list[Counter[str]] = []
        self._idf: dict[str, float] = {}
        self._avgdl = 1.0
        self._cross_refs: dict[str, list[str]] = {}
        self._build_index()

    def _build_index(self) -> None:
        df: Counter[str] = Counter()
        total_len = 0

        for art in self.active_articles:
            # Weight title 3x so topic titles strongly anchor retrieval.
            tokens = _tokenize(art.title) * 3 + _tokenize(art.body)
            self._doc_tokens.append(tokens)
            tf = Counter(tokens)
            self._doc_tf.append(tf)
            total_len += len(tokens)
            for tok in tf:
                df[tok] += 1

        n_docs = len(self.active_articles)
        self._avgdl = (total_len / n_docs) if n_docs else 1.0

        for tok, freq in df.items():
            self._idf[tok] = math.log((n_docs - freq + 0.5) / (freq + 0.5) + 1.0)

        # Build lightweight cross-reference graph by detecting article title mentions
        # inside another article's body (e.g. "see Returning your router", "see Grievance officer").
        for art in self.active_articles:
            body_lower = art.body.lower()
            refs: list[str] = []
            for candidate in self.active_articles:
                if candidate.article_id == art.article_id:
                    continue
                if candidate.title.lower() in body_lower:
                    refs.append(candidate.article_id)
            if refs:
                self._cross_refs[art.article_id] = refs

    def retrieve(self, query: str, top_k: int = 8) -> list[RetrievalResult]:
        """Return top-k active articles for the query, including cross-referenced ones."""
        q_tokens = _expand_query(query)
        scored: list[tuple[int, float]] = []

        for idx, tf in enumerate(self._doc_tf):
            doc_len = len(self._doc_tokens[idx]) or 1
            score = 0.0
            for tok in q_tokens:
                freq = tf.get(tok, 0)
                if freq == 0:
                    continue
                idf = self._idf.get(tok, 0.0)
                denom = freq + self._k1 * (1.0 - self._b + self._b * (doc_len / self._avgdl))
                score += idf * ((freq * (self._k1 + 1.0)) / denom)
            scored.append((idx, score))

        scored.sort(key=lambda item: item[1], reverse=True)

        results: list[RetrievalResult] = []
        seen_ids: set[str] = set()

        for idx, score in scored[:top_k]:
            if score <= 0.0 and results:
                break
            art = self.active_articles[idx]
            results.append(RetrievalResult(article=art, score=score, reason="bm25"))
            seen_ids.add(art.article_id)

        # Expand 1-hop cross-references from the top 3 matches (e.g. A18 -> A20, A15/A39 -> A16).
        for res in list(results[:3]):
            for ref_id in self._cross_refs.get(res.article.article_id, []):
                if ref_id not in seen_ids and ref_id in self._by_id:
                    results.append(
                        RetrievalResult(
                            article=self._by_id[ref_id],
                            score=res.score * 0.65,
                            reason=f"cross_ref_from_{res.article.article_id}",
                        )
                    )
                    seen_ids.add(ref_id)

        return results[: max(top_k, len(results))]
