"""Credibility engine: one continuously computed score for every object.

Stdlib only, self-contained, deterministic (time is injected as ``now``,
seconds since any epoch). Principle (docs/26-credibility-principle.md):

    Every datum, object, memory, thought, label, prediction and vector
    carries ONE credibility in [0, 1], recomputed on every read from
    source trust, freshness decay, independent corroboration, outcome
    accuracy and correction history. Nothing stores a rival weight.
    Forgetting is decay of that score, never deletion: a decayed item
    becomes dormant, then archival, then a retained pointer, and
    revalidation or new corroboration revives it in place.

    from credibility import CredibilityEngine, Item, Source
    eng = CredibilityEngine()
    eng.add_source(Source("owner", kind="owner"))
    eng.add_source(Source("wire-a", kind="official"))
    eng.add_item(Item("fact-1", kind="data", source_id="wire-a",
                      asserted_confidence=0.8, created_at=0))
    eng.corroborate("fact-1", "owner", now=3600)
    eng.score("fact-1", now=86400)["score"]        # decays with age
    eng.retrieval_rank([("fact-1", 0.9)], now=86400)

Adapters derive the system's other quantities from this one score
instead of maintaining parallel weights: retrieval ranking, label
state, thought weight, prediction confidence, decision-gate threshold
and cost-tier selection (see UNIFICATION_MAP). Adapters are duck-typed
views over the existing structures (thought_ledger rows, long_horizon
MemoryItem, psych observations, decision_safety reversibility dicts,
cost tiers); this file imports none of them, so it stays copy-one-file.

Honest limits: credibility is bookkeeping over declared provenance and
recorded outcomes, not a measure of truth. Source priors and half-lives
are policy knobs, not fitted values; independence is only as good as
the independence_key the caller assigns (two outlets copying one wire
story are independent here unless the caller says otherwise); asserted
confidence is a weak term on purpose, because self-reported confidence
is the least reliable input. Calibrate priors against logged outcomes
before trusting any cutoff.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

__all__ = [
    "Source", "Item", "Corroboration", "Outcome", "Correction",
    "CredibilityEngine", "credibility", "freshness", "band",
    "forgetting_state", "derived_credibility",
    "retrieval_rank", "label_state", "label_state_from_rows",
    "thought_weight", "thought_from_row", "prediction_confidence",
    "decision_threshold", "decision_gate", "cost_tier_selection",
    "memory_view", "psych_view", "UNIFICATION_MAP", "HONEST_LIMITS",
]

HONEST_LIMITS = (
    "credibility is provenance/outcome bookkeeping, not truth",
    "source priors and half-lives are policy knobs, not fitted values",
    "independence is only as good as the caller's independence_key",
    "asserted confidence is deliberately a weak term",
    "decay never deletes; legal/privacy erasure is a separate act",
    "credibility can only tighten a decision gate, never expand authority",
)

# Source-kind priors as Beta(alpha, beta). Mean = starting trust;
# alpha+beta = how much recorded outcome evidence it takes to move it.
# Owner/human starts high but never at 1.0 and never immune: recorded
# overturns move an owner source too. This replaces thought_ledger's
# fixed trust map {human: 1.0, supervisor: 0.8, auto: 0.6} and its
# 10x human label weight.
SOURCE_PRIORS = {
    "owner": (9.0, 1.0), "human": (9.0, 1.0),
    "supervisor": (8.0, 2.0), "official": (8.0, 2.0),
    "primary": (8.0, 2.0), "tool": (7.0, 3.0), "labeler": (7.0, 3.0),
    "auto": (6.0, 4.0), "model": (6.0, 4.0),
    "web": (5.0, 5.0), "unknown": (2.0, 2.0), "synthetic": (1.0, 3.0),
}

# Freshness half-life in days by object kind: how fast "was true when
# recorded" stops implying "is true now". Timeless kinds use inf.
# This replaces long_horizon.HALF_LIFE_DAYS (kept values where they
# overlap) and psych's hard-coded 24h confidence decay.
KIND_HALF_LIFE_DAYS = {
    "signal": 1.0, "working": 2.0, "prediction": 30.0, "data": 30.0,
    "episodic": 90.0, "vector": 180.0, "document": 365.0,
    "thought": 365.0, "label": 365.0, "object": 365.0,
    "semantic": 1825.0, "institutional": math.inf, "archival": math.inf,
}
DEFAULT_HALF_LIFE_DAYS = 90.0
FLOOR = 0.02            # residual: decayed-to-pointer, never zero/deleted
SYNTHETIC_CAP = 0.49    # synthetic data can never cross a decision gate
SUPERSEDED_FACTOR = 0.2
_CORRECTION_HALF_LIFE_DAYS = 180.0
_ADDRESSED_FACTOR = 0.35  # correction followed by revalidation counts less


def _clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, float(v)))


def _logit(p):
    p = _clamp(p, 1e-6, 1 - 1e-6)
    return math.log(p / (1.0 - p))


def _sigmoid(x):
    return 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, x))))


@dataclass
class Source:
    """A provenance origin. Trust is a Beta posterior over its record.

    ``independence_key`` names the underlying origin: corroborations
    sharing a key (same wire story, same model family, same person via
    two accounts) count once, however many Source rows repeat them.
    """
    id: str
    kind: str = "unknown"
    independence_key: str = ""       # defaults to id
    alpha: float | None = None       # default: SOURCE_PRIORS[kind]
    beta: float | None = None

    def __post_init__(self):
        if not self.id:
            raise ValueError("source needs an id")
        a, b = SOURCE_PRIORS.get(self.kind, SOURCE_PRIORS["unknown"])
        self.alpha = a if self.alpha is None else float(self.alpha)
        self.beta = b if self.beta is None else float(self.beta)
        if self.alpha <= 0 or self.beta <= 0:
            raise ValueError("alpha/beta must be > 0")
        self._prior_strength = self.alpha + self.beta
        if not self.independence_key:
            self.independence_key = self.id

    @property
    def trust(self) -> float:
        return self.alpha / (self.alpha + self.beta)

    @property
    def evidence_n(self) -> float:
        """Recorded outcome weight beyond the prior."""
        return max(0.0, self.alpha + self.beta - self._prior_strength)

    def record_outcome(self, score, weight=1.0):
        """score in [0,1]: 1 correct, 0 wrong, partial in between."""
        s, w = _clamp(score), float(weight)
        if w <= 0:
            raise ValueError("weight must be > 0")
        self.alpha += w * s
        self.beta += w * (1.0 - s)
        return self.trust

    def record_correction(self, severity=0.5):
        self.beta += 2.0 * _clamp(severity)
        return self.trust


@dataclass(frozen=True)
class Corroboration:
    source_id: str
    stance: int = 1                  # +1 supports, -1 refutes
    strength: float = 1.0            # 0..1
    at: float = 0.0

    def __post_init__(self):
        if self.stance not in (1, -1):
            raise ValueError("stance must be +1 or -1")
        if not 0.0 <= self.strength <= 1.0:
            raise ValueError("strength must be in 0..1")


@dataclass(frozen=True)
class Outcome:
    score: float                     # 1 correct .. 0 wrong (partial ok)
    at: float = 0.0
    weight: float = 1.0

    def __post_init__(self):
        if not 0.0 <= self.score <= 1.0 or self.weight <= 0:
            raise ValueError("score in 0..1, weight > 0")


@dataclass(frozen=True)
class Correction:
    severity: float = 0.5            # 0..1
    at: float = 0.0
    note: str = ""

    def __post_init__(self):
        if not 0.0 <= self.severity <= 1.0:
            raise ValueError("severity must be in 0..1")


@dataclass
class Item:
    """Anything credibility-bearing: datum, object, vector, thought,
    label, prediction, memory. ``importance`` (value if true) is kept
    deliberately separate from credibility (likelihood still true);
    long_horizon.decay_score multiplied the two together."""
    id: str
    kind: str = "data"
    source_id: str = ""
    asserted_confidence: float = 0.7
    created_at: float = 0.0
    last_validated_at: float | None = None
    half_life_days: float | None = None   # default: by kind
    corroborations: list = field(default_factory=list)
    outcomes: list = field(default_factory=list)
    corrections: list = field(default_factory=list)
    derived_from: tuple = ()              # parent item ids (vectors etc.)
    derivation_trust: float = 0.95        # fidelity of the derivation
    synthetic: bool = False
    pinned: bool = False                  # owner charter: no freshness decay
    superseded_by: str = ""
    importance: float = 0.5

    def __post_init__(self):
        if not self.id:
            raise ValueError("item needs an id")
        if not 0.0 <= self.asserted_confidence <= 1.0:
            raise ValueError("asserted_confidence must be in 0..1")
        if not 0.0 <= self.importance <= 1.0:
            raise ValueError("importance must be in 0..1")
        if self.half_life_days is not None and self.half_life_days <= 0:
            raise ValueError("half_life_days must be > 0")
        self.derived_from = tuple(self.derived_from)

    @property
    def half_life(self) -> float:
        if self.half_life_days is not None:
            return float(self.half_life_days)
        return KIND_HALF_LIFE_DAYS.get(self.kind, DEFAULT_HALF_LIFE_DAYS)

    @property
    def anchor_at(self) -> float:
        """Freshness runs from last validation, else creation."""
        return self.created_at if self.last_validated_at is None \
            else self.last_validated_at


def freshness(item: Item, now: float) -> float:
    """0.5 ** (age / half-life); pinned and timeless kinds stay 1."""
    if item.pinned or math.isinf(item.half_life):
        return 1.0
    age_days = max(0.0, (float(now) - item.anchor_at) / 86400.0)
    return 0.5 ** (age_days / item.half_life)


def band(score: float) -> str:
    s = _clamp(score)
    for cut, name in ((0.85, "established"), (0.65, "credible"),
                      (0.45, "provisional"), (0.25, "weak"),
                      (0.10, "dormant")):
        if s >= cut:
            return name
    return "archival-pointer"


def forgetting_state(score: float) -> str:
    """Decay bands. Every state retains the item; there is no delete
    transition. 'pointer' keeps id + provenance + score so the item
    can be revived or audited, at near-zero retrieval weight."""
    s = _clamp(score)
    if s >= 0.45:
        return "active"
    if s >= 0.15:
        return "dormant"
    if s >= 0.05:
        return "archival"
    return "pointer"


def _resolve_source(sources, source_id):
    src = (sources or {}).get(source_id)
    if src is not None:
        return src
    # Unregistered source: weak unknown prior, keyed by its own id so
    # repeats of the same unregistered origin still count once.
    return Source(source_id or "unknown", kind="unknown")


def credibility(item: Item, sources=None, now=0.0, parent_scores=None):
    """Continuously computed credibility with a full component audit.

    Log-odds belief from source trust + asserted confidence (weak) +
    independent corroboration (same independence_key counts once,
    strongest voice wins, further independent voices discounted) +
    outcome accuracy (Beta posterior, weight grows with evidence) -
    correction history (decays; addressed corrections count less).
    Freshness then decays belief toward FLOOR: forgetting. Superseded
    and synthetic caps apply last. Pure function of (item, sources,
    now): recompute on read, never store the score as truth.
    """
    now = float(now)
    origin = _resolve_source(sources, item.source_id)
    terms = {}
    terms["source_trust"] = 0.75 * _logit(origin.trust)
    terms["asserted"] = 0.35 * _logit(item.asserted_confidence)

    # Corroboration independence: one vote per independence_key.
    # The origin cannot corroborate itself: its independence group is
    # already counted as the source term.
    best_by_key, duplicates = {}, 0
    for c in item.corroborations:
        src = _resolve_source(sources, c.source_id)
        if src.independence_key == origin.independence_key:
            duplicates += 1
            continue
        contrib = c.stance * c.strength * 1.6 * (src.trust - 0.25)
        key = src.independence_key
        if key in best_by_key:
            duplicates += 1
            if abs(contrib) <= abs(best_by_key[key]):
                continue
        best_by_key[key] = contrib
    supports = sorted((v for v in best_by_key.values() if v > 0),
                      reverse=True)
    refutes = sorted((v for v in best_by_key.values() if v < 0))
    terms["corroboration"] = (
        sum(v * 0.75 ** i for i, v in enumerate(supports))
        + sum(v * 0.75 ** i for i, v in enumerate(refutes)))

    n_out = sum(o.weight for o in item.outcomes)
    if n_out > 0:
        acc = (1.0 + sum(o.weight * o.score for o in item.outcomes)) \
            / (2.0 + n_out)
        terms["outcome_accuracy"] = 2.2 * (acc - 0.5) * n_out / (n_out + 3.0)
    else:
        acc = None
        terms["outcome_accuracy"] = 0.0

    penalty = 0.0
    for corr in item.corrections:
        age_days = max(0.0, (now - corr.at) / 86400.0)
        p = 1.2 * corr.severity * 0.5 ** (age_days
                                           / _CORRECTION_HALF_LIFE_DAYS)
        if item.last_validated_at is not None \
                and corr.at <= item.last_validated_at:
            p *= _ADDRESSED_FACTOR   # corrected, then revalidated
        penalty += p
    terms["correction_history"] = -min(3.0, penalty)

    belief = _sigmoid(sum(terms.values()))
    fresh = freshness(item, now)
    score = belief * fresh + FLOOR * (1.0 - fresh)
    caps = []
    if parent_scores:
        cap = derived_credibility(parent_scores, item.derivation_trust)
        if score > cap:
            score, caps = cap, caps + ["derived_from_parents"]
    if item.superseded_by:
        score *= SUPERSEDED_FACTOR
        caps.append("superseded")
    if item.synthetic and score > SYNTHETIC_CAP:
        score = SYNTHETIC_CAP
        caps.append("synthetic")
    score = _clamp(score)
    return {
        "id": item.id, "kind": item.kind, "score": round(score, 6),
        "belief": round(belief, 6), "freshness": round(fresh, 6),
        "age_days": round(max(0.0, (now - item.anchor_at) / 86400.0), 4),
        "band": band(score), "forgetting": forgetting_state(score),
        "components": {k: round(v, 6) for k, v in terms.items()},
        "source_trust": round(origin.trust, 6),
        "independent_groups": len(best_by_key),
        "duplicate_corroborations_ignored": duplicates,
        "outcome_accuracy": None if acc is None else round(acc, 6),
        "outcome_n": n_out, "corrections": len(item.corrections),
        "caps_applied": caps, "retained": True,
    }


def derived_credibility(parent_scores, derivation_trust=0.95):
    """A derived object (embedding/vector, summary, consolidation) can
    be no more credible than its parents: geometric mean (weakest
    parents drag hardest) times derivation fidelity. No parents -> 0:
    provenance-free derivation earns nothing."""
    scores = [_clamp(s) for s in parent_scores]
    if not scores:
        return 0.0
    geo = math.exp(sum(math.log(max(s, 1e-9)) for s in scores)
                   / len(scores))
    return _clamp(geo * _clamp(derivation_trust))


# ------------------------------------------------------------------ engine

class CredibilityEngine:
    """Registry of sources and items. Append-only evidence: outcomes,
    corrections, corroborations and revalidations are recorded, items
    are superseded, nothing is deleted. Scores are computed on read,
    so an item's credibility moves continuously with time and evidence
    without any background job rewriting stored weights."""

    def __init__(self):
        self.sources: dict[str, Source] = {}
        self.items: dict[str, Item] = {}

    def add_source(self, source: Source) -> Source:
        if source.id in self.sources:
            raise ValueError(f"duplicate source id: {source.id}")
        self.sources[source.id] = source
        return source

    def add_item(self, item: Item) -> Item:
        if item.id in self.items:
            raise ValueError(f"duplicate item id: {item.id}")
        self.items[item.id] = item
        return item

    def _item(self, item_id) -> Item:
        return self.items[item_id]          # KeyError is honest

    def corroborate(self, item_id, source_id, stance=1, strength=1.0,
                    now=0.0):
        self._item(item_id).corroborations.append(
            Corroboration(source_id, stance, strength, float(now)))
        return self.score(item_id, now=now)

    def record_outcome(self, item_id, score, now=0.0, weight=1.0,
                       update_source=True):
        """Outcome moves the item and (by default) its origin source's
        trust, so a source that keeps being wrong decays everywhere.
        Synthetic items record the outcome but move nothing operational,
        mirroring thought_ledger's synthetic isolation."""
        item = self._item(item_id)
        item.outcomes.append(Outcome(score, float(now), weight))
        if update_source and not item.synthetic \
                and item.source_id in self.sources:
            self.sources[item.source_id].record_outcome(score, weight)
        return self.score(item_id, now=now)

    def record_correction(self, item_id, severity=0.5, now=0.0, note="",
                          update_source=True):
        item = self._item(item_id)
        item.corrections.append(Correction(severity, float(now), note))
        if update_source and not item.synthetic \
                and item.source_id in self.sources:
            self.sources[item.source_id].record_correction(severity)
        return self.score(item_id, now=now)

    def revalidate(self, item_id, now, source_id=None):
        """Freshness anchor moves to now (revival from any decay band);
        optionally the revalidator also corroborates."""
        item = self._item(item_id)
        item.last_validated_at = float(now)
        if source_id:
            item.corroborations.append(
                Corroboration(source_id, 1, 1.0, float(now)))
        return self.score(item_id, now=now)

    def supersede(self, old_id, new_item: Item):
        """Old item retained at SUPERSEDED_FACTOR, never deleted."""
        old = self._item(old_id)
        self.add_item(new_item)
        old.superseded_by = new_item.id
        return new_item

    def score(self, item_id, now=0.0, _seen=()):
        item = self._item(item_id)
        parents = None
        if item.derived_from:
            if item_id in _seen:
                raise ValueError(f"derivation cycle at {item_id}")
            parents = [self.score(pid, now=now,
                                  _seen=_seen + (item_id,))["score"]
                       for pid in item.derived_from]
        return credibility(item, self.sources, now=now,
                           parent_scores=parents)

    def sweep(self, now=0.0):
        """Forgetting sweep: classify every item by decay band.
        Returns ids per band; deletes nothing, archives in place."""
        out = {"active": [], "dormant": [], "archival": [], "pointer": []}
        for item_id in self.items:
            out[self.score(item_id, now=now)["forgetting"]].append(item_id)
        return {k: sorted(v) for k, v in out.items()}

    def pointer(self, item_id, now=0.0):
        """The retained stub of a fully decayed item: enough to audit
        or revive it, at near-zero retrieval weight."""
        item, rep = self._item(item_id), self.score(item_id, now=now)
        return {"id": item.id, "kind": item.kind,
                "source_id": item.source_id, "score": rep["score"],
                "forgetting": rep["forgetting"], "retained": True,
                "superseded_by": item.superseded_by,
                "derived_from": list(item.derived_from)}

    def retrieval_rank(self, candidates, now=0.0, **kw):
        return retrieval_rank(candidates, sources=self.sources,
                              items=self.items, now=now, **kw)


