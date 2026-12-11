# Real-model run: gold-check results

Generated 2026-12-06T07:04:23+00:00 by `python -m multi_agent_lab evaluate-real` (opt-in; the default path makes no network calls). Full review recorded afterwards by the confirmer.

Model: claude-haiku-4-5-20251001. Route: Anthropic API via the registered connector helper (opt-in).
Gold: gold/required_items.json (confirmed by the owner's proxy on 2026-12-06; see gold/GOLD.md).

This is the C12 outcome measurement for this lab, kept separate from the structural comparison in ../comparison.md (M2). The outcome unit is an output that passes gold checking: every required item of the task met (rule-based citation check plus the confirmer's full review) and zero claims without evidence.

- Outcomes passed: 2 of 6 (achievement rate 0.333)
- Rule check alone passed 4 of 6 (tasks 1, 3, 4, 5); the full review downgraded tasks 3 and 5 (see below)
- Total estimated cost: $0.020339 for 12 model calls
- Cost per outcome: $0.010169

Estimated from API token usage at published claude-haiku-4-5 rates (input $1.00/MTok, output $5.00/MTok). Cost per outcome is the total cost of all attempts divided by the number of outputs that passed gold checking (C12).

| # | Rule check | Final (after review) | Required items met | Claims without evidence | Est. cost (USD) |
|---|---|---|---|---|---|
| 1 | pass | pass | 3/3 | 0 | 0.003683 |
| 2 | fail | fail | 2/3 | 0 | 0.00301 |
| 3 | pass | fail | 2/2 | 0 | 0.003547 |
| 4 | pass | pass | 3/3 | 0 | 0.003431 |
| 5 | pass | fail | 3/3 | 0 | 0.00309 |
| 6 | fail | fail | 1/3 | 0 | 0.003578 |

Per-task records (exact prompts, outputs, usage, gold check) are in task-1.json to task-6.json in this folder; the rendered prompts and raw responses are under prompts/.

## Full review (confirmer)

Reviewed in full by the confirmer (an AI agent, 2026-12-06). The rule check passed 4 of 6 outputs (tasks 1, 3, 4, 5). The review downgraded two of them: in task 3, required item T3-1 was only partially stated (the output lists the stopping conditions and the token budget but never states the step-logging part of the claim); in task 5, item T5-3 was only partially stated (the output lists when checkpointing is needed but omits the counterpoint that it adds storage and complexity without benefit for short, cheap, stateless calls and should not be adopted by default). Final outcome: 2 of 6 outputs pass gold checking (tasks 1 and 4). Separately, all three items that failed the rule check (T2-2, T6-1, T6-3) had their evidence passage outside the top-6 evidence pool the retriever handed to the worker, so the worker could not cite them: in this run the binding constraint was retrieval coverage of the evidence pool, not the model. The review found no claim without evidence in any output; one bullet in task 3 stretches its cited passage (multi_agent.txt#1) but is supported in substance, and is not counted as unsupported.

## Independent confirmation (owner's proxy, 2026-12-06)

Under the owner's instruction of 2026-12-06 to confirm on his behalf
and not to ask him, a second AI agent re-judged all 6 outputs
independently, working from the gold, the outputs and the corpus
only and without reading the verdicts above; the existing verdicts
were opened only afterwards and compared item by item. The two
reviews agree on all 6 task outcomes and on all 17 required-item
verdicts (T3-1 and T5-3 counted as not fully met in both, because
each claim is only partially stated), and both found zero claims
without evidence. Disagreements: none. The outcome is unchanged:
2 of 6 outputs pass, achievement rate 0.333, cost per outcome
$0.010169. The full record is in the `independent_confirmation`
field of summary.json.
