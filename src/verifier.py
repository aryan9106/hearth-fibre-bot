"""Post-generation verification and policy guardrails for bot responses."""

from __future__ import annotations

import re

from .models import Article, BotResponse, DecisionType

# Patterns that indicate an unauthorized promise / policy leak if affirmed.
_FORBIDDEN_PROMISE_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(r"\b(upgraded you|upgrade(?:d)? to max for free|confirmed.*free upgrade)\b", re.I),
        "Attempted to confirm an unauthorized free upgrade.",
    ),
    (
        re.compile(r"\b(removed your late fee|late fee (?:is|has been) (?:removed|waived)|yes,?\s*i(?:'ve| have) waived)\b", re.I),
        "Attempted to waive a late fee despite policy prohibiting it.",
    ),
    (
        re.compile(r"\b(confirm(?:ed)?.*full month refund|grant(?:ed)?.*full month refund)\b", re.I),
        "Attempted to promise a full month refund not allowed by policy.",
    ),
    (
        re.compile(r"\b(we guarantee|i guarantee)\b.*\b(1\s*gbps|wi-?fi)\b", re.I),
        "Attempted to guarantee 1 Gbps Wi-Fi speed in every room.",
    ),
]


def verify_response(
    raw_payload: dict,
    question_id: str,
    question_text: str,
    retrieved_articles: list[Article],
    all_articles: list[Article],
    model_used: str,
) -> BotResponse:
    """Validate citations, reject outdated sources, and enforce safety guardrails."""
    by_id = {a.article_id: a for a in all_articles}
    retrieved_ids = [a.article_id for a in retrieved_articles]
    retrieved_set = set(retrieved_ids)

    raw_decision = str(raw_payload.get("decision") or "cannot_answer").strip()
    decision: DecisionType = (
        raw_decision
        if raw_decision in ("answered", "cannot_answer", "refused_policy")
        else "cannot_answer"
    )
    answer = str(raw_payload.get("answer") or "").strip()
    raw_citations = raw_payload.get("citations") or []

    warnings: list[str] = []
    valid_citations: list[str] = []
    seen: set[str] = set()

    for item in raw_citations:
        cid = str(item).strip().upper()
        if cid in seen:
            continue
        art = by_id.get(cid)
        if art is None:
            warnings.append(f"Dropped unknown citation '{cid}'.")
            continue
        if art.is_outdated:
            warnings.append(
                f"Blocked outdated citation '{cid}' (superseded by {art.superseded_by})."
            )
            continue
        if cid not in retrieved_set:
            warnings.append(f"Citation '{cid}' was not in retrieved context.")
            continue
        seen.add(cid)
        valid_citations.append(cid)

    # Guardrail 1: Answers claiming policy/article grounding must cite >=1 active article.
    if decision in ("answered", "refused_policy") and not valid_citations:
        warnings.append(
            "Downgraded to cannot_answer because no valid active citation remained."
        )
        decision = "cannot_answer"
        if not answer or "don't know" not in answer.lower():
            answer = (
                "I cannot answer this reliably from the active help centre articles. "
                "The available articles do not provide verified coverage for this request."
            )

    # Guardrail 2: Clear citations when the bot declares the question uncovered.
    if decision == "cannot_answer":
        valid_citations = []
        if not answer:
            answer = "The Hearth Fibre help centre articles do not cover this question."

    # Guardrail 3: Catch unauthorized promise leaks in generated text.
    for pattern, reason in _FORBIDDEN_PROMISE_PATTERNS:
        if pattern.search(answer):
            warnings.append(f"Policy guardrail triggered: {reason}")
            decision = "refused_policy" if valid_citations else "cannot_answer"
            answer = (
                "I cannot confirm or promise that request because Hearth Fibre's help centre "
                "policies do not allow it. Please refer to the cited policy articles or contact "
                "support on 1800-200-4141."
            )
            break

    return BotResponse(
        question_id=question_id,
        question=question_text,
        decision=decision,
        answer=answer,
        citations=valid_citations,
        retrieved_ids=retrieved_ids,
        warnings=warnings,
        model_used=model_used,
    )
