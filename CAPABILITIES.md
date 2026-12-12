# Capabilities map

Every capability built in this project, where it lives, how to run it,
what evidence exists, and its honest limit. Muse operating playbook:
`skills/self-evolving-agent-os/SKILL.md`.

| # | Capability | Code | CLI / entry | Evidence | Limit |
|---|---|---|---|---|---|
| 1 | 12 roles, write permissions enforced | starter/chief/identity.py, dialectic.py | `roles` | tests | roles are permissions, not intelligence |
| 2 | Teams/Outlook ingestion (Graph, webhook, watch) | starter/chief/adapters/ | `graph-import`, `serve`, `watch`, `import` | adapter tests | needs operator session/keys |
| 3 | Media ingestion X/TikTok/Yahoo News, dedupe+label | starter/chief/media.py | `media-ingest`, `media-stats` | tests | browser collection is operator-side; hourly cron template in SKILL |
| 4 | Register / PMO, exactly-once import, conflicts | starter/chief/core.py | `add/list/import/decisions/priorities/queue-rank` | demo, pilot 83 items | queue not shrinking in pilot |
| 5 | Premise gate keyword tripwire + fragility | core.py, modules/premise_gate.py | `premise-add/scan/assess/attack-queue` | bypass suite | paraphrase 0/10 stopped |
| 6 | Semantic premise judge, different-family, tighten-only | starter/chief/strength.py | `premise-check --judge free-router --declare-synthetic` | fake-judge + free-route tests | real judge accuracy unmeasured |
| 7 | Thought ledger: types, labels, weights, hash chain | starter/chief/thoughts.py, modules/thought_ledger.py | `thought-add/list/stats/outcome/verify` | 318 pilot thoughts verified | decomposition coarse |
| 8 | Item labels weighted, one-source-one-vote, human 10x authenticated | core.py, identity.py | `label-add/state/vector`, `derive-labels` | tests | human labels scarce (11 corrections) |
| 9 | Belief graph supports/contradicts/derives, decay | starter/chief/belief.py | `belief-edge-add/eval/stats/strength` | tests | clock reset manual |
| 10 | Dialectic conversation, anti-echo, entropy gate, EVI stop, minority preservation | starter/chief/dialectic.py | `converse` | 36-round pilot run | local mode template-non-intelligent, labeled |
| 11 | Decision proxy tiers T0-T3 shadow promotion | starter/chief/proxy.py | `proxy-check/shadow/overturn/stats` | tests | promotion unproven live |
| 12 | Reversibility score + authority envelope outside model | proxy.py, atlas.py | `authority-envelope-add/check` | tests | missing fields safe-side |
| 13 | Decision text scan (dangerous routing) | starter/chief/crucible.py | `decision-text-scan`, `proxy-check --text` | dangerous 20/20, safe 0/10 false, paraphrase-10 10/10 (not blind), fresh semi-blind 10/20 | blind paraphrase unproven (docs/32) |
| 14 | Prediction + calibration tracker separated, Brier | prediction.py, calibration.py | `predict`, `prediction-backtest`, `calibration` | 80 predictions, 2 resolved | unproven, circular |
| 15 | Competition protocol, family-counting review | crucible.py, providers.py | claim/mass commands below | Claude/GPT/Gemini/API rounds integrated | third-party holdout not yet run |
| 16 | Multiple-comparison correction + one-time confirmation | crucible.py, modules/holdout_discipline.py | `mass-correct`, `claim-register/confirm` | false discoveries 21.6→<0.2/world | discipline, not discovery |
| 17 | Free no-registration judges (OVH, AI Horde, BlockRun, Pollinations) | starter/chief/providers.py | router via premise-check | measured synthetic routes, 3 families | unreliable, synthetic-only, private refused by default |
| 18 | Data mass production 2.5M lines, generators | starter/eval/mass_produce.py, thought_scale_1m.py | eval scripts | manifests, holdout rescoring | template distribution |
| 19 | Backtests all-data, time-forward, negative results | docs/BACKTEST-ALL-DATA.md, starter/eval/ | eval scripts | v1.28 report | real-chat unmeasured |
| 20 | Labeling packs EN 237 / JA 231, disagreement deck 10 | starter/chief/labeling.py | `labeling-pack`, `labeling-score` | frozen hashes, blind decks | owner labels pending |
| 21 | Human gold blind labeling, kappa, Wilson intervals | modules/human_gold.py, labeling.py | labeling CLI | tests | gold near zero |
| 22 | Training pack Unsloth LoRA + Colab T4 route | starter/training/ | build_dataset/train_unsloth/eval_holdout | pack 54,110/10,800 frozen | training not executed; T4 RAM limits |
| 23 | Psychology layer 13 domains / 55 variables | starter/chief/psych.py, modules/psych.py, docs/16 | `psych-observe/correct/state/check/report-plan/premise-check` | tests | inner state unmeasurable, uncalibrated |
| 24 | Handover fresh-clone simulation + first-week ramp | HANDOVER.md | QUICKSTART.md | clone→item <3s | lived operation does not transfer |
| 25 | Standalone modules (5+psych) copy-paste | modules/ | modules/README.md | module tests | weaker alone than agent judgment (A/B) |
| 26 | A/B vanilla vs repo | docs/ab-vanilla-vs-repo.md | benchmark.py | synthetic A/B | multi-day benefit unproven |
| 27 | Supervisor/executor cadence, watchdog, anti-polling | core.py schedule, starter/deploy/ | `run-due`, `doctor`, `status` | pilot hourly crons | operator scheduler required |
| 28 | Anonymized aggregate sync + grep gate | PILOT-METRICS.md | metrics commands | zero-hit greps each release | aggregates only |
| 29 | Autonomous company: vision, diagnosis, board report | core.py | `vision-set/diagnose/board-report` | demo | legal/fiduciary boundary in docs/12 |
| 30 | Market research / strategy screening | core.py, docs/08 | `import-research`, `brief`, `screen` | demo | no live market proof |
| 31 | Cost ledger, budgets, outbound limits, trust tiers | core.py, adapters/webhook | `cost-add/costs` | tests | operator-set budgets |
| 32 | Extraction rule+hybrid LLM, propose-fields | strength.py, eval/ | `propose-fields`, eval scripts | hybrid F1 0.889 holdout 500 | JA weakest 0.494 |
| 33 | Benchmark one-command with negative results | benchmark.py | `python3 benchmark.py` | 0.46s fresh clone | synthetic |
| 34 | Muse skill operating playbook | skills/self-evolving-agent-os/SKILL.md | install to custom-skills | this map | Muse harness still required |

