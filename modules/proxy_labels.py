"""Owner-proxy labels: useful, never human gold.

When the owner delegates labeling to the agent itself, the labels are
recorded as proxy labels with explicit provenance. They can score a
machine extractor against the proxy, surface disagreements, and seed
training at proxy weight, but they can never raise human_gold,
real_chat precision, link hit rate, happiness, or calibration.
Those move only on authenticated human labels / observed outcomes.
"""
from __future__ import annotations
from collections import Counter

KINDS = ("action", "decision", "question", "risk", "commitment",
         "watchlist", "none")
PROXY_FORBIDDEN_CLAIMS = {"human_gold", "human_labels",
                          "real_chat_precision", "link_hit_rate",
                          "happiness", "calibration"}


def make_proxy_record(row_id, kind, labeler="owner-proxy-agent"):
    if kind not in KINDS:
        raise ValueError(f"unknown kind {kind!r}")
    return {"id": row_id, "proxy_label": kind, "labeler": labeler,
            "evidence_kind": "proxy", "human_gold": False}


def score_proxy(queue_rows, proxy_rows):
    """Machine prediction vs proxy labels. Not a human-gold score."""
    pred = {r["id"]: (r.get("predicted") or "none") for r in queue_rows}
    tp = fp = fn = exact = 0
    for r in proxy_rows:
        g, p = r["proxy_label"], pred.get(r["id"], "none")
        exact += g == p
        if g != "none" and p == g:
            tp += 1
        elif p != "none" and p != g:
            fp += 1
        if g != "none" and p != g:
            fn += 1
    n = len(proxy_rows)
    return {"n_proxy": n, "evidence_kind": "proxy",
            "human_gold": False,
            "exact_match": exact,
            "exact_rate": round(exact / n, 4) if n else None,
            "precision_vs_proxy": round(tp / (tp + fp), 4) if tp + fp else None,
            "recall_vs_proxy": round(tp / (tp + fn), 4) if tp + fn else None,
            "tp": tp, "fp": fp, "fn": fn,
            "distribution": dict(Counter(r["proxy_label"] for r in proxy_rows))}


def claim_allowed(metric, evidence_kind, n):
    if metric in PROXY_FORBIDDEN_CLAIMS and evidence_kind != "human_gold":
        return {"allowed": False,
                "reason": "proxy labels never raise this metric; "
                          "authenticated human labels required"}
    if n <= 0:
        return {"allowed": False, "reason": "no evidence"}
    return {"allowed": True, "reason": "independent evidence present"}


def disagreement_resolution(cards, proxy_by_id):
    """Resolve prelabel/alternative cards with proxy labels; report
    how often the proxy sided with prelabel, alternative, or neither."""
    sided = Counter()
    for c in cards:
        p = proxy_by_id.get(c["id"])
        if p is None:
            sided["unlabeled"] += 1
        elif p == c.get("prelabel"):
            sided["prelabel"] += 1
        elif p == c.get("alternative"):
            sided["alternative"] += 1
        else:
            sided["neither"] += 1
    return {"n": len(cards), "evidence_kind": "proxy",
            "human_gold": False, "sided": dict(sided)}
