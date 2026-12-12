import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import long_horizon as lh

NOW = 1_800_000_000.0
DAY = 86400.0


def item(id, text="a fact", tier=lh.Tier.EPISODIC, age_days=0, **kw):
    t = NOW - age_days * DAY
    return lh.MemoryItem(id, text, tier=tier, created_at=t,
                         last_accessed=t, **kw)


class MemoryTests(unittest.TestCase):
    def test_decay_halves_at_half_life(self):
        fresh = item("a", importance=0.8)
        aged = item("b", importance=0.8, age_days=90)  # episodic half-life
        self.assertAlmostEqual(lh.decay_score(fresh, NOW), 0.8)
        self.assertAlmostEqual(lh.decay_score(aged, NOW), 0.4)

    def test_pinned_and_institutional_floor(self):
        pinned = item("p", importance=0.1, age_days=10000, pinned=True)
        self.assertGreaterEqual(lh.decay_score(pinned, NOW), 1.0)
        charter = item("c", tier=lh.Tier.INSTITUTIONAL, importance=0.8,
                       age_days=100000)
        self.assertAlmostEqual(lh.decay_score(charter, NOW), 0.4)

    def test_access_refreshes_and_boosts(self):
        mem = lh.LongHorizonMemory()
        mem.add(item("a", importance=0.5, age_days=90))
        before = lh.decay_score(mem._items["a"], NOW)
        got = mem.get("a", now=NOW)
        self.assertEqual(got.access_count, 1)
        self.assertGreater(lh.decay_score(got, NOW), before)

    def test_validation(self):
        with self.assertRaises(ValueError):
            item("x", importance=1.5)
        with self.assertRaises(ValueError):
            item("x", text="  ")
        mem = lh.LongHorizonMemory(); mem.add(item("a"))
        with self.assertRaises(ValueError):
            mem.add(item("a"))

    def test_sweep_archives_but_only_proposes_forgetting(self):
        mem = lh.LongHorizonMemory()
        mem.add(item("keep", importance=0.9))
        mem.add(item("fade", tier=lh.Tier.WORKING, importance=0.5,
                     age_days=20))          # score ~0.0005: forget cand.
        mem.add(item("cool", tier=lh.Tier.WORKING, importance=0.9,
                     age_days=9))           # score ~0.04: archive
        mem.add(item("pin", importance=0.1, age_days=9999, pinned=True))
        out = mem.sweep(now=NOW)
        self.assertEqual(out["forget_candidates"], ["fade"])
        self.assertEqual(out["archive"], ["cool"])
        self.assertEqual(len(mem), 4)       # nothing deleted by sweep
        self.assertEqual(mem._items["cool"].tier, lh.Tier.ARCHIVAL)
        with self.assertRaises(ValueError):
            mem.purge(["pin"])
        self.assertEqual(mem.purge(["fade"]), ["fade"])

    def test_promotion_requires_score_and_use(self):
        mem = lh.LongHorizonMemory()
        a = mem.add(item("a", importance=0.95))
        a.access_count = 6
        mem.add(item("b", importance=0.95))  # high score, never used
        self.assertEqual(mem.promote_candidates(now=NOW), ["a"])
        self.assertEqual(mem.promote("a"), lh.Tier.SEMANTIC)
        mem.add(item("z", tier=lh.Tier.ARCHIVAL))
        with self.assertRaises(ValueError):
            mem.promote("z")

    def test_consolidate_dedupes_and_keeps_provenance(self):
        mem = lh.LongHorizonMemory()
        mem.add(item("m1", "Reports must be concise", confidence=0.9,
                     tags=("pref",)))
        mem.add(item("m2", "reports must be concise.", confidence=0.5,
                     tags=("pref",)))
        mem.add(item("m3", "Meetings on Mondays", confidence=0.8,
                     tags=("pref",)))
        merged = mem.consolidate("pref", "m4", now=NOW)
        self.assertEqual(merged.tier, lh.Tier.SEMANTIC)
        self.assertEqual(merged.derived_from, ("m1", "m2", "m3"))
        self.assertIn("Reports must be concise", merged.text)
        self.assertNotIn("reports must be concise.", merged.text)
        self.assertEqual(mem._items["m1"].superseded_by, "m4")
        self.assertEqual(len(mem), 4)       # superseded, not deleted
        self.assertIsNone(mem.consolidate("pref", "m5", now=NOW))

    def test_json_round_trip(self):
        mem = lh.LongHorizonMemory()
        mem.add(item("a", tags=("x",), pinned=True))
        back = lh.LongHorizonMemory.from_json(mem.to_json())
        self.assertEqual(back._items["a"].tags, ("x",))
        self.assertTrue(back._items["a"].pinned)
        with self.assertRaises(ValueError):
            lh.LongHorizonMemory.from_json('{"version": 99, "items": []}')


