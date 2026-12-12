import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from chief import hierarchy as h

class HierarchyTest(unittest.TestCase):
    def test_layers_order_and_budget_sum(self):
        self.assertEqual(h.LAYER_NAMES, ("owner","supervisor","coordinator","executor","worker","judge"))
        self.assertAlmostEqual(sum(h.BUDGET_SHARES.values()), 1.0)
    def test_delegation_downward_only(self):
        self.assertTrue(h.delegate_check("coordinator","worker")["allowed"])
        self.assertFalse(h.delegate_check("worker","coordinator")["allowed"])
        self.assertFalse(h.delegate_check("judge","worker")["allowed"])
        self.assertFalse(h.delegate_check("supervisor","executor")["allowed"])
    def test_depth_and_budget_and_write(self):
        self.assertFalse(h.delegate_check("worker","worker",depth=2)["allowed"])
        self.assertFalse(h.delegate_check("coordinator","worker",budget=100,spent=41)["allowed"])
        self.assertFalse(h.delegate_check("coordinator","worker",write="decision")["allowed"])
        self.assertFalse(h.delegate_check("coordinator","executor",role="executor",write="label")["allowed"])
    def test_escalate_standing_stop_to_owner(self):
        r=h.escalate("worker","spending")
        self.assertEqual(r["decider"],"owner"); self.assertEqual(r["path"][-1],"owner")
        self.assertEqual(h.escalate("worker","deadlock")["decider"],"coordinator")
    def test_handoff_contract(self):
        self.assertFalse(h.Handoff(task="x").validate()["valid"])
        ok=h.Handoff(task="t",outcome="o",context="c",constraints="k",deliverable="d",verification="v",budget=1,stop_conditions="s")
        self.assertTrue(ok.validate()["valid"])
    def test_verify_claim_family(self):
        self.assertFalse(h.verify_claim("c",[])["verified"])
        self.assertFalse(h.verify_claim("c",["e"],"claude","claude")["verified"])
        self.assertTrue(h.verify_claim("c",["e"],"qwen","claude","gpt")["verified"])
    def test_arbitrate_safety_veto_and_tie(self):
        r=h.arbitrate_branches([{"name":"a","evidence_score":9,"safety_violations":1},{"name":"b","evidence_score":5}])
        self.assertEqual(r["winner"],"b")
        r=h.arbitrate_branches([{"name":"a","evidence_score":5},{"name":"b","evidence_score":5}])
        self.assertIsNone(r["winner"]); self.assertEqual(len(r["tied"]),2)
    def test_retry_identical_stops(self):
        p=h.RetryPolicy(); p.record_failure("x")
        self.assertEqual(p.record_failure("x")["action"],"stop")
    def test_bus_dead_letter(self):
        bus=h.MessageBus(max_attempts=2); mid=bus.publish("t",{"a":1})
        m=bus.claim("t"); bus.nack(m["id"]); m=bus.claim("t"); bus.nack(m["id"])
        self.assertEqual(bus.stats()["dead_letter"],1)
    def test_shared_memory_conflicts(self):
        mem=h.SharedMemory(); mem.write("premise:x","v","owner")
        self.assertFalse(mem.write("premise:x","w","worker")["written"])
        self.assertFalse(mem.write("k","v","worker",expected_version=5)["written"])
        self.assertTrue(mem.write("k","v","worker",expected_version=0)["written"])
    def test_allocator_and_tracer_and_eval(self):
        a=h.ResourceAllocator(100); self.assertTrue(a.allocate("worker",40)["allocated"])
        self.assertFalse(a.allocate("worker",1)["allocated"])
        t=h.Tracer(); s=t.start("w1","worker","task"); t.end(s)
        self.assertEqual(t.summary()["spans"],1)
        ev=h.live_eval([{"layer":"worker","ok":True,"evidence":True,"cost":1,"latency_s":2}])
        self.assertEqual(ev["worker"]["success_rate"],1.0)
        self.assertEqual(ev["judge"]["status"],"unmeasured")
    def test_deadlock_starvation(self):
        self.assertTrue(h.detect_deadlock({"a":"b","b":"a"})["deadlock"])
        self.assertFalse(h.detect_deadlock({"a":"b"})["deadlock"])
        r=h.detect_starvation([{"id":1,"enqueued_ts":0,"layer":"worker"}],now=7200)
        self.assertEqual(r["count"],1)

if __name__=="__main__":
    unittest.main()
