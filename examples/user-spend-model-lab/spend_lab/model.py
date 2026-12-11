"""The v2 coefficient model.

Inputs (the only measured values are the anchors):
  data/anchors.json       FIES 2024 published values: 10 major categories
                          and 50 mid categories for two-or-more-person
                          households, 10 major categories for single
                          households.
  data/hierarchy.json     items x purchase forms (leaves), each leaf with
                          39 attribute groups, a base weight and a ticket.
  data/coefficients.json  assumption coefficients, each with a rationale.

Computation, per leaf:
  weight = base_weight x channel_coef x decision_coef x necessity_coef
           x frequency_coef        (coefficients looked up by the leaf's
           attribute labels)
  amount_2plus  = the leaf's mid-category anchor, split by weight within
                  the anchor, integer yen, largest remainder, so leaf
                  amounts sum to the anchor exactly.
  amount_single = the leaf's major-category anchor (single households),
                  split by the same weights within the major category.
  events        = amount_2plus / ticket_yen
  avg_ticket    = amount_2plus / events  (= ticket_yen by construction)
  purchase_min  = events x purchase-minutes coefficient (by label)
  use_min       = events x use-minutes coefficient, or the flat monthly
                  value for "continuous" use, or 0 for "none"
  share_pct     = amount_2plus / 300,243 x 100

Everything except the anchors is an estimate produced by this formula;
the model module is the single implementation, and spend_lab/verify.py
recomputes everything through an independent code path and compares.
"""

import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA = PROJECT_ROOT / "data"
OUTPUT = PROJECT_ROOT / "output"

FIELDS = ["amount_2plus_yen", "amount_single_yen", "events_per_month", "avg_ticket_yen",
          "purchase_minutes_per_month", "use_minutes_per_month", "share_pct"]
TOTAL_2PLUS = 300243


def load_inputs(data_dir=DATA):
    with open(Path(data_dir) / "anchors.json", encoding="utf-8") as fh:
        anchors = json.load(fh)
    with open(Path(data_dir) / "hierarchy.json", encoding="utf-8") as fh:
        hierarchy = json.load(fh)
    with open(Path(data_dir) / "coefficients.json", encoding="utf-8") as fh:
        coefficients = json.load(fh)
    return anchors, hierarchy, coefficients


def _coef(table, label):
    return table[label]["value"]


def leaf_weight(leaf, coefficients):
    attrs = {gid: a["value"] for gid, a in leaf["attributes"].items()}
    money = coefficients["money_allocation"]
    return (
        leaf["base_weight"]
        * _coef(money["channel_coef"], attrs["channel"])
        * _coef(money["decision_coef"], attrs["decision"])
        * _coef(money["necessity_coef"], attrs["necessity"])
        * _coef(money["frequency_coef"], attrs["frequency"])
    )


def _allocate(leaves, weights, anchor_of, anchor_values):
    """Integer-yen allocation of each anchor across its leaves."""
    groups = {}
    for leaf, w in zip(leaves, weights):
        groups.setdefault(anchor_of(leaf), []).append((leaf["id"], w))
    amounts = {}
    for anchor, members in groups.items():
        total = anchor_values[anchor]
        total_weight = sum(w for _lid, w in members)
        raw = {lid: total * w / total_weight for lid, w in members}
        base = {lid: int(v) for lid, v in raw.items()}
        remainder = total - sum(base.values())
        order = sorted(members, key=lambda t: (-(raw[t[0]] - base[t[0]]), t[0]))
        for i in range(remainder):
            base[order[i % len(order)][0]] += 1
        amounts.update(base)
    return amounts


def _major_of_mid(anchors):
    mapping = {}
    for major, subs in anchors["two_or_more"]["mid_categories_yen"].items():
        for mid in subs:
            mapping[mid] = major
    return mapping


def compute(anchors, hierarchy, coefficients):
    leaves = hierarchy["leaves"]
    weights = [leaf_weight(leaf, coefficients) for leaf in leaves]
    mid_values = {}
    for subs in anchors["two_or_more"]["mid_categories_yen"].values():
        mid_values.update(subs)
    major_of_mid = _major_of_mid(anchors)
    single_values = anchors["single"]["values_yen"]

    amounts_2plus = _allocate(leaves, weights, lambda l: l["anchor_mid"], mid_values)
    amounts_single = _allocate(leaves, weights, lambda l: major_of_mid[l["anchor_mid"]], single_values)

    time_model = coefficients["time_model"]
    computed = {}
    for leaf in leaves:
        attrs = {gid: a["value"] for gid, a in leaf["attributes"].items()}
        amount = amounts_2plus[leaf["id"]]
        events = amount / leaf["ticket_yen"] if leaf["ticket_yen"] else 0.0
        avg_ticket = amount / events if events else 0.0
        purchase_min = events * _coef(time_model["purchase_minutes_per_event"], attrs["purchase_time"])
        use_label = attrs["use_time"]
        if use_label == "なし":
            use_min = 0.0
        elif use_label == "継続的":
            use_min = float(_coef(time_model["use_minutes_monthly"], "継続的"))
        else:
            use_min = events * _coef(time_model["use_minutes_per_event"], use_label)
        computed[leaf["id"]] = {
            "amount_2plus_yen": amount,
            "amount_single_yen": amounts_single[leaf["id"]],
            "events_per_month": round(events, 4),
            "avg_ticket_yen": round(avg_ticket, 2),
            "purchase_minutes_per_month": round(purchase_min, 1),
            "use_minutes_per_month": round(use_min, 1),
            "share_pct": round(amount / TOTAL_2PLUS * 100, 4),
        }
    return computed


