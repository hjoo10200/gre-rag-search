import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from evaluate import evaluate_row, prepare_dataset


class Metric:
    def __init__(self, value):
        self.value = value

    async def ascore(self, **sample):
        return SimpleNamespace(value=self.value)


class EvaluationTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.reference_file = Path(self.directory.name) / "questions.jsonl"
        self.search_file = Path(self.directory.name) / "search.jsonl"
        self.references = [{
            "question_id": "Q01", "user_input": "환불 정책?", "search_queries": ["refund policy?"],
            "reference": "Reference answer", "reference_contexts": ["Reference context"],
        }]
        self.search_results = [{
            "condition": "baseline", "question_id": "Q01", "query": "refund policy?",
            "retrieved_contexts": ["Chunk 1"], "settings": {"top_k": 5},
            "latency_ms": 12, "context_tokens": 3,
        }]

    def prepare(self):
        for path, rows in ((self.reference_file, self.references), (self.search_file, self.search_results)):
            path.write_text("\n".join(json.dumps(row) for row in rows), encoding="utf-8")
        return prepare_dataset(self.reference_file, [self.search_file])

    def test_joins_by_question_and_preserves_query_and_canonical_question(self):
        row = self.prepare()[0]
        self.assertEqual(row["user_input"], "환불 정책?")
        self.assertEqual(row["query"], "refund policy?")
        self.assertEqual(row["retrieved_contexts"], ["Chunk 1"])

    def test_rejects_unknown_query_or_unfilled_reference(self):
        self.search_results[0]["query"] = "different question"
        with self.assertRaises(ValueError):
            self.prepare()
        self.search_results[0]["query"] = "refund policy?"
        self.references[0]["reference"] = ""
        with self.assertRaises(ValueError):
            self.prepare()

    def test_rejects_duplicate_or_incomplete_condition(self):
        self.search_results.append(self.search_results[0].copy())
        with self.assertRaises(ValueError):
            self.prepare()
        self.search_results.pop()
        self.references.append({**self.references[0], "question_id": "Q02"})
        with self.assertRaises(ValueError):
            self.prepare()

    def test_scores_and_diagnoses_without_api(self):
        row = self.prepare()[0]
        metrics = {"context_precision": Metric(0.95), "context_recall": Metric(0.6)}
        score = asyncio.run(evaluate_row(row, metrics, 0.8))
        self.assertEqual(score["diagnosis"], "필수 근거 누락 점검")
        self.assertEqual(score["min_score"], 0.6)

        row["retrieved_contexts"] = []
        score = asyncio.run(evaluate_row(row, {}, 0.8))
        self.assertEqual(score["context_precision"], 0.0)
        self.assertEqual(score["context_recall"], 0.0)

    def test_invalid_llm_score_is_reported_as_error(self):
        metrics = {"context_precision": Metric(float("nan")), "context_recall": Metric(0.9)}
        score = asyncio.run(evaluate_row(self.prepare()[0], metrics, 0.8))
        self.assertIsNone(score["context_precision"])
        self.assertIsNone(score["min_score"])
        self.assertEqual(score["diagnosis"], "평가 오류")


if __name__ == "__main__":
    unittest.main()
