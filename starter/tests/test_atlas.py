"""GPT ATLAS adopted mechanisms tests (v1.20). Synthetic data only."""
import unittest

from chief import atlas, core, dialectic, thoughts
from chief.identity import authenticate_owner
OWNER = authenticate_owner("test-token", env={"CHIEF_OWNER_TOKEN": "test-token"})
from chief.core import Register, parse_dt

NOW = parse_dt("2026-02-01")


class AtlasTest(unittest.TestCase):
    def setUp(self):
        self.reg = Register(":memory:")
        self.p1 = self.reg.add_premise(
            "spending", "no spending without owner",
            keywords="purchase,buy", now=NOW)
        self.p2 = self.reg.add_premise(
            "vision", "owner conveys vision only", keywords="", now=NOW)

    def tearDown(self):
        self.reg.close()

    # 1. premise fragility
    def test_fragility_product_and_queue_ranking(self):
        self.assertEqual(atlas.premise_fragility(0.5, 0.5, 0.5), 0.125)
        self.assertEqual(atlas.premise_fragility(1.0, 0.0, 1.0), 0.0)
        atlas.assess_premise(self.reg, self.p1, 0.9, 0.8, 1.0,
                             "ask owner to approve a 1-unit purchase",
                             now=NOW)
        atlas.assess_premise(self.reg, self.p2, 0.5, 0.5, 0.5,
                             "run one week without owner input", now=NOW)
        queue = atlas.premise_attack_queue(self.reg)
        self.assertEqual([e["premise_id"] for e in queue["queue"]],
                         [self.p1, self.p2])
        self.assertEqual(queue["queue"][0]["attack_rank"], 1)
        self.assertIn("1-unit", queue["queue"][0]
                      ["cheapest_falsification"])
        agg = atlas.premise_attack_aggregate(queue)
        self.assertNotIn("spending", str(agg))

    def test_falsification_experiment_required(self):
        with self.assertRaises(ValueError):
            atlas.assess_premise(self.reg, self.p1, 0.5, 0.5, 0.5, "",
                                 now=NOW)
        with self.assertRaises(ValueError):
            atlas.assess_premise(self.reg, self.p1, 1.5, 0.5, 0.5,
                                 "test", now=NOW)

    def test_unassessed_is_unmeasured_not_zero(self):
        queue = atlas.premise_attack_queue(self.reg)
        self.assertEqual(queue["assessed"], 0)
        self.assertEqual(queue["unassessed_count"], 2)
        self.assertIsNone(queue["unassessed"][0]["fragility"])
        self.assertFalse(queue["unassessed"][0]["measured"])

    def test_latest_assessment_wins(self):
        atlas.assess_premise(self.reg, self.p1, 0.1, 0.1, 0.1,
                             "cheap test", now=NOW)
        atlas.assess_premise(self.reg, self.p1, 1.0, 1.0, 1.0,
                             "cheaper test", now=NOW)
        queue = atlas.premise_attack_queue(self.reg)
        self.assertEqual(queue["queue"][0]["fragility"], 1.0)

    # 2. authority gate outside the model
    def test_confidence_cannot_expand_authority(self):
        env = atlas.DecisionEnvelope(
            name="proxy", max_exposure=100,
            allowed_actions=("send draft",),
            forbidden_actions=("sign contract",),
            hard_gates=("premise-gate",))
        over = atlas.authorize(env, "send draft", 10_000,
                               confidence=1.0,
                               hard_gate_results={"premise-gate": True})
        self.assertFalse(over["allowed"])
        self.assertFalse(over["confidence_considered"])
        forbidden = atlas.authorize(env, "sign contract", 1,
                                    confidence=1.0,
                                    hard_gate_results={
                                        "premise-gate": True})
        self.assertFalse(forbidden["allowed"])
        ok = atlas.authorize(env, "send draft", 50, confidence=0.1,
                             hard_gate_results={"premise-gate": True})
        self.assertTrue(ok["allowed"])

    def test_hard_gate_failure_or_unmeasured_disqualifies(self):
        env = atlas.DecisionEnvelope(
            name="proxy", max_exposure=100,
            hard_gates=("premise-gate", "legal"))
        failed = atlas.authorize(env, "anything", 1, confidence=1.0,
                                 hard_gate_results={
                                     "premise-gate": True,
                                     "legal": False})
        self.assertTrue(failed["disqualified"])
        self.assertFalse(failed["allowed"])
        unmeasured = atlas.authorize(env, "anything", 1, confidence=1.0,
                                     hard_gate_results={
                                         "premise-gate": True})
        self.assertTrue(unmeasured["disqualified"])
        self.assertIn("unmeasured", " ".join(unmeasured["reasons"]))

    def test_envelope_persist_and_check_recorded(self):
        atlas.register_envelope(self.reg, atlas.DecisionEnvelope(
            name="proxy", max_exposure=10,
            allowed_actions=("reply",), hard_gates=("premise-gate",)),
            now=NOW)
        verdict = atlas.check_authority(
            self.reg, "proxy", "reply", 5, confidence=0.99,
            hard_gate_results={"premise-gate": True}, now=NOW)
        self.assertTrue(verdict["allowed"])
        rows = self.reg.conn.execute(
            "SELECT COUNT(*) FROM authority_checks").fetchone()[0]
        self.assertEqual(rows, 1)

    # 3. EVI stopping
    def test_evi_decision(self):
        self.assertTrue(atlas.evi_decision(0.5, 10, 1)["continue"])
        self.assertFalse(atlas.evi_decision(0.01, 10, 1)["continue"])
        self.assertEqual(atlas.expected_information_value(0.5, 10), 5.0)

    def test_round_product_required(self):
        self.assertFalse(atlas.validate_round_product({})["valid"])
        self.assertTrue(atlas.validate_round_product(
            {"counterexample": "x"})["valid"])
        self.assertTrue(atlas.validate_round_product(
            {"stop_decision": "freeze"})["valid"])

    def test_dialectic_evi_stop(self):
        core.add_gap(self.reg, "gap", leverage=5, frequency=5, risk=3,
                     effort=4, now=NOW)
        result = dialectic.converse(self.reg, "expensive topic",
                                    rounds=6, round_cost=100.0,
                                    value_if_change=1.0, now=NOW)
        self.assertEqual(result["stop_reason"], "evi-below-cost")
        self.assertEqual(result["rounds_run"], 1)
        self.assertTrue(all(p["valid"]
                            for p in result["round_products"]))

    # 4. minority / blind / independence
    def test_blind_minority_and_independence(self):
        core.add_gap(self.reg, "gap", leverage=5, frequency=5, risk=3,
                     effort=4, now=NOW)
        result = dialectic.converse(self.reg, "topic", rounds=3,
                                    now=NOW)
        self.assertEqual(len(result["blind_opinions"]), 3)
        self.assertGreater(len(result["minority_opinions"]), 0)
        # Local evidence all cites register counts: one independent
        # source however many evidence turns ran.
        self.assertEqual(result["independent_evidence_sources"], 1)
        self.assertGreaterEqual(len(result["evidence_independence_tags"]),
                                1)
        agg = dialectic.converse_aggregate(result)
        self.assertEqual(agg["blind_opinions"], 3)
        self.assertEqual(agg["minority_opinions_preserved"],
                         len(result["minority_opinions"]))
        self.assertNotIn("topic", str(agg))

    def test_evidence_independence_tags_distinct_sources(self):
        def fake(role, phase, topic, context):
            return {"text": f"{role} {phase} {context['round']}",
                    "confidence": 0.6,
                    "evidence_independence": f"source-{role}"}
        core.add_gap(self.reg, "gap", leverage=5, frequency=5, risk=3,
                     effort=4, now=NOW)
        result = dialectic.converse(
            self.reg, "topic", rounds=3,
            participants={
                "data-quality": dialectic.CallableParticipant(
                    fake, family="fam-a"),
                "extractor": dialectic.CallableParticipant(
                    fake, family="fam-b"),
                "premise-judge": dialectic.CallableParticipant(
                    fake, family="fam-c")},
            executor_family="local-rules", now=NOW)
        self.assertGreaterEqual(result["independent_evidence_sources"], 2)

    # 5. thought quality dimensions separated
    def test_quality_dimensions_separate_no_aggregate(self):
        item_id, _ = self.reg.add_item("action", "do thing", now=NOW)
        tid, _ = thoughts.add_thought(
            self.reg, "decision", "proceed with plan", source="decision-proxy",
            confidence=0.8, item_id=item_id,
            domain_labels=["ops", "risk"], now=NOW)
        thoughts.add_thought(
            self.reg, "evidence", "register shows queue shrinking",
            source="supervisor", item_id=item_id, now=NOW)
        quality = atlas.thought_quality_dimensions(self.reg, tid)
        self.assertEqual(set(quality["dimensions"]),
                         set(atlas.QUALITY_DIMENSIONS))
        self.assertNotIn("score", quality)
        self.assertNotIn("aggregate", quality)
        self.assertGreater(quality["dimensions"]["evidence_support"], 0)
        # No outcome yet: prediction usefulness honestly unmeasured.
        self.assertIsNone(
            quality["dimensions"]["prediction_usefulness"])
        thoughts.record_thought_outcome(self.reg, tid, "correct",
                                        source="human", principal=OWNER, now=NOW)
        quality = atlas.thought_quality_dimensions(self.reg, tid)
        self.assertEqual(
            quality["dimensions"]["prediction_usefulness"], 1.0)

    def test_quality_aggregate_per_dimension(self):
        thoughts.add_thought(self.reg, "premise", "users first",
                             source="human", principal=OWNER, now=NOW)
        agg = atlas.quality_aggregate(self.reg)
        self.assertEqual(agg["thoughts"], 1)
        self.assertEqual(set(agg["dimensions"]),
                         set(atlas.QUALITY_DIMENSIONS))
        self.assertNotIn("score", str(agg))


if __name__ == "__main__":
    unittest.main()
