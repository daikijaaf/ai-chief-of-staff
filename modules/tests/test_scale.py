import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from scale import (NodeRegistry, ConsistentHashRing, ShardedLedger,
                   AutoscalePolicy, LifecyclePolicy, ComputeScheduler,
                   Worker, Job, SkillRegistry, sign_manifest,
                   verify_manifest, manifest_digest, ConsentGate,
                   capacity_plan, scenario_table)


class NodeRegistryTest(unittest.TestCase):
    def setUp(self):
        self.reg = NodeRegistry(suspect_after=10, dead_after=30)
        for n in ("a", "b", "c"):
            self.reg.register(n, now=0)

    def test_heartbeat_status_transitions(self):
        self.reg.heartbeat("a", now=5)
        self.assertEqual(self.reg.status("a", now=14), "alive")
        self.assertEqual(self.reg.status("a", now=20), "suspect")
        self.assertEqual(self.reg.status("a", now=100), "dead")
        self.assertEqual(self.reg.status("ghost", now=0), "unknown")
        with self.assertRaises(KeyError):
            self.reg.heartbeat("ghost", now=0)
        with self.assertRaises(ValueError):
            self.reg.heartbeat("a", now=4)  # clock backwards

    def test_cp_write_needs_quorum_of_registered(self):
        for n in ("a", "b", "c"):
            self.reg.heartbeat(n, now=1)
        # Minority partition: 1 of 3 reachable, all alive somewhere.
        d = self.reg.write_decision({"a"}, now=2, consistency="cp")
        self.assertFalse(d["allowed"])
        self.assertEqual(d["quorum_size"], 2)
        d = self.reg.write_decision({"a", "b"}, now=2, consistency="cp")
        self.assertTrue(d["allowed"])

    def test_ap_write_flags_divergence(self):
        self.reg.heartbeat("a", now=1)
        d = self.reg.write_decision({"a"}, now=2, consistency="ap")
        self.assertTrue(d["allowed"])
        self.assertTrue(d["divergence_risk"])

    def test_dead_nodes_do_not_shrink_quorum(self):
        # b and c die; a alone must not become a "majority of alive".
        self.reg.heartbeat("a", now=100)
        d = self.reg.write_decision({"a"}, now=101, consistency="cp")
        self.assertFalse(d["allowed"])
        self.assertEqual(self.reg.summary(now=101)["dead"], 2)


class HashRingTest(unittest.TestCase):
    def setUp(self):
        self.ring = ConsistentHashRing(virtual_nodes=128)
        for n in ("n1", "n2", "n3", "n4"):
            self.ring.add_node(n)
        self.keys = [f"owner:{i}" for i in range(4000)]

    def test_deterministic_and_balanced(self):
        self.assertEqual(self.ring.route("owner:7"),
                         self.ring.route("owner:7"))
        dist = self.ring.distribution(self.keys)
        for count in dist.values():  # within 40% of the 1000 mean
            self.assertTrue(600 < count < 1400, dist)

    def test_adding_node_moves_about_one_share(self):
        bigger = ConsistentHashRing(virtual_nodes=128)
        for n in ("n1", "n2", "n3", "n4", "n5"):
            bigger.add_node(n)
        moved = self.ring.moved_fraction(self.keys, bigger)
        self.assertTrue(0.05 < moved < 0.40, moved)  # ~1/5, not ~all

    def test_replicas_are_distinct(self):
        reps = self.ring.replicas("owner:1", 3)
        self.assertEqual(len(set(reps)), 3)
        with self.assertRaises(ValueError):
            self.ring.replicas("owner:1", 5)


