"""Cost optimization: tiering, caching, batching, budgets, throttling.

Stdlib only, deterministic, time injected by the caller (``now`` in
seconds, any epoch). This is the policy layer: it decides which model
tier a task starts on, whether a cached answer may be reused, how
requests batch, how often a watcher polls, whether a spend is inside
its hard cap, and how hard to throttle when the budget burns too
fast. It calls no provider, counts no real tokens, and knows no real
prices: token counts and prices are caller-supplied estimates, and
the defaults below are illustrative placeholders, not a price list.

    from cost import route_task, ContentCache, BudgetBook, BurnThrottle

    d = route_task(complexity=0.2, stakes="low")
    # {"tier": "small", "escalate_if": {...}, ...}
    e = escalation(d["tier"], confidence=0.4)
    # {"action": "escalate", "tier": "medium", ...}

    cache = ContentCache(ttl_seconds=3600)
    cache.put("summarise X", "answer", now=0, tokens_saved=1200)
    cache.get("summarise  X", now=10)["hit"]          # True

    book = BudgetBook(global_cap_tokens=1_000_000)
    book.set_budget("executor", "drafting", cap_tokens=200_000)
    book.authorize("executor", "drafting", est_tokens=5_000)

Honest limits (see docs/25-cost-optimization.md): complexity and
confidence are caller estimates, not measurements; the cache is
exact-match on a normalised hash, not semantic similarity; token
estimation is a chars-per-token heuristic; compression is extractive
and can drop nuance; a budget cap only binds callers who ask before
spending and report actuals after.
"""
from __future__ import annotations

import hashlib
import math
import re
from dataclasses import dataclass, field

# --------------------------------------------------------------------------
# 0. Tiers and prices (illustrative; caller overrides)
# --------------------------------------------------------------------------

TIERS = ("local", "small", "medium", "large", "frontier")
TIER_RANK = {t: i for i, t in enumerate(TIERS)}


@dataclass(frozen=True)
class ModelPrice:
    """Cost per 1,000 tokens. Defaults are placeholders, not quotes."""
    name: str
    tier: str
    input_per_1k: float
    output_per_1k: float
    cached_input_per_1k: float | None = None  # None = no cache discount

    def __post_init__(self):
        if self.tier not in TIER_RANK:
            raise ValueError(f"unknown tier {self.tier!r}")
        if min(self.input_per_1k, self.output_per_1k) < 0:
            raise ValueError("prices must be >= 0")


DEFAULT_PRICES = {
    "local": ModelPrice("local", "local", 0.0, 0.0),
    "small": ModelPrice("small", "small", 0.0002, 0.0008, 0.00005),
    "medium": ModelPrice("medium", "medium", 0.001, 0.004, 0.00025),
    "large": ModelPrice("large", "large", 0.003, 0.012, 0.00075),
    "frontier": ModelPrice("frontier", "frontier", 0.01, 0.04, 0.0025),
}


def estimate_cost(tier_or_price, input_tokens=0, output_tokens=0,
                  cached_input_tokens=0, prices=None):
    """Estimated spend in the caller's currency units.

    ``cached_input_tokens`` is the subset of ``input_tokens`` served
    from a provider prompt cache; it is billed at the cached rate
    when the price defines one, else at the full input rate.
    """
    price = tier_or_price
    if isinstance(price, str):
        table = prices or DEFAULT_PRICES
        if price not in table:
            raise ValueError(f"no price for tier {price!r}")
        price = table[price]
    if min(input_tokens, output_tokens, cached_input_tokens) < 0:
        raise ValueError("token counts must be >= 0")
    cached = min(cached_input_tokens, input_tokens)
    cached_rate = (price.cached_input_per_1k
                   if price.cached_input_per_1k is not None
                   else price.input_per_1k)
    return ((input_tokens - cached) / 1000.0 * price.input_per_1k
            + cached / 1000.0 * cached_rate
            + output_tokens / 1000.0 * price.output_per_1k)


def estimate_tokens(text):
    """Rough token count: ~4 chars/token for ASCII, ~1.5 for CJK.

    A heuristic for budgeting, never for billing. Real tokenizers
    differ by model and content; code and numbers run denser.
    """
    if not text:
        return 0
    cjk = sum(1 for ch in text
              if "\u3040" <= ch <= "\u30ff" or "\u4e00" <= ch <= "\u9fff"
              or "\uac00" <= ch <= "\ud7a3")
    rest = len(text) - cjk
    return max(1, math.ceil(rest / 4.0 + cjk / 1.5))


# --------------------------------------------------------------------------
# 1. Model tiering: small first, escalate on evidence
# --------------------------------------------------------------------------

STAKES_FLOOR = {"low": "local", "normal": "small",
                "high": "medium", "irreversible": "large"}


def complexity_score(*, input_tokens=0, reasoning_steps=1, tools=0,
                     ambiguity=0.0, novelty=0.0, constraints=0):
    """Heuristic 0..1 complexity from observable task features.

    Weights are a starting prior, not a fitted model. Calibrate
    against logged escalation outcomes before trusting the cutoffs.
    """
    for name, v in (("ambiguity", ambiguity), ("novelty", novelty)):
        if not 0.0 <= v <= 1.0:
            raise ValueError(f"{name} must be in 0..1")
    if min(input_tokens, reasoning_steps, tools, constraints) < 0:
        raise ValueError("feature counts must be >= 0")
    score = (0.25 * min(1.0, input_tokens / 32000.0)
             + 0.25 * min(1.0, reasoning_steps / 10.0)
             + 0.15 * min(1.0, tools / 6.0)
             + 0.15 * ambiguity
             + 0.10 * novelty
             + 0.10 * min(1.0, constraints / 8.0))
    return round(min(1.0, score), 4)


