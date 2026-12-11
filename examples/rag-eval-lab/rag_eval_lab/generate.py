"""Opt-in real-model answer generation (requirement R3, C1 route (a)).

The default evaluation path uses no language model at all. This module
adds an optional generation step on top of the deterministic retrieval:
given a question and the chunks a retrieval mode returned, a real model
(Anthropic claude-haiku-4-5) writes a short answer and must state the
chunk IDs it used. A second, separate model call then checks whether
the answer's claims are supported by the chunks it cited (stage 2 of
the C12 outcome unit).

The model is called through the custom.anthropic helper CLI
(anthropic_api.py), never by reading a credential directly. The pure
formatting functions in this module (prompt building, citation
extraction, verdict parsing) are unit tested; the API call itself is
not part of the test suite.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from .chunking import Chunk

MODEL = "claude-haiku-4-5"
HELPER = Path(
    os.environ.get(
        "RAG_EVAL_ANTHROPIC_HELPER",
        Path.home()
        / "workspace/custom-connectors/custom.anthropic/bin/anthropic_api.py",
    )
)

CITED_LINE_RE = re.compile(r"^Cited:\s*(.+)$", re.MULTILINE)
VERDICT_RE = re.compile(r"Verdict:\s*(unsupported|supported)", re.IGNORECASE)
CHUNK_ID_RE = re.compile(r"[0-9A-Za-z][0-9A-Za-z_-]*#\d+")


def format_sources(sources: list[tuple[str, Chunk]]) -> str:
    """Render (chunk_id, chunk) pairs as the source block of a prompt."""
    blocks = []
    for chunk_id, chunk in sources:
        blocks.append(f"[{chunk_id}] {chunk.heading}\n{chunk.text}")
    return "\n\n".join(blocks)


def build_generation_prompt(question: str, sources: list[tuple[str, Chunk]]) -> str:
    """Prompt asking for a short answer grounded only in the sources.

    The model must end with a "Cited:" line naming the chunk IDs it
    actually used, so the cited set can be extracted mechanically and
    checked in stage 2.
    """
    return f"""Answer the question using only the sources listed below.

Question: {question}

Sources:
{format_sources(sources)}

Rules:
- Use only facts stated in the sources. Do not use outside knowledge.
- If the sources do not contain the answer, reply with exactly:
  The sources do not contain the answer.
- Keep the answer to at most 3 sentences.
- End your reply with exactly one final line in this form:
  Cited: <chunk id>, <chunk id>
  listing only the source ids you actually used, separated by commas."""


def extract_citations(answer_text: str) -> list[str]:
    """Extract the chunk IDs from the answer's final "Cited:" line.

    Returns an empty list when the line is missing or names no chunk
    ID. When several Cited lines exist, the last one wins.
    """
    matches = CITED_LINE_RE.findall(answer_text)
    if not matches:
        return []
    return CHUNK_ID_RE.findall(matches[-1])


def strip_citation_line(answer_text: str) -> str:
    """Remove the trailing Cited line, leaving the answer body."""
    lines = [ln for ln in answer_text.strip().splitlines() if not ln.startswith("Cited:")]
    return "\n".join(lines).strip()


def build_check_prompt(
    question: str, answer_text: str, cited_sources: list[tuple[str, Chunk]]
) -> str:
    """Prompt for the stage-2 support check, run as a separate call.

    The checker sees the question, the answer body (citation line
    removed) and only the chunks the answer cited. It judges whether
    every factual claim in the answer is supported by those chunks.
    """
    return f"""You are checking whether an answer is fully supported by the sources it cites.

Question: {question}

Answer:
{strip_citation_line(answer_text)}

Cited sources:
{format_sources(cited_sources)}

Task: decide whether every factual claim in the answer is stated in,
or follows directly from, the cited sources alone. Claims that need
outside knowledge, or that appear only in some other source not listed
here, count as unsupported. Numbers, names and conditions must match
the cited sources.

Reply with exactly one of these two first lines:
Verdict: supported
Verdict: unsupported
Then add one short sentence: name the unsupported claim, or state that
all claims are supported."""


def parse_verdict(check_text: str) -> bool | None:
    """Parse the checker reply: True supported, False unsupported, None unparsed."""
    match = VERDICT_RE.search(check_text)
    if match is None:
        return None
    return match.group(1).lower() == "supported"


def call_model(prompt: str, max_tokens: int) -> dict:
    """Call the Anthropic API through the custom.anthropic helper CLI.

    Returns a dict with http_status, the model ID the API reported,
    the token usage, and the response text (empty on failure).
    """
    with tempfile.TemporaryDirectory() as tmp:
        prompt_file = Path(tmp) / "prompt.txt"
        out_file = Path(tmp) / "response.txt"
        prompt_file.write_text(prompt, encoding="utf-8")
        proc = subprocess.run(
            [
                sys.executable,
                str(HELPER),
                "call",
                "--model",
                MODEL,
                "--max-tokens",
                str(max_tokens),
                "--prompt-file",
                str(prompt_file),
                "--out",
                str(out_file),
            ],
            capture_output=True,
            text=True,
            timeout=360,
        )
        text = out_file.read_text(encoding="utf-8") if out_file.exists() else ""
    status = None
    model = None
    usage: dict = {}
    for line in proc.stdout.splitlines():
        if line.startswith("http_status:"):
            status = int(line.split(":", 1)[1].strip())
        elif line.startswith("model:"):
            model = line.split(":", 1)[1].strip()
        elif line.startswith("usage:"):
            usage = json.loads(line.split(":", 1)[1].strip())
    if status != 200:
        raise RuntimeError(
            f"anthropic helper failed: status={status} stdout={proc.stdout[:500]} "
            f"stderr={proc.stderr[:500]}"
        )
    return {"http_status": status, "model": model, "usage": usage, "text": text}
