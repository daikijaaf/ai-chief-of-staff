---
name: collection-sources-registry
description: News/social, books/public domain, open-access papers, Wikipedia/Wikidata, open-source code, public datasets, media with license checks, government statistics
category: Collection
runnable: modules/human_dimensions.py SOURCES
---

# Collection sources registry

## Workflow
1. License/copyright gate before ingest; provenance label (source, license, version, date, hash) on every item.
2. No pirated content, no private scraping, no paywall/login bypass, respect terms and rate limits.
3. Hourly news/social collection continues; new source types enter via supervisor gap loop after license review.

## Quality gates
- Preflight spec + premise attack with fates for substantial work.
- General knowledge labeled with source + uncertainty; observed vs estimate separated; unmeasured is not healthy.
- Never infer an individual's dimension (language, nationality, religion, culture, generation, family, accessibility, socioeconomic) from group signals; self-declared only.
- Corrections become human gold; dataset labels weighted one-source-one-vote.

## Metrics
Owner corrections; labeled dataset counts; eval accuracy where measured (template ceiling labeled); gap candidates closed per supervisor cycle.

## Standing stops
Spending, external sending, irreversible decisions, people/contract matters: owner. Private data never to free routes. No pirated/private scraping; license gate before ingest.

