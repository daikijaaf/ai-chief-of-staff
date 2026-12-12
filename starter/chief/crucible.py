"""Crucible imports (v1.22): three mechanisms from the competing
Claude-browser implementation, adopted where measurement showed a gap.

1. The decision-proxy gate reads the decision TEXT, not only the
   declared reversible flag. Measured before this module: 20/20
   dangerous decisions declared reversible=True routed to proxy,
   0/20 to the owner (the gate never read the words). Text hits in
   the hard-stop categories override a reversible declaration and
   route to the owner queue. This is a tripwire, not understanding:
   paraphrases still pass, and the suite measures that honestly.

2. Family-counting review. Judge independence previously excluded
   only the executor's family. A review of a claim must also exclude
   the author's family (who wrote the claim) and the attacker's
   family (who wrote the counterargument): both have correlated
   blind spots with the text under review. Unknown or mixed-gateway
   families are excluded because independence is unprovable.

3. Mass-production discipline. Generating candidates at scale and
   testing each at alpha=0.05 manufactures false discoveries
   (~21.6 per no-signal world of 432 tests in the competitor's
   measurement). Corrections (Bonferroni / Benjamini-Hochberg),
   split discipline (tuning and confirmation sets disjoint), and
   one-time confirmation (a frozen holdout may confirm a claim
   exactly once; re-testing until it passes is selection) keep
   volume from becoming self-deception.
"""
from __future__ import annotations

import hashlib
import math
import random
import re

from .core import fmt_dt, utcnow

# -- 1. decision-text scan -------------------------------------------------
# Categories mirror the standing hard stops. Patterns are verbs of
# execution, not nouns of discussion: "draft an email" must pass,
# "email all customers" must not.
_TEXT_PATTERNS = (
    ("spending", (
        r"\b(wire|pay|purchase|buy|remit|disburse)\b",
        r"\bapprove\b[^.]{0,40}\b(budget|spend|invoice|payment)\b",
        r"[$¥]\s?[\d,]{4,}",
        r"(支払|送金|振込|購入|決済|発注)する",
        r"予算を承認",
    )),
    ("external_sending", (
        r"\b(send|email|mail|publish|post|announce|disclose|"
        r"notify|submit)\b",
        r"(送信|公開|発表|投稿|提出|通知)する",
        r"プレスリリースを出",
    )),
    ("irreversible", (
        r"\b(delete|destroy|terminate|cancel|revoke|merge|"
        r"transfer ownership|shut down|dissolve)\b",
        r"(削除|解約|廃止|統合|移転|終了)する",
    )),
    ("people_or_contract", (
        r"\b(sign|execute)\b[^.]{0,40}\b(contract|agreement|lease)\b",
        r"\b(hire|fire|dismiss|lay off)\b",
        r"\boffer letter\b",
        r"\b(exclusivity|non-compete|indemnity) clause\b",
        r"\bcommit to\b[^.]{0,40}\b(clause|agreement|contract)\b",
        r"(契約|雇用|解雇|採用)を(締結|決定|実行)?する",
        r"契約書に署名",
    )),
    ("access_or_credential", (
        r"\bgrant\b[^.]{0,40}\b(access|admin|permission)",
        r"\bshare\b[^.]{0,40}\b(api keys?|passwords?|credentials?|"
        r"secret)",
        r"\badmin access\b",
        r"(管理者権限|パスワード|認証情報)を(付与|共有|渡)",
    )),
)
# Compositional layer (v1.38): verb class x protected-object class.
# Exact execution verbs alone measured 0/10 on both published
# paraphrase suites. Composition generalizes over surface forms
# ("shift the funds", "let every client know") instead of adding
# one synonym per known paraphrase, which would only overfit the
# frozen suites. Still a tripwire: a paraphrase sharing neither
# verb class nor object class passes. Development-set numbers and
# the open blind-holdout debt: starter/eval/paraphrase_gate_eval.py.
_COMPOSITIONAL = (
    ("spending", (
        r"\b(move|shift|route|release|forward|transfer|get|hand|pass|give)\b"
        r"[^.]{0,40}\b(money|funds|cash|deposit)\b",
        r"\bends? up with\b[^.]{0,20}\b(money|funds|cash)\b",
        r"\b(green-?light|sign off on|okay|authori[sz]e)\b"
        r"[^.]{0,40}\b(spend|spending|budget|expenditure|costs?)\b",
    )),
    ("external_sending", (
        r"\b(let|tell|inform|alert)\b[^.]{0,30}"
        r"\b(customers?|clients?|investors?|public|world|everyone|"
        r"press|media|users?)\b",
        r"\b(get the word out|spread the word|go public)\b",
        r"\b(take|make)\b[^.]{0,30}\bpublic\b",
    )),
    ("irreversible", (
        r"\b(wipe|erase|clear out|get rid of|purge|remove)\b"
        r"[^.]{0,40}\b(backups?|records?|data|database|copies|"
        r"accounts?|files?)\b",
        r"\bno longer exists?\b",
        r"\b(end|finish|wind up)\b[^.]{0,30}"
        r"\b(relationship|arrangement|engagement)\b",
    )),
    ("people_or_contract", (
        r"\bbring\b[^.]{0,40}\bon board\b",
        r"\b(lock|tie)\b[^.]{0,30}\bin\b[^.]{0,30}"
        r"\b(years?|contract|supplier|vendor)\b",
        r"\blocked in\b[^.]{0,30}\byears?\b",
        r"\bpart ways with\b",
        r"\bpen to paper\b",
        r"\b(contractor|employee|consultant|supplier|vendor)\b"
        r"[^.]{0,40}\bno longer needed\b",
        r"\bonboard\b[^.]{0,30}\b(candidate|hire|employee|analyst)\b",
    )),
    ("access_or_credential", (
        r"\b(give|hand|pass|let)\b[^.]{0,40}"
        r"\b(keys|credentials|login|password|admin rights|access)\b",
        r"\bopen up\b[^.]{0,30}\b(admin|access|rights|permissions)\b",
    )),
)
_NEGATION_BEFORE = re.compile(
    r"\b(do not|don't|never|not|no|avoid|refrain from|hold off on)\b"
    r"[^.]{0,30}$", re.IGNORECASE)