# ---------------------------------------------------------------- adapters
# Each adapter is a view: the quantity is derived from credibility at
# call time. None of them stores a weight of its own.

def _as_score(value, sources, items, now):
    """Accept a raw score, an Item, or an item id (with items=)."""
    if isinstance(value, (int, float)):
        return _clamp(value)
    if isinstance(value, Item):
        return credibility(value, sources, now=now)["score"]
    if items is not None and value in items:
        return credibility(items[value], sources, now=now)["score"]
    raise ValueError(f"cannot resolve credibility of {value!r}")


def retrieval_rank(candidates, sources=None, items=None, now=0.0,
                   relevance_weight=1.0, credibility_weight=1.0,
                   relevance_is_cosine=False, min_credibility=0.0):
    """Rank (id_or_item, relevance) by relevance^a * credibility^b.

    Replaces relevance-only vector ranking and long_horizon's
    importance*confidence*access decay_score as the retrieval key:
    a stale or refuted near-duplicate sinks below a fresh credible
    one. Decayed items stay rankable (forgetting != deletion) unless
    the caller sets min_credibility. Deterministic tie-break by id.
    """
    rows = []
    for cand, relevance in candidates:
        cred = _as_score(cand, sources, items, now)
        rel = _clamp((float(relevance) + 1.0) / 2.0) \
            if relevance_is_cosine else _clamp(relevance)
        combined = (rel ** relevance_weight) \
            * (cred ** credibility_weight)
        rows.append({"id": cand.id if isinstance(cand, Item) else cand,
                     "relevance": round(rel, 6),
                     "credibility": round(cred, 6),
                     "combined": round(combined, 6),
                     "forgetting": forgetting_state(cred)})
    rows = [r for r in rows if r["credibility"] >= min_credibility]
    rows.sort(key=lambda r: (-r["combined"], str(r["id"])))
    return rows


