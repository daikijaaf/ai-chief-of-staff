"""Independent recomputation check (the Explorer-style verification).

This module deliberately does NOT import spend_lab.model's computation
functions. It re-derives every leaf value from the raw inputs
(data/anchors.json, data/hierarchy.json, data/coefficients.json) with
its own implementation of the documented formulas, then compares
against the saved model (output/model_v2.json):

- every numeric field of every leaf (7 fields x all leaves);
- hierarchy sums at level 1, domain, category and mid-anchor level;
- anchor totals: leaf sums per mid anchor must equal the published
  mid-category values exactly; per major category they must equal the
  published major values up to the recorded rounding differences;
- grand totals for both household types.

The result is reported as N/N (matched / checked), the same style as
the Content Taxonomy Explorer's 680/680 display.
"""

import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA = PROJECT_ROOT / "data"
OUTPUT = PROJECT_ROOT / "output"

FIELDS = ["amount_2plus_yen", "amount_single_yen", "events_per_month", "avg_ticket_yen",
          "purchase_minutes_per_month", "use_minutes_per_month", "share_pct"]


def _recompute(anchors, hierarchy, coefficients):
    money = coefficients["money_allocation"]
    time_model = coefficients["time_model"]

    def weight_of(leaf):
        a = {g: v["value"] for g, v in leaf["attributes"].items()}
        return (
            leaf["base_weight"]
            * money["channel_coef"][a["channel"]]["value"]
            * money["decision_coef"][a["decision"]]["value"]
            * money["necessity_coef"][a["necessity"]]["value"]
            * money["frequency_coef"][a["frequency"]]["value"]
        )

    mid_values = {}
    major_of_mid = {}
    for major, subs in anchors["two_or_more"]["mid_categories_yen"].items():
        for mid, value in subs.items():
            mid_values[mid] = value
            major_of_mid[mid] = major

    def allocate(key_of, values):
        buckets = {}
        for leaf in hierarchy["leaves"]:
            buckets.setdefault(key_of(leaf), []).append(leaf)
        result = {}
        for key, members in buckets.items():
            total = values[key]
            ws = {leaf["id"]: weight_of(leaf) for leaf in members}
            wsum = sum(ws.values())
            floors, fracs = {}, {}
            for lid, w in ws.items():
                exact = total * w / wsum
                floors[lid] = int(exact)
                fracs[lid] = exact - floors[lid]
            left = total - sum(floors.values())
            for lid, _frac in sorted(fracs.items(), key=lambda kv: (-kv[1], kv[0]))[:left]:
                floors[lid] += 1
            result.update(floors)
        return result

    amt2 = allocate(lambda l: l["anchor_mid"], mid_values)
    amt1 = allocate(lambda l: major_of_mid[l["anchor_mid"]], anchors["single"]["values_yen"])

    out = {}
    for leaf in hierarchy["leaves"]:
        a = {g: v["value"] for g, v in leaf["attributes"].items()}
        amount = amt2[leaf["id"]]
        events = amount / leaf["ticket_yen"]
        purchase = events * time_model["purchase_minutes_per_event"][a["purchase_time"]]["value"]
        if a["use_time"] == "なし":
            use = 0.0
        elif a["use_time"] == "継続的":
            use = float(time_model["use_minutes_monthly"]["継続的"]["value"])
        else:
            use = events * time_model["use_minutes_per_event"][a["use_time"]]["value"]
        out[leaf["id"]] = {
            "amount_2plus_yen": amount,
            "amount_single_yen": amt1[leaf["id"]],
            "events_per_month": round(events, 4),
            "avg_ticket_yen": round(amount / events, 2) if events else 0.0,
            "purchase_minutes_per_month": round(purchase, 1),
            "use_minutes_per_month": round(use, 1),
            "share_pct": round(amount / anchors["two_or_more"]["total_yen"] * 100, 4),
        }
    return out, major_of_mid


