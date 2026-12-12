# Free provider stack

How the OS gets many model families for premise judging, extraction,
and dialectic roles without paying per call, and where that breaks.

Source read 2026-12-12: github.com/RitOnchain/awesome-free-ai-apis
(89 providers claimed). That repository was created 2026-12-10 and
had 1 commit when read; its "hand-verified" claims are unverified
except for the live tests below. Free limits change weekly; treat
every number here as perishable and re-check before relying on it.

## Measured live (2026-12-12, synthetic prompts only)

No account was created and no private data was sent.

| Provider | Account | Result |
| --- | --- | --- |
| BlockRun `blockrun.ai/api/v1` | none | Works keyless. Premise-judge task: correct JSON in 2.57s. Extraction task: correct JSON in 1.85s. But the served model was substituted (`nemotron-3-nano-omni-30b-a3b-reasoning` answered both requests), 2 of 5 calls failed at transport level (incomplete read / disconnect), and a 120-token budget produced empty content because the reasoning model spent it thinking. A later retest also failed with incomplete read (2.37s). |
| OVH AI Endpoints `oai.endpoints.kepler.ai.cloud.ovh.net/v1` | none | Works keyless, exact model served. `Qwen3.8-27B` premise-judge task: correct JSON, but 33.71s. A second model (`gpt-oss-20b`) immediately returned 429 despite the claimed per-model anonymous limit, so treat the anonymous lane as shared and scarce. Qwen family judge route. |
| AI Horde `oai.aihorde.net/v1` | none (documented anonymous key) | Works. `koboldcpp/Qwen4-35B-A3B` judge task: correct JSON in 12.02s. `koboldcpp/Llama-3.2-3B-Instruct` extraction: correct JSON in 2.77s. Volunteer workers: availability and trust vary, lowest queue priority; synthetic-only, never private. Llama family judge route as configured. |
| Pollinations `text.pollinations.ai/openai` | none | Works keyless despite the curated list saying a key is now required. Judge task correct JSON in 9.84s, extraction correct in 5.27s, but served model was substituted (`gpt-6-luna-classic` for `openai-fast`), so family is unknowable: executor/extraction only, judge-ineligible. |
| Kilo AI Gateway `ai-gateway.kilo.ai/api/v1` | anonymous claimed | 3 of 3 anonymous calls timed out (45s, 45s, 60s), including `kilo-auto/free`. Not usable anonymously from this network on this day; a key may behave differently. Unverified. |
| LLM7 `api.llm7.io/v1` | token required | Models list is public, chat returns 401 missing API key. Not a no-account route; excluded. |

No-signup judge pool as configured: Qwen (OVH), Llama (AI Horde),
Nemotron (BlockRun, with substitution recorded). That is three
families distinct from Claude/GPT/Gemini executors, at zero signup
and zero spend, with latency and reliability as the price.

Lesson encoded in `starter/chief/providers.py`: record the served
model (gateways substitute), budget generous `max_tokens` for
reasoning models, treat empty content as failure, fail over on
429/5xx/timeout/disconnect.

## Recommended stack (signup = owner decision, none done here)

All are OpenAI-compatible; keys via environment variables only.

1. **Google AI Studio** (`GOOGLE_AI_STUDIO_API_KEY`) — Gemini family,
   the strongest free judge candidate. Free-tier prompts may be used
   to improve Google products: synthetic-only.
2. **Groq** (`GROQ_API_KEY`) — GPT-OSS/Qwen, fastest; ~1,000
   requests/day claimed (not independently confirmed; exact free
   numbers sit behind the console).
3. **OpenRouter** (`OPENROUTER_API_KEY`) — one key, many families
   (`:free` models), 50 requests/day; best family-diversity source
   for judge/executor separation.
4. **Cloudflare Workers AI** (`CLOUDFLARE_WORKERS_AI_API_KEY` +
   `CLOUDFLARE_ACCOUNT_ID`) — 10,000 neurons/day, many open models.
5. **Cohere** (`COHERE_API_KEY`) — Command family, 1,000 calls/month
   trial. Note: the curated page lists chat models only; embedding
   availability on the trial key was not verified.
6. **OVH / AI Horde / BlockRun / Pollinations / Kilo** — no-account
   routes for synthetic work only, in that router order. OVH and
   AI Horde serve the exact requested model; BlockRun and
   Pollinations substitute; Kilo timed out anonymously.

## Privacy tiers

Every free provider defaults to `synthetic-only` in the router:
private payloads are refused, not warned about. A provider moves to
`private-ok` only after a terms review (training use, retention,
subprocessors) recorded in the premise ledger. Local models are the
natural `private-ok` tier.

## Risks

- The curated list is 2 days old with 1 commit; model IDs and limits
  may be wrong or already rotated (several pages list models removed
  from free tiers in prior months).
- Free prompts may train the provider's models (stated for BlockRun
  hosts and Google free tier; assume it everywhere).
- Anonymous gateways substitute models silently; a "judge" whose
  family is unknowable is excluded from judging by the router.
- Rate limits make free tiers unsuitable as the only path for
  time-critical work; they are for judging, extraction, dialectic
  counterarguments, and backtest generation, with failover.
