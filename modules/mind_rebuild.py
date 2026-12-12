"""Mind rebuild on OS v1.50: thinking/cognition/mind hierarchy +
horizontal layer, re-wired onto the owner's connected corpus.

What changed vs docs/35/37/38: the vertical 14 / horizontal 10 /
20-dimension frame existed as mechanism with no field data and no
owner corpus feeding it. v1.50 connected vault (56 files), memory,
logs, and Drive md (199 files, aggregates only). This rebuild maps
each sublayer to the register sources that actually feed it, makes
self-communication (metacognition = seeing eye, ego = deciding
subject) an explicit gated dialogue before any claim, and prices
every layer reading by credibility with proof (31/100) capping claim
strength. Pseudo body/emotion/unconscious stay register data:
felt=False, conscious=False, owner correction always wins.
Private content never enters: counts/hashes/aggregates only.
"""
from __future__ import annotations

# Connected corpus, aggregates only (v1.50 state). Counts are the
# register; bodies stay private and are never published.
CORPUS = {
 "vault": {"files": 56, "credibility": 0.85,
           "note": "owner notes copy; stale copy lowers credibility"},
 "memory": {"files": None, "credibility": 0.9,
            "note": "curated memory + scenes + people/groups"},
 "logs": {"files": None, "credibility": 0.8,
          "note": "daily logs, register, thoughts, corrections"},
 "drive_md": {"files": 199, "credibility": 0.7,
              "note": "Drive markdown aggregates only, no bodies"},
 "media": {"files": 36, "credibility": 0.5,
           "note": "hourly public headlines, labeled"},
}
PROOF = 0.31  # proof degree 31/100 caps every claim

# Vertical 14 sublayers -> corpus sources feeding each, and the
# register fields written back. Descend for causes, ascend for will.
LAYER_SOURCES = {
 "raw_capture": (["logs", "media"], "verbatim, source_ts, hash"),
 "signal_validation": (["logs", "memory"], "freshness, corroboration"),
 "affect_detection": (["logs"], "observable signals only"),
 "affect_appraisal": (["memory", "logs"], "valence/arousal, correctable"),
 "attention_selection": (["memory", "vault"], "salience vs owner value"),
 "perception_framing": (["vault", "drive_md"], "frame, exclusions"),
 "episodic_recall": (["vault", "memory", "logs", "drive_md"],
                     "episodes recalled, decay weight"),
 "belief_prior": (["memory", "vault"], "prior, credibility, premise"),
 "inference": (["logs", "drive_md"], "premises + evidence -> claim"),
 "falsification": (["logs"], "counterexample sought, result"),
 "confidence_calibration": (["logs"], "base rate, track record, interval"),
 "value_judgment": (["memory", "vault"], "owner-stated value ref"),
 "self_model": (["memory"], "soul consistency check"),
 "will_commitment": (["memory", "logs"], "decision, stop boundary"),
}

# Horizontal 10: same-layer jumps, now sourced: analogy/random entry
# draw stimuli from the owner corpus (distant note, old log) instead
# of free association; persona uses third-person distance.
HORIZONTAL_SOURCES = {
 "premise_replace": "belief_prior register",
 "premise_relax": "credibility re-pricing",
 "analogy_domain": "drive_md/vault distant note + disanalogy",
 "analogy_scale": "time axis 10x",
 "inversion_outcome": "failure design",
 "inversion_process": "procedure reversed",
 "random_stimulus": "vault/media unrelated entry, forced connect",
 "random_persona": "third-person advice (Solomon distance)",
 "constraint_remove": "named constraint, real ones marked",
 "constraint_add": "hard constraint added; survivor is core",
}

def layer_reading(sublayer, value=None, evidence=""):
    """One sublayer reading: value only with evidence, credibility
    from feeding sources, unmeasured stays None (never 0)."""
    if sublayer not in LAYER_SOURCES:
        raise ValueError(f"unknown sublayer: {sublayer}")
    sources, fields = LAYER_SOURCES[sublayer]
    cred = round(sum(CORPUS[s]["credibility"] for s in sources)
                 / len(sources), 3)
    if value is not None and not evidence:
        raise ValueError("value without evidence refused")
    return {"sublayer": sublayer, "sources": sources,
            "register_fields": fields, "value": value,
            "credibility": cred if value is not None else 0.0,
            "evidence": evidence, "felt": False, "conscious": False}

