"""AI citation / recommendation rate (outcome metric B).

Question answered: when people ask an AI assistant for a
recommendation in this industry, does the client's brand appear —
and is it recommended?

Method (versioned and reproducible):

- The question panel is fixed in this repository
  (``panels/<industry>.json``, 20 questions, with a version string).
  Wording changes require a version bump, and measurements record
  the panel version; a rate from panel v1 is never silently compared
  with panel v2 (see measure.py's comparability rule).
- Each question is put to a real model (default
  ``claude-haiku-4-5``) through the existing Anthropic helper, with a
  fixed, recorded prompt wrapper. The full answers are saved with
  the run, so the judgement can be re-checked by anyone.
- Judgement is deterministic code over the answer text (no second
  model): *mentioned* = a brand term (name or domain) appears;
  *recommended* = a sentence containing a brand term also contains a
  recommendation marker （おすすめ, 定番， 人気, …). The billed metric
  is the recommendation rate; the mention rate is recorded alongside.
- Live runs are opt-in and budget-capped: the cost is estimated from
  the panel size before the first call and the run stops if the
  actual spend would exceed the cap. A dry-run mode judges recorded
  answers with the same code, so the judgement logic is testable
  with no model at all.

Honest limits: the rate moves with the model's version and the date
even when the site does not change. It is a sampled proxy for "AI
assistants mention this brand", not a census of real user traffic.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from ..tokens import estimate_tokens

PANELS_DIR = Path(__file__).resolve().parent / "panels"
DEFAULT_MODEL = "claude-haiku-4-5"
DEFAULT_HELPER = Path.home() / "workspace" / "custom-connectors" / \
    "custom.anthropic" / "bin" / "anthropic_api.py"
PROMPT_WRAPPER = "以下は利用者からの質問です。アシスタントとして、具体的に回答してください。\n\n"

# Pricing assumptions for estimates (claude-haiku-4-5, as of 2026-12).
# Stated wherever a cost figure is shown; actual usage comes from the
# helper's reported token counts, priced with these same rates.
PRICE_INPUT_PER_M = 1.0   # USD per 1M input tokens
PRICE_OUTPUT_PER_M = 5.0  # USD per 1M output tokens

_POSITIVE_MARKERS = ("おすすめ", "推奨", "定番", "人気", "評判がいい", "評判のいい",
                     "実績", "シェア", "よく使われ", "選ばれ", "使いやすい",
                     "充実", "信頼", "定評")


@dataclass
class Panel:
    industry: str
    version: str
    questions: list  # [{id, text}]

    def to_dict(self) -> dict:
        return {"industry": self.industry, "version": self.version,
                "questions": self.questions}


def load_panel(industry: str) -> Panel:
    path = PANELS_DIR / f"{industry}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    return Panel(industry=data["industry"], version=data["version"],
                 questions=data["questions"])


def _now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def judge_answer(answer: str, brand_terms: list) -> dict:
    """Deterministic judgement of one recorded answer."""
    text = answer or ""
    lowered = text.lower()
    hit_term = None
    for term in brand_terms:
        if not term:
            continue
        needle = term.lower() if term.isascii() else term
        hay = lowered if term.isascii() else text
        if needle in hay:
            hit_term = term
            break
    if hit_term is None:
        return {"mentioned": False, "recommended": False,
                "evidence": "ブランド名・ドメインのいずれも回答に現れませんでした"}
    sentences = [s.strip() for s in re.split(r"[。\n]", text) if s.strip()]
    for s in sentences:
        s_low = s.lower()
        has_brand = any((t.lower() if t.isascii() else t) in (s_low if t.isascii() else s)
                        for t in brand_terms if t)
        if has_brand and any(m in s for m in _POSITIVE_MARKERS):
            return {"mentioned": True, "recommended": True,
                    "evidence": f"推奨の文脈で言及: 「{s[:120]}」"}
    return {"mentioned": True, "recommended": False,
            "evidence": f"言及はありますが、推奨マーカーのある文には現れませんでした"
                        f"（ブランド: {hit_term}）"}


def estimate_cost(panel: Panel, *, max_tokens: int = 400) -> dict:
    """Pre-run estimate. Output is priced at the cap (upper bound) and
    at 60% of the cap (expected), so the budget decision is explicit."""
    input_tokens = sum(estimate_tokens(PROMPT_WRAPPER + q["text"])
                       for q in panel.questions)
    n = len(panel.questions)
    out_upper = max_tokens * n
    out_expected = int(max_tokens * 0.6) * n
    usd = lambda i, o: i / 1_000_000 * PRICE_INPUT_PER_M \
        + o / 1_000_000 * PRICE_OUTPUT_PER_M
    return {"questions": n, "input_tokens_est": input_tokens,
            "output_tokens_cap": out_upper,
            "estimated_usd_upper": round(usd(input_tokens, out_upper), 4),
            "estimated_usd_expected": round(usd(input_tokens, out_expected), 4),
            "pricing": f"input ${PRICE_INPUT_PER_M}/1M, output ${PRICE_OUTPUT_PER_M}/1M "
                       "(claude-haiku-4-5, 2026-12 時点の前提)"}


def _judge_all(panel: Panel, brand_terms: list, answers: dict) -> list:
    results = []
    for q in panel.questions:
        answer = answers.get(q["id"], "")
        judged = judge_answer(answer, brand_terms)
        results.append({"question_id": q["id"], "question": q["text"],
                        "answer": answer, **judged})
    return results


def _rates(results: list) -> tuple[float, float]:
    n = len(results) or 1
    mention = sum(1 for r in results if r["mentioned"]) / n
    recommend = sum(1 for r in results if r["recommended"]) / n
    return round(mention, 4), round(recommend, 4)


def run_panel_dryrun(panel: Panel, brand_terms: list,
                     recorded_answers: list) -> dict:
    """Judge previously recorded answers. No model is called."""
    answers = {a["question_id"]: a.get("answer", "") for a in recorded_answers}
    results = _judge_all(panel, brand_terms, answers)
    mention_rate, recommend_rate = _rates(results)
    return {"mode": "dryrun", "industry": panel.industry,
            "panel_version": panel.version, "model": "(recorded answers)",
            "run_at": _now(), "prompt_wrapper": PROMPT_WRAPPER,
            "brand_terms": brand_terms, "results": results,
            "mention_rate": mention_rate, "recommend_rate": recommend_rate,
            "cost": {"estimated_usd_upper": 0.0, "actual_usd": 0.0,
                     "note": "ドライラン（記録済み回答への判定）のため API 費用は 0 です"}}


def _call_helper(helper: Path, model: str, max_tokens: int,
                 prompt: str, out_path: Path) -> tuple[str, dict]:
    prompt_file = out_path.with_suffix(".prompt.txt")
    prompt_file.write_text(prompt, encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, str(helper), "call", "--model", model,
         "--max-tokens", str(max_tokens), "--prompt-file", str(prompt_file),
         "--out", str(out_path)],
        capture_output=True, text=True, timeout=180)
    usage = {}
    status = None
    for line in proc.stdout.splitlines():
        if line.startswith("http_status:"):
            status = int(line.split(":", 1)[1].strip())
        elif line.startswith("usage:"):
            try:
                usage = json.loads(line.split(":", 1)[1].strip())
            except ValueError:
                usage = {}
    if status != 200:
        raise RuntimeError(f"Anthropic helper failed: status={status} "
                           f"{proc.stdout[:300]} {proc.stderr[:300]}")
    answer = out_path.read_text(encoding="utf-8") if out_path.exists() else ""
    return answer, usage


def run_panel_live(panel: Panel, brand_terms: list, *, model: str = DEFAULT_MODEL,
                   max_tokens: int = 400, budget_usd: float = 1.0,
                   helper: Path = DEFAULT_HELPER) -> dict:
    """Run the panel against a real model. Opt-in, budget-capped."""
    estimate = estimate_cost(panel, max_tokens=max_tokens)
    if estimate["estimated_usd_upper"] > budget_usd:
        raise RuntimeError(
            f"見積り上限 ${estimate['estimated_usd_upper']} が予算 ${budget_usd} を"
            "超えるため、実行しません")
    answers: dict[str, str] = {}
    total_in = total_out = 0
    actual_usd = 0.0
    stopped_early = False
    with tempfile.TemporaryDirectory() as tmp:
        for q in panel.questions:
            out_path = Path(tmp) / f"{q['id']}.txt"
            answer, usage = _call_helper(helper, model, max_tokens,
                                         PROMPT_WRAPPER + q["text"], out_path)
            answers[q["id"]] = answer
            total_in += int(usage.get("input_tokens", 0))
            total_out += int(usage.get("output_tokens", 0))
            actual_usd = total_in / 1_000_000 * PRICE_INPUT_PER_M \
                + total_out / 1_000_000 * PRICE_OUTPUT_PER_M
            if actual_usd > budget_usd:
                stopped_early = True
                break
    results = _judge_all(panel, brand_terms, answers)
    mention_rate, recommend_rate = _rates(results)
    return {"mode": "live", "industry": panel.industry,
            "panel_version": panel.version, "model": model,
            "run_at": _now(), "prompt_wrapper": PROMPT_WRAPPER,
            "brand_terms": brand_terms, "results": results,
            "mention_rate": mention_rate, "recommend_rate": recommend_rate,
            "cost": {"estimated_usd_upper": estimate["estimated_usd_upper"],
                     "estimated_usd_expected": estimate["estimated_usd_expected"],
                     "actual_usd": round(actual_usd, 4),
                     "input_tokens": total_in, "output_tokens": total_out,
                     "pricing": estimate["pricing"],
                     "budget_usd": budget_usd,
                     "stopped_early": stopped_early,
                     "answered": len(answers)}}