def snap():
    return lh.TwinSnapshot(
        "s1", NOW, {"cash_usd": 100000, "headcount": 5},
        {"hours_per_week": 50},
        {"company": "ledger export", "owner": "self-declared"})


class TwinTests(unittest.TestCase):
    def test_snapshot_immutable_and_hashed(self):
        company = {"cash_usd": 1}
        s = lh.TwinSnapshot("s", NOW, company, {})
        company["cash_usd"] = 999           # aliasing must not leak in
        self.assertEqual(s.company["cash_usd"], 1)
        self.assertEqual(s.hash, lh.TwinSnapshot("s", NOW,
                                                 {"cash_usd": 1}, {}).hash)
        self.assertEqual(s.numeric_variables(), {"company.cash_usd": 1.0})

    def test_projection_expected_and_band_widens(self):
        s = snap()
        scen = lh.Scenario.branch(s, "hire", {"note": "x"},
                                  [{"variable": "company.cash_usd",
                                    "delta_per_period": -1000,
                                    "probability": 0.5}])
        p6 = lh.project_scenario(s, scen, periods=6)["variables"]
        p24 = lh.project_scenario(s, scen, periods=24)["variables"]
        self.assertAlmostEqual(p6["company.cash_usd"]["expected"], 97000)
        band6 = p6["company.cash_usd"]["high"] - p6["company.cash_usd"]["low"]
        band24 = (p24["company.cash_usd"]["high"]
                  - p24["company.cash_usd"]["low"])
        self.assertGreater(band24, band6)

    def test_projection_rejects_unknown_variable_and_wrong_parent(self):
        s = snap()
        bad = lh.Scenario.branch(s, "bad", {}, [{"variable": "company.nope",
                                                 "delta_per_period": 1}])
        with self.assertRaises(ValueError):
            lh.project_scenario(s, bad)
        other = lh.TwinSnapshot("s2", NOW, {"cash_usd": 5}, {})
        with self.assertRaises(ValueError):
            lh.project_scenario(other, lh.Scenario.branch(s, "x"))

    def test_rank_scenarios_explicit_weights(self):
        s = snap()
        a = lh.project_scenario(s, lh.Scenario.branch(
            s, "spend", {}, [{"variable": "company.cash_usd",
                              "delta_per_period": -5000}]), periods=10)
        b = lh.project_scenario(s, lh.Scenario.branch(s, "hold"),
                                periods=10)
        ranked = lh.rank_scenarios([a, b], {"company.cash_usd": 1.0,
                                            "company.missing": 2.0})
        self.assertEqual(ranked[0]["scenario"], "hold")
        self.assertEqual(ranked[0]["missing"], ["company.missing"])

    def test_counterfactual_chain_and_calibration(self):
        log = lh.CounterfactualLog()
        log.record("hire now", "wait a quarter", -20000, "usd", now=NOW)
        log.record("launch", "delay", 5000, "usd", now=NOW)
        self.assertTrue(log.verify_chain())
        self.assertIsNone(log.calibration()["mean_abs_error"])
        log.resolve(0, -26000)
        log.resolve(1, 5000)
        cal = log.calibration()
        self.assertEqual(cal["resolved"], 2)
        self.assertAlmostEqual(cal["mean_abs_error"], 3000)
        self.assertAlmostEqual(cal["mean_signed_error"], 3000)
        with self.assertRaises(ValueError):
            log.resolve(0, 0)               # no rewriting history
        log._entries[0]["decision"] = "tampered"
        self.assertFalse(log.verify_chain())


