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
| 13 | Decision text scan (dangerous routing) | starter/chief/crucible.py | `decision-text-scan`, `proxy-check --text` | dangerous 20/20, safe 0/10 false | paraphrase 0/10 |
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

## Standing stops (never evolve away)
Spending, external sending, irreversible decisions, people/contract
matters stay with the owner at every proxy tier. Private data never
goes to free routes; synthetic declaration is explicit and default-off.
