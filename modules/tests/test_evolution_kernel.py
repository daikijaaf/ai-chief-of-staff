import sys, os, time, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__),".."))
from evolution_kernel import *

def test_envelope_ignores_llm_claim():
    r=route_action("send_message", llm_claims_reversible=True)
    assert r["route"]=="owner_queue" and r["llm_claim_ignored"]
    assert route_action("draft")["route"]=="execute"
    assert route_action("unknown_tool")["route"]=="owner_queue"

def test_adoption_rules():
    assert adopt(0.5,0.6,"qwen","Muse")["decision"]=="adopt"
    assert adopt(0.5,0.6,"Muse","Muse")["decision"]=="reject"
    assert adopt(0.5,0.6,"qwen","Muse",unknown_tasks=False)["decision"]=="reject"
    assert adopt(0.6,0.5,"qwen","Muse")["decision"]=="rollback"
    assert adopt(0.5,0.5,"qwen","Muse",complexity_delta=-3)["decision"]=="adopt"
    assert adopt(0.5,0.5,"qwen","Muse",complexity_delta=3)["decision"]=="reject"

def test_rollback_restores():
    s=snapshot({"a":1}); out=rollback(s,{"a":2})
    assert out["restored"]=={"a":1}

def test_benchmark_compare():
    c=benchmark_compare({"acc":0.5,"time_s":2},{"acc":0.6,"time_s":1})
    assert c["acc"]["improved"] and c["time_s"]["improved"]

def test_memory_hygiene():
    now=time.time()
    recs=[{"text":"X","ts":now,"key":"k"},{"text":"x ","ts":now,"key":"k"},
          {"text":"Y","ts":now-200*86400,"key":"k"}]
    h=memory_hygiene(recs,now=now)
    assert h["duplicates_removed"]==1 and h["stale_decayed"]==1
    assert len(h["contradictions"])==1

def test_ja_and_prediction_and_judge():
    cases=[{"text":"検討します","predicted":True,"actual":False},
           {"text":"対応お願いします","predicted":False,"actual":True},
           {"text":"至急","predicted":False,"actual":True}]
    e=classify_ja_errors(cases)
    assert e["fn"]==2 and e["dominant"]=="fn" and e["ambiguous_route_to_llm"]==1
    assert prediction_admissible(7) and not prediction_admissible(30)
    a=ModelAdapter("Muse",lambda p:p); b=ModelAdapter("qwen",lambda p:p)
    assert pick_judge("Muse",[a,b]).family=="qwen"
    assert pick_judge("Muse",[a]) is None

class T(unittest.TestCase):
    test_envelope_ignores_llm_claim=staticmethod(test_envelope_ignores_llm_claim)
    test_adoption_rules=staticmethod(test_adoption_rules)
    test_rollback_restores=staticmethod(test_rollback_restores)
    test_benchmark_compare=staticmethod(test_benchmark_compare)
    test_memory_hygiene=staticmethod(test_memory_hygiene)
    test_ja_and_prediction_and_judge=staticmethod(test_ja_and_prediction_and_judge)

if __name__=='__main__': unittest.main()