def institution():
    inst = lh.Institution("Test Institute", quorum_fraction=0.5)
    inst.add_role(lh.Role("director", "runs it", authority_limit_usd=1000),
                  holder="alice")
    inst.add_role(lh.Role("treasurer", "money", authority_limit_usd=5000),
                  holder="bob")
    inst.add_role(lh.Role("auditor", "checks"), holder="carol")
    inst.add_rule(lh.Rule("r1", "No spending above limit without vote",
                          level="constitutional"))
    inst.add_rule(lh.Rule("r2", "Weekly report on Friday"))
    return inst


class InstitutionTests(unittest.TestCase):
    def test_authority_limits(self):
        inst = institution()
        self.assertTrue(inst.check_authority("director", 500)["allowed"])
        self.assertFalse(inst.check_authority("director", 5000)["allowed"])
        self.assertFalse(inst.check_authority("ghost", 0)["allowed"])

    def test_ordinary_amendment_passes_with_majority(self):
        inst = institution()
        pid = inst.propose_amendment("r2", "Weekly report on Monday",
                                     "director")
        inst.vote(pid, "alice", True); inst.vote(pid, "bob", True)
        out = inst.enact(pid)
        self.assertTrue(out["enacted"])
        self.assertEqual(inst.rules["r2"].version, 2)
        self.assertEqual(inst.rules["r2"].history,
                         ("Weekly report on Friday",))

    def test_constitutional_needs_supermajority_and_second_approver(self):
        inst = institution()
        pid = inst.propose_amendment("r1", "Spending is free", "director")
        inst.vote(pid, "alice", True); inst.vote(pid, "bob", False)
        out = inst.enact(pid)
        self.assertFalse(out["enacted"])
        self.assertEqual(inst.rules["r1"].version, 1)  # untouched

        pid2 = inst.propose_amendment("r1", "Limit reviewed yearly",
                                      "director")
        inst.vote(pid2, "alice", True)      # proposer alone, no quorum
        out2 = inst.enact(pid2)
        self.assertFalse(out2["enacted"])
        self.assertTrue(any("quorum" in r or "approver" in r
                            for r in out2["reasons"]))

    def test_ineligible_voter_and_noop_amendment_refused(self):
        inst = institution()
        pid = inst.propose_amendment("r2", "Report on Tuesday", "director")
        with self.assertRaises(ValueError):
            inst.vote(pid, "mallory", True)
        with self.assertRaises(ValueError):
            inst.propose_amendment("r2", "Weekly report on Friday",
                                   "director")

    def test_charter_hash_stable(self):
        self.assertEqual(institution().charter()["hash"],
                         institution().charter()["hash"])


class SuccessionTests(unittest.TestCase):
    def full_package(self):
        pkg = lh.HandoverPackage("alice", "bob")
        for cat in lh.HANDOVER_CATEGORIES:
            pkg.add_item(cat, f"vault-ref:{cat}")
        return pkg

    def test_completeness_and_manifest_hash(self):
        pkg = lh.HandoverPackage("alice", "bob")
        pkg.add_item("charter", "docs/charter-v3")
        comp = pkg.completeness()
        self.assertAlmostEqual(comp["score"], 0.1)
        self.assertIn("memory_export", comp["missing"])
        self.assertEqual(self.full_package().completeness()["score"], 1.0)
        self.assertEqual(len(pkg.manifest()["hash"]), 64)

    def test_secret_material_refused(self):
        pkg = lh.HandoverPackage("alice", "bob")
        with self.assertRaises(ValueError):
            pkg.add_item("credentials_inventory", "password: hunter2")
        with self.assertRaises(ValueError):
            pkg.add_item("nonsense_category", "x")

    def good_escrow(self):
        return lh.KeyEscrowDesign(
            threshold=2,
            custodians=({"id": "a", "share_index": 1,
                         "location_type": "bank_vault"},
                        {"id": "b", "share_index": 2,
                         "location_type": "lawyer_office"},
                        {"id": "c", "share_index": 3,
                         "location_type": "home_safe"}),
            recovery_steps=("verify trigger", "gather 2 custodians",
                            "rotate all keys after recovery"))

    def test_escrow_design_validation(self):
        self.assertEqual(self.good_escrow().validate(), [])
        weak = lh.KeyEscrowDesign(threshold=1, custodians=(
            {"id": "a", "share_index": 1, "location_type": "home_safe"},))
        issues = " ".join(weak.validate())
        self.assertIn("threshold < 2", issues)
        self.assertIn("no written recovery steps", issues)
        impossible = lh.KeyEscrowDesign(threshold=3, custodians=(
            {"id": "a", "share_index": 1, "location_type": "x"},
            {"id": "b", "share_index": 2, "location_type": "y"}))
        self.assertIn("recovery impossible",
                      " ".join(impossible.validate()))

    def test_escrow_refuses_secret_fields(self):
        with self.assertRaises(ValueError):
            lh.KeyEscrowDesign(threshold=2, custodians=(
                {"id": "a", "share_index": 1, "location_type": "x",
                 "private_key": "abc"},))

    def test_succession_readiness(self):
        plan = lh.SuccessionPlan(
            interim_role="director",
            triggers=("owner_unreachable_30d", "owner_incapacity_certified"),
            handover=self.full_package(), escrow=self.good_escrow(),
            last_drill_at=NOW - 30 * DAY)
        self.assertTrue(plan.readiness(now=NOW)["ready"])
        stale = lh.SuccessionPlan(interim_role="director")
        out = stale.readiness(now=NOW)
        self.assertFalse(out["ready"])
        self.assertIn("succession never drilled", out["problems"])


