import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bootstrap  # noqa: F401,E402  (builds generated artifacts if absent)

ROOT = Path(__file__).resolve().parent.parent
HIERARCHY = json.loads((ROOT / "data" / "hierarchy.json").read_text(encoding="utf-8"))
ANCHORS = json.loads((ROOT / "data" / "anchors.json").read_text(encoding="utf-8"))


class TestHierarchy(unittest.TestCase):
    def test_scale(self):
        counts = HIERARCHY["counts"]
        self.assertGreaterEqual(counts["leaves"], 1360)
        self.assertEqual(counts["attribute_groups"], 39)
        self.assertGreaterEqual(counts["items"], 300)
        self.assertEqual(counts["level1"], 2)

    def test_unique_ids(self):
        ids = [leaf["id"] for leaf in HIERARCHY["leaves"]]
        self.assertEqual(len(ids), len(set(ids)))

    def test_attribute_coverage_is_complete(self):
        groups = {g["id"]: set(g["labels"]) for g in HIERARCHY["attribute_groups"]}
        for leaf in HIERARCHY["leaves"]:
            self.assertEqual(set(leaf["attributes"].keys()), set(groups.keys()), leaf["id"])
            for gid, attr in leaf["attributes"].items():
                self.assertIn(attr["value"], groups[gid], f"{leaf['id']}:{gid}")
                if attr["provisional"]:
                    self.assertTrue(attr.get("reason"), f"{leaf['id']}:{gid} provisional without reason")
        counts = HIERARCHY["counts"]
        self.assertEqual(counts["attribute_cells_filled"], counts["attribute_cells"])

    def test_all_mid_anchors_used(self):
        mids = set()
        for subs in ANCHORS["two_or_more"]["mid_categories_yen"].values():
            mids.update(subs)
        used = {leaf["anchor_mid"] for leaf in HIERARCHY["leaves"]}
        self.assertEqual(used, mids)

    def test_every_item_has_a_leaf(self):
        item_ids = {i["id"] for i in HIERARCHY["items"]}
        leaf_items = {leaf["item"] for leaf in HIERARCHY["leaves"]}
        self.assertEqual(item_ids, leaf_items)


class TestAnchors(unittest.TestCase):
    def test_major_sums(self):
        two = ANCHORS["two_or_more"]
        self.assertEqual(sum(two["values_yen"].values()), two["total_yen"])

    def test_mid_rounding_diffs_recorded(self):
        two = ANCHORS["two_or_more"]
        for major, subs in two["mid_categories_yen"].items():
            self.assertEqual(sum(subs.values()) - two["values_yen"][major], two["rounding_diff_yen"][major])

    def test_single_sums(self):
        single = ANCHORS["single"]
        self.assertEqual(sum(single["values_yen"].values()) - single["total_yen"], 2)


if __name__ == "__main__":
    unittest.main()
