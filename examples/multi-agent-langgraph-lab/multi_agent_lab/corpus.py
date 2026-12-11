"""Deterministic keyword retrieval over the local corpus in ../corpus.

The retriever is intentionally simple: tokenise, drop stopwords, score each
paragraph by token overlap with the query. Because it is deterministic, the
Research worker and the Analysis worker see exactly the same evidence set
for the same task, which is the contract that lets them run in parallel.
"""

from __future__ import annotations

import re
from pathlib import Path

CORPUS_DIR = Path(__file__).resolve().parent.parent / "corpus"

STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "what", "why", "how",
    "does", "do", "did", "should", "would", "can", "could", "it", "its",
    "in", "on", "of", "to", "for", "and", "or", "when", "which", "that",
    "this", "with", "as", "at", "by", "from", "be", "been", "has", "have",
}


def tokenize(text: str) -> list[str]:
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    return [t for t in tokens if t not in STOPWORDS and len(t) > 2]


def load_passages() -> list[dict]:
    """Return every corpus paragraph as {source, index, text}."""
    passages = []
    for path in sorted(CORPUS_DIR.glob("*.txt")):
        raw = path.read_text(encoding="utf-8")
        for i, para in enumerate(p.strip() for p in raw.split("\n\n")):
            if para:
                passages.append(
                    {"source": path.name, "index": i, "text": " ".join(para.split())}
                )
    return passages


PASSAGES = load_passages()


def retrieve(query: str, top_k: int = 3) -> list[dict]:
    """Return the top_k passages for a query, each with a citation string."""
    q_tokens = set(tokenize(query))
    scored = []
    for p in PASSAGES:
        overlap = len(q_tokens & set(tokenize(p["text"])))
        if overlap:
            scored.append((overlap, p["source"], p["index"], p))
    scored.sort(key=lambda item: (-item[0], item[1], item[2]))
    results = []
    for overlap, _src, _idx, p in scored[:top_k]:
        results.append(
            {
                "source": p["source"],
                "index": p["index"],
                "text": p["text"],
                "score": overlap,
                "citation": f"[source: {p['source']}#{p['index']}]",
            }
        )
    return results