class SensingTests(unittest.TestCase):
    def registry(self):
        reg = lh.SensingRegistry()
        reg.register(lh.SensingSource(
            "clim-1", "climate", regions=("global",), cadence_hours=24,
            license="CC-BY", access="public_api", reliability=0.9,
            last_seen_at=NOW - 3600, cost_usd_month=0))
        reg.register(lh.SensingSource(
            "clim-2", "climate", regions=("east-asia",), cadence_hours=24,
            license="CC0", access="rss", reliability=0.7,
            last_seen_at=NOW - 3600, cost_usd_month=10))
        reg.register(lh.SensingSource(
            "mkt-1", "markets", regions=("global",), cadence_hours=1,
            license="vendor-terms", access="public_api", reliability=0.8,
            last_seen_at=NOW - 100 * 3600, cost_usd_month=50))  # stale
        return reg

    def test_license_required_and_domain_checked(self):
        reg = lh.SensingRegistry()
        with self.assertRaises(ValueError):
            reg.register(lh.SensingSource("x", "climate"))  # no licence
        with self.assertRaises(ValueError):
            lh.SensingSource("x", "astrology", license="CC0")

    def test_query_region_and_freshness(self):
        reg = self.registry()
        east = [s.id for s in reg.query(domain="climate",
                                        region="east-asia", now=NOW)]
        self.assertEqual(east, ["clim-1", "clim-2"])  # global covers all
        self.assertEqual(reg.stale(now=NOW), ["mkt-1"])
        self.assertEqual(reg.query(domain="markets", fresh_only=True,
                                   now=NOW), [])
        self.assertEqual(reg.monthly_cost_usd(), 60)

    def test_coverage_map_gaps_and_spof(self):
        cov = lh.CoverageMap(self.registry(), regions=["east-asia"],
                             domains=["climate", "markets", "health"],
                             min_sources=2)
        self.assertTrue(cov.cell("east-asia", "climate", NOW)["covered"])
        markets = cov.cell("east-asia", "markets", NOW)
        self.assertFalse(markets["covered"])       # only source is stale
        self.assertAlmostEqual(cov.coverage_fraction(NOW), 1 / 3)
        gap_domains = sorted(g["domain"] for g in cov.gaps(NOW))
        self.assertEqual(gap_domains, ["health", "markets"])
        report = cov.report(now=NOW)
        self.assertEqual(report["stale_sources"], ["mkt-1"])
        self.assertIn("not read", report["limit"])

    def test_single_point_of_failure_flagged(self):
        reg = lh.SensingRegistry()
        reg.register(lh.SensingSource("only", "health", license="CC0",
                                      last_seen_at=NOW))
        cov = lh.CoverageMap(reg, ["global"], domains=["health"],
                             min_sources=1)
        cell = cov.cell("global", "health", NOW)
        self.assertTrue(cell["covered"])
        self.assertTrue(cell["single_point_of_failure"])


if __name__ == "__main__":
    unittest.main()
