"""Free-provider router: many model families, one OpenAI-compatible shape.

Design rules, learned the hard way:
- Free tiers change weekly and prompts may be used to improve the
  provider's service. Privacy refusal is DEFAULT-ON (v1.26): chat()
  refuses every payload unless the caller explicitly declares it
  synthetic (synthetic_declared=True) or explicitly requests
  private-ok routing, which only private-ok providers may serve.
  Forgetting the argument can no longer leak private content.
- Keys come from environment variables only, never from config files.
- The premise judge must be a different model family than the
  executor; same-family judging is refused, not warned about.
- 429 / 5xx / timeout fail over to the next eligible provider.
  The served model is recorded because free gateways may substitute
  a different model than the one requested.

Provider facts below were read 2026-12-12 from a public curated list
(github.com/RitOnchain/awesome-free-ai-apis, created 2026-12-10,
1 commit at read time; claims unverified except where noted in
docs/14-free-provider-stack.md). Treat limits as perishable.
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field

PRIVACY_SYNTHETIC = "synthetic-only"
PRIVACY_PRIVATE = "private-ok"


@dataclass(frozen=True)
class Provider:
    name: str
    base_url: str
    model: str
    family: str
    free_limits: str
    privacy_tier: str = PRIVACY_SYNTHETIC
    key_env: str | None = None          # None = no account needed
    account_id_env: str | None = None   # substituted into {account_id}
    signup: str = "email"
    static_key: str | None = None       # documented anonymous key
    extra_headers: tuple = ()           # ((name, value), ...) attribution
    chat_path: str = "/chat/completions"

    def eligible(self, env) -> bool:
        if self.key_env and not env.get(self.key_env):
            return False
        if self.account_id_env and not env.get(self.account_id_env):
            return False
        return True

    def url(self, env) -> str:
        base = self.base_url
        if self.account_id_env:
            base = base.replace("{account_id}", env[self.account_id_env])
        return base.rstrip("/") + self.chat_path


# Order = preference for synthetic work: no-account first, then
# permanent free tiers, then renewable credits.
PROVIDERS: list[Provider] = [
    # No-account routes measured live 2026-12-12 (synthetic only;
    # see docs/14). Order: exact-model routes before substituting
    # gateways; mixed-gateway family is judge-ineligible.
    Provider("ovh", "https://oai.endpoints.kepler.ai.cloud.ovh.net/v1",
             "Qwen3.8-27B", "qwen",
             "anonymous 2 RPM per IP/model claimed; a second model "
             "429'd immediately in live test, so treat as shared",
             signup="none"),
    Provider("ai-horde", "https://oai.aihorde.net/v1",
             "koboldcpp/Llama-3.2-3B-Instruct", "llama",
             "anonymous lowest queue priority; volunteer workers, "
             "model availability varies",
             signup="none", static_key="0000000000",
             extra_headers=(("X-Title", "self-evolving-agent-os"),)),
    Provider("blockrun", "https://blockrun.ai/api/v1",
             "nvidia/nemotron-3.5-lightning", "nemotron",
             "no published cap; busy models answered by another free model",
             signup="none"),
    Provider("pollinations", "https://text.pollinations.ai",
             "openai-fast", "mixed-gateway",
             "anonymous basic models, ~1 request/15s per IP claimed; "
             "served model substituted in live test",
             signup="none", chat_path="/openai"),
    Provider("kilo", "https://ai-gateway.kilo.ai/api/v1",
             "kilo-auto/free", "mixed-gateway",
             "200 requests/hour per IP on free models (anonymous allowed)",
             signup="none-or-email"),
    Provider("google-ai-studio",
             "https://generativelanguage.googleapis.com/v1beta/openai",
             "gemini-3.8-flash", "gemini",
             "per-model, shown only in AI Studio; free prompts may "
             "improve Google products",
             key_env="GOOGLE_AI_STUDIO_API_KEY"),
    Provider("groq", "https://api.groq.com/openai/v1",
             "openai/gpt-oss-120b", "gpt-oss",
             "30 RPM; ~1,000 requests/day, 200K tokens/day (varies)",
             key_env="GROQ_API_KEY"),
    Provider("cloudflare", "https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1",
             "@cf/openai/gpt-oss-120b", "gpt-oss",
             "10,000 neurons/day",
             key_env="CLOUDFLARE_WORKERS_AI_API_KEY",
             account_id_env="CLOUDFLARE_ACCOUNT_ID"),
    Provider("cohere", "https://api.cohere.ai/compatibility/v1",
             "command-a-03-2025", "command",
             "20 RPM; 1,000 API calls/month trial key",
             key_env="COHERE_API_KEY"),
    Provider("openrouter", "https://openrouter.ai/api/v1",
             "google/gemma-4-31b-it:free", "gemma",
             "20 RPM; 50 requests/day on :free models",
             key_env="OPENROUTER_API_KEY"),
]


class ProviderError(RuntimeError):
    pass


def _urllib_transport(url, headers, body, timeout):
    req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                 headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        try:
            return exc.code, json.loads(exc.read().decode())
        except Exception:
            return exc.code, {}


@dataclass
class Router:
    providers: list[Provider] = field(default_factory=lambda: list(PROVIDERS))
    env: dict = field(default_factory=lambda: dict(os.environ))
    transport: object = _urllib_transport
    timeout: float = 60.0

    def candidates(self, privacy=None, role="executor",
                   executor_family=None, author_family=None,
                   attacker_family=None, exclude_families=()):
        # Family-counting review (crucible import): a judge must
        # differ not only from the executor, but from the author of
        # the claim and the attacker who wrote the counterargument.
        excluded = {f for f in (executor_family, author_family,
                                attacker_family, *exclude_families) if f}
        out = []
        for p in self.providers:
            if not p.eligible(self.env):
                continue
            if privacy == PRIVACY_PRIVATE and p.privacy_tier != PRIVACY_PRIVATE:
                continue
            if role == "judge":
                if not excluded:
                    raise ProviderError(
                        "judge selection requires executor_family "
                        "(or author/attacker family) to exclude")
                if p.family in excluded or p.family == "mixed-gateway":
                    continue  # correlated family, or family unknowable
            out.append(p)
        return out

    def chat(self, messages, privacy=None, role="executor",
             executor_family=None, max_tokens=800, author_family=None,
             attacker_family=None, exclude_families=(),
             synthetic_declared=False):
        """Return dict(content, provider, requested_model, served_model,
        latency_s, attempts). Fail over on 429/5xx/transport error.

        Default-on refusal: with neither synthetic_declared=True nor
        privacy=PRIVACY_PRIVATE, the payload is treated as private
        and refused before any network call. Declaring synthetic is
        an explicit caller assertion, recorded in the result."""
        if privacy is None:
            if synthetic_declared:
                privacy = PRIVACY_SYNTHETIC
            else:
                raise ProviderError(
                    "refused: payload privacy undeclared. Free routes "
                    "are synthetic-only; pass synthetic_declared=True "
                    "only for synthetic content, or privacy="
                    "'private-ok' to restrict to private-ok providers")
        elif privacy == PRIVACY_SYNTHETIC and not synthetic_declared:
            raise ProviderError(
                "refused: privacy='synthetic-only' requires explicit "
                "synthetic_declared=True")
        attempts = []
        for p in self.candidates(privacy, role, executor_family,
                                 author_family, attacker_family,
                                 exclude_families):
            headers = {"Content-Type": "application/json"}
            if p.key_env:
                headers["Authorization"] = f"Bearer {self.env[p.key_env]}"
            elif p.static_key:
                headers["Authorization"] = f"Bearer {p.static_key}"
            headers.update(dict(p.extra_headers))
            body = {"model": p.model, "messages": messages,
                    "max_tokens": max_tokens, "temperature": 0}
            start = time.time()
            try:
                status, data = self.transport(p.url(self.env), headers,
                                              body, self.timeout)
            except Exception as exc:  # timeout, disconnect, incomplete
                attempts.append({"provider": p.name, "status": None,
                                 "error": type(exc).__name__})
                continue
            latency = round(time.time() - start, 3)
            if status == 429 or status >= 500:
                attempts.append({"provider": p.name, "status": status})
                continue
            if status != 200:
                attempts.append({"provider": p.name, "status": status})
                continue
            try:
                content = data["choices"][0]["message"]["content"]
            except (KeyError, IndexError, TypeError):
                attempts.append({"provider": p.name, "status": status,
                                 "error": "malformed-response"})
                continue
            if not content:  # reasoning models can burn the budget
                attempts.append({"provider": p.name, "status": status,
                                 "error": "empty-content"})
                continue
            attempts.append({"provider": p.name, "status": status})
            return {"content": content, "provider": p.name,
                    "privacy": privacy,
                    "synthetic_declared": bool(synthetic_declared),
                    "family": p.family, "requested_model": p.model,
                    "served_model": data.get("model"),
                    "latency_s": latency, "attempts": attempts}
        raise ProviderError(
            f"no eligible provider succeeded; attempts={attempts}")
