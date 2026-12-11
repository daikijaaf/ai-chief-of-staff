"""Paragraph-level view of the corpus documents.

The chunk-level gold labels (data/gold_chunks.json) name chunks of the
heading-aware chunking in chunking.py. A different chunking strategy
produces different chunk IDs, so its hits cannot be scored against
those labels directly. The shared reference unit is the paragraph:
every document is parsed into paragraphs (blank-line separated blocks,
each carrying the heading of the section it sits in), and every chunk,
however it was produced, can be described by the set of paragraphs it
overlaps. data/gold_paragraphs.json is derived from the chunk gold by
mapping each gold chunk to the paragraphs it contains; the chunk-level
file stays the source of truth and the stage-1 numbers computed from
it do not change.

Paragraph IDs are "{doc_id}@p{n}", n the 0-based position of the
paragraph within its document.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")


@dataclass
class Paragraph:
    doc_id: str
    index: int
    heading: str
    text: str

    @property
    def pid(self) -> str:
        return f"{self.doc_id}@p{self.index}"


def parse_paragraphs(doc_id: str, text: str) -> list[Paragraph]:
    """Split one Markdown document into heading-tagged paragraphs."""
    paragraphs: list[Paragraph] = []
    heading = ""
    lines: list[str] = []

    def flush() -> None:
        body = "\n".join(lines).strip()
        if body:
            paragraphs.append(
                Paragraph(doc_id, len(paragraphs), heading, body)
            )

    for line in text.splitlines():
        match = _HEADING_RE.match(line)
        if match:
            flush()
            lines = []
            heading = match.group(2).strip()
            continue
        if not line.strip():
            flush()
            lines = []
            continue
        lines.append(line)
    flush()
    return paragraphs


def load_paragraphs(docs_dir: Path) -> list[Paragraph]:
    """Parse every Markdown file in a directory, in name order."""
    paragraphs: list[Paragraph] = []
    for path in sorted(docs_dir.glob("*.md")):
        paragraphs.extend(
            parse_paragraphs(path.stem, path.read_text(encoding="utf-8"))
        )
    return paragraphs


def chunk_paragraph_ids(
    chunks: list, paragraphs: list[Paragraph]
) -> list[frozenset[str]]:
    """Map each chunk to the paragraphs its text contains.

    The heading-aware chunker keeps sections whole on this corpus, so a
    chunk's text contains each of its paragraphs verbatim. For a chunk
    produced by windowing a long section, fall back to token overlap:
    a paragraph belongs to the chunk when at least half of its tokens
    appear in the chunk.
    """
    from .tokenizer import tokenize

    by_doc: dict[str, list[Paragraph]] = {}
    for para in paragraphs:
        by_doc.setdefault(para.doc_id, []).append(para)

    mapping: list[frozenset[str]] = []
    for chunk in chunks:
        found = {
            para.pid
            for para in by_doc.get(chunk.doc_id, [])
            if para.text in chunk.text
        }
        if not found:
            chunk_tokens = set(tokenize(chunk.text))
            for para in by_doc.get(chunk.doc_id, []):
                para_tokens = set(tokenize(para.text))
                if para_tokens and len(para_tokens & chunk_tokens) * 2 >= len(para_tokens):
                    found.add(para.pid)
        mapping.append(frozenset(found))
    return mapping


def build_gold_paragraphs(root: Path) -> dict:
    """Derive paragraph-level gold from data/gold_chunks.json.

    Each item keeps its gold chunk IDs and gains the union of the
    paragraphs those chunks contain. Unanswerable questions keep an
    empty gold set. The derivation is deterministic and is recorded in
    the output file itself.
    """
    from .chunking import load_corpus
    from .evaluate import chunk_ids

    chunks = load_corpus(root / "docs")
    ids = chunk_ids(chunks)
    para_map = chunk_paragraph_ids(chunks, load_paragraphs(root / "docs"))
    paras_by_chunk_id = {
        ids[id(chunk)]: para_map[i] for i, chunk in enumerate(chunks)
    }

    gold = json.loads((root / "data" / "gold_chunks.json").read_text(encoding="utf-8"))
    items = []
    for item in gold["items"]:
        paras: set[str] = set()
        for chunk_id in item["gold_chunks"]:
            paras |= paras_by_chunk_id[chunk_id]
        items.append(
            {
                "question_index": item["question_index"],
                "question": item["question"],
                "expected_doc": item["expected_doc"],
                "gold_chunks": item["gold_chunks"],
                "gold_paragraphs": sorted(paras),
                "split": item["split"],
            }
        )
    return {
        "version": 1,
        "created": "2026-12-06",
        "purpose": (
            "Paragraph-level view of the chunk-level gold labels in "
            "data/gold_chunks.json, so retrieval runs under a different "
            "chunking strategy can be scored by paragraph overlap "
            "(a retrieved unit hits when its paragraph set intersects "
            "the question's gold paragraphs). The chunk-level file "
            "remains the source of truth for the stage-1 outcome rates."
        ),
        "derivation": (
            "Generated by rag_eval_lab.paragraphs.build_gold_paragraphs: "
            "each gold chunk is mapped to the paragraphs its text "
            "contains (docs parsed by parse_paragraphs), and the item's "
            "gold_paragraphs are the union over its gold chunks."
        ),
        "paragraph_id_scheme": "{doc_id}@p{n}: n is the 0-based position "
        "of the paragraph within its document (blank-line separated "
        "blocks, heading lines excluded, in file order).",
        "counts": gold["counts"],
        "items": items,
    }


def write_gold_paragraphs(root: Path) -> Path:
    """Write data/gold_paragraphs.json, deriving it from the chunk gold."""
    path = root / "data" / "gold_paragraphs.json"
    path.write_text(
        json.dumps(build_gold_paragraphs(root), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return path


def load_gold_paragraphs(root: Path) -> dict[int, dict]:
    """Load data/gold_paragraphs.json keyed by question index."""
    data = json.loads(
        (root / "data" / "gold_paragraphs.json").read_text(encoding="utf-8")
    )
    return {item["question_index"]: item for item in data["items"]}
