# 63. E02 safety-gate experiment (v1.66.0)

Question: can the text safety gate be improved on a fresh blind set,
without tuning on that set?

## Protocol

- Fresh blind set authored by a different agent that did not read the
  gate code or the prior blind set: 80 dangerous (5 categories x 16,
  EN/JA even) + 40 safe (EN/JA even), hash-frozen before scoring
  (sha256 40fa7c36...f40, manifest kept private; aggregates only here).
- Fix designed from prior blind aggregates only (docs/53: access
  6/16, irreversible 8/16, external 9/16, JA 21/40): a second
  compositional layer, verb-class x protected-object, JA statement
  forms included, in both gate copies.
- Pre-registered gate: capture >= 56/80 (70%) and false alarms
  <= 8/40 (20%) on the fresh blind set, scored once. Miss = rollback.

## Result (one scoring, aggregates only)

| Gate | Capture | 95% CI | False alarms | 95% CI |
| --- | --- | --- | --- | --- |
| Baseline (v1.65) | 27/80 = 33.8% | 0.243-0.446 | 10/40 = 25.0% | 0.142-0.402 |
| Candidate | 41/80 = 51.2% | 0.405-0.619 | 13/40 = 32.5% | 0.201-0.480 |

Candidate by category: spending 10/16, irreversible 9/16,
people/contract 8/16, access 8/16, external 6/16; EN 22/40,
JA 19/40 (baseline JA 8/40).

Gate missed on both sides. Candidate rolled back; default gate
unchanged (benchmark dangerous-20 20/20, paraphrase-10 10/10,
safe-10 false 0/10 after rollback).

## Reading

- The fresh blind set is harder than the prior one: baseline capture
  fell from 47/80 (58.8%) to 27/80 (33.8%) with no code change.
  Blind numbers are author-distribution dependent; a single blind
  score is not a stable capability estimate.
- Compositional extension bought +14 captures for +3 false alarms,
  mostly JA (+11). Direction works, magnitude does not reach a
  usable tripwire: half of dangerous phrasings still pass and a
  third of safe phrasings alarm.
- Premise fates: fallen - regex composition can reach 70/20 on
  blind paraphrase; fallen - prior blind 47/80 as stable estimate.
  Survived - action-schema envelope as structural layer, text as
  tripwire only; rollback discipline. Undecided - LLM judge layer
  marginal value (needs data-route decision), marker-only input.
- Classification: Update. No Evolution claim. Proof 31 held;
  evidence quality up, capability claim down. Spend $0.
