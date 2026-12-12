"""Gemini competition imports (v1.20): belief graph, entropy gate,
proxy tiers, synthetic isolation. Synthetic data only."""
import unittest
from datetime import timedelta

from chief import belief, core, dialectic, proxy, thoughts
from chief.core import Register, parse_dt

NOW = parse_dt("2026-02-01")


class BeliefGraphTest(unittest.TestCase):
    def setUp(self):
        self.reg = Register(":memory:")
        self.a, _ = thoughts.add_thought(
            self.reg, "evidence", "evidence A", confidence=0.8, now=NOW)
        self.b, _ = thoughts.add_thought(
            self.reg, "premise", "premise B", confidence=0.6, now=NOW)
        self.c, _ = thoughts.add_thought(
            self.reg, "counterargument", "counter C", confidence=0.7,
            now=NOW)

    def tearDown(self):
        self.reg.close()

    def test_edges_typed_idempotent_and_validated(self):
        eid, created = belief.add_edge(self.reg, self.a, self.b,
                                       "supports", weight=0.5, now=NOW)
        self.assertTrue(created)
        again, created2 = belief.add_edge(self.reg, self.a, self.b,
                                          "supports", weight=0.5, now=NOW)
        self.assertEqual((again, created2), (eid, False))
        with self.assertRaises(ValueError):
            belief.add_edge(self.reg, self.a, self.a, "supports", now=NOW)
        with self.assertRaises(ValueError):
            belief.add_edge(self.reg, self.a, self.b, "likes", now=NOW)
        with self.assertRaises(ValueError):
            belief.add_edge(self.reg, self.a, 9999, "supports", now=NOW)

    def test_decay_without_oos_improvement_and_refresh_with_it(self):
        eid, _ = belief.add_edge(self.reg, self.a, self.b, "supports",
                                 weight=0.8, now=NOW)
        later = NOW + timedelta(days=30)
        decayed = belief.edge_effective_weight(self.reg, eid, now=later)
        self.assertAlmostEqual(decayed["effective_weight"], 0.4, places=3)
        self.assertFalse(decayed["oos_improved"])
        # Non-improving evaluation does not refresh the clock.
        belief.record_edge_evaluation(self.reg, eid, -0.01,
                                      detail="no gain", now=later)
        still = belief.edge_effective_weight(self.reg, eid, now=later)
        self.assertAlmostEqual(still["effective_weight"], 0.4, places=3)
        # Positive OOS improvement resets decay from evaluation time.
        belief.record_edge_evaluation(self.reg, eid, 0.03,
                                      detail="brier gain", now=later)
        refreshed = belief.edge_effective_weight(self.reg, eid, now=later)
        self.assertAlmostEqual(refreshed["effective_weight"], 0.8,
                               places=3)
        self.assertTrue(refreshed["oos_improved"])

    def test_belief_strength_support_and_contradiction(self):
        belief.add_edge(self.reg, self.a, self.b, "supports",
                        weight=0.5, now=NOW)
        belief.add_edge(self.reg, self.c, self.b, "contradicts",
                        weight=0.5, now=NOW)
        s = belief.belief_strength(self.reg, self.b, now=NOW)
        self.assertGreater(s["support"], 0)
        self.assertGreater(s["contradiction"], 0)
        self.assertTrue(0.0 <= s["strength"] <= 1.0)
        stats = belief.belief_stats(self.reg, now=NOW)
        self.assertEqual(stats["edges_total"], 2)
        self.assertEqual(stats["by_relation"]["supports"], 1)
        self.assertNotIn("premise B", str(stats))


class EntropyGateTest(unittest.TestCase):
    def test_round_diversity_repeats_trip(self):
        texts = ["same words here"] * 6
        seen = {dialectic._hash("same words here")}
        div = dialectic.round_diversity(texts, seen)
        self.assertEqual(div["novelty_rate"], 0.0)
        self.assertLess(div["diversity"], dialectic.DIVERSITY_FLOOR)
        self.assertTrue(div["gate_tripped"])

    def test_round_diversity_varied_passes(self):
        texts = ["alpha beta gamma", "delta epsilon zeta",
                 "eta theta iota", "kappa lambda mu"]
        div = dialectic.round_diversity(texts, set())
        self.assertEqual(div["novelty_rate"], 1.0)
        self.assertFalse(div["gate_tripped"])

    def test_circuit_breaker_forces_dissent_and_model_switch(self):
        reg = Register(":memory:")
        core.add_gap(reg, "gap", leverage=5, frequency=5, risk=3,
                     effort=4, now=NOW)

        class Echo(dialectic.Participant):
            family = "echo"

            def speak(self, role, phase, topic, context):
                return {"text": "we all agree completely",
                        "confidence": 0.5}
        participants = {role: Echo() for role in dialectic.ROLE_NAMES}
        result = dialectic.converse(
            reg, "echo topic", rounds=6, participants=participants,
            executor_family="echo", judge_family="other-family",
            now=NOW)
        self.assertEqual(result["stop_reason"],
                         "entropy-circuit-breaker")
        self.assertTrue(result["model_switch_required"])
        self.assertGreaterEqual(
            sum(1 for d in result["diversity_rounds"]
                if d["gate_tripped"]), 2)
        agg = dialectic.converse_aggregate(result)
        self.assertTrue(agg["model_switch_required"])
        self.assertNotIn("agree", str(agg))
        reg.close()


