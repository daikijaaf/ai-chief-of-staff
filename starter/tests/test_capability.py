"""Capability sprint tests: hybrid extraction, missing-field
proposals, premise flag scan, similar-overdue prediction feature.
No network: the LLM side is a fake extractor."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from chief import capability, core  # noqa: E402
from chief.adapters.llm import HybridExtractor, default_extractor  # noqa: E402
from chief.core import Extracted, FakeExtractor, Register, parse_dt  # noqa: E402

T0 = parse_dt("2026-12-12")


class HybridExtractorTest(unittest.TestCase):
    def test_clean_rule_hit_skips_llm(self):
        llm = FakeExtractor([Extracted("risk", "should not appear")])
        hybrid = HybridExtractor(llm=llm)
        items = hybrid.extract(
            "Action: Alice by 2026-12-20: send the report")
        self.assertEqual(hybrid.llm_calls, 0)
        self.assertEqual(hybrid.rule_only, 1)
        self.assertEqual([i.kind for i in items], ["action"])

    def test_missed_line_goes_to_llm(self):
        llm = FakeExtractor([Extracted("risk", "supplier may slip")])
        hybrid = HybridExtractor(llm=llm)
        items = hybrid.extract("The supplier situation feels shaky lately.")
        self.assertEqual(hybrid.llm_calls, 1)
        self.assertEqual([i.kind for i in items], ["risk"])

    def test_merge_dedups_and_keeps_rule_items(self):
        llm = FakeExtractor([
            Extracted("action", "review the budget"),
            Extracted("question", "who approves this?")])
        hybrid = HybridExtractor(llm=llm)
        items = hybrid.extract("Action: review the budget")
        kinds = [i.kind for i in items]
        self.assertEqual(kinds.count("action"), 1)
        self.assertIn("question", kinds)


class DefaultExtractorTest(unittest.TestCase):
    def test_hybrid_when_llm_configured(self):
        ex = default_extractor({"CHIEF_LLM_BASE_URL": "http://x",
                                "CHIEF_LLM_MODEL": "m"})
        self.assertIsInstance(ex, HybridExtractor)

    def test_rule_only_fallback_when_unconfigured(self):
        from chief.core import RuleExtractor
        self.assertIsInstance(default_extractor({}), RuleExtractor)
        self.assertIsInstance(
            default_extractor({"CHIEF_LLM_MODEL": "m"}), RuleExtractor)


class CapabilityTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.reg = Register(str(Path(self.tmp.name) / "t.db"))

    def tearDown(self):
        self.reg.close()
        self.tmp.cleanup()

    def test_propose_due_and_owner_with_confidence(self):
        item_id, _ = self.reg.add_item(
            "action", "send the deck", needs_confirmation=True, now=T0)
        proposals = capability.propose_missing_fields(
            self.reg, item_id,
            context_text="@alice can you send the deck by tomorrow?",
            now=T0)
        self.assertEqual(proposals["due"]["value"], "2026-12-13")
        self.assertGreaterEqual(proposals["due"]["confidence"], 0.8)
        self.assertEqual(proposals["owner"]["value"], "alice")
        # Proposal alone writes nothing.
        self.assertIsNone(self.reg.get(item_id)["due"])

    def test_apply_fills_empty_only_and_records_provenance(self):
        item_id, _ = self.reg.add_item(
            "action", "send the deck", owner="bob",
            needs_confirmation=True, now=T0)
        proposals = capability.propose_missing_fields(
            self.reg, item_id,
            context_text="@alice send it by tomorrow", now=T0)
        applied = capability.apply_proposals(
            self.reg, item_id, proposals, now=T0)
        item = self.reg.get(item_id)
        self.assertTrue(applied["due"])
        self.assertEqual(item["due"], "2026-12-13")
        self.assertEqual(item["owner"], "bob")  # never overwritten
        self.assertIn("field_proposals", item["meta"])

    def test_weak_proposal_not_applied_by_default(self):
        item_id, _ = self.reg.add_item(
            "action", "follow up", needs_confirmation=True, now=T0)
        proposals = capability.propose_missing_fields(
            self.reg, item_id, context_text="follow up next week",
            author="carol", now=T0)
        applied = capability.apply_proposals(
            self.reg, item_id, proposals, now=T0)
        self.assertFalse(applied.get("due", False))
        self.assertIsNone(self.reg.get(item_id)["due"])

    def test_premise_scan_flags_unchecked_kinds(self):
        self.reg.add_premise("Guest A", "vegetarian, no fish",
                             keywords="fish", now=T0)
        item_id, _ = self.reg.add_item(
            "question", "grilled fish for the dinner?", now=T0)
        flagged = capability.premise_flag_scan(self.reg, now=T0)
        self.assertEqual([f["item_id"] for f in flagged], [item_id])
        self.assertIn("premise-conflict",
                      self.reg.label_vector(item_id, now=T0))
        # Idempotent within 24h.
        self.assertEqual(capability.premise_flag_scan(self.reg, now=T0),
                         [])

    def test_ingestion_flags_premise_conflict(self):
        self.reg.add_premise("Guest A", "no fish", keywords="fish",
                             now=T0)
        stats = core.import_records(
            self.reg,
            [core.Record("chat", "2026-12-12", "alice",
                         "Question: grilled fish for dinner?")],
            now=T0)
        self.assertEqual(stats.get("premise_flagged"), 1)

    def test_similar_overdue_feature(self):
        late_id, _ = self.reg.add_item(
            "action", "late vendor report", owner="alice",
            due="2026-12-01", now=T0)
        self.reg.add_label(late_id, "vendor-risk", weight=0.9, now=T0)
        new_id, _ = self.reg.add_item(
            "action", "new vendor report", owner="alice",
            due="2026-12-20", now=T0)
        self.reg.add_label(new_id, "vendor-risk", weight=0.9, now=T0)
        pred = core.predict_item(self.reg, new_id, now=T0)
        self.assertGreater(pred["basis"].get("similar_overdue", 0), 0)

    def test_no_similar_overdue_without_labels(self):
        item_id, _ = self.reg.add_item(
            "action", "plain task", owner="alice", due="2026-12-20",
            now=T0)
        pred = core.predict_item(self.reg, item_id, now=T0)
        self.assertNotIn("similar_overdue", pred["basis"])


if __name__ == "__main__":
    unittest.main()
