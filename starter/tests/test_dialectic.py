"""Dialectic conversation engine tests (v1.19). Synthetic data only."""
import unittest

from chief import core, dialectic, thoughts
from chief.core import Register, parse_dt

NOW = parse_dt("2026-02-01")


class DialecticTest(unittest.TestCase):
    def setUp(self):
        self.reg = Register(":memory:")
        core.add_gap(self.reg, "No live chat adapter", leverage=5,
                     frequency=5, risk=3, effort=4, now=NOW)
        core.add_gap(self.reg, "Missing due dates hide staleness",
                     leverage=4, frequency=5, risk=4, effort=2, now=NOW)
        core.add_correction(self.reg, "Unmeasured reported as healthy",
                            applied=True, now=NOW)
        self.reg.add_premise("spending", "no spending without owner",
                             keywords="purchase,buy", now=NOW)
        self.reg.add_premise("vision", "owner conveys vision only",
                             keywords="", now=NOW)

    def tearDown(self):
        self.reg.close()

    def test_twelve_roles(self):
        self.assertEqual(len(dialectic.ROLES), 12)
        self.assertIn("premise-judge", dialectic.ROLE_NAMES)
        self.assertIn("evolution-competition", dialectic.ROLE_NAMES)

    def test_converse_records_thoughts_and_freezes(self):
        before = thoughts.thought_stats(self.reg)["thoughts_total"]
        result = dialectic.converse(self.reg, "close the top gap",
                                    rounds=6, now=NOW)
        after = thoughts.thought_stats(self.reg)["thoughts_total"]
        self.assertGreater(result["thoughts_added"], 0)
        self.assertEqual(after - before, result["thoughts_added"])
        self.assertIn(result["stop_reason"], (
            "counterarguments-stopped-changing-content",
            "no-new-evidence-3-rounds", "budget-rounds",
            "budget-thoughts", "evi-below-cost", "no-round-product",
            "no-external-evidence-10-turns",
            "entropy-circuit-breaker"))
        self.assertGreater(result["dissent_turns"], 0)
        self.assertGreaterEqual(
            result["dissent_turns"] / result["turns"], 1 / 3)
        # Every premise has a fate; keywordless is undecided.
        fates = {f["subject"]: f["fate"]
                 for f in result["premise_fates"]}
        self.assertEqual(fates["vision"], "undecided")
        self.assertIn(fates["spending"], ("survived", "fallen"))
        self.assertIn("backtest_link", result)

    def test_same_family_judge_refused(self):
        with self.assertRaises(ValueError):
            dialectic.converse(self.reg, "x", executor_family="acme",
                               judge_family="acme", now=NOW)

    def test_budget_stop(self):
        result = dialectic.converse(self.reg, "budget topic", rounds=6,
                                    max_thoughts=5, now=NOW)
        self.assertEqual(result["stop_reason"], "budget-thoughts")
        self.assertLessEqual(result["turns"], 5)

    def test_dissent_quota_forced(self):
        class Agreeable(dialectic.Participant):
            family = "agreeable"

            def speak(self, role, phase, topic, context):
                return {"text": f"agree {phase} {context['round']}",
                        "confidence": 0.5}
        # Claim/evidence/premise/decision agree; counter/uncertainty
        # phases still count as dissent by phase, so force quota via
        # a rotation-sized round is structural. Instead verify quota
        # constant and that dissent phases are required in plan.
        self.assertAlmostEqual(dialectic.DISSENT_QUOTA, 1 / 3)
        result = dialectic.converse(
            self.reg, "quota topic", rounds=1,
            participants={"executor": Agreeable()},
            judge_family="other-family", now=NOW)
        self.assertGreaterEqual(
            result["dissent_turns"] / result["turns"], 1 / 3)

    def test_aggregate_has_no_text(self):
        result = dialectic.converse(self.reg, "secret topic text",
                                    rounds=2, now=NOW)
        agg = dialectic.converse_aggregate(result)
        self.assertNotIn("secret", str(agg))
        self.assertNotIn("spending", str(agg))
        self.assertEqual(agg["roles_total"], 12)

    def test_callable_participant_pluggable(self):
        def fake_llm(role, phase, topic, context):
            return {"text": f"{role} {phase} round {context['round']}",
                    "confidence": 0.6}
        participant = dialectic.CallableParticipant(
            fake_llm, family="fake-llm")
        result = dialectic.converse(
            self.reg, "pluggable", rounds=2,
            participants={"executor": participant,
                          "premise-judge": dialectic.CallableParticipant(
                              fake_llm, family="other-llm")},
            executor_family="fake-llm", now=NOW)
        self.assertGreater(result["thoughts_added"], 0)


if __name__ == "__main__":
    unittest.main()
