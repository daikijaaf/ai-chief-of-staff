import contextlib
import io
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from chief import runtime as rt
from chief.cli import main as cli_main


def handoff(from_layer="coordinator", to_layer="worker", budget=5,
            depth=0, **over):
    hand = {"task": "t", "outcome": "o", "context": "c",
            "constraints": "k", "deliverable": "d",
            "verification": "v", "budget": budget,
            "stop_conditions": "s", "from_layer": from_layer,
            "to_layer": to_layer, "depth": depth}
    hand.update(over)
    return hand


def worker(name="w", **over):
    spec = {"name": name, "layer": "worker", "kind": "thread",
            "builtin": "echo", "payload": {"x": 1},
            "handoff": handoff()}
    spec.update(over)
    return spec


class PersistentBusTest(unittest.TestCase):
    def test_publish_claim_ack_and_persistence(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "bus.db")
            bus = rt.PersistentMessageBus(path)
            mid = bus.publish("handoff.worker", {"a": 1})
            msg = bus.claim("handoff.worker", claimed_by="w1")
            self.assertEqual(msg["id"], mid)
            self.assertEqual(msg["attempts"], 1)
            bus.close()
            # Crash recovery: inflight was never acked -> requeued.
            bus = rt.PersistentMessageBus(path)
            self.assertEqual(bus.stats()["queued"], 1)
            msg = bus.claim_id(mid, claimed_by="w2")
            self.assertEqual(msg["attempts"], 2)
            self.assertTrue(bus.ack(mid))
            self.assertEqual(bus.stats()["acked"], 1)
            bus.close()
            bus = rt.PersistentMessageBus(path)
            self.assertEqual(bus.stats()["acked"], 1)  # durable
            bus.close()

    def test_nack_dead_letters_after_attempt_budget(self):
        bus = rt.PersistentMessageBus(":memory:", max_attempts=2)
        mid = bus.publish("t", {})
        bus.claim("t")
        self.assertEqual(bus.nack(mid), "requeued")
        bus.claim("t")
        self.assertEqual(bus.nack(mid), "dead")
        self.assertEqual(bus.stats()["dead_letter"], 1)
        self.assertEqual(bus.dead_letters()[0]["id"], mid)
        self.assertIsNone(bus.claim("t"))
        bus.close()


