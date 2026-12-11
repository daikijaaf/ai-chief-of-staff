"""Chunking strategies compared on the same corpus and question set.

The default chunking (chunking.py) is heading aware: a chunk never
spans two sections. This module builds the same corpus under four
strategies so the effect of the splitting rule itself can be measured:

- structure: the existing heading-aware chunks (the baseline).
- fixed: fixed character windows over the document text, no overlap.
- fixed_overlap: fixed character windows with overlap.
- parent_child: the heading-aware sections are the parents; retrieval
  runs over small fixed windows cut inside each parent.

Every unit, whatever the strategy, is described by the set of
paragraphs it overlaps (see paragraphs.py), which is what makes the
strategies comparable against one gold set: a unit hits a question
when its paragraph set intersects the question's gold paragraphs.

Window sizes are in characters of document text (paragraphs joined by
a blank line), not tokens: the strategies are deliberately simple, and
character windows are the form fixed-length splitting usually takes
in introductory material.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .chunking import Chunk, load_corpus
from .paragraphs import Paragraph, chunk_paragraph_ids, load_paragraphs

FIXED_CHARS = 400
OVERLAP_CHARS = 100
CHILD_CHARS = 200

STRATEGIES = ("structure", "fixed", "fixed_overlap", "parent_child")


@dataclass
class Unit:
    """One retrievable unit and the paragraphs it overlaps."""

    chunk: Chunk
    paragraphs: frozenset[str]


def _doc_paragraphs(paragraphs: list[Paragraph]) -> dict[str, list[Paragraph]]:
    by_doc: dict[str, list[Paragraph]] = {}
    for para in paragraphs:
        by_doc.setdefault(para.doc_id, []).append(para)
    return by_doc


def _windows(text: str, size: int, overlap: int) -> list[tuple[int, int]]:
    """Character windows over text: (start, end) pairs."""
    step = max(1, size - overlap)
    spans: list[tuple[int, int]] = []
    start = 0
    while start < len(text):
        end = min(len(text), start + size)
        spans.append((start, end))
        if end >= len(text):
            break
        start += step
    return spans


def _doc_layout(paras: list[Paragraph]) -> tuple[str, list[tuple[int, int]]]:
    """Join a document's paragraphs and record each one's char span."""
    parts: list[str] = []
    spans: list[tuple[int, int]] = []
    pos = 0
    for para in paras:
        if parts:
            pos += 2  # the blank line joining paragraphs
        spans.append((pos, pos + len(para.text)))
        parts.append(para.text)
        pos += len(para.text)
    return "\n\n".join(parts), spans


def _overlapping(
    paras: list[Paragraph], spans: list[tuple[int, int]], start: int, end: int
) -> frozenset[str]:
    return frozenset(
        para.pid
        for para, (p_start, p_end) in zip(paras, spans)
        if p_start < end and start < p_end
    )


def _fixed_units(
    paragraphs: list[Paragraph], size: int, overlap: int
) -> list[Unit]:
    units: list[Unit] = []
    for doc_id, paras in sorted(_doc_paragraphs(paragraphs).items()):
        text, spans = _doc_layout(paras)
        for start, end in _windows(text, size, overlap):
            hit = _overlapping(paras, spans, start, end)
            if not hit:
                continue
            first = min(hit, key=lambda pid: int(pid.rsplit("p", 1)[1]))
            heading = next(p.heading for p in paras if p.pid == first)
            units.append(
                Unit(
                    Chunk(doc_id, doc_id, heading, text[start:end]),
                    hit,
                )
            )
    return units


def build_units(docs_dir: Path, strategy: str) -> list[Unit]:
    """Build the retrievable units of one strategy over the corpus."""
    if strategy not in STRATEGIES:
        raise ValueError(f"unknown strategy: {strategy}")
    paragraphs = load_paragraphs(docs_dir)

    if strategy == "structure":
        chunks = load_corpus(docs_dir)
        mapping = chunk_paragraph_ids(chunks, paragraphs)
        return [Unit(chunk, paras) for chunk, paras in zip(chunks, mapping)]

    if strategy == "fixed":
        return _fixed_units(paragraphs, FIXED_CHARS, 0)

    if strategy == "fixed_overlap":
        return _fixed_units(paragraphs, FIXED_CHARS, OVERLAP_CHARS)

    # parent_child: parents are the heading-aware chunks; children are
    # small windows inside one parent, inheriting the parent's
    # paragraphs by character overlap within the parent text.
    chunks = load_corpus(docs_dir)
    mapping = chunk_paragraph_ids(chunks, paragraphs)
    by_pid = {para.pid: para for para in paragraphs}
    units: list[Unit] = []
    for chunk, para_ids in zip(chunks, mapping):
        ordered = sorted(
            (by_pid[pid] for pid in para_ids),
            key=lambda para: chunk.text.find(para.text),
        )
        spans: list[tuple[int, int]] = []
        cursor = 0
        for para in ordered:
            start = chunk.text.find(para.text, cursor)
            if start < 0:
                start = cursor
            spans.append((start, start + len(para.text)))
            cursor = start + len(para.text)
        for start, end in _windows(chunk.text, CHILD_CHARS, 0):
            hit = _overlapping(ordered, spans, start, end)
            if not hit:
                continue
            units.append(
                Unit(
                    Chunk(chunk.doc_id, chunk.doc_title, chunk.heading,
                          chunk.text[start:end]),
                    hit,
                )
            )
    return units