def initial_tier(complexity, stakes="normal"):
    """Smallest tier that plausibly handles the task. Never below the
    stakes floor: cheap is not a reason to under-power a decision
    that cannot be undone."""
    if not 0.0 <= complexity <= 1.0:
        raise ValueError("complexity must be in 0..1")
    if stakes not in STAKES_FLOOR:
        raise ValueError(f"stakes must be one of {sorted(STAKES_FLOOR)}")
    if complexity < 0.15:
        tier = "local"
    elif complexity < 0.40:
        tier = "small"
    elif complexity < 0.65:
        tier = "medium"
    elif complexity < 0.85:
        tier = "large"
    else:
        tier = "frontier"
    floor = STAKES_FLOOR[stakes]
    return tier if TIER_RANK[tier] >= TIER_RANK[floor] else floor


def route_task(*, complexity=None, stakes="normal", confidence_floor=0.75,
               max_attempts=3, **features):
    """Plan a small-first attempt ladder for one task.

    Returns the starting tier plus the escalation contract: escalate
    when confidence is below ``confidence_floor``, verification
    fails, or independent attempts disagree. ``max_attempts`` bounds
    total tries across tiers so escalation cannot loop into spend.
    """
    if complexity is None:
        complexity = complexity_score(**features)
    if not 0.0 <= confidence_floor <= 1.0:
        raise ValueError("confidence_floor must be in 0..1")
    if max_attempts < 1:
        raise ValueError("max_attempts must be >= 1")
    start = initial_tier(complexity, stakes)
    ladder = list(TIERS[TIER_RANK[start]:TIER_RANK[start] + max_attempts])
    return {
        "tier": start,
        "complexity": complexity,
        "stakes": stakes,
        "ladder": ladder,
        "max_attempts": max_attempts,
        "escalate_if": {
            "confidence_below": confidence_floor,
            "verification_failed": True,
            "attempts_disagree": True,
        },
    }


def escalation(current_tier, *, confidence=None, verified=None,
               disagrees=False, stakes="normal", attempt=1,
               max_attempts=3, confidence_floor=0.75):
    """Decide accept / escalate / give up after one attempt.

    Escalates one tier at a time, except a high-stakes attempt with
    very low confidence jumps two (re-trying near-identical capability
    wastes a paid attempt). At the top tier or the attempt cap the
    answer is ``stop`` with the reason, never a silent retry.
    """
    if current_tier not in TIER_RANK:
        raise ValueError(f"unknown tier {current_tier!r}")
    if confidence is not None and not 0.0 <= confidence <= 1.0:
        raise ValueError("confidence must be in 0..1")
    reasons = []
    if verified is False:
        reasons.append("verification_failed")
    if disagrees:
        reasons.append("attempts_disagree")
    if confidence is not None and confidence < confidence_floor:
        reasons.append("low_confidence")
    if not reasons:
        return {"action": "accept", "tier": current_tier, "reasons": []}
    if attempt >= max_attempts:
        return {"action": "stop", "tier": current_tier,
                "reasons": reasons + ["attempt_cap_reached"]}
    jump = 2 if (stakes in ("high", "irreversible")
                 and confidence is not None and confidence < 0.4) else 1
    nxt = TIER_RANK[current_tier] + jump
    if nxt >= len(TIERS):
        if TIER_RANK[current_tier] == len(TIERS) - 1:
            return {"action": "stop", "tier": current_tier,
                    "reasons": reasons + ["already_at_top_tier"]}
        nxt = len(TIERS) - 1
    return {"action": "escalate", "tier": TIERS[nxt], "reasons": reasons}


def expected_ladder_cost(ladder, *, input_tokens, output_tokens,
                         success_prob, prices=None):
    """Expected cost of trying ladder tiers in order until success.

    ``success_prob`` maps tier -> P(accept at that tier | reached it).
    Small-first only wins when the small tier succeeds often enough;
    this makes that condition a number instead of a slogan. Returns
    expected cost, P(eventual success), and the always-top-tier cost
    for comparison.
    """
    if not ladder:
        raise ValueError("ladder must not be empty")
    expected, reach = 0.0, 1.0
    for tier in ladder:
        p = success_prob.get(tier)
        if p is None or not 0.0 <= p <= 1.0:
            raise ValueError(f"success_prob[{tier!r}] must be in 0..1")
        expected += reach * estimate_cost(
            tier, input_tokens, output_tokens, prices=prices)
        reach *= (1.0 - p)
    return {
        "expected_cost": expected,
        "success_probability": 1.0 - reach,
        "always_top_cost": estimate_cost(
            ladder[-1], input_tokens, output_tokens, prices=prices),
        "small_first_wins": expected < estimate_cost(
            ladder[-1], input_tokens, output_tokens, prices=prices),
    }


# --------------------------------------------------------------------------
# 2. Caching and dedupe: normalised content hash + TTL + LRU bound
# --------------------------------------------------------------------------

_WS = re.compile(r"\s+")


def normalise(text, *, lowercase=True):
    """Whitespace-collapsed (optionally lowercased) text for hashing.

    Normalisation is a correctness choice, not a free win: lowercasing
    merges prompts that differ only in case, which is wrong for code
    and names. Callers who care pass ``lowercase=False``.
    """
    out = _WS.sub(" ", text.strip())
    return out.lower() if lowercase else out


def content_hash(*parts, lowercase=True):
    """Stable hash over all key parts (prompt, model, params, version).

    Include everything that changes the answer: model name, system
    prompt version, temperature bucket, data snapshot id. A cache key
    that omits one of those serves stale answers confidently.
    """
    joined = "\x1f".join(normalise(str(p), lowercase=lowercase)
                          for p in parts)
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()


@dataclass
class _CacheEntry:
    value: object
    stored_at: float
    ttl: float
    tokens_saved: int = 0     # tokens a hit avoids re-spending
    tags: tuple = ()
    last_used: float = 0.0
    hits: int = 0


