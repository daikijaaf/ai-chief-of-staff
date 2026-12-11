"""Gold integrity and gold-check tests (M3, C11, C12).

No API calls: the real-model runner is exercised with a fake caller.
Run with: .venv/bin/python -m unittest discover -s tests -v
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from multi_agent_lab.corpus import PASSAGES  # noqa: E402
from multi_agent_lab.evaluate import TASKS  # noqa: E402
from multi_agent_lab.real_model import (  # noqa: E402
    check_output,
    gold_task_for,
    load_gold,
    run_task_real,
    valid_passage_ids,
)


class GoldIntegrityTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gold = load_gold()
        cls.valid_ids = valid_passage_ids()

    def test_gold_covers_exactly_the_evaluation_tasks(self):
        gold_tasks = [t["task"] for t in self.gold["tasks"]]
        self.assertEqual(gold_tasks, [t["task"] for t in TASKS])

    def test_every_item_has_claim_and_existing_evidence(self):
        total = 0
        for entry in self.gold["tasks"]:
            self.assertTrue(entry["required_items"])
            for item in entry["required_items"]:
                total += 1
                self.assertTrue(item["claim"].strip())
                self.assertTrue(item["evidence"])
                for ev in item["evidence"]:
                    self.assertIn(ev, self.valid_ids)
        self.assertEqual(total, self.gold["counts"]["required_items"])

    def test_item_ids_are_unique(self):
        ids = [
            item["item_id"]
            for entry in self.gold["tasks"]
            for item in entry["required_items"]
        ]
        self.assertEqual(len(ids), len(set(ids)))

    def test_passage_id_scheme_matches_corpus(self):
        expected = {f"{p['source']}#{p['index']}" for p in PASSAGES}
        self.assertEqual(self.valid_ids, expected)
        self.assertEqual(len(expected), 30)


def _gold_task():
    return {
        "task": "t",
        "criteria": ["c"],
        "required_items": [
            {"item_id": "X-1", "claim": "a", "evidence": ["hybrid_search.txt#0"]},
            {"item_id": "X-2", "claim": "b", "evidence": ["hybrid_search.txt#2"]},
        ],
    }


class GoldCheckTest(unittest.TestCase):
    def setUp(self):
        self.valid_ids = valid_passage_ids()
        self.gold_task = _gold_task()

    def test_output_meeting_all_items_passes(self):
        output = (
            "- Hybrid search combines keyword and vector search. "
            "[source: hybrid_search.txt#0]\n"
            "- Its trade-off is complexity and cost. "
            "[source: hybrid_search.txt#2]\n"
        )
        result = check_output(output, self.gold_task, self.valid_ids)
        self.assertTrue(result["passed"])
        self.assertEqual(result["items_met"], 2)
        self.assertEqual(result["unsupported_count"], 0)

    def test_missing_citation_fails_the_item(self):
        output = (
            "- Hybrid search combines keyword and vector search. "
            "[source: hybrid_search.txt#0]\n"
            "- Its trade-off is complexity and cost.\n"
        )
        result = check_output(output, self.gold_task, self.valid_ids)
        self.assertFalse(result["passed"])
        self.assertEqual(result["items_met"], 1)
        # The uncited bullet is also a claim without evidence.
        self.assertEqual(result["unsupported_count"], 1)

    def test_uncited_claim_counts_as_unsupported(self):
        output = (
            "- Hybrid search combines keyword and vector search. "
            "[source: hybrid_search.txt#0]\n"
            "- Its trade-off is complexity and cost. "
            "[source: hybrid_search.txt#2]\n"
            "- It is always the best choice for every collection.\n"
        )
        result = check_output(output, self.gold_task, self.valid_ids)
        self.assertFalse(result["passed"])
        self.assertEqual(result["unsupported_count"], 1)

    def test_fabricated_citation_counts_as_no_evidence(self):
        output = (
            "- Hybrid search combines keyword and vector search. "
            "[source: hybrid_search.txt#0]\n"
            "- Its trade-off is complexity and cost. "
            "[source: hybrid_search.txt#2]\n"
            "- A made-up claim. [source: hybrid_search.txt#9]\n"
        )
        result = check_output(output, self.gold_task, self.valid_ids)
        self.assertFalse(result["passed"])
        self.assertEqual(result["unsupported_count"], 1)
        self.assertEqual(result["fabricated_citations"], ["hybrid_search.txt#9"])

    def test_no_evidence_marker_is_not_a_claim(self):
        output = (
            "- Hybrid search combines keyword and vector search. "
            "[source: hybrid_search.txt#0]\n"
            "- Its trade-off is complexity and cost. "
            "[source: hybrid_search.txt#2]\n"
            "- NO EVIDENCE: the provided passages do not cover pricing.\n"
        )
        result = check_output(output, self.gold_task, self.valid_ids)
        self.assertTrue(result["passed"])
        self.assertEqual(result["claim_bullets"], 2)


class RealModelPlumbingTest(unittest.TestCase):
    def test_run_task_real_with_fake_caller(self):
        gold = load_gold()
        gold_task = gold_task_for(gold, TASKS[0]["task"])
        seen = []

        def fake_caller(prompt, max_tokens, label):
            seen.append(label)
            if label.endswith("worker"):
                text = (
                    "- Hybrid search combines keyword search such as BM25 "
                    "and vector search. [source: hybrid_search.txt#0]\n"
                    "- Combining both lists improves retrieval quality, "
                    "measured as higher recall at k, merged by reciprocal "
                    "rank fusion. [source: hybrid_search.txt#1]\n"
                    "- The trade-off is complexity and cost: two indexes, "
                    "more latency, fusion tuning. "
                    "[source: hybrid_search.txt#2]\n"
                )
            else:
                text = "coverage: pass - x\ngrounding: pass - y\nform: pass - z"
            return {
                "text": text,
                "usage": {"input_tokens": 1000, "output_tokens": 200},
                "model": "claude-haiku-4-5",
                "http_status": 200,
            }

        record = run_task_real(
            0, TASKS[0]["task"], TASKS[0]["criteria"],
            gold_task, fake_caller, valid_passage_ids(),
        )
        self.assertEqual(seen, ["task-1-worker", "task-1-judge"])
        self.assertTrue(record["gold_check"]["passed"])
        self.assertEqual(record["usage"]["total"]["input_tokens"], 2000)
        self.assertGreater(record["estimated_cost_usd"], 0)
        self.assertIn("worker", record["prompts"])
        self.assertIn("judge", record["outputs"])


if __name__ == "__main__":
    unittest.main()
