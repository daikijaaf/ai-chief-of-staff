# Dynamic evolution chain

Chain steps reorder by impact, uncertainty, risk, input credibility and
cost. Priority = impact x (0.5 + uncertainty) x (1.2 - 0.7 x
credibility) x (0.7 + 0.6 x risk) / sqrt(cost_minutes); inputs in
[0,1]. Credibility < 0.5 with uncertainty > 0.6 deepens (cost x1.8);
credibility > 0.8 with uncertainty < 0.25 and risk < 0.4 skips light
(cost x0.2). Time budget is a hard cap including the first step.
Spending/external sending/irreversible/people-contract steps route to
owner decision, never auto-run, and block dependents transitively.
Default chain has parallel branches so per-step inputs actually
reorder it; uniform inputs yield one order. Credibility comes from
modules/credibility.py. Scheduler: modules/chain.py. Self-verification:
docs/30-chain-self-verification.md.
