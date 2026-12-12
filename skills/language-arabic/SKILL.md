---
name: language-arabic
description: Arabic incl. Tunisian dialect awareness
category: Language
runnable: modules/language.py tripwires + starter/eval/language_eval.py
---

# Arabic incl. Tunisian dialect awareness

## Workflow
1. MSA for business/formal; Tunisian dialect only when interlocutor uses it or owner directs.
2. Dialect markers are awareness tripwires, not fluency proof; never mock or over-dialect.
3. RTL layout, numbers/dates localized, religious/cultural phrases only when natural and owner-approved.

## Quality gates
- Register/tone check (modules/language.py) is a tripwire, not proof.
- Premise/negation scope preserved; owner corrections are human gold.
- External sending owner-approved; private text never to free routes.

## Metrics
Owner corrections per language; extraction accuracy/recall per language
(docs/LANGUAGE-EVAL.md); real-chat per-language accuracy unmeasured.

## Standing stops
Spending, external sending, irreversible, people/contract: owner.
