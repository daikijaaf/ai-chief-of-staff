"""Tests for the LSA retrieval mode (local truncated SVD).

Checks that the latent model builds deterministically, that search
accepts the lsa mode and returns scored chunks, and that LSA finds
the expected document for a question whose wording matches the corpus
on the topic rather than on a single rare term.

Run with: python -m unittest discover -s tests
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rag_eval_lab.chunking import load_corpus
from rag_eval_lab.lsa import LSAModel
from rag_eval_lab.retrieval import Index, search
from rag_eval_lab.tokenizer import tokenize

ROOT = Path(__file__).resolve().parent.parent


class LSATest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.chunks = load_corpus(ROOT / "docs")
        cls.index = Index(cls.chunks)

    def test_scores_cover_every_chunk(self) -> None:
        scores = self.index.lsa_scores(tokenize("how does bm25 scoring work"))
        self.assertEqual(len(scores), len(self.chunks))
        for score in scores:
            self.assertGreaterEqual(score, -1.0001)
            self.assertLessEqual(score, 1.0001)

    def test_model_is_deterministic(self) -> None:
        first = LSAModel(Index(self.chunks)).scores(tokenize("vector search"))
        second = LSAModel(Index(self.chunks)).scores(tokenize("vector search"))
        self.assertEqual(first, second)

    def test_search_lsa_mode_returns_hits(self) -> None:
        hits = search(
            self.index,
            "What is retrieval augmented generation?",
            "lsa",
            top_k=5,
        )
        self.assertEqual(len(hits), 5)
        self.assertEqual(hits[0][0].doc_id, "01-rag-basics")

    def test_lsa_recalls_expected_document(self) -> None:
        hits = search(
            self.index,
            "How does BM25 scoring work with rare terms?",
            "lsa",
            top_k=5,
        )
        self.assertIn(
            "04-bm25-and-keyword-search", [chunk.doc_id for chunk, _ in hits]
        )


if __name__ == "__main__":
    unittest.main()
