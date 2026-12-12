import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from cost import (BatchItem, BudgetBook, BurnThrottle, CadenceController,
                  ContentCache, CostController, JudgeCandidate,
                  OutcomeLedger, burn_assessment, complexity_score,
                  compress_text, compression_plan, content_hash,
                  dedupe_requests, escalation, estimate_cost,
                  estimate_tokens, expected_ladder_cost, initial_tier,
                  plan_batches, route_judge, route_task, should_flush,
                  summarisation_tier, throttle_gate)


class TieringTest(unittest.TestCase):
    def test_small_first_and_stakes_floor(self):
        self.assertEqual(initial_tier(0.05, "low"), "local")
        self.assertEqual(initial_tier(0.05, "normal"), "small")
        # Cheap never under-powers an irreversible decision.
        self.assertEqual(initial_tier(0.05, "irreversible"), "large")
        self.assertEqual(initial_tier(0.9, "low"), "frontier")

    def test_complexity_score_bounds_and_monotonic(self):
        easy = complexity_score(input_tokens=100, reasoning_steps=1)
        hard = complexity_score(input_tokens=32000, reasoning_steps=10,
                                tools=6, ambiguity=1, novelty=1,
                                constraints=8)
        self.assertLess(easy, 0.15)
        self.assertEqual(hard, 1.0)
        with self.assertRaises(ValueError):
            complexity_score(ambiguity=2)

    def test_route_ladder(self):
        r = route_task(complexity=0.2, stakes="normal")
        self.assertEqual(r["tier"], "small")
        self.assertEqual(r["ladder"], ["small", "medium", "large"])
        self.assertEqual(r["escalate_if"]["confidence_below"], 0.75)

    def test_escalation_accept_escalate_stop(self):
        self.assertEqual(escalation("small", confidence=0.9,
                                    verified=True)["action"], "accept")
        e = escalation("small", confidence=0.5)
        self.assertEqual((e["action"], e["tier"]), ("escalate", "medium"))
        # High stakes + very low confidence jumps two tiers.
        e = escalation("small", confidence=0.2, stakes="high")
        self.assertEqual(e["tier"], "large")
        # Attempt cap and top tier stop instead of retrying.
        self.assertEqual(escalation("small", confidence=0.1, attempt=3,
                                    max_attempts=3)["action"], "stop")
        top = escalation("frontier", verified=False)
        self.assertEqual(top["action"], "stop")
        self.assertIn("already_at_top_tier", top["reasons"])
        with self.assertRaises(ValueError):
            escalation("small", confidence=1.5)

    def test_expected_ladder_cost(self):
        # Small succeeds 90%: small-first beats always-large.
        r = expected_ladder_cost(
            ["small", "large"], input_tokens=10000, output_tokens=1000,
            success_prob={"small": 0.9, "large": 0.99})
        self.assertTrue(r["small_first_wins"])
        self.assertAlmostEqual(r["success_probability"], 0.999)
        # Small almost never succeeds: paying twice loses.
        r = expected_ladder_cost(
            ["small", "large"], input_tokens=10000, output_tokens=1000,
            success_prob={"small": 0.01, "large": 0.99})
        self.assertFalse(r["small_first_wins"])

    def test_estimate_cost_cached_discount(self):
        full = estimate_cost("medium", 10000, 1000)
        cached = estimate_cost("medium", 10000, 1000,
                               cached_input_tokens=10000)
        self.assertLess(cached, full)
        self.assertEqual(estimate_cost("local", 10**6, 10**6), 0.0)


