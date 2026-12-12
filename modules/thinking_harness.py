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
            "Frame 2x: vertical 14 sublayers (7 cognition layers "
            "split in two: raw_capture/signal_validation, "
            "affect_detection/affect_appraisal, attention_selection/"
            "perception_framing, episodic_recall/belief_prior, "
            "inference/falsification, confidence_calibration/"
            "value_judgment, self_model/will_commitment); horizontal "
            "10 lateral variants (premise_replace/premise_relax, "
            "analogy_domain/analogy_scale, inversion_outcome/"
            "inversion_process, random_stimulus/random_persona, "
            "constraint_remove/constraint_add) at the same sublayer; "
            "procedure 10 for work discipline; every transition "
            "gated (evidence + premise fate + counterargument + "
            "credibility + cost/risk/time, empty spin blocks); "
            "lateral generates hypothesis only, return gate decides "
            "conclusion.")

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

# --- Thinking frame v3: 2x human layers, gates at every transition ---
# Owner direction: thinking at twice the human layer count, gates
# included. Each of the 7 cognition layers splits into 2 named
# sublayers (14 vertical); each of the 5 lateral moves splits into
# 2 variants (10 horizontal). Splitting alone is not depth: every
# transition (vertical up/down, lateral jump, lateral return) must
# pass a gate: evidence, premise fate, counterargument, credibility,
# cost/risk/time, and no empty spinning. Lateral output stays
# hypothesis-only until the return gate passes.
VERTICAL_14 = [
 # (id, parent7, ja, question, failure mode)
 ("raw_capture","signal","生信号捕捉","What arrived, verbatim, with source+time?","paraphrase stored as fact"),
 ("signal_validation","signal","信号検証","Is it signal or noise; how fresh, how sourced?","noise promoted to evidence"),
 ("affect_detection","affect","感情検出","What observable affect signal is present?","inferred feeling treated as fact"),
 ("affect_appraisal","affect","感情評価","Valence/arousal, and what is it steering?","mood mistaken for evidence"),
 ("attention_selection","perception","注意選択","What is selected for attention, and why?","salience bias"),
 ("perception_framing","perception","知覚枠組み","What frame, and what does it exclude?","blind spots invisible to self"),
 ("episodic_recall","memory","記憶想起","Which episodes/logs are being recalled?","cherry-picked memory"),
 ("belief_prior","memory","信念・事前確率","What prior belief/credibility does the seeing?","anchoring, stale premises"),
 ("inference","cognition","推論","What follows from premises + evidence?","valid logic on false premises"),
 ("falsification","cognition","反証可能性","What would falsify this; was it sought?","unfalsifiable claim"),
 ("confidence_calibration","metacognition","確信較正","How sure, against what base rate/track record?","overconfidence"),
 ("value_judgment","metacognition","価値判断","What value decides ties; is it owner's?","value smuggling"),
 ("self_model","identity","自己モデル","Who am I being in this; consistent with soul?","direction drift"),
 ("will_commitment","identity","意志・決定","What do I will/decide, and what stops me?","empty spinning, no decision"),
]
LATERAL_10 = {
 # variant -> (parent5, description)
 "premise_replace": ("premise_shift","Replace one load-bearing premise; re-derive."),
 "premise_relax": ("premise_shift","Weaken a premise to probabilistic; re-price."),
 "analogy_domain": ("analogy","Map from a distant domain; state the disanalogy."),
 "analogy_scale": ("analogy","Change scale/time horizon 10x; what breaks?"),
 "inversion_outcome": ("inversion","Negate the goal; design the failure first."),
 "inversion_process": ("inversion","Reverse the process order; start from the end."),
 "random_stimulus": ("random_entry","Force-connect an unrelated stimulus."),
 "random_persona": ("random_entry","Third-person view: advise another as if theirs."),
 "constraint_remove": ("constraint_removal","Remove one constraint; mark which are real."),
 "constraint_add": ("constraint_removal","Add a hard constraint; what survives is core."),
}
# Procedure 10 mapped onto sublayers (index into VERTICAL_14, 1-based)
PROCEDURE_10_SUB = [
 ("inventory",5),("retrospective",7),("premise_attack",8),
 ("evidence",2),("consideration",9),("deep_dive",9),
 ("counterevidence",10),("minority",12),("uncertainty",11),
 ("redefinition",14),
]
GATE_REQUIRED = ("evidence","premise_fate","counterargument",
                 "credibility","cost_risk_time")

