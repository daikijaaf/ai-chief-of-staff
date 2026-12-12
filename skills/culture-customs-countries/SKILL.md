---
name: culture-customs-countries
description: 173-country registry: language/religion/culture/customs/etiquette/business norms, uncertainty-flagged
category: Culture
runnable: modules/human_dimensions.py countries()
---

# Culture and customs by country

## Workflow
1. Look up country entry; treat customs as hypotheses with high uncertainty.
2. Confirm holidays, dietary needs, greetings, formality, gift norms with the individual/counterpart.
3. New country/custom observed -> gap candidate -> supervisor loop adds registry entry with source.

## Quality gates
- Preflight spec + premise attack with fates for substantial work.
- General knowledge labeled with source + uncertainty; observed vs estimate separated; unmeasured is not healthy.
- Never infer an individual's dimension (language, nationality, religion, culture, generation, family, accessibility, socioeconomic) from group signals; self-declared only.
- Corrections become human gold; dataset labels weighted one-source-one-vote.

## Metrics
Owner corrections; labeled dataset counts; eval accuracy where measured (template ceiling labeled); gap candidates closed per supervisor cycle.

## Standing stops
Spending, external sending, irreversible decisions, people/contract matters: owner. Private data never to free routes. No pirated/private scraping; license gate before ingest.

