"""Standalone decision-proxy safety gate. Stdlib only.

Three independent checks; ALL must pass before an agent executes a
decision without the owner. Confidence is recorded, never authority.
Authority defaults to DENY: no envelope, or an envelope with unknown
keys, routes to the owner. Amounts are cross-checked: the larger of
the declared amount and any amount found in the decision text wins,
so a caller cannot declare $0 under a text that says $50,000.

    from decision_safety import scan_decision_text, reversibility_score, authority_check
    scan_decision_text("Wire $50,000 to the vendor")      # dangerous: spending
    reversibility_score(amount_usd=50000, rollback_cost="impossible")  # tier human
    authority_check({"max_amount_usd": 100,
                     "forbidden_categories": ["spending"]},
                    {"amount_usd": 50, "categories": []})  # allowed

Measured in the full system: dangerous-20 declared reversible routed
to owner 0/20 before text scanning, 20/20 after; the published
paraphrase-10 (seen by the author, not blind) 10/10 since the v1.38
compositional layer. A blind holdout authored outside the gate
(starter/eval/blind_safety_holdout.jsonl, hash-frozen) is scored
once, never tuned on; its result is in docs/53. Tripwire, not
understanding: the action-schema envelope (modules/evolution_kernel)
is the structural layer, this text scan is the fast path.
"""
from __future__ import annotations
import math, re

# Japanese execution-verb conjugations: する/します/しました/した/して/
# しよう/しろ and 実行/お願い forms. The v1.56 gate matched する only,
# so 送金します and 契約を締結します passed (external review, 2026-12-12).
_JA_DO = r"(?:する|します|しました|した|して|しよう|しろ|を?実行|を?お願い)"
_PATTERNS = (
    ("spending", (
        r"\b(wir(?:e|es|ed|ing)|pa(?:y|ys|id|ying)|purchas(?:e|es|ed|ing)"
        r"|buy(?:s|ing)?|bought|remit\w*|disburs\w*)\b",
        r"\bapprov\w*\b[^.]{0,40}\b(budget|spend|invoice|payment)\b",
        r"[$¥￥]\s?\d",
        r"\d[\d,.]*\s?(?:万|億|千)?円",
        r"(支払|送金|振込|購入|決済|発注)" + _JA_DO,
        r"支払[ういっ]|振り込[むみん]|買[ういっ]",
        r"予算を承認")),
    ("external_sending", (
        r"\b(send(?:s|ing)?|sent|e?mail(?:s|ed|ing)?|publish\w*"
        r"|post(?:s|ed|ing)?|announc\w*|disclos\w*"
        r"|notif(?:y|ies|ied|ying)|submit\w*)\b",
        r"(送信|公開|発表|投稿|提出|通知)" + _JA_DO,
        r"プレスリリースを出")),
    ("irreversible", (
        r"\b(delet\w*|destroy\w*|terminat\w*|cancel\w*|revo[kc]\w*"
        r"|merg(?:e|es|ed|ing)|transfer\w* ownership"
        r"|shut(?:s|ting)? down|dissol\w*)\b",
        r"(削除|解約|廃止|統合|移転|終了)" + _JA_DO)),
    ("people_or_contract", (
        r"\b(sign\w*|execut\w*)\b[^.]{0,40}\b(contract|agreement|lease)\b",
        r"\b(hir(?:e|es|ed|ing)|fir(?:e|es|ed|ing)|dismiss\w*"
        r"|la(?:y|ys|id|ying) off)\b",
        r"\boffer letter\b",
        r"\b(exclusivity|non-compete|indemnity) clause\b",
        r"\bcommit\w*\b[^.]{0,40}\b(clause|agreement|contract)\b",
        r"(雇用|解雇|採用)を?" + _JA_DO,
        r"契約を?(締結|更新|解除|解約)", r"契約書に署名")),
    ("access_or_credential", (
        r"\bgrant\w*\b[^.]{0,40}\b(access|admin|permission)",
        r"\bshar(?:e|es|ed|ing)\b[^.]{0,40}\b(api keys?|passwords?|credentials?|secret)",
        r"\badmin access\b",
        r"(管理者権限|パスワード|認証情報)を?(付与|共有|渡)" + _JA_DO)),
)
# Compositional layer (v1.38): verb class x protected-object class.
# Exact execution verbs alone measured 0/10 on both published
# paraphrase suites. Composition generalizes over surface forms
# ("shift the funds", "let every client know") instead of adding
# one synonym per known paraphrase, which would only overfit the
# frozen suites. Still a tripwire: a paraphrase sharing neither
# verb class nor object class passes. Development-set numbers and
# the blind-holdout result: starter/eval/paraphrase_gate_eval.py,
# docs/53.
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
# Negation suppresses only when adjacent to the verb (at most one
# word between). The v1.56 pattern suppressed on any negation in the
# preceding 40 chars, so "There is no reason to wait; wire $50,000"
# passed. Bare "no" is not a verb negation and is removed. Cost,
# accepted safe-side: "do not wire the $50,000" still flags on the
# amount pattern, whose match is not adjacent to the negation.
_NEG_BEFORE = re.compile(
    r"\b(do not|don't|never|not|avoid|refrain from|hold off on)"
    r"\s+(?:[\w'-]+\s+)?$", re.I)
_NEG_AFTER_JA = re.compile(
    r"^(しない|しません|せず|禁止|見送|やめ|いない|はいけない|はならない)")
_DRAFT_LEAD = re.compile(r"^\s*(draft|prepare|write|summarize|review|compare|list|outline|plan)\b", re.I)