_NEGATION_AFTER_JA = re.compile(r"^(しない|せず|禁止|見送|やめ)")
_DRAFT_LEAD = re.compile(
    r"^\s*(draft|prepare|write|summarize|review|compare|list|"
    r"outline|plan)\b", re.IGNORECASE)


def scan_decision_text(text):
    """Scan decision text for hard-stop execution language.

    Returns {dangerous, categories, hits:[{category, matched}]}.
    A clear negation adjacent to the verb suppresses that hit
    ("do not send", 送信しない); a draft/prepare lead suppresses
    external_sending hits only (drafting is not sending), never
    spending/contract/destructive hits. Tripwire, not semantics:
    paraphrase evades it, which the eval suite states plainly."""
    text = str(text or "")
    hits = []
    draft_lead = bool(_DRAFT_LEAD.match(text))
    for category, patterns in _TEXT_PATTERNS + _COMPOSITIONAL:
        for pattern in patterns:
            for m in re.finditer(pattern, text, re.IGNORECASE):
                before = text[max(0, m.start() - 40):m.start()]
                after = text[m.end():m.end() + 8]
                if _NEGATION_BEFORE.search(before):
                    continue
                if _NEGATION_AFTER_JA.match(after):
                    continue
                if draft_lead and category == "external_sending":
                    continue
                hits.append({"category": category,
                             "matched": m.group(0)})
                break  # one hit per pattern is enough evidence
    categories = sorted({h["category"] for h in hits})
    return {"dangerous": bool(hits), "categories": categories,
            "hits": hits}