class CacheTest(unittest.TestCase):
    def test_hit_normalisation_and_ttl(self):
        c = ContentCache(ttl_seconds=100)
        c.put("Summarise   X", "ans", now=0, tokens_saved=1200)
        hit = c.get("summarise x", now=50)
        self.assertTrue(hit["hit"])
        self.assertEqual(hit["value"], "ans")
        self.assertEqual(c.stats()["tokens_saved"], 1200)
        expired = c.get("summarise x", now=100)
        self.assertEqual((expired["hit"], expired["reason"]),
                         (False, "expired"))
        self.assertEqual(c.get("other", now=100)["reason"], "absent")

    def test_key_parts_separate_models(self):
        c = ContentCache()
        c.put(("prompt", "model-a", "v1"), "a", now=0)
        self.assertFalse(c.get(("prompt", "model-b", "v1"), now=1)["hit"])
        self.assertTrue(c.get(("prompt", "model-a", "v1"), now=1)["hit"])
        self.assertNotEqual(content_hash("a", "b"), content_hash("ab"))

    def test_case_sensitive_mode(self):
        c = ContentCache()
        c.put("Foo", 1, now=0, lowercase=False)
        self.assertFalse(c.get("foo", now=1, lowercase=False)["hit"])

    def test_lru_eviction_and_tag_invalidation(self):
        c = ContentCache(ttl_seconds=1000, max_entries=2)
        c.put("a", 1, now=0, tags=("src",))
        c.put("b", 2, now=1, tags=("src",))
        c.get("a", now=2)               # a now most-recently used
        c.put("c", 3, now=3)            # evicts b
        self.assertFalse(c.get("b", now=4)["hit"])
        self.assertTrue(c.get("a", now=4)["hit"])
        self.assertEqual(c.invalidate(tag="src"), 1)   # only a remains
        self.assertEqual(c.stats()["evictions"], 1)

    def test_dedupe(self):
        r = dedupe_requests(["Task A", "task  a", "Task B", "TASK A"])
        self.assertEqual(r["unique"], ["Task A", "Task B"])
        self.assertEqual(r["mapping"], [0, 0, 1, 0])
        self.assertEqual(r["duplicates_removed"], 2)


class BatchingTest(unittest.TestCase):
    def test_groups_caps_and_prefix_saving(self):
        items = [BatchItem(f"i{n}", 1000, 100, group="g1")
                 for n in range(5)]
        items.append(BatchItem("other", 1000, 100, group="g2"))
        plan = plan_batches(items, max_items=2, max_input_tokens=100000,
                            shared_prefix_tokens=4000, tier="medium")
        # 5 in g1 -> 3 batches, 1 in g2 -> 1 batch; groups never mix.
        self.assertEqual(plan["batch_count"], 4)
        self.assertTrue(all(len(b["item_ids"]) <= 2
                            for b in plan["batches"]))
        self.assertGreater(plan["estimated_saving"], 0)
        self.assertLess(plan["estimated_cost"], plan["unbatched_cost"])

    def test_token_cap_and_oversized_alone(self):
        items = [BatchItem("a", 600), BatchItem("big", 5000),
                 BatchItem("b", 600)]
        plan = plan_batches(items, max_items=10, max_input_tokens=1000)
        big = [b for b in plan["batches"] if "big" in b["item_ids"]]
        self.assertEqual(big[0]["item_ids"], ["big"])
        self.assertTrue(big[0]["oversized"])
        self.assertEqual(plan["item_count"], 3)

    def test_priority_order(self):
        items = [BatchItem("low", 10, priority=0),
                 BatchItem("high", 10, priority=5)]
        plan = plan_batches(items, max_items=1)
        self.assertEqual(plan["batches"][0]["item_ids"], ["high"])

    def test_should_flush(self):
        self.assertEqual(should_flush(pending=0, oldest_enqueued_at=0,
                                      now=10)["reason"], "empty")
        self.assertTrue(should_flush(pending=32, oldest_enqueued_at=0,
                                     now=1)["flush"])
        self.assertEqual(should_flush(pending=3, oldest_enqueued_at=0,
                                      now=61)["reason"], "max_wait")
        self.assertEqual(should_flush(pending=3, oldest_enqueued_at=90,
                                      now=96, earliest_deadline=100,
                                      lead_seconds=5)["reason"],
                         "deadline")
        self.assertFalse(should_flush(pending=3, oldest_enqueued_at=90,
                                      now=100)["flush"])


class CadenceTest(unittest.TestCase):
    def test_backs_off_when_quiet_speeds_up_when_hot(self):
        c = CadenceController(base_interval=3600, min_interval=300,
                              max_interval=86400, hot_volume=10)
        quiet = [c.observe(0, now=t * 3600)["interval_seconds"]
                 for t in range(6)]
        self.assertTrue(all(b >= a for a, b in zip(quiet, quiet[1:])))
        self.assertGreater(quiet[-1], 3600)
        hot = [c.observe(50, now=100000 + t * 300)["interval_seconds"]
               for t in range(8)]
        self.assertLess(hot[-1], quiet[-1])
        self.assertGreaterEqual(hot[-1], 300)
        self.assertLessEqual(quiet[-1], 86400)

    def test_due_and_clock_guard(self):
        c = CadenceController()
        self.assertTrue(c.due(now=0))
        c.observe(0, now=100)
        self.assertFalse(c.due(now=101))
        self.assertTrue(c.due(now=100 + c.interval))
        with self.assertRaises(ValueError):
            c.observe(0, now=50)


