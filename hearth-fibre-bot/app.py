"""Flask web application for interactive chat, KB inspection, and 60-Q reports."""

from __future__ import annotations

import json
import os
from dataclasses import asdict
from pathlib import Path

from flask import Flask, jsonify, render_template, request

from src.bot import HelpCentreBot
from src.freshness import resolve_article_freshness
from src.llm_client import create_llm_client, load_dotenv
from src.loader import load_articles, load_questions
from src.models import Article

PROJECT_ROOT = Path(__file__).resolve().parent
ARTICLES_DIR = PROJECT_ROOT.parent / "articles"
QUESTIONS_CSV = PROJECT_ROOT.parent / "questions.csv"
RESULTS_JSON = PROJECT_ROOT / "results" / "answers.json"

load_dotenv(PROJECT_ROOT / ".env")

app = Flask(__name__)

_ARTICLES: list[Article] = resolve_article_freshness(load_articles(ARTICLES_DIR))
_ARTICLES_BY_ID = {a.article_id: a for a in _ARTICLES}


def _serialize_article(art: Article) -> dict:
    return {
        "article_id": art.article_id,
        "title": art.title,
        "last_updated": art.last_updated.isoformat(),
        "body": art.body,
        "is_outdated": art.is_outdated,
        "superseded_by": art.superseded_by,
        "supersede_reason": art.supersede_reason,
    }


def _get_bot() -> HelpCentreBot:
    llm = create_llm_client(env_file=PROJECT_ROOT / ".env")
    return HelpCentreBot(articles=_ARTICLES, llm_client=llm)


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/articles")
def list_articles():
    return jsonify([_serialize_article(a) for a in _ARTICLES])


@app.route("/api/questions")
def list_questions():
    questions = load_questions(QUESTIONS_CSV)
    return jsonify([{"id": q.question_id, "question": q.text} for q in questions])


@app.route("/api/ask", methods=["POST"])
def ask_question():
    payload = request.get_json(silent=True) or {}
    question_text = str(payload.get("question") or "").strip()
    if not question_text:
        return jsonify({"error": "Question cannot be empty."}), 400

    try:
        bot = _get_bot()
        res = bot.answer_question("WEB", question_text)
        data = asdict(res)
        data["cited_articles"] = [
            _serialize_article(_ARTICLES_BY_ID[cid])
            for cid in res.citations
            if cid in _ARTICLES_BY_ID
        ]
        return jsonify(data)
    except EnvironmentError as exc:
        return jsonify({"error": str(exc)}), 503
    except Exception as exc:
        return jsonify({"error": f"LLM request failed: {exc}"}), 500


@app.route("/api/report")
def get_report():
    if RESULTS_JSON.is_file():
        return jsonify(json.loads(RESULTS_JSON.read_text(encoding="utf-8")))
    return jsonify({"summary": None, "results": []})


@app.route("/api/run-batch", methods=["POST"])
def run_batch():
    try:
        bot = _get_bot()
        questions = load_questions(QUESTIONS_CSV)
        report = bot.run_batch(questions)
        payload = {
            "summary": {
                "total_questions": report.total_questions,
                "answered_count": report.answered_count,
                "could_not_answer_count": report.could_not_answer_count,
                "policy_refusal_count": report.policy_refusal_count,
            },
            "results": [asdict(r) for r in report.results],
        }
        RESULTS_JSON.parent.mkdir(parents=True, exist_ok=True)
        RESULTS_JSON.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return jsonify(payload)
    except EnvironmentError as exc:
        return jsonify({"error": str(exc)}), 503
    except Exception as exc:
        return jsonify({"error": f"Batch evaluation failed: {exc}"}), 500


if __name__ == "__main__":
    port = int(os.getenv("PORT", "5050"))
    app.run(host="127.0.0.1", port=port, debug=False)
