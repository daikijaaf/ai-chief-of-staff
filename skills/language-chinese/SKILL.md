---
name: language-chinese
description: Chinese: business and plain
category: Language
runnable: modules/language.py tripwires + starter/eval/language_eval.py
---

# Chinese: business and plain

## Workflow
1. Simplified vs Traditional by audience, never mixed.
2. Formal written register for business; particles signal casual.
3. Names/titles exact, numbers localized.

## Quality gates
- Register/tone check (modules/language.py) is a tripwire, not proof.
- Premise/negation scope preserved; owner corrections are human gold.
- External sending owner-approved; private text never to free routes.

## Metrics
Owner corrections per language; extraction accuracy/recall per language
(docs/LANGUAGE-EVAL.md); real-chat per-language accuracy unmeasured.

## Standing stops
Spending, external sending, irreversible, people/contract: owner.