class ContentCache:
    """Exact-match response cache with TTL expiry and an LRU bound.

    Not semantic: paraphrases miss. That is deliberate; a near-match
    cache needs an embedding model and a similarity threshold whose
    false-hit cost (a wrong answer served as fresh) is usually worse
    than the miss cost. Stats track estimated tokens saved by hits.
    """

    def __init__(self, ttl_seconds=3600.0, max_entries=1024):
        if ttl_seconds <= 0 or max_entries < 1:
            raise ValueError("need ttl_seconds > 0 and max_entries >= 1")
        self.ttl = ttl_seconds
        self.max_entries = max_entries
        self._entries: dict[str, _CacheEntry] = {}
        self.hits = self.misses = self.expirations = self.evictions = 0
        self.tokens_saved = 0

    def _expired(self, entry, now):
        return now - entry.stored_at >= entry.ttl

    def put(self, key_parts, value, *, now, ttl=None, tokens_saved=0,
            tags=(), lowercase=True):
        if not isinstance(key_parts, (tuple, list)):
            key_parts = (key_parts,)
        key = content_hash(*key_parts, lowercase=lowercase)
        self._entries[key] = _CacheEntry(
            value=value, stored_at=now,
            ttl=self.ttl if ttl is None else ttl,
            tokens_saved=tokens_saved, tags=tuple(tags), last_used=now)
        while len(self._entries) > self.max_entries:
            lru = min(self._entries,
                      key=lambda k: self._entries[k].last_used)
            del self._entries[lru]
            self.evictions += 1
        return key

    def get(self, key_parts, *, now, lowercase=True):
        if not isinstance(key_parts, (tuple, list)):
            key_parts = (key_parts,)
        key = content_hash(*key_parts, lowercase=lowercase)
        entry = self._entries.get(key)
        if entry is None:
            self.misses += 1
            return {"hit": False, "value": None, "reason": "absent"}
        if self._expired(entry, now):
            del self._entries[key]
            self.misses += 1
            self.expirations += 1
            return {"hit": False, "value": None, "reason": "expired"}
        entry.last_used = now
        entry.hits += 1
        self.hits += 1
        self.tokens_saved += entry.tokens_saved
        return {"hit": True, "value": entry.value,
                "age_seconds": now - entry.stored_at,
                "tokens_saved": entry.tokens_saved}

    def invalidate(self, *, tag=None, key_parts=None, lowercase=True):
        """Drop entries by tag (e.g. source data changed) or exact key."""
        if (tag is None) == (key_parts is None):
            raise ValueError("pass exactly one of tag= or key_parts=")
        if key_parts is not None:
            if not isinstance(key_parts, (tuple, list)):
                key_parts = (key_parts,)
            key = content_hash(*key_parts, lowercase=lowercase)
            return 1 if self._entries.pop(key, None) is not None else 0
        doomed = [k for k, e in self._entries.items() if tag in e.tags]
        for k in doomed:
            del self._entries[k]
        return len(doomed)

    def purge_expired(self, *, now):
        doomed = [k for k, e in self._entries.items()
                  if self._expired(e, now)]
        for k in doomed:
            del self._entries[k]
        self.expirations += len(doomed)
        return len(doomed)

    def stats(self):
        total = self.hits + self.misses
        return {
            "entries": len(self._entries),
            "hits": self.hits, "misses": self.misses,
            "hit_rate": (self.hits / total) if total else None,
            "expirations": self.expirations,
            "evictions": self.evictions,
            "tokens_saved": self.tokens_saved,
        }


def dedupe_requests(requests, *, key=lambda r: r, lowercase=True):
    """Collapse duplicate requests in one wave before paying for them.

    Returns the unique requests (first occurrence wins, order kept)
    and a map from every input index to its unique index, so results
    fan back out to all waiters.
    """
    unique, index_of, mapping = [], {}, []
    for i, req in enumerate(requests):
        h = content_hash(key(req), lowercase=lowercase)
        if h not in index_of:
            index_of[h] = len(unique)
            unique.append(req)
        mapping.append(index_of[h])
    return {"unique": unique, "mapping": mapping,
            "duplicates_removed": len(requests) - len(unique)}


# --------------------------------------------------------------------------
# 3. Batching planner: shared prefix paid once, deadlines respected
# --------------------------------------------------------------------------

@dataclass
class BatchItem:
    item_id: str
    input_tokens: int
    output_tokens: int = 0
    group: str = ""              # same model/template => batchable
    priority: int = 0            # higher runs earlier
    deadline: float | None = None
    enqueued_at: float = 0.0


def plan_batches(items, *, max_items=32, max_input_tokens=100_000,
                 shared_prefix_tokens=0, tier="small", prices=None):
    """Group items into batches bounded by count and input tokens.

    Items only batch within their ``group`` (same model and prompt
    template). ``shared_prefix_tokens`` is the common system/template
    prefix: paid per item unbatched, once per batch batched (provider
    prompt-cache or true batch API; either way the saving is the
    repeated prefix). An item larger than the token cap runs alone
    and is flagged ``oversized`` rather than dropped or split here.
    """
    if max_items < 1 or max_input_tokens < 1:
        raise ValueError("batch caps must be >= 1")
    ordered = sorted(items, key=lambda it: (
        it.group, -it.priority,
        it.deadline if it.deadline is not None else math.inf,
        it.enqueued_at, it.item_id))
    batches, current, current_tokens = [], [], 0

    def flush():
        nonlocal current, current_tokens
        if current:
            batches.append(current)
            current, current_tokens = [], 0

    for item in ordered:
        if item.input_tokens < 0:
            raise ValueError("input_tokens must be >= 0")
        same_group = not current or current[0].group == item.group
        fits = (len(current) < max_items
                and current_tokens + item.input_tokens <= max_input_tokens)
        if current and not (same_group and fits):
            flush()
        current.append(item)
        current_tokens += item.input_tokens
        if item.input_tokens > max_input_tokens:
            flush()  # oversized: alone, flagged below
    flush()

    out, batched_cost, unbatched_cost = [], 0.0, 0.0
    for batch in batches:
        in_tok = sum(i.input_tokens for i in batch)
        out_tok = sum(i.output_tokens for i in batch)
        b_cost = estimate_cost(tier, in_tok + shared_prefix_tokens,
                               out_tok, prices=prices)
        u_cost = estimate_cost(
            tier, in_tok + shared_prefix_tokens * len(batch),
            out_tok, prices=prices)
        batched_cost += b_cost
        unbatched_cost += u_cost
        out.append({
            "group": batch[0].group,
            "item_ids": [i.item_id for i in batch],
            "input_tokens": in_tok + shared_prefix_tokens,
            "output_tokens": out_tok,
            "oversized": any(i.input_tokens > max_input_tokens
                             for i in batch),
            "earliest_deadline": min(
                (i.deadline for i in batch if i.deadline is not None),
                default=None),
            "estimated_cost": b_cost,
        })
    return {
        "batches": out,
        "batch_count": len(out),
        "item_count": len(items),
        "estimated_cost": batched_cost,
        "unbatched_cost": unbatched_cost,
        "estimated_saving": unbatched_cost - batched_cost,
    }


