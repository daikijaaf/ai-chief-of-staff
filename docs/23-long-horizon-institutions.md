# Long-horizon institutions: memory, twin, charter, succession, sensing

Module: `modules/long_horizon.py` (stdlib only, self-contained).
Tests: `modules/tests/test_long_horizon.py` (27 tests).
Run: `python3 modules/long_horizon.py` for a demo,
`python3 -m unittest modules.tests.test_long_horizon` for tests.

This is the "bigger vessel" layer: structures meant to outlive any
single model, session, or operator. Everything here is bookkeeping
and deterministic arithmetic. Nothing here understands, predicts,
binds anyone legally, or holds a secret. The honest limits are part
of the design, not fine print.

## 1. Long-horizon memory tiers, decay, consolidation

Five tiers with policy half-lives (knobs, not cognitive claims):

| Tier | Horizon | Half-life |
| --- | --- | --- |
| `working` | hours-days, current task | 2 days |
| `episodic` | weeks-months, events | 90 days |
| `semantic` | years, distilled facts/preferences | 5 years |
| `institutional` | decades, charter/precedents | 100 years, with a floor |
| `archival` | cold storage | 100 years |

- `decay_score(item, now)` = importance x confidence x
  0.5^(age/half-life) x (1 + 0.1 log1p(access_count)), age measured
  from last access, so use refreshes retention. Pinned items never
  decay; institutional items keep at least half their base score.
- `sweep()` archives faded items and *proposes* forget candidates.
  It deletes nothing. Deletion is an explicit `purge()` call, which
  refuses pinned and institutional items.
- `promote_candidates()` requires both high score and repeated use
  (default >= 0.8 and >= 5 accesses), so one loud item cannot
  promote itself into the charter layer.
- `consolidate(tag, new_id)` is extractive: normalised duplicates
  collapse to the highest-confidence copy, survivors join verbatim
  into a semantic item, every source id lands in `derived_from`,
  and sources are superseded, not deleted. No paraphrase is invented;
  if you want LLM summarisation, run it elsewhere and store the
  result as a new item with this provenance shape.
- JSON round-trip with a version field (`to_json` / `from_json`).

Limit: a decay score is a retention policy. It does not measure
truth, value, or what a future operator will actually need. The
half-lives are defaults to argue with, not findings.

## 2. Simulation worlds: digital twin of company and owner

- `TwinSnapshot(id, taken_at, company, owner, provenance)` is an
  immutable, sha256-hashed snapshot of *declared* state. It is
  deep-copied through JSON at construction, so later mutation of the
  caller's dicts cannot leak in, and any edit changes the hash.
  Owner fields must be self-declared or owner-confirmed; provenance
  labels where each side came from. Nothing here infers owner state.
- `Scenario.branch(snapshot, name, assumptions, interventions)`
  forks a named world off a snapshot, bound to its hash. An
  intervention is `{variable, delta_per_period, probability}` over a
  numeric leaf such as `company.cash_usd` or `owner.hours_per_week`.
- `project_scenario(snapshot, scenario, periods)` applies
  probability-weighted linear deltas and reports an uncertainty band
  that widens with sqrt(periods). Unknown variables raise: inventing
  a baseline would be fabrication. Branching from a different
  snapshot than the one projected also raises.
- `rank_scenarios(projections, weights)` ranks by weights the caller
  states openly. Missing variables score 0 and are reported, not
  silently dropped.
- `CounterfactualLog` is append-only and hash-chained: decision,
  road not taken, estimated delta at decision time. `resolve()`
  records the realised delta later without rewriting the estimate;
  `calibration()` reports mean absolute/signed error so the
  estimator's track record is visible. Tampering breaks
  `verify_chain()`.

Limit: projection is linear assumption arithmetic, not a forecast.
Real companies and people are nonlinear, reflexive, and mostly
unmeasured; the band is an honesty device, not a calibrated
confidence interval. A counterfactual delta is an estimate forever,
and even the "realised" side rests on attribution assumptions.

## 3. Institution design: roles, rules, amendment

- `Role(name, mandate, authority_limit_usd, term_days,
  can_propose_amendments)` and `Rule(id, statement, level)` with
  levels `constitutional` / `ordinary` / `policy`.
- `Institution` holds roles, rules, and role-to-holder assignments.
  `check_authority(role, amount)` enforces stated spending limits
  and tells you to escalate instead of silently allowing.
