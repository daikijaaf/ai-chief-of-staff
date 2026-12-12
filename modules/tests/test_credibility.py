import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from credibility import (UNIFICATION_MAP, CredibilityEngine, Item, Source,
                         band, cost_tier_selection, credibility,
                         decision_gate, decision_threshold,
                         derived_credibility, forgetting_state, label_state,
                         label_state_from_rows, memory_view,
                         prediction_confidence, psych_view, retrieval_rank,
                         thought_weight)

DAY = 86400.0


def engine():
    eng = CredibilityEngine()
    eng.add_source(Source("owner", kind="owner"))
    eng.add_source(Source("sup", kind="supervisor"))
    eng.add_source(Source("auto", kind="auto"))
    eng.add_source(Source("wire-a", kind="official",
                          independence_key="wire"))
    eng.add_source(Source("wire-b", kind="web", independence_key="wire"))
    eng.add_source(Source("blog", kind="web"))
    return eng


class SourceTrustTest(unittest.TestCase):
    def test_priors_ordered_and_never_certain(self):
        self.assertAlmostEqual(Source("o", kind="owner").trust, 0.9)
        self.assertAlmostEqual(Source("a", kind="auto").trust, 0.6)
        self.assertLess(Source("u").trust, 0.6)
        for kind in ("owner", "supervisor", "auto", "synthetic"):
            self.assertLess(Source("x", kind=kind).trust, 1.0)

    def test_outcomes_move_trust_both_ways(self):
        s = Source("a", kind="auto")
        for _ in range(10):
            s.record_outcome(1.0)
        self.assertGreater(s.trust, 0.79)  # (6+10)/(10+10)
        t = Source("o", kind="owner")
        for _ in range(10):
            t.record_outcome(0.0)
        # Even the owner prior is not immune to a bad record.
        self.assertLess(t.trust, 0.5)
        self.assertEqual(t.evidence_n, 10.0)


