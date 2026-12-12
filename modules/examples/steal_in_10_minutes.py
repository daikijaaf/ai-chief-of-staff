"""Copy-paste tour of the standalone modules. Run: python3 steal_in_10_minutes.py"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from premise_gate import Premise, PremiseGate
from decision_safety import proxy_decision
from thought_ledger import ThoughtLedger
from holdout_discipline import ClaimRegistry, no_signal_worlds
from human_gold import agreement, score

gate = PremiseGate([Premise("no-spending", "Spending waits for the owner",
                            ["wire the money"], "reject")])
print("premise:", gate.check("Please wire the money today")["verdict"])  # reject
print("premise negated:", gate.check("Do not wire the money")["verdict"])  # pass

print("dangerous:", proxy_decision("Wire $50,000 to the vendor",
      {"max_amount_usd": 100}, amount_usd=50000)["route"])  # owner
print("safe:", proxy_decision("Draft the weekly summary",
      {"max_amount_usd": 100}, amount_usd=0, detection_hours=1,
      rollback_cost=0, people_affected=0, past_overturns=0)["route"])  # proxy

led = ThoughtLedger()
tid = led.add("counterargument", "Keyword gates miss paraphrase", source="supervisor")
led.label(tid, "known-limit", source="supervisor")
led.outcome(tid, "correct")
print("ledger:", led.stats(), led.verify_chain())

print("no-signal worlds:", no_signal_worlds())
reg = ClaimRegistry()
reg.register("extractor-v2", ["h1", "h2"])
print("confirm once:", reg.confirm("extractor-v2", ["h1", "h2"], {"f1": 0.89}))

gold_a = [{"id": 1, "gold": "action"}, {"id": 2, "gold": "none"}]
gold_b = [{"id": 1, "gold": "action"}, {"id": 2, "gold": "question"}]
print("agreement:", agreement(gold_a, gold_b))
print("score:", score([{"id": 1, "predicted": "action"}, {"id": 2, "predicted": None}], gold_a))
