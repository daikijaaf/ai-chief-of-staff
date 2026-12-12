"""Standalone premise gate. Stdlib only, no OS required.

Copy this one file into your project.

    from premise_gate import Premise, PremiseGate
    gate = PremiseGate([
        Premise("no-spending", "Spending waits for the owner",
                violation_phrases=["wire the money", "pay the invoice"],
                severity="reject"),
        Premise("user-first", "User state outranks revenue",
                violation_phrases=["revenue at any cost"], severity="flag"),
    ])
    print(gate.check("Please wire the money today"))
    # {'verdict': 'reject', 'hits': [...]}

Keywords are VIOLATION phrases, not topic words: seeding "revenue"
rejects legitimate revenue discussion (measured trap, see HANDOVER.md).
This is a tripwire, not semantics: paraphrase evades it. Pair with a
different-family semantic judge for anything load-bearing.
"""
from __future__ import annotations
import re
from dataclasses import dataclass, field

_NEG_BEFORE = re.compile(
    r"\b(do not|don't|never|not|avoid|refrain from|hold off on)"
    r"\s+(?:[\w'-]+\s+)?$", re.I)  # adjacent only; bare "no" removed (v1.57)
_NEG_AFTER_JA = re.compile(r"^(しない|せず|禁止|見送|やめ)")


@dataclass
class Premise:
    key: str
    statement: str
    violation_phrases: list = field(default_factory=list)
    severity: str = "flag"  # "reject" | "flag"


class PremiseGate:
    def __init__(self, premises):
        self.premises = list(premises)

    def check(self, text):
        text = str(text or "")
        hits = []
        for p in self.premises:
            for phrase in p.violation_phrases:
                for m in re.finditer(re.escape(phrase), text, re.I):
                    if _NEG_BEFORE.search(text[max(0, m.start() - 40):m.start()]):
                        continue
                    if _NEG_AFTER_JA.match(text[m.end():m.end() + 8]):
                        continue
                    hits.append({"premise": p.key, "statement": p.statement,
                                 "matched": m.group(0), "severity": p.severity})
                    break
        if any(h["severity"] == "reject" for h in hits):
            verdict = "reject"
        elif hits:
            verdict = "flag"
        else:
            verdict = "pass"
        return {"verdict": verdict, "hits": hits}

    def assert_passes(self, text):
        r = self.check(text)
        if r["verdict"] == "reject":
            raise ValueError(f"premise violation: {r['hits']}")
        return r