class CredibilityCoreTest(unittest.TestCase):
    def test_components_and_bounds(self):
        eng = engine()
        eng.add_item(Item("f", source_id="wire-a",
                          asserted_confidence=0.8, created_at=0))
        rep = eng.score("f", now=0)
        self.assertTrue(0.0 < rep["score"] < 1.0)
        self.assertEqual(set(rep["components"]),
                         {"source_trust", "asserted", "corroboration",
                          "outcome_accuracy", "correction_history"})
        self.assertTrue(rep["retained"])

    def test_same_source_counts_once(self):
        eng = engine()
        eng.add_item(Item("f", source_id="blog", created_at=0))
        base = eng.score("f", now=0)["score"]
        # Origin corroborating itself: ignored.
        eng.corroborate("f", "blog", now=0)
        self.assertEqual(eng.score("f", now=0)["score"], base)
        self.assertEqual(
            eng.score("f", now=0)["duplicate_corroborations_ignored"], 1)
        # Two outlets, one wire origin: one vote, not two.
        eng.add_item(Item("g", source_id="blog", created_at=0))
        eng.corroborate("g", "wire-a", now=0)
        once = eng.score("g", now=0)["score"]
        eng.corroborate("g", "wire-b", now=0)
        eng.corroborate("g", "wire-b", now=0)
        rep = eng.score("g", now=0)
        self.assertEqual(rep["score"], once)
        self.assertEqual(rep["independent_groups"], 1)
        self.assertEqual(rep["duplicate_corroborations_ignored"], 2)
        # A genuinely independent voice does move it, with diminishing
        # returns for each further independent voice.
        eng.corroborate("g", "owner", now=0)
        two = eng.score("g", now=0)["score"]
        self.assertGreater(two, once)
        eng.corroborate("g", "sup", now=0)
        three = eng.score("g", now=0)["score"]
        self.assertGreater(three, two)
        self.assertLess(three - two, two - once)

    def test_refutation_lowers(self):
        eng = engine()
        eng.add_item(Item("f", source_id="wire-a", created_at=0))
        before = eng.score("f", now=0)["score"]
        eng.corroborate("f", "owner", stance=-1, now=0)
        self.assertLess(eng.score("f", now=0)["score"], before)

    def test_freshness_decay_is_forgetting_not_deletion(self):
        eng = engine()
        eng.add_item(Item("f", kind="data", source_id="wire-a",
                          asserted_confidence=0.8, created_at=0))
        scores = [eng.score("f", now=d * DAY)["score"]
                  for d in (0, 30, 90, 365, 3650)]
        self.assertEqual(scores, sorted(scores, reverse=True))
        self.assertGreater(scores[-1], 0.0)          # floor, not zero
        sweep = eng.sweep(now=3650 * DAY)
        self.assertEqual(sweep["pointer"], ["f"])    # retained stub
        self.assertTrue(eng.pointer("f", now=3650 * DAY)["retained"])
        self.assertEqual(len(eng.items), 1)          # nothing deleted
        # Revival in place: revalidation restores credibility.
        eng.revalidate("f", now=3650 * DAY, source_id="owner")
        self.assertGreater(eng.score("f", now=3650 * DAY)["score"], 0.8)
        self.assertEqual(eng.sweep(now=3650 * DAY)["active"], ["f"])

    def test_pinned_and_timeless_do_not_decay(self):
        eng = engine()
        eng.add_item(Item("charter", kind="institutional",
                          source_id="owner", created_at=0))
        eng.add_item(Item("pin", kind="data", source_id="owner",
                          created_at=0, pinned=True))
        for item_id in ("charter", "pin"):
            self.assertEqual(eng.score(item_id, now=0)["score"],
                             eng.score(item_id, now=36500 * DAY)["score"])

    def test_outcome_accuracy_and_source_feedback(self):
        eng = engine()
        eng.add_item(Item("good", source_id="auto", created_at=0))
        eng.add_item(Item("bad", source_id="blog", created_at=0))
        for _ in range(8):
            eng.record_outcome("good", 1.0, now=0)
            eng.record_outcome("bad", 0.0, now=0)
        self.assertGreater(eng.score("good", now=0)["score"], 0.8)
        self.assertLess(eng.score("bad", now=0)["score"], 0.3)
        # The origin source's trust moved with its items.
        self.assertGreater(eng.sources["auto"].trust, 0.75)  # (6+8)/(10+8)
        self.assertLess(eng.sources["blog"].trust, 0.3)
        # One outcome barely moves anything (evidence-weighted).
        eng2 = engine()
        eng2.add_item(Item("x", source_id="auto", created_at=0))
        before = eng2.score("x", now=0)["score"]
        eng2.record_outcome("x", 1.0, now=0)
        self.assertLess(eng2.score("x", now=0)["score"] - before, 0.05)

    def test_correction_history_penalizes_then_fades(self):
        eng = engine()
        eng.add_item(Item("f", source_id="wire-a", created_at=0))
        before = eng.score("f", now=0)["score"]
        eng.record_correction("f", severity=1.0, now=0)
        corrected = eng.score("f", now=0)["score"]
        self.assertLess(corrected, before - 0.1)
        # Addressed correction (revalidated after) counts less.
        eng.revalidate("f", now=DAY)
        self.assertGreater(eng.score("f", now=DAY)["score"], corrected)
        # Correction penalty itself decays with age.
        eng2 = engine()
        eng2.add_item(Item("g", kind="institutional",
                           source_id="wire-a", created_at=0))
        eng2.record_correction("g", severity=1.0, now=0,
                               update_source=False)
        self.assertLess(eng2.score("g", now=0)["components"]
                        ["correction_history"],
                        eng2.score("g", now=720 * DAY)["components"]
                        ["correction_history"])

    def test_synthetic_cap_and_superseded_factor(self):
        eng = engine()
        eng.add_item(Item("syn", source_id="owner",
                          asserted_confidence=1.0, created_at=0,
                          synthetic=True))
        rep = eng.score("syn", now=0)
        self.assertLessEqual(rep["score"], 0.49)
        self.assertIn("synthetic", rep["caps_applied"])
        eng.add_item(Item("old", source_id="owner", created_at=0))
        old_score = eng.score("old", now=DAY)["score"]
        eng.supersede("old", Item("new", source_id="owner",
                                  created_at=DAY))
        self.assertAlmostEqual(eng.score("old", now=DAY)["score"],
                               old_score * 0.2, places=4)
        self.assertIn("old", eng.items)              # retained

    def test_derived_vector_capped_by_parents(self):
        eng = engine()
        eng.add_item(Item("doc", source_id="blog", created_at=0))
        eng.add_item(Item("vec", kind="vector", source_id="auto",
                          asserted_confidence=1.0, created_at=0,
                          derived_from=("doc",)))
        doc = eng.score("doc", now=0)["score"]
        vec = eng.score("vec", now=0)
        self.assertLessEqual(vec["score"], doc)
        self.assertIn("derived_from_parents", vec["caps_applied"])
        self.assertEqual(derived_credibility([]), 0.0)
        # Weakest parent drags hardest (geometric, not arithmetic).
        self.assertLess(derived_credibility([0.9, 0.1], 1.0), 0.5)
        with self.assertRaises(ValueError):
            eng.add_item(Item("loop", derived_from=("loop",)))
            eng.score("loop", now=0)

    def test_bands_and_forgetting_states(self):
        self.assertEqual(band(0.9), "established")
        self.assertEqual(band(0.5), "provisional")
        self.assertEqual(band(0.01), "archival-pointer")
        self.assertEqual(forgetting_state(0.9), "active")
        self.assertEqual(forgetting_state(0.2), "dormant")
        self.assertEqual(forgetting_state(0.01), "pointer")

    def test_validation(self):
        with self.assertRaises(ValueError):
            Item("x", asserted_confidence=2)
        with self.assertRaises(ValueError):
            Source("")
        eng = engine()
        eng.add_item(Item("f", source_id="auto"))
        with self.assertRaises(ValueError):
            eng.add_item(Item("f", source_id="auto"))
        with self.assertRaises(KeyError):
            eng.score("missing")