def should_flush(*, pending, oldest_enqueued_at, now, max_items=32,
                 max_wait_seconds=60.0, earliest_deadline=None,
                 lead_seconds=5.0):
    """Flush a partial batch when full, stale, or a deadline nears.

    Batching trades latency for cost; the wait cap and deadline lead
    are what keep that trade bounded.
    """
    if pending <= 0:
        return {"flush": False, "reason": "empty"}
    if pending >= max_items:
        return {"flush": True, "reason": "full"}
    if earliest_deadline is not None and now + lead_seconds >= earliest_deadline:
        return {"flush": True, "reason": "deadline"}
    if now - oldest_enqueued_at >= max_wait_seconds:
        return {"flush": True, "reason": "max_wait"}
    return {"flush": False, "reason": "waiting",
            "wait_more_seconds": max_wait_seconds - (now - oldest_enqueued_at)}


# --------------------------------------------------------------------------
# 4. Adaptive cadence: poll fast when things change, back off when not
# --------------------------------------------------------------------------

class CadenceController:
    """Interval adapts to observed change volume via an EMA.

    Each observation reports how much changed since the last poll
    (``change_volume`` in caller units: changed items, diff lines, a
    0..1 ratio). No change stretches the interval toward
    ``max_interval``; volume at or above ``hot_volume`` compresses it
    toward ``min_interval``. The EMA keeps one burst or one quiet
    poll from whipsawing the schedule.
    """

    def __init__(self, *, base_interval=3600.0, min_interval=300.0,
                 max_interval=86400.0, hot_volume=10.0, alpha=0.4):
        if not 0 < min_interval <= base_interval <= max_interval:
            raise ValueError("need 0 < min <= base <= max interval")
        if hot_volume <= 0 or not 0 < alpha <= 1:
            raise ValueError("need hot_volume > 0 and alpha in (0, 1]")
        self.base, self.min_i, self.max_i = (base_interval, min_interval,
                                             max_interval)
        self.hot_volume, self.alpha = hot_volume, alpha
        self.interval = base_interval
        # Seed the EMA at the heat that reproduces base_interval, so
        # the first observation moves the interval part-way instead
        # of slamming it to an extreme.
        base_heat = ((math.log(max_interval) - math.log(base_interval))
                     / (math.log(max_interval) - math.log(min_interval)))
        self.ema_volume = base_heat * hot_volume
        self.last_poll = None
        self.polls = 0

    def observe(self, change_volume, *, now):
        if change_volume < 0:
            raise ValueError("change_volume must be >= 0")
        if self.last_poll is not None and now < self.last_poll:
            raise ValueError("clock went backwards")
        self.ema_volume = (change_volume if self.ema_volume is None
                           else self.alpha * change_volume
                           + (1 - self.alpha) * self.ema_volume)
        heat = min(1.0, self.ema_volume / self.hot_volume)
        # heat 0 -> max_interval, heat 1 -> min_interval, log-scale so
        # mid-heat lands near the geometric mean, not the arithmetic.
        target = math.exp(math.log(self.max_i)
                          + heat * (math.log(self.min_i)
                                    - math.log(self.max_i)))
        self.interval = min(self.max_i, max(self.min_i, target))
        self.last_poll = now
        self.polls += 1
        return {"interval_seconds": self.interval,
                "next_due": now + self.interval,
                "ema_volume": self.ema_volume, "heat": heat}

    def due(self, *, now):
        if self.last_poll is None:
            return True
        return now >= self.last_poll + self.interval

    def polls_per_day(self):
        return 86400.0 / self.interval


# --------------------------------------------------------------------------
# 5. Token budgets per role/layer with hard caps
# --------------------------------------------------------------------------

