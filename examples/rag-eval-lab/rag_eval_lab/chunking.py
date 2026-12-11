"""Heading aware chunking for Markdown documents.

Rules:
- A document is first split at its headings, so a chunk never spans two
  sections.
- A section at or below the maximum size is kept whole, even when it is
  well below the target range.
- A section above the maximum size is split into windows of TARGET_TOKENS
  approximate tokens with OVERLAP_TOKENS of overlap.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from .tokenizer import count_tokens

TARGET_TOKENS = 700
MAX_TOKENS = 800
MIN_TARGET_TOKENS = 500  # informational: sections are never padded up to this
OVERLAP_TOKENS = 100

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")


@dataclass
class Chunk:
    doc_id: str
    doc_title: str
    heading: str
    text: str


def _split_long_section(text: str) -> list[str]:
    """Split an oversized section into overlapping word windows."""
    words = text.split()
    if not words:
        return []
    windows: list[str] = []
    step = max(1, TARGET_TOKENS - OVERLAP_TOKENS)
    for start in range(0, len(words), step):
        window = " ".join(words[start : start + TARGET_TOKENS])
        if window.strip():
            windows.append(window)
        if start + TARGET_TOKENS >= len(words):
            break
    return windows


def chunk_markdown(doc_id: str, text: str) -> list[Chunk]:
    """Split one Markdown document into heading aware chunks."""
    doc_title = doc_id
    sections: list[tuple[str, str]] = []
    heading = ""
    body_lines: list[str] = []

    def flush() -> None:
        body = "\n".join(body_lines).strip()
        if body:
            sections.append((heading, body))

    for line in text.splitlines():
        match = _HEADING_RE.match(line)
        if match:
            flush()
            body_lines = []
            heading = match.group(2).strip()
            if match.group(1) == "#" and not doc_title.startswith("#"):
                doc_title = heading
            continue
        body_lines.append(line)
    flush()

    chunks: list[Chunk] = []
    for section_heading, body in sections:
        if count_tokens(body) <= MAX_TOKENS:
            chunks.append(Chunk(doc_id, doc_title, section_heading, body))
        else:
            for window in _split_long_section(body):
                chunks.append(Chunk(doc_id, doc_title, section_heading, window))
    return chunks


def load_corpus(docs_dir: Path) -> list[Chunk]:
    """Load and chunk every Markdown file in a directory, in name order."""
    chunks: list[Chunk] = []
    for path in sorted(docs_dir.glob("*.md")):
        chunks.extend(chunk_markdown(path.stem, path.read_text(encoding="utf-8")))
    return chunks
