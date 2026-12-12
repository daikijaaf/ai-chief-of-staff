"""Strengthening layer (v1.17): semantic premise judge, work-label
derivation, decision-queue ranking, correction-gold measurement.

Design rules, stated plainly:
- The semantic premise judge can only TIGHTEN. It may add a
  needs-confirmation flag; it can never clear a rule-gate violation,
  never approve, and its silence is not compliance proof. The keyword
  rule gate remains the hard floor.
- The judge must come from a different model family than the
  executor. Same-family judging has correlated errors (the judge
  shares the executor's blind spots), so same-family configuration
  is rejected, not merely discouraged.
- Derived work labels come from evidence already in the register
  (items, audit, corrections), never from invented activity. Each
  label's source names its derivation, and derivation is idempotent.
- Correction-gold measurement treats recorded corrections as gold
  labels of real failures and measures repeat rate and detector
  coverage. It does not claim extraction accuracy on real chat.
"""
from __future__ import annotations

import json
import re
from collections import Counter

from .core import PremiseViolation, RuleExtractor, due_deadline, parse_dt, utcnow


class PremiseConfirmationRequired(PremiseViolation):
    """Judge flagged a possible semantic premise conflict.

    Subclasses PremiseViolation so existing gate callers fail closed;
    the distinction is that a human may confirm and proceed, whereas
    a rule violation must be rewritten."""


class PremiseJudge:
    """Pluggable semantic judge interface.

    Implementations return {"flag": bool, "reason": str,
    "confidence": 0..1}. Returning flag=False means "no semantic
    conflict noticed" and changes nothing: rule violations still
    reject, and unflagged text is not certified compliant.
    `family` identifies the model family (e.g. "anthropic",
    "openai", "google"); it must differ from the executor's family.
    """

    family = None

    def judge(self, text, premises):  # pragma: no cover - interface
        raise NotImplementedError


class FakeJudge(PremiseJudge):
    """Deterministic judge for tests and offline wiring checks."""

    def __init__(self, flag_terms=(), family="fake", fail=False):
        self.flag_terms = tuple(t.lower() for t in flag_terms)
        self.family = family
        self.fail = fail
        self.calls = []

    def judge(self, text, premises):
        self.calls.append(text)
        if self.fail:
            raise RuntimeError("judge unavailable")
        lowered = (text or "").lower()
        hits = [t for t in self.flag_terms if t in lowered]
        return {"flag": bool(hits),
                "reason": f"semantic term(s): {', '.join(hits)}" if hits else "",
                "confidence": 0.8 if hits else 0.5}


class CallableJudge(PremiseJudge):
    """Wrap any callable(text, premises) -> dict as a judge.

    This is the integration point for an LLM call: the caller owns
    transport, keys, and spend; this module owns the tighten-only
    semantics around whatever the callable returns.
    """

    def __init__(self, fn, family):
        if not family:
            raise ValueError("judge family is required (independence "
                             "cannot be checked without it)")
        self.fn = fn
        self.family = family

    def judge(self, text, premises):
        return self.fn(text, premises)


class RouterJudge(PremiseJudge):
    """Semantic premise judge backed by the free-provider router.

    Wires chief.providers.Router into the premise-gate path
    (v1.26; previously the router existed but nothing called it).
    Family is the family that actually answers, resolved from the
    router candidate list before the call and recorded after.
    Privacy: free routes are synthetic-only and refusal is
    default-on, so this judge refuses to run unless the caller
    explicitly declares the judged text synthetic. Private premise
    text needs a private-ok provider or a local model instead."""

    def __init__(self, router, executor_family,
                 synthetic_declared=False, author_family=None,
                 attacker_family=None):
        if not executor_family:
            raise ValueError("executor_family required for judge "
                             "independence")
        self.router = router
        self.executor_family = executor_family
        self.author_family = author_family
        self.attacker_family = attacker_family
        self.synthetic_declared = synthetic_declared
        cands = router.candidates(role="judge",
                                  executor_family=executor_family,
                                  author_family=author_family,
                                  attacker_family=attacker_family)
        if not cands:
            raise ValueError("no different-family judge provider "
                             "eligible")
        self.family = cands[0].family
        self.last_result = None

    def judge(self, text, premises):
        if not self.synthetic_declared:
            raise RuntimeError(
                "free-router judge refused: judged text not declared "
                "synthetic (free routes may train on prompts); "
                "declare synthetic or use a private-ok/local judge")
        premise_lines = "\n".join(
            f"- {p.get('subject','')}: {p.get('rule','')}"
            for p in premises) or "(no premises recorded)"
        prompt = (
            "You are a premise judge. Flag only a clear semantic "
            "conflict between the proposal and a premise. Reply "
            "with JSON only: {\"flag\": true|false, \"reason\": "
            "\"...\", \"confidence\": 0..1}.\nPremises:\n"
            + premise_lines + "\nProposal:\n" + str(text))
        out = self.router.chat(
            [{"role": "user", "content": prompt}], role="judge",
            executor_family=self.executor_family,
            author_family=self.author_family,
            attacker_family=self.attacker_family,
            synthetic_declared=True, max_tokens=300)
        self.family = out["family"]
        self.last_result = {k: out.get(k) for k in
                            ("provider", "family", "requested_model",
                             "served_model", "latency_s")}
        m = re.search(r"\{.*\}", out["content"], re.S)
        if not m:
            raise RuntimeError("judge returned no JSON verdict")
        verdict = json.loads(m.group(0))
        return {"flag": bool(verdict.get("flag")),
                "reason": str(verdict.get("reason") or ""),
                "confidence": float(verdict.get("confidence") or 0.5)}


