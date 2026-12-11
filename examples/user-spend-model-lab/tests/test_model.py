import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bootstrap  # noqa: F401,E402  (builds generated artifacts if absent)

from spend_lab import model  # noqa: E402

ANCHORS, HIERARCHY, COEFFICIENTS = model.load_inputs()
COMPUTED = model.compute(ANCHORS, HIERARCHY, COEFFICIENTS)


class TestModel(unittest.TestCase):
    def test_mid_anchor_sums_are_exact(self):
        mid_values = {}
        for subs in ANCHORS["two_or_more"]["mid_categories_yen"].values():
            mid_values.update(subs)
        sums = {}
        for leaf in HIERARCHY["leaves"]:
            sums[leaf["anchor_mid"]] = sums.get(leaf["anchor_mid"], 0) + COMPUTED[leaf["id"]]["amount_2plus_yen"]
        self.assertEqual(sums, mid_values)

    def test_single_major_sums_are_exact(self):
        major_of_mid = {}
        for major, subs in ANCHORS["two_or_more"]["mid_categories_yen"].items():
            for mid in subs:
                major_of_mid[mid] = major
        sums = {}
        for leaf in HIERARCHY["leaves"]:
            major = major_of_mid[leaf["anchor_mid"]]
            sums[major] = sums.get(major, 0) + COMPUTED[leaf["id"]]["amount_single_yen"]
        self.assertEqual(sums, ANCHORS["single"]["values_yen"])

    def test_grand_totals(self):
        self.assertEqual(sum(v["amount_2plus_yen"] for v in COMPUTED.values()), 300244)
        self.assertEqual(sum(v["amount_single_yen"] for v in COMPUTED.values()), 169549)

    def test_fields_present_and_sane(self):
        for leaf in HIERARCHY["leaves"]:
            values = COMPUTED[leaf["id"]]
            for field in model.FIELDS:
                self.assertIn(field, values)
            self.assertGreaterEqual(values["amount_2plus_yen"], 0)
            self.assertGreaterEqual(values["purchase_minutes_per_month"], 0)
            self.assertGreaterEqual(values["use_minutes_per_month"], 0)
            self.assertAlmostEqual(values["avg_ticket_yen"], leaf["ticket_yen"], places=2)

    def test_share_sums_to_100(self):
        total_share = sum(v["share_pct"] for v in COMPUTED.values())
        self.assertAlmostEqual(total_share, 100.0, delta=0.1)

    def test_deterministic(self):
        again = model.compute(ANCHORS, HIERARCHY, COEFFICIENTS)
        self.assertEqual(again, COMPUTED)

    def test_coefficients_all_assumptions_with_reasons(self):
        def walk(node):
            if isinstance(node, dict):
                if "value" in node and "rationale" in node:
                    self.assertTrue(node["assumption"])
                    self.assertTrue(node["rationale"])
                for v in node.values():
                    walk(v)
        walk(COEFFICIENTS["money_allocation"])
        walk(COEFFICIENTS["time_model"])


if __name__ == "__main__":
    unittest.main()
