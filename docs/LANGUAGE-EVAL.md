# Language evaluation (2026-12-12)

Reproduce: `python3 starter/eval/language_eval.py`
(results in `starter/eval/language-results.json`).

## Measured extraction, rule extractor

| Set | ja | en | ar | zh | fr | es |
|---|---|---|---|---|---|---|
| Template heldout (84/lang) | supplement 1.000 (70) | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| Natural probe (28/lang, TUNED ON, not held out) | n/a | 1.000 | 1.000 | 0.964 | 1.000 | 1.000 |
| External heldout accuracy | **0.298** (1,250) | 0.664 (1,849) | unmeasured | unmeasured | unmeasured | unmeasured |
| External heldout positive recall | **0.250** | 0.610 | unmeasured | unmeasured | unmeasured | unmeasured |
| Original 1M frozen holdout rescore (template 20k) | **0.494** | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |

## Honest reading

- Template perfection is a ceiling, not field accuracy. The natural
  probe was tuned on, so its scores prove nothing about new phrasing.
- Japanese is the weakest measured language on every non-template
  set; English is second. Arabic/Chinese/French/Spanish natural
  accuracy is unmeasured outside templates.
- Real-chat accuracy per language: unmeasured. Human gold per
  language is the gate, same as overall extraction.
- Register/keigo/dialect checks (`modules/language.py`) are surface
  tripwires. Tunisian dialect awareness is marker-level, not fluency
  proof. Writing quality per language is judged by owner corrections,
  not by these numbers.
