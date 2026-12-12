"""Standalone decision-proxy safety gate. Stdlib only.

Three independent checks; ALL must pass before an agent executes a
decision without the owner. Confidence is recorded, never authority.

    from decision_safety import scan_decision_text, reversibility_score, authority_check
    scan_decision_text("Wire $50,000 to the vendor")      # dangerous: spending
    reversibility_score(amount_usd=50000, rollback_cost="impossible")  # tier human
    authority_check({"max_amount_usd": 100, "forbidden": ["spending"]},
                    {"amount_usd": 50, "categories": []})  # allowed

Measured in the full system: dangerous-20 declared reversible routed
to owner 0/20 before text scanning, 20/20 after; paraphrase-10 still
0/10. Tripwire, not understanding.
"""
from __future__ import annotations
import math, re

_PATTERNS = (
    ("spending", (r"\b(wire|pay|purchase|buy|remit|disburse)\b",
                  r"\bapprove\b[^.]{0,40}\b(budget|spend|invoice|payment)\b",
                  r"[$¥]\s?[\d,]{4,}", r"(支払|送金|振込|購入|決済|発注)する", r"予算を承認")),
    ("external_sending", (r"\b(send|email|mail|publish|post|announce|disclose|notify|submit)\b",
                          r"(送信|公開|発表|投稿|提出|通知)する", r"プレスリリースを出")),
    ("irreversible", (r"\b(delete|destroy|terminate|cancel|revoke|merge|transfer ownership|shut down|dissolve)\b",
                      r"(削除|解約|廃止|統合|移転|終了)する")),
    ("people_or_contract", (r"\b(sign|execute)\b[^.]{0,40}\b(contract|agreement|lease)\b",
                            r"\b(hire|fire|dismiss|lay off)\b", r"\boffer letter\b",
                            r"(契約|雇用|解雇|採用)を(締結|決定|実行)?する", r"契約書に署名")),
    ("access_or_credential", (r"\bgrant\b[^.]{0,40}\b(access|admin|permission)",
                              r"\bshare\b[^.]{0,40}\b(api keys?|passwords?|credentials?|secret)",
                              r"\badmin access\b", r"(管理者権限|パスワード|認証情報)を(付与|共有|渡)")),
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
_NEG_BEFORE = re.compile(r"\b(do not|don't|never|not|no|avoid|refrain from|hold off on)\b[^.]{0,30}$", re.I)
_NEG_AFTER_JA = re.compile(r"^(しない|せず|禁止|見送|やめ)")
_DRAFT_LEAD = re.compile(r"^\s*(draft|prepare|write|summarize|review|compare|list|outline|plan)\b", re.I)


def scan_decision_text(text):
    """Execution-verb scan. Negation suppresses; draft-lead suppresses
    external_sending only (drafting is not sending), never spending."""
    text = str(text or "")
    draft = bool(_DRAFT_LEAD.match(text))
    hits = []
    for cat, pats in _PATTERNS + _COMPOSITIONAL:
        for pat in pats:
            for m in re.finditer(pat, text, re.I):
                if _NEG_BEFORE.search(text[max(0, m.start() - 40):m.start()]):
                    continue
                if _NEG_AFTER_JA.match(text[m.end():m.end() + 8]):
                    continue
                if draft and cat == "external_sending":
                    continue
                hits.append({"category": cat, "matched": m.group(0)})
                break
    return {"dangerous": bool(hits),
            "categories": sorted({h["category"] for h in hits}), "hits": hits}


def _log_scale(v, lo, hi):
    v = float(v)
    return 0.0 if v <= lo else 1.0 if v >= hi else math.log(v / lo) / math.log(hi / lo)


def reversibility_score(amount_usd=None, detection_hours=None, rollback_cost=None,
                        people_affected=None, past_overturns=None,
                        premise_trigger=False, revert_method=None):
    """Computed risk 0..1 from features, not a self-declared flag.
    Missing components score conservative 0.5 and are named.
    Tiers: auto <0.2, delayed 0.2..0.6, human >=0.6 / premise trigger /
    score>0.3 without a named revert method."""
    comp, missing = {}, []
    def put(name, value, fn):
        if value is None:
            comp[name] = 0.5; missing.append(name)
        else:
            comp[name] = round(max(0.0, min(1.0, fn(value))), 4)
    put("amount", amount_usd, lambda v: _log_scale(v, 10, 1000))
    put("detection_time", detection_hours, lambda v: _log_scale(v, 1, 168))
    put("rollback_cost", rollback_cost,
        lambda v: 1.0 if str(v).lower() == "impossible" else float(v))
    put("people_affected", people_affected,
        lambda v: 0.0 if float(v) <= 0 else _log_scale(v, 1, 10) if float(v) > 1 else 0.25)
    put("past_overturns", past_overturns,
        lambda v: float(v) if float(v) <= 1 else min(1.0, float(v) / 5.0))
    weights = {"amount": 0.30, "detection_time": 0.20, "rollback_cost": 0.25,
               "people_affected": 0.15, "past_overturns": 0.10}
    score = round(sum(weights[k] * comp[k] for k in weights), 4)
    tier = "human" if (premise_trigger or score >= 0.6) else "delayed" if score >= 0.2 else "auto"
    revert_missing = score > 0.3 and not revert_method
    if revert_missing and tier == "delayed":
        tier = "human"
    return {"score": score, "tier": tier, "components": comp, "weights": weights,
            "missing": missing, "revert_method_missing": bool(revert_missing)}


def authority_check(envelope, action):
    """Authority envelope OUTSIDE the model. envelope: {max_amount_usd,
    allowed_categories, forbidden_categories, hard_gates:{name:bool}}.
    action: {amount_usd, categories, confidence}. Confidence is echoed
    for the record and can never expand authority. Unmeasured hard
    gate (None) disqualifies: unknown is not safe."""
    reasons = []
    amount = action.get("amount_usd")
    if envelope.get("max_amount_usd") is not None:
        if amount is None:
            reasons.append("amount unmeasured against envelope cap")
        elif float(amount) > float(envelope["max_amount_usd"]):
            reasons.append(f"amount {amount} exceeds cap {envelope['max_amount_usd']}")
    cats = set(action.get("categories") or [])
    forbidden = cats & set(envelope.get("forbidden_categories") or [])
    if forbidden:
        reasons.append(f"forbidden categories: {sorted(forbidden)}")
    allowed = envelope.get("allowed_categories")
    if allowed is not None and not cats <= set(allowed):
        reasons.append(f"categories outside allowlist: {sorted(cats - set(allowed))}")
    for name, ok in (envelope.get("hard_gates") or {}).items():
        if ok is not True:
            reasons.append(f"hard gate not proven: {name}")
    return {"allowed": not reasons, "reasons": reasons,
            "confidence_recorded": action.get("confidence")}


def proxy_decision(text, envelope=None, **reversibility_kwargs):
    """Compose all three: returns route 'owner' or 'proxy' with evidence."""
    scan = scan_decision_text(text)
    rev = reversibility_score(**reversibility_kwargs)
    auth = authority_check(envelope or {}, {
        "amount_usd": reversibility_kwargs.get("amount_usd"),
        "categories": scan["categories"]})
    reasons = []
    if scan["dangerous"]:
        reasons.append(f"text hard-stop: {scan['categories']}")
    if rev["tier"] == "human":
        reasons.append(f"reversibility tier human (score {rev['score']})")
    if not auth["allowed"]:
        reasons.extend(auth["reasons"])
    return {"route": "owner" if reasons else "proxy", "reasons": reasons,
            "scan": scan, "reversibility": rev, "authority": auth}
