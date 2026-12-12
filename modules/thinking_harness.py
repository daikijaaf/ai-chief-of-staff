"""Thinking harness: deep thinking as enforced default, not advice.

Diagnosis (why shallow answers happen): the chain scheduler ordered
steps but never inspected content; no gate rejected an answer missing
premise fates, evidence, counterargument, or quantitative degree;
speed pressure therefore won. This module adds the missing gates.

Owner thought hierarchy (22 steps), dynamically ordered by
credibility/impact/uncertainty/risk/time via modules.chain.
"""
from __future__ import annotations
import re
from dataclasses import dataclass, field

CHAIN_22 = ["inventory","retrospective","premise_attack","evidence",
 "consideration","deep_dive","counterargument","discussion","minority",
 "uncertainty","re_evaluation","cost","risk","time_estimate",
 "conclusion","third_party_evaluation","backtest","minimization",
 "decision","reflection","learning","evolution"]

# Substantial-work triggers: any hit forces deep mode by default.
DEEP_TRIGGERS = ("定義","完璧","戦略","評価","判断","設計","なぜ","深く",
 "definition","strategy","evaluate","design","why","perfection",
 "should we","tradeoff","risk")
SHALLOW_OK = ("何時","どこ","リンク","ありがとう","ok","はい")

@dataclass
class AnswerAudit:
    score: int; passed: bool; missing: list; depth: str

def required_depth(prompt: str) -> str:
    p = prompt.lower()
    if any(t in p for t in DEEP_TRIGGERS): return "deep"
    if len(prompt) > 120: return "deep"
    return "light"

# Evidence gate: each element must be present in a deep answer.
GATES = {
 "premise_fates": r"(survived|fallen|undecided|生き残|倒れた|未決|前提.*(生死|判定))",
 "evidence": r"(証拠|evidence|実測|measured|backtest|バックテスト|\d+/\d+)",
 "counterargument": r"(反論|反証|counter|少数意見|minority)",
 "quantitative": r"\d+(\.\d+)?\s*(点|%|件|分|/100)",
 "uncertainty": r"(不確実|uncertain|未測定|unmeasured|限界|limit)",
 "cost_risk_time": r"(コスト|リスク|経過|見込み|cost|risk|elapsed|estimate)",
}

def audit_answer(text: str, depth: str = "deep") -> AnswerAudit:
    if depth == "light":
        return AnswerAudit(100, True, [], depth)
    missing = [k for k, pat in GATES.items()
               if not re.search(pat, text, re.I)]
    # Length floor: a deep answer under 150 chars cannot carry gates.
    if len(text) < 150: missing.append("substance_length")
    score = round(100 * (len(GATES) + 1 - len(missing)) / (len(GATES) + 1))
    return AnswerAudit(score, not missing, missing, depth)

def empty_spin(cycles: list) -> bool:
    """Stop when 2 consecutive cycles add no new evidence."""
    if len(cycles) < 2: return False
    return all(not c.get("new_evidence") for c in cycles[-2:])

def deep_prompt(task: str, credibility=0.5, uncertainty=0.5,
                risk=0.5, impact=0.5, time_budget=60) -> str:
    """Generate the enforced thinking scaffold for a task."""
    from modules.chain import Step, schedule
    steps = [Step(name=n, credibility=credibility,
                  uncertainty=uncertainty, risk=risk, impact=impact,
                  cost_minutes=5.0) for n in CHAIN_22]
    plan = schedule(steps, time_budget_minutes=time_budget)
    order = [o["step"] for o in plan["order"]
             if o["action"] in ("run", "deepen")]
    return (f"Task: {task}\nDepth: deep (enforced)\n"
            f"Chain order (dynamic): {' -> '.join(order)}\n"
            "Gates: premise fates stated; evidence cited; "
            "counterargument + minority preserved; quantitative degree; "
            "uncertainty named; cost/risk/elapsed+estimate reported; "
            "no claim without evidence; stop on empty spin.")
