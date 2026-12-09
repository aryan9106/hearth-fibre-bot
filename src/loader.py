"""Load help centre markdown articles and customer questions CSV."""

from __future__ import annotations

import csv
import re
from datetime import date
from pathlib import Path

from .models import Article, Question

_ARTICLE_ID_RE = re.compile(r"^Article:\s*(A\d+)\s*$", re.MULTILINE)
_LAST_UPDATED_RE = re.compile(r"^Last updated:\s*(\d{4}-\d{2}-\d{2})\s*$", re.MULTILINE)
_TITLE_RE = re.compile(r"^#\s+(.+?)\s*$", re.MULTILINE)


def parse_article_markdown(path: Path) -> Article:
    """Parse a single Hearth Fibre help centre markdown file into an Article."""
    raw = path.read_text(encoding="utf-8").strip()

    title_match = _TITLE_RE.search(raw)
    id_match = _ARTICLE_ID_RE.search(raw)
    date_match = _LAST_UPDATED_RE.search(raw)

    if not title_match or not id_match or not date_match:
        raise ValueError(f"Malformed article metadata in {path.name}")

    article_id = id_match.group(1).strip()
    title = title_match.group(1).strip()
    last_updated = date.fromisoformat(date_match.group(1).strip())

    # Body is everything after the 'Last updated:' header line.
    body_start = date_match.end()
    body = raw[body_start:].strip()

    return Article(
        article_id=article_id,
        title=title,
        last_updated=last_updated,
        body=body,
        filename=path.name,
    )


def load_articles(articles_dir: Path) -> list[Article]:
    """Load and sort all markdown articles from the given directory."""
    if not articles_dir.is_dir():
        raise FileNotFoundError(f"Articles directory not found: {articles_dir}")

    paths = sorted(articles_dir.glob("*.md"))
    if not paths:
        raise ValueError(f"No markdown articles found in {articles_dir}")

    return [parse_article_markdown(p) for p in paths]


def load_questions(questions_csv: Path) -> list[Question]:
    """Load customer questions from a CSV file with columns `id,question`."""
    if not questions_csv.is_file():
        raise FileNotFoundError(f"Questions file not found: {questions_csv}")

    questions: list[Question] = []
    with questions_csv.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            qid = (row.get("id") or "").strip()
            text = (row.get("question") or "").strip()
            if qid and text:
                questions.append(Question(question_id=qid, text=text))

    if not questions:
        raise ValueError(f"No questions found in {questions_csv}")

    return questions
