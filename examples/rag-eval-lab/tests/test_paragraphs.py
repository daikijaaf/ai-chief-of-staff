"""Tests for the paragraph-level view of the corpus and gold.

Checks that every heading-aware chunk maps to at least one paragraph,
that the chunks together cover every paragraph, and that the derived
data/gold_paragraphs.json agrees with the chunk-level gold it was
derived from (data/gold_chunks.json stays the source of truth).

Run with: python -m unittest discover -s tests
"""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rag_eval_lab.chunking import load_corpus
from rag_eval_lab.evaluate import chunk_ids
from rag_eval_lab.paragraphs import (
    build_gold_paragraphs,
    chunk_paragraph_ids,
    load_paragraphs,
)

ROOT = Path(__file__).resolve().parent.parent


class ParagraphMappingTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.chunks = load_corpus(ROOT / "docs")
        cls.paragraphs = load_paragraphs(ROOT / "docs")
        cls.mapping = chunk_paragraph_ids(cls.chunks, cls.paragraphs)

    def test_every_chunk_maps_to_paragraphs(self) -> None:
        self.assertEqual(len(self.mapping), len(self.chunks))
        for para_set in self.mapping:
            self.assertGreaterEqual(len(para_set), 1)

    def test_chunks_cover_all_paragraphs(self) -> None:
        covered = set().union(*self.mapping)
        self.assertEqual(covered, {p.pid for p in self.paragraphs})

    def test_paragraph_ids_are_unique_and_in_doc(self) -> None:
        pids = [p.pid for p in self.paragraphs]
        self.assertEqual(len(pids), len(set(pids)))
        for para in self.paragraphs:
            self.assertTrue(para.pid.startswith(para.doc_id + "@p"))


class GoldParagraphsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.derived = build_gold_paragraphs(ROOT)
        cls.on_disk = json.loads(
            (ROOT / "data" / "gold_paragraphs.json").read_text(encoding="utf-8")
        )
        cls.chunk_gold = json.loads(
            (ROOT / "data" / "gold_chunks.json").read_text(encoding="utf-8")
        )
        chunks = load_corpus(ROOT / "docs")
        ids = chunk_ids(chunks)
        mapping = chunk_paragraph_ids(chunks, load_paragraphs(ROOT / "docs"))
        cls.paras_by_chunk_id = {
            ids[id(chunk)]: mapping[i] for i, chunk in enumerate(chunks)
        }

    def test_disk_file_matches_derivation(self) -> None:
        self.assertEqual(self.on_disk["items"], self.derived["items"])

    def test_gold_paragraphs_are_union_of_gold_chunks(self) -> None:
        for item, chunk_item in zip(
            self.derived["items"], self.chunk_gold["items"]
        ):
            self.assertEqual(item["gold_chunks"], chunk_item["gold_chunks"])
            expected: set[str] = set()
            for chunk_id in chunk_item["gold_chunks"]:
                expected |= self.paras_by_chunk_id[chunk_id]
            self.assertEqual(set(item["gold_paragraphs"]), expected)

    def test_unanswerable_have_no_gold_paragraphs(self) -> None:
        unanswerable = [
            i for i in self.derived["items"] if i["expected_doc"] is None
        ]
        self.assertEqual(len(unanswerable), 11)
        for item in unanswerable:
            self.assertEqual(item["gold_paragraphs"], [])

    def test_gold_paragraphs_come_from_expected_doc(self) -> None:
        for item in self.derived["items"]:
            for pid in item["gold_paragraphs"]:
                self.assertTrue(pid.startswith(item["expected_doc"] + "@p"))


if __name__ == "__main__":
    unittest.main()
