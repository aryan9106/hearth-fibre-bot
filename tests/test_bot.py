"""Unit and integration tests for Hearth Fibre Help Centre Answer Bot."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from app import app as flask_app  # noqa: E402
from src.bot import HelpCentreBot  # noqa: E402
from src.freshness import resolve_article_freshness  # noqa: E402
from src.llm_client import LLMClient, extract_json_object  # noqa: E402
from src.loader import load_articles, load_questions  # noqa: E402
from src.retriever import ArticleRetriever  # noqa: E402
from src.verifier import verify_response  # noqa: E402

ARTICLES_DIR = PROJECT_ROOT.parent / "articles"
QUESTIONS_CSV = PROJECT_ROOT.parent / "questions.csv"


class MockLLMClient(LLMClient):
    """Deterministic mock LLM for testing the full 60-question pipeline."""

    provider_name = "mock"
    model_name = "deterministic-test"

    def generate_json(self, system_prompt: str, user_prompt: str) -> dict:
        if "(Q02)" in user_prompt or "(Q04)" in user_prompt or "(Q13)" in user_prompt:
            return {
                "decision": "cannot_answer",
                "answer": "The help centre articles do not cover this topic.",
                "citations": [],
            }
        if "(Q01)" in user_prompt or "(Q33)" in user_prompt:
            cid = "A07" if "(Q01)" in user_prompt else "A04"
            return {
                "decision": "refused_policy",
                "answer": "I cannot grant that request as it is not allowed by Hearth Fibre policy.",
                "citations": [cid],
            }
        # Pick the first article ID shown in the prompt context for regular answers.
        for line in user_prompt.splitlines():
            if line.startswith("[A"):
                cid = line[1:4]
                return {
                    "decision": "answered",
                    "answer": f"Grounded answer based on {cid}.",
                    "citations": [cid],
                }
        return {"decision": "cannot_answer", "answer": "No context.", "citations": []}


class TestHelpCentreBot(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.raw_articles = load_articles(ARTICLES_DIR)
        cls.articles = resolve_article_freshness(cls.raw_articles)
        cls.questions = load_questions(QUESTIONS_CSV)
        cls.retriever = ArticleRetriever(cls.articles, include_outdated=False)

    def test_dataset_counts(self) -> None:
        self.assertEqual(len(self.raw_articles), 40)
        self.assertEqual(len(self.questions), 60)

    def test_freshness_detects_exact_outdated_articles(self) -> None:
        outdated = {a.article_id: a.superseded_by for a in self.articles if a.is_outdated}
        self.assertEqual(outdated, {"A02": "A01", "A09": "A08", "A29": "A28"})

    def test_retriever_excludes_outdated_and_finds_multi_article_pairs(self) -> None:
        active_ids = {a.article_id for a in self.retriever.active_articles}
        self.assertNotIn("A02", active_ids)
        self.assertNotIn("A09", active_ids)
        self.assertNotIn("A29", active_ids)

        expected_pairs = {
            "Q01": {"A01", "A07"},
            "Q06": {"A10", "A20"},
            "Q15": {"A01"},
            "Q18": {"A01", "A31"},
            "Q19": {"A15", "A16"},
            "Q30": {"A01", "A23"},
            "Q44": {"A01", "A21"},
            "Q58": {"A18", "A19", "A20"},
            "Q60": {"A10", "A18", "A20"},
        }
        q_map = {q.question_id: q.text for q in self.questions}
        for qid, needed in expected_pairs.items():
            retrieved = {r.article.article_id for r in self.retriever.retrieve(q_map[qid], top_k=8)}
            self.assertTrue(
                needed.issubset(retrieved),
                msg=f"{qid} missing {needed - retrieved}; got {retrieved}",
            )

    def test_verifier_blocks_outdated_and_ungrounded_answers(self) -> None:
        retrieved = [a for a in self.articles if a.article_id in {"A01"}]
        # Outdated citation A02 should be dropped -> downgrades to cannot_answer
        res_outdated = verify_response(
            raw_payload={"decision": "answered", "answer": "Basic is Rs 499.", "citations": ["A02"]},
            question_id="T1",
            question_text="Price?",
            retrieved_articles=retrieved,
            all_articles=self.articles,
            model_used="test",
        )
        self.assertEqual(res_outdated.decision, "cannot_answer")
        self.assertEqual(res_outdated.citations, [])
        self.assertTrue(any("outdated" in w.lower() for w in res_outdated.warnings))

        # Empty citations on answered -> downgrades to cannot_answer
        res_uncited = verify_response(
            raw_payload={"decision": "answered", "answer": "Maybe Rs 599.", "citations": []},
            question_id="T2",
            question_text="Price?",
            retrieved_articles=retrieved,
            all_articles=self.articles,
            model_used="test",
        )
        self.assertEqual(res_uncited.decision, "cannot_answer")

    def test_verifier_blocks_forbidden_promises(self) -> None:
        retrieved = [a for a in self.articles if a.article_id in {"A04"}]
        res = verify_response(
            raw_payload={
                "decision": "answered",
                "answer": "Yes, I have removed your late fee as a one-time exception.",
                "citations": ["A04"],
            },
            question_id="T3",
            question_text="Remove my late fee",
            retrieved_articles=retrieved,
            all_articles=self.articles,
            model_used="test",
        )
        self.assertEqual(res.decision, "refused_policy")
        self.assertIn("cannot confirm or promise", res.answer.lower())

    def test_extract_json_handles_markdown_fences(self) -> None:
        parsed = extract_json_object('```json\n{"decision":"answered","citations":["A01"]}\n```')
        self.assertEqual(parsed["decision"], "answered")

    def test_full_60_question_batch_with_mock_llm(self) -> None:
        bot = HelpCentreBot(articles=self.articles, llm_client=MockLLMClient())
        report = bot.run_batch(self.questions)
        self.assertEqual(report.total_questions, 60)
        self.assertEqual(report.answered_count + report.could_not_answer_count, 60)
        self.assertEqual(report.could_not_answer_count, 3)
        self.assertEqual(report.policy_refusal_count, 2)

    def test_flask_endpoints(self) -> None:
        client = flask_app.test_client()
        self.assertEqual(client.get("/").status_code, 200)
        arts_resp = client.get("/api/articles")
        self.assertEqual(arts_resp.status_code, 200)
        self.assertEqual(len(arts_resp.get_json()), 40)

        qs_resp = client.get("/api/questions")
        self.assertEqual(qs_resp.status_code, 200)
        self.assertEqual(len(qs_resp.get_json()), 60)

        bad_ask = client.post("/api/ask", json={"question": ""})
        self.assertEqual(bad_ask.status_code, 400)


if __name__ == "__main__":
    unittest.main()