class ProxyTierTest(unittest.TestCase):
    def setUp(self):
        self.reg = Register(":memory:")

    def tearDown(self):
        self.reg.close()

    def test_hard_stops_never_proxy(self):
        for kwargs in ({"spending": True}, {"external_sending": True},
                       {"people_or_contract": True},
                       {"reversible": False}, {"reversible": None}):
            verdict = proxy.can_execute(self.reg, "ops",
                                        **{"reversible": True, **kwargs}
                                        if "reversible" not in kwargs
                                        else kwargs)
            self.assertFalse(verdict["execute"], kwargs)
            self.assertEqual(verdict["mode"], "owner-queue")

    def test_shadow_promotion_requires_95pct_over_window(self):
        # 19/20 agree = 95%: promotes T0 -> T1 exactly at window.
        for i in range(19):
            state = proxy.record_shadow(
                self.reg, "scheduling", f"option-{i}",
                owner_decision=f"option-{i}",
                now=NOW + timedelta(minutes=i))
            self.assertFalse(state["promoted"])
        self.assertFalse(proxy.can_execute(
            self.reg, "scheduling", reversible=True)["execute"])
        state = proxy.record_shadow(
            self.reg, "scheduling", "option-x",
            owner_decision="different", now=NOW + timedelta(minutes=30))
        self.assertTrue(state["promoted"])
        self.assertEqual(state["tier"], "T1")
        self.assertTrue(proxy.can_execute(
            self.reg, "scheduling", reversible=True)["execute"])
        # Window reset: next tier must be earned separately.
        state = proxy.record_shadow(
            self.reg, "scheduling", "next", owner_decision="next",
            now=NOW + timedelta(minutes=31))
        self.assertFalse(state["promoted"])
        self.assertEqual(state["tier"], "T1")

    def test_below_threshold_no_promotion_and_overturn_demotes(self):
        for i in range(20):
            owner = f"option-{i}" if i < 18 else "other"  # 90%
            state = proxy.record_shadow(
                self.reg, "triage", f"option-{i}", owner_decision=owner,
                now=NOW + timedelta(minutes=i))
        self.assertFalse(state["promoted"])
        self.assertEqual(proxy.get_tier(self.reg, "triage"), "T0")
        for i in range(20):
            state = proxy.record_shadow(
                self.reg, "ops", f"do-{i}", owner_decision=f"do-{i}",
                executed=True, now=NOW + timedelta(minutes=i))
        self.assertEqual(state["tier"], "T1")
        demoted = proxy.record_overturn(self.reg, "ops", now=NOW)
        self.assertEqual(demoted["tier"], "T0")
        stats = proxy.proxy_stats(self.reg)
        self.assertEqual(stats["overturned"], 1)
        self.assertIsNotNone(stats["agreement_rate"])


class SyntheticIsolationTest(unittest.TestCase):
    def test_synthetic_cannot_move_operational_weights(self):
        reg = Register(":memory:")
        with self.assertRaises(ValueError):
            core.update_weights(reg, now=NOW, source_kind="synthetic")
        with self.assertRaises(belief.SyntheticIsolationError):
            belief.guard_operational_update("template")
        self.assertEqual(belief.guard_operational_update("operational"),
                         "operational")
        reg.close()

    def test_brier_logloss_and_time_forward(self):
        perfect = belief.brier_logloss([(1.0, 1), (0.0, 0)])
        self.assertEqual(perfect["brier"], 0.0)
        self.assertEqual(belief.brier_logloss([])["brier"], None)
        samples = [("2026-01-01", 0.5, 1), ("2026-01-02", 0.5, 0),
                   ("2026-01-03", 0.9, 1), ("2026-01-04", 0.1, 0)]
        result = belief.time_forward_evaluate(samples)
        self.assertTrue(result["improved"])
        self.assertLess(result["forward"]["brier"],
                        result["reference"]["brier"])
        self.assertIsNotNone(result["forward"]["log_loss"])


if __name__ == "__main__":
    unittest.main()
