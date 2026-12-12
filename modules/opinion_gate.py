"""External-opinion gate (v1.55): winning critiques, encoded.

Collected 2026-12-12 from other AIs on the anonymized brief
(soul81 vessel90 proof31): Claude Opus API 34/100, free gateway
GPT-class 28/100, free Llama-3B 20/100; two free routes failed
(429, malformed). Consensus winners, encoded as gates below:
real evaluation is the release gate; freeze proliferation;
degrees need operational definitions or demotion; synthetic-only
training stops; autonomy scoped by demonstrated competence and
reversibility; cycle frequency is not progress. Losers rejected
in docs/50 with reasons (meta-learning, more synthetic data,
arbitrary role/skill cuts, abolishing separate loops).
"""
from __future__ import annotations

PROLIFERATION_KINDS = ("role", "skill", "dimension", "gate", "layer")


def proliferation_allowed(kind, proof_hole=None, measurement=None,
                          external_evidence=None):
    """New structure only if it closes a named proof hole, with a
    measurement plan and external evidence source. Else frozen."""
    if kind not in PROLIFERATION_KINDS:
        return {"allowed": True, "reason": "not proliferation kind"}
    missing = [n for n, v in (("proof_hole", proof_hole),
                              ("measurement", measurement),
                              ("external_evidence", external_evidence))
               if not v]
    if missing:
        return {"allowed": False,
                "reason": "proliferation freeze: missing " +
                          ",".join(missing)}
    return {"allowed": True, "reason": "closes named proof hole"}


def degree_report(name, value, operational_definition=None,
                  predicts=None, validated_on=None):
    """A degree that cannot say what moves it, what it predicts,
    and where it was validated is demoted from capability
    reporting to an internal index, labeled uncalibrated."""
    missing = [n for n, v in
               (("operational_definition", operational_definition),
                ("predicts", predicts), ("validated_on", validated_on))
               if not v]
    if missing:
        return {"name": name, "value": value, "status": "demoted",
                "label": "uncalibrated internal index",
                "missing": missing}
    return {"name": name, "value": value, "status": "capability",
            "label": "calibrated", "missing": []}


def training_allowed(human_validated_examples, minimum=50):
    """Synthetic-only training is Goodhart: blocked until at
    least `minimum` human-validated examples are in the mix."""
    ok = human_validated_examples >= minimum
    return {"allowed": ok,
            "reason": "human-validated floor met" if ok else
            f"synthetic-only blocked: {human_validated_examples}"
            f"/{minimum} human-validated"}


def autonomy_scope(competence_proof, reversible, irreversible=False):
    """Entrustment is intent, not competence. Scope by proof:
    unproven + irreversible = owner; unproven + reversible =
    shadow/proxy with journal; proven = autonomous."""
    if irreversible or not reversible:
        return "owner" if competence_proof < 0.95 else "owner-confirm"
    if competence_proof < 0.5:
        return "shadow"
    if competence_proof < 0.8:
        return "proxy-journaled"
    return "autonomous"


def cycle_worth_running(falsifiable_claim=None,
                        external_evidence=None):
    """Frequency is not progress: a cycle runs only if it tests
    a falsifiable claim against external evidence; otherwise
    the time goes to building the evaluation set."""
    if falsifiable_claim and external_evidence:
        return {"run": True, "reason": "falsifiable + external"}
    return {"run": False,
            "reason": "park: build evaluation set instead"}


def link_hit_rate(correct, corrected):
    """Identifiable only when correct outcomes are logged too;
    corrections-only logging made it unidentifiable (cap 60)."""
    total = correct + corrected
    if correct == 0 or total == 0:
        return {"hit_rate": None, "identifiable": False,
                "reason": "log correct outcomes, not only "
                          "corrections"}
    return {"hit_rate": correct / total, "identifiable": True,
            "n": total}
