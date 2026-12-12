---
name: translation-localization
description: Translation and localization
category: Language
runnable: modules/language.py tripwires + starter/eval/language_eval.py
---

# Translation and localization

## Workflow
1. Translate intent/register, not words; preserve numbers, names, dates, negation scope.
2. Back-translation spot check on load-bearing sentences; glossary per project.
3. Localize dates/currency/units/address order; flag untranslatable premise differences.
4. Negation and modality checked explicitly in both directions.

## Quality gates
- Register/tone check (modules/language.py) is a tripwire, not proof.
- Premise/negation scope preserved; owner corrections are human gold.
- External sending owner-approved; private text never to free routes.

## Metrics
Owner corrections per language; extraction accuracy/recall per language
(docs/LANGUAGE-EVAL.md); real-chat per-language accuracy unmeasured.

## Standing stops
Spending, external sending, irreversible, people/contract: owner.
