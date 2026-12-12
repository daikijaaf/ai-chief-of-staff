# Scorecard — honest self-assessment

Scored against the rubric the package set for itself. Evidence links
are to files, tests, or measured output. Scores are not inflated: where
a dimension is still weak, it says so. Revised 2026-12-12 at v1.57.0. Degrees: soul 81, vessel 90, proof 31
(docs/39, docs/49, docs/50). The dimension table below is the v1.23.0
self-assessment, kept as history; LLM/self scores on this page are
not reproducible measurements and are not headline claims.

Current state: 12 roles, thought-level ledger (318 thoughts in the
live pilot aggregate), premise table (15 premises), weighted labels,
dialectic conversation engine, competition wins integrated from four
independent AI reviews (Claude browser, Claude API, GPT, Gemini),
free no-registration judge routes in three model families, ~2.5M
labeled synthetic lines, and a LoRA training pack ready but not yet
trained. None of that is proof of intelligence; it is machinery plus
measurements, most of them synthetic.

| Dimension | Weight | Score | Evidence |
| --- | ---: | ---: | --- |
| Coverage | 15% | 96 | 13 chapters including autonomous-company capstone; 12 roles implemented as write-permissions and dialectic participants; thought/premise/label/event ledgers; decision proxy tiers; market/PMO/executive-office design |
| Readability / entry | 15% | 88 | START-HERE three paths, chapter index, architecture diagram; lowered because v1.13-v1.23 machinery (competition wins, provider router, training pack) has outgrown the entry docs |
| Evidence | 20% | 68 | 276 starter + 344 module tests; extraction measured on synthetic/LLM-generated sets (hybrid 0.978/0.989 on 209 natural held-out; original 1M holdout accuracy 0.916, Japanese 0.494 weakest, question 0.164 -> 1.000 after rounds); dangerous-20 proxy routing 0/20 -> 20/20, paraphrase-10 seen suite 10/10, blind holdout 47/80 with false alarms 8/40 (docs/53); live pilot aggregates in PILOT-METRICS. Still: real-chat extraction unmeasured, human gold = 11 corrections, calibration unproven (2 of 80 predictions resolved, Brier 0.2459, calibration error 0.4933), pilot is day-one |
| Reproducibility | 25% | 94 | Stdlib starter, 276+344 tests passing, demo, deploy units, provider router with mock tests and measured no-account endpoints, training pack builder/config/eval. No live tenant exercised; training not yet run (GPU host pending) |
| Anonymization / safety | 10% | 94 | Zero-hit mechanical grep; standing stops; text-reading proxy gate; authority envelope outside the model; family-counting review; private payloads refused on free routes; synthetic data cannot move operational weights |
| Maintenance | 15% | 88 | VERSION/CHANGELOG/CONTRIBUTING/ROADMAP/CI/templates; lowered for single-author two-day history, examples ~81% of files, core.py still large, no third-party use |

**Weighted total: 87 / 100 (self-assessment, revised 2026-12-12;
was 89 before readability/evidence/maintenance were marked down for
complexity growth without matching field evidence).**

## External scores (do not average across rubrics)

- Claude browser review, stricter rubric (evidence and
  claim-implementation weighted heavily, production premise):
  55 -> 63 -> 61 -> 64 -> 66, then **71/100** at v1.20.0 after
  competition fixes were integrated. Its competing implementation
  (crucible, 1,846 lines, 47 tests, no live data) scored **49/100**
  on the same rubric by its own author.
- Independent external review on this rubric (cloned, ran tests/demo):
  **80/100** (Coverage 90, Readability 80, Evidence 65,
  Reproducibility 85, Safety 90, Maintenance 75), at v1.12.
- Claude API / GPT / Gemini competition designs: paper architectures,
  no running code; their winning mechanisms were integrated and
  tested here rather than scored as systems.

The gap between self 87 and Claude 71 is mostly evidence weighting:
the machinery is real and tested, the field proof is not yet there.
The score moves when evidence lands, not when prose improves.

## Remaining gaps (why not 95+, what 100 needs)

1. **Real-chat labels.** Human gold is 11 corrections; extraction
   precision/recall on real chat is unmeasured. Every synthetic
   number above is an upper bound.
2. **Calibration unproven.** 2 of 80 predictions resolved; proven
   requires >=200 resolved and calibration error < 0.1. Prediction
   is logging, not foresight, until outcomes mature.
3. **Japanese weakest.** 0.494 accuracy on the original frozen 1M
   holdout vs 0.916 overall; natural Japanese extraction is the
   binding constraint for the author's own operation.
4. **Paraphrase bypass.** Premise/proxy gates are keyword tripwires:
   blind dangerous phrasings are caught 47/80 (docs/53); the seen paraphrase-10 is 10/10 and not blind. Different-family
   semantic judges are wired and measured on synthetic prompts only.
5. **Pilot duration.** Day-one aggregates, decision queue 45,
   overdue 6, unmeasured 79; no weeks-long outcome series, no
   third-party ramp, no live tenant read.
6. **Training unrun.** LoRA pack ready (train 54,110 / holdout
   10,800, hash-frozen); GPU training and before/after holdout
   scoring pending. Synthetic training may only teach the template
   distribution.
7. **Autonomous company is design, not proof.** Diagnosis/reporting
   core runs; a self-running company has not been piloted.
8. **Two example suites out of CI** (browser-agent-lab,
   multi-agent-langgraph-lab) for third-party dependencies.

100 would require all of these closed with published measurements.
The roadmap sequences them.