class ContractEnforcementTest(unittest.TestCase):
    def run_one(self, spec, **plan_over):
        plan = {"budget": 100, "timeout_s": 5, "agents": [spec]}
        plan.update(plan_over)
        return rt.run_plan(plan)

    def test_missing_handoff_field_refused_not_spawned(self):
        spec = worker(handoff=handoff(outcome=""))
        result = self.run_one(spec)
        agent = result["agents"]["w"]
        self.assertEqual(agent["status"], "refused")
        self.assertEqual(agent["attempts"], 0)
        self.assertIn("outcome", agent["error"])
        self.assertFalse(result["ok"])

    def test_upward_delegation_and_depth_refused(self):
        up = worker(handoff=handoff(from_layer="worker",
                                    to_layer="worker", depth=2))
        self.assertEqual(self.run_one(up)["agents"]["w"]["status"],
                         "refused")
        wrong = worker(handoff=handoff(to_layer="executor"))
        result = self.run_one(wrong)
        self.assertIn("to_layer", result["agents"]["w"]["error"])

    def test_owner_never_spawned_judge_never_executes(self):
        owner = {"name": "o", "layer": "owner", "kind": "thread",
                 "builtin": "echo",
                 "handoff": handoff("owner", "owner", budget=0)}
        self.assertEqual(self.run_one(owner)["agents"]["o"]["status"],
                         "refused")
        judge = {"name": "j", "layer": "judge", "kind": "subprocess",
                 "argv": [sys.executable, "-c", "print('{}')"],
                 "handoff": handoff(to_layer="judge")}
        result = self.run_one(judge)
        self.assertEqual(result["agents"]["j"]["status"], "refused")
        self.assertIn("evaluates", result["agents"]["j"]["error"])

    def test_write_surface_and_budget_share_refused(self):
        bad_write = worker(writes=["decision"])
        result = self.run_one(bad_write)
        self.assertIn("may not write", result["agents"]["w"]["error"])
        over_budget = worker(handoff=handoff(budget=41))  # share 40
        result = self.run_one(over_budget)
        self.assertIn("exceeds worker share",
                      result["agents"]["w"]["error"])

    def test_layer_budget_exhaustion_refuses_later_agent(self):
        plan = {"budget": 100, "agents": [
            worker("a", handoff=handoff(budget=30)),
            worker("b", handoff=handoff(budget=30))]}
        result = rt.run_plan(plan)
        self.assertEqual(result["agents"]["a"]["status"], "ok")
        self.assertEqual(result["agents"]["b"]["status"], "refused")
        self.assertIn("exhausted", result["agents"]["b"]["error"])

    def test_refused_subprocess_creates_no_side_effect(self):
        with tempfile.TemporaryDirectory() as tmp:
            marker = Path(tmp) / "spawned"
            spec = worker(
                kind="subprocess",
                argv=[sys.executable, "-c",
                      f"open({str(marker)!r},'w').write('x');"
                      "print('{}')"],
                handoff=handoff(task=""))
            self.run_one(spec)
            self.assertFalse(marker.exists())

    def test_dependent_of_failed_agent_skipped(self):
        plan = {"budget": 100, "agents": [
            worker("a", builtin="fail", payload={"message": "boom"}),
            worker("b", depends_on=["a"])]}
        result = rt.run_plan(plan)
        self.assertEqual(result["agents"]["a"]["status"], "failed")
        self.assertEqual(result["agents"]["b"]["status"], "skipped")
        self.assertEqual(result["agents"]["b"]["attempts"], 0)
        self.assertEqual(result["bus"]["dead_letter"], 1)
        self.assertEqual(result["bus"]["queued"], 0)

    def test_structural_plan_errors_raise(self):
        with self.assertRaises(ValueError):
            rt.run_plan({"agents": [worker("a"), worker("a")]})
        with self.assertRaises(ValueError):
            rt.run_plan({"agents": [worker("a", depends_on=["zz"])]})
        with self.assertRaises(ValueError):
            rt.run_plan({"agents": [worker("a", depends_on=["b"]),
                                    worker("b", depends_on=["a"])]})
        with self.assertRaises(ValueError):
            rt.run_plan({"agents": [worker("a", bogus_field=1)]})