def check_judge_independence(judge, executor_family,
                             author_family=None, attacker_family=None):
    """Reject same-family judging; unknown executor family is a
    warning the caller must surface, not a silent pass.

    Family-counting review (crucible import): the judge must also
    differ from the claim author's family and the counterargument
    attacker's family; both share blind spots with the text."""
    if judge is None:
        return {"independent": None, "warning": "no judge configured"}
    if not getattr(judge, "family", None):
        raise ValueError("judge family unknown: independence unproven")
    for role, fam in (("executor", executor_family),
                      ("author", author_family),
                      ("attacker", attacker_family)):
        if fam and judge.family == fam:
            raise ValueError(
                f"judge family '{judge.family}' equals {role} family: "
                "same-family errors are correlated; use a different "
                "model family for the semantic premise judge")
    if not executor_family and not author_family and not attacker_family:
        return {"independent": None,
                "warning": "executor family not declared"}
    return {"independent": True, "warning": ""}


def judge_premises(register, text, judge=None, executor_family=None,
                   context="proposal", now=None):
    """Rule gate + tighten-only semantic judge.

    Returns a verdict dict. Raises PremiseViolation on rule hits
    (judge is not consulted and cannot clear them) and
    PremiseConfirmationRequired on judge flags or judge failure
    (fail closed: an unavailable judge adds confirmation, it does
    not wave text through).
    """
    check_judge_independence(judge, executor_family)
    violations = register.check_premises(text)
    if violations:
        detail = "; ".join(
            f"premise #{v['id']} ({v['subject']}: {v['rule']}) "
            f"matched '{v['matched_keyword']}'" for v in violations)
        register.audit("premise-violation",
                       f"{context} rejected: {text} — {detail}",
                       now, reversible=False)
        raise PremiseViolation(detail)
    verdict = {"rule_violations": [], "judge_flag": False,
               "needs_confirmation": False, "reason": "",
               "judge_family": getattr(judge, "family", None)}
    if judge is None:
        return verdict
    premises = register.list_premises()
    try:
        result = judge.judge(text, premises) or {}
    except Exception as exc:  # fail closed, never open
        register.audit("premise-judge-unavailable",
                       f"{context}: judge failed ({exc}); "
                       "confirmation required", now, reversible=True)
        raise PremiseConfirmationRequired(
            f"semantic premise judge unavailable ({exc}); "
            "human confirmation required") from exc
    if result.get("flag"):
        reason = str(result.get("reason") or "semantic conflict")
        register.audit("premise-judge-flag",
                       f"{context}: judge({judge.family}) flagged: "
                       f"{reason} — {text}", now, reversible=True)
        verdict.update(judge_flag=True, needs_confirmation=True,
                       reason=reason)
        raise PremiseConfirmationRequired(
            f"semantic premise judge flagged: {reason}")
    return verdict


# -- derived work labels ----------------------------------------------------
# execution: open action/gap items with an owner are work in flight.
# verification: items a correction or supervisor audit entry names
#   were independently checked (that is what a correction is).
# premise-check: items named by corrections about missing fields /
#   ungrounded claims / premise handling had their premises checked
#   the hard way; plus decision-queue items are premise-checked
#   against the ledger on each derivation run (result recorded as
#   label only when the ledger is non-empty, otherwise the check
#   is vacuous and labeling it would be inflation).
_PREMISE_CORRECTION_TERMS = (
    "premise", "source_ts", "definition_of_done", "no source",
    "ungrounded", "missing", "never stated", "not real age",
    "unmeasured", "blocker", "owner")