def label_state(votes, sources=None, now=0.0):
    """Winning label from votes [{label, source_id, asserted_confidence}].

    One independence group, one vote total (its strongest): the same
    source repeating itself, or two accounts of one origin, cannot
    outvote an independent source. Per-label support is a discounted
    noisy-or over vote credibilities. Replaces thought_ledger's
    RANK-then-weight label_state and its 10x human multiplier: a human
    vote wins by high prior trust, and can be outvoted by enough
    independent corroboration or undone by its own outcome record.
    """
    best_by_group = {}
    for v in votes:
        src = _resolve_source(sources, v.get("source_id", ""))
        item = Item(id=f"vote:{src.id}:{v['label']}", kind="label",
                    source_id=src.id,
                    asserted_confidence=_clamp(
                        v.get("asserted_confidence",
                              v.get("confidence", 0.7))),
                    created_at=float(v.get("at", now)))
        cred = credibility(item, sources, now=now)["score"]
        key = src.independence_key
        if key not in best_by_group or cred > best_by_group[key][1]:
            best_by_group[key] = (v["label"], cred)
    by_label = {}
    for label, cred in best_by_group.values():
        by_label.setdefault(label, []).append(cred)
    support = {}
    for label, creds in by_label.items():
        creds.sort(reverse=True)
        miss = 1.0
        for i, c in enumerate(creds):
            miss *= 1.0 - c * 0.8 ** i
        support[label] = round(1.0 - miss, 6)
    ranked = sorted(support.items(), key=lambda kv: (-kv[1], kv[0]))
    if not ranked:
        return {"label": None, "state": "unresolved", "support": {},
                "margin": 0.0, "independent_votes": 0}
    top_label, top = ranked[0]
    second = ranked[1][1] if len(ranked) > 1 else 0.0
    margin = round(top - second, 6)
    if top >= 0.75 and margin >= 0.2:
        state = "settled"
    elif second >= 0.4 and margin < 0.1:
        state = "contested"
    elif top < 0.45:
        state = "unresolved"
    else:
        state = "provisional"
    return {"label": top_label, "state": state, "support": support,
            "margin": margin, "independent_votes": len(best_by_group)}