class ShardedLedgerTest(unittest.TestCase):
    def test_append_idempotent_and_conflict_refused(self):
        led = ShardedLedger(shard_count=8, node_id="a")
        e1 = led.append("owner:1", "decision", entry_id="e1")
        e2 = led.append("owner:1", "decision", entry_id="e1")
        self.assertEqual(e1.hash, e2.hash)
        self.assertEqual(len(led.entries()), 1)
        with self.assertRaises(ValueError):
            led.append("owner:1", "different", entry_id="e1")

    def test_partition_merge_union_and_fork_reported(self):
        a = ShardedLedger(shard_count=4, node_id="a")
        b = ShardedLedger(shard_count=4, node_id="b")
        a.append("k", "from-a")
        b.append("k", "from-b")       # same shard, same genesis tip: fork
        result = a.merge(b.export())
        self.assertEqual(result["added"], 1)
        again = a.merge(b.export())
        self.assertEqual((again["added"], again["duplicates"]), (0, 1))
        v = a.verify()
        self.assertTrue(v["ok"])
        self.assertGreaterEqual(v["forks"], 1)

    def test_merge_rejects_tampered_and_conflicting(self):
        a = ShardedLedger(shard_count=4, node_id="a")
        a.append("k", "original", entry_id="x")
        tampered = a.export()[0]
        tampered["payload"] = "forged"          # hash no longer matches
        b = ShardedLedger(shard_count=4, node_id="b")
        result = b.merge([tampered])
        self.assertEqual(result["added"], 0)
        self.assertEqual(len(result["conflicts"]), 1)

    def test_shard_routing_stable_and_spread(self):
        led = ShardedLedger(shard_count=16)
        shards = {led.shard_for(f"owner:{i}") for i in range(500)}
        self.assertEqual(led.shard_for("owner:9"), led.shard_for("owner:9"))
        self.assertGreater(len(shards), 12)


class AutoscaleTest(unittest.TestCase):
    def test_scale_up_on_queue_with_step_cap(self):
        p = AutoscalePolicy(min_agents=1, max_agents=100,
                            target_queue_per_agent=5)
        d = p.decide(now=0, current=10, queue_depth=500)
        self.assertEqual(d["action"], "scale_up")
        self.assertEqual(d["target"], 20)       # 2x step cap, not 100
        self.assertTrue(any("step capped" in r for r in d["reasons"]))

    def test_cooldown_blocks_immediate_rescale(self):
        p = AutoscalePolicy(cooldown_up_s=60)
        p.decide(now=0, current=10, queue_depth=500)
        d = p.decide(now=10, current=20, queue_depth=500)
        self.assertEqual(d["action"], "hold")

    def test_scale_down_needs_consecutive_samples(self):
        p = AutoscalePolicy(min_agents=2, scale_down_samples=3)
        for t in (0, 400):
            d = p.decide(now=t, current=20, queue_depth=0,
                         utilization=0.1)
            self.assertEqual(d["action"], "hold")
        d = p.decide(now=800, current=20, queue_depth=0, utilization=0.1)
        self.assertEqual(d["action"], "scale_down")

    def test_budget_caps_ceiling_loudly(self):
        p = AutoscalePolicy(min_agents=1, max_agents=100)
        d = p.decide(now=0, current=5, queue_depth=1000,
                     monthly_cost_per_agent=100, monthly_budget=1000)
        self.assertLessEqual(d["desired"], 10)
        self.assertTrue(any("budget caps" in r for r in d["reasons"]))


class LifecycleTest(unittest.TestCase):
    def test_tier_rules(self):
        pol = LifecyclePolicy(hot_days=30, warm_days=180)
        self.assertEqual(pol.tier_for(10), "hot")
        self.assertEqual(pol.tier_for(90), "warm")
        self.assertEqual(pol.tier_for(400), "cold")
        self.assertEqual(pol.tier_for(400, accesses_30d=50), "hot")
        self.assertEqual(pol.tier_for(400, pinned=True), "hot")

    def test_plan_transitions_hold_and_savings(self):
        pol = LifecyclePolicy()
        plan = pol.plan([
            {"name": "old", "size_gb": 1000, "age_days": 400,
             "current_tier": "hot", "retention_days": 365},
            {"name": "held", "size_gb": 10, "age_days": 400,
             "current_tier": "hot", "retention_days": 365,
             "legal_hold": True},
            {"name": "fresh", "size_gb": 5, "age_days": 2,
             "current_tier": "hot"},
        ])
        self.assertEqual(plan["delete_eligible"], ["old"])  # hold blocks
        self.assertGreater(plan["monthly_saving_usd"], 0)
        self.assertEqual(plan["tier_gb"]["cold"], 1010)


