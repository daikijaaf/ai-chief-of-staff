"""Thought-level accumulation tests (v1.18). Synthetic data only."""
import json
import unittest

from chief import core, thoughts
from chief.identity import authenticate_owner
OWNER = authenticate_owner("test-token", env={"CHIEF_OWNER_TOKEN": "test-token"})
from chief.core import Register, parse_dt

NOW = parse_dt("2026-02-01")


class ThoughtTest(unittest.TestCase):
    def setUp(self):
        self.reg = Register(":memory:")

    def tearDown(self):
        self.reg.close()

    def test_add_and_idempotent(self):
        tid, created = thoughts.add_thought(
            self.reg, "premise", "Owner decides spending", source="human", principal=OWNER,
            confidence=0.95, now=NOW)
        self.assertTrue(created)
        tid2, created2 = thoughts.add_thought(
            self.reg, "premise", "Owner decides spending", source="human", principal=OWNER,
            confidence=0.95, now=NOW)
        self.assertEqual(tid, tid2)
        self.assertFalse(created2)
        self.assertEqual(thoughts.thought_stats(self.reg)["thoughts_total"], 1)

    def test_invalid_type_and_ranges_rejected(self):
        with self.assertRaises(ValueError):
            thoughts.add_thought(self.reg, "vibe", "x", now=NOW)
        with self.assertRaises(ValueError):
            thoughts.add_thought(self.reg, "premise", "x",
                                 confidence=1.5, now=NOW)
        with self.assertRaises(ValueError):
            thoughts.add_thought(self.reg, "premise", "  ", now=NOW)

    def test_labels_type_domain_risk(self):
        tid, _ = thoughts.add_thought(
            self.reg, "counterargument", "Missing due dates hide staleness",
            source="supervisor", source_trust=0.9, confidence=0.9,
            domain_labels=["data-quality"], risk_labels=["missing-fields"],
            now=NOW)
        state = thoughts.thought_label_state(self.reg, tid, now=NOW)
        self.assertEqual(state["counterargument"]["kind"], "type")
        self.assertEqual(state["data-quality"]["kind"], "domain")
        self.assertEqual(state["missing-fields"]["kind"], "risk")

    def test_label_priority_human_over_auto_one_vote(self):
        tid, _ = thoughts.add_thought(
            self.reg, "evidence", "Queue unchanged", source="auto",
            confidence=0.5, domain_labels=["reporting"], now=NOW)
        # Auto repeats itself; one source one vote keeps its score flat.
        for _ in range(5):
            thoughts.add_thought_label(self.reg, tid, "reporting", "domain",
                                       weight=1.0, source="auto", now=NOW)
        thoughts.add_thought_label(self.reg, tid, "reporting", "domain",
                                   weight=0.4, source="human", principal=OWNER, now=NOW)
        state = thoughts.thought_label_state(self.reg, tid, now=NOW)
        # Human assertion outranks auto and weighs 10x: 0.4 * 10.
        self.assertAlmostEqual(state["reporting"]["score"], 4.0, places=6)

    def test_weight_updates_from_outcomes_bounded(self):
        tid, _ = thoughts.add_thought(
            self.reg, "decision", "Proxy the reversible step",
            source="decision-proxy", source_trust=0.7, confidence=0.7, now=NOW)
        base = thoughts.thought_weight(self.reg, tid)
        self.assertAlmostEqual(base["weight"], 0.49, places=4)
        thoughts.record_thought_outcome(self.reg, tid, "correct",
                                        source="supervisor",
                                        source_trust=0.9, now=NOW)
        w = thoughts.thought_weight(self.reg, tid)
        self.assertAlmostEqual(w["weight"], 0.49 + 0.09, places=4)
        # Same source, new verdict: latest vote replaces, not stacks.
        thoughts.record_thought_outcome(self.reg, tid, "overturned",
                                        detail="owner reversed it",
                                        source="supervisor",
                                        source_trust=0.9, now=NOW)
        w = thoughts.thought_weight(self.reg, tid)
        self.assertAlmostEqual(w["weight"], 0.49 - 0.225, places=4)
        self.assertEqual(w["outcome_votes"], 1)

    def test_outcome_idempotent_and_validated(self):
        tid, _ = thoughts.add_thought(self.reg, "option", "Option A",
                                      now=NOW)
        _, c1 = thoughts.record_thought_outcome(
            self.reg, tid, "corrected", detail="d", source="supervisor",
            now=NOW)
        _, c2 = thoughts.record_thought_outcome(
            self.reg, tid, "corrected", detail="d", source="supervisor",
            now=NOW)
        self.assertTrue(c1)
        self.assertFalse(c2)
        with self.assertRaises(ValueError):
            thoughts.record_thought_outcome(self.reg, tid, "meh", now=NOW)
        with self.assertRaises(ValueError):
            thoughts.record_thought_outcome(self.reg, 9999, "correct",
                                            now=NOW)

    def test_backfill_decomposes_and_is_idempotent(self):
        core.add_correction(self.reg, "Missing due reported as healthy",
                            applied=True, now=NOW)
        item_id = core.add_decision(
            self.reg, "Proxy decision", why="reversible and low risk",
            options="ask owner / proxy it / do nothing",
            premises="due dates unmeasured on most items",
            now=NOW, reversible=True)
        self.reg.add_premise("spending", "no spending without owner",
                             keywords="spend", now=NOW)
        log = ("## 2026-02-01 review\n"
               "- Praise: unmeasured stated plainly\n"
               "- Correction: claim without evidence timestamp\n"
               "- Competition: second proposal won on evidence\n"
               "- Confidence unchanged\n")
        ledger = ("## Confirmed premises\n"
                  "- user first, then revenue, then transaction\n"
                  "## Unknown / unmeasured\n"
                  "- unread backlog unscanned\n")
        result = thoughts.backfill_thoughts(
            self.reg, supervisor_log_text=log, premise_ledger_text=ledger,
            now=NOW)
        stats = thoughts.thought_stats(self.reg)
        self.assertEqual(result["before"], 0)
        self.assertEqual(result["after"], stats["thoughts_total"])
        self.assertGreaterEqual(stats["by_type"]["counterargument"], 2)
        self.assertGreaterEqual(stats["by_type"]["decision"], 1)
        self.assertGreaterEqual(stats["by_type"]["option"], 2)
        self.assertGreaterEqual(stats["by_type"]["premise"], 3)
        self.assertGreaterEqual(stats["by_type"]["uncertainty"], 2)
        self.assertGreaterEqual(stats["by_type"]["evidence"], 1)
        self.assertEqual(stats["linked"]["correction"], 1)
        self.assertGreaterEqual(stats["linked"]["decision"], 3)
        self.assertEqual(stats["outcomes"]["corrected"], 1)
        again = thoughts.backfill_thoughts(
            self.reg, supervisor_log_text=log, premise_ledger_text=ledger,
            now=NOW)
        self.assertEqual(again["added"], 0)

    def test_stats_aggregates_have_no_text(self):
        thoughts.add_thought(self.reg, "premise", "secret reasoning text",
                             source="human", principal=OWNER, confidence=0.9, now=NOW)
        blob = json.dumps(thoughts.thought_stats(self.reg))
        self.assertNotIn("secret reasoning", blob)
        stats = thoughts.thought_stats(self.reg)
        self.assertEqual(stats["by_type"]["premise"], 1)
        self.assertAlmostEqual(stats["weight"]["mean"], 0.9, places=4)

    def test_list_filters(self):
        thoughts.add_thought(self.reg, "premise", "p1", now=NOW)
        thoughts.add_thought(self.reg, "option", "o1", now=NOW)
        self.assertEqual(len(thoughts.list_thoughts(
            self.reg, thought_type="premise")), 1)
        self.assertEqual(len(thoughts.list_thoughts(self.reg)), 2)


if __name__ == "__main__":
    unittest.main()