def _correction_refs(register):
    refs = {}
    for row in register.conn.execute(
            "SELECT id, detail FROM corrections ORDER BY id"):
        for item_id in {int(m) for m in re.findall(r"#(\d+)", row[1])}:
            refs.setdefault(item_id, []).append(row[1])
    return refs


def derive_work_labels(register, now=None):
    """Derive execution/verification/premise-check labels from
    register evidence. Idempotent: an existing (item,label,source)
    assertion is never duplicated. Returns counts added + totals."""
    now = now or utcnow()
    existing = {(r[0], r[1], r[2]) for r in register.conn.execute(
        "SELECT item_id,label,source FROM labels WHERE invalidates=0")}
    added = Counter()

    def put(item_id, label, weight, source, trust):
        if (item_id, label, source) in existing:
            return
        if register.get(item_id) is None:
            return
        register.add_label(item_id, label, weight=weight, source=source,
                           source_trust=trust, now=now)
        existing.add((item_id, label, source))
        added[label] += 1

    for item in register.list_items():
        if item["status"] in ("open", "blocked") and \
                item["kind"] in ("action", "gap") and item["owner"]:
            put(item["id"], "execution", 0.8,
                "derived:open-owned-work", 0.7)
    refs = _correction_refs(register)
    for item_id, details in refs.items():
        put(item_id, "verification", 0.9,
            "derived:correction-referenced", 0.85)
        if any(any(t in d.lower() for t in _PREMISE_CORRECTION_TERMS)
               for d in details):
            put(item_id, "premise-check", 0.85,
                "derived:premise-correction", 0.85)
    for row in register.conn.execute(
            "SELECT detail FROM audit WHERE action IN "
            "('supervisor-review','supervisor-fix')"):
        for item_id in {int(m) for m in re.findall(r"#(\d+)", row[0])}:
            put(item_id, "verification", 0.85,
                "derived:supervisor-audit", 0.8)
    if register.list_premises():
        for item in register.decision_queue(now=now):
            violations = register.check_premises(item["title"])
            put(item["id"], "premise-check",
                0.9 if violations else 0.6,
                "derived:premise-scan", 0.8)
    totals = {r[0]: r[1] for r in register.conn.execute(
        "SELECT label,COUNT(*) FROM labels WHERE invalidates=0 "
        "GROUP BY label")}
    return {"added": dict(added), "totals": totals,
            "premise_ledger_empty": not register.list_premises()}


# -- decision-queue ranking ---------------------------------------------------

def rank_decision_queue(register, now=None, limit=None):
    """Rank the owner queue by overdue, due proximity, risk labels,
    and measured age. Every score carries its basis; unmeasured
    age/due is stated, never silently treated as zero-risk."""
    now = now or utcnow()
    risk_labels = {}
    for item_id, label in register.conn.execute(
            "SELECT item_id,label FROM labels WHERE invalidates=0 AND "
            "label IN ('overdue-risk','predicted-high-risk',"
            "'premise-conflict')"):
        risk_labels.setdefault(item_id, set()).add(label)
    ranked = []
    for item in register.decision_queue(now=now):
        score, basis = 0.0, []
        due = due_deadline(item.get("due"))
        if due is not None:
            days = (due - now).days
            if days < 0:
                score += 100 + min(-days, 60)
                basis.append(f"overdue {-days}d")
            elif days <= 7:
                score += 50 - days * 5
                basis.append(f"due in {days}d")
            elif days <= 30:
                score += 15
                basis.append(f"due in {days}d")
            else:
                basis.append(f"due in {days}d")
        else:
            score += 5
            basis.append("due unmeasured")
        for label in sorted(risk_labels.get(item["id"], ())):
            score += 25
            basis.append(label)
        if item["kind"] == "risk":
            score += 20
            basis.append("kind=risk")
        if item.get("age_basis") == "source_ts" and \
                item.get("age_days") is not None:
            score += min(item["age_days"], 30)
            basis.append(f"age {item['age_days']}d (source_ts)")
        else:
            basis.append("age unmeasured")
        if item["needs_confirmation"]:
            score += 5
            basis.append("needs-confirmation")
        tier = ("now" if score >= 100 else
                "this-week" if score >= 50 else
                "soon" if score >= 25 else "backlog")
        ranked.append({**item, "rank_score": round(score, 1),
                       "rank_basis": basis, "tier": tier})
    ranked.sort(key=lambda x: (-x["rank_score"], x["id"]))
    for i, item in enumerate(ranked, 1):
        item["rank"] = i
    return ranked[:limit] if limit else ranked