class BudgetBook:
    """Hard caps at three levels: (role, layer), layer, and global.

    A spend must fit every level that has a cap. ``authorize`` checks
    an estimate before the call; ``record`` books the actual after.
    Reservations hold headroom for in-flight calls so parallel
    workers cannot each pass against the same remaining budget.
    Caps are hard: authorize denies rather than warns, and recording
    an actual above the cap is flagged ``breach`` (it happened; the
    book reports it, it cannot unspend it).
    """

    def __init__(self, *, global_cap_tokens=None, global_cap_cost=None):
        self.global_cap_tokens = global_cap_tokens
        self.global_cap_cost = global_cap_cost
        self._caps = {}        # (role, layer) -> {tokens, cost}
        self._layer_caps = {}  # layer -> {tokens, cost}
        self._spent = {}       # (role, layer) -> {tokens, cost, calls}
        self._reserved = {}    # reservation id -> dict
        self._next_reservation = 1

    def set_budget(self, role, layer, *, cap_tokens=None, cap_cost=None):
        if cap_tokens is None and cap_cost is None:
            raise ValueError("set at least one of cap_tokens / cap_cost")
        self._caps[(role, layer)] = {"tokens": cap_tokens, "cost": cap_cost}

    def set_layer_budget(self, layer, *, cap_tokens=None, cap_cost=None):
        if cap_tokens is None and cap_cost is None:
            raise ValueError("set at least one of cap_tokens / cap_cost")
        self._layer_caps[layer] = {"tokens": cap_tokens, "cost": cap_cost}

    def _used(self, role=None, layer=None, include_reserved=True):
        tokens = cost = 0
        for (r, l), s in self._spent.items():
            if role is not None and r != role:
                continue
            if layer is not None and l != layer:
                continue
            tokens += s["tokens"]
            cost += s["cost"]
        if include_reserved:
            for res in self._reserved.values():
                if role is not None and res["role"] != role:
                    continue
                if layer is not None and res["layer"] != layer:
                    continue
                tokens += res["tokens"]
                cost += res["cost"]
        return tokens, cost

    def _checks(self, role, layer, est_tokens, est_cost):
        """(scope, cap_tokens, used_tokens, cap_cost, used_cost) rows."""
        rows = []
        cap = self._caps.get((role, layer))
        if cap:
            rows.append((f"{role}/{layer}", cap, self._used(role, layer)))
        cap = self._layer_caps.get(layer)
        if cap:
            rows.append((f"layer:{layer}", cap, self._used(layer=layer)))
        if self.global_cap_tokens is not None or self.global_cap_cost is not None:
            rows.append(("global",
                         {"tokens": self.global_cap_tokens,
                          "cost": self.global_cap_cost},
                         self._used()))
        return rows

    def authorize(self, role, layer, *, est_tokens=0, est_cost=0.0,
                  reserve=False):
        if est_tokens < 0 or est_cost < 0:
            raise ValueError("estimates must be >= 0")
        for scope, cap, (used_t, used_c) in self._checks(
                role, layer, est_tokens, est_cost):
            if cap["tokens"] is not None and used_t + est_tokens > cap["tokens"]:
                return {"allowed": False, "scope": scope,
                        "reason": "token_cap",
                        "remaining_tokens": cap["tokens"] - used_t}
            if cap["cost"] is not None and used_c + est_cost > cap["cost"]:
                return {"allowed": False, "scope": scope,
                        "reason": "cost_cap",
                        "remaining_cost": cap["cost"] - used_c}
        result = {"allowed": True, "scope": None, "reason": "within_caps"}
        if reserve:
            rid = self._next_reservation
            self._next_reservation += 1
            self._reserved[rid] = {"role": role, "layer": layer,
                                   "tokens": est_tokens, "cost": est_cost}
            result["reservation_id"] = rid
        return result

    def release(self, reservation_id):
        return self._reserved.pop(reservation_id, None) is not None

    def record(self, role, layer, *, tokens=0, cost=0.0,
               reservation_id=None):
        if tokens < 0 or cost < 0:
            raise ValueError("actuals must be >= 0")
        if reservation_id is not None:
            self.release(reservation_id)
        slot = self._spent.setdefault((role, layer),
                                      {"tokens": 0, "cost": 0.0, "calls": 0})
        slot["tokens"] += tokens
        slot["cost"] += cost
        slot["calls"] += 1
        # Breach is about actuals, so compare spent-only totals
        # (reservations are headroom, not spend) against each cap.
        scopes = [(f"{role}/{layer}", self._caps.get((role, layer)),
                   (role, layer)),
                  (f"layer:{layer}", self._layer_caps.get(layer),
                   (None, layer)),
                  ("global",
                   {"tokens": self.global_cap_tokens,
                    "cost": self.global_cap_cost}, (None, None))]
        breaches = []
        for scope, cap, (r, l) in scopes:
            if not cap:
                continue
            spent_t, spent_c = self._used(r, l, include_reserved=False)
            if ((cap["tokens"] is not None and spent_t > cap["tokens"])
                    or (cap["cost"] is not None
                        and spent_c > cap["cost"])):
                breaches.append(scope)
        return {"recorded": True, "breach": bool(breaches),
                "breach_scopes": breaches,
                "role_layer_total": dict(slot)}

    def remaining(self, role, layer):
        cap = self._caps.get((role, layer), {})
        used_t, used_c = self._used(role, layer)
        return {
            "tokens": (cap["tokens"] - used_t
                       if cap.get("tokens") is not None else None),
            "cost": (cap["cost"] - used_c
                     if cap.get("cost") is not None else None),
            "used_tokens": used_t, "used_cost": used_c,
        }

    def utilisation(self):
        out = {}
        for (role, layer), cap in sorted(self._caps.items()):
            used_t, used_c = self._used(role, layer,
                                        include_reserved=False)
            out[f"{role}/{layer}"] = {
                "token_fraction": (used_t / cap["tokens"]
                                   if cap["tokens"] else None),
                "cost_fraction": (used_c / cap["cost"]
                                  if cap["cost"] else None),
                "used_tokens": used_t, "used_cost": used_c,
            }
        return out

    def reset_period(self):
        """Zero spend for a new period. Caps and reservations persist;
        in-flight reservations still hold headroom in the new period."""
        self._spent.clear()


# --------------------------------------------------------------------------
# 6. Local/free judge routing preference
# --------------------------------------------------------------------------

LOCALITY_RANK = {"local": 0, "free": 1, "paid": 2}
SENSITIVITY_ALLOWED = {
    # Where data of each sensitivity may be judged at all. Free tiers
    # commonly train on inputs or log them; private data stays local
    # or on a paid contract, never on a free tier by default.
    "public": ("local", "free", "paid"),
    "synthetic": ("local", "free", "paid"),
    "internal": ("local", "paid"),
    "private": ("local", "paid"),
}


@dataclass
class JudgeCandidate:
    name: str
    locality: str               # local | free | paid
    family: str = ""            # model family, for independence
    quality: float = 0.5        # caller-scored 0..1 on judge tasks
    latency_seconds: float = 10.0
    available: bool = True
    quota_remaining: int | None = None   # None = unmetered/unknown

    def __post_init__(self):
        if self.locality not in LOCALITY_RANK:
            raise ValueError(f"locality must be one of {sorted(LOCALITY_RANK)}")
        if not 0.0 <= self.quality <= 1.0:
            raise ValueError("quality must be in 0..1")


