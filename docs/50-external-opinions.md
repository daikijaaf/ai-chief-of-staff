# External opinions on soul81 / vessel90 / proof31

2026-12-12, v1.55.0. Anonymized brief only, no private data.
Collected: Claude Opus (API) 34/100; free gateway GPT-class
24 and 28/100 (two runs); free Llama-3.2-3B 40 and 20/100
(two runs, small model unstable, one misread the brief). Two free routes failed
(429; malformed response) and are recorded as failures, not
opinions. Browser Claude/Gemini/GPT opinions were not collected
in this run (browser-operator work); API/free routes above are
what was actually obtained. External scores 20-40 replace the
stale external 71 as the honest outside view of capability;
71 was an earlier design-weighted score, not capability.

## Winning opinions (consensus, reflected in code)

- Real evaluation is the release gate: zero valid human gold,
  unmeasured real-chat precision/recall, below-baseline
  prediction make capability claims ungrounded. Build held-out
  real-task evaluation, blinded human judgment, baseline and
  human comparison; synthetic/proxy never substitutes.
- Measure owner-link hit rate: log correct outcomes, not only
  corrections; without it purpose claims are decorative
  (modules/opinion_gate.py link_hit_rate).
- Freeze proliferation: no new role/skill/dimension/gate/layer
  without a named proof hole, measurement plan, and external
  evidence source (proliferation_allowed). Complexity was
  hiding incapacity.
- Degrees demoted unless operational: a score that cannot say
  what moves it, what it predicts, and where it was validated
  is an uncalibrated internal index, not capability reporting
  (degree_report). Soul81/vessel90 are demoted by this rule;
  proof31 stays the cap on claims.
- Synthetic-only training blocked until >=50 human-validated
  examples in the mix (training_allowed): Goodhart otherwise.
- Autonomy scoped by demonstrated competence + reversibility,
  not by entrustment (autonomy_scope): entrustment is intent,
  reliable delegation is a hypothesis to validate.
- Cycle frequency is not progress: a cycle runs only to test a
  falsifiable claim against external evidence, else build the
  evaluation set (cycle_worth_running).
- Test under realistic constraints: quality-adjusted
  throughput with real providers/failures, not simulated
  parallelism alone; "not slower than human" needs a defined
  task set and measured human comparison.

## Losing opinions (rejected, with reasons)

- Meta-learning / evolutionary algorithms / more diverse
  synthetic data augmentation (Llama-3B): more unmeasured
  complexity and synthetic volume; the opposite of the
  consensus and of measured evidence (volume is not evidence).
- Cut to 3-4 roles / 20 skills (Claude): direction accepted as
  freeze + task-completion benchmark, arbitrary counts
  rejected; no evidence those numbers are optimal, and cutting
  measured-working parts without a benchmark is also guessing.
- Abolish separate soul/vessel/proof evolution (Claude premise
  attack): partial accept. Orthogonality is false; proof
  weakness blinds soul/vessel detection. Reflected as the
  integration rule above (proof caps and demotes the others),
  not abolition: separate loops with a proof gate over all.
- Vague "human-centric metric" replacement (Llama-3B):
  rejected as undefined; operational-definition rule adopted
  instead.

## Premise fates

- Fallen: entrustment establishes reliable delegation; degrees
  are capability; cycle frequency is progress; external 71
  describes current capability.
- Survived: proxy guard, weakest-link cap, correction
  superiority, freeze rule (now strengthened).
- Undecided: optimal role/skill counts, link hit rate value,
  human-comparison task set.

Degrees: soul81 vessel90 proof31 held as internal indices,
demoted from capability claims; external capability view
20-40. Spend: one Opus API call (~479 output tokens) plus a
Fable call that returned empty (thinking budget); free routes
$0. Estimate: first degree-moving result days (estimate),
gated by human labels, unchanged.