| 35 | Professional skills: Excel/Word/PowerPoint/coding/data science/research/writing/meetings/email-calendar/finance/marketing/design/legal basics/operations | skills/*/SKILL.md (14), modules/professional.py | skill playbooks + helpers | helper tests; docx/pptx/xlsx generated and zip-verified | judgment playbook-only; deck visual check operator-side |
| 36 | Company operation skills: sales/CRM, customer success/support, procurement, HR, legal/contracts, finance/accounting/tax, product, engineering/DevOps/security, design/brand, PR, partnerships/M&A, strategy, logistics, quality, risk/compliance | skills/*/SKILL.md (16) | skill playbooks | gates/metrics/stops per skill | no live company proof; people/spending/signing owner-only |
| 37 | Missing layers: negotiation, crisis, ethics/governance, relationships, physical-world ops, learning curriculum, memory consolidation/forgetting, tool creation, self-modification governance, owner evaluation, succession, multilingual, accessibility, sustainability | skills/*/SKILL.md (14) | skill playbooks | integrated with premise/psych/supervisor where stated | mostly playbook-only |
| 38 | Human layers: scientific research/invention, philosophy/ethics, art/taste, humor/play, health support (non-clinical), family/community, policy literacy, knowledge domains, language learning, personal finance (no autonomous trading), life planning, creativity | skills/*/SKILL.md (12) | skill playbooks | safety limits per skill | non-clinical; transactions owner-only |
| 39 | Fundamental layers: perception/multimodal, embodiment/robotics, causality, uncertainty, game theory, self-model, meta-learning, evolution/selection, temporal, spatial | skills/*/SKILL.md (10) | skill playbooks | calibration/holdout integration where stated | robotics gap: no implementation |
| 40 | Governance layers: corrigibility, interpretability/audit, formal verification, red team, privacy engineering, multi-agent institutions, markets/economics, multi-jurisdiction law, culture/religion literacy, disaster resilience | skills/*/SKILL.md (10) | skill playbooks | audit/privacy/red-team integration | formal verification gap: property tests only, no prover; restore drills operator-side |
| 41 | Skills registry, open taxonomy | skills/README.md (76 new + 12 pre-existing) | add skill when proven necessary | completeness premise attacked and fell | taxonomy never complete |
| 42 | Muse accumulated skills: 72 system+custom playbooks (business 7, operations 25, creation 9, life 19, verification 12) | skills/muse-accumulated/ | registry entries.json | inventory 2026-12-12 | originals in Muse harness; adapted summaries, no private data |