def route_judge(candidates, *, executor_family=None, sensitivity="synthetic",
                min_quality=0.0, max_latency_seconds=None):
    """Pick a judge: local first, then free, then paid.

    Hard filters before preference: availability, quota, data
    sensitivity vs locality, family independence from the executor
    (a model judging its own family's output is not a check), and
    the quality floor. Within a locality, higher quality wins, then
    lower latency. Returns the pick plus every rejection reason, so
    "why did the paid judge run?" is answerable from the log. When
    nothing qualifies the result is ``judge: None`` — the caller
    decides whether to queue, relax the floor, or skip judging;
    this function never silently relaxes a filter.
    """
    if sensitivity not in SENSITIVITY_ALLOWED:
        raise ValueError(f"sensitivity must be one of "
                         f"{sorted(SENSITIVITY_ALLOWED)}")
    allowed_localities = SENSITIVITY_ALLOWED[sensitivity]
    eligible, rejected = [], {}
    for c in candidates:
        reasons = []
        if not c.available:
            reasons.append("unavailable")
        if c.quota_remaining is not None and c.quota_remaining <= 0:
            reasons.append("quota_exhausted")
        if c.locality not in allowed_localities:
            reasons.append(f"{c.locality}_not_allowed_for_{sensitivity}")
        if executor_family and c.family and c.family == executor_family:
            reasons.append("same_family_as_executor")
        if c.quality < min_quality:
            reasons.append("below_quality_floor")
        if (max_latency_seconds is not None
                and c.latency_seconds > max_latency_seconds):
            reasons.append("too_slow")
        if reasons:
            rejected[c.name] = reasons
        else:
            eligible.append(c)
    eligible.sort(key=lambda c: (LOCALITY_RANK[c.locality], -c.quality,
                                 c.latency_seconds, c.name))
    pick = eligible[0] if eligible else None
    return {
        "judge": pick.name if pick else None,
        "locality": pick.locality if pick else None,
        "paid": bool(pick and pick.locality == "paid"),
        "fallback_order": [c.name for c in eligible[1:]],
        "rejected": rejected,
    }


# --------------------------------------------------------------------------
# 7. Compression and summarisation tiers
# --------------------------------------------------------------------------

# tier -> target fraction of original tokens retained
COMPRESSION_TIERS = {
    "verbatim": 1.0,
    "light": 0.7,        # trim redundancy, keep structure
    "medium": 0.4,       # summary with key facts and numbers
    "aggressive": 0.15,  # headline facts only
    "pointer": 0.02,     # title + where the full text lives
}


def compression_plan(*, tokens, budget_tokens, importance=0.5):
    """Choose the least lossy tier that fits the token budget.

    Importance buys budget share: a high-importance item may exceed
    its nominal share only by naming the overage, never silently.
    """
    if tokens < 0 or budget_tokens < 0:
        raise ValueError("token counts must be >= 0")
    if not 0.0 <= importance <= 1.0:
        raise ValueError("importance must be in 0..1")
    if tokens <= budget_tokens:
        return {"tier": "verbatim", "target_tokens": tokens,
                "fits": True, "overage_tokens": 0}
    for tier in ("light", "medium", "aggressive", "pointer"):
        target = max(1, math.ceil(tokens * COMPRESSION_TIERS[tier]))
        if target <= budget_tokens:
            return {"tier": tier, "target_tokens": target,
                    "fits": True, "overage_tokens": 0}
    target = max(1, math.ceil(tokens * COMPRESSION_TIERS["pointer"]))
    return {"tier": "pointer", "target_tokens": target, "fits": False,
            "overage_tokens": target - budget_tokens,
            "note": "even a pointer exceeds budget; drop or raise budget"}


def summarisation_tier(*, age_days, importance=0.5, accesses=0):
    """How much of an old item to keep in active context.

    Recent or important or frequently-read items stay detailed;
    old, unimportant, unread items decay to a pointer. The full text
    lives in storage regardless: this tiers context, not retention.
    """
    if age_days < 0 or accesses < 0:
        raise ValueError("age_days and accesses must be >= 0")
    if not 0.0 <= importance <= 1.0:
        raise ValueError("importance must be in 0..1")
    score = importance + min(0.3, accesses * 0.05) - min(0.6, age_days / 180.0)
    if score >= 0.75:
        return "verbatim"
    if score >= 0.5:
        return "light"
    if score >= 0.3:
        return "medium"
    if score >= 0.1:
        return "aggressive"
    return "pointer"


_SENTENCE = re.compile(r"[^.!?\n]+[.!?]?")
_WORD = re.compile(r"[a-z0-9]+")
_KEEP_MARKERS = ("decid", "agree", "must", "deadline", "budget", "risk",
                 "error", "fail", "approve", "reject", "owner")


