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
 "vertical_layer": r"(縦|階層|vertical|信号|感情|知覚|記憶|認知|メタ認知|自我)",
 "lateral_move": r"(横|水平|ラテラル|lateral|前提ずらし|類推|逆転|制約除去|ランダム投入|analogy|inversion)",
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
            "no claim without evidence; stop on empty spin.\n"
            "Frame: vertical 7 layers (signal/affect/perception/"
            "memory/cognition/metacognition/identity) for depth; "
            "horizontal lateral moves (premise_shift/analogy/"
            "inversion/random_entry/constraint_removal) at the same "
            "layer for jumps; procedure 10 for work discipline; "
            "lateral generates, vertical verifies via evidence + "
            "premise fate + counterargument return gate.")

# --- Thinking frame v2: vertical x horizontal x procedure x chain ---
# Vertical (縦): 7-layer model of human thought/mind/cognition.
# Depth axis: descend for causes/signals, ascend for meaning/will.
VERTICAL_7 = [
 ("signal","感覚・信号","What raw signal arrived?","noise read as fact"),
 ("affect","感情・情動","What feeling is steering attention?","mood mistaken for evidence"),
 ("perception","知覚・注意","What is selected, what is ignored?","salience bias, blind spots"),
 ("memory","記憶・信念","What prior belief is doing the seeing?","anchoring, stale premises"),
 ("cognition","認知・推論","What follows, what would falsify it?","valid logic on false premises"),
 ("metacognition","メタ認知・価値","How sure am I, what do I value here?","overconfidence, value smuggling"),
 ("identity","自我・意志","Who am I being, what do I will?","direction drift, empty spinning"),
]
# Horizontal (横, 水平層): lateral moves at the SAME vertical layer.
# Lateral generates hypotheses only; conclusions require return to
# vertical verification (evidence + premise fate + counterargument).
LATERAL_MOVES = {
 "premise_shift": "Replace one load-bearing premise; re-derive.",
 "analogy": "Map from a distant domain; state the disanalogy.",
 "inversion": "Negate goal/constraint; design the failure first.",
 "random_entry": "Force-connect an unrelated stimulus.",
 "constraint_removal": "Remove one constraint; mark which are real.",
}
# Procedure (手順): 10-layer work discipline, mapped to vertical layer.
PROCEDURE_10 = [
 ("inventory",3),("retrospective",4),("premise_attack",6),
 ("evidence",1),("consideration",5),("deep_dive",5),
 ("counterevidence",5),("minority",6),("uncertainty",6),
 ("redefinition",7),
]

def lateral_trigger(credibility=0.5, uncertainty=0.5, stuck_cycles=0,
                    unanimous=False) -> bool:
    """Jump sideways when vertical descent is likely trapped."""
    return (credibility < 0.5 or uncertainty > 0.6
            or stuck_cycles >= 2 or unanimous)

def weave_plan(task, credibility=0.5, uncertainty=0.5, risk=0.5,
               impact=0.5, time_budget=60, stuck_cycles=0,
               unanimous=False) -> dict:
    """Traversal coordinates (procedure x vertical x lateral) priced
    by the dynamic 22-step chain. Lateral budget capped at 30% of
    time; minimum one lateral move in deep work (premise_attack)."""
    jump = lateral_trigger(credibility, uncertainty, stuck_cycles,
                           unanimous)
    moves = list(LATERAL_MOVES)
    traversal = []
    for i, (step, layer) in enumerate(PROCEDURE_10):
        lateral = None
        if step == "premise_attack":
            lateral = "premise_shift"  # always: cheapest trap-breaker
        elif jump and step in ("consideration", "deep_dive",
                               "counterevidence"):
            lateral = {"consideration": "analogy",
                       "deep_dive": "constraint_removal",
                       "counterevidence": "inversion"}[step]
        traversal.append({"procedure": step, "vertical_layer": layer,
                          "vertical": VERTICAL_7[layer-1][0],
                          "lateral": lateral,
                          "return_gate": ("evidence+premise_fate+counter"
                                          if lateral else None)})
    return {"task": task, "traversal": traversal,
            "lateral_triggered": jump,
            "lateral_budget_minutes": round(time_budget * (0.30 if jump
                                                           else 0.10), 1),
            "chain_22": CHAIN_22,
            "rule": "lateral generates, vertical verifies; no lateral "
                    "candidate reaches conclusion without return gate"}

def verify_lateral(candidate: dict) -> dict:
    """Return-to-vertical gate. Candidate needs evidence, a stated
    premise fate, and a counterargument; else it stays a hypothesis."""
    missing = [k for k in ("evidence", "premise_fate", "counterargument")
               if not candidate.get(k)]
    if candidate.get("premise_fate") not in ("survived", "fallen",
                                             "undecided", None):
        missing.append("premise_fate_value")
    return {"accepted": not missing, "missing": missing,
            "status": "conclusion-eligible" if not missing
                      else "hypothesis-only"}

def frame_coverage(trace: list) -> dict:
    """Quantitative coverage of a thinking trace (list of dicts with
    vertical_layer / lateral / procedure / lateral_outcome)."""
    v = {t.get("vertical_layer") for t in trace} - {None}
    h = {t.get("lateral") for t in trace} - {None}
    p = {t.get("procedure") for t in trace} - {None}
    gen = [t for t in trace if t.get("lateral")]
    survived = [t for t in gen
                if t.get("lateral_outcome") == "survived"]
    return {"vertical": f"{len(v)}/7", "lateral": f"{len(h)}/5",
            "procedure": f"{len(p)}/10",
            "lateral_yield": (f"{len(survived)}/{len(gen)}"
                              if gen else "0/0"),
            "lateral_stop": len(gen) >= 5 and not survived}