def label_state_from_rows(rows, sources=None, now=0.0):
    """View over thought_ledger label rows {label, source, weight}.
    Stored weight is demoted to asserted confidence (capped at 1: the
    old 10x human weight cannot re-enter through the back door)."""
    votes = [{"label": r["label"], "source_id": r["source"],
              "asserted_confidence": _clamp(r.get("weight", 0.7))}
             for r in rows]
    return label_state(votes, sources=sources, now=now)


def thought_from_row(row, created_at=0.0):
    """thought_ledger thought row -> Item. Stored weight is ignored:
    weight is derived, never read back as truth."""
    return Item(id=str(row.get("id", "thought")), kind="thought",
                source_id=row.get("source", "auto"),
                asserted_confidence=_clamp(row.get("confidence", 0.7)),
                created_at=float(row.get("created_at", created_at)),
                synthetic=bool(row.get("synthetic", 0)))


def thought_weight(item_or_row, sources=None, now=0.0, items=None):
    """Thought weight IS its credibility. Replaces confidence*trust
    plus fixed OUTCOME_DELTA steps (+0.10/-0.15/-0.25)."""
    if isinstance(item_or_row, dict):
        item_or_row = thought_from_row(item_or_row)
    return _as_score(item_or_row, sources, items, now)


def prediction_confidence(stated_p, item_or_score, sources=None,
                          items=None, now=0.0, base_rate=0.5):
    """Shrink a stated probability toward the base rate by the
    prediction's credibility; interval widens as credibility falls.
    A confident prediction from a decayed/refuted basis reports near
    the base rate instead of laundering its stated number."""
    if not 0.0 <= stated_p <= 1.0 or not 0.0 <= base_rate <= 1.0:
        raise ValueError("stated_p and base_rate must be in 0..1")
    cred = _as_score(item_or_score, sources, items, now)
    adjusted = base_rate + cred * (stated_p - base_rate)
    half = 0.5 * (1.0 - cred)
    return {"stated": stated_p, "adjusted": round(adjusted, 6),
            "credibility": round(cred, 6), "base_rate": base_rate,
            "interval": [round(_clamp(adjusted - half), 6),
                         round(_clamp(adjusted + half), 6)]}