def compress_text(text, *, target_tokens):
    """Extractive compression to roughly ``target_tokens``.

    Keeps sentences scored by word distinctiveness, always favouring the
    first sentence, sentences with numbers, and decision/risk
    markers; original order is preserved. Extractive means every
    kept word is the author's, but dropped sentences can carry the
    caveat that mattered. Never use on text whose omissions would
    mislead (contracts, medical, safety) without human review.
    """
    if target_tokens < 1:
        raise ValueError("target_tokens must be >= 1")
    original_tokens = estimate_tokens(text)
    if original_tokens <= target_tokens:
        return {"text": text, "tier_applied": "verbatim",
                "original_tokens": original_tokens,
                "compressed_tokens": original_tokens, "ratio": 1.0}
    sentences = [s.strip() for s in _SENTENCE.findall(text) if s.strip()]
    if not sentences:
        return {"text": "", "tier_applied": "pointer",
                "original_tokens": original_tokens,
                "compressed_tokens": 0, "ratio": 0.0}
    # Sentence-frequency (IDF-style) scoring: words repeated in every
    # sentence are boilerplate and carry little information, so they
    # score near zero; distinctive words score high. Plain term
    # frequency does the opposite and keeps the filler.
    doc_freq = {}
    for s in sentences:
        for w in set(_WORD.findall(s.lower())):
            if len(w) > 3:
                doc_freq[w] = doc_freq.get(w, 0) + 1
    n = len(sentences)

    def score(i, s):
        words = [w for w in _WORD.findall(s.lower()) if len(w) > 3]
        base = (sum(math.log((n + 1) / (doc_freq.get(w, 0) + 1))
                    for w in words)
                / max(1, len(words)))
        bonus = 0.0
        if i == 0:
            bonus += 2.0
        if any(ch.isdigit() for ch in s):
            bonus += 1.5
        if any(m in s.lower() for m in _KEEP_MARKERS):
            bonus += 1.5
        return base + bonus

    ranked = sorted(range(len(sentences)),
                    key=lambda i: -score(i, sentences[i]))
    kept, used = set(), 0
    for i in ranked:
        cost = estimate_tokens(sentences[i])
        if kept and used + cost > target_tokens:
            continue
        kept.add(i)
        used += cost
        if used >= target_tokens:
            break
    out = " ".join(sentences[i] for i in sorted(kept))
    # Hard char guard: one very long sentence can still overshoot.
    max_chars = target_tokens * 4
    if len(out) > max_chars:
        out = out[:max_chars].rsplit(" ", 1)[0]
    compressed = estimate_tokens(out)
    return {"text": out, "tier_applied": "extractive",
            "original_tokens": original_tokens,
            "compressed_tokens": compressed,
            "ratio": (compressed / original_tokens
                      if original_tokens else 1.0),
            "sentences_kept": len(kept),
            "sentences_total": len(sentences)}


# --------------------------------------------------------------------------
# 8. Cost-per-outcome metrics
# --------------------------------------------------------------------------

class OutcomeLedger:
    """Spend joined to outcomes, so cheap-but-useless is visible.

    Cost per call rewards volume; cost per accepted outcome rewards
    results. ``value`` is caller-defined (revenue, minutes saved,
    any unit) and only meaningful if recorded consistently.
    """

    def __init__(self):
        self._rows = []

    def record(self, *, cost, tokens=0, outcome="accepted", success=True,
               role="", tier="", value=None):
        if cost < 0 or tokens < 0:
            raise ValueError("cost and tokens must be >= 0")
        self._rows.append({"cost": cost, "tokens": tokens,
                           "outcome": outcome, "success": bool(success),
                           "role": role, "tier": tier, "value": value})

    def _summarise(self, rows):
        total_cost = sum(r["cost"] for r in rows)
        total_tokens = sum(r["tokens"] for r in rows)
        successes = sum(1 for r in rows if r["success"])
        values = [r["value"] for r in rows if r["value"] is not None]
        return {
            "calls": len(rows),
            "successes": successes,
            "success_rate": (successes / len(rows)) if rows else None,
            "total_cost": total_cost,
            "total_tokens": total_tokens,
            "cost_per_call": (total_cost / len(rows)) if rows else None,
            "cost_per_success": (total_cost / successes
                                 if successes else None),
            "wasted_cost": sum(r["cost"] for r in rows if not r["success"]),
            "value_recorded": sum(values) if values else None,
            "cost_per_value": (total_cost / sum(values)
                               if values and sum(values) else None),
        }

    def summary(self):
        out = self._summarise(self._rows)
        for key in ("role", "tier", "outcome"):
            groups = {}
            for r in self._rows:
                groups.setdefault(r[key] or "(unset)", []).append(r)
            out[f"by_{key}"] = {k: self._summarise(v)
                                for k, v in sorted(groups.items())}
        return out


# --------------------------------------------------------------------------
# 9. Auto-throttle on budget burn
# --------------------------------------------------------------------------

# level -> (max tier allowed, cadence multiplier, batch-only, min priority)
THROTTLE_LEVELS = {
    "normal":   {"max_tier": "frontier", "cadence_multiplier": 1.0,
                 "batch_only": False, "min_priority": 0},
    "watch":    {"max_tier": "large", "cadence_multiplier": 1.5,
                 "batch_only": False, "min_priority": 0},
    "throttle": {"max_tier": "medium", "cadence_multiplier": 3.0,
                 "batch_only": True, "min_priority": 1},
    "severe":   {"max_tier": "small", "cadence_multiplier": 8.0,
                 "batch_only": True, "min_priority": 2},
    "halt":     {"max_tier": "local", "cadence_multiplier": math.inf,
                 "batch_only": True, "min_priority": 3},
}
_LEVEL_ORDER = list(THROTTLE_LEVELS)


def burn_assessment(*, budget, spent, period_start, period_end, now):
    """Compare spend pace with time pace; project exhaustion.

    ``burn_ratio`` is fraction of budget spent divided by fraction of
    period elapsed: 1.0 is exactly on pace, 2.0 spends twice as fast
    as the period allows. Levels escalate on burn ratio and on
    absolute fraction spent (a budget 95% gone throttles hard even
    late in the period). Priority 3 is reserved for work that must
    run even at halt (safety, owner-direct); everything else defers.
    """
    if budget <= 0:
        raise ValueError("budget must be > 0")
    if spent < 0:
        raise ValueError("spent must be >= 0")
    if not period_start < period_end:
        raise ValueError("need period_start < period_end")
    elapsed_fraction = min(1.0, max(0.0, (now - period_start)
                                    / (period_end - period_start)))
    spent_fraction = spent / budget
    burn_ratio = (spent_fraction / elapsed_fraction
                  if elapsed_fraction > 0 else
                  (math.inf if spent > 0 else 0.0))
    if spent_fraction >= 1.0:
        level = "halt"
    elif spent_fraction >= 0.9 or burn_ratio >= 3.0:
        level = "severe"
    elif spent_fraction >= 0.75 or burn_ratio >= 2.0:
        level = "throttle"
    elif burn_ratio >= 1.25:
        level = "watch"
    else:
        level = "normal"
    # Linear projection at current pace; None when nothing spent yet.
    projected_exhaustion = None
    if spent > 0 and now > period_start:
        rate = spent / (now - period_start)
        projected_exhaustion = period_start + budget / rate
    policy = THROTTLE_LEVELS[level]
    return {
        "level": level,
        "spent_fraction": spent_fraction,
        "elapsed_fraction": elapsed_fraction,
        "burn_ratio": burn_ratio,
        "projected_exhaustion": projected_exhaustion,
        "exhausts_before_period_end": (
            projected_exhaustion is not None
            and projected_exhaustion < period_end),
        **policy,
    }


