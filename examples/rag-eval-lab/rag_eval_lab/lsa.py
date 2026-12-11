"""Latent semantic analysis: a local, standard-library semantic index.

The lab's other modes match on terms. This one compresses the TF-IDF
term-by-chunk matrix with a truncated singular value decomposition,
so chunks and queries are compared as vectors in a low-dimensional
latent space where terms that co-occur across the corpus pull their
chunks together. It is the classic pre-neural form of embedding
retrieval: no external API, no model download, no third-party code.

Implementation notes:

- Term weights are exactly the TF-IDF weights retrieval.py uses, so
  the only difference from the tfidf mode is the compression.
- The SVD is computed from the chunk-by-chunk Gram matrix (A^T A,
  small because the corpus is small) by power iteration with
  deflation, with a fixed seed so results are deterministic.
- The vector store is in memory: each chunk keeps its latent vector
  (row of V * S), and a query is folded in with q^T U / s before a
  cosine comparison.
"""

from __future__ import annotations

import math
import random
from collections import Counter

DEFAULT_RANK = 16
_SEED = 20261206


def _tfidf_weight(count: int, doc_freq: int, n: int) -> float:
    return (1 + math.log(count)) * math.log(1 + n / (1 + doc_freq))


def _power_eigen(
    matrix: list[list[float]], rank: int, iterations: int = 300
) -> tuple[list[float], list[list[float]]]:
    """Top eigenpairs of a symmetric matrix, by power iteration.

    Returns (eigenvalues, eigenvectors) with the eigenvectors as
    column vectors (each a list over rows). Deflation removes each
    found component before the next round. The start vector is drawn
    from a fixed-seed generator, so the result is deterministic.
    """
    n = len(matrix)
    work = [row[:] for row in matrix]
    rng = random.Random(_SEED)
    values: list[float] = []
    vectors: list[list[float]] = []
    for _ in range(rank):
        vec = [rng.uniform(-1.0, 1.0) for _ in range(n)]
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        vec = [v / norm for v in vec]
        for _ in range(iterations):
            nxt = [sum(work[i][j] * vec[j] for j in range(n)) for i in range(n)]
            norm = math.sqrt(sum(v * v for v in nxt))
            if norm < 1e-14:
                break
            vec = [v / norm for v in nxt]
        gram_vec = [sum(matrix[i][j] * vec[j] for j in range(n)) for i in range(n)]
        value = sum(vec[i] * gram_vec[i] for i in range(n))
        if value <= 1e-12:
            break
        values.append(value)
        vectors.append(vec)
        for i in range(n):
            for j in range(n):
                work[i][j] -= value * vec[i] * vec[j]
    return values, vectors


class LSAModel:
    """Truncated-SVD latent space over one retrieval Index."""

    def __init__(self, index, rank: int = DEFAULT_RANK) -> None:
        self.n = index.n
        self.rank = 0
        self._singular: list[float] = []
        # Latent chunk vectors: doc_vectors[i] is chunk i in latent space.
        self.doc_vectors: list[list[float]] = []
        # Term fold-in vectors: term -> its row of U (one value per component).
        self._u: dict[str, list[float]] = {}
        self._doc_freq = index.doc_freq
        if self.n == 0:
            return

        # Term weights per chunk, same formula as the tfidf mode.
        weights: list[dict[str, float]] = [
            {
                term: _tfidf_weight(count, index.doc_freq[term], self.n)
                for term, count in tf.items()
            }
            for tf in index.chunk_tf
        ]

        # Gram matrix G = A^T A over chunks.
        gram = [[0.0] * self.n for _ in range(self.n)]
        term_docs: dict[str, list[tuple[int, float]]] = {}
        for doc_idx, doc_weights in enumerate(weights):
            for term, w in doc_weights.items():
                term_docs.setdefault(term, []).append((doc_idx, w))
        for postings in term_docs.values():
            for i, wi in postings:
                row = gram[i]
                for j, wj in postings:
                    row[j] += wi * wj

        values, vectors = _power_eigen(gram, min(rank, self.n))
        self.rank = len(values)
        self._singular = [math.sqrt(v) for v in values]
        self.doc_vectors = [
            [vectors[k][i] * self._singular[k] for k in range(self.rank)]
            for i in range(self.n)
        ]
        self._doc_norms = [
            math.sqrt(sum(v * v for v in vec)) or 1.0 for vec in self.doc_vectors
        ]
        # U = A V / s, per term.
        for term, postings in term_docs.items():
            row = []
            for k in range(self.rank):
                total = sum(w * vectors[k][i] for i, w in postings)
                row.append(total / self._singular[k])
            self._u[term] = row

    def scores(self, query_tokens: list[str]) -> list[float]:
        """Cosine similarity of the folded-in query to every chunk."""
        if self.n == 0 or self.rank == 0:
            return [0.0] * self.n
        query_tf = Counter(query_tokens)
        query_lat = [0.0] * self.rank
        for term, count in query_tf.items():
            u_row = self._u.get(term)
            if u_row is None:
                continue
            w = _tfidf_weight(count, self._doc_freq[term], self.n)
            for k in range(self.rank):
                query_lat[k] += w * u_row[k] / self._singular[k]
        query_norm = math.sqrt(sum(v * v for v in query_lat)) or 1.0
        scores: list[float] = []
        for i in range(self.n):
            dot = sum(
                query_lat[k] * self.doc_vectors[i][k] for k in range(self.rank)
            )
            scores.append(dot / (query_norm * self._doc_norms[i]))
        return scores