def self_dialogue(claim, evidence="", premise_fate=None,
                  counterargument="", credibility=None,
                  cost_risk_time=None, owner_value_ref=""):
    """Self-communication gate: metacognition (seeing eye) questions,
    ego (deciding subject) answers; claim is emitted only if the
    dialogue passes evidence + premise fate + counterargument +
    credibility + cost/risk/time + owner value. Otherwise the claim
    is weakened to hypothesis and the missing turns are named."""
    turns = [
     ("metacognition", "What evidence, from which corpus source?"),
     ("ego", evidence or "none stated"),
     ("metacognition", "Premise fate: survived/fallen/undecided?"),
     ("ego", premise_fate or "unstated"),
     ("metacognition", "Strongest counterargument / minority?"),
     ("ego", counterargument or "none sought"),
     ("metacognition", "Credibility, interval, proof cap?"),
     ("ego", f"credibility={credibility} proof_cap={PROOF}"),
     ("metacognition", "Cost/risk/time estimate, owner value?"),
     ("ego", f"{cost_risk_time} value={owner_value_ref or 'unstated'}"),
    ]
    missing = []
    if not evidence: missing.append("evidence")
    if premise_fate not in ("survived", "fallen", "undecided"):
        missing.append("premise_fate")
    if not counterargument: missing.append("counterargument")
    if credibility is None or not (0 <= credibility <= 1):
        missing.append("credibility")
    crt = cost_risk_time or {}
    if any(crt.get(k) is None for k in ("cost", "risk", "time_estimate")):
        missing.append("cost_risk_time")
    if not owner_value_ref: missing.append("owner_value")
    passed = not missing
    strength = min(credibility or 0.0, PROOF) if passed else 0.0
    return {"claim": claim, "turns": turns, "passed": passed,
            "missing": missing,
            "status": "conclusion-eligible" if passed else "hypothesis",
            "claim_strength_cap": round(strength, 3),
            "rule": "metacognition sees, ego decides; no dialogue, "
                    "no claim; strength <= proof 0.31"}

def rebuild_plan(task, credibility=0.5, uncertainty=0.5, risk=0.5,
                 impact=0.5, time_budget=60, stuck_cycles=0,
                 unanimous=False):
    """Full rebuilt traversal: 20 dimensions x vertical14 corpus-fed
    x horizontal10 corpus-sourced x self-dialogue gate."""
    from modules.dimension_frame import frame_plan
    plan = frame_plan(task, credibility, uncertainty, risk, impact,
                      time_budget, stuck_cycles, unanimous)
    return {"frame": "思考・認知・心 再構築 (mind rebuild on v1.50)",
            "corpus": CORPUS, "proof_cap": PROOF,
            "vertical14_sources": {k: v[0] for k, v in
                                   LAYER_SOURCES.items()},
            "horizontal10_sources": HORIZONTAL_SOURCES,
            "self_communication": "metacognition (seeing eye) x ego "
                "(deciding subject) gated dialogue before claim; "
                "cognition alone is not mind",
            "pseudo_organs": "body/emotion/unconscious = register "
                "data, felt=False, conscious=False, owner correction "
                "wins, tighten-only",
            "owner_link": "vault+memory+logs+drive_md aggregates; "
                "hit rate unmeasured, link 60/100 component",
            "dimensions_plan": plan,
            "degrees": degrees()}

def degrees():
    """Component degrees, no composite inflation; proof caps claim."""
    return {"soul": 81, "vessel": 92, "proof": 31, "set": 64,
            "external": 71, "owner_link": 60,
            "vertical14": "mechanism wired to corpus; field coverage "
                          "unmeasured",
            "horizontal10": "corpus-sourced; lateral yield unmeasured",
            "self_dialogue": "gate implemented; field pass rate "
                             "unmeasured",
            "claim_cap": PROOF}

PREMISE_FATES = {
 "fallen": ["corpus connection = owner link proven",
            "more layers/dimensions = deeper mind",
            "lateral jump from corpus = insight (hypothesis only)",
            "self-dialogue wording = self-awareness"],
 "survived": ["evidence gate at every transition",
              "owner correction supremacy over inferred state",
              "unmeasured is not zero; proof caps claim strength",
              "pseudo organs as register data, never felt"],
 "undecided": ["lateral yield from corpus stimuli",
               "owner-link hit rate",
               "self-dialogue pass rate in field traces",
               "optimal layer cuts (14) and dimension count (20)"],
}