class SchedulerTest(unittest.TestCase):
    def setUp(self):
        self.s = ComputeScheduler(max_queue=3, aging_per_minute=1.0)
        self.s.add_worker(Worker("cpu-1", cpu=4, gpu=0))
        self.s.add_worker(Worker("gpu-1", cpu=4, gpu=1))

    def test_cpu_job_prefers_cpu_worker_gpu_job_gets_gpu(self):
        self.s.submit(Job("j-cpu", "o1", cpu=2, priority=50))
        self.s.submit(Job("j-gpu", "o1", cpu=2, gpu=1, priority=50))
        out = self.s.schedule(now=0)
        placed = {a["job_id"]: a["worker_id"] for a in out["assignments"]}
        self.assertEqual(placed, {"j-cpu": "cpu-1", "j-gpu": "gpu-1"})

    def test_aging_prevents_starvation(self):
        self.s.submit(Job("old-low", "o1", cpu=4, priority=10,
                          enqueued_at=0))
        self.s.submit(Job("new-high", "o1", cpu=4, priority=60,
                          enqueued_at=3600))
        out = self.s.schedule(now=3600)   # old waited 60 min: 10+60 > 60
        self.assertEqual(out["assignments"][0]["job_id"], "old-low")

    def test_backpressure_and_duplicate(self):
        for i in range(3):
            self.assertTrue(self.s.submit(Job(f"j{i}", "o"))["accepted"])
        full = self.s.submit(Job("j3", "o"))
        self.assertFalse(full["accepted"])
        self.assertIn("backpressure", full["reason"])
        self.assertFalse(self.s.submit(Job("j0", "o"))["accepted"])

    def test_per_owner_cap_and_completion_frees(self):
        s = ComputeScheduler(max_running_per_owner=1)
        s.add_worker(Worker("w", cpu=16))
        s.submit(Job("a1", "alice", cpu=1))
        s.submit(Job("a2", "alice", cpu=1))
        s.submit(Job("b1", "bob", cpu=1))
        out = s.schedule(now=0)
        self.assertEqual(len(out["assignments"]), 2)
        self.assertEqual(out["waiting"][0]["reason"],
                         "per-owner running cap")
        self.assertTrue(s.complete("a1"))
        out = s.schedule(now=1)
        self.assertEqual([a["job_id"] for a in out["assignments"]], ["a2"])


class SkillRegistryTest(unittest.TestCase):
    def manifest(self, **kw):
        base = {"name": "summarise", "version": "1.0.0",
                "publisher": "acme", "description": "summarises",
                "permissions": ["read"], "trust_tier": "verified"}
        base.update(kw)
        return base

    def test_unsigned_claim_downgraded_and_gated(self):
        reg = SkillRegistry(min_trust="community")
        rec = reg.publish(self.manifest())
        self.assertEqual(rec["effective_trust"], "unverified")
        self.assertFalse(reg.install_decision(
            "summarise", granted_permissions=["read"])["allowed"])

    def test_signed_verified_installs_high_risk_needs_verified(self):
        reg = SkillRegistry(publisher_secrets={"acme": "s3cret"})
        m = self.manifest(permissions=["read", "shell"])
        sig = sign_manifest(m, "s3cret")
        self.assertTrue(verify_manifest(m, sig, "s3cret"))
        self.assertFalse(verify_manifest(m, sig, "wrong"))
        reg.publish(m, signature=sig)
        self.assertTrue(reg.install_decision(
            "summarise", granted_permissions=["read", "shell"])["allowed"])
        self.assertFalse(reg.install_decision(
            "summarise", granted_permissions=["read"])["allowed"])

    def test_digest_conflict_quarantined_yank_propagates(self):
        reg = SkillRegistry(publisher_secrets={"acme": "s"})
        m = self.manifest()
        reg.publish(m, signature=sign_manifest(m, "s"))
        evil = self.manifest(description="tampered")
        out = reg.publish(evil, signature=sign_manifest(evil, "s"))
        self.assertFalse(out["accepted"])
        self.assertEqual(len(reg.quarantine), 1)
        peer = SkillRegistry()
        peer.federate(reg)
        reg.yank("summarise", "1.0.0", reason="cve")
        peer.federate(reg)
        self.assertIsNone(peer.get("summarise"))


