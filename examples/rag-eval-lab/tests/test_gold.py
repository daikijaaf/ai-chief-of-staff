"""Integrity tests for the chunk-level gold labels (data/gold_chunks.json).

Checks that every gold chunk ID exists in the corpus, that all 41
labeled questions carry at least one gold chunk from their expected
document, that the 11 unanswerable questions carry none, and that the
tuning/confirmation split follows the documented rule.

Run with: python -m unittest discover -s tests
"""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rag_eval_lab.chunking import load_corpus
from rag_eval_lab.evaluate import chunk_ids

ROOT = Path(__file__).resolve().parent.parent


class GoldIntegrityTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.gold = json.loads(
            (ROOT / "data" / "gold_chunks.json").read_text(encoding="utf-8")
        )
        cls.questions = json.loads(
            (ROOT / "eval" / "questions.json").read_text(encoding="utf-8")
        )
        cls.valid_chunk_ids = set(chunk_ids(load_corpus(ROOT / "docs")).values())
        cls.items = cls.gold["items"]

    def test_covers_every_question_in_order(self) -> None:
        self.assertEqual(len(self.items), len(self.questions))
        for qi, (item, question) in enumerate(zip(self.items, self.questions)):
            self.assertEqual(item["question_index"], qi)
            self.assertEqual(item["question"], question["question"])
            self.assertEqual(item["expected_doc"], question["expected_doc"])

    def test_gold_chunk_ids_exist(self) -> None:
        for item in self.items:
            for chunk_id in item["gold_chunks"]:
                self.assertIn(chunk_id, self.valid_chunk_ids)

    def test_labeled_have_gold_from_expected_doc(self) -> None:
        labeled = [i for i in self.items if i["expected_doc"] is not None]
        self.assertEqual(len(labeled), 41)
        for item in labeled:
            self.assertGreaterEqual(len(item["gold_chunks"]), 1)
            for chunk_id in item["gold_chunks"]:
                self.assertTrue(chunk_id.startswith(item["expected_doc"] + "#"))

    def test_unanswerable_have_no_gold(self) -> None:
        unanswerable = [i for i in self.items if i["expected_doc"] is None]
        self.assertEqual(len(unanswerable), 11)
        for item in unanswerable:
            self.assertEqual(item["gold_chunks"], [])

    def test_split_rule_and_balance(self) -> None:
        for item in self.items:
            expected = "tuning" if item["question_index"] % 2 == 0 else "confirmation"
            self.assertEqual(item["split"], expected)
        tuning = [i for i in self.items if i["split"] == "tuning"]
        confirmation = [i for i in self.items if i["split"] == "confirmation"]
        self.assertEqual(len(tuning), 26)
        self.assertEqual(len(confirmation), 26)
        self.assertEqual(self.gold["counts"]["total_questions"], 52)
        self.assertEqual(self.gold["counts"]["labeled"], 41)
        self.assertEqual(self.gold["counts"]["unanswerable"], 11)


if __name__ == "__main__":
    unittest.main()