def transition_gate(artifact: dict, from_ref: str, to_ref: str,
                    kind: str = "vertical",
                    cycles_without_evidence: int = 0) -> dict:
    """Gate at every layer transition. kind: vertical (up/down),
    lateral_jump (hypothesis generation, lighter: premise named),
    lateral_return (full gate, conclusion eligibility).
    Artifact must carry evidence, premise_fate, counterargument,
    credibility in [0,1], cost_risk_time {cost,risk,time_estimate}.
    Empty spin: >=2 cycles without new evidence blocks transition."""
    if kind == "lateral_jump":
        missing = [k for k in ("premise_named",) if not artifact.get(k)]
        return {"passed": not missing, "missing": missing,
                "from": from_ref, "to": to_ref, "kind": kind,
                "status": "hypothesis" if not missing else "blocked"}
    missing = [k for k in GATE_REQUIRED if artifact.get(k) in (None,"")]
    if artifact.get("premise_fate") not in ("survived","fallen",
                                           "undecided",None):
        missing.append("premise_fate_value")
    c = artifact.get("credibility")
    if c is not None and not (isinstance(c,(int,float)) and 0 <= c <= 1):
        missing.append("credibility_range")
    crt = artifact.get("cost_risk_time") or {}
    if crt and any(crt.get(k) is None
                   for k in ("cost","risk","time_estimate")):
        missing.append("cost_risk_time_fields")
    if cycles_without_evidence >= 2 and not artifact.get("new_evidence"):
        missing.append("empty_spin")
    passed = not missing
    return {"passed": passed, "missing": missing, "from": from_ref,
            "to": to_ref, "kind": kind,
            "status": ("conclusion-eligible" if passed
                       and kind == "lateral_return"
                       else "advance" if passed else "blocked")}

def traverse_plan_2x(task, credibility=0.5, uncertainty=0.5, risk=0.5,
                     impact=0.5, time_budget=60, stuck_cycles=0,
                     unanimous=False) -> dict:
    """14 vertical x 10 lateral traversal: procedure steps land on
    named sublayers; lateral variants assigned when triggered
    (premise_replace minimum in deep work); every step carries its
    transition gate spec. Lateral budget cap 30%/10% as before."""
    jump = lateral_trigger(credibility, uncertainty, stuck_cycles,
                           unanimous)
    assign = {"premise_attack":"premise_replace",
              "consideration":"analogy_domain",
              "deep_dive":"constraint_remove",
              "counterevidence":"inversion_outcome",
              "minority":"random_persona",
              "uncertainty":"premise_relax"}
    traversal = []
    prev = None
    for step, sub in PROCEDURE_10_SUB:
        layer_id, parent, ja, q, fail = VERTICAL_14[sub-1]
        lateral = assign.get(step) if (jump or step=="premise_attack") \
            else None
        traversal.append({
            "procedure": step, "sublayer": sub, "vertical": layer_id,
            "parent7": parent, "ja": ja, "question": q,
            "lateral": lateral,
            "lateral_parent": (LATERAL_10[lateral][0] if lateral
                               else None),
            "gate_in": {"from": prev, "to": layer_id,
                        "kind": "vertical",
                        "requires": list(GATE_REQUIRED)},
            "return_gate": ({"kind":"lateral_return",
                             "requires": list(GATE_REQUIRED)}
                            if lateral else None)})
        prev = layer_id
    return {"task": task, "traversal": traversal,
            "vertical_layers": 14, "lateral_moves": 10,
            "lateral_triggered": jump,
            "lateral_budget_minutes": round(
                time_budget * (0.30 if jump else 0.10), 1),
            "chain_22": CHAIN_22,
            "rule": "every transition gated: evidence + premise fate "
                    "+ counterargument + credibility + cost/risk/time; "
                    "lateral generates hypothesis only, return gate "
                    "decides conclusion; empty spin blocks"}

def frame_coverage_2x(trace: list) -> dict:
    """Coverage for 14x10 traces: sublayer / lateral variant /
    procedure / gate pass rate / lateral yield + stop rule."""
    v = {t.get("sublayer") for t in trace} - {None}
    h = {t.get("lateral") for t in trace} - {None}
    p = {t.get("procedure") for t in trace} - {None}
    gates = [t for t in trace if "gate_passed" in t]
    gen = [t for t in trace if t.get("lateral")]
    survived = [t for t in gen if t.get("lateral_outcome")=="survived"]
    return {"vertical": f"{len(v)}/14", "lateral": f"{len(h)}/10",
            "procedure": f"{len(p)}/10",
            "gate_pass": (f"{sum(1 for t in gates if t['gate_passed'])}"
                          f"/{len(gates)}" if gates else "0/0"),
            "lateral_yield": (f"{len(survived)}/{len(gen)}"
                              if gen else "0/0"),
            "lateral_stop": len(gen) >= 5 and not survived}
