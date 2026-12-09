"""Core data models for the Hearth Fibre Help Centre Answer Bot."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Literal

DecisionType = Literal["answered", "cannot_answer", "refused_policy"]


@dataclass(frozen=True)
class Article:
    """Represents a single help centre article parsed from Markdown."""

    article_id: str
    title: str
    last_updated: date
    body: str
    filename: str
    superseded_by: str | None = None
    supersede_reason: str | None = None

    @property
    def is_outdated(self) -> bool:
        """Return True if this article has been superseded by a newer one."""
        return self.superseded_by is not None

    @property
    def full_text(self) -> str:
        """Combined title and body text for indexing and display."""
        return f"{self.title}\n{self.body}"


@dataclass(frozen=True)
class Question:
    """Represents a customer question loaded from CSV."""

    question_id: str
    text: str


@dataclass
class RetrievalResult:
    """An article paired with its retrieval score and match reason."""

    article: Article
    score: float
    reason: str = "bm25"


@dataclass
class BotResponse:
    """Structured answer produced by the answer bot for a single question."""

    question_id: str
    question: str
    decision: DecisionType
    answer: str
    citations: list[str] = field(default_factory=list)
    retrieved_ids: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    model_used: str = ""

    @property
    def is_answered(self) -> bool:
        """True when the bot answered the question (including policy-grounded answers)."""
        return self.decision in ("answered", "refused_policy")


@dataclass
class BatchReport:
    """Aggregated summary over the full 60-question run."""

    total_questions: int
    answered_count: int
    could_not_answer_count: int
    policy_refusal_count: int
    results: list[BotResponse]