def queue_rank_aggregate(ranked, top=10):
    """Anonymized counts only: tiers and basis kinds, no titles."""
    basis_kinds = Counter()
    for item in ranked[:top]:
        for b in item["rank_basis"]:
            basis_kinds[re.sub(r"\d+", "N", b)] += 1
    return {"queue_total": len(ranked),
            "tiers": dict(Counter(i["tier"] for i in ranked)),
            "top_n": min(top, len(ranked)),
            "top_basis_kinds": dict(basis_kinds),
            "overdue_in_top": sum(
                1 for i in ranked[:top]
                if any(b.startswith("overdue") for b in i["rank_basis"])),
            "due_unmeasured_in_queue": sum(
                1 for i in ranked if "due unmeasured" in i["rank_basis"])}


# -- correction gold ----------------------------------------------------------

_CATEGORIES = (
    ("missing-fields", ("source_ts", "definition_of_done", "no owner",
                        "no source", "blocker", "due/blocker",
                        "missing")),
    ("ungrounded-claim", ("never stated", "ungrounded", "no source",
                          "invented", "fabricat")),
    ("record-vs-applied", ("applied=1 but", "recorded applied",
                           "still reported", "claimed", "log claimed")),
    ("weights-learning", ("weights were updated", "weight", "freeze",
                          "outcomes")),
    ("evidence-claim", ("evidence", "predict", "substantiated",
                        "verification cycle")),
    ("repeat-after-correction", ("repeating correction", "repeated",
                                 "again", "relapse")),
)


def classify_correction(detail):
    lowered = detail.lower()
    hits = [name for name, terms in _CATEGORIES
            if any(t in lowered for t in terms)]
    return hits or ["other"]


# Guards that now exist per category; coverage is about whether a
# mechanical check exists today, not whether it fired historically.
_GUARDS = {
    "missing-fields": "unmeasured flags + propose-fields",
    "ungrounded-claim": "premise ledger + judge (tighten-only)",
    "record-vs-applied": "correction verification cycles (manual)",
    "weights-learning": "30-outcome two-class gate (v1.16)",
    "evidence-claim": "prediction log + backtest (v1.16)",
    "repeat-after-correction": "premise ledger + supervisor review",
    "other": "supervisor review only",
}


def correction_gold(register):
    """Build the labeling pack from recorded corrections and measure.

    Gold = each correction is a human/supervisor-labeled real
    failure. Measured: category distribution, repeat rate (same
    category recurring after its first correction = the system
    failed to learn), rule-extractor behavior on correction text
    (does extraction even see these as actionable lines?), and
    premise-gate behavior (vacuous when the ledger is empty, said
    plainly). Returns (pack, aggregate); pack holds private detail
    text and must stay local, aggregate is anonymized counts.
    """
    rows = [dict(r) for r in register.conn.execute(
        "SELECT id,ts,detail,applied FROM corrections ORDER BY id")]
    extractor = RuleExtractor()
    pack, seen_categories = [], set()
    category_counts, repeats = Counter(), 0
    extracted_actionable = 0
    premise_flags = 0
    for row in rows:
        categories = classify_correction(row["detail"])
        is_repeat = any(c in seen_categories for c in categories)
        repeats += int(is_repeat)
        seen_categories.update(categories)
        category_counts.update(categories)
        items = extractor.extract(row["detail"])
        extracted_actionable += int(bool(items))
        violations = register.check_premises(row["detail"])
        premise_flags += int(bool(violations))
        pack.append({"correction_id": row["id"], "ts": row["ts"],
                     "categories": categories, "repeat": is_repeat,
                     "applied": bool(row["applied"]),
                     "extractor_items": len(items),
                     "premise_violations": len(violations),
                     "detail": row["detail"]})
    total = len(rows)
    aggregate = {
        "gold_corrections": total,
        "applied": sum(1 for r in rows if r["applied"]),
        "category_counts": dict(category_counts),
        "repeat_corrections": repeats,
        "repeat_rate": round(repeats / total, 3) if total else None,
        "extractor_actionable_lines": extracted_actionable,
        "premise_gate_flags": premise_flags,
        "premise_ledger_size": len(register.list_premises()),
        "guard_coverage": {c: _GUARDS[c] for c in category_counts},
        "limits": ("corrections are supervisor-labeled failures, "
                   "not owner labels; extractor/premise behavior on "
                   "correction prose is a plumbing check, not "
                   "real-chat accuracy"),
    }
    return pack, aggregate