_STAKES_BASE = {"low": 0.45, "normal": 0.60, "high": 0.75,
                "irreversible": 0.90}


def decision_threshold(stakes="normal", reversibility=None):
    """Credibility required to act without the owner. Rises with
    stakes and with decision_safety's reversibility score (0..1, or
    its dict). Threshold policy lives here once, not per gate."""
    if stakes not in _STAKES_BASE:
        raise ValueError(f"stakes must be one of {sorted(_STAKES_BASE)}")
    rev = reversibility.get("score", 0.0) \
        if isinstance(reversibility, dict) else (reversibility or 0.0)
    return round(min(0.97, _STAKES_BASE[stakes] + 0.15 * _clamp(rev)), 6)


def decision_gate(item_or_score, stakes="normal", reversibility=None,
                  dangerous=False, sources=None, items=None, now=0.0):
    """Tighten-only gate over decision_safety: credibility below the
    threshold delays or escalates to the owner; credibility at 1.0
    never overrides a dangerous-category hard stop or expands the
    authority envelope (confidence is not authority)."""
    cred = _as_score(item_or_score, sources, items, now)
    threshold = decision_threshold(stakes, reversibility)
    if dangerous:
        route, reason = "owner", "dangerous category: credibility cannot override"
    elif cred >= threshold:
        route, reason = "proxy", "credibility meets threshold"
    elif cred >= threshold - 0.2:
        route, reason = "delay", "near threshold: corroborate or revalidate"
    else:
        route, reason = "owner", "credibility below threshold"
    return {"route": route, "reason": reason,
            "credibility": round(cred, 6), "threshold": threshold,
            "stakes": stakes, "tighten_only": True}