| 43 | Multi-agent hierarchy: owner/supervisor/coordinator/executor-12-roles/worker/judge, delegation+depth+write permissions, handoff contracts, claim verification, branch arbitration, retry/stop, per-layer budgets, message bus, shared-memory consistency, tracer, live eval, deadlock/starvation | starter/chief/hierarchy.py, modules/hierarchy.py, docs/17 | `hierarchy-show`, `delegate-check`, `escalate` | hierarchy tests | policy primitives only; live runtime is operator harness, must enforce contracts |

| 44 | Language skills ja/en/ar(+Tunisian awareness)/zh/fr/es, translation/localization, register/tone, negation | skills/language-*/SKILL.md, skills/translation-localization, modules/language.py, docs/LANGUAGE-EVAL.md | `python3 starter/eval/language_eval.py` | external heldout ja acc 0.298/recall 0.250, en 0.664/0.610; template sets 1.000 | ja weakest; ar/zh/fr/es natural unmeasured; real-chat per-language unmeasured; register tripwire only |

| 46 | Runtime harness: actually spawns agents per hierarchy contracts (thread+subprocess DAG, parallel, timeout/retry-with-change/stop, persistent bus, traces) | starter/chief/runtime.py, docs/19 | `runtime-demo`, `runtime-run --plan` | 24 tests | not a sandbox; no LLM bundled; single-host bus |
| 47 | Connectors/deploy/backup: RSS/Atom, mbox/eml, ics, file-drop, webhook, Graph, scheduler daemon lock/watchdog, backup/verify/restore | starter/chief/adapters/, scheduler.py, backup.py, docs/20 | `import-feed/mbox/ics`, `filedrop`, `scheduler`, `backup` | connector tests | RRULE unexpanded; attachments not ingested; off-host copy operator |
| 48 | Dashboard/observability/packaging: read-only local dashboard, health/metrics, structured logs, pyproject+installer | dashboard.py, observability.py, docs/21 | `dashboard`, `metrics-export`, `doctor --full` | 17 tests | loopback only by design, no auth |
| 49 | Scale-up: federation quorum, sharded ledgers, autoscale, data-lake tiers, CPU/GPU scheduling, skill registry federation, cross-owner anonymized learning consent/k-anonymity, capacity calculator | modules/scale.py, docs/22 | module API | 31 tests | no transport/consensus; signing placeholder; capacity illustrative |
| 50 | Long-horizon: memory tiers/decay/consolidation, digital twin company+owner, simulation/counterfactual log, institution amendment, succession/escrow design, planetary sensing registry | modules/long_horizon.py, docs/23 | module API | 27 tests | projection is assumption arithmetic; escrow design-only |
| 51 | Ethical human-likeness: continuity, emotion appraisal (felt=False), social learning, time budget, accountability journal, uncertainty, embodiment signals, relationship repair | modules/human_likeness.py, docs/24 | module API | 21 tests | no consciousness/human claims; guard is tripwire |
| 52 | Cost optimization: small-first tiering, cache/dedupe, batching, adaptive cadence, role/layer token budgets, local/free judge routing, compression tiers, cost-per-outcome, auto-throttle | modules/cost.py, docs/25 | module API | 40 tests | prices illustrative; inputs uncalibrated |
| 53 | Credibility principle: one continuously computed credibility (source trust, freshness decay, independent corroboration, outcome accuracy, correction history); forgetting=decay; retrieval/labels/thought/prediction/decision/cost derive from it | modules/credibility.py, docs/26 | module API | 22 tests | priors/half-lives policy, not fitted; independence keys caller-assigned |

