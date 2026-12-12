# External review application: four loops, KPI baselines

External review of v1.62 adopted in direction, scores rejected as
qualitative. No new layers: existing functions reorganized into four
loops (autonomy, execution, learning, evolution) over a common base
(memory, authority, budget, state, audit).

Adopted: close the autonomous discovery loop (measure first), improve
evaluation methods while owner values/authority/safety stay immutable,
separate subjective from objectively verifiable decisions, measure real
task outcomes beside self-improvement, ablation of roles/dimensions/
pseudo functions, recovery verification, owner intervention count as a
primary KPI, unproven-safety actions stay sandbox/proposal only.
Held: credibility calibration (resolved predictions insufficient),
maturity level estimate, three-track isolation cost.
Rejected: review scores as capability evidence.

Implemented v1.63.0: modules/kpi_baseline.py. KPI registry with honest
unknowns (None, never zero): intervention-free completion, discovery
valid rate, extractor recall 0/48, dangerous block 47/80, auto
recovery, unknown-task success, unattended uptime, cost per success,
decision backlog 45. Ablation plan generator (disable one component,
keep only if unknown-task metric drops). Recovery test (save state,
simulate session loss, restore, verify identity). 5 tests pass.
Proof 31 held.
