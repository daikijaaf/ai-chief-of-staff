"""Tests for the real-model path's pure formatting logic (R3).

Only the deterministic pieces are tested: prompt construction,
citation extraction, citation-line stripping, and verdict parsing.
The Anthropic API call itself is not exercised here.

Run with: python -m unittest discover -s tests
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rag_eval_lab.chunking import Chunk
from rag_eval_lab.generate import (
    build_check_prompt,
    build_generation_prompt,
    extract_citations,
    parse_verdict,
    strip_citation_line,
)

SOURCES = [
    ("01-rag-basics#0", Chunk("01-rag-basics", "RAG basics", "Intro", "RAG grounds answers.")),
    ("01-rag-basics#1", Chunk("01-rag-basics", "RAG basics", "Why", "It reduces invention.")),
]


class GenerationPromptTest(unittest.TestCase):
    def test_prompt_contains_question_sources_and_cited_rule(self) -> None:
        prompt = build_generation_prompt("What is RAG?", SOURCES)
        self.assertIn("What is RAG?", prompt)
        self.assertIn("[01-rag-basics#0] Intro", prompt)
        self.assertIn("RAG grounds answers.", prompt)
        self.assertIn("[01-rag-basics#1] Why", prompt)
        self.assertIn("Cited: <chunk id>", prompt)
        self.assertIn("only the sources", prompt)

    def test_check_prompt_contains_answer_and_only_cited_sources(self) -> None:
        answer = "RAG grounds answers in sources.\nCited: 01-rag-basics#0"
        prompt = build_check_prompt("What is RAG?", answer, SOURCES[:1])
        self.assertIn("RAG grounds answers in sources.", prompt)
        self.assertNotIn("Cited:", prompt)  # citation line is stripped
        self.assertIn("[01-rag-basics#0] Intro", prompt)
        self.assertNotIn("01-rag-basics#1", prompt)  # uncited chunk excluded
        self.assertIn("Verdict: supported", prompt)
        self.assertIn("Verdict: unsupported", prompt)


class CitationExtractionTest(unittest.TestCase):
    def test_single_and_multiple_ids(self) -> None:
        self.assertEqual(
            extract_citations("Answer text.\nCited: 01-rag-basics#0"),
            ["01-rag-basics#0"],
        )
        self.assertEqual(
            extract_citations("Answer.\nCited: 01-rag-basics#0, 02-chunking#2"),
            ["01-rag-basics#0", "02-chunking#2"],
        )

    def test_missing_line_returns_empty(self) -> None:
        self.assertEqual(extract_citations("No citation line here."), [])

    def test_last_cited_line_wins(self) -> None:
        text = "Cited: 01-rag-basics#0\nSome later text.\nCited: 03-embeddings#1"
        self.assertEqual(extract_citations(text), ["03-embeddings#1"])

    def test_line_without_ids_returns_empty(self) -> None:
        self.assertEqual(extract_citations("Answer.\nCited: none"), [])

    def test_strip_citation_line(self) -> None:
        self.assertEqual(
            strip_citation_line("Body line.\nCited: 01-rag-basics#0"), "Body line."
        )
        self.assertEqual(strip_citation_line("Only body."), "Only body.")


class VerdictParsingTest(unittest.TestCase):
    def test_supported_and_unsupported(self) -> None:
        self.assertIs(parse_verdict("Verdict: supported\nAll claims check out."), True)
        self.assertIs(
            parse_verdict("Verdict: unsupported\nThe date is not in the source."), False
        )

    def test_unsupported_is_not_read_as_supported(self) -> None:
        self.assertIs(parse_verdict("Verdict: unsupported"), False)

    def test_unparseable_returns_none(self) -> None:
        self.assertIsNone(parse_verdict("I cannot decide."))
        self.assertIsNone(parse_verdict(""))


if __name__ == "__main__":
    unittest.main()
