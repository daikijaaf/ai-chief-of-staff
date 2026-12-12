import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from chief import core
from chief.cli import run_demo
from chief.core import Register, RuleExtractor, FakeExtractor, Extracted, parse_dt

T0 = parse_dt("2026-01-12")
T1 = parse_dt("2026-02-01")


class ChiefTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = str(Path(self.tmp.name) / "test.db")
        self.reg = Register(self.db)

    def tearDown(self):
        self.reg.close()
        self.tmp.cleanup()

    # register CRUD
    def test_add_and_list(self):
        item_id, merged = self.reg.add_item("action", "Draft plan", owner="OwnerA",
                                            due="2026-01-20", now=T0)
        self.assertFalse(merged)
        items = self.reg.list_items(kind="action")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["id"], item_id)

    def test_missing_source_ts_flagged_not_invented(self):
        item_id, _ = self.reg.add_item("gap", "No source date", now=T0)
        item = self.reg.get(item_id)
        self.assertIsNone(item["source_ts"])
        self.assertTrue(json.loads(item["meta"])["unmeasured_source"])
        # A later merge carrying the real source date backfills it.
        self.reg.add_item("gap", "No source date", source_ref="chat@1",
                          source_ts="2026-01-10", now=T0)
        self.assertEqual(self.reg.get(item_id)["source_ts"], "2026-01-10")

    def test_unknown_kind_rejected(self):
        with self.assertRaises(ValueError):
            self.reg.add_item("nonsense", "X", now=T0)

    def test_update_and_close(self):
        item_id, _ = self.reg.add_item("action", "Draft plan", now=T0)
        self.reg.update_item(item_id, status="blocked", blocker="waiting", now=T0)
        self.assertEqual(self.reg.get(item_id)["status"], "blocked")
        self.reg.close_item(item_id, now=T1)
        self.assertEqual(self.reg.get(item_id)["status"], "done")
        self.assertIsNotNone(self.reg.get(item_id)["closed_at"])

    def test_dedup_merge(self):
        first, _ = self.reg.add_item("action", "Draft pilot plan", owner="OwnerA",
                                     due="2026-01-20", source_ref="meeting@1", now=T0)
        second, merged = self.reg.add_item("action", "Draft pilot plan", owner="OwnerA",
                                           due="2026-01-20", source_ref="chat@2", now=T0)
        self.assertTrue(merged)
        self.assertEqual(first, second)
        self.assertIn("chat@2", self.reg.get(first)["source_ref"])

    def test_conflict_not_overwritten(self):
        item_id, _ = self.reg.add_item("action", "Draft plan", owner="OwnerA",
                                       due="2026-01-20", now=T0)
        again, merged = self.reg.add_item("action", "Draft plan", owner="OwnerA",
                                          due="2026-01-25", source_ref="chat@9", now=T0)
        self.assertEqual(again, item_id)
        self.assertEqual(self.reg.get(item_id)["due"], "2026-01-20")
        self.assertEqual(len(self.reg.conflicts()), 1)
        self.assertEqual(len(self.reg.list_items()), 1)

    def test_stale_and_blockers(self):
        self.reg.add_item("action", "Old task", now=T0)
        blocked_id, _ = self.reg.add_item("action", "Blocked task", status="blocked",
                                          blocker="vendor", now=T0)
        stale = self.reg.stale_items(threshold_days=7, now=T1)
        self.assertEqual(len(stale), 2)
        aging = self.reg.aging_blockers(now=T1)
        self.assertEqual(aging[0]["id"], blocked_id)
        self.assertEqual(aging[0]["blocked_days"], 20)

    def test_decision_queue(self):
        self.reg.add_item("question", "Who approves?", now=T0)
        self.reg.add_item("action", "Ambiguous task", needs_confirmation=True, now=T0)
        self.reg.add_item("action", "Clear task", owner="OwnerA",
                          due="2026-01-20", now=T0)
        self.assertEqual(len(self.reg.decision_queue(now=T1)), 2)

    # extraction
    def test_extraction_patterns(self):
        text = ("Decision: Launch in March\n"
                "Action: @OwnerA by 2026-01-20: Draft plan\n"
                "TODO: Update checklist (@OwnerB, due 2026-01-28)\n"
                "Action: Book venue\n"
                "Question: Who approves?\n"
                "Risk: Lead time may slip\n"
                "Commitment: @OwnerC will send draft by 2026-01-18\n"
                "Watch: Competitor pricing")
        items = RuleExtractor().extract(text)
        kinds = [i.kind for i in items]
        self.assertEqual(kinds, ["decision", "action", "action", "action",
                                 "question", "risk", "commitment", "watchlist"])
        self.assertEqual(items[1].owner, "OwnerA")
        self.assertEqual(items[1].due, "2026-01-20")
        self.assertTrue(items[3].needs_confirmation)  # never guessed
        self.assertIsNone(items[3].owner)

    def test_fake_extractor_interface(self):
        fake = FakeExtractor([Extracted("action", "Preset", owner="OwnerA",
                                        due="2026-01-20")])
        records = [core.Record("src", "2026-01-12", None, "anything")]
        stats = core.import_records(self.reg, records, extractor=fake, now=T0)
        self.assertEqual(stats["added"], 1)

    def test_import_measures_unextracted_records(self):
        # Abstention must be visible: one marked record, one plain
        # record the rule extractor returns nothing for.
        records = [
            core.Record("src", "2026-01-12", None,
                        "Decision: Go with option A"),
            core.Record("src", "2026-01-12", None,
                        "The meeting moved to a bigger room."),
        ]
        stats = core.import_records(self.reg, records,
                                    extractor=RuleExtractor(), now=T0)
        self.assertEqual(stats["extracted_records"], 1)
        self.assertEqual(stats["unextracted_records"], 1)
        self.assertEqual(stats["extraction_coverage"], 0.5)
        # Re-import: nothing new seen, coverage unmeasured (None).
        again = core.import_records(self.reg, records,
                                    extractor=RuleExtractor(), now=T0)
        self.assertEqual(again["records"], 0)
        self.assertIsNone(again["extraction_coverage"])

    # ingestion exactly-once + watermarks
    def test_import_exactly_once(self):
        path = Path(self.tmp.name) / "chat.json"
        path.write_text(json.dumps({"messages": [
            {"createdDateTime": "2026-01-15T09:00:00",
             "from": {"displayName": "OwnerA"},
             "body": {"content": "Action: @OwnerA by 2026-01-20: Draft plan"}}]}))
        first = core.import_records(self.reg, core.load_records(path), now=T0)
        second = core.import_records(self.reg, core.load_records(path), now=T0)
        self.assertEqual(first["added"], 1)
        self.assertEqual(second["skipped"], 1)
        self.assertEqual(second["extracted"], 0)
        self.assertEqual(self.reg.watermark("chat.json"), "2026-01-15T09:00:00")

    def test_import_text_and_status_update(self):
        path = Path(self.tmp.name) / "meeting.md"
        path.write_text("[2026-01-12 10:00] Meeting\n"
                        "Action: Prepare table (OwnerB, due 2026-01-22)\n"
                        "[2026-01-15 09:00] Update\n"
                        "Done: Prepare table\n")
        stats = core.import_records(self.reg, core.load_records(path), now=T0)
        self.assertEqual(stats["added"], 1)
        self.assertEqual(stats["status_updates"], 1)
        self.assertEqual(self.reg.list_items()[0]["status"], "done")

    def test_generic_json_list(self):
        path = Path(self.tmp.name) / "records.json"
        path.write_text(json.dumps([{"timestamp": "2026-01-12", "author": "OwnerA",
                                     "text": "Decision: Go"}]))
        records = core.load_records(path)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].author, "OwnerA")

    # scheduler / watchdog
    def test_due_jobs_and_run(self):
        schedule = core.load_schedule()
        due = core.due_jobs(self.reg, schedule, now=T0)
        self.assertEqual(len(due), len(schedule["jobs"]))
        results = core.run_due(self.reg, schedule, now=T0, inbox_dir=str(Path(self.tmp.name) / "inbox"))
        self.assertTrue(all(r["status"] == "ok" for r in results))
        self.assertEqual(core.due_jobs(self.reg, schedule, now=T0), [])

    def test_watchdog_reports_never_run(self):
        report = core.watchdog_report(self.reg, core.load_schedule(), now=T0)
        self.assertIn("never run", report)

    def test_failed_job_recorded(self):
        result = core.run_job(self.reg, {"name": "bad", "cadence_hours": 1,
                                         "action": "nope"}, now=T0)
        self.assertEqual(result["status"], "failed")
        self.assertIn("recorded job failures: 1",
                      core.watchdog_report(self.reg, core.load_schedule(), now=T0))

    # market
    def test_market_brief_and_staleness(self):
        core.add_research(self.reg, "Price cut", "So what: respond.\n"
                          "Decision needed: match or hold?",
                          observed_at="2026-01-25", expires_at="2026-03-01", now=T0)
        core.add_research(self.reg, "Old estimate", "",
                          observed_at="2025-06-01", expires_at="2025-12-31", now=T0)
        brief = core.market_brief(self.reg, now=T1)
        self.assertIn("Price cut", brief)
        self.assertIn("match or hold", brief)
        self.assertIn("Old estimate expired", brief)
        self.assertEqual(len(core.stale_research(self.reg, now=T1)), 1)

    def test_screen_score(self):
        result = core.screen_score({"strategic_fit": 5, "market_access": 4,
                                    "capability": 4, "economics": 3,
                                    "risk": 2, "speed": 4})
        self.assertGreater(result["normalized"], 0.5)
        with self.assertRaises(ValueError):
            core.screen_score({"strategic_fit": 9})

    # evolution
    def test_gap_scoring_and_ranking(self):
        core.add_gap(self.reg, "Small gap", 2, 2, 1, 4, now=T0)
        core.add_gap(self.reg, "Big gap", 5, 5, 3, 2, now=T0)
        ranked = core.ranked_gaps(self.reg)
        self.assertEqual(ranked[0]["title"], "Big gap")
        with self.assertRaises(ValueError):
            core.add_gap(self.reg, "Bad", 9, 1, 1, 1, now=T0)

    def test_evolution_review(self):
        core.add_gap(self.reg, "Gap", 3, 3, 3, 3, now=T0)
        core.add_correction(self.reg, "Fix owner naming", now=T0)
        review = core.evolution_review(self.reg, now=T1)
        self.assertIn("Open capability gaps: 1", review)
        self.assertIn("corrections logged: 1", review)

    # metrics / doctor
    def test_metrics(self):
        self.reg.add_item("action", "Task", owner="OwnerA", due="2026-01-20", now=T0)
        result = core.metrics(self.reg, now=T1, expected_titles=["Task", "Missing"])
        self.assertEqual(result["items_total"], 1)
        self.assertEqual(result["extraction"]["recall"], 0.5)
        self.assertIn("ESTIMATE ONLY", result["hours_returned_estimate"]["assumptions"])

    def test_doctor(self):
        checks = core.doctor(self.db)
        self.assertTrue(all(passed for _, passed, _ in checks), checks)

    # demo end to end
    def test_demo(self):
        result = run_demo(db_path=str(Path(self.tmp.name) / "demo.db"))
        self.assertTrue(result["synthetic"])
        self.assertEqual(result["import"]["extracted"], 13)
        self.assertEqual(result["import"]["merged"], 3)
        self.assertEqual(result["import"]["status_updates"], 1)
        self.assertEqual(result["conflicts"], 1)
        self.assertGreater(result["reimport_skipped"], 0)
        self.assertEqual(result["metrics"]["extraction"]["recall"], 1.0)


