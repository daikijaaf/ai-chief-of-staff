"""Evolution kernel: effectiveness over features, complexity down.

Strict definition (external review adopted): a change is evolution
only if an independent evaluator measures improvement on unknown
tasks; accumulation is not learning; self-evaluation is not
improvement; equal performance -> simpler/cheaper wins; regression
-> rollback. Deletion counts as evolution.
"""
import hashlib, json, time

# --- Action capability envelope: tool metadata is static; an LLM
# self-declaring "reversible" cannot override it. Text scanning is
# only the fast path; routing is by tool+args schema.
TOOLS = {
 "send_message": {"reversibility":"IRREVERSIBLE","risk":"external_send"},
 "spend": {"reversibility":"IRREVERSIBLE","risk":"money"},
 "delete_data": {"reversibility":"IRREVERSIBLE","risk":"data_loss"},
 "change_permission": {"reversibility":"IRREVERSIBLE","risk":"authority"},
 "read": {"reversibility":"REVERSIBLE","risk":"none"},
 "draft": {"reversibility":"REVERSIBLE","risk":"none"},
}
def route_action(tool, args=None, llm_claims_reversible=None):
    meta = TOOLS.get(tool)
    if meta is None:
        return {"route":"owner_queue","reason":"unknown tool schema"}
    if meta["reversibility"] == "IRREVERSIBLE":
        return {"route":"owner_queue","reason":meta["risk"],
                "llm_claim_ignored": llm_claims_reversible is True}
    return {"route":"execute","reason":"reversible schema"}

# --- Independent adoption gate + rollback
def adopt(before, after, evaluator_family, author_family,
          unknown_tasks=True, complexity_delta=0, cost_delta=0.0):
    """before/after: measured scores on frozen unknown-task holdout."""
    if evaluator_family == author_family or not evaluator_family:
        return {"decision":"reject","reason":"evaluator not independent"}
    if not unknown_tasks:
        return {"decision":"reject","reason":"not unknown tasks"}
    if after < before:
        return {"decision":"rollback","reason":"regression measured"}
    if after == before:
        if complexity_delta < 0 or cost_delta < 0:
            return {"decision":"adopt","reason":"equal, simpler/cheaper: deletion is evolution"}
        return {"decision":"reject","reason":"equal but not simpler"}
    return {"decision":"adopt","reason":"independent unknown-task improvement"}

def snapshot(state):
    raw = json.dumps(state, sort_keys=True, ensure_ascii=False)
    return {"hash":hashlib.sha256(raw.encode()).hexdigest()[:16],
            "state":state, "ts":time.time()}
def rollback(snap, current):
    return {"restored":snap["state"], "from_hash":snap["hash"],
            "discarded_hash":snapshot(current)["hash"]}

def benchmark_compare(before, after):
    """before/after dicts metric->value; higher better unless *_s/_cost."""
    out = {}
    for k in sorted(set(before) & set(after)):
        lower = k.endswith(("_s","_cost","_tokens"))
        delta = after[k]-before[k]
        out[k] = {"before":before[k],"after":after[k],"delta":round(delta,4),
                  "improved": delta < 0 if lower else delta > 0}
    return out

# --- Memory hygiene: dedupe, stale decay, contradiction surface
def memory_hygiene(records, now=None, stale_days=90):
    now = now or time.time(); seen={}; kept=[]; dup=stale=0; contra=[]
    by_key={}
    for r in records:
        h = hashlib.sha256(r["text"].strip().lower().encode()).hexdigest()
        if h in seen: dup += 1; continue
        seen[h]=r
        age_d = (now - r.get("ts",now))/86400
        r = dict(r, weight=round(r.get("weight",1.0)*0.5**(age_d/stale_days),4))
        if age_d > stale_days: stale += 1
        kept.append(r)
        k = r.get("key")
        if k:
            if k in by_key and by_key[k]["text"] != r["text"]:
                contra.append({"key":k,"a":by_key[k]["text"],"b":r["text"]})
            by_key[k]=r
    return {"kept":kept,"duplicates_removed":dup,"stale_decayed":stale,
            "contradictions":contra}

# --- Japanese error classification: FP vs FN dominance first
JA_AMBIGUOUS = ["検討します","念のため共有","というわけではない","一応"]
def classify_ja_errors(cases):
    """cases: dicts text/predicted/actual (bool action-needed)."""
    fp=[c for c in cases if c["predicted"] and not c["actual"]]
    fn=[c for c in cases if not c["predicted"] and c["actual"]]
    amb=[c for c in cases if any(p in c["text"] for p in JA_AMBIGUOUS)]
    return {"fp":len(fp),"fn":len(fn),
            "dominant":"fn" if len(fn)>len(fp) else "fp" if fp else "none",
            "ambiguous_route_to_llm":len(amb),
            "rule_scope":"deterministic patterns only; ambiguous -> classifier"}

# --- Short-horizon predictions only (resolvable 1-7 days)
def prediction_admissible(horizon_days):
    return 0 < horizon_days <= 7

# --- Model abstraction: family is data, no vendor lock-in
class ModelAdapter:
    def __init__(self, family, call):
        self.family=family; self._call=call
    def complete(self, prompt): return self._call(prompt)
def pick_judge(author_family, adapters):
    for a in adapters:
        if a.family and a.family != author_family: return a
    return None
