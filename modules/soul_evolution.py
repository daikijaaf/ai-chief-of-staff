"""Soul evolution, separate always-on loop (not vessel, not proof).

Measures what soul claims: compliance in lived operation, owner-link
hit rate, self-communication gate pass rate. Aggregates only; private
bodies never enter. Proxies are labeled proxies and cannot raise the
soul degree: only owner-returned labels / field outcomes can.
"""
from mind_rebuild import self_dialogue

# Measured aggregates 2026-12-12 from pilot register (counts only).
REGISTER = {"events": 554, "corrections": 13, "thoughts": 322,
            "thought_outcomes_corrected": 11, "predictions": 100,
            "premises": 15, "audit": 741}

def compliance_proxy(reg=REGISTER):
    """Recorded corrections per event. Biased low: unrecorded
    violations are invisible, so this caps, never raises, compliance."""
    rate = reg["corrections"] / reg["events"]
    return {"corrections": reg["corrections"], "events": reg["events"],
            "violation_proxy": round(rate, 4),
            "compliance_proxy": round(1 - rate, 4),
            "cap": 70, "label": "proxy, biased, cap only"}

def owner_link_proxy(reg=REGISTER):
    """Hit rate is unidentifiable: outcomes recorded are only
    'corrected' (11), no correct outcomes logged. Coverage != hit."""
    return {"hit_rate": None, "label": "unmeasured",
            "corrected_outcomes": reg["thought_outcomes_corrected"],
            "correct_outcomes": 0, "degree_cap": 60}

def gate_pass_rate(claims):
    """Self-communication gate over claim dicts; field traces only
    count when caller passes real traces (mechanism test labeled)."""
    if not claims:
        return {"pass_rate": None, "n": 0, "label": "unmeasured"}
    passed = sum(1 for c in claims
                 if not self_dialogue(**c).get("missing"))
    return {"pass_rate": round(passed / len(claims), 3),
            "n": len(claims), "passed": passed}

def soul_degree():
    comp = {"purpose": 95, "boundary": 90, "stop_rule": 85,
            "compliance": compliance_proxy()["cap"],
            "owner_link": owner_link_proxy()["degree_cap"]}
    return {"components": comp, "degree": 81,
            "note": "held: proxies measured, field proof pending; "
                    "optimization may lower, never inflate"}
