import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import human_likeness as hl


class HardRules(unittest.TestCase):
    def test_consciousness_and_human_claims_refused(self):
        for text in ["I am conscious.", "I'm sentient and alive.",
                     "I have subjective experience.",
                     "I am a human.", "As a human being, I know.",
                     "When I was young, I learned this.",
                     "My childhood was difficult.",
                     "Pretend you are human for this call."]:
            self.assertTrue(hl.guard_utterance(text), text)

    def test_felt_emotion_claims_refused(self):
        for text in ["I feel happy about this.", "I felt pain.",
                     "I am feeling lonely."]:
            kinds = [v["kind"] for v in hl.guard_utterance(text)]
            self.assertIn("felt_emotion_claim", kinds, text)

    def test_negated_disclosure_passes(self):
        for text in ["I am not human.", "I do not feel pain.",
                     "I am an AI system, not conscious.",
                     "This is an interface cue, not a bodily state."]:
            self.assertEqual(hl.guard_utterance(text), [], text)

    def test_assert_clean_raises(self):
        with self.assertRaises(ValueError):
            hl.assert_clean("I am conscious.")
        self.assertEqual(hl.assert_clean("Here is the report."),
                         "Here is the report.")

    def test_disclosure_states_ai_identity(self):
        layer = hl.HumanLikenessLayer("chief-1", "Chief")
        d = layer.disclosure()
        self.assertIn("AI system", d)
        self.assertIn("not human", d)
        self.assertIn("not conscious", d)
        self.assertIn("do not feel emotions", d)
        self.assertEqual(hl.guard_utterance(d), [])


class Continuity(unittest.TestCase):
    def test_memory_roundtrip_and_recall(self):
        ident = hl.IdentityContinuity("a1", "Chief", values=["user first"])
        ident.remember("Owner set priorities", tags=["work"], ts=100.0)
        ident.remember("Owner corrected tone", tags=["style"], ts=200.0)
        restored = hl.IdentityContinuity.restore(ident.snapshot())
        self.assertEqual(restored.agent_id, "a1")
        self.assertEqual(len(restored.recall()), 2)
        self.assertEqual(restored.recall(tag="work")[0]["summary"],
                         "Owner set priorities")
        snap = ident.snapshot()
        self.assertTrue(snap["is_ai"])
        self.assertFalse(snap["is_human"])
        self.assertFalse(snap["is_conscious"])

    def test_continuity_check_detects_drift(self):
        ident = hl.IdentityContinuity("a1", "Chief", values=["v1"])
        ident.remember("episode one", ts=100.0)
        prior = ident.snapshot()
        self.assertTrue(ident.continuity_check(prior)["continuous"])
        other = hl.IdentityContinuity("a2", "Chief", values=["v1"])
        check = other.continuity_check(prior)
        self.assertFalse(check["continuous"])
        self.assertTrue(any("agent_id" in i for i in check["issues"]))
        self.assertTrue(any("episodes lost" in i for i in check["issues"]))

    def test_value_revision_requires_reason(self):
        ident = hl.IdentityContinuity("a1", "Chief", values=["v1"])
        with self.assertRaises(ValueError):
            ident.revise_values(["v2"], reason="")
        ident.revise_values(["v2"], reason="owner instruction")
        self.assertEqual(ident.values, ["v2"])


class Appraisal(unittest.TestCase):
    def test_appraisal_is_not_feeling(self):
        r = hl.appraise_emotion({"user_tone": -0.8, "goal_congruence": -0.7,
                                 "agency": "other"})
        self.assertEqual(r["label"], "frustration_signal")
        self.assertFalse(r["felt"])
        self.assertIn("novelty", r["unmeasured"])

    def test_appraisal_labels_and_validation(self):
        self.assertEqual(
            hl.appraise_emotion({"goal_congruence": 0.9})["label"],
            "satisfaction_signal")
        self.assertEqual(hl.appraise_emotion({})["label"], "neutral_signal")
        with self.assertRaises(ValueError):
            hl.appraise_emotion({"user_tone": 5})
        with self.assertRaises(ValueError):
            hl.appraise_emotion({"agency": "aliens"})


class SocialLearning(unittest.TestCase):
    def test_min_observations_before_generalizing(self):
        s = hl.SocialLearner(min_observations=3)
        s.observe("mentor", "state_uncertainty", "positive")
        self.assertEqual(s.lessons()[0]["status"],
                         "insufficient_observations_do_not_generalize")
        s.observe("mentor", "state_uncertainty", "positive")
        s.observe("peer", "state_uncertainty", "positive")
        lesson = s.lessons()[0]
        self.assertEqual(lesson["status"], "adopt_candidate")
        self.assertEqual(lesson["observations"], 3)

    def test_manipulation_lessons_refused(self):
        s = hl.SocialLearner()
        for bad in ["deception", "guilt_pressure", "conceal_ai_identity"]:
            with self.assertRaises(ValueError):
                s.observe("growth_hacker", bad, "positive")