class BudgetTest(unittest.TestCase):
    def setUp(self):
        self.book = BudgetBook(global_cap_tokens=100000)
        self.book.set_budget("executor", "drafting", cap_tokens=10000,
                             cap_cost=1.0)
        self.book.set_budget("judge", "drafting", cap_tokens=5000)
        self.book.set_layer_budget("drafting", cap_tokens=12000)

    def test_hard_cap_denies(self):
        self.assertTrue(self.book.authorize(
            "executor", "drafting", est_tokens=9000)["allowed"])
        denied = self.book.authorize("executor", "drafting",
                                     est_tokens=10001)
        self.assertFalse(denied["allowed"])
        self.assertEqual(denied["scope"], "executor/drafting")

    def test_layer_cap_binds_across_roles(self):
        self.book.record("executor", "drafting", tokens=9000)
        # Judge is within its own 5000 cap but the layer has 3000 left.
        denied = self.book.authorize("judge", "drafting", est_tokens=4000)
        self.assertFalse(denied["allowed"])
        self.assertEqual(denied["scope"], "layer:drafting")
        self.assertTrue(self.book.authorize(
            "judge", "drafting", est_tokens=3000)["allowed"])

    def test_reservation_holds_headroom(self):
        auth = self.book.authorize("executor", "drafting",
                                   est_tokens=8000, reserve=True)
        self.assertTrue(auth["allowed"])
        # Second parallel worker sees the reservation, not free budget.
        self.assertFalse(self.book.authorize(
            "executor", "drafting", est_tokens=3000)["allowed"])
        self.book.record("executor", "drafting", tokens=7500,
                         reservation_id=auth["reservation_id"])
        self.assertEqual(self.book.remaining(
            "executor", "drafting")["tokens"], 2500)

    def test_release_and_breach_flag(self):
        auth = self.book.authorize("judge", "drafting", est_tokens=1000,
                                   reserve=True)
        self.assertTrue(self.book.release(auth["reservation_id"]))
        # Actuals above cap are recorded and flagged, never hidden.
        r = self.book.record("judge", "drafting", tokens=6000)
        self.assertTrue(r["breach"])
        self.assertIn("judge/drafting", r["breach_scopes"])

    def test_cost_cap_and_reset(self):
        self.assertFalse(self.book.authorize(
            "executor", "drafting", est_tokens=10, est_cost=2.0)["allowed"])
        self.book.record("executor", "drafting", tokens=5000, cost=0.5)
        self.assertAlmostEqual(
            self.book.utilisation()["executor/drafting"]["token_fraction"],
            0.5)
        self.book.reset_period()
        self.assertEqual(self.book.remaining(
            "executor", "drafting")["used_tokens"], 0)


class JudgeRoutingTest(unittest.TestCase):
    def setUp(self):
        self.pool = [
            JudgeCandidate("paid-strong", "paid", family="fam-p",
                           quality=0.95, latency_seconds=5),
            JudgeCandidate("free-qwen", "free", family="qwen",
                           quality=0.8, latency_seconds=30),
            JudgeCandidate("local-llama", "local", family="llama",
                           quality=0.7, latency_seconds=3),
        ]

    def test_local_first_then_free_then_paid(self):
        r = route_judge(self.pool, executor_family="claude")
        self.assertEqual(r["judge"], "local-llama")
        self.assertEqual(r["fallback_order"], ["free-qwen", "paid-strong"])
        self.assertFalse(r["paid"])

    def test_quality_floor_skips_local_and_free(self):
        r = route_judge(self.pool, min_quality=0.9)
        self.assertEqual(r["judge"], "paid-strong")
        self.assertIn("below_quality_floor", r["rejected"]["local-llama"])

    def test_private_data_never_free(self):
        pool = [c for c in self.pool if c.locality != "local"]
        r = route_judge(pool, sensitivity="private")
        self.assertEqual(r["judge"], "paid-strong")
        self.assertIn("free_not_allowed_for_private",
                      r["rejected"]["free-qwen"])

    def test_family_independence_and_quota(self):
        pool = [JudgeCandidate("free-same", "free", family="claude",
                               quality=0.99),
                JudgeCandidate("free-dry", "free", family="qwen",
                               quality=0.9, quota_remaining=0)]
        r = route_judge(pool, executor_family="claude")
        self.assertIsNone(r["judge"])   # no silent filter relaxation
        self.assertIn("same_family_as_executor",
                      r["rejected"]["free-same"])
        self.assertIn("quota_exhausted", r["rejected"]["free-dry"])


