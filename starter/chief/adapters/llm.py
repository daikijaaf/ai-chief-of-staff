"""LLM extractor adapter (hybrid is the default when configured).

Ingestion defaults to HybridExtractor whenever CHIEF_LLM_BASE_URL
and CHIEF_LLM_MODEL are set; with no LLM configured it falls back
to rule-only extraction, whose natural-phrasing recall is measured
far lower (0.436-0.458 held-out vs hybrid 0.989 on the small set).

Implements the Extractor interface against any OpenAI-compatible
chat-completions endpoint configured by environment variables:
CHIEF_LLM_BASE_URL, CHIEF_LLM_API_KEY, CHIEF_LLM_MODEL. The model
must return strict JSON; anything unparseable or off-schema falls
back to the rule extractor for that record, and the fallback is
counted. Extracted items are tagged confidence "guessing" unless the
model marks them explicitly stated, and owner/due are never invented:
missing values stay missing and needs_confirmation is set.

Cost control: pair this with the per-role cost ledger
(`chief cost-add` / `chief costs`) and a hard budget cap in the
autonomy charter; the adapter itself makes one call per record.
Transport is injectable for tests; no network in tests, no keys in
the repository.
"""
from __future__ import annotations

import json
import os
import urllib.request

from ..core import Extracted, Extractor, RuleExtractor

KINDS = {"action", "decision", "question", "risk", "commitment", "watchlist"}
SYSTEM_PROMPT = (
    "Extract work items from the record. Return ONLY a JSON array of "
    "objects with keys: kind (one of action, decision, question, risk, "
    "commitment, watchlist), title, owner (string or null), due "
    "(YYYY-MM-DD or null), explicitly_stated (boolean). Never invent "
    "an owner or a date. If nothing qualifies, return [].")


def urllib_transport(url, api_key, payload):
    request = urllib.request.Request(
        url, data=json.dumps(payload).encode(),
        headers={"Authorization": f"Bearer {api_key}",
                 "Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.loads(response.read().decode("utf-8"))


class LLMExtractor(Extractor):
    def __init__(self, base_url=None, api_key=None, model=None,
                 transport=None, fallback=None):
        self.base_url = (base_url or os.environ.get(
            "CHIEF_LLM_BASE_URL", "")).rstrip("/")
        self.api_key = api_key or os.environ.get("CHIEF_LLM_API_KEY", "")
        self.model = model or os.environ.get("CHIEF_LLM_MODEL", "")
        self.transport = transport or urllib_transport
        self.fallback = fallback or RuleExtractor()
        self.calls = 0
        self.fallbacks = 0

    def _validate(self, data):
        if not isinstance(data, list):
            raise ValueError("model output is not a JSON array")
        items = []
        for entry in data:
            if not isinstance(entry, dict):
                raise ValueError("item is not an object")
            kind = entry.get("kind")
            title = entry.get("title")
            if kind not in KINDS or not isinstance(title, str) or not title.strip():
                raise ValueError(f"off-schema item: {entry!r}")
            owner = entry.get("owner") or None
            due = entry.get("due") or None
            if due is not None and not (
                    isinstance(due, str) and len(due) == 10
                    and due[4] == "-" and due[7] == "-"):
                raise ValueError(f"bad due date: {due!r}")
            explicit = bool(entry.get("explicitly_stated"))
            items.append(Extracted(
                kind, title.strip(), owner=owner, due=due,
                needs_confirmation=not explicit or (kind == "action"
                                                   and not (owner and due)),
                meta={"confidence": "observed" if explicit else "guessing",
                      "extractor": "llm"}))
        return items

    def extract(self, text):
        if not (self.base_url and self.model):
            self.fallbacks += 1
            return self.fallback.extract(text)
        payload = {
            "model": self.model,
            "messages": [{"role": "system", "content": SYSTEM_PROMPT},
                         {"role": "user", "content": text}],
            "temperature": 0,
        }
        try:
            self.calls += 1
            response = self.transport(
                f"{self.base_url}/chat/completions", self.api_key, payload)
            content = response["choices"][0]["message"]["content"]
            return self._validate(json.loads(content))
        except Exception:
            self.fallbacks += 1
            return self.fallback.extract(text)


def _ambiguous(items):
    """Rule output that should not be trusted alone: nothing found,
    or an action/commitment missing owner or due, or anything the
    rules themselves flagged needs_confirmation."""
    if not items:
        return True
    return any(i.needs_confirmation
               or (i.kind in ("action", "commitment")
                   and not (i.owner and i.due)) for i in items)


class HybridExtractor(Extractor):
    """Rules first, LLM for what rules miss or leave ambiguous.

    Measured 2026-12-12 on the 209-line natural held-out set
    (LLM-generated lines, not real chat): rules alone precision
    1.000 / recall 0.682; LLM alone (chunked, shuffled) 0.961 /
    0.972; rule-first hybrid 0.978 / 0.989. One unchunked
    209-line batch call collapsed to 0.380/0.380 (alignment
    failure), so batching must stay small; per-record calls here
    avoid that failure mode at higher unit cost.

    Merge rule: rule items are kept verbatim (their precision is
    the asset); LLM items are added only when their (kind,
    normalized title) is new. LLM failure falls back to the rule
    result, counted. Cost control: the LLM is called only for
    ambiguous records, never for clean rule hits.
    """

    def __init__(self, llm=None, rules=None):
        self.llm = llm or LLMExtractor()
        self.rules = rules or RuleExtractor()
        self.llm_calls = 0
        self.rule_only = 0

    def extract(self, text):
        rule_items = self.rules.extract(text)
        if not _ambiguous(rule_items):
            self.rule_only += 1
            return rule_items
        self.llm_calls += 1
        llm_items = self.llm.extract(text)
        seen = {(i.kind, " ".join(i.title.lower().split()))
                for i in rule_items}
        merged = list(rule_items)
        for item in llm_items:
            key = (item.kind, " ".join(item.title.lower().split()))
            if key not in seen:
                seen.add(key)
                merged.append(item)
        return merged


def llm_configured(env=None):
    env = os.environ if env is None else env
    return bool(env.get("CHIEF_LLM_BASE_URL") and env.get("CHIEF_LLM_MODEL"))


def default_extractor(env=None):
    """Default ingestion extractor: hybrid when an LLM endpoint is
    configured, rule-only otherwise (documented fallback, counted
    in docs/13 as the low-recall path)."""
    if llm_configured(env):
        return HybridExtractor()
    return RuleExtractor()