def run(data_dir=DATA, output_dir=OUTPUT):
    with open(Path(data_dir) / "anchors.json", encoding="utf-8") as fh:
        anchors = json.load(fh)
    with open(Path(data_dir) / "hierarchy.json", encoding="utf-8") as fh:
        hierarchy = json.load(fh)
    with open(Path(data_dir) / "coefficients.json", encoding="utf-8") as fh:
        coefficients = json.load(fh)
    with open(Path(output_dir) / "model_v2.json", encoding="utf-8") as fh:
        saved = json.load(fh)

    recomputed, major_of_mid = _recompute(anchors, hierarchy, coefficients)
    checks = {"checked": 0, "matched": 0, "mismatches": []}

    def compare(label, saved_value, recomputed_value):
        checks["checked"] += 1
        if saved_value == recomputed_value:
            checks["matched"] += 1
        elif len(checks["mismatches"]) < 50:
            checks["mismatches"].append({"check": label, "saved": saved_value, "recomputed": recomputed_value})

    for leaf in hierarchy["leaves"]:
        lid = leaf["id"]
        for field in FIELDS:
            compare(f"leaf:{lid}:{field}", saved["leaves"][lid][field], recomputed[lid][field])

    # hierarchy sums, recomputed from the recomputed leaves
    def node_key(kind, leaf):
        return {"level1": leaf["level1"], "domain": leaf["domain"], "category": leaf["category"], "anchor_mid": leaf["anchor_mid"]}[kind]

    for kind in ("level1", "domain", "category", "anchor_mid"):
        sums = {}
        for leaf in hierarchy["leaves"]:
            node = sums.setdefault(node_key(kind, leaf), [0, 0])
            node[0] += recomputed[leaf["id"]]["amount_2plus_yen"]
            node[1] += recomputed[leaf["id"]]["amount_single_yen"]
        for key, (sum2, sum1) in sums.items():
            saved_node = saved["hierarchy_sums"][f"{kind}:{key}"]
            compare(f"sum:{kind}:{key}:amount_2plus_yen", saved_node["amount_2plus_yen"], sum2)
            compare(f"sum:{kind}:{key}:amount_single_yen", saved_node["amount_single_yen"], sum1)

    # anchor totals
    mid_values = {}
    for subs in anchors["two_or_more"]["mid_categories_yen"].values():
        mid_values.update(subs)
    for mid, published in mid_values.items():
        model_sum = sum(recomputed[l["id"]]["amount_2plus_yen"] for l in hierarchy["leaves"] if l["anchor_mid"] == mid)
        compare(f"anchor_mid_total:{mid}", model_sum, published)
    for major, published in anchors["two_or_more"]["values_yen"].items():
        model_sum = sum(recomputed[l["id"]]["amount_2plus_yen"] for l in hierarchy["leaves"] if major_of_mid[l["anchor_mid"]] == major)
        compare(f"anchor_major_total:{major}", model_sum - published, anchors["two_or_more"]["rounding_diff_yen"][major])
    compare("grand_total:2plus", sum(v["amount_2plus_yen"] for v in recomputed.values()),
            sum(mid_values.values()))
    # The single-household allocation sums exactly to the sum of the
    # single major anchors (169,549 yen). The published grand total is
    # 169,547 yen; the 2 yen difference is the published rounding,
    # recorded in data/anchors.json and in the result note below.
    compare("grand_total:single", sum(v["amount_single_yen"] for v in recomputed.values()),
            sum(anchors["single"]["values_yen"].values()))
    result = {
        "checked": checks["checked"],
        "matched": checks["matched"],
        "all_matched": checks["checked"] == checks["matched"],
        "display": f"{checks['matched']}/{checks['checked']}",
        "mismatches": checks["mismatches"],
        "single_total_note": "単身の配分合計は単身10大費目の合計169,549円と一致する。公表総額169,547円との差2円は公表側の四捨五入。",
    }
    with open(Path(output_dir) / "verification.json", "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=1, sort_keys=True)
    return result


if __name__ == "__main__":
    r = run()
    print(f"verification: {r['display']} all_matched={r['all_matched']}")