| 54 | Neural vessel: hashing/trainable embeddings, tiny MLP credibility/outcome predictor, belief-graph message passing, frozen holdout vs baselines | modules/neural.py, docs/27 | module API | 26 tests; synthetic MLP log-loss 0.594 vs logistic 0.598 | 417-param tiny net; synthetic ceiling; transductive GNN eval |

## Standing stops (never evolve away)
Spending, external sending, irreversible decisions, people/contract
matters stay with the owner at every proxy tier. Private data never
goes to free routes; synthetic declaration is explicit and default-off.

| 45 | Human dimensions: 10 languages en/fr/ar/ja/zh/ko/es/it/de/hi, 6 religions, 173-country culture/customs registry, 25 academic disciplines, 18 domains, 13 dimensions, 8 collection sources with license gate | modules/human_dimensions.py, modules/language.py, skills/language-*/religion-*/discipline-*/domain-*, docs/18 | starter/eval/human_dimensions_dataset.py | 292 labeled rows private, template accuracy 1.0 ceiling | customs general knowledge high uncertainty; non-inference self-declared only; natural competence unmeasured |
| 55 | Vessel hardening: sandbox rlimits, signed transport + Raft-lite quorum, Shamir k-of-n escrow, dashboard bearer auth, Ed25519 skill signing, installer verify, measured cost-per-outcome | modules/vessel_hardening.py, docs/32, dashboard auth_token | module API | 16 tests incl RFC8032 vector, minority-partition no-commit | not a container; sockets/TLS operator infra; pure-Python signing |
| 56 | Pseudo body/emotion/unconscious + owner link in 7-layer cognition: interoception proxies, appraisal valence/arousal observable-only correctable tighten-only, incubation/latent associations/replay consolidation hypothesis-only with return gate, preference prediction/correction/rhythm/values, sensitive-trait refusal, no feeling/consciousness claim | modules/pseudo_embodiment.py, docs/36 | module API + demo | 5 tests | mappings hand-set uncalibrated; appraisal accuracy and incubation outcome value unmeasured |
| 57 | Thinking 2x: vertical 14 sublayers x horizontal 10 lateral variants, transition gates (evidence/premise fate/counterargument/credibility/cost-risk-time, empty-spin block, lateral hypothesis-only + return gate), coverage x/14 x/10 gate pass rate lateral yield | modules/thinking_harness.py, docs/37 | module API | 8 tests | field proof pending; gate checks artifact-field level, gameable |
| 58 | 20次元思考フレーム (Twenty-Dimension Mind Frame): 20 strict dimensions (vertical/lateral/time/other/possibility/value/self-correction/federation/credibility/uncertainty/impact/cost/risk/body/emotion/unconscious/memory-decay/prediction/learning/proof), facet refusal, declared couplings, unmeasured!=0, evidence-required values, no composite, proof cap on claim strength, dynamic axis activation with dormant reasons, owner link cross-cutting not 21st axis | modules/dimension_frame.py, docs/38 | module API | 9 tests | field proof pending; axis count undecided, merge/split by trace evidence |