def throttle_gate(assessment, *, priority=0, tier="small"):
    """May this work run now, at this tier, under the throttle level?"""
    if tier not in TIER_RANK:
        raise ValueError(f"unknown tier {tier!r}")
    if priority < assessment["min_priority"]:
        return {"allowed": False, "reason": "below_min_priority",
                "level": assessment["level"], "defer": True}
    capped = tier
    if TIER_RANK[tier] > TIER_RANK[assessment["max_tier"]]:
        capped = assessment["max_tier"]
    return {"allowed": True, "tier": capped,
            "tier_capped": capped != tier,
            "batch_only": assessment["batch_only"],
            "level": assessment["level"]}


class BurnThrottle:
    """Stateful throttle with hysteresis so levels do not flap.

    Escalation is immediate; de-escalation requires the burn ratio
    to fall below the level's entry threshold minus ``hysteresis``
    and a cooldown since the last change. Flapping between tiers
    mid-task costs more in retries than it saves.
    """

    _ENTRY = {"watch": 1.25, "throttle": 2.0, "severe": 3.0}

    def __init__(self, *, budget, period_start, period_end,
                 hysteresis=0.25, cooldown_seconds=300.0):
        if budget <= 0 or not period_start < period_end:
            raise ValueError("need budget > 0 and period_start < period_end")
        self.budget, self.start, self.end = budget, period_start, period_end
        self.hysteresis, self.cooldown = hysteresis, cooldown_seconds
        self.level = "normal"
        self._changed_at = None

    def update(self, *, spent, now):
        raw = burn_assessment(budget=self.budget, spent=spent,
                              period_start=self.start,
                              period_end=self.end, now=now)
        target = raw["level"]
        if _LEVEL_ORDER.index(target) >= _LEVEL_ORDER.index(self.level):
            if target != self.level:
                self.level, self._changed_at = target, now
        else:
            cooled = (self._changed_at is None
                      or now - self._changed_at >= self.cooldown)
            entry = self._ENTRY.get(self.level, 0.0)
            calm = raw["burn_ratio"] < entry - self.hysteresis
            # Absolute-spend levels (halt/severe by fraction) only
            # release when the period resets, not on a calm ratio.
            if cooled and calm and raw["spent_fraction"] < 0.75:
                self.level, self._changed_at = target, now
        raw["level"] = self.level
        raw.update(THROTTLE_LEVELS[self.level])
        return raw


# --------------------------------------------------------------------------
# 10. Facade: one pre-flight decision per call
# --------------------------------------------------------------------------

class CostController:
    """Composes cache, tiering, budget, and throttle for one call.

    Order matters and is the whole point: cache first (free), then
    throttle gate (may defer or cap the tier), then budget hard cap
    (may deny). A denied or deferred call spends nothing.
    """

    def __init__(self, *, cache=None, budget_book=None, throttle=None,
                 prices=None):
        self.cache = cache
        self.budget_book = budget_book
        self.throttle = throttle
        self.prices = prices

    def plan_call(self, *, prompt, role="executor", layer="default",
                  complexity=None, stakes="normal", priority=1,
                  est_input_tokens=None, est_output_tokens=500,
                  spent_so_far=0.0, now=0.0, cache_parts=None,
                  **features):
        if self.cache is not None:
            hit = self.cache.get(cache_parts or (prompt,), now=now)
            if hit["hit"]:
                return {"action": "serve_from_cache", "value": hit["value"],
                        "estimated_cost": 0.0,
                        "tokens_saved": hit["tokens_saved"]}
        route = route_task(complexity=complexity, stakes=stakes, **features)
        tier = route["tier"]
        assessment = None
        if self.throttle is not None:
            assessment = self.throttle.update(spent=spent_so_far, now=now)
            gate = throttle_gate(assessment, priority=priority, tier=tier)
            if not gate["allowed"]:
                return {"action": "defer", "reason": gate["reason"],
                        "throttle_level": assessment["level"],
                        "route": route}
            tier = gate["tier"]
        est_in = (est_input_tokens if est_input_tokens is not None
                  else estimate_tokens(prompt))
        est_cost = estimate_cost(tier, est_in, est_output_tokens,
                                 prices=self.prices)
        reservation_id = None
        if self.budget_book is not None:
            auth = self.budget_book.authorize(
                role, layer, est_tokens=est_in + est_output_tokens,
                est_cost=est_cost, reserve=True)
            if not auth["allowed"]:
                return {"action": "deny", "reason": auth["reason"],
                        "scope": auth["scope"], "route": route,
                        "estimated_cost": est_cost}
            reservation_id = auth.get("reservation_id")
        return {
            "action": "call",
            "tier": tier,
            "route": route,
            "estimated_cost": est_cost,
            "estimated_tokens": est_in + est_output_tokens,
            "reservation_id": reservation_id,
            "batch_only": bool(assessment and assessment["batch_only"]),
            "throttle_level": assessment["level"] if assessment else None,
        }

    def complete_call(self, plan, *, role="executor", layer="default",
                      actual_tokens=0, actual_cost=0.0,
                      cache_parts=None, value=None, now=0.0,
                      cache_ttl=None):
        """Book actuals, release the reservation, populate the cache."""
        result = {"recorded": False, "cached": False}
        if self.budget_book is not None and plan.get("action") == "call":
            result.update(self.budget_book.record(
                role, layer, tokens=actual_tokens, cost=actual_cost,
                reservation_id=plan.get("reservation_id")))
            result["recorded"] = True
        if self.cache is not None and cache_parts is not None:
            self.cache.put(cache_parts, value, now=now, ttl=cache_ttl,
                           tokens_saved=actual_tokens)
            result["cached"] = True
        return result
