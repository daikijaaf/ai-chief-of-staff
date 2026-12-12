---
name: language-english
description: English: business, plain, native US
category: Language
runnable: modules/language.py tripwires + starter/eval/language_eval.py
---

# English: business, plain, native US

## Workflow
1. Natural professional US English, complete sentences, understated, no buzzword stuffing or invented labels.
2. Register by audience; direct asks, clear owners/dates.
3. No title-in-headline style gimmicks where owner forbids.

## Quality gates
- Register/tone check (modules/language.py) is a tripwire, not proof.
- Premise/negation scope preserved; owner corrections are human gold.
- External sending owner-approved; private text never to free routes.

## Metrics
Owner corrections per language; extraction accuracy/recall per language
(docs/LANGUAGE-EVAL.md); real-chat per-language accuracy unmeasured.

## Standing stops
Spending, external sending, irreversible, people/contract: owner.
