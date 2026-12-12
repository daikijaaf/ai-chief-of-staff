# 16. Human psychology layer

Psychological factors are explicit state variables, not vibes and not
diagnoses. Implementation: `starter/chief/psych.py`, standalone copy
`modules/psych.py`, CLI `psych-observe / psych-correct / psych-state /
psych-check / psych-report-plan / psych-premise-check`.

## Taxonomy (13 domains, 55 variables)

Cognition biases, motivation, emotion/affect, fatigue/energy, attention,
habit, identity/values, social/status, loss aversion/risk, temporal
discounting, trust, reactance/autonomy, grief/stress. Each variable has
observable signals and allowed interventions in `TAXONOMY`. This is
explicit coverage, not completeness: developmental history,
culture-specific norms and neurodiversity are not modeled.

## Rules enforced in code

- No signal, no state claim. Every observation requires an observable
  signal, a source (owner / observed / system) and a confidence.
- Unobserved variables report `unmeasured`; values decay with age toward
  `stale`. There is no default personality.
- Owner correction outranks observation and system inference, always.
- Sensitive attributes (race, religion, political opinion, sexual
  orientation, health/mental-health diagnosis, disability, IQ/EQ, ...)
  are refused as variables. No clinical inference, ever.
- Dark patterns are refused as interventions: urgency pressure, guilt,
  shame, loss-only framing, fear amplification, hidden defaults,
  fatigue exploitation, status pressure, addictive loops.
- Interventions are transparent and owner-benefiting only: defer,
  shorten, batch, present options, show both gain and loss frames,
  hold the decision queue, state what is not urgent.

## Integration

- Owner state ledger: append-only observations, thought-linked
  (`thought_id`), correctable, coverage reported honestly.
- Decision proxy: `proxy_psych_check` tightens only. High fatigue /
  stress + irreversible decision defers to a rested owner; overwhelm
  holds non-urgent decisions; reactance switches directive to options;
  loss-only framing must be reframed with both frames. It never
  authorizes execution.
- Reporter: `reporter_plan` adapts timing/length/tone from measured
  fatigue, overload and frustration signals only.
- Premises: `premise_psych_check` flags asserted psychological claims
  ("the owner is lazy") as unverified premises without a signal.

## Premise attack

See `PREMISE_ATTACK` in the module. Summary of fates: 0..1 variables
survived only as signal-strength bookkeeping, never traits; observation
survived only with code-enforced anti-manipulation bans; taxonomy
completeness fell; owner-correction sufficiency is undecided; tone/timing
adaptation survived only where disclosed, reversible and limited.

## Limits

Inner state cannot be measured directly. Signals are proxies with
alternative explanations; confidence and decay are bookkeeping, not
calibration. Accuracy against owner self-report is unmeasured until the
owner labels/corrects enough observations to score it.