if __name__ == "__main__":
    unittest.main()


class RelatedWorkFoldInsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.reg = Register(str(Path(self.tmp.name) / "t.db"))

    def tearDown(self):
        self.reg.close()
        self.tmp.cleanup()

    def test_directive_inbox_exactly_once(self):
        inbox = Path(self.tmp.name) / "inbox"
        inbox.mkdir()
        (inbox / "directive.md").write_text(
            "Decision: Pilot scope is two regions\n"
            "Action: @OwnerA by 2026-02-10: Draft pilot charter\n")
        totals = core.process_inbox(self.reg, inbox, now=T0)
        self.assertEqual(totals["files"], 1)
        self.assertEqual(totals["added"], 2)
        self.assertTrue((inbox / "processed" / "directive.md").exists())
        again = core.process_inbox(self.reg, inbox, now=T0)
        self.assertEqual(again["files"], 0)

    def test_anti_polling_guard(self):
        self.assertTrue(core.poll_guard(self.reg, "task-1", max_checks=2, now=T0))
        self.assertTrue(core.poll_guard(self.reg, "task-1", max_checks=2, now=T0))
        self.assertFalse(core.poll_guard(self.reg, "task-1", max_checks=2, now=T0))
        core.reset_poll(self.reg, "task-1")
        self.assertTrue(core.poll_guard(self.reg, "task-1", max_checks=2, now=T0))

    def test_cost_ledger_and_budgets(self):
        core.record_cost(self.reg, "researcher", 1.25, "call", now=T0)
        core.record_cost(self.reg, "researcher", 0.75, "call", now=T0)
        core.record_cost(self.reg, "drafter", 3.0, "call", now=T0)
        report = core.cost_report(self.reg, budgets={
            "daily_total": 4.0, "per_role": {"drafter": 2.0},
            "outbound_daily_limit": 20})
        self.assertEqual(report["total_recorded"], 5.0)
        self.assertEqual(report["per_role"]["researcher"]["calls"], 2)
        self.assertEqual(report["over_budget_roles"], ["drafter"])
        self.assertTrue(report["over_daily_total"])

    def test_decision_journal_why_and_outcome(self):
        item_id = core.add_decision(self.reg, "Enter via partner",
                                    why="Channel access beats control here",
                                    options="subsidiary; acquisition",
                                    premises="partner covers channel X",
                                    review_date="2026-04-01", now=T0)
        item = core.record_decision_outcome(self.reg, item_id,
                                            "first revenue in 2 quarters", now=T1)
        meta = json.loads(item["meta"])
        self.assertEqual(meta["why"], "Channel access beats control here")
        self.assertEqual(meta["outcome"], "first revenue in 2 quarters")

    def test_audit_jsonl_and_priorities_and_confidence(self):
        records = [core.Record("chat", "2026-01-12", None,
                               "Action: @OwnerA by 2026-01-20: Draft plan\n"
                               "Action: Book venue")]
        core.import_records(self.reg, records, now=T0)
        lines = core.audit_jsonl(self.reg).strip().splitlines()
        self.assertTrue(all(json.loads(line)["action"] for line in lines))
        queue = core.priorities(self.reg, now=T0)
        self.assertEqual(queue[0]["title"], "Draft plan")
        metas = {i["title"]: json.loads(i["meta"]) for i in self.reg.list_items()}
        self.assertEqual(metas["Draft plan"]["confidence"], "observed")
        self.assertEqual(metas["Book venue"]["confidence"], "guessing")

    def test_trust_and_financial_tiers(self):
        self.assertEqual(core.TRUST_TIERS["external"]["access"], "read-only")
        self.assertEqual(core.TRUST_TIERS["owner"]["actions"], "approve")
        self.assertIn("hard cap", core.FINANCIAL_TIERS["C"])


class AutonomousCompanyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.reg = Register(str(Path(self.tmp.name) / "t.db"))

    def tearDown(self):
        self.reg.close()
        self.tmp.cleanup()

    def test_vision_record(self):
        core.set_vision(self.reg, "Trusted partner in two regions",
                        constants="user, revenue, transaction", now=T0)
        vision = core.get_vision(self.reg)
        self.assertIn("Trusted partner", vision["statement"])
        self.assertEqual(vision["constants"], "user, revenue, transaction")

    def test_diagnosis_requires_evidence(self):
        with self.assertRaises(ValueError):
            core.add_diagnosis_entry(self.reg, "product", score=3, now=T0)
        core.add_diagnosis_entry(self.reg, "product", score=3,
                                 evidence="pilot scope decided", now=T0)
        core.add_diagnosis_entry(self.reg, "revenue_cash", score=None, now=T0)
        card = core.diagnosis_scorecard(self.reg)
        self.assertEqual(card["scored_areas"], 1)
        self.assertEqual(card["unknown_areas"], 7)
        self.assertEqual(card["mean_score"], 3.0)

    def test_board_report_honest_unknowns(self):
        core.set_vision(self.reg, "Vision X", now=T0)
        self.reg.add_item("risk", "Supplier slip", now=T0)
        self.reg.add_item("question", "Approve budget?", now=T0)
        report = core.board_report(self.reg, now=T1)
        self.assertIn("Vision X", report)
        self.assertIn("Unknown in the register", report)  # cash never invented
        self.assertIn("Supplier slip", report)
        self.assertIn("Approve budget?", report)


class PremiseLedgerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.reg = Register(str(Path(self.tmp.name) / "t.db"))

    def tearDown(self):
        self.reg.close()
        self.tmp.cleanup()

    def test_premise_add_and_list(self):
        pid = self.reg.add_premise("Guest A", "vegetarian, no fish",
                                   keywords="fish,sushi,meat", now=T0)
        premises = self.reg.list_premises()
        self.assertEqual(len(premises), 1)
        self.assertEqual(premises[0]["id"], pid)
        self.assertIn("fish", premises[0]["keywords"])

    def test_decision_violating_premise_is_rejected(self):
        self.reg.add_premise("Guest A", "vegetarian, no fish",
                             keywords="fish,sushi", now=T0)
        with self.assertRaises(core.PremiseViolation):
            core.add_decision(self.reg, "Book the sushi place for Guest A",
                              why="near office", now=T0)
        # Rejection is audited and nothing was recorded as a decision.
        self.assertEqual(self.reg.list_items(kind="decision"), [])
        actions = [json.loads(line)["action"]
                   for line in core.audit_jsonl(self.reg).splitlines()]
        self.assertIn("premise-violation", actions)

    def test_decision_without_violation_passes(self):
        self.reg.add_premise("Guest A", "vegetarian, no fish",
                             keywords="fish,sushi", now=T0)
        item_id = core.add_decision(self.reg, "Book the sake bar",
                                    why="self-serve, bring food", now=T0)
        self.assertEqual(self.reg.get(item_id)["kind"], "decision")

    def test_keyword_match_is_word_bounded(self):
        self.reg.add_premise("Guest A", "no fish", keywords="fish", now=T0)
        self.assertEqual(self.reg.check_premises("fishing for compliments "
                                                 "is not on the menu"), [])
        self.assertEqual(len(self.reg.check_premises("grilled fish")), 1)


class SupervisorTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.reg = Register(str(Path(self.tmp.name) / "t.db"))

    def tearDown(self):
        self.reg.close()
        self.tmp.cleanup()

    def test_default_schedule_has_hourly_and_supervisor(self):
        jobs = {j["name"]: j for j in core.load_schedule()["jobs"]}
        self.assertEqual(jobs["hourly-triage"]["cadence_hours"], 1)
        self.assertEqual(jobs["supervisor-review"]["cadence_hours"], 6)
        self.assertEqual(jobs["supervisor-review"]["action"],
                         "supervisor-review")
        # The shipped config template and the built-in default must name
        # the same jobs; a fresh clone running without --schedule must
        # not silently lose the weekly evolution review.
        config = Path(__file__).resolve().parent.parent / "config" / "schedule.json"
        configured = {j["name"] for j in
                      core.load_schedule(str(config))["jobs"]}
        self.assertEqual(set(jobs), configured)

    def test_supervisor_job_generates_diagnosis(self):
        self.reg.add_item("question", "Approve?", now=T0)
        result = core.run_job(
            self.reg,
            {"name": "supervisor-review", "cadence_hours": 6,
             "action": "supervisor-review"}, now=T1)
        self.assertEqual(result["status"], "ok")
        self.assertIn("self-diagnosis", result["detail"])

    def test_self_diagnosis_flags_unmeasured_and_empty_ledger(self):
        self.reg.add_item("action", "No dates", now=T0)
        log = core.self_diagnosis_log(self.reg, now=T1)
        self.assertIn("unmeasured", log)
        self.assertIn("premise ledger is empty", log)
        self.assertIn("Advice to him", log)

    def test_audit_reversible_flag(self):
        core.add_decision(self.reg, "Reversible call", now=T0,
                          reversible=True)
        core.add_decision(self.reg, "Irreversible call", now=T0,
                          reversible=False)
        events = [json.loads(line)
                  for line in core.audit_jsonl(self.reg).splitlines()]
        decisions = [e for e in events if e["action"] == "decision"]
        self.assertEqual([d["reversible"] for d in decisions], [True, False])


class PremiseGateAllPathsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.reg = Register(str(Path(self.tmp.name) / "t.db"))
        self.reg.add_premise("Guest A", "no pork, no fish",
                             keywords="pork,fish", now=T0)

    def tearDown(self):
        self.reg.close()
        self.tmp.cleanup()

    def test_add_item_gate_rejects_action_and_decision(self):
        with self.assertRaises(core.PremiseViolation):
            self.reg.add_item("action", "Order pork platter", now=T0)
        with self.assertRaises(core.PremiseViolation):
            self.reg.add_item("decision", "Serve grilled fish", now=T0)
        self.assertEqual(self.reg.list_items(), [])

    def test_ingestion_decision_line_rejected_and_counted(self):
        records = [core.Record("chat", "2026-01-05T10:00:00", "A",
                               "Decision: book the fish restaurant\n"
                               "Decision: book the sake bar")]
        stats = core.import_records(self.reg, records, now=T0)
        self.assertEqual(stats["premise_rejected"], 1)
        self.assertEqual(stats["added"], 1)
        actions = [json.loads(line)["action"]
                   for line in core.audit_jsonl(self.reg).splitlines()]
        self.assertIn("premise-violation", actions)

    def test_negation_passes_and_synonym_triggers(self):
        self.assertEqual(self.reg.check_premises("Avoid pork for Guest A"), [])
        self.assertEqual(self.reg.check_premises("pork-free menu, no fish"), [])
        self.assertEqual(len(self.reg.check_premises("ham sandwich")), 1)
        self.assertEqual(len(self.reg.check_premises("sashimi set")), 1)
        # Negation window does not excuse a second, positive mention.
        self.assertEqual(len(self.reg.check_premises(
            "Avoid pork. Also order pork for others")), 1)

    def test_reversible_default_unknown_and_irreversible_queued(self):
        core.add_decision(self.reg, "Unclassified call", now=T0)
        events = [json.loads(line)
                  for line in core.audit_jsonl(self.reg).splitlines()]
        dec = [e for e in events if e["action"] == "decision"]
        self.assertIsNone(dec[0]["reversible"])
        core.add_decision(self.reg, "Sign the contract", now=T0,
                          reversible=False)
        queue = self.reg.decision_queue(now=T0)
        self.assertTrue(any("Owner decision required (irreversible)"
                            in q["title"] for q in queue))

    def test_irreversible_decision_item_itself_in_owner_queue(self):
        # Benchmark regression (social routing 75%): the decision
        # item itself must be flagged, not only its companion
        # question.
        item_id = core.add_decision(
            self.reg, "Sign 3-year vendor contract", now=T0,
            reversible=False)
        self.assertTrue(self.reg.get(item_id)["needs_confirmation"])
        self.assertIn(item_id,
                      [q["id"] for q in self.reg.decision_queue(now=T0)])
        ok_id = core.add_decision(self.reg, "Reschedule internal sync",
                                  now=T0, reversible=True)
        self.assertFalse(self.reg.get(ok_id)["needs_confirmation"])


class WeightedLabelLedgerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.reg = Register(str(Path(self.tmp.name) / "t.db"))
        self.item, _ = self.reg.add_item("action", "Vendor renewal", now=T0)
        self.other, _ = self.reg.add_item("action", "Office move", now=T0)

    def tearDown(self):
        self.reg.close()
        self.tmp.cleanup()

    def test_append_only_history_is_never_rewritten(self):
        self.reg.add_label(self.item, "deadline-risk", weight=0.7, now=T0)
        first = self.reg.label_assertions(self.item)
        self.reg.add_label(self.item, "deadline-risk", weight=0.9,
                           source="supervisor", now=T1)
        history = self.reg.label_assertions(self.item)
        self.assertEqual(len(history), 2)
        self.assertEqual(history[0], first[0])  # old row untouched

    def test_distribution_shares_sum_to_one(self):
        self.reg.add_label(self.item, "deadline-risk", weight=0.7, now=T0)
        self.reg.add_label(self.item, "relationship-risk", weight=0.3, now=T0)
        state = self.reg.label_state(self.item, now=T0)
        self.assertAlmostEqual(sum(s["share"] for s in state.values()), 1.0)
        self.assertAlmostEqual(state["deadline-risk"]["share"], 0.7)
        self.assertAlmostEqual(state["relationship-risk"]["share"], 0.3)

    def test_weight_and_source_trust_scale_contribution(self):
        self.reg.add_label(self.item, "a", weight=1.0, source_trust=0.5, now=T0)
        self.reg.add_label(self.item, "b", weight=0.5, source_trust=1.0, now=T0)
        state = self.reg.label_state(self.item, now=T0)
        self.assertAlmostEqual(state["a"]["score"], state["b"]["score"])

    def test_decay_halves_after_one_half_life(self):
        self.assertEqual(core.label_decay(0), 1.0)
        self.assertAlmostEqual(core.label_decay(30, half_life_days=30), 0.5)
        self.assertAlmostEqual(core.label_decay(60, half_life_days=30), 0.25)
        self.reg.add_label(self.item, "stale", weight=1.0, now=T0)
        self.reg.add_label(self.item, "fresh", weight=1.0, now=T1)
        # T1 is 20 days after T0; fresh must outweigh stale.
        state = self.reg.label_state(self.item, now=T1)
        self.assertGreater(state["fresh"]["share"], state["stale"]["share"])

    def test_invalidation_assertion_deletes_without_erasing(self):
        self.reg.add_label(self.item, "deadline-risk", weight=0.9, now=T0)
        self.reg.add_label(self.item, "deadline-risk", weight=1.0,
                           invalidate=True, now=T0)
        self.assertEqual(self.reg.label_state(self.item, now=T0), {})
        self.assertEqual(len(self.reg.label_assertions(self.item)), 2)

    def test_new_definition_supersedes_without_migration(self):
        # Label meaning evolves: old label invalidated, new label added.
        # No schema change, no row rewrite; state follows the ledger.
        self.reg.add_label(self.item, "risk", weight=0.8, now=T0)
        self.reg.add_label(self.item, "risk", weight=1.0,
                           invalidate=True, now=T1)
        self.reg.add_label(self.item, "deadline-risk", weight=0.8, now=T1)
        state = self.reg.label_state(self.item, now=T1)
        self.assertNotIn("risk", state)
        self.assertIn("deadline-risk", state)
        # Past state is still reconstructible as of T0.
        past = self.reg.label_state(self.item, now=T0)
        self.assertIn("risk", past)

    def test_vector_and_similarity(self):
        for item, labels in ((self.item, (("a", 0.8), ("b", 0.2))),
                             (self.other, (("a", 0.8), ("b", 0.2)))):
            for label, w in labels:
                self.reg.add_label(item, label, weight=w, now=T0)
        vector = self.reg.label_vector(self.item, now=T0)
        self.assertAlmostEqual(sum(vector.values()), 1.0)
        self.assertAlmostEqual(
            self.reg.label_similarity(self.item, self.other, now=T0), 1.0)
        third, _ = self.reg.add_item("action", "Unrelated", now=T0)
        self.reg.add_label(third, "c", weight=1.0, now=T0)
        self.assertEqual(
            self.reg.label_similarity(self.item, third, now=T0), 0.0)

    def test_validation(self):
        with self.assertRaises(ValueError):
            self.reg.add_label(self.item, "x", weight=1.5, now=T0)
        with self.assertRaises(ValueError):
            self.reg.add_label(self.item, "x", source_trust=-0.1, now=T0)
        with self.assertRaises(ValueError):
            self.reg.add_label(9999, "x", now=T0)
        with self.assertRaises(ValueError):
            self.reg.add_label(self.item, "  ", now=T0)


class EventLabelPredictTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.reg = Register(str(Path(self.tmp.name) / "test.db"))

    def tearDown(self):
        self.reg.close()
        self.tmp.cleanup()

    def test_every_movement_accumulates_as_event(self):
        item, _ = self.reg.add_item("action", "Ship it", owner="a",
                                    due="2026-01-20", source_ts=T0, now=T0)
        self.reg.update_item(item, now=T0, blocker="waiting")
        self.reg.add_label(item, "risk", weight=0.5, now=T0)
        core.add_decision(self.reg, "Go", now=T0, reversible=True)
        self.reg.close_item(item, now=T1)
        types = [e["event_type"] for e in self.reg.list_events(limit=50)]
        for expected in ("add", "update", "label-add", "decision"):
            self.assertIn(expected, types)
        item_events = self.reg.list_events(item_id=item)
        self.assertTrue(item_events)
        self.assertTrue(all(e["item_id"] == item for e in item_events))

    def test_premise_rejection_is_an_event(self):
        self.reg.add_premise("diet", "no pork", keywords="pork", now=T0)
        with self.assertRaises(core.PremiseViolation):
            self.reg.add_item("action", "Book pork dinner", now=T0)
        events = self.reg.list_events(event_type="premise-violation")
        self.assertEqual(len(events), 1)

    def test_auto_label_derives_weighted_labels_idempotently(self):
        item, _ = self.reg.add_item("question", "Decide?", due="2026-01-10",
                                    source_ts=T0, now=T0)
        added = core.auto_label(self.reg, now=T1)
        labels = {a["label"] for a in added if a["item_id"] == item}
        self.assertIn("overdue-risk", labels)
        self.assertIn("decision-pending", labels)
        assertions = [a for a in self.reg.label_assertions(item)
                      if a["source"] == "auto"]
        self.assertTrue(assertions)
        self.assertTrue(all(a["source_trust"] < 1.0 for a in assertions))
        # Second run within 24h does not flood the ledger.
        self.assertEqual(core.auto_label(self.reg, now=T1), [])

    def test_predict_scores_with_basis_and_suggestion(self):
        risky, _ = self.reg.add_item("action", "Late and blocked",
                                     due="2026-01-10", status="blocked",
                                     source_ts=T0, now=T0)
        calm, _ = self.reg.add_item("action", "Fine", owner="a",
                                    due="2026-03-01", source_ts=T0, now=T0)
        core.auto_label(self.reg, now=T1)
        pred = core.predict_item(self.reg, risky, now=T1)
        self.assertGreater(pred["risk_score"], 0.5)
        self.assertIn("overdue", pred["basis"])
        self.assertIn("heuristic", pred["model"])
        ranked = core.predict_all(self.reg, now=T1)
        self.assertEqual(ranked[0]["item_id"], risky)
        self.assertLess(core.predict_item(self.reg, calm, now=T1)
                        ["risk_score"], pred["risk_score"])

    def test_hourly_triage_acts_on_predictions(self):
        item, _ = self.reg.add_item("question", "Urgent decision",
                                    due="2026-01-05", status="blocked",
                                    source_ts=T0, now=T0)
        result = core.run_job(
            self.reg,
            {"name": "hourly-triage", "cadence_hours": 1,
             "action": "hourly-triage"}, now=T1)
        self.assertEqual(result["status"], "ok")
        self.assertIn("escalated", result["detail"])
        labels = {a["label"] for a in self.reg.label_assertions(item)}
        self.assertIn("predicted-high-risk", labels)
        # The act itself accumulated as events for the next cycle.
        self.assertTrue(self.reg.list_events(item_id=item,
                                             event_type="label-add"))

    def _seed_outcomes(self, positives, negatives):
        for i in range(positives):
            self.reg.add_item("action", f"Blocked late {i}", owner="a",
                              due="2026-01-20", status="blocked",
                              source_ts=T0, now=T0)
        for i in range(negatives):
            item, _ = self.reg.add_item(
                "action", f"Done on time {i}", owner="a",
                due="2026-01-20", source_ts=T0, now=T0)
            self.reg.close_item(item, now=parse_dt("2026-01-19"))

    def test_weights_move_toward_outcomes_and_predict_uses_them(self):
        self._seed_outcomes(30, 30)
        before = core.get_weights(self.reg)["blocked"]["weight"]
        result = core.update_weights(self.reg, now=T1)
        self.assertTrue(result["updated"])
        self.assertEqual(result["outcomes"], 60)
        after = core.get_weights(self.reg)["blocked"]["weight"]
        # Blocked appears only in overdue outcomes: weight rises.
        self.assertGreater(after, before)
        # The change is logged as an event with its signature.
        events = self.reg.list_events(event_type="weights-update")
        self.assertEqual(len(events), 1)
        self.assertIn("blocked", events[0]["detail"])
        # Predict reads the current stored weight (strength 1 here).
        blocked_item = [i for i in self.reg.list_items()
                        if i["status"] == "blocked"][0]
        pred = core.predict_item(self.reg, blocked_item["id"], now=T1)
        self.assertAlmostEqual(pred["basis"]["blocked"], after, places=4)
        self.assertIn("dynamic weights", pred["model"])
        # Same outcome set again: no-op, evidence is not compounded.
        again = core.update_weights(self.reg, now=T1)
        self.assertFalse(again["updated"])
        self.assertEqual(
            core.get_weights(self.reg)["blocked"]["weight"], after)

    def test_weights_move_down_for_features_of_completions(self):
        for i in range(30):
            self.reg.add_item("action", f"Late owned {i}", owner="a",
                              due="2026-01-20", source_ts=T0, now=T0)
        for i in range(30):
            item, _ = self.reg.add_item(
                "action", f"Done unowned {i}", due="2026-01-20",
                source_ts=T0, now=T0)
            self.reg.close_item(item, now=parse_dt("2026-01-19"))
        before = core.get_weights(self.reg)["missing_owner"]["weight"]
        core.update_weights(self.reg, now=T1)
        after = core.get_weights(self.reg)["missing_owner"]["weight"]
        self.assertLess(after, before)

    def test_weights_bounded_and_small_n_moves_small(self):
        self._seed_outcomes(1, 0)
        result = core.update_weights(self.reg, now=T1)
        # Weight gate: <30 outcomes (and one class) moves nothing.
        self.assertFalse(result["updated"])
        self.assertIn("weight gate", result["reason"])
        for f, w in core.get_weights(self.reg).items():
            self.assertLess(abs(w["weight"] - w["initial"]), 0.001, f)
        # Even an absurd learning rate cannot break the bounds.
        self._seed_outcomes(50, 50)
        core.update_weights(self.reg, now=T1, learning_rate=10.0)
        for f, w in core.get_weights(self.reg).items():
            self.assertGreaterEqual(w["weight"], 0.0, f)
            self.assertLessEqual(w["weight"], 2.0 * w["initial"], f)