class AdapterTest(unittest.TestCase):
    def test_retrieval_rank_credibility_breaks_relevance_tie(self):
        eng = engine()
        eng.add_item(Item("fresh", kind="data", source_id="wire-a",
                          created_at=90 * DAY))
        eng.add_item(Item("stale", kind="data", source_id="wire-a",
                          created_at=0))
        ranked = eng.retrieval_rank([("stale", 0.95), ("fresh", 0.9)],
                                    now=90 * DAY)
        self.assertEqual(ranked[0]["id"], "fresh")
        # Decayed item is still returned (forgetting != deletion)...
        self.assertEqual(len(ranked), 2)
        # ...unless the caller sets a floor.
        ranked = eng.retrieval_rank([("stale", 0.95), ("fresh", 0.9)],
                                    now=90 * DAY, min_credibility=0.45)
        self.assertEqual([r["id"] for r in ranked], ["fresh"])
        # Cosine relevance is normalised when asked.
        rows = retrieval_rank(
            [(Item("a", source_id="auto", created_at=0), 1.0),
             (Item("b", source_id="auto", created_at=0), -1.0)],
            sources=eng.sources, now=0, relevance_is_cosine=True)
        self.assertEqual(rows[0]["relevance"], 1.0)
        self.assertEqual(rows[-1]["combined"], 0.0)

    def test_label_state_one_group_one_vote(self):
        eng = engine()
        votes = [{"label": "x", "source_id": "wire-a"},
                 {"label": "x", "source_id": "wire-b"},   # same wire
                 {"label": "x", "source_id": "wire-b"},   # repeat
                 {"label": "y", "source_id": "owner"}]
        state = label_state(votes, sources=eng.sources, now=0)
        self.assertEqual(state["independent_votes"], 2)
        self.assertEqual(state["label"], "y")   # owner prior beats wire
        # Enough independent voices outvote the owner: no 10x veto.
        votes += [{"label": "x", "source_id": "sup"},
                  {"label": "x", "source_id": "blog"},
                  {"label": "x", "source_id": "auto"}]
        state = label_state(votes, sources=eng.sources, now=0)
        self.assertEqual(state["label"], "x")
        self.assertIn(state["state"], ("settled", "provisional",
                                       "contested"))
        self.assertEqual(label_state([], now=0)["state"], "unresolved")

    def test_label_state_from_thought_ledger_rows(self):
        rows = [{"label": "user-first", "source": "human", "weight": 7.0},
                {"label": "revenue", "source": "auto", "weight": 0.7}]
        sources = {"human": Source("human", kind="human"),
                   "auto": Source("auto", kind="auto")}
        state = label_state_from_rows(rows, sources=sources, now=0)
        # Old 10x weight (7.0) is capped to asserted confidence 1.0;
        # human still wins on prior trust, not on the multiplier.
        self.assertEqual(state["label"], "user-first")
        self.assertLessEqual(state["support"]["user-first"], 1.0)

    def test_thought_weight_is_credibility(self):
        row = {"id": 1, "source": "auto", "confidence": 0.7,
               "weight": 0.42, "synthetic": 0}
        sources = {"auto": Source("auto", kind="auto")}
        w = thought_weight(row, sources=sources, now=0)
        self.assertTrue(0.5 < w < 0.75)
        # Stored weight is not read back: changing it changes nothing.
        row2 = dict(row, weight=0.99)
        self.assertEqual(thought_weight(row2, sources=sources, now=0), w)
        # Synthetic thought can never weigh like a real one.
        syn = dict(row, source="human", confidence=1.0, synthetic=1)
        sources["human"] = Source("human", kind="human")
        self.assertLessEqual(thought_weight(syn, sources=sources, now=0),
                             0.49)

    def test_prediction_confidence_shrinks_to_base_rate(self):
        sure = prediction_confidence(0.95, 1.0)
        unsure = prediction_confidence(0.95, 0.1)
        self.assertAlmostEqual(sure["adjusted"], 0.95)
        self.assertLess(unsure["adjusted"], 0.6)
        self.assertGreater(unsure["interval"][1] - unsure["interval"][0],
                           sure["interval"][1] - sure["interval"][0])
        with self.assertRaises(ValueError):
            prediction_confidence(1.5, 0.5)

    def test_decision_gate_tighten_only(self):
        self.assertLess(decision_threshold("low"),
                        decision_threshold("irreversible"))
        # Reversibility risk raises the bar (decision_safety dict shape).
        self.assertGreater(
            decision_threshold("normal", {"score": 0.8}),
            decision_threshold("normal", {"score": 0.0}))
        self.assertEqual(decision_gate(0.95, stakes="high")["route"],
                         "proxy")
        self.assertEqual(decision_gate(0.65, stakes="high")["route"],
                         "delay")
        self.assertEqual(decision_gate(0.2, stakes="high")["route"],
                         "owner")
        # Perfect credibility never overrides a hard stop.
        gate = decision_gate(1.0, stakes="low", dangerous=True)
        self.assertEqual(gate["route"], "owner")
        self.assertTrue(gate["tighten_only"])

    def test_cost_tier_from_credibility(self):
        cheap = cost_tier_selection(0.95, stakes="low", complexity=0.1)
        self.assertEqual(cheap["tier"], "local")
        rotten = cost_tier_selection(0.1, stakes="low", complexity=0.1)
        self.assertEqual(rotten["tier"], "frontier")
        self.assertGreater(rotten["confidence_floor"],
                           cheap["confidence_floor"])
        # Stakes floor binds however credible the inputs are.
        irr = cost_tier_selection(0.99, stakes="irreversible",
                                  complexity=0.0)
        self.assertEqual(irr["tier"], "large")
        # One rotten input drags the task (geometric mean).
        mixed = cost_tier_selection([0.95, 0.95, 0.05], stakes="low",
                                    complexity=0.1)
        self.assertLess(mixed["input_credibility"], 0.4)
        with self.assertRaises(ValueError):
            cost_tier_selection(0.5, stakes="whatever")

    def test_memory_and_psych_views(self):
        from long_horizon import MemoryItem, Tier
        item = MemoryItem(id="m1", text="owner prefers tea",
                          tier=Tier.EPISODIC, importance=0.9,
                          confidence=0.9, source="owner",
                          created_at=0, last_accessed=0, access_count=50)
        sources = {"owner": Source("owner", kind="owner")}
        fresh = memory_view(item, sources=sources, now=0)
        stale = memory_view(item, sources=sources, now=720 * DAY)
        self.assertGreater(fresh["credibility"], stale["credibility"])
        self.assertEqual(stale["forgetting"], "pointer")
        self.assertTrue(stale["retained"])
        # Importance survives decay; credibility does not.
        self.assertEqual(stale["importance"], 0.9)
        obs = {"source": "owner", "confidence": 0.9, "ts": 0}
        self.assertEqual(psych_view(obs, sources=sources,
                                    now=0)["status"], "measured")
        self.assertEqual(psych_view(obs, sources=sources,
                                    now=30 * DAY)["status"], "stale")

    def test_unification_map_covers_each_adapter(self):
        text = " ".join(m["mechanism"] + m["replaced_by"]
                        for m in UNIFICATION_MAP)
        for needle in ("thought_ledger", "long_horizon", "psych",
                       "cost", "decision_safety", "human_gold",
                       "retrieval", "label_state", "decision_gate"):
            self.assertIn(needle, text)
        for m in UNIFICATION_MAP:
            self.assertTrue(m["kept"])   # what simplification preserves


if __name__ == "__main__":
    unittest.main()