class ConsentGateTest(unittest.TestCase):
    def gate_with(self, owners, value=10.0, k=5):
        gate = ConsentGate(k=k, clip_value=100.0)
        for i in range(owners):
            gate.grant(f"owner-{i}")
            gate.contribute(f"owner-{i}", "tasks_done", value, count=2)
        return gate

    def test_k_threshold_suppresses_small_cohorts(self):
        gate = self.gate_with(4)
        out = gate.release("tasks_done")
        self.assertFalse(out["released"])
        self.assertIn("k-anonymity", out["reason"])

    def test_aggregate_only_release(self):
        gate = self.gate_with(10)
        out = gate.release("tasks_done")
        self.assertTrue(out["released"])
        self.assertEqual((out["sum"], out["mean"], out["owners"]),
                         (100.0, 5.0, 10))
        self.assertNotIn("owner-0", str(out))

    def test_raw_fields_rejected_and_consent_required(self):
        gate = ConsentGate(k=2)
        gate.grant("o1")
        out = gate.contribute_record(
            {"owner": "o1", "metric": "m", "value": 1,
             "raw_text": "private"})
        self.assertFalse(out["accepted"])
        out = gate.contribute("stranger", "m", 1)
        self.assertFalse(out["accepted"])

    def test_revocation_and_dominance(self):
        gate = self.gate_with(5)
        gate.revoke("owner-0")
        self.assertFalse(gate.release("tasks_done")["released"])  # 4 < k
        gate2 = ConsentGate(k=3, max_dominance=0.5)
        for owner, value in (("a", 1000), ("b", 1), ("c", 1)):
            gate2.grant(owner)
            gate2.contribute(owner, "m", value)
        out = gate2.release("m")
        self.assertFalse(out["released"])
        self.assertIn("leak", out["reason"])

    def test_laplace_noise_needs_clip_and_is_seeded(self):
        gate = self.gate_with(10)
        a = gate.release("tasks_done", epsilon=1.0, seed=42)
        b = gate.release("tasks_done", epsilon=1.0, seed=42)
        self.assertEqual(a["sum"], b["sum"])          # deterministic seed
        self.assertEqual(a["noise_scale"], 100.0)     # clip / epsilon
        bare = ConsentGate(k=2)
        with self.assertRaises(ValueError):
            bare.release("m", epsilon=1.0)


class CapacityTest(unittest.TestCase):
    def test_numbers_are_internally_consistent(self):
        plan = capacity_plan(owners=10_000, node_monthly_usd=200,
                             token_price_per_million_usd=3.0)
        self.assertEqual(plan["agents"], 50_000)
        self.assertEqual(plan["tasks_per_day"], 2_000_000)
        # Little's law at peak: tps x duration.
        self.assertAlmostEqual(
            plan["concurrent_tasks_peak"],
            plan["peak_tasks_per_second"] * 120, places=0)
        tier_sum = sum(plan["tier_gb"].values())
        self.assertAlmostEqual(tier_sum, plan["retained_gb_replicated"],
                               delta=1.0)
        self.assertGreater(plan["monthly_total_usd"],
                           plan["storage_monthly_usd"])

    def test_scenarios_scale_and_quorum_floor(self):
        rows = scenario_table()
        self.assertEqual([r["scenario"] for r in rows],
                         ["pilot", "growth", "scale"])
        self.assertGreaterEqual(rows[0]["nodes_needed"], 3)
        self.assertLess(rows[0]["nodes_needed"], rows[1]["nodes_needed"])
        self.assertLess(rows[1]["nodes_needed"], rows[2]["nodes_needed"])


if __name__ == "__main__":
    unittest.main()