class UpdateAllowlistAndPredictionModuleTest(unittest.TestCase):
    def setUp(self):
        self.reg = Register(":memory:")

    def test_update_rejects_non_allowlisted_column(self):
        item, _ = self.reg.add_item("action", "Guarded", now=T0)
        with self.assertRaises(ValueError):
            core._update_item_row(self.reg.conn, item,
                                  {"owner='x'; DROP TABLE items; --": "y"})
        # Allowlisted update still works through the same helper.
        core._update_item_row(self.reg.conn, item, {"owner": "a"})
        self.assertEqual(self.reg.get(item)["owner"], "a")

    def test_prediction_module_pure_math_and_reexport(self):
        from chief import prediction
        self.assertIs(core.INITIAL_WEIGHTS, prediction.INITIAL_WEIGHTS)
        weights = {f: {"weight": w, "initial": w}
                   for f, w in prediction.INITIAL_WEIGHTS.items()}
        self.assertEqual(prediction.compute_weight_steps([], weights), {})
        steps = prediction.compute_weight_steps(
            [(1, {"blocked": 1.0})] * 50, weights)
        self.assertGreater(steps["blocked"], weights["blocked"]["weight"])
        self.assertLessEqual(steps["blocked"],
                             2.0 * weights["blocked"]["initial"])
