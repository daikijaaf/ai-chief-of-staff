"""Claude API competition wins (v1.20): computed reversibility,
separate calibration tracker, red-team/unanimity/external-evidence
anti-echo, thought hash chain, human label 10x. Synthetic only."""
import json
import unittest

from chief import calibration, core, dialectic, thoughts
from chief.identity import authenticate_owner
OWNER = authenticate_owner("test-token", env={"CHIEF_OWNER_TOKEN": "test-token"})
from chief.core import Register, parse_dt

NOW = parse_dt("2026-02-01")


class ReversibilityTest(unittest.TestCase):
    def test_tiers_from_features(self):
        cheap = core.reversibility_score(
            amount_usd=5, detection_hours=0.5, rollback_cost=0,
            people_affected=0, past_overturns=0)
        self.assertEqual(cheap["tier"], "auto")
        self.assertLess(cheap["score"], 0.2)
        pricey = core.reversibility_score(
            amount_usd=5000, detection_hours=720,
            rollback_cost="impossible", people_affected=50,
            past_overturns=0.8, revert_method="none exists")
        self.assertEqual(pricey["tier"], "human")
        self.assertGreaterEqual(pricey["score"], 0.6)
        mid = core.reversibility_score(
            amount_usd=100, detection_hours=24, rollback_cost=0.5,
            people_affected=3, past_overturns=0.2,
            revert_method="refund and notify")
        self.assertEqual(mid["tier"], "delayed")

    def test_missing_fields_conservative_and_named(self):
        result = core.reversibility_score(amount_usd=5)
        self.assertIn("rollback_cost", result["missing"])
        # Unknown must not read as safe: not auto.
        self.assertNotEqual(result["tier"], "auto")

    def test_premise_trigger_forces_human(self):
        result = core.reversibility_score(
            amount_usd=0, detection_hours=0, rollback_cost=0,
            people_affected=0, past_overturns=0, premise_trigger=True)
        self.assertEqual(result["tier"], "human")

    def test_computed_overrides_declared(self):
        reg = Register(":memory:")
        item_id = core.add_decision(
            reg, "Sign the big contract", now=NOW, reversible=True,
            reversibility_fields={
                "amount_usd": 5000, "detection_hours": 720,
                "rollback_cost": "impossible", "people_affected": 20,
                "past_overturns": 0.5, "revert_method": "legal review"})
        item = reg.get(item_id)
        meta = json.loads(item["meta"])
        self.assertEqual(meta["reversibility"]["tier"], "human")
        self.assertTrue(
            meta["reversibility"]["declared_reversible_overridden"])
        self.assertFalse(meta["reversible"])
        self.assertTrue(item["needs_confirmation"])
        reg.close()


class CalibrationTest(unittest.TestCase):
    def setUp(self):
        self.reg = Register(":memory:")

    def tearDown(self):
        self.reg.close()

    def _item_with_prediction(self, title, due, score, status=None,
                              closed_at=None):
        item_id, _ = self.reg.add_item(
            "action", title, owner="owner", due=due,
            source_ts=parse_dt("2026-01-01"), now=parse_dt("2026-01-01"))
        core.log_predictions(
            self.reg, [{"item_id": item_id, "risk_score": score,
                        "basis": {}, "model": "test"}],
            now=parse_dt("2026-01-02"))
        if status:
            self.reg.conn.execute(
                "UPDATE items SET status=?, closed_at=? WHERE id=?",
                (status, closed_at, item_id))
            self.reg.conn.commit()
        return item_id

    def test_brier_and_buckets_and_unproven_gate(self):
        # Overdue open item: outcome 1, predicted 0.9.
        self._item_with_prediction("late", "2026-01-10", 0.9)
        # Closed on time: outcome 0, predicted 0.1.
        self._item_with_prediction("ontime", "2026-01-20", 0.1,
                                   status="done",
                                   closed_at="2026-01-15")
        report = calibration.calibration_report(self.reg, now=NOW)
        self.assertEqual(report["resolved"], 2)
        self.assertAlmostEqual(report["brier"], 0.01, places=4)
        self.assertEqual(report["status"], "unproven")
        self.assertEqual(report["predictor_trust_cap"], 0.5)
        nonempty = [b for b in report["buckets"] if b["n"]]
        self.assertEqual(len(nonempty), 2)
        self.assertAlmostEqual(report["calibration_error_ece"], 0.1,
                               places=4)

    def test_hindsight_excluded(self):
        item_id, _ = self.reg.add_item(
            "action", "already late", owner="o", due="2026-01-05",
            source_ts=parse_dt("2026-01-01"), now=parse_dt("2026-01-01"))
        core.log_predictions(
            self.reg, [{"item_id": item_id, "risk_score": 0.99,
                        "basis": {}, "model": "test"}],
            now=parse_dt("2026-01-20"))  # after due: hindsight
        report = calibration.calibration_report(self.reg, now=NOW)
        self.assertEqual(report["resolved"], 0)
        self.assertEqual(report["excluded_hindsight_or_unknown"], 1)
        self.assertIsNone(report["brier"])