class SpawnTest(unittest.TestCase):
    def test_thread_and_subprocess_spawn_with_traces(self):
        plan = {"budget": 100, "agents": [
            worker("t"),
            worker("s", kind="subprocess",
                   argv=[sys.executable, "-m", "chief.runtime",
                         "--worker", "count_words"],
                   payload={"text": "one two three"},
                   depends_on=["t"], writes=["evidence"])]}
        result = rt.run_plan(plan)
        self.assertTrue(result["ok"], result["agents"])
        sub = result["agents"]["s"]
        self.assertEqual(sub["result"]["words"], 3)
        self.assertNotEqual(sub["result"]["pid"], os.getpid())
        self.assertEqual(sub["pid"], sub["result"]["pid"])
        spans = result["traces"]["spans"]
        root = [s for s in spans if s["action"].startswith("run:")]
        self.assertEqual(len(root), 1)
        attempts = [s for s in spans if "attempt-" in s["action"]]
        self.assertEqual(len(attempts), 2)
        self.assertTrue(all(s["parent"] == root[0]["id"]
                            for s in attempts))
        self.assertEqual(result["bus"]["acked"], 2)

    def test_subprocess_envelope_and_bad_output(self):
        code = ("import json,sys; e=json.load(sys.stdin);"
                "print(json.dumps({'got': e['payload']['x'],"
                " 'attempt': e['attempt'],"
                " 'layer': e['handoff']['to_layer']}))")
        spec = worker(kind="subprocess",
                      argv=[sys.executable, "-c", code])
        result = rt.run_plan({"budget": 100, "agents": [spec]})
        self.assertEqual(result["agents"]["w"]["result"],
                         {"got": 1, "attempt": 1, "layer": "worker"})
        bad = worker(kind="subprocess",
                     argv=[sys.executable, "-c", "print('not json')"])
        result = rt.run_plan({"budget": 100, "agents": [bad]})
        self.assertEqual(result["agents"]["w"]["status"], "failed")
        self.assertIn("not one JSON", result["agents"]["w"]["error"])

    def test_parallel_workers_overlap(self):
        plan = {"budget": 100, "max_parallel": 2, "agents": [
            worker("a", builtin="sleep", payload={"seconds": 0.4}),
            worker("b", builtin="sleep", payload={"seconds": 0.4})]}
        started = time.monotonic()
        result = rt.run_plan(plan)
        elapsed = time.monotonic() - started
        self.assertTrue(result["ok"])
        self.assertLess(elapsed, 0.75)

    def test_demo_vessel_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            bus = str(Path(tmp) / "bus.db")
            trace = str(Path(tmp) / "trace.jsonl")
            result = rt.run_demo(bus_path=bus, trace_path=trace)
            self.assertTrue(result["ok"], result["agents"])
            self.assertTrue(result["synthetic"])
            judge = result["agents"]["judge"]["result"]
            self.assertEqual(judge["verdict"], "accept")
            synth = result["agents"]["synthesis"]["result"]
            self.assertEqual(synth["synthesis_of"],
                             ["judge", "worker-a", "worker-b"])
            lines = Path(trace).read_text().strip().splitlines()
            self.assertEqual(len(lines),
                             result["traces"]["summary"]["spans"])
            reopened = rt.PersistentMessageBus(bus)
            self.assertEqual(reopened.stats()["acked"], 5)
            reopened.close()


