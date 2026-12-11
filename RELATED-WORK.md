# Related work — the "AI CEO" topic, honestly

This package sits near the GitHub topic `ai-ceo`. We inspected all six
repositories on that topic. Reality check first: the topic is tiny —
six repositories, the largest at 20 stars and archived, the rest at
0–3 stars, several with unproven claims or paid upsells. None is a
mature dependency. The value is in specific mechanisms, which we
adapted with original implementation. No code was copied.

Positioning: most AI-CEO projects try to *replace* the chief executive
with an autonomous company. This package does the opposite: a chief of
staff for a human executive who keeps every real decision. That
difference drives what we took and what we rejected.

| Repository | Scale / status | What we took (adapted) | What we rejected and why |
| --- | --- | --- | --- |
| ajenhq/ajen | 20 stars, archived, Rust AI-company engine | Role/employee manifest format (role, model, tools, capabilities, concurrency) → [templates/role-manifest.yaml](templates/role-manifest.yaml); per-role and per-company budget controls with cost recorded per call → starter cost ledger; human-as-board plan approval → our approval gate; real-time event stream → audit log as JSONL | Depending on it: archived. Autonomous company operation without a human principal |
| Repugrid/sovereign-suite | 3 stars, autonomous SaaS-builder claims | Directive inbox (drop a file, system picks it up) → starter `inbox/`; worker isolation; anti-polling protection (max checks per task, then move on) → starter poll guard and [docs/09](docs/09-autonomous-operations.md); hard daily budget and outbound-message limits → autonomy charter; per-phase cost breakdown → cost report | Autonomous outreach and deployment without approval. Explicitly rejected: our standing stops require the principal's go-ahead for substantive sending and irreversible actions |
| phoenixprimeAI/phoenix-prime-starter | 1 star, minimal template, paid-kit upsell | Epistemic/confidence tagging (observing vs guessing) → extraction confidence tags and [docs/03](docs/03-rules-and-methods.md); single PRIORITIES work queue → [templates/priorities-queue.md](templates/priorities-queue.md) and starter `priorities`; deterministic boot sequence from files → [START-HERE.md](START-HERE.md); pushback protocol → [docs/03](docs/03-rules-and-methods.md) | The paid-kit funnel; template-only depth with no runnable core |
| marsxhq/manifesto | 1 star | Nothing specific; manifesto framing only | Claims without mechanism or measurement |
| aiprosol/ai-led-operating-model | 0 stars | Nothing specific; operating-model framing overlaps ours | No runnable artifact or evidence to adopt |
| sujalmanpara/orion-ceo-agent | 0 stars, paid skill pack for an agent harness | Decision journal emphasizing WHY with outcome tracking → decision-log template and starter decision records; source-trust × action-governance tiers (external read-only, known limited, owner full; auto/notify/approve) → [docs/04](docs/04-operations.md) and starter tiers; financial-intelligence tiers A/B/C → [docs/10](docs/10-executive-office-functions.md); industry templates concept → [templates/industry-profile.md](templates/industry-profile.md); interactive morning brief → [docs/04](docs/04-operations.md); nightly one-bottleneck improvement → [docs/11](docs/11-self-evolution.md) | Paywalling the method; harness lock-in |

## What this package adds that the topic does not have

- A runnable, tested core ([starter/](starter/README.md), standard
  library only) instead of prompts or claims.
- Measured example projects with negative results published
  ([docs/13-evidence-and-limits.md](docs/13-evidence-and-limits.md)).
- Anonymized, adopter-neutral design: no company, person, or deal
  specifics; built for a newcomer to a market and country.
- Standing stops and earned autonomy instead of full autonomy claims.

Suggested repository topics: `ai-ceo`, `ai-agents`,
`autonomous-agents`, `agent-operating-system`.

## The wider autonomous-company landscape

Beyond the `ai-ceo` topic, three families exist at real scale
(star counts observed 2026-12-11; treat as order-of-magnitude, they
move). No code was copied from any of them.

| Project | Scale | What it is | Relation to this package |
| --- | --- | --- | --- |
| kortix-ai/CompanyOS | ~20,900 stars, ~25,000 commits | A full cloud agent platform: company-as-code, triggers and webhooks, outcome definitions with separate verifiers, connectors | A harness layer far beyond our starter. This package is the operating design plus a minimal core that can run on such a platform; see "Running on an agent platform" in [SETUP.md](SETUP.md). We take two mechanisms as design: outcome definition-of-done with a separate verifier, and trigger filtering in code before any model call. No vendor endorsement |
| MaxMiksa/Autonomous-Company | ~3,200 stars, ~700 commits, MIT, active | Fourteen expert-persona roles, a per-cycle consensus summary, a daemon with circuit breaker and rollback, a dashboard, budget governance, pluggable engines | Closest in spirit. We take: cycle consensus summary (our board report), circuit breaker with rollback (docs/09), per-project catalog with cost, engine-adapter abstraction (our extractor/transport interfaces). We reject named-person personas: impersonation and IP risk; role charters carry the same structure without borrowing identities |
| 1mancompany/OneManCompany | ~490 stars | Virtual-office UI, AI hire/fire, per-project token and dollar cost | We take role lifecycle (hire, evaluate, retire a role) and per-project cost accounting; the office metaphor UI is not needed for an executive register |
| JOINCLASS/ai-ceo-framework | ~65 stars, Japanese documentation | Fifteen agents with an approval pipeline | Approval-pipeline staging is comparable to our trust tiers; useful reference for Japanese-language adopters |
| nicepkg/auto-company | ~214 stars | Earlier form of the autonomous-company pattern | Nothing separate to take beyond the family pattern above |
| OpenBMB/ChatDev | ~35,000 stars | Virtual software company; communicative dehallucination (checker roles challenge maker roles) | We take the checker pattern: verification by a separate role or pass before anything reaches the owner (docs/03, docs/06). It simulates a software team, not an executive office |
| MetaGPT (SOP concept) | large; repository home has moved, verify before linking | "Code = SOP(Team)": standard operating procedures as the artifact agents execute | We take SOP-as-artifact discipline: procedures live in templates and skills, versioned, not in chat history |

Positioning across all three families: software-company simulators
(ChatDev, MetaGPT) build products; agent platforms (CompanyOS) run
agents; autonomous-company kits try to replace the owner. This
package is none of those: it is the operating design for a human
owner who conveys vision and keeps legal responsibility, with a
minimal runnable core, measured examples, and standing stops. Where
a platform exists, run this design on it; where none does, the
starter plus a scheduler is enough to begin.