- Amendment procedure: `propose_amendment` (role must be allowed,
  statement must actually change) -> `vote` (only role holders are
  eligible) -> `enact`. Enactment requires quorum (default half of
  eligible voters), a level threshold (constitutional: two-thirds
  of votes cast; ordinary/policy: strict majority), and, for
  constitutional rules, at least one approver other than the
  proposer. Failure closes the proposal as rejected with reasons;
  the rule is untouched. Success bumps `version` and appends the
  old statement to `history`: the charter remembers what it was.
- `charter()` exports the whole institution with a content hash, so
  a successor can verify which charter they inherited.

Limit: votes here record that a stated procedure was followed among
named voters. That confers no legal force, binds nobody outside the
system, and does not solve legitimacy, capture, or enforcement.

## 4. Intergenerational succession

- `HandoverPackage(from_holder, to_holder)` is a checklist manifest
  over 10 categories: state snapshot, memory export, charter, open
  decisions, credentials inventory, contracts, contacts, runbooks,
  financial records, legal documents. Items are references
  (path/id/hash), never contents. Anything that looks like secret
  material (`password`, `private_key`, `seed_phrase`, ...) is
  refused at `add_item`. `completeness()` scores present vs missing;
  `manifest()` hashes the package.
- `KeyEscrowDesign(threshold, custodians, ...)` is **design only**:
  m-of-n custodian metadata (id, share index, location *type* such
  as `bank_vault`, never an address), drill and rotation intervals,
  written recovery steps. Secret-bearing fields are refused in the
  constructor. `validate()` flags threshold < 2, threshold >
  custodians, fewer than 3 custodians, duplicate ids/indexes, all
  shares in one location type, drills rarer than yearly, and
  missing recovery steps.
- `SuccessionPlan(interim_role, triggers, handover, escrow,
  last_drill_at).readiness()` combines all of it: triggers defined,
  package complete, escrow design clean, drill within a year.

Limit: this module never stores, splits, or reconstructs a secret.
Real custody belongs in audited tooling (Shamir implementations,
HSMs, professional escrow agents) with jurisdiction-specific legal
advice; a checklist score is not proof a successor can operate.
Only a live drill proves that, which is why readiness requires one.

## 5. Planetary-scale sensing registry

- `SensingSource(id, domain, regions, cadence_hours, license,
  access, reliability, last_seen_at, cost_usd_month)` over 14
  domains (climate, energy, economy, markets, technology, science,
  health, geopolitics, demographics, environment, space, culture,
  law, infrastructure). Registration refuses a source with no
  licence: unknown licence means do not ingest.
- `SensingRegistry.query(domain, region, fresh_only)` (a `global`
  source covers every region), `stale()` (older than 3x cadence, or
  never seen), and `monthly_cost_usd()`.
- `CoverageMap(registry, regions, domains, min_sources=2)` is the
  region x domain grid: per-cell fresh sources, covered or not,
  single-point-of-failure flag (exactly one fresh source), best
  reliability; plus `gaps()`, `coverage_fraction()`, and a
  `report()` with stale sources and cost.

Limit: the registry fetches nothing. "Covered" means
registered-and-fresh, not read, understood, deep, or sufficient.
Planetary scale is the shape of the grid, not a claim about what
anyone actually monitors; the gap list is the honest output.

## Premises, attacked

| Premise | Fate |
| --- | --- |
| Decay by tier is a safe retention policy | Survived as policy only; it measures neither truth nor future need, hence propose-don't-delete |
| Extractive consolidation beats invented summary | Survived; provenance stays auditable, paraphrase risk moves to whoever summarises elsewhere |
| A hashed snapshot makes twin state trustworthy | Fell; the hash detects edits, it cannot make declared state true. Provenance labels carry that load |
| Linear scenario bands inform decisions | Undecided; useful for comparing stated assumptions, unvalidated as prediction. Counterfactual calibration is the test |
| Vote thresholds create institutional legitimacy | Fell; they record procedure only. Legitimacy and enforcement live outside this module |
| Escrow can be designed without touching secrets | Survived; metadata + validation is exactly the part that is safe to standardise here |
| A coverage grid implies planetary awareness | Fell; it implies a registry. The gap/SPOF report is the deliverable, not the coverage claim |

## Non-goals

No secret storage or splitting, no owner inference, no forecasting
claim, no legal validity, no fetching/scraping, no deletion without
an explicit purge call. Each non-goal is enforced in code where it
can be (refusals and raises), and stated in `HONEST_LIMITS` where it
cannot.