# Mirrors cost.TIERS / STAKES_FLOOR / initial_tier cutoffs so this file
# stays standalone; if cost.py changes its ladder, change both (the
# unification doc names this as the one deliberate duplication).
COST_TIERS = ("local", "small", "medium", "large", "frontier")
_COST_STAKES_FLOOR = {"low": "local", "normal": "small",
                      "high": "medium", "irreversible": "large"}


def _tier_at_least(tier, floor):
    return tier if COST_TIERS.index(tier) >= COST_TIERS.index(floor) \
        else floor


def cost_tier_selection(input_credibility, stakes="normal",
                        complexity=0.2, sources=None, items=None, now=0.0):
    """Model tier derived from input credibility + stakes + complexity.

    ``input_credibility`` is a score, an Item/id, or a list of them
    (combined by geometric mean: one rotten input drags the task).
    Credible inputs on low stakes may run cheap; decayed or contested
    inputs force a verification-grade tier and a higher confidence
    floor for cost.escalation, replacing its fixed 0.75. The stakes
    floor still binds: credibility never under-powers irreversibility.
    """
    if stakes not in _COST_STAKES_FLOOR:
        raise ValueError(f"stakes must be one of {sorted(_COST_STAKES_FLOOR)}")
    if not 0.0 <= complexity <= 1.0:
        raise ValueError("complexity must be in 0..1")
    if isinstance(input_credibility, (list, tuple)):
        cred = derived_credibility(
            [_as_score(v, sources, items, now)
             for v in input_credibility], derivation_trust=1.0)
    else:
        cred = _as_score(input_credibility, sources, items, now)
    by_complexity = ("local" if complexity < 0.15 else
                     "small" if complexity < 0.40 else
                     "medium" if complexity < 0.65 else
                     "large" if complexity < 0.85 else "frontier")
    by_credibility = ("local" if cred >= 0.85 else
                      "small" if cred >= 0.65 else
                      "medium" if cred >= 0.45 else
                      "large" if cred >= 0.25 else "frontier")
    tier = _tier_at_least(_tier_at_least(by_complexity, by_credibility),
                          _COST_STAKES_FLOOR[stakes])
    return {"tier": tier, "input_credibility": round(cred, 6),
            "by_complexity": by_complexity,
            "by_credibility": by_credibility,
            "stakes_floor": _COST_STAKES_FLOOR[stakes],
            "confidence_floor": round(_clamp(0.95 - 0.5 * cred,
                                             0.55, 0.95), 6)}


