"""Build the xlsx workbook for the v2 spend model.

Uses openpyxl. Per the workspace rule for xlsx deliverables, the CLI
passes the produced file through LibreOffice headless conversion
before it is treated as final, so Excel for the web can open and save
it, and formula cells carry cached values (the sheets here are values
only, written from the computed model).

Sheets:
  Summary       counts, totals, verification result, Explorer comparison
  Anchors       every anchor point with its published value and source
  Hierarchy     hierarchy node sums (level1 / domain / category / anchor)
  Leaves        every leaf with its 7 numeric fields and key attributes
  Attributes    per attribute group and label: leaf counts and amounts
  Coefficients  every coefficient with its assumption flag and rationale
  Verification  recomputation check counts and any mismatches
"""

from openpyxl import Workbook

KEY_ATTRIBUTE_GROUPS = ["channel", "payment", "decision", "necessity", "frequency", "business_view", "tangibility"]


def build(model, hierarchy, anchors, coefficients, verification, evaluation, out_path):
    leaves = {leaf["id"]: leaf for leaf in hierarchy["leaves"]}
    counts = hierarchy["counts"]
    wb = Workbook()

    ws = wb.active
    ws.title = "Summary"
    ws.append(["user-spend-model-lab v2"])
    ws.append(["note", "推計モデル。実測入力は家計調査2024の公表値(アンカー)のみ。"])
    ws.append(["leaves", counts["leaves"]])
    ws.append(["items", counts["items"]])
    ws.append(["categories", counts["categories"]])
    ws.append(["domains", counts["domains"]])
    ws.append(["attribute_groups", counts["attribute_groups"]])
    ws.append(["attribute_labels", counts["attribute_labels"]])
    ws.append(["attribute_cells_filled", f"{counts['attribute_cells_filled']}/{counts['attribute_cells']}"])
    ws.append(["attribute_cells_provisional", counts["attribute_cells_provisional"]])
    ws.append(["total_2plus_yen", model["totals"]["amount_2plus_yen"]])
    ws.append(["published_total_2plus_yen", model["totals"]["published_total_2plus_yen"]])
    ws.append(["total_single_yen", model["totals"]["amount_single_yen"]])
    ws.append(["published_total_single_yen", model["totals"]["published_total_single_yen"]])
    ws.append(["verification", verification["display"] if verification else "not run"])
    ws.append(["gold_leaf_accuracy", evaluation["leaf_accuracy"] if evaluation else "not run"])
    ws.append(["gold_item_accuracy", evaluation["item_accuracy"] if evaluation else "not run"])

    ws = wb.create_sheet("Anchors")
    ws.append(["household", "level", "category", "amount_yen", "source"])
    src = anchors["source"]
    for major, value in anchors["two_or_more"]["values_yen"].items():
        ws.append(["二人以上世帯", "大費目", major, value, src])
    for major, subs in anchors["two_or_more"]["mid_categories_yen"].items():
        for mid, value in subs.items():
            ws.append(["二人以上世帯", "中分類", mid, value, src])
    for major, value in anchors["single"]["values_yen"].items():
        ws.append(["単身世帯", "大費目", major, value, src])

    ws = wb.create_sheet("Hierarchy")
    ws.append(["node", "kind", "name", "leaves", "amount_2plus_yen", "amount_single_yen"])
    for key, node in model["hierarchy_sums"].items():
        ws.append([key, node["kind"], node["name"], node["leaves"], node["amount_2plus_yen"], node["amount_single_yen"]])

    ws = wb.create_sheet("Leaves")
    ws.append(["leaf_id", "name", "item", "category", "domain", "level1", "anchor_mid"] + model["fields"] + KEY_ATTRIBUTE_GROUPS)
    for leaf in hierarchy["leaves"]:
        values = model["leaves"][leaf["id"]]
        row = [leaf["id"], leaf["name"], leaf["item_name"], leaf["category"], leaf["domain"], leaf["level1"], leaf["anchor_mid"]]
        row += [values[f] for f in model["fields"]]
        row += [leaf["attributes"][g]["value"] for g in KEY_ATTRIBUTE_GROUPS]
        ws.append(row)

    ws = wb.create_sheet("Attributes")
    ws.append(["group", "group_name", "label", "provisional", "leaves", "amount_2plus_yen"])
    group_names = {g["id"]: g["name"] for g in hierarchy["attribute_groups"]}
    provisional = {g["id"]: bool(g["provisional_reason"]) for g in hierarchy["attribute_groups"]}
    agg = {}
    for leaf in hierarchy["leaves"]:
        amount = model["leaves"][leaf["id"]]["amount_2plus_yen"]
        for gid, attr in leaf["attributes"].items():
            cell = agg.setdefault((gid, attr["value"]), [0, 0])
            cell[0] += 1
            cell[1] += amount
    for (gid, label), (n, amount) in sorted(agg.items()):
        ws.append([gid, group_names[gid], label, provisional[gid], n, amount])

    ws = wb.create_sheet("Coefficients")
    ws.append(["section", "label", "value", "assumption", "rationale"])
    for section in ("money_allocation", "time_model"):
        for key, table in coefficients[section].items():
            if isinstance(table, dict) and table and all(isinstance(v, dict) and "value" in v for v in table.values()):
                for label, entry in table.items():
                    ws.append([f"{section}.{key}", label, entry["value"], entry.get("assumption", ""), entry.get("rationale", "")])

    ws = wb.create_sheet("Verification")
    ws.append(["metric", "value"])
    if verification:
        ws.append(["checked", verification["checked"]])
        ws.append(["matched", verification["matched"]])
        ws.append(["display", verification["display"]])
        ws.append(["all_matched", verification["all_matched"]])
        ws.append(["single_total_note", verification.get("single_total_note", "")])
        ws.append([])
        ws.append(["mismatches", "check", "saved", "recomputed"])
        for m in verification["mismatches"]:
            ws.append(["", m["check"], m["saved"], m["recomputed"]])
    else:
        ws.append(["status", "not run"])

    wb.save(out_path)
    return out_path