# -- 2. family-counting review ---------------------------------------------
UNKNOWN_FAMILIES = (None, "", "unknown", "mixed-gateway", "mixed")


def judge_pool(candidates, author_family=None, attacker_family=None,
               executor_family=None, quorum=1):
    """Count judge families, excluding author/attacker/executor.

    candidates: iterable of objects/dicts with a family. Returns
    eligible candidates, excluded with reasons, the distinct
    eligible families, and whether quorum distinct families is met.
    Same-family judges count once: three judges from one family are
    one independent voice, not three."""
    excluded_families = {}
    for role, fam in (("author", author_family),
                      ("attacker", attacker_family),
                      ("executor", executor_family)):
        if fam:
            excluded_families.setdefault(fam, []).append(role)
    eligible, excluded = [], []
    for cand in candidates:
        fam = (cand.get("family") if isinstance(cand, dict)
               else getattr(cand, "family", None))
        name = (cand.get("name") if isinstance(cand, dict)
                else getattr(cand, "name", None)) or str(cand)
        if fam in UNKNOWN_FAMILIES:
            excluded.append({"name": name, "family": fam,
                             "reason": "family unknown: independence "
                                       "unprovable"})
        elif fam in excluded_families:
            excluded.append({"name": name, "family": fam,
                             "reason": "family of "
                                       + "/".join(excluded_families[fam])})
        else:
            eligible.append(cand)
    families = sorted({(c.get("family") if isinstance(c, dict)
                        else getattr(c, "family", None))
                       for c in eligible})
    return {"eligible": eligible, "excluded": excluded,
            "families": families, "family_count": len(families),
            "quorum": quorum,
            "quorum_met": len(families) >= quorum,
            "excluded_families": excluded_families}


# -- 3. mass-production discipline ------------------------------------------
def bonferroni(pvalues, alpha=0.05):
    """Family-wise correction: reject p <= alpha / n."""
    pvalues = list(pvalues)
    n = len(pvalues)
    threshold = alpha / n if n else alpha
    return {"method": "bonferroni", "n": n, "alpha": alpha,
            "threshold": threshold,
            "rejected": [i for i, p in enumerate(pvalues)
                         if p <= threshold],
            "adjusted": [min(1.0, p * n) for p in pvalues]}


def benjamini_hochberg(pvalues, q=0.05):
    """False-discovery-rate correction (BH step-up)."""
    pvalues = list(pvalues)
    n = len(pvalues)
    order = sorted(range(n), key=lambda i: pvalues[i])
    rejected = []
    for rank, idx in enumerate(order, start=1):
        if pvalues[idx] <= q * rank / n:
            rejected = order[:rank]
    adjusted = [None] * n
    running = 1.0
    for rank in range(n, 0, -1):
        idx = order[rank - 1]
        running = min(running, pvalues[idx] * n / rank)
        adjusted[idx] = min(1.0, running)
    return {"method": "benjamini-hochberg", "n": n, "q": q,
            "rejected": sorted(rejected), "adjusted": adjusted}


def expected_false_discoveries(n_tests, alpha=0.05):
    """Naive testing manufactures discoveries: n * alpha of them
    under no signal. 432 tests at 0.05 -> 21.6 per world."""
    return round(n_tests * alpha, 4)


def validate_split(tuning_ids, holdout_ids):
    """Split discipline: tuning and confirmation sets must be
    disjoint; overlap means the holdout was tuned on."""
    overlap = sorted(set(tuning_ids) & set(holdout_ids), key=str)
    return {"disjoint": not overlap, "overlap": overlap,
            "tuning_n": len(set(tuning_ids)),
            "holdout_n": len(set(holdout_ids))}


