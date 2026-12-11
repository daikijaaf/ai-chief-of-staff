"""Approximate token counting (standard library only).

The estimator is deliberately simple and fully documented, because the
token-efficiency check (G10) is defined as a *proxy* for the "agent
tax": how much of what a site serves is markup and boilerplate an agent
must pay to read, relative to the body text it actually needs.

Method
------
Walk the string once:

- Each CJK character (hiragana, katakana, CJK ideographs, fullwidth
  forms) counts as 1 token. Japanese tokenisers emit roughly one token
  per one to two characters; 1 is the conservative (agent-favourable)
  choice and is stated wherever the number is used.
- Each maximal run of other non-space characters counts as
  ``ceil(len(run) / 4)`` tokens (the usual ~4 characters per token
  heuristic for Latin text and code).
- Whitespace separates runs and costs nothing.

The same estimator is applied to the raw HTML source and to the
extracted visible text, so the ratio compares like with like.
"""

from __future__ import annotations

import math

_CJK_RANGES = (
    (0x3040, 0x30FF),  # hiragana + katakana
    (0x3400, 0x4DBF),  # CJK ext A
    (0x4E00, 0x9FFF),  # CJK unified
    (0xF900, 0xFAFF),  # CJK compatibility
    (0xFF01, 0xFF60),  # fullwidth forms
    (0x20000, 0x2A6DF),  # CJK ext B
)


def _is_cjk(ch: str) -> bool:
    cp = ord(ch)
    return any(lo <= cp <= hi for lo, hi in _CJK_RANGES)


def estimate_tokens(text: str) -> int:
    """Return the approximate token count of *text* (see module docstring)."""
    tokens = 0
    run = 0
    for ch in text:
        if _is_cjk(ch):
            if run:
                tokens += math.ceil(run / 4)
                run = 0
            tokens += 1
        elif ch.isspace():
            if run:
                tokens += math.ceil(run / 4)
                run = 0
        else:
            run += 1
    if run:
        tokens += math.ceil(run / 4)
    return tokens


def kana_ratio(text: str) -> float:
    """Fraction of characters that are hiragana/katakana.

    Used to decide whether a page is Japanese-dominant, which gates the
    applicability of the Japanese-language checks. Returns 0.0 for
    empty text.
    """
    if not text:
        return 0.0
    kana = sum(1 for ch in text if 0x3040 <= ord(ch) <= 0x30FF)
    return kana / len(text)
