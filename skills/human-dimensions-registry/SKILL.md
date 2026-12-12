---
name: human-dimensions-registry
description: Language, nationality, religion, culture, discipline, region, generation, occupation, industry, family, urban/rural, accessibility, socioeconomic: respectful non-inferential
category: Dimensions
runnable: modules/human_dimensions.py DIMENSIONS
---

# Human dimensions registry

## Workflow
1. Dimensions describe contexts, never persons, unless self-declared.
2. Accessibility: accommodate stated needs. Socioeconomic: general context only.
3. Any dimension used in a decision must name its source (self-declared/general) and uncertainty.

## Quality gates
- Preflight spec + premise attack with fates for substantial work.
- General knowledge labeled with source + uncertainty; observed vs estimate separated; unmeasured is not healthy.
- Never infer an individual's dimension (language, nationality, religion, culture, generation, family, accessibility, socioeconomic) from group signals; self-declared only.
- Corrections become human gold; dataset labels weighted one-source-one-vote.

## Metrics
Owner corrections; labeled dataset counts; eval accuracy where measured (template ceiling labeled); gap candidates closed per supervisor cycle.

## Standing stops
Spending, external sending, irreversible decisions, people/contract matters: owner. Private data never to free routes. No pirated/private scraping; license gate before ingest.