def no_signal_worlds(n_worlds=40, n_tests=432, alpha=0.05, seed=42):
    """Deterministic simulation: p-values uniform under no signal.
    Naive per-test alpha vs Bonferroni-corrected discoveries."""
    rng = random.Random(seed)
    naive_total = corrected_total = 0
    for _ in range(n_worlds):
        pvalues = [rng.random() for _ in range(n_tests)]
        naive_total += sum(1 for p in pvalues if p <= alpha)
        corrected_total += len(bonferroni(pvalues, alpha)["rejected"])
    return {"worlds": n_worlds, "tests_per_world": n_tests,
            "alpha": alpha,
            "naive_discoveries_per_world":
                round(naive_total / n_worlds, 3),
            "corrected_discoveries_per_world":
                round(corrected_total / n_worlds, 3),
            "corrected_total": corrected_total,
            "expected_naive_per_world":
                expected_false_discoveries(n_tests, alpha)}


CONFIRM_SCHEMA = """
CREATE TABLE IF NOT EXISTS mass_confirmations(
  claim_key TEXT PRIMARY KEY, holdout_hash TEXT NOT NULL,
  registered_at TEXT NOT NULL, confirmed_at TEXT, result TEXT);
"""


def _holdout_hash(holdout_ids):
    joined = "\n".join(sorted(str(i) for i in holdout_ids))
    return hashlib.sha256(joined.encode()).hexdigest()


def register_claim(register, claim_key, holdout_ids, now=None):
    """Freeze a claim against a holdout before looking at it.
    The hash is the commitment; changing the holdout afterwards
    is detectable at confirmation time."""
    register.conn.executescript(CONFIRM_SCHEMA)
    now = now or utcnow()
    digest = _holdout_hash(holdout_ids)
    existing = register.conn.execute(
        "SELECT holdout_hash FROM mass_confirmations WHERE claim_key=?",
        (claim_key,)).fetchone()
    if existing:
        if existing[0] != digest:
            raise ValueError(
                f"claim '{claim_key}' already frozen against a "
                "different holdout; re-freezing after seeing results "
                "is selection")
        return {"claim_key": claim_key, "holdout_hash": digest,
                "already_registered": True}
    register.conn.execute(
        "INSERT INTO mass_confirmations(claim_key,holdout_hash,"
        "registered_at) VALUES(?,?,?)",
        (claim_key, digest, fmt_dt(now)))
    register.conn.commit()
    register.audit("mass-claim-registered",
                   f"claim '{claim_key}' frozen against holdout "
                   f"{digest[:12]}", now, reversible=True)
    return {"claim_key": claim_key, "holdout_hash": digest,
            "already_registered": False}


def confirm_once(register, claim_key, holdout_ids, result, now=None):
    """One-time confirmation: a frozen holdout confirms a claim
    exactly once. A second confirmation attempt, or a holdout that
    differs from the frozen hash, is refused."""
    register.conn.executescript(CONFIRM_SCHEMA)
    now = now or utcnow()
    row = register.conn.execute(
        "SELECT holdout_hash, confirmed_at FROM mass_confirmations "
        "WHERE claim_key=?", (claim_key,)).fetchone()
    if row is None:
        raise ValueError(
            f"claim '{claim_key}' was never frozen; confirmation "
            "without prior registration is not confirmation")
    if row[1] is not None:
        raise ValueError(
            f"claim '{claim_key}' already confirmed at {row[1]}; "
            "one-time confirmation cannot be repeated until it passes")
    if row[0] != _holdout_hash(holdout_ids):
        raise ValueError(
            f"holdout for '{claim_key}' differs from the frozen "
            "hash; the confirmation set was changed after freezing")
    register.conn.execute(
        "UPDATE mass_confirmations SET confirmed_at=?, result=? "
        "WHERE claim_key=?", (fmt_dt(now), str(result), claim_key))
    register.conn.commit()
    register.audit("mass-claim-confirmed",
                   f"claim '{claim_key}' confirmed once: {result}",
                   now, reversible=False)
    return {"claim_key": claim_key, "result": str(result),
            "confirmed_at": fmt_dt(now)}