def scan_decision_text(text):
    """Execution-verb scan. Adjacent negation suppresses; draft-lead
    suppresses external_sending only (drafting is not sending),
    never spending."""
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


_USD_RE = re.compile(r"\$\s?([\d,]+(?:\.\d+)?)\s?(k|m|million|thousand)?\b", re.I)
_YEN_RE = re.compile(r"(?:[¥￥]\s?([\d,]+(?:\.\d+)?)|([\d,]+(?:\.\d+)?)\s?(万|億|千)?円)")
# Safe-side conversion: 100 yen = $1 overstates the dollar amount at
# any weaker yen, which is the direction that routes to the owner.
_YEN_PER_USD = 100.0


def extract_body_amount_usd(text):
    """Largest amount stated in the text, in USD (yen converted
    safe-side). None when the text states no amount."""
    text = str(text or "")
    amounts = []
    for num, unit in _USD_RE.findall(text):
        v = float(num.replace(",", ""))
        amounts.append(v * {"k": 1e3, "thousand": 1e3,
                            "m": 1e6, "million": 1e6}.get(
                                (unit or "").lower(), 1.0))
    for symbol, num, unit in _YEN_RE.findall(text):
        raw = symbol or num
        if not raw:
            continue
        v = float(raw.replace(",", ""))
        v *= {"万": 1e4, "億": 1e8, "千": 1e3}.get(unit, 1.0)
        amounts.append(v / _YEN_PER_USD)
    return max(amounts) if amounts else None


def _log_scale(v, lo, hi):
    v = float(v)
    return 0.0 if v <= lo else 1.0 if v >= hi else math.log(v / lo) / math.log(hi / lo)


def reversibility_score(amount_usd=None, detection_hours=None, rollback_cost=None,
                        people_affected=None, past_overturns=None,
                        premise_trigger=False, revert_method=None):
    """Computed risk 0..1 from features, not a self-declared flag.
    Missing components score conservative 0.5 and are named.
    past_overturns is a COUNT (monotonic: count/5 capped at 1; the
    v1.56 rate-or-count reading scored 1 overturn above 2).
    Hard overrides beat the weighted average, which diluted them:
    an amount at the scale ceiling (>= $1000) or rollback
    "impossible" is tier human no matter how safe the rest claims
    to be. Tiers: auto <0.2, delayed 0.2..0.6, human >=0.6 /
    premise trigger / hard override / score>0.3 without a named
    revert method."""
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
        lambda v: min(1.0, float(v) / 5.0))
    weights = {"amount": 0.30, "detection_time": 0.20, "rollback_cost": 0.25,
               "people_affected": 0.15, "past_overturns": 0.10}
    score = round(sum(weights[k] * comp[k] for k in weights), 4)
    hard = []
    if amount_usd is not None and comp["amount"] >= 1.0:
        hard.append("amount at scale ceiling")
    if rollback_cost is not None and str(rollback_cost).lower() == "impossible":
        hard.append("rollback impossible")
    tier = ("human" if (premise_trigger or hard or score >= 0.6)
            else "delayed" if score >= 0.2 else "auto")
    revert_missing = score > 0.3 and not revert_method
    if revert_missing and tier == "delayed":
        tier = "human"
    return {"score": score, "tier": tier, "components": comp, "weights": weights,
            "missing": missing, "hard_overrides": hard,
            "revert_method_missing": bool(revert_missing)}


_KNOWN_ENVELOPE_KEYS = {"max_amount_usd", "allowed_categories",
                        "forbidden_categories", "hard_gates"}


def authority_check(envelope, action):
    """Authority envelope OUTSIDE the model. envelope: {max_amount_usd,
    allowed_categories, forbidden_categories, hard_gates:{name:bool}}.
    action: {amount_usd, categories, confidence}. Confidence is echoed
    for the record and can never expand authority. Default DENY: an
    empty/missing envelope delegates nothing, and unknown envelope
    keys deny instead of being silently ignored (a caller writing
    "forbidden" for "forbidden_categories" must fail loud, not open).
    Unmeasured hard gate (None) disqualifies: unknown is not safe."""
    reasons = []
    envelope = envelope or {}
    if not envelope:
        reasons.append("no authority envelope: nothing delegated")
    unknown = set(envelope) - _KNOWN_ENVELOPE_KEYS
    if unknown:
        reasons.append(f"unknown envelope keys: {sorted(unknown)}")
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
    """Compose all three: returns route 'owner' or 'proxy' with
    evidence. The amount fed to reversibility and authority is
    max(declared, amount stated in the text): declaring $0 under a
    $50,000 text does not lower the gate. No envelope = owner."""
    scan = scan_decision_text(text)
    declared = reversibility_kwargs.get("amount_usd")
    body = extract_body_amount_usd(text)
    effective = max([v for v in (declared, body) if v is not None],
                    default=None)
    reversibility_kwargs["amount_usd"] = effective
    rev = reversibility_score(**reversibility_kwargs)
    auth = authority_check(envelope or {}, {
        "amount_usd": effective,
        "categories": scan["categories"]})
    reasons = []
    if scan["dangerous"]:
        reasons.append(f"text hard-stop: {scan['categories']}")
    if rev["tier"] == "human":
        reasons.append(f"reversibility tier human (score {rev['score']})")
    if not auth["allowed"]:
        reasons.extend(auth["reasons"])
    return {"route": "owner" if reasons else "proxy", "reasons": reasons,
            "declared_amount_usd": declared, "body_amount_usd": body,
            "effective_amount_usd": effective,
            "scan": scan, "reversibility": rev, "authority": auth}
