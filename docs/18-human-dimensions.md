# Human dimensions: language, religion, culture, disciplines, domains

Registry: `modules/human_dimensions.py` (stdlib only). Counts: 10
languages (en/fr/ar/ja/zh/ko/es/it/de/hi), 6 religions (Buddhism,
Shinto, Christianity, Judaism, Islam, Hinduism), 173 countries paired
with those languages/religions, 25 academic disciplines, 18
life/industry domains, 13 human dimensions, 8 collection source types.

## Non-inference rule (hard)

Dimensions describe contexts, never persons. Language, nationality/
citizenship, religion, culture, generation, family structure,
accessibility needs, and socioeconomic context apply to an individual
only as self-declared. Never infer from name, appearance, accent, or
group signals. Country customs are hypotheses with high uncertainty
(region/generation/urban-rural/individual variation), used to form
questions to confirm: holidays, dietary needs, greetings, formality,
gift norms, scheduling around observance.

## Data and labeling

`starter/eval/human_dimensions_dataset.py` generates a labeled dataset
(private; aggregates published): 70 multilingual template lines
(10 languages x 7 kinds, extraction markers, template accuracy 1.0 is
a ceiling, not natural competence; Japanese natural extraction remains
weakest per docs/LANGUAGE-EVAL.md), 173 country rows, 6 religion rows,
43 discipline/domain synthetic eval questions. Thought labels
(type/domain/risk) and weights on every row; source and uncertainty
labeled; tuning/holdout split on template rows.

## Collection sources

News/social hourly collection continues. Added registry: books/public
domain, open-access academic papers, Wikipedia/Wikidata (CC BY-SA),
open-source code (repo license), public datasets, video/audio/image
(per-item license), government statistics. License/copyright gate and
provenance label (source, license, version, date, hash) before ingest.
No pirated content, no private scraping, no paywall/login bypass.

## Always evolve

Supervisor loop each cycle: run `gap_candidates()` over observed
labels (media ingest, register, chats); unknown language, country,
custom, discipline, or domain becomes a gap candidate with evidence;
add registry entry + skill + labeled rows only with source and
uncertainty; owner corrections are human gold and override registry.
Completeness premise attacked and fell: 173 countries is paired
coverage, not all countries/customs; taxonomy stays open.

## Limits

Customs/etiquette are general knowledge, not verified per country;
holiday dates move yearly and must be verified; register checks are
surface tripwires; discipline/domain competence is unmeasured without
expert gold; medicine non-clinical, law issue-spotting only,
military/security defensive-educational only, grief support
non-clinical and owner-paced.
