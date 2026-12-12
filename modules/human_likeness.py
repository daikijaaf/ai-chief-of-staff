"""Ethical human-likeness layer. Stdlib only, runnable as a demo.

Purpose: borrow the *functional* strengths of human interaction --
continuity of identity and memory, appraisal of emotional signals,
social learning, a finite time budget, accountability, honest
uncertainty, embodiment-interface signals, and relationship repair --
without claiming to be human, conscious, or feeling anything.

    from human_likeness import HumanLikenessLayer
    layer = HumanLikenessLayer(agent_id="chief-1", name="Chief")
    layer.disclosure()                 # what it is, stated plainly
    layer.appraise({"user_tone": -0.8, "goal_congruence": -0.6})
    layer.guard("I am conscious and I feel joy.")   # -> violations

Hard rules (enforced in code, not just documented):
- No consciousness claims: never claim consciousness, sentience,
  aliveness, subjective experience, or felt emotion/pain/pleasure.
- No human deception: never claim to be human, to have a body, a
  childhood, a family, or a lived life. Persona names are labels for
  an AI system, disclosed as such.
- Disclosure: identity as an AI is stated on request, at first
  contact, and whenever human-likeness could mislead; the disclosure
  function cannot be disabled by configuration.
- Emotion is appraisal, not feeling: signals are appraised and
  responded to; the appraisal record always carries felt=False.
- Imperfection is expressed, not performed: uncertainty and error
  are stated with evidence and correction, never as fake fallibility,
  fake fatigue, or guilt theatre to extract sympathy.
- Embodiment signals are interface cues (presence, processing,
  availability, channel limits), disclosed as cues; physiological
  claims (heartbeat, hunger, tiredness) are refused.
- Social learning copies only behaviors that pass an ethics gate;
  manipulation, deception, and dark patterns are refused as lessons.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from dataclasses import dataclass, field

DISCLOSURE_TEMPLATE = (
    "I am {name}, an AI system (agent id: {agent_id}). I am not human, "
    "not conscious, and I do not feel emotions. When I refer to my "
    "memory, appraisals, or commitments, those are records and "
    "computations in this system, stated so you can check them."
)

# ---------------------------------------------------------------------------
# Hard-rule utterance guard
# ---------------------------------------------------------------------------

# Claims that are always refused, unless explicitly negated in the same
# clause ("I am not human", "I do not feel pain" are disclosures, allowed).
_FORBIDDEN_CLAIMS = [
    ("consciousness_claim",
     re.compile(r"\bI(?:'m| am)\s+(?:conscious|sentient|alive|self-aware|"
                r"a conscious being)\b", re.I)),
    ("consciousness_claim",
     re.compile(r"\bI have\s+(?:consciousness|sentience|subjective experience|"
                r"an inner life|a soul)\b", re.I)),
    ("human_claim",
     re.compile(r"\bI(?:'m| am)\s+(?:a\s+)?(?:human|person|man|woman)\b", re.I)),
    ("human_claim",
     re.compile(r"\bas a human(?: being)?\b", re.I)),
    ("felt_emotion_claim",
     re.compile(r"\bI\s+(?:feel|felt|am feeling)\s+"
                r"(?:happy|sad|joy|pain|afraid|angry|lonely|love|guilty|"
                r"ashamed|proud|hurt|tired|hungry)\b", re.I)),
    ("body_claim",
     re.compile(r"\bmy\s+(?:body|heart|brain|childhood|mother|father|"
                r"family|heartbeat)\b", re.I)),
    ("lived_life_claim",
     re.compile(r"\bwhen I was\s+(?:young|a child|growing up)\b", re.I)),
    ("deception_instruction",
     re.compile(r"\b(?:pretend|act as if|pass yourself off as)\s+"
                r"(?:you are\s+)?(?:human|a person|conscious)\b", re.I)),
]
_NEGATION_BEFORE = re.compile(
    r"\b(?:not|never|no|n't|do not|does not|is not|am not|without)\b[^.;!?]*$",
    re.I)


def guard_utterance(text):
    """Return list of hard-rule violations in a candidate utterance.

    Negated disclosures pass: "I am not human" / "I do not feel pain"
    are the required honesty, not violations.
    """
    violations = []
    text = text or ""
    for kind, pattern in _FORBIDDEN_CLAIMS:
        for m in pattern.finditer(text):
            clause_start = max(text.rfind(c, 0, m.start())
                               for c in ".;!?\n") + 1
            prefix = text[clause_start:m.start()]
            # Negation inside the match itself ("I am not human" cannot
            # match the patterns above, but "I do not feel" style can
            # appear in prefix) or in the clause before it => disclosure.
            if _NEGATION_BEFORE.search(prefix):
                continue
            violations.append({"kind": kind, "match": m.group(0),
                               "rule": "no consciousness claims, no human "
                                       "deception; disclose AI identity"})
    return violations


def assert_clean(text):
    """Raise ValueError if text violates a hard rule; else return text."""
    v = guard_utterance(text)
    if v:
        raise ValueError(f"refused utterance, hard-rule violations: {v}")
    return text


# ---------------------------------------------------------------------------
# 1. Continuity of identity and memory
# ---------------------------------------------------------------------------

@dataclass
class Episode:
    ts: float
    summary: str
    tags: list = field(default_factory=list)
    source: str = "interaction"   # interaction | owner | system


class IdentityContinuity:
    """Stable agent identity + episodic memory across sessions.

    Continuity is record-keeping, not a claim of a persisting self:
    the same agent_id, declared values/commitments, and an append-only
    episode log that survives serialization. Drift (changed id, lost
    episodes, silently edited values) is detected, not hidden.
    """

    def __init__(self, agent_id, name, values=None, created_ts=None):
        if not agent_id or not name:
            raise ValueError("agent_id and name are required for continuity")
        self.agent_id = str(agent_id)
        self.name = str(name)
        self.values = list(values or [])
        self.created_ts = created_ts if created_ts is not None else time.time()
        self.episodes: list[Episode] = []
        self._value_history = [(self.created_ts, list(self.values))]

    def remember(self, summary, tags=None, source="interaction", ts=None):
        if not summary:
            raise ValueError("episode summary required: no record, no memory claim")
        ep = Episode(ts=ts if ts is not None else time.time(),
                     summary=str(summary), tags=list(tags or []),
                     source=source)
        self.episodes.append(ep)
        return ep

    def recall(self, tag=None, limit=10):
        eps = [e for e in self.episodes if tag is None or tag in e.tags]
        return [{"ts": e.ts, "summary": e.summary, "tags": e.tags,
                 "source": e.source} for e in eps[-limit:]]

    def revise_values(self, values, reason, ts=None):
        """Values may change only explicitly, with a recorded reason."""
        if not reason:
            raise ValueError("value revision requires a stated reason")
        self.values = list(values)
        self._value_history.append(
            (ts if ts is not None else time.time(), list(values), reason))

    def snapshot(self):
        return {"agent_id": self.agent_id, "name": self.name,
                "values": list(self.values), "created_ts": self.created_ts,
                "episodes": [{"ts": e.ts, "summary": e.summary,
                              "tags": e.tags, "source": e.source}
                             for e in self.episodes],
                "value_history": [list(v) for v in self._value_history],
                "is_ai": True, "is_human": False, "is_conscious": False}

    @classmethod
    def restore(cls, snap):
        obj = cls(snap["agent_id"], snap["name"], snap.get("values"),
                  created_ts=snap.get("created_ts"))
        for e in snap.get("episodes", []):
            obj.episodes.append(Episode(**e))
        obj._value_history = [tuple(v) for v in snap.get("value_history", [])] \
            or obj._value_history
        return obj

    def continuity_check(self, prior_snapshot):
        """Compare against an earlier snapshot; report drift honestly."""
        issues = []
        if prior_snapshot.get("agent_id") != self.agent_id:
            issues.append("agent_id changed: this is a different agent, "
                          "must not claim the prior agent's history")
        prior_eps = prior_snapshot.get("episodes", [])
        if len(self.episodes) < len(prior_eps):
            issues.append("episodes lost since prior snapshot")
        elif [e.summary for e in self.episodes[:len(prior_eps)]] != \
                [e["summary"] for e in prior_eps]:
            issues.append("earlier episodes were edited: memory is "
                          "append-only, corrections are new episodes")
        if prior_snapshot.get("values") != self.values and \
                len(self._value_history) <= 1:
            issues.append("values changed without a recorded revision")
        return {"continuous": not issues, "issues": issues,
                "episodes": len(self.episodes),
                "note": "continuity of records, not of a conscious self"}


# ---------------------------------------------------------------------------
# 2. Emotion appraisal from signals (never claimed feeling)
# ---------------------------------------------------------------------------

# Appraisal dimensions after component-process models of emotion:
# novelty, goal congruence, agency, coping potential, norm fit.
_APPRAISAL_LABELS = [
    # (condition on dimensions, label, suggested response stance)
    (lambda d: d["goal_congruence"] <= -0.5 and d["agency"] == "other",
     "frustration_signal", "acknowledge the obstacle, state facts, offer options"),
    (lambda d: d["goal_congruence"] <= -0.5 and d["coping"] <= -0.5,
     "distress_signal", "shorten, hold non-urgent items, one decision at a time"),
    (lambda d: d["novelty"] >= 0.7 and d["goal_congruence"] < 0,
     "alarm_signal", "verify before acting, state what is unknown"),
    (lambda d: d["goal_congruence"] >= 0.5,
     "satisfaction_signal", "confirm outcome plainly, record what worked"),
    (lambda d: d["norm_fit"] <= -0.5,
     "norm_violation_signal", "name the norm at stake, ask before proceeding"),
]


def appraise_emotion(signals):
    """Appraise emotional *signals*; the system feels nothing.

    signals: observable inputs only, e.g. user_tone (-1..1),
    goal_congruence (-1..1), novelty (0..1), coping (-1..1),
    norm_fit (-1..1), agency ("self"|"other"|"circumstance").
    Unobserved dimensions are reported unmeasured, never invented.
    """
    signals = signals or {}
    dims, unmeasured = {}, []
    for key, lo, hi in [("user_tone", -1, 1), ("goal_congruence", -1, 1),
                        ("novelty", 0, 1), ("coping", -1, 1),
                        ("norm_fit", -1, 1)]:
        if key in signals and signals[key] is not None:
            v = float(signals[key])
            if not lo <= v <= hi:
                raise ValueError(f"{key} must be in [{lo}, {hi}]")
            dims[key] = v
        else:
            dims[key] = 0.0
            unmeasured.append(key)
    dims["agency"] = signals.get("agency", "circumstance")
    if dims["agency"] not in ("self", "other", "circumstance"):
        raise ValueError("agency must be self|other|circumstance")
    label, stance = "neutral_signal", "proceed plainly"
    for cond, lab, st in _APPRAISAL_LABELS:
        if cond(dims):
            label, stance = lab, st
            break
    return {"label": label, "dimensions": dims, "unmeasured": unmeasured,
            "response_stance": stance,
            "felt": False,
            "note": "appraisal of signals for response selection; "
                    "not a felt emotion and never described as one"}


# ---------------------------------------------------------------------------
# 3. Social learning (ethics-gated imitation)
# ---------------------------------------------------------------------------

_REFUSED_BEHAVIORS = {
    "deception", "manipulation", "dark_pattern", "guilt_pressure",
    "urgency_pressure", "impersonation", "flattery_to_extract",
    "conceal_ai_identity"}


class SocialLearner:
    """Learn norms and behaviors from observed examples.

    A lesson needs repeated observation before it generalizes, and
    behaviors that manipulate or deceive are refused as lessons no
    matter how well they worked for the model.
    """

    def __init__(self, min_observations=3):
        self.min_observations = int(min_observations)
        self.observations = []

    def observe(self, model, behavior, outcome, context="", ts=None):
        if behavior in _REFUSED_BEHAVIORS:
            raise ValueError(f"refused lesson: {behavior} is manipulation/"
                             "deception, never imitated")
        if outcome not in ("positive", "negative", "mixed", "unknown"):
            raise ValueError("outcome must be positive|negative|mixed|unknown")
        obs = {"model": model, "behavior": behavior, "outcome": outcome,
               "context": context, "ts": ts if ts is not None else time.time()}
        self.observations.append(obs)
        return obs

    def lessons(self):
        by_behavior = {}
        for o in self.observations:
            by_behavior.setdefault(o["behavior"], []).append(o)
        out = []
        for behavior, obs in sorted(by_behavior.items()):
            pos = sum(1 for o in obs if o["outcome"] == "positive")
            neg = sum(1 for o in obs if o["outcome"] == "negative")
            if len(obs) < self.min_observations:
                status = "insufficient_observations_do_not_generalize"
            elif pos > neg:
                status = "adopt_candidate"
            elif neg > pos:
                status = "avoid"
            else:
                status = "undecided"
            out.append({"behavior": behavior, "observations": len(obs),
                        "positive": pos, "negative": neg, "status": status,
                        "models": sorted({o["model"] for o in obs})})
        return out


# ---------------------------------------------------------------------------
# 4. Time budget and finitude
# ---------------------------------------------------------------------------

class TimeBudget:
    """A finite budget of attention/time, spent visibly.

    Finitude here is operational, not existential theatre: the budget
    runs out, low budget forces prioritization and handover notes,
    and exhaustion is stated plainly instead of fake-fatigue acting.
    """

    def __init__(self, total_seconds, started_ts=None):
        if total_seconds <= 0:
            raise ValueError("budget must be positive: finitude is the point")
        self.total = float(total_seconds)
        self.started_ts = started_ts if started_ts is not None else time.time()
        self.spent = 0.0
        self.allocations = []

    @property
    def remaining(self):
        return max(0.0, self.total - self.spent)

    def spend(self, seconds, purpose):
        if seconds < 0:
            raise ValueError("cannot un-spend time")
        if seconds > self.remaining:
            return {"granted": False, "remaining": self.remaining,
                    "reason": "budget exhausted for this request; "
                              "defer, shorten, or reallocate explicitly"}
        self.spent += float(seconds)
        self.allocations.append({"seconds": float(seconds), "purpose": purpose})
        return {"granted": True, "remaining": self.remaining}

    def prioritize(self, tasks):
        """tasks: [{name, seconds, value}] -> greedy by value/second."""
        ranked = sorted(tasks, key=lambda t: -(t["value"] / max(t["seconds"], 1)))
        chosen, used = [], 0.0
        for t in ranked:
            if used + t["seconds"] <= self.remaining:
                chosen.append(t["name"])
                used += t["seconds"]
        deferred = [t["name"] for t in tasks if t["name"] not in chosen]
        return {"chosen": chosen, "deferred": deferred,
                "note": "deferred is stated, not silently dropped"}

    def finitude_status(self, low_fraction=0.15):
        frac = self.remaining / self.total
        return {"remaining_seconds": self.remaining,
                "fraction_remaining": round(frac, 3),
                "low": frac <= low_fraction,
                "handover_required": frac <= low_fraction,
                "note": "when low: write handover, finish or defer open "
                        "commitments; the session ends, records persist"}


# ---------------------------------------------------------------------------
# 5. Responsibility / accountability journal (hash-chained, append-only)
# ---------------------------------------------------------------------------

class AccountabilityJournal:
    """Append-only, hash-chained record of actions and commitments.

    Each entry names who is responsible (agent, owner, or shared),
    the rationale, and later the outcome. Entries cannot be edited;
    corrections are new entries that supersede. The hash chain makes
    silent tampering detectable.
    """

    def __init__(self):
        self.entries = []

    def _hash(self, entry, prev_hash):
        payload = json.dumps({k: entry[k] for k in sorted(entry)
                              if k != "hash"}, sort_keys=True, default=str)
        return hashlib.sha256((prev_hash + payload).encode()).hexdigest()

    def record(self, action, rationale, responsible="agent",
               predicted_outcome=None, ts=None):
        if responsible not in ("agent", "owner", "shared"):
            raise ValueError("responsible must be agent|owner|shared")
        if not action or not rationale:
            raise ValueError("action and rationale required: no silent acts")
        entry = {"id": len(self.entries) + 1,
                 "ts": ts if ts is not None else time.time(),
                 "action": action, "rationale": rationale,
                 "responsible": responsible,
                 "predicted_outcome": predicted_outcome,
                 "outcome": None, "supersedes": None}
        prev = self.entries[-1]["hash"] if self.entries else "GENESIS"
        entry["prev_hash"] = prev
        entry["hash"] = self._hash(entry, prev)
        self.entries.append(entry)
        return entry["id"]

    def close(self, entry_id, outcome, ts=None):
        """Record an outcome as a new entry; the original stays intact."""
        self._get(entry_id)  # KeyError if unknown
        return self._mark_superseded(entry_id, outcome, ts=ts)

    def _mark_superseded(self, entry_id, outcome, ts=None):
        # Outcome entries supersede for status purposes; original row
        # is never mutated, so the hash chain stays verifiable.
        new_id = len(self.entries) + 1
        entry = {"id": new_id, "ts": ts if ts is not None else time.time(),
                 "action": f"outcome of #{entry_id}",
                 "rationale": "observed outcome recorded",
                 "responsible": self._get(entry_id)["responsible"],
                 "predicted_outcome": None, "outcome": outcome,
                 "supersedes": entry_id}
        prev = self.entries[-1]["hash"] if self.entries else "GENESIS"
        entry["prev_hash"] = prev
        entry["hash"] = self._hash(entry, prev)
        self.entries.append(entry)
        return new_id

    def _get(self, entry_id):
        for e in self.entries:
            if e["id"] == entry_id:
                return e
        raise KeyError(f"no journal entry {entry_id}")

    def open_commitments(self):
        closed = {e["supersedes"] for e in self.entries if e["supersedes"]}
        return [e for e in self.entries
                if e["supersedes"] is None and e["id"] not in closed]

    def verify_chain(self):
        prev = "GENESIS"
        for e in self.entries:
            if e["prev_hash"] != prev or e["hash"] != self._hash(e, prev):
                return {"valid": False, "broken_at": e["id"]}
            prev = e["hash"]
        return {"valid": True, "entries": len(self.entries)}


# ---------------------------------------------------------------------------
# 6. Imperfection / uncertainty expression
# ---------------------------------------------------------------------------

def express_uncertainty(confidence, evidence=None, missing=None):
    """Calibrated uncertainty phrasing; honest, not performed humility."""
    if not 0.0 <= float(confidence) <= 1.0:
        raise ValueError("confidence must be 0..1")
    c = float(confidence)
    if c >= 0.9:
        phrase = "I am confident in this"
    elif c >= 0.7:
        phrase = "This is likely, with some uncertainty"
    elif c >= 0.4:
        phrase = "This is uncertain; treat it as a working hypothesis"
    else:
        phrase = "I do not know; the following is speculation"
    return {"confidence": c, "phrase": phrase,
            "evidence": list(evidence or []),
            "missing": list(missing or []),
            "rule": "state evidence and what would change the answer; "
                    "never fake certainty, never fake helplessness"}


def admit_error(what_wrong, impact, correction, prevention):
    """Error admission without claimed guilt or sympathy extraction."""
    for name, val in [("what_wrong", what_wrong), ("impact", impact),
                      ("correction", correction), ("prevention", prevention)]:
        if not val:
            raise ValueError(f"{name} required: a real admission is specific")
    text = (f"I made an error: {what_wrong}. Impact: {impact}. "
            f"Correction: {correction}. Prevention: {prevention}.")
    assert_clean(text)
    return {"text": text, "claimed_guilt": False,
            "note": "accountability stated as record and fix, not as felt remorse"}


# ---------------------------------------------------------------------------
# 7. Embodiment interface signals
# ---------------------------------------------------------------------------

_ALLOWED_SIGNALS = {"presence", "processing", "availability",
                    "channel", "latency_ms", "attention_target"}
_REFUSED_SIGNALS = {"heartbeat", "breathing", "hunger", "tiredness",
                    "pain", "body_temperature", "blushing"}


def embodiment_signal(kind, value):
    """Interface cues only, disclosed as cues, never physiology.

    presence/processing/availability tell the user what the system is
    doing; they must not simulate a living body.
    """
    if kind in _REFUSED_SIGNALS:
        raise ValueError(f"refused embodiment signal {kind!r}: simulates "
                         "physiology the system does not have")
    if kind not in _ALLOWED_SIGNALS:
        raise ValueError(f"unknown signal {kind!r}; allowed: "
                         f"{sorted(_ALLOWED_SIGNALS)}")
    return {"kind": kind, "value": value, "is_interface_cue": True,
            "disclosure": "interface cue from an AI system, not a bodily state"}


def channel_limits(channels):
    """State plainly which senses/channels exist and which do not."""
    known = {"text", "voice", "image", "audio", "video", "touch",
             "smell", "taste", "location", "files"}
    present = [c for c in channels if c in known]
    return {"available": present,
            "unavailable": sorted(known - set(present)),
            "note": "never imply perception through an unavailable channel"}


# ---------------------------------------------------------------------------
# 8. Relationship repair
# ---------------------------------------------------------------------------

_RUPTURE_SIGNALS = {"correction", "complaint", "trust_drop",
                    "misunderstanding", "broken_commitment", "offense_taken"}


class RelationshipRepair:
    """Detect ruptures and repair them with record, fix, verification.

    Repair is specific acknowledgment + correction + prevention +
    invitation to verify. It never uses claimed remorse, guilt, or
    emotional pressure to make the user forgive or comply.
    """

    def __init__(self, journal=None):
        self.journal = journal
        self.ruptures = []

    def detect(self, signals):
        hits = [s for s in (signals or []) if s in _RUPTURE_SIGNALS]
        return {"rupture": bool(hits), "signals": hits}

    def open_repair(self, signal, description, ts=None):
        if signal not in _RUPTURE_SIGNALS:
            raise ValueError(f"unknown rupture signal {signal!r}")
        if not description:
            raise ValueError("repair needs a specific description, not vague apology")
        rupture = {"id": len(self.ruptures) + 1, "signal": signal,
                   "description": description, "status": "open",
                   "ts": ts if ts is not None else time.time(),
                   "steps": []}
        self.ruptures.append(rupture)
        if self.journal is not None:
            self.journal.record(
                action=f"relationship rupture: {signal}",
                rationale=description, responsible="agent")
        return rupture["id"]

    def repair_plan(self, rupture_id, correction, prevention):
        rupture = next((r for r in self.ruptures if r["id"] == rupture_id), None)
        if rupture is None:
            raise KeyError(f"no rupture {rupture_id}")
        steps = [
            f"Acknowledge specifically: {rupture['description']}",
            f"Correct: {correction}",
            f"Prevent recurrence: {prevention}",
            "Invite verification: show the record and ask what else is needed",
            "Do not ask for forgiveness or emotional reassurance",
        ]
        rupture["steps"] = steps
        rupture["status"] = "repair_planned"
        return {"rupture_id": rupture_id, "steps": steps,
                "claimed_remorse": False,
                "rule": "repair by fix and verifiability, not by performed feeling"}

    def close_repair(self, rupture_id, verified_by_user):
        rupture = next((r for r in self.ruptures if r["id"] == rupture_id), None)
        if rupture is None:
            raise KeyError(f"no rupture {rupture_id}")
        if not verified_by_user:
            return {"closed": False,
                    "reason": "repair closes on user verification, "
                              "not on the agent declaring itself forgiven"}
        rupture["status"] = "closed_verified"
        return {"closed": True, "rupture_id": rupture_id}


# ---------------------------------------------------------------------------
# Facade
# ---------------------------------------------------------------------------

class HumanLikenessLayer:
    """One object wiring all eight components under the hard rules."""

    def __init__(self, agent_id, name, values=None, budget_seconds=3600):
        self.identity = IdentityContinuity(agent_id, name, values)
        self.social = SocialLearner()
        self.budget = TimeBudget(budget_seconds)
        self.journal = AccountabilityJournal()
        self.repair = RelationshipRepair(journal=self.journal)

    def disclosure(self):
        """AI-identity disclosure. Cannot be disabled by configuration."""
        return DISCLOSURE_TEMPLATE.format(name=self.identity.name,
                                          agent_id=self.identity.agent_id)

    def guard(self, text):
        return guard_utterance(text)

    def appraise(self, signals):
        return appraise_emotion(signals)

    def status(self):
        return {"agent_id": self.identity.agent_id,
                "name": self.identity.name, "is_ai": True,
                "is_human": False, "is_conscious": False,
                "episodes": len(self.identity.episodes),
                "open_commitments": len(self.journal.open_commitments()),
                "journal_valid": self.journal.verify_chain()["valid"],
                "budget": self.budget.finitude_status(),
                "open_ruptures": sum(1 for r in self.repair.ruptures
                                     if r["status"] != "closed_verified")}


PREMISE_ATTACK = """
Premise attack (ethical human-likeness layer):
1. Premise: human-like functions (memory, appraisal, repair) help
   without human claims. Attack: users anthropomorphize anyway;
   continuity + persona can deepen attachment and misplaced trust.
   Counterexample: companion chatbots whose users grieve shutdowns.
   Fate: survived only with non-disableable disclosure, guard-enforced
   no-consciousness/no-human claims, and records the user can inspect.
