"""CLI entrypoint for Hearth Fibre Help Centre Answer Bot."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from src.bot import HelpCentreBot
from src.freshness import resolve_article_freshness
from src.llm_client import create_llm_client
from src.loader import load_articles, load_questions
from src.models import BatchReport

PROJECT_ROOT = Path(__file__).resolve().parent
DEFAULT_ARTICLES_DIR = PROJECT_ROOT.parent / "articles"
DEFAULT_QUESTIONS_CSV = PROJECT_ROOT.parent / "questions.csv"
DEFAULT_RESULTS_DIR = PROJECT_ROOT / "results"


def _write_report_files(report: BatchReport, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)

    json_path = out_dir / "answers.json"
    json_payload = {
        "summary": {
            "total_questions": report.total_questions,
            "answered_count": report.answered_count,
            "could_not_answer_count": report.could_not_answer_count,
            "policy_refusal_count": report.policy_refusal_count,
        },
        "results": [asdict(r) for r in report.results],
    }
    json_path.write_text(json.dumps(json_payload, indent=2), encoding="utf-8")

    md_lines = [
        "# Hearth Fibre Help Centre Bot — 60-Question Evaluation Report",
        "",
        "## Summary",
        "",
        f"- **Total questions:** {report.total_questions}",
        f"- **Answered:** {report.answered_count} "
        f"(including {report.policy_refusal_count} policy-grounded refusals)",
        f"- **Could not answer (not covered / live data required):** "
        f"{report.could_not_answer_count}",
        "",
        "## Question-by-Question Results",
        "",
    ]
    for r in report.results:
        cites = ", ".join(r.citations) if r.citations else "None"
        md_lines.extend([
            f"### {r.question_id}: {r.question}",
            f"- **Status:** `{r.decision}`",
            f"- **Citations:** {cites}",
            f"- **Answer:** {r.answer}",
        ])
        if r.warnings:
            md_lines.append(f"- **Verifier notes:** {'; '.join(r.warnings)}")
        md_lines.append("")

    (out_dir / "report.md").write_text("\n".join(md_lines), encoding="utf-8")


def cmd_audit(articles_dir: Path) -> None:
    """Inspect the 40 help centre articles and report outdated/superseded ones."""
    articles = resolve_article_freshness(load_articles(articles_dir))
    outdated = [a for a in articles if a.is_outdated]
    active = [a for a in articles if not a.is_outdated]

    print(f"Loaded {len(articles)} articles: {len(active)} active, {len(outdated)} outdated.")
    for art in outdated:
        print(f"  [OUTDATED] {art.article_id} ({art.last_updated}): {art.supersede_reason}")


def cmd_batch(
    articles_dir: Path,
    questions_csv: Path,
    out_dir: Path,
    provider: str | None,
    model: str | None,
) -> None:
    """Run all 60 customer questions and print the summary report."""
    articles = resolve_article_freshness(load_articles(articles_dir))
    questions = load_questions(questions_csv)
    llm = create_llm_client(provider=provider, model=model, env_file=PROJECT_ROOT / ".env")
    bot = HelpCentreBot(articles=articles, llm_client=llm)

    print(f"Running {len(questions)} questions against {len(articles)} articles "
          f"using {llm.provider_name}:{llm.model_name}...\n")

    results = []
    answered = 0
    could_not_answer = 0
    policy_refusals = 0

    for q in questions:
        res = bot.answer_question(q.question_id, q.text)
        results.append(res)
        if res.decision == "cannot_answer":
            could_not_answer += 1
        else:
            answered += 1
            if res.decision == "refused_policy":
                policy_refusals += 1

        cites = ", ".join(res.citations) if res.citations else "None"
        print(f"[{res.question_id}] ({res.decision}) Citations: [{cites}]")
        print(f"  Q: {res.question}")
        print(f"  A: {res.answer}")
        if res.warnings:
            print(f"  ! Warnings: {'; '.join(res.warnings)}")
        print()

    report = BatchReport(
        total_questions=len(questions),
        answered_count=answered,
        could_not_answer_count=could_not_answer,
        policy_refusal_count=policy_refusals,
        results=results,
    )
    _write_report_files(report, out_dir)

    print("=" * 60)
    print("FINAL SUMMARY")
    print(f"Total questions processed : {report.total_questions}")
    print(f"Questions answered        : {report.answered_count} "
          f"(policy refusals: {report.policy_refusal_count})")
    print(f"Questions could not answer: {report.could_not_answer_count}")
    print(f"Saved JSON & Markdown     : {out_dir}")
    print("=" * 60)


def cmd_chat(articles_dir: Path, provider: str | None, model: str | None) -> None:
    """Interactive terminal Q&A session."""
    articles = resolve_article_freshness(load_articles(articles_dir))
    llm = create_llm_client(provider=provider, model=model, env_file=PROJECT_ROOT / ".env")
    bot = HelpCentreBot(articles=articles, llm_client=llm)

    print(f"Hearth Fibre Help Centre Bot ({llm.provider_name}:{llm.model_name})")
    print("Type a customer question (or 'exit' to quit).\n")

    turn = 1
    while True:
        try:
            text = input("Customer> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not text or text.lower() in {"exit", "quit"}:
            break
        res = bot.answer_question(f"LIVE-{turn:02d}", text)
        cites = ", ".join(res.citations) if res.citations else "None"
        print(f"Bot ({res.decision}) [{cites}]: {res.answer}\n")
        turn += 1


def main() -> None:
    parser = argparse.ArgumentParser(description="Hearth Fibre Help Centre Answer Bot")
    parser.add_argument("--articles", type=Path, default=DEFAULT_ARTICLES_DIR)
    parser.add_argument("--questions", type=Path, default=DEFAULT_QUESTIONS_CSV)
    parser.add_argument("--out", type=Path, default=DEFAULT_RESULTS_DIR)
    parser.add_argument("--provider", type=str, default=None)
    parser.add_argument("--model", type=str, default=None)
    parser.add_argument("--audit", action="store_true", help="Audit KB freshness only")
    parser.add_argument("--chat", action="store_true", help="Interactive terminal chat")
    args = parser.parse_args()

    if args.audit:
        cmd_audit(args.articles)
    elif args.chat:
        cmd_chat(args.articles, args.provider, args.model)
    else:
        cmd_batch(args.articles, args.questions, args.out, args.provider, args.model)


if __name__ == "__main__":
    main()
