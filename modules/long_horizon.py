"""Long-horizon institutions: memory tiers, simulation twin, institution
design, succession, and a planetary-scale sensing registry.

Stdlib only, self-contained. This is bookkeeping and deterministic
arithmetic, not understanding, prediction, or custody:

- Memory decay/consolidation is a scoring policy over stored items.
  Consolidation is extractive (dedupe + supersede + provenance list);
  no LLM summarisation happens here.
- The digital twin is a hashed snapshot of *declared* state plus
  explicit numeric assumptions. Scenario projection is linear delta
  arithmetic with widening uncertainty bands; it has no validated
  predictive power over a company or a person. Owner fields must be
  self-declared or owner-confirmed; nothing here infers them.
- Institution rules are data plus vote counting. Enactment here does
  not make a rule legally or socially binding anywhere.
- Key escrow is DESIGN ONLY: custodian/share metadata and procedure
  checks. Secret material is refused, never stored, split, or
  reconstructed by this module. Use a real audited custody system.
- The sensing registry records sources and coverage gaps. It fetches
  nothing and claims no actual planetary coverage.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import re
import time
from dataclasses import asdict, dataclass, field
from enum import Enum

__all__ = [
    "Tier", "MemoryItem", "LongHorizonMemory", "decay_score",
    "TwinSnapshot", "Scenario", "project_scenario", "rank_scenarios",
    "CounterfactualLog",
    "Role", "Rule", "Institution",
    "HandoverPackage", "KeyEscrowDesign", "SuccessionPlan",
    "SensingSource", "SensingRegistry", "CoverageMap",
    "canonical_hash", "HONEST_LIMITS",
]

HONEST_LIMITS = (
    "decay scores are a retention policy, not a measure of truth or value",
    "consolidation is extractive dedupe/supersede, not summarisation",
    "twin projection is linear assumption arithmetic, not a forecast",
    "counterfactual deltas are recorded estimates, never observed facts",
    "institution votes are bookkeeping, not legal/social validity",
    "escrow is design metadata only; no secret is stored or split here",
    "sensing registry fetches nothing; coverage means registered, not read",
    "owner twin fields must be self-declared; inference is out of scope",
)


def canonical_hash(obj) -> str:
    """sha256 of canonical JSON (sorted keys). Non-JSON values raise."""
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, ensure_ascii=False,
                   separators=(",", ":")).encode("utf-8")).hexdigest()


def _now(now):
    return time.time() if now is None else float(now)


# ---------------------------------------------------------------- memory

class Tier(Enum):
    WORKING = "working"            # hours-days: current task context
    EPISODIC = "episodic"          # weeks-months: events, conversations
    SEMANTIC = "semantic"          # years: distilled facts/preferences
    INSTITUTIONAL = "institutional"  # decades: charter, precedents
    ARCHIVAL = "archival"          # cold storage; retained, rarely read


# Half-life in days per tier: a policy knob, not a cognitive claim.
HALF_LIFE_DAYS = {
    Tier.WORKING: 2.0, Tier.EPISODIC: 90.0, Tier.SEMANTIC: 1825.0,
    Tier.INSTITUTIONAL: 36500.0, Tier.ARCHIVAL: 36500.0,
}
_PROMOTE_ORDER = [Tier.WORKING, Tier.EPISODIC, Tier.SEMANTIC,
                  Tier.INSTITUTIONAL]


@dataclass
class MemoryItem:
    id: str
    text: str
    tier: Tier = Tier.EPISODIC
    importance: float = 0.5        # 0..1, assigned by owner/policy
    confidence: float = 1.0        # 0..1, provenance quality
    source: str = ""               # where it came from, verbatim label
    tags: tuple = ()
    created_at: float = field(default_factory=time.time)
    last_accessed: float = field(default_factory=time.time)
    access_count: int = 0
    pinned: bool = False           # pinned items never decay or purge
    superseded_by: str = ""        # id of the item that replaced this
    derived_from: tuple = ()       # provenance for consolidated items

    def __post_init__(self):
        if not self.id or not self.text.strip():
            raise ValueError("memory item needs id and non-empty text")
        for name in ("importance", "confidence"):
            if not 0.0 <= getattr(self, name) <= 1.0:
                raise ValueError(f"{name} must be in [0,1]")
        self.tags = tuple(self.tags)
        self.derived_from = tuple(self.derived_from)
        if isinstance(self.tier, str):
            self.tier = Tier(self.tier)


def decay_score(item: MemoryItem, now=None) -> float:
    """Retention score in roughly [0, ~2]. Pinned/institutional floor.

    score = importance * confidence * 0.5**(age_days/half_life)
            * (1 + 0.1*log1p(access_count))
    Age is measured from last access, so use refreshes retention.
    """
    if item.pinned:
        return max(item.importance, 1.0)
    age_days = max(0.0, (_now(now) - item.last_accessed) / 86400.0)
    base = item.importance * item.confidence
    decayed = base * 0.5 ** (age_days / HALF_LIFE_DAYS[item.tier])
    boosted = decayed * (1.0 + 0.1 * math.log1p(item.access_count))
    if item.tier is Tier.INSTITUTIONAL:
        return max(boosted, 0.5 * base)  # charter does not fade away
    return boosted


def _normalise(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w ]", "", text.lower())).strip()


class LongHorizonMemory:
    """Tiered store with decay sweep, promotion, and consolidation."""

    def __init__(self):
        self._items: dict[str, MemoryItem] = {}

    def add(self, item: MemoryItem) -> MemoryItem:
        if item.id in self._items:
            raise ValueError(f"duplicate memory id: {item.id}")
        self._items[item.id] = item
        return item

    def get(self, item_id: str, now=None):
        item = self._items.get(item_id)
        if item is not None:
            item.access_count += 1
            item.last_accessed = _now(now)
        return item

    def __len__(self):
        return len(self._items)

    def by_tier(self, tier: Tier, include_superseded=False):
        return [i for i in self._items.values() if i.tier is tier
                and (include_superseded or not i.superseded_by)]

    def supersede(self, old_id: str, new_item: MemoryItem) -> MemoryItem:
        old = self._items[old_id]  # KeyError is the honest failure
        self.add(new_item)
        old.superseded_by = new_item.id
        return new_item

    def promote_candidates(self, now=None, threshold=0.8, min_access=5):
        """Items earning a tier up: high score AND repeatedly used."""
        out = []
        for i in self._items.values():
            if i.superseded_by or i.tier not in _PROMOTE_ORDER[:-1]:
                continue
            if (decay_score(i, now) >= threshold
                    and i.access_count >= min_access):
                out.append(i.id)
        return sorted(out)

    def promote(self, item_id: str) -> Tier:
        item = self._items[item_id]
        if item.tier not in _PROMOTE_ORDER[:-1]:
            raise ValueError(f"cannot promote from {item.tier.value}")
        item.tier = _PROMOTE_ORDER[_PROMOTE_ORDER.index(item.tier) + 1]
        return item.tier

    def sweep(self, now=None, archive_below=0.05, forget_below=0.01):
        """Classify, never silently delete.

        Returns {"archive": ids, "forget_candidates": ids}. Pinned and
        institutional items are exempt. Archiving is applied (tier ->
        ARCHIVAL); forgetting is only *proposed* and needs purge().
        """
        archive, forget = [], []
        for i in self._items.values():
            if i.pinned or i.tier in (Tier.INSTITUTIONAL, Tier.ARCHIVAL):
                continue
            s = decay_score(i, now)
            if s < forget_below:
                forget.append(i.id)
            elif s < archive_below:
                archive.append(i.id)
        for item_id in archive:
            self._items[item_id].tier = Tier.ARCHIVAL
        return {"archive": sorted(archive),
                "forget_candidates": sorted(forget)}

    def purge(self, item_ids) -> list:
        """Explicit deletion. Refuses pinned/institutional items."""
        removed = []
        for item_id in item_ids:
            item = self._items.get(item_id)
            if item is None:
                continue
            if item.pinned or item.tier is Tier.INSTITUTIONAL:
                raise ValueError(f"refusing to purge protected {item_id}")
            del self._items[item_id]
            removed.append(item_id)
        return removed

    def consolidate(self, tag: str, new_id: str, now=None):
        """Extractive consolidation of live items sharing a tag.

        Exact-normalised duplicates collapse to the highest-confidence
        copy. The consolidated item's text is the surviving items'
        texts joined (no paraphrase is invented), tier SEMANTIC,
        derived_from lists every source id; sources are superseded,
        not deleted, so provenance stays auditable. Returns the new
        item, or None when fewer than 2 live items carry the tag.
        """
        group = [i for i in self._items.values()
                 if tag in i.tags and not i.superseded_by]
        if len(group) < 2:
            return None
        best_by_text: dict[str, MemoryItem] = {}
        for i in group:
            key = _normalise(i.text)
            if key not in best_by_text or \
                    i.confidence > best_by_text[key].confidence:
                best_by_text[key] = i
        survivors = sorted(best_by_text.values(),
                           key=lambda i: -i.confidence)
        merged = MemoryItem(
            id=new_id,
            text=" | ".join(i.text for i in survivors),
            tier=Tier.SEMANTIC,
            importance=max(i.importance for i in group),
            confidence=min(i.confidence for i in survivors),
            source=f"consolidation:{tag}",
            tags=(tag,), created_at=_now(now), last_accessed=_now(now),
            derived_from=tuple(sorted(i.id for i in group)))
        self.add(merged)
        for i in group:
            i.superseded_by = new_id
        return merged

    def to_json(self) -> str:
        rows = []
        for i in self._items.values():
            row = asdict(i)
            row["tier"] = i.tier.value
            rows.append(row)
        return json.dumps({"version": 1, "items": rows},
                          ensure_ascii=False, sort_keys=True)

    @classmethod
    def from_json(cls, payload: str) -> "LongHorizonMemory":
        data = json.loads(payload)
        if data.get("version") != 1:
            raise ValueError(f"unsupported memory version {data.get('version')}")
        store = cls()
        for row in data["items"]:
            store.add(MemoryItem(**row))
        return store


# ------------------------------------------------------- twin / scenarios

@dataclass(frozen=True)
class TwinSnapshot:
    """Immutable, hashed snapshot of declared company + owner state.

    `owner` must contain only self-declared / owner-confirmed fields;
    `provenance` labels where each side came from. The hash makes
    later edits detectable; it does not make the contents true.
    """
    snapshot_id: str
    taken_at: float
    company: dict
    owner: dict
    provenance: dict = field(default_factory=dict)

    def __post_init__(self):
        # Deep-copy through JSON: proves serialisability, breaks aliasing.
        for name in ("company", "owner", "provenance"):
            object.__setattr__(
                self, name,
                json.loads(json.dumps(getattr(self, name),
                                      ensure_ascii=False)))

    @property
    def hash(self) -> str:
        return canonical_hash({"id": self.snapshot_id,
                               "taken_at": self.taken_at,
                               "company": self.company,
                               "owner": self.owner,
                               "provenance": self.provenance})

    def numeric_variables(self) -> dict:
        """Flatten numeric leaves as 'company.cash', 'owner.hours', ..."""
        out = {}

        def walk(prefix, node):
            if isinstance(node, dict):
                for k in sorted(node):
                    walk(f"{prefix}.{k}", node[k])
            elif isinstance(node, (int, float)) \
                    and not isinstance(node, bool):
                out[prefix] = float(node)

        walk("company", self.company)
        walk("owner", self.owner)
        return out


@dataclass
class Scenario:
    """A branch off a snapshot: named assumptions + interventions.

    interventions: [{"variable": "company.cash", "delta_per_period": -10,
                     "probability": 0.8}]  (probability optional, 0..1)
    """
    name: str
    parent_snapshot_id: str
    parent_hash: str
    assumptions: dict = field(default_factory=dict)
    interventions: tuple = ()

    def __post_init__(self):
        self.interventions = tuple(dict(i) for i in self.interventions)
        for i in self.interventions:
            if "variable" not in i or "delta_per_period" not in i:
                raise ValueError("intervention needs variable + delta_per_period")
            p = i.get("probability", 1.0)
            if not 0.0 <= p <= 1.0:
                raise ValueError("probability must be in [0,1]")

    @classmethod
    def branch(cls, snapshot: TwinSnapshot, name: str,
               assumptions=None, interventions=()) -> "Scenario":
        return cls(name=name, parent_snapshot_id=snapshot.snapshot_id,
                   parent_hash=snapshot.hash,
                   assumptions=dict(assumptions or {}),
                   interventions=tuple(interventions))


def project_scenario(snapshot: TwinSnapshot, scenario: Scenario,
                     periods: int = 12) -> dict:
    """Linear projection with an uncertainty band widening as sqrt(t).

    Expected value applies probability-weighted deltas. The band is
    +/- 1.96 * sigma where sigma grows with the unweighted spread of
    intervention magnitudes; it is an honesty device showing that
    far-horizon numbers are soft, not a calibrated confidence interval.
    Unknown variables raise: inventing a baseline would be fabrication.
    """
    if scenario.parent_hash != snapshot.hash:
        raise ValueError("scenario was branched from a different snapshot")
    if periods < 1:
        raise ValueError("periods must be >= 1")
    base = snapshot.numeric_variables()
    expected = dict(base)
    spread = {k: 0.0 for k in base}
    for i in scenario.interventions:
        var = i["variable"]
        if var not in base:
            raise ValueError(f"unknown variable {var!r}: not in snapshot")
        p = float(i.get("probability", 1.0))
        delta = float(i["delta_per_period"])
        expected[var] += delta * p * periods
        # Bernoulli-ish spread of whether/how much the delta lands.
        spread[var] += abs(delta) * math.sqrt(max(p * (1.0 - p), 0.01))
    out = {}
    for var in sorted(base):
        sigma = spread[var] * math.sqrt(periods)
        out[var] = {"base": base[var], "expected": expected[var],
                    "low": expected[var] - 1.96 * sigma,
                    "high": expected[var] + 1.96 * sigma}
    return {"scenario": scenario.name, "periods": periods,
            "assumptions": dict(scenario.assumptions), "variables": out,
            "limit": "linear assumption arithmetic; not a forecast"}


def rank_scenarios(projections, weights: dict) -> list:
    """Rank projections by explicit weights over expected values.

    Weights are the caller's values, stated openly; a variable absent
    from a projection contributes 0 and is reported in `missing`.
    """
    ranked = []
    for proj in projections:
        score, missing = 0.0, []
        for var, w in weights.items():
            cell = proj["variables"].get(var)
            if cell is None:
                missing.append(var)
            else:
                score += w * cell["expected"]
        ranked.append({"scenario": proj["scenario"], "score": score,
                       "missing": sorted(missing)})
    return sorted(ranked, key=lambda r: -r["score"])


class CounterfactualLog:
    """Append-only, hash-chained log of decisions vs roads not taken.

    Each entry records the decision taken, the counterfactual, and an
    estimated delta at decision time. Outcomes resolve later;
    calibration() compares estimates with realised deltas so the
    estimator's track record is visible instead of vibes. Estimates
    are labelled estimates forever; resolving never rewrites them.
    """

    def __init__(self):
        self._entries: list[dict] = []

    def record(self, decision: str, counterfactual: str,
               estimated_delta: float, unit: str = "", now=None) -> dict:
        prev = self._entries[-1]["hash"] if self._entries else "genesis"
        entry = {"seq": len(self._entries), "decision": decision,
                 "counterfactual": counterfactual,
                 "estimated_delta": float(estimated_delta), "unit": unit,
                 "recorded_at": _now(now), "realised_delta": None,
                 "prev_hash": prev}
        entry["hash"] = canonical_hash(
            {k: v for k, v in entry.items() if k != "realised_delta"})
        self._entries.append(entry)
        return copy.deepcopy(entry)

    def resolve(self, seq: int, realised_delta: float) -> dict:
        entry = self._entries[seq]
        if entry["realised_delta"] is not None:
            raise ValueError("already resolved; estimates stay as recorded")
        entry["realised_delta"] = float(realised_delta)
        return copy.deepcopy(entry)

    def verify_chain(self) -> bool:
        prev = "genesis"
        for e in self._entries:
            if e["prev_hash"] != prev:
                return False
            expect = canonical_hash(
                {k: v for k, v in e.items()
                 if k not in ("hash", "realised_delta")})
            if expect != e["hash"]:
                return False
            prev = e["hash"]
        return True

    def calibration(self) -> dict:
        done = [e for e in self._entries if e["realised_delta"] is not None]
        if not done:
            return {"resolved": 0, "mean_abs_error": None,
                    "mean_signed_error": None,
                    "limit": "no resolved counterfactuals yet"}
        errs = [e["estimated_delta"] - e["realised_delta"] for e in done]
        return {"resolved": len(done),
                "mean_abs_error": sum(abs(e) for e in errs) / len(errs),
                "mean_signed_error": sum(errs) / len(errs),
                "limit": "small samples mislead; realised delta itself "
                         "rests on attribution assumptions"}


# ------------------------------------------------------------- institution

RULE_LEVELS = ("constitutional", "ordinary", "policy")
# Fraction of votes cast needed, per level. Constitutional change is
# deliberately hard; policy is deliberately easy. Quorum is separate.
AMENDMENT_THRESHOLDS = {"constitutional": 2 / 3, "ordinary": 0.5,
                        "policy": 0.5}


@dataclass
class Role:
    name: str
    mandate: str
    authority_limit_usd: float = 0.0   # 0 = no spending authority
    term_days: int = 365
    can_propose_amendments: bool = True


@dataclass
class Rule:
    id: str
    statement: str
    level: str = "ordinary"
    version: int = 1
    history: tuple = ()                # prior statements, oldest first

    def __post_init__(self):
        if self.level not in RULE_LEVELS:
            raise ValueError(f"level must be one of {RULE_LEVELS}")
        self.history = tuple(self.history)


class Institution:
    """Roles, rules, assignments, and an amendment procedure.

    Bookkeeping only: passing a vote here records that the stated
    procedure was followed among the named voters. It confers no
    legal force and cannot bind anyone outside the system.
    """

    def __init__(self, name: str, quorum_fraction: float = 0.5):
        if not 0 < quorum_fraction <= 1:
            raise ValueError("quorum_fraction must be in (0,1]")
        self.name = name
        self.quorum_fraction = quorum_fraction
        self.roles: dict[str, Role] = {}
        self.rules: dict[str, Rule] = {}
        self.assignments: dict[str, str] = {}   # role -> holder id
        self._proposals: dict[str, dict] = {}
        self._seq = 0

    def add_role(self, role: Role, holder: str = "") -> Role:
        if role.name in self.roles:
            raise ValueError(f"duplicate role {role.name}")
        self.roles[role.name] = role
        if holder:
            self.assignments[role.name] = holder
        return role

    def add_rule(self, rule: Rule) -> Rule:
        if rule.id in self.rules:
            raise ValueError(f"duplicate rule {rule.id}")
        self.rules[rule.id] = rule
        return rule

    def check_authority(self, role_name: str, amount_usd: float = 0.0):
        role = self.roles.get(role_name)
        if role is None:
            return {"allowed": False, "reason": f"unknown role {role_name}"}
        if amount_usd > role.authority_limit_usd:
            return {"allowed": False,
                    "reason": f"{role_name} limit {role.authority_limit_usd} "
                              f"< {amount_usd}; escalate"}
        return {"allowed": True, "reason": "within stated authority"}

    def eligible_voters(self) -> list:
        return sorted(set(self.assignments.values()))

    def propose_amendment(self, rule_id: str, new_statement: str,
                          proposer_role: str) -> str:
        rule = self.rules[rule_id]
        role = self.roles.get(proposer_role)
        if role is None or not role.can_propose_amendments:
            raise ValueError(f"{proposer_role} may not propose amendments")
        if not new_statement.strip() or new_statement == rule.statement:
            raise ValueError("amendment must change the statement")
        self._seq += 1
        pid = f"amend-{self._seq}"
        self._proposals[pid] = {
            "id": pid, "rule_id": rule_id, "level": rule.level,
            "new_statement": new_statement, "proposer_role": proposer_role,
            "votes": {}, "status": "open"}
        return pid

    def vote(self, proposal_id: str, voter_id: str, approve: bool):
        p = self._proposals[proposal_id]
        if p["status"] != "open":
            raise ValueError("proposal is closed")
        if voter_id not in self.eligible_voters():
            raise ValueError(f"{voter_id} holds no role; not eligible")
        p["votes"][voter_id] = bool(approve)
        return dict(p["votes"])

    def enact(self, proposal_id: str) -> dict:
        """Close a proposal: quorum + level threshold + no sole proposer.

        Constitutional amendments additionally require at least one
        approver other than the proposer's holder (separation of
        powers in miniature). Failed enactment closes the proposal as
        rejected; the rule is untouched.
        """
        p = self._proposals[proposal_id]
        if p["status"] != "open":
            raise ValueError("proposal is closed")
        eligible = self.eligible_voters()
        cast = len(p["votes"])
        approvals = sum(1 for v in p["votes"].values() if v)
        quorum_needed = math.ceil(self.quorum_fraction * len(eligible))
        reasons = []
        if cast < quorum_needed:
            reasons.append(f"quorum {cast}/{quorum_needed} not met")
        threshold = AMENDMENT_THRESHOLDS[p["level"]]
        # Ordinary/policy: strictly more than half of votes cast.
        needed = (math.ceil(threshold * cast) if p["level"] ==
                  "constitutional" else cast // 2 + 1)
        if cast and approvals < needed:
            reasons.append(f"approvals {approvals} < needed {needed} "
                           f"for {p['level']}")
        if p["level"] == "constitutional":
            proposer_holder = self.assignments.get(p["proposer_role"])
            others = [v for v, ok in p["votes"].items()
                      if ok and v != proposer_holder]
            if not others:
                reasons.append("constitutional amendment needs an approver "
                               "other than the proposer")
        if reasons:
            p["status"] = "rejected"
            return {"enacted": False, "reasons": reasons}
        rule = self.rules[p["rule_id"]]
        rule.history = rule.history + (rule.statement,)
        rule.statement = p["new_statement"]
        rule.version += 1
        p["status"] = "enacted"
        return {"enacted": True, "rule_id": rule.id,
                "version": rule.version}

    def charter(self) -> dict:
        """Exportable charter snapshot with a content hash."""
        body = {"name": self.name,
                "quorum_fraction": self.quorum_fraction,
                "roles": {k: asdict(v) for k, v in sorted(self.roles.items())},
                "assignments": dict(sorted(self.assignments.items())),
                "rules": {k: {**asdict(v), "history": list(v.history)}
                          for k, v in sorted(self.rules.items())}}
        body["hash"] = canonical_hash(body)
        return body


# -------------------------------------------------------------- succession

_SECRET_HINTS = ("password", "secret", "private_key", "seed_phrase",
                 "api_key", "token_value", "-----begin")
HANDOVER_CATEGORIES = (
    "state_snapshot", "memory_export", "charter", "open_decisions",
    "credentials_inventory", "contracts", "contacts", "runbooks",
    "financial_records", "legal_documents",
)


@dataclass
class HandoverPackage:
    """Checklist manifest for intergenerational handover.

    Items are references (path/id/hash), never contents. The
    credentials inventory lists account *names* and where custody
    lives; anything that looks like secret material is refused.
    Completeness is a checklist score, not proof the successor can
    actually operate: that needs a live drill (see SuccessionPlan).
    """
    from_holder: str
    to_holder: str
    items: dict = field(default_factory=dict)  # category -> [refs]

    def add_item(self, category: str, ref: str):
        if category not in HANDOVER_CATEGORIES:
            raise ValueError(f"unknown category {category}; "
                             f"use {HANDOVER_CATEGORIES}")
        lowered = ref.lower()
        if any(h in lowered for h in _SECRET_HINTS) or len(ref) > 300:
            raise ValueError("ref looks like secret material or is too "
                             "long; store a reference, never a secret")
        self.items.setdefault(category, []).append(ref)
        return self

    def completeness(self) -> dict:
        present = [c for c in HANDOVER_CATEGORIES if self.items.get(c)]
        missing = [c for c in HANDOVER_CATEGORIES if not self.items.get(c)]
        return {"present": present, "missing": missing,
                "score": len(present) / len(HANDOVER_CATEGORIES)}

    def manifest(self) -> dict:
        body = {"from": self.from_holder, "to": self.to_holder,
                "items": {k: list(v) for k, v in sorted(self.items.items())},
                "completeness": self.completeness(),
                "limit": "references only; verify by drill, not by list"}
        body["hash"] = canonical_hash(
            {k: v for k, v in body.items() if k != "completeness"})
        return body


@dataclass
class KeyEscrowDesign:
    """DESIGN-ONLY m-of-n escrow plan. Holds no secret, ever.

    custodians: [{"id": ..., "share_index": int, "location_type": str}]
    location_type is a category ("bank_vault", "lawyer_office",
    "home_safe"), not an address. validate() flags designs that are
    single points of failure or untested. Actual splitting/custody
    belongs in audited tooling (e.g. Shamir implementations, HSMs,
    professional escrow agents) with legal advice.
    """
    threshold: int
    custodians: tuple = ()
    drill_interval_days: int = 365
    rotation_interval_days: int = 730
    recovery_steps: tuple = ()

    def __post_init__(self):
        self.custodians = tuple(dict(c) for c in self.custodians)
        self.recovery_steps = tuple(self.recovery_steps)
        for c in self.custodians:
            for key in c:
                if any(h in key.lower() for h in _SECRET_HINTS) \
                        or key.lower() in ("share", "value", "key"):
                    raise ValueError(
                        "escrow design must not carry secret material; "
                        f"refused field {key!r}")

    def validate(self) -> list:
        issues = []
        n = len(self.custodians)
        if self.threshold < 2:
            issues.append("threshold < 2: one custodian alone can recover")
        if self.threshold > n:
            issues.append(f"threshold {self.threshold} > custodians {n}: "
                          "recovery impossible")
        if n < 3:
            issues.append("fewer than 3 custodians: fragile to loss/death")
        ids = [c.get("id") for c in self.custodians]
        if len(set(ids)) != len(ids):
            issues.append("duplicate custodian ids")
        idx = [c.get("share_index") for c in self.custodians]
        if len(set(idx)) != len(idx):
            issues.append("duplicate share indexes")
        locations = [c.get("location_type") for c in self.custodians]
        if locations and len(set(locations)) == 1 and n > 1:
            issues.append("all shares in one location type: correlated loss")
        if self.drill_interval_days > 365:
            issues.append("recovery drill rarer than yearly: untested plan")
        if not self.recovery_steps:
            issues.append("no written recovery steps")
        return issues


@dataclass
class SuccessionPlan:
    """Who steps in, on what trigger, and how readiness is proven."""
    interim_role: str
    triggers: tuple = ()          # e.g. "owner_unreachable_30d"
    handover: HandoverPackage = None
    escrow: KeyEscrowDesign = None
    last_drill_at: float = 0.0

    def readiness(self, now=None) -> dict:
        problems = []
        if not self.triggers:
            problems.append("no succession triggers defined")
        if self.handover is None:
            problems.append("no handover package")
        elif self.handover.completeness()["score"] < 1.0:
            problems.append("handover package incomplete: "
                            + ", ".join(self.handover.completeness()["missing"]))
        if self.escrow is None:
            problems.append("no escrow design")
        else:
            problems.extend("escrow: " + i for i in self.escrow.validate())
        drill_age_days = (_now(now) - self.last_drill_at) / 86400.0 \
            if self.last_drill_at else None
        if drill_age_days is None:
            problems.append("succession never drilled")
        elif drill_age_days > 365:
            problems.append(f"last drill {drill_age_days:.0f}d ago (>365d)")
        return {"ready": not problems, "problems": problems,
                "limit": "readiness is procedural; legal validity of "
                         "succession needs jurisdiction-specific advice"}


# -------------------------------------------------------- sensing registry

SENSING_DOMAINS = (
    "climate", "energy", "economy", "markets", "technology", "science",
    "health", "geopolitics", "demographics", "environment", "space",
    "culture", "law", "infrastructure",
)


@dataclass
class SensingSource:
    """One registered source. Registry metadata, not fetched content."""
    id: str
    domain: str
    regions: tuple = ("global",)     # region labels the source covers
    cadence_hours: float = 24.0      # expected update interval
    license: str = ""                # must be known before ingest
    access: str = ""                 # e.g. "public_api", "rss", "manual"
    reliability: float = 0.5         # 0..1, assigned, revisable
    last_seen_at: float = 0.0        # epoch; 0 = never observed
    cost_usd_month: float = 0.0

    def __post_init__(self):
        if self.domain not in SENSING_DOMAINS:
            raise ValueError(f"domain must be one of {SENSING_DOMAINS}")
        if not 0.0 <= self.reliability <= 1.0:
            raise ValueError("reliability must be in [0,1]")
        if self.cadence_hours <= 0:
            raise ValueError("cadence_hours must be positive")
        self.regions = tuple(self.regions)

    def is_stale(self, now=None, grace_factor: float = 3.0) -> bool:
        if not self.last_seen_at:
            return True
        age_hours = (_now(now) - self.last_seen_at) / 3600.0
        return age_hours > self.cadence_hours * grace_factor


class SensingRegistry:
    """Source registry: who watches what, how fresh, under what licence."""

    def __init__(self):
        self._sources: dict[str, SensingSource] = {}

    def register(self, source: SensingSource) -> SensingSource:
        if source.id in self._sources:
            raise ValueError(f"duplicate source {source.id}")
        if not source.license:
            raise ValueError("license required before registration: "
                             "unknown licence means do not ingest")
        self._sources[source.id] = source
        return source

    def __len__(self):
        return len(self._sources)

    def query(self, domain=None, region=None, fresh_only=False, now=None):
        out = []
        for s in self._sources.values():
            if domain and s.domain != domain:
                continue
            if region and region not in s.regions \
                    and "global" not in s.regions:
                continue
            if fresh_only and s.is_stale(now):
                continue
            out.append(s)
        return sorted(out, key=lambda s: -s.reliability)

    def stale(self, now=None):
        return sorted(s.id for s in self._sources.values()
                      if s.is_stale(now))

    def monthly_cost_usd(self) -> float:
        return sum(s.cost_usd_month for s in self._sources.values())


class CoverageMap:
    """(region x domain) coverage grid over a SensingRegistry.

    A cell is covered when >= min_sources fresh sources serve it.
    Cells with exactly one fresh source are single points of failure.
    'Covered' means registered-and-fresh, not read, understood, or
    sufficient: depth and quality are separate, harder questions.
    """

    def __init__(self, registry: SensingRegistry, regions,
                 domains=SENSING_DOMAINS, min_sources: int = 2):
        self.registry = registry
        self.regions = tuple(regions)
        self.domains = tuple(domains)
        self.min_sources = min_sources

    def cell(self, region: str, domain: str, now=None) -> dict:
        fresh = self.registry.query(domain=domain, region=region,
                                    fresh_only=True, now=now)
        return {"region": region, "domain": domain,
                "fresh_sources": [s.id for s in fresh],
                "count": len(fresh),
                "covered": len(fresh) >= self.min_sources,
                "single_point_of_failure": len(fresh) == 1,
                "best_reliability": max((s.reliability for s in fresh),
                                        default=0.0)}

    def grid(self, now=None) -> dict:
        return {(r, d): self.cell(r, d, now)
                for r in self.regions for d in self.domains}

    def gaps(self, now=None) -> list:
        return [c for c in self.grid(now).values() if not c["covered"]]

    def coverage_fraction(self, now=None) -> float:
        cells = list(self.grid(now).values())
        if not cells:
            return 0.0
        return sum(1 for c in cells if c["covered"]) / len(cells)

    def report(self, now=None) -> dict:
        cells = list(self.grid(now).values())
        return {
            "cells": len(cells),
            "covered": sum(1 for c in cells if c["covered"]),
            "coverage_fraction": self.coverage_fraction(now),
            "single_points_of_failure": [
                f"{c['region']}/{c['domain']}" for c in cells
                if c["single_point_of_failure"]],
            "stale_sources": self.registry.stale(now),
            "monthly_cost_usd": self.registry.monthly_cost_usd(),
            "limit": "registered-and-fresh is not read or understood",
        }


if __name__ == "__main__":  # tiny self-demo, no I/O beyond stdout
    now = time.time()
    mem = LongHorizonMemory()
    mem.add(MemoryItem("m1", "Owner prefers concise reports",
                       tier=Tier.SEMANTIC, importance=0.9, tags=("pref",),
                       created_at=now, last_accessed=now))
    mem.add(MemoryItem("m2", "owner prefers concise reports.",
                       tier=Tier.EPISODIC, importance=0.6, tags=("pref",),
                       created_at=now, last_accessed=now))
    print("consolidated:", mem.consolidate("pref", "m3", now=now).id)
    snap = TwinSnapshot("s1", now, {"cash_usd": 100000, "runway_mo": 12},
                        {"hours_per_week": 50},
                        {"company": "ledger", "owner": "self-declared"})
    scen = Scenario.branch(snap, "hire", {"note": "one senior hire"},
                           [{"variable": "company.cash_usd",
                             "delta_per_period": -8000, "probability": 0.9}])
    print("projection:", project_scenario(snap, scen, periods=6)
          ["variables"]["company.cash_usd"])
    reg = SensingRegistry()
    reg.register(SensingSource("src-1", "climate", license="CC-BY",
                               access="public_api", last_seen_at=now))
    print("coverage:", CoverageMap(reg, ["global"]).report(now=now))
    print("limits:", "; ".join(HONEST_LIMITS))
