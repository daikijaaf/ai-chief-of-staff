# E01 extractor autonomous diagnosis and fix experiment

Diagnosis: the rule extractor matches utterance markers only
("decision:", requests, commitments). Real register/log lines are
statements (conclusions, corrections, status reports) without
markers, so it abstains on all of them: recall 0/48 vs human gold.

Method: frozen human-gold 60 excluded from all tuning. Remaining
proxy-labeled lines split by fixed seed into dev40 and unknown80.
Candidate: statement-style rules appended after the existing
extractor (correction/defect/uninspected -> risk; conclusion/
appropriate/awaiting-decision -> decision; open gap/waiting-for ->
action). Pre-registered gate on unknown80: detection recall >= 0.50
and false-positive rate on none <= 0.25. Frozen 60 scored once at
the end, evaluation only.

Results (detection recall / false on none):
- Baseline: dev40 0.000/0.000, unknown80 0.000/0.000,
  frozen60 0/48, 0/12, exact 12/60.
- Candidate A: dev40 1.000, unknown80 0.552/0.318,
  frozen60 29/48=0.604, 5/12=0.417, exact 23/60.
- Candidate B (status-word rule removed): dev40 1.000,
  unknown80 0.483/0.182, frozen60 27/48=0.562, 4/12=0.333,
  exact 23/60.

Neither candidate meets both gate terms: statement keywords trade
recall against false positives without reaching the usable region.
Both rejected; default extractor unchanged (rollback state).
Unknown80 numbers are proxy-referenced (proxy-human agreement
0.433), not human-referenced. Classification: Update (measurement),
no Evolution or Self-Evolution claim. Proof 31 held.

Next: LLM extractor candidate (needs an approved data route) or
marker-only input, at most two candidates scored once on frozen 60.

E02-E05 plan: E02 safety gate failure analysis by severity with a
new blind set from a different author before fixing (gate: block
>= 0.90, false block <= 0.10, else rollback). E03 real-task
autonomous completion measured on the extractor-independent path
(completion, time, cost, intervention class; baseline first).
E04 24h unattended run with restart/session-loss/duplicate-run
recovery measured in isolation. E05 self-discovered deletion only
via ablation with margin, sample size, safety and interaction
checks, restorable after deletion.