class TimeoutRetryStopTest(unittest.TestCase):
    def test_subprocess_timeout_kills_process(self):
        spec = worker(kind="subprocess", timeout_s=0.3,
                      argv=[sys.executable, "-c",
                            "import time; time.sleep(30)"])
        started = time.monotonic()
        result = rt.run_plan({"budget": 100, "agents": [spec]})
        self.assertLess(time.monotonic() - started, 5)
        agent = result["agents"]["w"]
        self.assertEqual(agent["status"], "timeout")
        self.assertIn("killed", agent["error"])

    def test_thread_timeout_abandons_attempt(self):
        spec = worker(builtin="sleep", payload={"seconds": 5},
                      timeout_s=0.2)
        started = time.monotonic()
        result = rt.run_plan({"budget": 100, "agents": [spec]})
        self.assertLess(time.monotonic() - started, 2)
        self.assertEqual(result["agents"]["w"]["status"], "timeout")

    def test_retry_without_changed_variable_refused(self):
        spec = worker(builtin="fail", payload={"message": "boom"},
                      max_retries=3)
        result = rt.run_plan({"budget": 100, "agents": [spec]})
        agent = result["agents"]["w"]
        self.assertEqual(agent["attempts"], 1)
        self.assertIn("no new changed variable",
                      agent["stop_reason"])

    def test_identical_failure_twice_stops(self):
        # One declared change buys exactly one retry; the second
        # identical failure has no new change and stops the loop.
        spec = worker(builtin="fail", payload={"message": "boom"},
                      max_retries=5, retry_changes=["smaller_payload"])
        result = rt.run_plan({"budget": 100, "agents": [spec]})
        agent = result["agents"]["w"]
        self.assertEqual(agent["attempts"], 2)
        self.assertIn("identical failure", agent["stop_reason"])
        self.assertEqual(result["bus"]["dead_letter"], 1)
        self.assertEqual(result["bus"]["queued"], 0)

    def test_retry_with_changed_variable_can_succeed(self):
        with tempfile.TemporaryDirectory() as tmp:
            counter = Path(tmp) / "count"
            code = (
                "import json,pathlib,sys;"
                f"p=pathlib.Path({str(counter)!r});"
                "n=int(p.read_text())+1 if p.exists() else 1;"
                "p.write_text(str(n));"
                "sys.exit(1) if n<2 else "
                "print(json.dumps({'attempt_seen': n,"
                " 'evidence': 'second attempt'}))")
            spec = worker(kind="subprocess",
                          argv=[sys.executable, "-c", code],
                          max_retries=2,
                          retry_changes=["increase_timeout"],
                          timeout_s=5)
            result = rt.run_plan({"budget": 100, "agents": [spec]})
            agent = result["agents"]["w"]
            self.assertEqual(agent["status"], "ok", agent)
            self.assertEqual(agent["attempts"], 2)
            self.assertEqual(agent["result"]["attempt_seen"], 2)
            self.assertEqual(result["bus"]["acked"], 1)

    def test_stop_kills_subprocess_and_blocks_spawn(self):
        runtime = rt.VesselRuntime()
        plan = {"budget": 100, "timeout_s": 30, "agents": [
            worker("slow", kind="subprocess",
                   argv=[sys.executable, "-c",
                         "import time; time.sleep(30)"]),
            worker("after", depends_on=["slow"])]}
        box = {}
        thread = threading.Thread(
            target=lambda: box.update(result=runtime.run(plan)))
        thread.start()
        time.sleep(0.5)
        runtime.stop()
        thread.join(timeout=10)
        self.assertFalse(thread.is_alive())
        result = box["result"]
        self.assertEqual(result["status"], "stopped")
        self.assertEqual(result["agents"]["slow"]["status"],
                         "stopped")
        self.assertEqual(result["agents"]["after"]["attempts"], 0)
        self.assertEqual(result["bus"]["queued"], 0)
        runtime.close()

    def test_max_wall_stops_run(self):
        plan = {"budget": 100, "max_wall_s": 0.3, "agents": [
            worker(builtin="sleep", payload={"seconds": 5},
                   timeout_s=30)]}
        started = time.monotonic()
        result = rt.run_plan(plan)
        self.assertLess(time.monotonic() - started, 3)
        self.assertEqual(result["status"], "stopped")


class CliTest(unittest.TestCase):
    def test_runtime_demo_cli(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cli_main(["runtime-demo"])
        self.assertEqual(code, 0)
        result = json.loads(out.getvalue())
        self.assertTrue(result["ok"])
        self.assertEqual(result["agents"]["judge"]["result"]
                         ["verdict"], "accept")

    def test_runtime_run_cli_with_plan_file_and_bus(self):
        with tempfile.TemporaryDirectory() as tmp:
            plan_path = Path(tmp) / "plan.json"
            bus_path = str(Path(tmp) / "bus.db")
            plan_path.write_text(json.dumps(
                {"budget": 100, "agents": [worker()]}))
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = cli_main(["runtime-run", "--plan",
                                 str(plan_path), "--bus", bus_path])
            self.assertEqual(code, 0)
            self.assertTrue(json.loads(out.getvalue())["ok"])
            bus = rt.PersistentMessageBus(bus_path)
            self.assertEqual(bus.stats()["acked"], 1)
            bus.close()

    def test_runtime_run_cli_refusal_exit_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            plan_path = Path(tmp) / "plan.json"
            plan_path.write_text(json.dumps(
                {"budget": 100,
                 "agents": [worker(handoff=handoff(task=""))]}))
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = cli_main(["runtime-run", "--plan",
                                 str(plan_path), "--bus", ":memory:"])
            self.assertEqual(code, 1)
            self.assertEqual(json.loads(out.getvalue())
                             ["agents"]["w"]["status"], "refused")


if __name__ == "__main__":
    unittest.main()