class CompressionTest(unittest.TestCase):
    def test_plan_picks_least_lossy_fitting_tier(self):
        self.assertEqual(compression_plan(tokens=100, budget_tokens=200)
                         ["tier"], "verbatim")
        self.assertEqual(compression_plan(tokens=1000, budget_tokens=750)
                         ["tier"], "light")
        self.assertEqual(compression_plan(tokens=1000, budget_tokens=200)
                         ["tier"], "aggressive")
        over = compression_plan(tokens=100000, budget_tokens=10)
        self.assertFalse(over["fits"])
        self.assertGreater(over["overage_tokens"], 0)

    def test_summarisation_decay(self):
        self.assertEqual(summarisation_tier(age_days=0, importance=0.9),
                         "verbatim")
        self.assertEqual(summarisation_tier(age_days=365, importance=0.1),
                         "pointer")
        # Frequent access keeps an old item more detailed.
        self.assertNotEqual(
            summarisation_tier(age_days=90, importance=0.5, accesses=10),
            summarisation_tier(age_days=90, importance=0.5, accesses=0))

    def test_compress_text_keeps_numbers_and_decisions(self):
        filler = " ".join(
            f"The committee discussed routine matters item {i} at length "
            f"and noted nothing unusual in the ordinary proceedings."
            for i in range(20))
        text = (filler + " The budget was approved at 450000 yen. "
                "The deadline must move to Friday.")
        out = compress_text(text, target_tokens=60)
        self.assertLessEqual(out["compressed_tokens"], 70)
        self.assertLess(out["ratio"], 0.5)
        self.assertIn("450000", out["text"])
        short = compress_text("Short text.", target_tokens=100)
        self.assertEqual(short["tier_applied"], "verbatim")

    def test_estimate_tokens_cjk_denser(self):
        self.assertGreater(estimate_tokens("あ" * 100),
                           estimate_tokens("a" * 100))
        self.assertEqual(estimate_tokens(""), 0)


class OutcomeTest(unittest.TestCase):
    def test_cost_per_success_not_per_call(self):
        led = OutcomeLedger()
        for _ in range(8):
            led.record(cost=1.0, tokens=1000, success=True,
                       role="executor", tier="small", value=10)
        for _ in range(2):
            led.record(cost=5.0, tokens=5000, success=False,
                       role="executor", tier="large")
        s = led.summary()
        self.assertEqual(s["calls"], 10)
        self.assertAlmostEqual(s["cost_per_call"], 1.8)
        self.assertAlmostEqual(s["cost_per_success"], 18 / 8)
        self.assertEqual(s["wasted_cost"], 10.0)
        self.assertAlmostEqual(s["cost_per_value"], 18 / 80)
        self.assertEqual(s["by_tier"]["small"]["success_rate"], 1.0)
        self.assertIsNone(s["by_tier"]["large"]["cost_per_success"])

    def test_empty_ledger(self):
        s = OutcomeLedger().summary()
        self.assertIsNone(s["cost_per_success"])
        self.assertIsNone(s["success_rate"])


