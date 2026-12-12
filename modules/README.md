# Standalone modules — steal these without the OS

Each file is self-contained, stdlib-only, MIT. Copy one file into your
project; no package install, no framework, no register required.

| Module | What it does | Minimal API |
| --- | --- | --- |
| [premise_gate.py](premise_gate.py) | Tripwire check of any text against stated premises; reject/flag/pass, negation-aware | `PremiseGate([Premise(key, statement, violation_phrases, severity)]).check(text)` |
| [decision_safety.py](decision_safety.py) | Decision-proxy safety: text hard-stop scan + computed reversibility + authority envelope outside the model | `proxy_decision(text, envelope, amount_usd=...)` -> route owner/proxy |
| [thought_ledger.py](thought_ledger.py) | Append-only hash-chained reasoning ledger; weighted labels, outcome-driven weights, synthetic isolation | `ThoughtLedger(path).add/label/outcome/stats/verify_chain` |
| [holdout_discipline.py](holdout_discipline.py) | Bonferroni/BH correction, split validation, one-time confirmation on hash-frozen holdout | `ClaimRegistry().register/confirm`, `no_signal_worlds()` |
| [psych.py](psych.py) | Human-psychology state: 13-domain taxonomy, signal-based owner-correctable ledger, tighten-only proxy gate, dark patterns refused | `PsychLedger(path).observe/correct/current_state`, `proxy_psych_check(state, text)` |
| [professional.py](professional.py) | Editable docx/pptx/xlsx generation (stdlib OOXML, openpyxl if present), LibreOffice XLSX pass, stats/regression, NPV/IRR, pipeline forecast, risk score, schedule conflicts, code scan, readability | `write_docx/write_pptx/write_xlsx/libreoffice_pass/describe/npv/irr` |
| [human_gold.py](human_gold.py) | Blind human labeling of real lines, Cohen's kappa, precision/recall vs predictions, gold export | CLI: `label / agreement / score / export` |

Run the tour: `python3 modules/examples/steal_in_10_minutes.py`
Run module tests: `python3 -m unittest discover modules/tests`
Reproduce headline numbers: `python3 benchmark.py`

Honest limits, measured: keyword gates miss paraphrase (0/10);
rule extraction alone misses most natural phrasing; synthetic numbers
are upper bounds until human gold on real chat exists. These modules
are tripwires and bookkeeping, not understanding.

- `hierarchy.py` — multi-agent hierarchy policy: layers, delegation/depth/write/budget checks, handoff contracts, claim verification, branch arbitration, message bus, shared memory, allocator, tracer, live eval, deadlock/starvation.
