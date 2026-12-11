"""Gold evaluation of the v2 leaf classifier.

The gold set (data/gold.json) holds example purchase descriptions with
the leaf the taxonomy author expects. These labels are the author's own
expectations written alongside the rules; they are NOT third-party
human confirmations, and the evaluation measures how consistently the
rule classifier reproduces the taxonomy's own definitions, exactly the
caveat v1 carried. Metrics: item-level accuracy, leaf-level accuracy
(item and purchase form both right), and the disagreement list.
"""

import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

LABEL_CAVEAT = ("Gold labels are the taxonomy author's own expectations, not third-party "
                "human-confirmed labels. Accuracy measures rule/definition consistency.")


def run(gold_path, hierarchy, classify_fn, out_path=None):
    with open(gold_path, encoding="utf-8") as fh:
        gold = json.load(fh)["gold"]
    items_by_name = {i["name"]: i for i in hierarchy["items"]}
    results = {"gold_size": len(gold), "item_correct": 0, "leaf_correct": 0, "disagreements": [], "label_caveat": LABEL_CAVEAT}
    for entry in gold:
        predicted = classify_fn({"item": entry["item"], "store": entry.get("store", "")}, hierarchy)
        expected_item = items_by_name[entry["expected_item"]]["id"]
        expected_leaf = f"{expected_item}-{entry['expected_form']}"
        ok_item = predicted["item"] == expected_item
        ok_leaf = predicted["leaf"] == expected_leaf
        results["item_correct"] += int(ok_item)
        results["leaf_correct"] += int(ok_leaf)
        if not ok_leaf:
            results["disagreements"].append({
                "item": entry["item"], "store": entry.get("store", ""),
                "expected_item": entry["expected_item"], "expected_form": entry["expected_form"],
                "predicted_item": predicted["item"], "predicted_leaf": predicted["leaf"],
                "form_fallback": predicted["form_fallback"],
            })
    n = results["gold_size"] or 1
    results["item_accuracy"] = round(results["item_correct"] / n, 4)
    results["leaf_accuracy"] = round(results["leaf_correct"] / n, 4)
    if out_path:
        with open(out_path, "w", encoding="utf-8") as fh:
            json.dump(results, fh, ensure_ascii=False, indent=1, sort_keys=True)
    return results