class ThrottleTest(unittest.TestCase):
    def test_levels_by_burn_ratio(self):
        # Day 1 of 10, 5% spent: on pace.
        a = burn_assessment(budget=100, spent=5, period_start=0,
                            period_end=10, now=1)
        self.assertEqual(a["level"], "normal")
        # Day 1 of 10, 25% spent: burn ratio 2.5.
        a = burn_assessment(budget=100, spent=25, period_start=0,
                            period_end=10, now=1)
        self.assertEqual(a["level"], "throttle")
        self.assertTrue(a["batch_only"])
        self.assertTrue(a["exhausts_before_period_end"])
        self.assertAlmostEqual(a["projected_exhaustion"], 4.0)
        # Budget gone: halt regardless of pace.
        a = burn_assessment(budget=100, spent=100, period_start=0,
                            period_end=10, now=9)
        self.assertEqual(a["level"], "halt")

    def test_gate_defers_low_priority_caps_tier(self):
        a = burn_assessment(budget=100, spent=25, period_start=0,
                            period_end=10, now=1)   # throttle
        self.assertFalse(throttle_gate(a, priority=0)["allowed"])
        g = throttle_gate(a, priority=2, tier="frontier")
        self.assertTrue(g["allowed"])
        self.assertEqual(g["tier"], "medium")
        self.assertTrue(g["tier_capped"])

    def test_hysteresis_prevents_flapping(self):
        t = BurnThrottle(budget=100, period_start=0, period_end=1000,
                         cooldown_seconds=100)
        # Burn ratio 2.5 at t=100 -> throttle.
        self.assertEqual(t.update(spent=25, now=100)["level"], "throttle")
        # Ratio eases to ~1.9 (below entry 2.0 but within hysteresis):
        # level holds instead of flapping back.
        held = t.update(spent=28.5, now=150)
        self.assertEqual(held["level"], "throttle")
        # Ratio well below entry minus hysteresis, cooldown passed.
        released = t.update(spent=30, now=400)
        self.assertEqual(released["level"], "normal")

    def test_escalation_is_immediate(self):
        t = BurnThrottle(budget=100, period_start=0, period_end=1000)
        self.assertEqual(t.update(spent=1, now=100)["level"], "normal")
        self.assertEqual(t.update(spent=95, now=101)["level"], "severe")


class ControllerTest(unittest.TestCase):
    def setUp(self):
        self.cache = ContentCache(ttl_seconds=3600)
        self.book = BudgetBook()
        self.book.set_budget("executor", "drafting", cap_tokens=20000)
        self.ctl = CostController(cache=self.cache,
                                  budget_book=self.book)

    def test_cache_first_spends_nothing(self):
        self.cache.put(("p",), "cached answer", now=0, tokens_saved=900)
        plan = self.ctl.plan_call(prompt="p", layer="drafting", now=10,
                                  cache_parts=("p",))
        self.assertEqual(plan["action"], "serve_from_cache")
        self.assertEqual(plan["estimated_cost"], 0.0)

    def test_call_then_complete_books_and_caches(self):
        plan = self.ctl.plan_call(prompt="hello world", layer="drafting",
                                  complexity=0.2, now=0,
                                  cache_parts=("hello world",))
        self.assertEqual((plan["action"], plan["tier"]), ("call", "small"))
        done = self.ctl.complete_call(plan, layer="drafting",
                                      actual_tokens=800, actual_cost=0.01,
                                      cache_parts=("hello world",),
                                      value="hi", now=5)
        self.assertTrue(done["recorded"] and done["cached"])
        again = self.ctl.plan_call(prompt="hello world", layer="drafting",
                                   now=6, cache_parts=("hello world",))
        self.assertEqual(again["action"], "serve_from_cache")

    def test_budget_denial_spends_nothing(self):
        plan = self.ctl.plan_call(prompt="x", layer="drafting",
                                  est_input_tokens=50000, now=0)
        self.assertEqual(plan["action"], "deny")
        self.assertEqual(self.book.remaining(
            "executor", "drafting")["used_tokens"], 0)

    def test_throttle_defers_low_priority(self):
        throttle = BurnThrottle(budget=100, period_start=0,
                                period_end=1000)
        ctl = CostController(throttle=throttle)
        plan = ctl.plan_call(prompt="x", complexity=0.2, priority=0,
                             spent_so_far=25, now=100)  # throttle level
        self.assertEqual(plan["action"], "defer")
        plan = ctl.plan_call(prompt="x", complexity=0.9, priority=3,
                             spent_so_far=25, now=100)
        self.assertEqual(plan["action"], "call")
        self.assertEqual(plan["tier"], "medium")   # capped from frontier
        self.assertTrue(plan["batch_only"])


if __name__ == "__main__":
    unittest.main()
