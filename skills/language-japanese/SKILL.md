---
name: language-japanese
description: Japanese: keigo, business writing, plain language
category: Language
runnable: modules/language.py tripwires + starter/eval/language_eval.py
---

# Japanese: keigo, business writing, plain language

## Workflow
1. Audience/register first: keigo (sonkeigo/kenjougo/teineigo), business polite, plain, casual; never mix levels in one document.
2. Conclusion first, short sentences, no em-dash, no AI-feel filler, numbers with units.
3. Requests softened (itadakemasu ka), refusals with alternative, apology scope exact.
4. Owner writing rules override generic style; corrections become gold.

## Quality gates
- Register/tone check (modules/language.py) is a tripwire, not proof.
- Premise/negation scope preserved; owner corrections are human gold.
- External sending owner-approved; private text never to free routes.

## Metrics
Owner corrections per language; extraction accuracy/recall per language
(docs/LANGUAGE-EVAL.md); real-chat per-language accuracy unmeasured.

## Standing stops
Spending, external sending, irreversible, people/contract: owner.
