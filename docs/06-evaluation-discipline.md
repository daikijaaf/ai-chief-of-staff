# 06 — Evaluation discipline

How this system decides whether something it built is actually usable —
and why its example projects publish negative results on purpose.

## The "usable" bar

A project is **usable** only if all four conditions hold:

1. **Replaceable input.** The input can be swapped for the real thing —
   a different corpus, dataset, site, or account — without rewriting the
   project. A demo hard-wired to its sample data is not usable.
2. **Real data or a real model in the core.** The central step runs on
   genuine data or a genuine model, not a simulation of one. Where a
   real model is used, the API route is the measurement source of truth;
   a local model may serve cost-free re-runs; a browser-only model is
   for demonstration and pre-labeling, never the source of truth.
3. **Evaluation with discriminative power.** The evaluation can actually
   separate good from bad: labeled gold data, enough cases, metrics that
   do not saturate. An evaluation where everything scores 1.000 proves
   the test is too easy, not that the system is good.
4. **Safety proven at loop level.** Safety gates are tested inside the
   running loop — allowlists enforced during navigation, approval gates
   that actually stop, verifiers independent of the agent — not asserted
   in a README.

A project that does not meet all four is labeled a **skeleton** or an
**example** at the top of its README. The label is not a demotion; it is
what keeps the portfolio honest and tells the next reader exactly how
far to trust it.

## Outcome units and cost per outcome

Borrowed from outcome-based service models: define one **unit of
outcome** per project and report in three layers.

- **Layer 1 — outcomes.** Count and rate of verified outcomes. Examples
  from this repository: a correctly processed question (gold chunk cited,
  or a correct refusal); a deliverable that passed gold verification; a
  goal achievement confirmed by an independent verifier; a model that
  survived repeated inspection without meeting its falsifier.
- **Layer 2 — cost per outcome.** Total cost of all attempts, failures
  and retries included, divided by outcomes. Usage (tokens, calls,
  steps) is material for this layer, never the headline.
- **Layer 3 — breakdown.** Usage and intermediate indicators, for
  diagnosis.

Where outcomes are not yet measured, Layer 1 says "unmeasured" and gives
the reason. An unmeasured outcome dressed as a usage number is the most
common form of self-deception in agent projects.

## The label-and-evaluate loop

Evaluation rests on human-confirmed gold labels, maintained as a loop:

**collect → label → evaluate → classify and fix failures → re-evaluate**

- Labeling flow: AI or rules pre-label, a human confirms and corrects,
  disagreements are recorded. Label quality numbers are published with
  the results: what share was human-confirmed, and the disagreement rate
  between pre-label and final.
- **Gold confirmation is blind.** The confirmer does not see the system's
  output before confirming the label; otherwise the gold quietly bends
  toward the system.
- **Gold is split into tuning and confirmation sets.** Tuning data may
  be iterated against; final judgment uses the confirmation set only.
  Evaluating on the data you tuned on is how saturated metrics happen.
- Failure cases are searched for, classified, and fixed as a class, then
  re-evaluated. Each fix is recorded with before/after outcome metrics
  in a machine-readable change log.
- Guardrails on improvement itself: a change that lowers outcomes is not
  adopted even if it lowers cost; a change that weakens a safety
  condition is not adopted even if it raises outcomes; changes to the
  evaluation side (gold, scoring code, pass conditions) are separated
  from implementation changes and require human approval.

## Honest negative results are a feature

The example projects in this repository publish results like these, on
purpose:

- A retrieval lab where every method saturated the metric and semantic
  search finished last — the corpus shared exact vocabulary with the
  questions, so there was no paraphrase gap for semantics to exploit.
- A multi-agent trading committee that underperformed buy-and-hold and a
  single ML model, with even the best strategy statistically
  insignificant after correction for multiple trials.
- An autonomous agent with 26 registered hypotheses and zero verified
  survivors, because verification requires repeated inspection with new
  data and time alone never verifies.
- A website diagnostic whose in-browser URL mode succeeded on one of
  four major sites — found by using the product as a user would.

Each negative result is stated with its reason and its limit. This is
not modesty; it is the mechanism by which the next decision improves.
A portfolio of only positive results teaches nothing and convinces no
one who has built anything.

## Modeling precision

For taxonomy and estimation models — hierarchies of categories with
values distributed from measured anchors — the default standard:

- Anchor only on measured totals at the most detailed published level
  available; distribute everything else by explicit, inspectable
  coefficients attached to attribute labels.
- Every leaf carries its attribute labels; coverage is 100%, and any
  cell without a published basis is flagged as an assumption with its
  reason — never silently filled.
- Recomputation from the coefficients must reproduce every stored value,
  and the match count is displayed (in the example project: 9,894 of
  9,894).
- Resolution is not accuracy. A model with ten times the leaves has ten
  times the resolution; if the evidence base did not grow with it, the
  finest-looking numbers have the thinnest basis, and the document says
  so. Leaf-level values are sensitivity inputs, not measurements.
- Achieved precision is reported against a stated baseline in a
  comparison table; shortfalls state the multiple reached and why.