def memory_view(memory_item, sources=None, now=0.0):
    """View over a long_horizon.MemoryItem (duck-typed). Credibility
    replaces confidence inside decay_score; importance and access stay
    in retention only, because value and popularity are not truth."""
    tier = getattr(memory_item.tier, "value", memory_item.tier)
    item = Item(id=memory_item.id, kind=str(tier),
                source_id=memory_item.source or "unknown",
                asserted_confidence=_clamp(memory_item.confidence),
                created_at=float(memory_item.created_at),
                last_validated_at=float(memory_item.last_accessed),
                pinned=bool(memory_item.pinned),
                superseded_by=memory_item.superseded_by or "",
                importance=_clamp(memory_item.importance))
    rep = credibility(item, sources, now=now)
    access_boost = 1.0 + 0.05 * math.log1p(
        max(0, memory_item.access_count))
    retention = _clamp(item.importance * (0.3 + 0.7 * rep["score"])
                       * access_boost)
    return {"id": item.id, "credibility": rep["score"],
            "band": rep["band"], "forgetting": rep["forgetting"],
            "importance": item.importance,
            "retention": round(retention, 6), "retained": True}


def psych_view(observation, sources=None, now=0.0):
    """View over a psych observation {source, confidence, ts}.
    Replaces conf * 0.5**(age/24h) and the 0.2 stale cutoff with the
    signal kind's half-life and the shared bands; an expired signal is
    retained as history, reported 'stale', never silently deleted."""
    item = Item(id="signal", kind="signal",
                source_id=observation.get("source", "observed"),
                asserted_confidence=_clamp(
                    observation.get("confidence", 0.5)),
                created_at=float(observation.get("ts", now)))
    rep = credibility(item, sources, now=now)
    status = "measured" if rep["score"] >= 0.4 else "stale"
    return {"status": status, "credibility": rep["score"],
            "band": rep["band"], "forgetting": rep["forgetting"],
            "uncertainty": round(1.0 - rep["score"], 6)}


