---
name: language-korean
description: Korean (Hangul): speech levels (jondaenmal); age/status-sensitive address
category: Language
runnable: modules/language.py + modules/human_dimensions.py tripwires
---

# Korean: register, extraction, localization

## Workflow
1. Register first: speech levels (jondaenmal); age/status-sensitive address. Never mix formality levels in one document.
2. Extraction markers/negation in modules/human_dimensions.py; template eval is a ceiling, natural accuracy unmeasured until human gold.
3. Localize dates, numbers, holidays, dietary/etiquette premises per country registry; confirm with individual.

## Quality gates
- Preflight spec + premise attack with fates for substantial work.
- General knowledge labeled with source + uncertainty; observed vs estimate separated; unmeasured is not healthy.
- Never infer an individual's dimension (language, nationality, religion, culture, generation, family, accessibility, socioeconomic) from group signals; self-declared only.
- Corrections become human gold; dataset labels weighted one-source-one-vote.

## Metrics
Owner corrections; labeled dataset counts; eval accuracy where measured (template ceiling labeled); gap candidates closed per supervisor cycle.

## Standing stops
Spending, external sending, irreversible decisions, people/contract matters: owner. Private data never to free routes. No pirated/private scraping; license gate before ingest.

