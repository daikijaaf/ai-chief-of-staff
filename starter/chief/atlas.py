"""GPT ATLAS competition wins, adopted (v1.20).

Five mechanisms taken from the competing ATLAS design because each
attacks a measured weakness of this system, not because they sound
good:

1. Premise fragility. A premise ledger that only lists rules cannot
   say which premise to attack first. Fragility
   F = dependency x uncertainty x impact ranks premises for attack,
   and every assessment must name the cheapest falsification
   experiment: the smallest test that could break the premise.
   Unassessed premises are reported as unmeasured, never as F=0.

2. Authority gate outside the model. Confidence is a model output;
   authority is not. A decision envelope (max exposure, allowed
   actions, forbidden actions, hard safety gates) is checked by
   plain code. High confidence cannot expand the envelope, and a
   failed or unmeasured hard gate disqualifies the action outright
   regardless of every other score.

3. EVI stopping for dialectic. Conversation continues only while
   expected value of information exceeds its cost:
   EVI = P(round changes the decision) x value of that change.
   Every round must also produce an artifact, a test, a
   counterexample, or an explicit stop decision; a round producing
   none is a stop, not a continuation.

4. Minority preservation, blind initial opinions, evidence
   independence tags (wired in chief.dialectic): dissent is kept
   verbatim in the frozen conclusion, first opinions are recorded
   before anyone sees the others, and evidence carries an
   independence tag so ten citations of one source count once.

5. Thought quality dimensions, separated. One blended score hides
   which dimension is weak. Quality is reported as seven separate
   dimensions, each measured or explicitly unmeasured (None), and
   deliberately no aggregate score is computed.

Everything here is deterministic local code: no model calls, no
network, $0. Assessments and envelopes are append-only assertions
with source and trust, like the label ledger.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field

from .core import fmt_dt, normalize_title, utcnow

ATLAS_SCHEMA = """
CREATE TABLE IF NOT EXISTS premise_assessments(
  id INTEGER PRIMARY KEY, premise_id INTEGER NOT NULL,
  dependency REAL NOT NULL, uncertainty REAL NOT NULL,
  impact REAL NOT NULL, fragility REAL NOT NULL,
  cheapest_falsification TEXT NOT NULL,
  source TEXT NOT NULL DEFAULT 'manual',
  source_trust REAL NOT NULL DEFAULT 1.0, created_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS premise_assessments_premise
  ON premise_assessments(premise_id, id);
CREATE TABLE IF NOT EXISTS authority_envelopes(
  id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE,
  max_exposure REAL NOT NULL, allowed_actions TEXT NOT NULL DEFAULT '[]',
  forbidden_actions TEXT NOT NULL DEFAULT '[]',
  hard_gates TEXT NOT NULL DEFAULT '[]',
  created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS authority_checks(
  id INTEGER PRIMARY KEY, envelope_id INTEGER NOT NULL,
  action TEXT NOT NULL, exposure REAL NOT NULL,
  confidence REAL, allowed INTEGER NOT NULL,
  disqualified INTEGER NOT NULL DEFAULT 0,
  reasons TEXT NOT NULL DEFAULT '[]', created_at TEXT NOT NULL);
"""


def ensure_atlas_schema(register):
    register.conn.executescript(ATLAS_SCHEMA)
    register.conn.commit()


def _unit(name, value):
    value = float(value)
    if not 0.0 <= value <= 1.0:
        raise ValueError(f"{name} must be within 0..1")
    return value


# -- 1. premise fragility ----------------------------------------------------

def premise_fragility(dependency, uncertainty, impact):
    """F = dependency x uncertainty x impact, each 0..1.

    Multiplicative on purpose: a premise nothing depends on, or one
    already certain, or one whose failure costs nothing, is not
    fragile however large the other factors are."""
    return round(_unit("dependency", dependency)
                 * _unit("uncertainty", uncertainty)
                 * _unit("impact", impact), 6)


def assess_premise(register, premise_id, dependency, uncertainty, impact,
                   cheapest_falsification, source="manual",
                   source_trust=1.0, now=None):
    """Append a fragility assessment. The cheapest falsification
    experiment is required: a fragility number without a named test
    that could break the premise is decoration."""
    ensure_atlas_schema(register)
    if register.conn.execute("SELECT 1 FROM premises WHERE id=?",
                             (premise_id,)).fetchone() is None:
        raise ValueError(f"no premise #{premise_id}")
    experiment = str(cheapest_falsification or "").strip()
    if not experiment:
        raise ValueError("cheapest_falsification is required: name the "
                         "smallest experiment that could break this "
                         "premise")
    fragility = premise_fragility(dependency, uncertainty, impact)
    cur = register.conn.execute(
        "INSERT INTO premise_assessments(premise_id,dependency,"
        "uncertainty,impact,fragility,cheapest_falsification,source,"
        "source_trust,created_at) VALUES(?,?,?,?,?,?,?,?,?)",
        (premise_id, float(dependency), float(uncertainty),
         float(impact), fragility, experiment, source,
         _unit("source_trust", source_trust),
         fmt_dt(now or utcnow())))
    register.audit("premise-assess",
                   f"premise #{premise_id} fragility {fragility} "
                   f"via {source}", now, reversible=True)
    return {"assessment_id": cur.lastrowid, "premise_id": premise_id,
            "dependency": float(dependency),
            "uncertainty": float(uncertainty), "impact": float(impact),
            "fragility": fragility,
            "cheapest_falsification": experiment}


def premise_attack_queue(register):
    """Premises ranked for attack: latest assessment per premise,
    highest fragility first. Unassessed premises are listed after,
    marked unmeasured (fragility None), never silently F=0."""
    ensure_atlas_schema(register)
    latest = {}
    for row in register.conn.execute(
            "SELECT * FROM premise_assessments ORDER BY id"):
        latest[row["premise_id"]] = dict(row)
    assessed, unassessed = [], []
    for premise in register.list_premises():
        entry = {"premise_id": premise["id"],
                 "subject": premise["subject"], "rule": premise["rule"]}
        a = latest.get(premise["id"])
        if a is None:
            entry.update({"fragility": None, "measured": False,
                          "cheapest_falsification": None})
            unassessed.append(entry)
        else:
            entry.update({
                "fragility": a["fragility"], "measured": True,
                "dependency": a["dependency"],
                "uncertainty": a["uncertainty"], "impact": a["impact"],
                "cheapest_falsification": a["cheapest_falsification"],
                "assessed_by": a["source"],
                "assessed_at": a["created_at"]})
            assessed.append(entry)
    assessed.sort(key=lambda e: -e["fragility"])
    for rank, entry in enumerate(assessed, 1):
        entry["attack_rank"] = rank
    return {"queue": assessed, "unassessed": unassessed,
            "assessed": len(assessed), "unassessed_count": len(unassessed)}


def premise_attack_aggregate(queue_result):
    """Counts and fragility distribution only; no subjects or rules."""
    fragilities = [e["fragility"] for e in queue_result["queue"]]
    return {"assessed": queue_result["assessed"],
            "unassessed": queue_result["unassessed_count"],
            "fragility_max": max(fragilities) if fragilities else None,
            "fragility_mean": (round(sum(fragilities) / len(fragilities), 6)
                               if fragilities else None),
            "with_falsification_experiment": sum(
                1 for e in queue_result["queue"]
                if e["cheapest_falsification"])}


# -- 2. authority gate outside the model -------------------------------------

@dataclass
class DecisionEnvelope:
    """The owner's pre-committed authority boundary. Set by a human
    or standing rule, never widened by model confidence."""
    name: str
    max_exposure: float
    allowed_actions: tuple = ()
    forbidden_actions: tuple = ()
    hard_gates: tuple = ()
    envelope_id: int = field(default=None)


def _norm_action(action):
    return normalize_title(str(action or ""))


def authorize(envelope, action, exposure, confidence=None,
              hard_gate_results=None):
    """Check an action against the envelope. Pure code, no model.

    confidence is accepted so callers can log it, and deliberately
    ignored for the decision: confidence cannot expand authority.
    A hard gate that failed, or was not measured, disqualifies the
    action outright. Returns allowed/disqualified/reasons."""
    reasons = []
    disqualified = False
    results = hard_gate_results or {}
    for gate in envelope.hard_gates:
        if gate not in results:
            disqualified = True
            reasons.append(f"hard gate '{gate}' unmeasured: "
                           "disqualified until measured")
        elif not results[gate]:
            disqualified = True
            reasons.append(f"hard gate '{gate}' failed: disqualified")
    normalized = _norm_action(action)
    if normalized in {_norm_action(a) for a in envelope.forbidden_actions}:
        reasons.append(f"action '{action}' is forbidden by envelope "
                       f"'{envelope.name}'")
    if envelope.allowed_actions and normalized not in {
            _norm_action(a) for a in envelope.allowed_actions}:
        reasons.append(f"action '{action}' is not in the allowed set "
                       f"of envelope '{envelope.name}'")
    if float(exposure) > float(envelope.max_exposure):
        reasons.append(f"exposure {exposure} exceeds max_exposure "
                       f"{envelope.max_exposure} of envelope "
                       f"'{envelope.name}'")
    allowed = not disqualified and not reasons
    return {"allowed": allowed, "disqualified": disqualified,
            "reasons": reasons,
            "confidence_considered": False,
            "confidence_logged": confidence,
            "envelope": envelope.name, "action": action,
            "exposure": float(exposure)}


def register_envelope(register, envelope, now=None):
    """Persist an envelope (append/replace by name, audited)."""
    ensure_atlas_schema(register)
    register.conn.execute(
        "INSERT INTO authority_envelopes(name,max_exposure,"
        "allowed_actions,forbidden_actions,hard_gates,created_at) "
        "VALUES(?,?,?,?,?,?) ON CONFLICT(name) DO UPDATE SET "
        "max_exposure=excluded.max_exposure,"
        "allowed_actions=excluded.allowed_actions,"
        "forbidden_actions=excluded.forbidden_actions,"
        "hard_gates=excluded.hard_gates,"
        "created_at=excluded.created_at",
        (envelope.name, float(envelope.max_exposure),
         json.dumps(list(envelope.allowed_actions)),
         json.dumps(list(envelope.forbidden_actions)),
         json.dumps(list(envelope.hard_gates)),
         fmt_dt(now or utcnow())))
    register.conn.commit()
    row = register.conn.execute(
        "SELECT id FROM authority_envelopes WHERE name=?",
        (envelope.name,)).fetchone()
    envelope.envelope_id = row[0]
    register.audit("authority-envelope",
                   f"envelope '{envelope.name}' max_exposure "
                   f"{envelope.max_exposure}", now, reversible=True)
    return envelope


def load_envelope(register, name):
    ensure_atlas_schema(register)
    row = register.conn.execute(
        "SELECT * FROM authority_envelopes WHERE name=?",
        (name,)).fetchone()
    if row is None:
        raise ValueError(f"no authority envelope '{name}'")
    return DecisionEnvelope(
        name=row["name"], max_exposure=row["max_exposure"],
        allowed_actions=tuple(json.loads(row["allowed_actions"])),
        forbidden_actions=tuple(json.loads(row["forbidden_actions"])),
        hard_gates=tuple(json.loads(row["hard_gates"])),
        envelope_id=row["id"])


def check_authority(register, envelope_name, action, exposure,
                    confidence=None, hard_gate_results=None, now=None):
    """Authorize against a stored envelope and record the check.
    The record is the audit trail that the gate, not the model,
    decided."""
    envelope = load_envelope(register, envelope_name)
    verdict = authorize(envelope, action, exposure,
                        confidence=confidence,
                        hard_gate_results=hard_gate_results)
    register.conn.execute(
        "INSERT INTO authority_checks(envelope_id,action,exposure,"
        "confidence,allowed,disqualified,reasons,created_at) "
        "VALUES(?,?,?,?,?,?,?,?)",
        (envelope.envelope_id, action, float(exposure), confidence,
         int(verdict["allowed"]), int(verdict["disqualified"]),
         json.dumps(verdict["reasons"]), fmt_dt(now or utcnow())))
    register.audit("authority-check",
                   f"envelope '{envelope_name}' action '{action}' "
                   f"allowed={verdict['allowed']} "
                   f"disqualified={verdict['disqualified']}",
                   now, reversible=True)
    return verdict


# -- 3. EVI stopping ----------------------------------------------------------

def expected_information_value(p_change, value_if_change):
    """EVI = P(next round changes the decision) x value of change."""
    return round(_unit("p_change", p_change) * float(value_if_change), 6)


def evi_decision(p_change, value_if_change, round_cost):
    """Continue only if EVI strictly exceeds the round's cost."""
    evi = expected_information_value(p_change, value_if_change)
    return {"evi": evi, "round_cost": float(round_cost),
            "continue": evi > float(round_cost),
            "p_change": float(p_change),
            "value_if_change": float(value_if_change)}


ROUND_PRODUCTS = ("artifact", "test", "counterexample", "stop_decision")


def validate_round_product(round_record):
    """Each dialectic round must produce an artifact, a test, a
    counterexample, or an explicit stop decision. A round producing
    none of the four did not earn its cost."""
    produced = [p for p in ROUND_PRODUCTS
                if str(round_record.get(p) or "").strip()]
    return {"produced": produced, "valid": bool(produced),
            "missing": [] if produced else list(ROUND_PRODUCTS)}


# -- 5. thought quality dimensions, separated --------------------------------

QUALITY_DIMENSIONS = (
    "evidence_support", "falsification_survival",
    "prediction_usefulness", "generalization", "novelty",
    "dependency_centrality", "reproducibility",
)


def thought_quality_dimensions(register, thought_id):
    """Seven quality dimensions for one thought, each 0..1 measured
    from register evidence or None when unmeasured. No aggregate
    score: a thought can be novel and unsupported, or reproducible
    and useless, and the caller must see which."""
    from . import thoughts
    thoughts.ensure_thought_schema(register)
    row = register.conn.execute(
        "SELECT * FROM thoughts WHERE id=?", (thought_id,)).fetchone()
    if row is None:
        raise ValueError(f"no thought #{thought_id}")
    t = dict(row)
    conn = register.conn
    dims, basis = {}, {}

    # Evidence support: evidence thoughts linked to same item/decision,
    # plus outcome confirmations. No link basis -> unmeasured.
    if t["item_id"] is not None or t["decision_id"] is not None:
        support = conn.execute(
            "SELECT COUNT(*) FROM thoughts WHERE thought_type='evidence' "
            "AND id<>? AND ((item_id IS NOT NULL AND item_id=?) OR "
            "(decision_id IS NOT NULL AND decision_id=?))",
            (thought_id, t["item_id"], t["decision_id"])).fetchone()[0]
        dims["evidence_support"] = round(min(1.0, support / 3.0), 4)
        basis["evidence_support"] = f"{support} linked evidence thought(s)"
    else:
        dims["evidence_support"] = None
        basis["evidence_support"] = "no item/decision link: unmeasured"

    # Falsification survival: counterarguments aimed at this thought
    # (children) vs outcomes. Survived = challenged and not corrected.
    challenges = conn.execute(
        "SELECT COUNT(*) FROM thoughts WHERE parent_thought_id=? "
        "AND thought_type='counterargument'", (thought_id,)).fetchone()[0]
    outcomes = [r[0] for r in conn.execute(
        "SELECT outcome FROM thought_outcomes WHERE thought_id=?",
        (thought_id,))]
    if challenges or outcomes:
        if any(o in ("corrected", "overturned") for o in outcomes):
            dims["falsification_survival"] = 0.0
        elif challenges:
            dims["falsification_survival"] = round(
                min(1.0, 0.5 + 0.25 * challenges), 4)
        else:
            dims["falsification_survival"] = 0.5
        basis["falsification_survival"] = (
            f"{challenges} counterargument(s), outcomes {outcomes}")
    else:
        dims["falsification_survival"] = None
        basis["falsification_survival"] = "never challenged: unmeasured"

    # Prediction usefulness: only outcome votes measure it.
    if outcomes:
        score = {"correct": 1.0, "corrected": 0.25, "overturned": 0.0}
        dims["prediction_usefulness"] = round(
            sum(score[o] for o in outcomes) / len(outcomes), 4)
        basis["prediction_usefulness"] = f"outcomes {outcomes}"
    else:
        dims["prediction_usefulness"] = None
        basis["prediction_usefulness"] = "no outcome yet: unmeasured"

    # Generalization: distinct domain labels asserted on the thought.
    domains = conn.execute(
        "SELECT COUNT(DISTINCT label) FROM thought_labels "
        "WHERE thought_id=? AND label_kind='domain'",
        (thought_id,)).fetchone()[0]
    dims["generalization"] = round(min(1.0, domains / 4.0), 4)
    basis["generalization"] = f"{domains} domain label(s)"

    # Novelty: inverse share of near-duplicate normalized texts.
    normalized = normalize_title(t["text"])
    total = conn.execute("SELECT COUNT(*) FROM thoughts").fetchone()[0]
    dupes = sum(1 for (text,) in conn.execute(
        "SELECT text FROM thoughts WHERE id<>?", (thought_id,))
        if normalize_title(text) == normalized)
    dims["novelty"] = round(1.0 - (dupes / total if total else 0.0), 4)
    basis["novelty"] = f"{dupes} duplicate text(s) of {total} thoughts"

    # Dependency centrality: children + links, capped.
    children = conn.execute(
        "SELECT COUNT(*) FROM thoughts WHERE parent_thought_id=?",
        (thought_id,)).fetchone()[0]
    links = sum(1 for k in ("item_id", "decision_id", "correction_id")
                if t[k] is not None)
    dims["dependency_centrality"] = round(
        min(1.0, (children + links) / 5.0), 4)
    basis["dependency_centrality"] = f"{children} child thought(s), {links} link(s)"

    # Reproducibility: provenance recorded well enough to re-derive.
    try:
        meta = json.loads(t["meta"] or "{}")
    except json.JSONDecodeError:
        meta = {}
    signals = [bool(meta), t["source"] not in ("", "manual"),
               t["confidence"] is not None, bool(t["ts"])]
    dims["reproducibility"] = round(sum(signals) / len(signals), 4)
    basis["reproducibility"] = (
        f"meta={bool(meta)} source={t['source']} ts={bool(t['ts'])}")

    return {"thought_id": thought_id, "dimensions": dims, "basis": basis,
            "measured": sum(1 for v in dims.values() if v is not None),
            "unmeasured": [k for k, v in dims.items() if v is None]}


def quality_aggregate(register):
    """Per-dimension means and measured counts across all thoughts.
    Still no single score, even in aggregate."""
    from . import thoughts
    thoughts.ensure_thought_schema(register)
    ids = [r[0] for r in register.conn.execute("SELECT id FROM thoughts")]
    sums = {d: [] for d in QUALITY_DIMENSIONS}
    for tid in ids:
        dims = thought_quality_dimensions(register, tid)["dimensions"]
        for name, value in dims.items():
            if value is not None:
                sums[name].append(value)
    return {"thoughts": len(ids), "dimensions": {
        name: {"mean": round(sum(v) / len(v), 4) if v else None,
               "measured": len(v), "unmeasured": len(ids) - len(v)}
        for name, v in sums.items()}}