def hierarchy_sums(hierarchy, computed):
    """Sum leaf amounts at every hierarchy node, both household types."""
    nodes = {}

    def add(key, kind, name, leaf):
        node = nodes.setdefault(key, {"kind": kind, "name": name, "amount_2plus_yen": 0, "amount_single_yen": 0, "leaves": 0})
        node["amount_2plus_yen"] += computed[leaf["id"]]["amount_2plus_yen"]
        node["amount_single_yen"] += computed[leaf["id"]]["amount_single_yen"]
        node["leaves"] += 1

    cat_names = {c["id"]: c["name"] for c in hierarchy["categories"]}
    dom_names = {d["id"]: d["name"] for d in hierarchy["domains"]}
    l1_names = {s["id"]: s["name"] for s in hierarchy["level1"]}
    for leaf in hierarchy["leaves"]:
        add(("level1", leaf["level1"]), "level1", l1_names[leaf["level1"]], leaf)
        add(("domain", leaf["domain"]), "domain", dom_names[leaf["domain"]], leaf)
        add(("category", leaf["category"]), "category", cat_names[leaf["category"]], leaf)
        add(("anchor_mid", leaf["anchor_mid"]), "anchor_mid", leaf["anchor_mid"], leaf)
    return nodes


def build_model(data_dir=DATA, output_dir=OUTPUT):
    anchors, hierarchy, coefficients = load_inputs(data_dir)
    computed = compute(anchors, hierarchy, coefficients)
    nodes = hierarchy_sums(hierarchy, computed)
    major_of_mid = _major_of_mid(anchors)
    major_sums = {}
    for (kind, key), node in nodes.items():
        if kind == "anchor_mid":
            major = major_of_mid[key]
            agg = major_sums.setdefault(major, {"amount_2plus_yen": 0, "published_yen": anchors["two_or_more"]["values_yen"][major]})
            agg["amount_2plus_yen"] += node["amount_2plus_yen"]
    model = {
        "version": "2.0",
        "note": "推計モデル。実測入力は data/anchors.json の公表値のみで、リーフの数値は係数による配分の推計である。",
        "fields": FIELDS,
        "leaves": computed,
        "hierarchy_sums": {f"{kind}:{key}": node for (kind, key), node in sorted(nodes.items())},
        "major_anchor_check": {
            major: {
                "model_sum_yen": agg["amount_2plus_yen"],
                "published_yen": agg["published_yen"],
                "diff_yen": agg["amount_2plus_yen"] - agg["published_yen"],
                "note": "差は公表側の中分類四捨五入によるもの(data/anchors.json の rounding_diff_yen)。",
            }
            for major, agg in sorted(major_sums.items())
        },
        "totals": {
            "amount_2plus_yen": sum(v["amount_2plus_yen"] for v in computed.values()),
            "amount_single_yen": sum(v["amount_single_yen"] for v in computed.values()),
            "published_total_2plus_yen": anchors["two_or_more"]["total_yen"],
            "published_total_single_yen": anchors["single"]["total_yen"],
        },
    }
    output_dir = Path(output_dir)
    output_dir.mkdir(exist_ok=True)
    with open(output_dir / "model_v2.json", "w", encoding="utf-8") as fh:
        json.dump(model, fh, ensure_ascii=False, indent=1, sort_keys=True)
    return model


def write_summary(model, hierarchy, anchors, path):
    counts = hierarchy["counts"]
    lines = [
        "# 月次モデル表 v2: 品目×購買形態ごとのお金と時間の配分",
        "",
        "家計調査2024の公表値(アンカー)を、属性ラベルと係数でリーフへ配分した推計。",
        "実測はアンカーのみ。金額は1世帯当たり1か月平均。",
        "",
        f"- リーフ: {counts['leaves']}件(品目 {counts['items']} × 購買形態)",
        f"- 合計(二人以上世帯): {model['totals']['amount_2plus_yen']:,}円 / 公表総額 {model['totals']['published_total_2plus_yen']:,}円",
        f"- 合計(単身世帯): {model['totals']['amount_single_yen']:,}円 / 公表総額 {model['totals']['published_total_single_yen']:,}円",
        "",
        "## 第1段(支出の性質)別の配分",
        "",
        "| 区分 | 金額/月(二人以上) | 金額/月(単身) | リーフ数 |",
        "|---|---:|---:|---:|",
    ]
    for key, node in model["hierarchy_sums"].items():
        if key.startswith("level1:"):
            lines.append(f"| {node['name']} | {node['amount_2plus_yen']:,} | {node['amount_single_yen']:,} | {node['leaves']} |")
    lines += ["", "## 領域別の配分", "", "| 領域 | 金額/月(二人以上) | リーフ数 |", "|---|---:|---:|"]
    dom_order = [d["id"] for d in hierarchy["domains"]]
    for dom_id in dom_order:
        node = model["hierarchy_sums"].get(f"domain:{dom_id}")
        if node:
            lines.append(f"| {node['name']} | {node['amount_2plus_yen']:,} | {node['leaves']} |")
    lines += ["", "## 大費目アンカーとの照合(二人以上)", "", "| 費目 | モデル合計 | 公表値 | 差 |", "|---|---:|---:|---:|"]
    for major, check in model["major_anchor_check"].items():
        lines.append(f"| {major} | {check['model_sum_yen']:,} | {check['published_yen']:,} | {check['diff_yen']:+,} |")
    lines.append("")
    lines.append("差は公表側の中分類の四捨五入によるもので、モデルは中分類を正として配分している。")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
    return lines


if __name__ == "__main__":
    m = build_model()
    print(f"leaves={len(m['leaves'])} total2={m['totals']['amount_2plus_yen']} total1={m['totals']['amount_single_yen']}")