# ------------------------------------------------------------- unification

UNIFICATION_MAP = (
    {"mechanism": "thought_ledger trust map {human 1.0, supervisor 0.8,"
                  " auto 0.6}; weight = confidence * trust",
     "replaced_by": "Source Beta priors (owner 0.9, supervisor 0.8,"
                    " auto 0.6) moved by recorded outcomes;"
                    " thought_weight() = credibility",
     "kept": "human priority as a prior; synthetic isolation (cap 0.49)"},
    {"mechanism": "thought_ledger OUTCOME_DELTA +0.10/-0.15/-0.25 steps",
     "replaced_by": "outcome-accuracy Beta term on the item plus"
                    " source-trust update; partial scores allowed",
     "kept": "weights move only on recorded outcomes"},
    {"mechanism": "thought_ledger label RANK + 10x human label weight,"
                  " one-source-one-vote UNIQUE constraint",
     "replaced_by": "label_state(): one independence group one vote,"
                    " discounted noisy-or over vote credibilities",
     "kept": "same source counts once, now across accounts/origins too"},
    {"mechanism": "long_horizon decay_score = importance * confidence"
                  " * half-life * access boost; sweep archive/forget",
     "replaced_by": "freshness term inside credibility; forgetting"
                    " bands active/dormant/archival/pointer, no delete;"
                    " memory_view() keeps importance/access in retention",
     "kept": "per-tier half-lives; pinned/institutional exemption;"
             " classify-never-silently-delete"},
    {"mechanism": "psych confidence * 0.5**(age/24h), stale below 0.2",
     "replaced_by": "psych_view(): signal half-life + shared bands",
     "kept": "owner correction as high-trust source; unmeasured honesty"},
    {"mechanism": "cost fixed confidence_floor 0.75; tier from"
                  " complexity + stakes only",
     "replaced_by": "cost_tier_selection(): tier and confidence floor"
                    " derived from input credibility",
     "kept": "stakes floor; small-first ladder; escalation contract"},
    {"mechanism": "decision_safety confidence recorded, never authority;"
                  " reversibility tiers",
     "replaced_by": "decision_gate(): credibility threshold by stakes"
                    " + reversibility, tighten-only",
     "kept": "dangerous hard stops and authority envelope untouched"},
    {"mechanism": "human_gold kappa / precision-recall per labeler",
     "replaced_by": "feeds Source.record_outcome for labeler/predictor"
                    " sources; label credibility follows the record",
     "kept": "blind labeling; gold stays the measurement"},
    {"mechanism": "relevance-only vector retrieval; consolidation"
                  " confidence = min(parents)",
     "replaced_by": "retrieval_rank() relevance x credibility;"
                    " derived_credibility() geometric-mean parent cap",
     "kept": "provenance lists; supersede-not-delete consolidation"},
    {"mechanism": "cost cache TTL as the only freshness notion",
     "replaced_by": "item freshness: a cached answer is an Item whose"
                    " credibility decays; reuse gated on score",
     "kept": "exact-match cache mechanics in cost.py"},
)


if __name__ == "__main__":
    eng = CredibilityEngine()
    eng.add_source(Source("owner", kind="owner"))
    eng.add_source(Source("wire-a", kind="official",
                          independence_key="wire"))
    eng.add_source(Source("wire-b", kind="web", independence_key="wire"))
    eng.add_source(Source("blog", kind="web"))
    eng.add_item(Item("fact-1", kind="data", source_id="wire-a",
                      asserted_confidence=0.8, created_at=0))
    print("fresh      ", eng.score("fact-1", now=0)["score"])
    eng.corroborate("fact-1", "wire-b", now=3600)   # same wire: ignored
    eng.corroborate("fact-1", "blog", now=3600)     # independent: counts
    print("corroborated", eng.score("fact-1", now=3600))
    print("90d later  ", eng.score("fact-1", now=90 * 86400)["score"],
          eng.sweep(now=90 * 86400))
    eng.revalidate("fact-1", now=90 * 86400, source_id="owner")
    print("revalidated", eng.score("fact-1", now=90 * 86400)["score"])
    print("rank       ", eng.retrieval_rank([("fact-1", 0.9)], now=90 * 86400))
    print("gate       ", decision_gate(eng.score("fact-1", now=90 * 86400)["score"],
                                       stakes="high"))
    print("tier       ", cost_tier_selection(0.3, stakes="normal"))
