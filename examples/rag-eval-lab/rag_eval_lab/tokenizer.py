"""Tokenization for mixed English and Japanese text.

English text is split into lowercase alphanumeric words. Japanese text has
no spaces between words, so runs of CJK characters are turned into
character bigrams, a standard lightweight approach for keyword retrieval
when a morphological analyzer is not available. A production system for
Japanese should replace this with a real tokenizer such as Lindera.
"""

from __future__ import annotations

import re

_WORD_RE = re.compile(r"[a-z0-9]+")
# Hiragana, katakana, and CJK ideographs.
_CJK_RE = re.compile(r"[぀-ヿ一-鿿]+")

# Common English stopwords carry no retrieval signal and would otherwise
# let unrelated questions score above zero on shared filler words.
STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been",
    "what", "how", "why", "when", "where", "which", "who", "whom",
    "do", "does", "did", "can", "could", "should", "would",
    "i", "you", "he", "she", "it", "we", "they", "me", "my", "your",
    "of", "to", "in", "on", "for", "with", "and", "or", "not", "no",
    "at", "by", "from", "as", "if", "than", "then", "so", "such",
}


def tokenize(text: str) -> list[str]:
    """Return retrieval tokens for a piece of text."""
    lowered = text.lower()
    tokens: list[str] = [w for w in _WORD_RE.findall(lowered) if w not in STOPWORDS]
    for run in _CJK_RE.findall(text):
        if len(run) == 1:
            tokens.append(run)
        else:
            tokens.extend(run[i : i + 2] for i in range(len(run) - 1))
    return tokens


def count_tokens(text: str) -> int:
    """Approximate token count used for chunk sizing.

    Counts Latin words plus individual CJK characters. This is a sizing
    heuristic for chunking, not a model specific token count.
    """
    words = len(_WORD_RE.findall(text.lower()))
    cjk_chars = sum(len(run) for run in _CJK_RE.findall(text))
    return words + cjk_chars