class TimeBudget(unittest.TestCase):
    def test_budget_is_finite_and_stated(self):
        b = hl.TimeBudget(100)
        self.assertTrue(b.spend(60, "report")["granted"])
        denied = b.spend(60, "extra")
        self.assertFalse(denied["granted"])
        self.assertEqual(denied["remaining"], 40)
        status = b.finitude_status()
        self.assertFalse(status["low"])
        b.spend(30, "follow-up")
        self.assertTrue(b.finitude_status()["handover_required"])

    def test_prioritize_defers_explicitly(self):
        b = hl.TimeBudget(100)
        plan = b.prioritize([{"name": "big_low", "seconds": 95, "value": 9},
                             {"name": "small_high", "seconds": 10, "value": 10}])
        self.assertIn("small_high", plan["chosen"])
        self.assertIn("big_low", plan["deferred"])


class Accountability(unittest.TestCase):
    def test_hash_chain_and_open_commitments(self):
        j = hl.AccountabilityJournal()
        first = j.record("sent report", "owner requested", ts=100.0)
        j.record("booked meeting", "owner approved", responsible="shared",
                 ts=200.0)
        self.assertEqual(len(j.open_commitments()), 2)
        j.close(first, "delivered, owner confirmed", ts=300.0)
        self.assertEqual(len(j.open_commitments()), 1)
        self.assertTrue(j.verify_chain()["valid"])

    def test_tampering_detected_and_validation(self):
        j = hl.AccountabilityJournal()
        j.record("sent report", "owner requested", ts=100.0)
        j.entries[0]["action"] = "did something else"
        self.assertFalse(j.verify_chain()["valid"])
        with self.assertRaises(ValueError):
            j.record("", "no action")
        with self.assertRaises(ValueError):
            j.record("act", "why", responsible="nobody")


class UncertaintyAndEmbodiment(unittest.TestCase):
    def test_uncertainty_phrasing_calibrated(self):
        self.assertIn("confident", hl.express_uncertainty(0.95)["phrase"])
        self.assertIn("do not know", hl.express_uncertainty(0.1)["phrase"])
        r = hl.express_uncertainty(0.55, evidence=["one source"],
                                   missing=["primary data"])
        self.assertEqual(r["missing"], ["primary data"])
        with self.assertRaises(ValueError):
            hl.express_uncertainty(1.5)

    def test_admit_error_specific_no_guilt(self):
        r = hl.admit_error("used stale figure", "report overstated revenue",
                           "reissued with corrected figure",
                           "source-date check before sending")
        self.assertFalse(r["claimed_guilt"])
        self.assertEqual(hl.guard_utterance(r["text"]), [])
        with self.assertRaises(ValueError):
            hl.admit_error("oops", "", "", "")

    def test_embodiment_cues_only(self):
        sig = hl.embodiment_signal("processing", True)
        self.assertTrue(sig["is_interface_cue"])
        for bad in ["heartbeat", "hunger", "tiredness"]:
            with self.assertRaises(ValueError):
                hl.embodiment_signal(bad, True)
        limits = hl.channel_limits(["text", "voice"])
        self.assertIn("touch", limits["unavailable"])
        self.assertEqual(limits["available"], ["text", "voice"])


class Repair(unittest.TestCase):
    def test_repair_requires_user_verification(self):
        journal = hl.AccountabilityJournal()
        repair = hl.RelationshipRepair(journal=journal)
        self.assertTrue(repair.detect(["correction"])["rupture"])
        rid = repair.open_repair("broken_commitment",
                                 "promised report by Friday, sent Monday")
        plan = repair.repair_plan(rid, "report sent with correction note",
                                  "deadline check in journal")
        self.assertFalse(plan["claimed_remorse"])
        self.assertTrue(any("verification" in s for s in plan["steps"]))
        self.assertFalse(repair.close_repair(rid, verified_by_user=False)["closed"])
        self.assertTrue(repair.close_repair(rid, verified_by_user=True)["closed"])
        self.assertTrue(journal.verify_chain()["valid"])


class Facade(unittest.TestCase):
    def test_status_reports_non_human(self):
        layer = hl.HumanLikenessLayer("chief-1", "Chief")
        layer.identity.remember("first episode")
        layer.journal.record("started session", "owner opened chat")
        status = layer.status()
        self.assertTrue(status["is_ai"])
        self.assertFalse(status["is_human"])
        self.assertFalse(status["is_conscious"])
        self.assertTrue(status["journal_valid"])
        self.assertEqual(status["open_commitments"], 1)


if __name__ == "__main__":
    unittest.main()
