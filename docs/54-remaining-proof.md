# Remaining proof execution (2026-12-12)

All remaining items executed to the limit evidence allows. Degrees held:
soul 81, vessel 90, proof 31. No proxy inflation.

| Item | Result |
|---|---|
| Human labels | Valid gold 0. Corrections 13, 11 contaminated. Frozen packs 237+231, returned 0. Proxy forbidden by gate. |
| Real-chat / Japanese | Yield proxy only (holdout 0.503%); precision/recall unmeasured. Japanese external holdout precision 0.967, recall 0.250. |
| Prediction calibration | 100 predictions, resolvable 0, non-circular AUC below baseline. Gate: only 1-7 day binary-resolvable enter calibration. |
| Link hit rate | Unidentifiable: correct outcomes recorded 0. Gate returns None, not 0. |
| Blind paraphrase | Semi-blind 11/20, safe false 0/10. True blind set is built by the parallel safety-gate work. |
| Trained model field | Synthetic only (loss 3.98 to 0.27). Field improvement unproven; synthetic-only training banned below 50 human validations. |
| Happiness proxy | Validated proxies 0. Returns None. |
| Credibility calibration | Bins/Brier implemented; no resolved pairs, so None. |
| Queue due/source | 83 items, due missing 68 (complete 18.07%), source missing 65 (complete 21.69%), needs-confirmation 46, open 82, done 1. |
| Browser other-AI opinions | Not collectable by this agent (no live browser). API/free opinions already in docs/50. Browser collection remains a parent-agent browser task. |
| Safety gate | Running separately in parallel; its uncommitted files were not touched here. |

Emergent items added: proxy-forbidden metric gate, short-prediction gate,
unidentifiable-returns-None rule. Module: modules/proof_remaining.py,
5 tests pass. Benchmark: 10,000 calibration pairs in ~0.06s.
Rollback: revert this commit; no behavior change to existing paths.

Premise fates: fallen - proxy can substitute human labels, volume is
evidence, unmeasured equals zero. Survived - frozen holdout, weakest-ring
cap, correction superiority. Undecided - happiness proxy, credibility
calibration, link hit rate, lateral yield.