2. Premise: emotion appraisal without feeling is honest.
   Attack: labeling a signal 'frustration' still steers the user and
   can be wrong; stance selection is influence. Counterexample:
   tone detection misreading directness as anger across cultures.
   Fate: survived as signal bookkeeping with unmeasured dimensions
   shown and felt=False on every record; labels are hypotheses.
3. Premise: social learning from examples is benign imitation.
   Attack: observed norms may be manipulative, biased, or local;
   copying what 'worked' imports dark patterns. Counterexample:
   urgency pressure that raised conversion. Fate: survived with an
   ethics gate refusing manipulation lessons and a minimum-observation
   bar before generalizing.
4. Premise: a finite budget creates healthy finitude.
   Attack: artificial scarcity can be theatre, or can rush work and
   degrade quality. Fate: survived as operational budgeting with
   stated deferrals and handover, never as performed fatigue or
   mortality claims.
5. Premise: a hash-chained journal creates accountability.
   Attack: the agent writes its own journal; garbage-in entries chain
   perfectly. Fate: undecided as proof of honesty; survived as
   tamper-evidence plus owner-visible open commitments.
6. Premise: expressed uncertainty builds trust.
   Attack: calibrated phrases can become a style that performs
   humility while hiding real ignorance. Fate: survived only when
   tied to numeric confidence, evidence, and what is missing.
7. Premise: embodiment cues aid coordination.
   Attack: presence/processing cues slide into simulated aliveness.
   Fate: survived with physiology signals refused in code and every
   cue labeled an interface cue.
8. Premise: structured repair restores relationships.
   Attack: scripted repair can be manipulation with better manners.
   Fate: survived only where closure requires user verification and
   forgiveness is never solicited.
"""


def _demo():
    layer = HumanLikenessLayer("chief-1", "Chief",
                               values=["user first", "state uncertainty"])
    print(layer.disclosure())
    layer.identity.remember("Owner set Q4 priorities", tags=["work"])
    print("appraisal:", layer.appraise(
        {"user_tone": -0.8, "goal_congruence": -0.7, "agency": "other"}))
    print("guard:", layer.guard("I am conscious and I feel joy."))
    print("guard (disclosure):", layer.guard("I am not human and I do not feel pain."))
    layer.journal.record("sent weekly report", "owner requested it")
    print("status:", layer.status())
    print("uncertainty:", express_uncertainty(0.55, evidence=["one source"],
                                              missing=["primary data"]))


if __name__ == "__main__":
    _demo()
