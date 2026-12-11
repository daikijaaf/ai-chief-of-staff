"""Retrieval modes: BM25, TF-IDF, hybrid, query rewrite, reranking, LSA.

All modes share one index built from the same chunks, so differences in
the evaluation come from the scoring method rather than the data.
Scores from BM25 and TF-IDF live on different scales, so hybrid modes
must bring them onto one scale before combining them. BM25 scores are
mapped through a saturating function (s / (s + 8)) instead of min-max
normalization: min-max would make the top hit score 1.0 for every
question, including questions the corpus cannot answer, which would
destroy the absolute signal the no-source threshold depends on.
"""

from __future__ import annotations

import math
from collections import Counter

from .chunking import Chunk
from .tokenizer import tokenize

# Small synonym map for rule based query rewrite. Each key expands to
# terms that appear in the corpus vocabulary for the same concept.
SYNONYMS: dict[str, list[str]] = {
    "rag": ["retrieval", "augmented", "generation"],
    "llm": ["language", "model"],
    "ai": ["artificial", "intelligence"],
    "chunking": ["splitting", "segmentation"],
    "split": ["chunking", "divide"],
    "fast": ["latency", "speed"],
    "slow": ["latency", "bottleneck"],
    "wrong": ["hallucination", "unreliable"],
    "answers": ["responses", "generation"],
    "question": ["query"],
    "search": ["retrieval", "lookup"],
    "find": ["retrieve", "search"],
    "rank": ["ranking", "order"],
    "score": ["scoring", "metric"],
    "agent": ["agents", "autonomous"],
    "browser": ["web", "navigation"],
    "stop": ["stopping", "termination"],
    "retry": ["retries", "failure"],
    "cost": ["tokens", "budget"],
    "japanese": ["tokenizer", "bigram"],
}

MODES = (
    "bm25",
    "tfidf",
    "hybrid",
    "hybrid_rewrite",
    "hybrid_rewrite_rerank",
    "lsa",
)

# Below this combined score the best match is treated as unreliable and
# the system reports that no reliable source was found. The value sits
# between the best scores observed for unanswerable questions and the
# weakest best scores observed for answerable ones on the sample corpus;
# see the evaluation section of the README.
NO_SOURCE_THRESHOLD = 0.10


def rewrite_query(query: str) -> str:
    """Expand a query with synonyms for any known terms it contains."""
    words = query.lower().split()
    expansions: list[str] = []
    for word in words:
        clean = word.strip("?.!,")
        expansions.extend(SYNONYMS.get(clean, []))
    if not expansions:
        return query
    return query + " " + " ".join(expansions)


class Index:
    """BM25 and TF-IDF statistics over a fixed list of chunks."""

    def __init__(self, chunks: list[Chunk]) -> None:
        self.chunks = chunks
        self.chunk_tokens: list[list[str]] = [
            tokenize(f"{c.heading} {c.text}") for c in chunks
        ]
        self.chunk_tf: list[Counter[str]] = [Counter(t) for t in self.chunk_tokens]
        self.doc_freq: Counter[str] = Counter()
        for tf in self.chunk_tf:
            for term in tf:
                self.doc_freq[term] += 1
        self.n = len(chunks)
        self.avg_len = (
            sum(len(t) for t in self.chunk_tokens) / self.n if self.n else 0.0
        )
        self._lsa_model = None

    def lsa_scores(self, query_tokens: list[str]) -> list[float]:
        """Latent semantic scores, building the LSA model on first use."""
        if self._lsa_model is None:
            from .lsa import LSAModel

            self._lsa_model = LSAModel(self)
        return self._lsa_model.scores(query_tokens)

    def bm25_scores(self, query_tokens: list[str]) -> list[float]:
        k1, b = 1.5, 0.75
        scores: list[float] = []
        for tokens, tf in zip(self.chunk_tokens, self.chunk_tf):
            length = len(tokens) or 1
            score = 0.0
            for term in set(query_tokens):
                if term not in tf:
                    continue
                idf = math.log(1 + (self.n - self.doc_freq[term] + 0.5) / (self.doc_freq[term] + 0.5))
                denom = tf[term] + k1 * (1 - b + b * length / self.avg_len)
                score += idf * (tf[term] * (k1 + 1) / denom)
            scores.append(score)
        return scores

    def tfidf_scores(self, query_tokens: list[str]) -> list[float]:
        query_tf = Counter(query_tokens)

        def vector(tf: Counter[str]) -> dict[str, float]:
            return {
                term: (1 + math.log(count)) * math.log(1 + self.n / (1 + self.doc_freq[term]))
                for term, count in tf.items()
            }

        query_vec = vector(query_tf)
        query_norm = math.sqrt(sum(v * v for v in query_vec.values())) or 1.0
        scores: list[float] = []
        for tf in self.chunk_tf:
            chunk_vec = vector(tf)
            dot = sum(query_vec[t] * chunk_vec.get(t, 0.0) for t in query_vec)
            chunk_norm = math.sqrt(sum(v * v for v in chunk_vec.values())) or 1.0
            scores.append(dot / (query_norm * chunk_norm))
        return scores


def _saturate(scores: list[float]) -> list[float]:
    """Map unbounded BM25 scores into 0..1 with a saturating curve."""
    return [s / (s + 8.0) if s > 0 else 0.0 for s in scores]


def search(
    index: Index, query: str, mode: str, top_k: int = 5
) -> list[tuple[Chunk, float]]:
    """Return the top chunks for a query under one retrieval mode."""
    if mode not in MODES:
        raise ValueError(f"unknown mode: {mode}")

    effective_query = (
        rewrite_query(query) if mode in ("hybrid_rewrite", "hybrid_rewrite_rerank") else query
    )
    query_tokens = tokenize(effective_query)

    if mode == "lsa":
        ranked = sorted(
            zip(index.chunks, index.lsa_scores(query_tokens)),
            key=lambda pair: pair[1],
            reverse=True,
        )
        return ranked[:top_k]

    bm25 = index.bm25_scores(query_tokens)
    tfidf = index.tfidf_scores(query_tokens)

    if mode == "bm25":
        combined = bm25
    elif mode == "tfidf":
        combined = tfidf
    elif mode in ("hybrid", "hybrid_rewrite"):
        sat_bm25 = _saturate(bm25)
        combined = [0.5 * a + 0.5 * b for a, b in zip(sat_bm25, tfidf)]
    else:
        # Rerank: a second pass over the hybrid candidates that adds an
        # exact phrase bonus on top of the two base scores.
        sat_bm25 = _saturate(bm25)
        phrase = query.lower().strip()
        combined = []
        for chunk, b_score, t_score in zip(index.chunks, sat_bm25, tfidf):
            bonus = 0.2 if phrase and phrase in chunk.text.lower() else 0.0
            combined.append(0.3 * b_score + 0.5 * t_score + bonus)

    ranked = sorted(
        zip(index.chunks, combined), key=lambda pair: pair[1], reverse=True
    )
    return ranked[:top_k]