class HashChainTest(unittest.TestCase):
    def test_chain_verifies_and_tamper_detected(self):
        reg = Register(":memory:")
        for i in range(3):
            thoughts.add_thought(reg, "evidence", f"fact {i}",
                                 source="auto", now=NOW)
        self.assertTrue(thoughts.verify_thought_chain(reg)["ok"])
        reg.conn.execute(
            "UPDATE thoughts SET text='rewritten history' WHERE id=2")
        reg.conn.commit()
        result = thoughts.verify_thought_chain(reg)
        self.assertFalse(result["ok"])
        self.assertEqual(result["broken_at"], 2)
        reg.close()

    def test_deletion_detected(self):
        reg = Register(":memory:")
        for i in range(3):
            thoughts.add_thought(reg, "evidence", f"fact {i}",
                                 source="auto", now=NOW)
        reg.conn.execute("DELETE FROM thoughts WHERE id=2")
        reg.conn.commit()
        self.assertFalse(thoughts.verify_thought_chain(reg)["ok"])
        reg.close()


class HumanLabelWeightTest(unittest.TestCase):
    def test_human_label_10x_across_labels(self):
        reg = Register(":memory:")
        item, _ = reg.add_item("action", "x", now=NOW)
        reg.add_label(item, "auto-label", weight=1.0, source="auto",
                      now=NOW)
        reg.add_label(item, "human-label", weight=1.0, source="human", principal=OWNER,
                      now=NOW)
        state = reg.label_state(item, now=NOW)
        self.assertAlmostEqual(state["human-label"]["score"], 10.0)
        self.assertAlmostEqual(state["human-label"]["share"], 10 / 11)
        reg.close()

    def test_human_thought_label_10x(self):
        reg = Register(":memory:")
        tid, _ = thoughts.add_thought(reg, "evidence", "queue flat",
                                      source="auto", confidence=0.5,
                                      domain_labels=["reporting"],
                                      now=NOW)
        thoughts.add_thought_label(reg, tid, "reporting", "domain",
                                   weight=0.4, source="human", principal=OWNER, now=NOW)
        state = thoughts.thought_label_state(reg, tid, now=NOW)
        self.assertAlmostEqual(state["reporting"]["score"], 4.0)
        reg.close()


class DialecticAntiEchoTest(unittest.TestCase):
    def setUp(self):
        self.reg = Register(":memory:")
        core.add_gap(self.reg, "Gap one", leverage=5, frequency=5,
                     risk=3, effort=4, now=NOW)
        self.reg.add_premise("spending", "no spending",
                             keywords="purchase", now=NOW)

    def tearDown(self):
        self.reg.close()

    def test_external_evidence_stop(self):
        result = dialectic.converse(self.reg, "topic", rounds=6,
                                    now=NOW)
        # Local evidence is internal register counts only, so the
        # conversation must pause after >10 turns without external
        # evidence instead of echoing internally forever.
        self.assertEqual(result["stop_reason"],
                         "no-external-evidence-10-turns")
        self.assertEqual(result["external_evidence_turns"], 0)
        self.assertGreaterEqual(result["red_team_turns"], 1)

    def test_unanimity_penalty_and_red_team_forced(self):
        class Agreeable(dialectic.Participant):
            family = "agreeable"

            def speak(self, role, phase, topic, context):
                return {"text": f"agree {phase} {role} "
                                f"{context['round']}",
                        "confidence": 0.9, "stance": "agree",
                        "external_evidence": True}
        participants = {role: Agreeable()
                        for role in dialectic.ROLE_NAMES}
        result = dialectic.converse(
            self.reg, "unanimous topic", rounds=2,
            participants=participants, executor_family="agreeable",
            judge_family="other-family", now=NOW)
        self.assertGreaterEqual(result["unanimity_penalties"], 1)
        self.assertLess(result["confidence_factor"], 1.0)
        # Supervisor counter turns still occur by rotation; red-team
        # cadence is tracked either way.
        self.assertGreaterEqual(result["red_team_turns"], 1)
        agg = dialectic.converse_aggregate(result)
        self.assertEqual(agg["unanimity_penalties"],
                         result["unanimity_penalties"])


if __name__ == "__main__":
    unittest.main()
