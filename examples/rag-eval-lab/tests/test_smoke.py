"""Smoke tests: retrieval runs and finds the expected document.

Run with: python -m unittest discover -s tests
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rag_eval_lab.chunking import load_corpus
from rag_eval_lab.retrieval import Index, search

ROOT = Path(__file__).resolve().parent.parent

CASES = [
    ("How does BM25 scoring work with rare terms?", "04-bm25-and-keyword-search"),
    ("What stopping conditions should every agent run have?", "11-agent-reliability"),
    ("What does recall at 5 measure in retrieval evaluation?", "08-evaluation-metrics"),
]


class SmokeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.index = Index(load_corpus(ROOT / "docs"))

    def test_corpus_loads(self) -> None:
        self.assertGreaterEqual(len(self.index.chunks), 12)

    def test_retrieval_finds_expected_document(self) -> None:
        for question, expected_doc in CASES:
            with self.subTest(question=question):
                hits = search(self.index, question, "hybrid_rewrite_rerank", top_k=5)
                found = [chunk.doc_id for chunk, _ in hits]
                self.assertIn(expected_doc, found)


if __name__ == "__main__":
    unittest.main()
