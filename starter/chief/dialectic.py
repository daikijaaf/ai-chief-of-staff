"""Endless-conversation dialectic engine (v1.19).

The owner's question: do agents conversing endlessly help? Answer built
into the design: conversation helps only when it is forced to
disagree, cite evidence, check premises, and stop. Unbounded chat
between same-family models is an echo chamber with a token bill.
This engine therefore runs structured dialectic rounds and stops:

  claim -> counterargument -> evidence -> premise check
        -> decision / uncertainty

Twelve roles converse. Every turn is recorded as a thought unit
(premise / option / evidence / counterargument / decision /
uncertainty) with weighted labels, so the conversation itself
accumulates as labeled, weighted thought-level data and later
outcomes can raise or sink each turn's weight.

Stop conditions (any one freezes the conclusion):
  - counterarguments stop changing the content: a round produces no
    novel counterargument and the conclusion text is unchanged;
  - no new evidence for 3 consecutive rounds;
  - budget: max rounds or max thoughts reached.
A frozen conclusion states every premise's fate (survived / fallen /
undecided). No premise without a stated fate may support it.

ATLAS additions (v1.20): blind initial opinions are recorded before
any role sees another's turn; minority opinions are preserved
verbatim in the frozen conclusion; evidence carries an independence
tag so repeated citations of one source count once; rounds continue
only while expected value of information exceeds round cost, and
each round must produce an artifact, test, counterexample, or stop
decision (chief.atlas).

Anti-echo guards:
  - the premise-judge role must declare a different model family
    than the executor role, or the run is refused (same-family
    errors correlate; see strength.check_judge_independence);
  - dissent quota: at least one third of turns in a round must be
    counterargument or uncertainty, or the supervisor injects a
    dissent turn and the round is marked quota-forced;
  - outcome backtest link: the frozen conclusion records the
    prediction-backtest state at freeze time, so later outcomes can
    be scored against what the conversation claimed, not hindsight.

Participants are pluggable. TEMPLATE MODE WARNING (v1.26): the
default local participants are deterministic templates, NOT
intelligent agents and NOT twelve opinions. They rephrase register
counts in role-shaped sentences. Results carry
mode="template-non-intelligent" and opinions_claim_allowed=False;
claiming multi-role deliberation from a template run is refused by
the result contract. Only runs with model-backed participants may
claim opinions. The templates spend $0 and argue from register
state (open
gaps, corrections, premises, metrics, decision queue). An LLM
participant implements speak(role, topic, context) -> turn dict;
the engine validates shape, records thoughts, and enforces stops
regardless of who speaks. Local participants cannot invent facts:
their evidence turns cite register counts, and their uncertainty
turns name what is unmeasured.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter

from . import thoughts
from .core import fmt_dt, metrics, ranked_gaps, utcnow

ROLES = (
    ("executor", "proposes and carries out reversible work"),
    ("supervisor", "objective third-person evaluation and correction"),
    ("premise-judge", "semantic premise check; can only tighten"),
    ("extractor", "turns chat/meeting text into register items"),
    ("labeler", "weighted labels on items and thoughts"),
    ("predictor", "risk scores and outcome-calibrated weights"),
    ("pmo", "progress, deadlines, escalation, decision queue"),
    ("market-researcher", "always-on market and partnership scanning"),
    ("decision-proxy", "reversible low-risk decisions for the owner"),
    ("evolution-competition", "duplicate proposals compete on evidence"),
    ("data-quality", "duplicates, contamination, skew, missingness"),
    ("reporter", "board report and anonymized aggregate sync"),
)
ROLE_NAMES = tuple(name for name, _ in ROLES)
TURN_PHASES = ("claim", "counterargument", "evidence",
               "premise-check", "decision")
# Phase -> thought type in the thought ledger.
PHASE_THOUGHT = {"claim": "option", "counterargument": "counterargument",
                 "evidence": "evidence", "premise-check": "premise",
                 "decision": "decision", "uncertainty": "uncertainty"}
DISSENT_PHASES = ("counterargument", "uncertainty")
DISSENT_QUOTA = 1.0 / 3.0
NO_EVIDENCE_ROUNDS = 3
# Competition entry (2026-12-12) anti-echo mechanisms:
RED_TEAM_EVERY_TURNS = 5       # a red-team counterargument at least
                               # once per 5 turns, injected if absent
UNANIMITY_TURNS = 3            # 3 consecutive agreeing turns...
UNANIMITY_PENALTY = 0.05       # ...cut conclusion confidence 5%:
                               # unanimity is blind-spot evidence
EXTERNAL_EVIDENCE_MAX_TURNS = 10  # >10 turns with no external
                                  # evidence citation auto-pauses
# Entropy/diversity gate (v1.20, competition import): a round whose
# turns are mostly repeats (low novelty) and near-identical in
# wording (low token diversity) is an echo chamber even if the
# dissent quota is met by phase. First trip forces a dissent turn;
# two consecutive trips open the circuit breaker: the run stops
# and flags that a model switch (different family) is required
# before conversing further on the topic.
NOVELTY_FLOOR = 0.34
DIVERSITY_FLOOR = 0.35
ENTROPY_TRIP_ROUNDS = 2


def _tokens(text):
    return set(re.findall(r"[0-9a-z]+|[^\s\W_]", (text or "").lower(),
                          flags=re.UNICODE))


def round_diversity(texts, seen_hashes):
    """Novelty rate, semantic-diversity proxy, phase entropy.

    novelty: share of turns whose text hash was not seen in earlier
    rounds. diversity: 1 - mean pairwise token Jaccard (unicode
    tokens; a proxy, not embeddings, and labeled as such).
    entropy: normalized Shannon entropy of the token distribution.
    """
    texts = list(texts)
    if not texts:
        return {"novelty_rate": 0.0, "diversity": 0.0, "entropy": 0.0,
                "gate_tripped": True}
    # Distinct hashes not seen before: six copies of one sentence
    # in a round are one novel turn, not six.
    novel = len({_hash(t) for t in texts} - set(seen_hashes))
    token_sets = [_tokens(t) for t in texts]
    sims = []
    for i in range(len(token_sets)):
        for j in range(i + 1, len(token_sets)):
            union = token_sets[i] | token_sets[j]
            sims.append(len(token_sets[i] & token_sets[j]) / len(union)
                        if union else 1.0)
    diversity = 1.0 - (sum(sims) / len(sims) if sims else 0.0)
    counts = Counter()
    for ts in token_sets:
        counts.update(ts)
    total = sum(counts.values())
    entropy = 0.0
    if total and len(counts) > 1:
        entropy = -sum((c / total) * math.log2(c / total)
                       for c in counts.values()) / math.log2(len(counts))
    novelty_rate = novel / len(texts)
    return {"novelty_rate": round(novelty_rate, 4),
            "diversity": round(diversity, 4),
            "entropy": round(entropy, 4),
            "gate_tripped": bool(novelty_rate < NOVELTY_FLOOR
                                 and diversity < DIVERSITY_FLOOR)}


class Participant:
    """Pluggable speaker. family identifies the model family for
    anti-echo checks; local deterministic participants declare
    family 'local-rules' and must not judge their own claims."""

    family = "local-rules"
    trust = 0.7

    def speak(self, role, phase, topic, context):  # pragma: no cover
        raise NotImplementedError


class CallableParticipant(Participant):
    """Wrap an LLM call: fn(role, phase, topic, context) -> dict with
    text and optional confidence/domain_labels/risk_labels."""

    def __init__(self, fn, family, trust=0.7):
        if not family:
            raise ValueError("participant family is required "
                             "(anti-echo independence)")
        self.fn, self.family, self.trust = fn, family, trust

    def speak(self, role, phase, topic, context):
        return self.fn(role, phase, topic, context)


def _hash(text):
    return hashlib.sha256((text or "").strip().lower()
                          .encode("utf-8")).hexdigest()[:16]


class LocalParticipants(Participant):
    """Deterministic $0 participants arguing from register state.
    Evidence is register counts; counterarguments are open gaps and
    past corrections; uncertainty names unmeasured fields. Nothing
    is invented: when the register has no material, the turn says
    so, which is itself the honest signal to stop."""

    family = "local-rules"
    trust = 0.7

    def __init__(self, register, now=None):
        self.reg = register
        self.now = now
        self._gaps = ranked_gaps(register)
        self._corrections = [dict(r) for r in register.conn.execute(
            "SELECT id,detail,applied FROM corrections ORDER BY id")]
        self._premises = register.list_premises()
        self._metrics = metrics(register, now=now)
        self._queue = register.decision_queue(now=now)
        self._used = {"gap": 0, "correction": 0}

    def speak(self, role, phase, topic, context):
        m, rnd = self._metrics, context["round"]
        if phase == "claim":
            gap = self._gaps[0] if self._gaps else None
            text = (f"On '{topic}': act on the top open gap first"
                    + (f" (gap #{gap['id']}, score {gap['score']})"
                       if gap else " (no open gap recorded)")
                    + f"; decision queue {m['decision_queue']}, "
                      f"items {m['items_total']}.")
            return {"text": text, "confidence": 0.6,
                    "domain_labels": ["dialectic", role]}
        if phase == "counterargument":
            # Each round must bring a counterargument not used before;
            # when material runs out the text repeats and the engine
            # detects no-novel-counterargument and stops.
            pool = ([f"Open gap #{g['id']} (score {g['score']}) is "
                     f"unresolved: {g['title']}" for g in self._gaps]
                    + [f"Past correction #{c['id']} shows this failure "
                       f"mode already happened: {c['detail']}"
                       for c in self._corrections])
            idx = context["counter_index"]
            if idx < len(pool):
                text = pool[idx]
            else:
                text = ("No further counterargument material in the "
                        "register; repeating the strongest objection: "
                        + (pool[0] if pool else
                           "no gaps or corrections recorded."))
            return {"text": text, "confidence": 0.75,
                    "domain_labels": ["dialectic", role],
                    "risk_labels": ["echo-chamber"]}
        if phase == "evidence":
            # Evidence changes only when register state differs per
            # round slice; deterministic local evidence is finite, so
            # later rounds repeat and trigger the no-new-evidence stop.
            slices = [
                f"Register: {m['items_total']} items, decision queue "
                f"{m['decision_queue']}, needs-confirmation "
                f"{m['needs_confirmation']}, corrections "
                f"{m['corrections_logged']}.",
                f"Open gaps {len(self._gaps)}; top gap score "
                f"{self._gaps[0]['score'] if self._gaps else 'none'}; "
                f"stale-7d {m['stale_7d']}, blocked {m['blocked']}.",
                f"Decision queue age unmeasured for "
                f"{m['decision_queue_age_unmeasured']} items; "
                f"conflicts open {m['conflicts_open']}.",
            ]
            text = slices[rnd - 1] if rnd - 1 < len(slices) else slices[-1]
            return {"text": text, "confidence": 0.85,
                    "evidence_independence": "register-counts",
                    "domain_labels": ["dialectic", role]}
        if phase == "premise-check":
            names = ", ".join(p["subject"] for p in self._premises[:5])
            text = (f"Premises in force: {len(self._premises)}"
                    + (f" ({names})" if names else
                       " (ledger empty: nothing to check against)")
                    + ". Keyword gate is a tripwire, not semantic proof.")
            return {"text": text, "confidence": 0.8,
                    "domain_labels": ["dialectic", role, "premise"]}
        if phase == "uncertainty":
            text = (f"Unmeasured: decision-queue age basis unknown for "
                    f"{m['decision_queue_age_unmeasured']} items; "
                    f"real-chat extraction precision unmeasured; "
                    f"prediction foresight unproven until logged "
                    f"predictions meet outcomes.")
            return {"text": text, "confidence": 0.7,
                    "domain_labels": ["dialectic", role],
                    "risk_labels": ["unmeasured"]}
        # decision phase: conclusion evolves only while novel
        # counterarguments arrive; otherwise identical text freezes.
        novel = context["novel_counterarguments"]
        text = (f"Conclusion on '{topic}': proceed inside standing "
                f"stops, top gap first, dissent recorded; "
                f"novel counterarguments so far {novel}; "
                f"premises checked {len(self._premises)}.")
        return {"text": text, "confidence": 0.65,
                "domain_labels": ["dialectic", role]}


def _premise_fates(register, conclusion_text):
    """Every premise gets a fate. Keyword gate hit -> fallen (the
    conclusion as worded violates it); premises with keywords that
    do not hit -> survived this check; keywordless premises cannot
    be machine-checked -> undecided. Semantic fate needs the judge
    role with a live different-family model; undecided is honest."""
    violations = {v["id"] for v in register.check_premises(conclusion_text)}
    fates = []
    for p in register.list_premises():
        if p["id"] in violations:
            fate = "fallen"
        elif (p["keywords"] or "").strip():
            fate = "survived"
        else:
            fate = "undecided"
        fates.append({"premise_id": p["id"], "subject": p["subject"],
                      "fate": fate})
    return fates


def converse(register, topic, rounds=6, max_thoughts=120,
             participants=None, executor_family="local-rules",
             judge_family=None, now=None, item_id=None,
             value_if_change=1.0, round_cost=0.01):
    """Run structured dialectic rounds on a topic.

    participants: optional dict role -> Participant; roles not given
    use LocalParticipants. judge_family defaults to the premise-judge
    participant's family. Refuses same-family judge/executor.
    Returns anonymizable summary plus private turn detail."""
    now = now or utcnow()
    if rounds < 1 or max_thoughts < 5:
        raise ValueError("rounds>=1 and max_thoughts>=5 required")
    local = LocalParticipants(register, now=now)
    participants = participants or {}
    model_roles = sorted(r for r, p in participants.items()
                         if not isinstance(p, LocalParticipants))
    template_mode = not model_roles
    judge = participants.get("premise-judge", local)
    # Local premise check is the keyword gate, a different mechanism
    # from local claim generation; declare it as its own family so
    # the anti-echo check measures mechanism independence honestly.
    judge_family = judge_family or (
        "keyword-gate" if judge is local
        else getattr(judge, "family", None))
    if not judge_family:
        raise ValueError("premise-judge family unknown: independence "
                         "unproven, refusing to converse")
    if executor_family and judge_family == executor_family:
        raise ValueError(
            f"premise-judge family '{judge_family}' equals executor "
            "family: same-family conversation is an echo chamber; "
            "use a different model family for the judge role")

    # Role rotation: claim by executor, counter by supervisor /
    # evolution-competition alternating, evidence by data-quality /
    # extractor, premise-check by premise-judge, uncertainty by
    # predictor, decision by decision-proxy. Remaining roles speak
    # in later rounds so all 12 appear across a full run.
    rotation = [
        ("claim", "executor"), ("counterargument", "supervisor"),
        ("evidence", "data-quality"), ("premise-check", "premise-judge"),
        ("uncertainty", "predictor"), ("decision", "decision-proxy"),
        ("claim", "pmo"), ("counterargument", "evolution-competition"),
        ("evidence", "extractor"), ("premise-check", "premise-judge"),
        ("uncertainty", "labeler"), ("evidence", "reporter"),
        ("claim", "market-researcher"),
        ("counterargument", "supervisor"),
        ("evidence", "predictor"), ("premise-check", "premise-judge"),
        ("uncertainty", "data-quality"), ("decision", "decision-proxy"),
    ]
    session = _hash(f"{topic}|{fmt_dt(now)}")
    turns, seen_counter, seen_evidence = [], set(), set()
    seen_turn_hashes = set()
    diversity_rounds = []
    entropy_trip_streak = 0
    model_switch_required = False
    novel_counter_total = 0
    no_evidence_streak = 0
    last_conclusion_hash = None
    stop_reason = "budget-rounds"
    thoughts_added = 0
    dissent_forced_rounds = 0
    conclusion = ""
    last_red_team_turn = 0
    red_team_turns = 0
    red_team_forced = 0
    echo_chamber_flag = False
    agree_streak = 0
    unanimity_penalties = 0
    confidence_factor = 1.0
    turns_since_external = 0
    external_evidence_turns = 0
    stop_now = False

    # Blind initial opinions: recorded before any role sees another
    # turn, so anchoring on the first speaker is measurable later.
    blind_opinions = []
    for role in ("executor", "supervisor", "evolution-competition"):
        if thoughts_added >= max_thoughts:
            break
        speaker = participants.get(role, local)
        turn = speaker.speak(role, "claim", topic,
                             {"round": 0, "session": session,
                              "counter_index": 0,
                              "novel_counterarguments": 0,
                              "turns_so_far": 0, "blind": True})
        text = str(turn["text"]).strip()
        tid, created = thoughts.add_thought(
            register, "option", text, source=role,
            source_trust=getattr(speaker, "trust", 0.7),
            confidence=float(turn.get("confidence", 0.6)),
            item_id=item_id,
            domain_labels=list(turn.get("domain_labels",
                                        ["dialectic", role]))
            + ["blind-initial-opinion"],
            risk_labels=list(turn.get("risk_labels", [])),
            source_ref=f"dialectic:{session}:blind:{role}",
            meta={"session": session, "round": 0,
                  "phase": "blind-opinion", "role": role,
                  "topic": topic, "blind": True}, now=now)
        thoughts_added += int(created)
        blind_opinions.append({"role": role, "thought_id": tid,
                               "created": created, "text": text})
    round_evi = []
    round_products = []
    evidence_tags = []

    for rnd in range(1, rounds + 1):
        round_turns = []
        novel_this_round = 0
        new_evidence = False
        plan = rotation[(rnd - 1) * 6:(rnd - 1) * 6 + 6] or rotation[:6]
        for phase, role in plan:
            if thoughts_added >= max_thoughts:
                stop_reason = "budget-thoughts"
                break
            speaker = participants.get(role, local)
            context = {"round": rnd, "session": session,
                       "counter_index": len(seen_counter),
                       "novel_counterarguments": novel_counter_total,
                       "turns_so_far": len(turns)}
            turn = speaker.speak(role, phase, topic, context)
            text = str(turn["text"]).strip()
            if phase == "counterargument":
                if _hash(text) not in seen_counter:
                    seen_counter.add(_hash(text))
                    novel_this_round += 1
                    novel_counter_total += 1
            if phase == "evidence" and _hash(text) not in seen_evidence:
                seen_evidence.add(_hash(text))
                new_evidence = True
            independence = None
            if phase == "evidence":
                independence = str(turn.get(
                    "evidence_independence")
                    or getattr(speaker, "family", "unknown"))
                evidence_tags.append(independence)
            if phase == "decision":
                conclusion = text
            tid, created = thoughts.add_thought(
                register, PHASE_THOUGHT[phase], text,
                source=role, source_trust=getattr(speaker, "trust", 0.7),
                confidence=float(turn.get("confidence", 0.6)),
                item_id=item_id,
                domain_labels=list(turn.get("domain_labels",
                                            ["dialectic", role])),
                risk_labels=list(turn.get("risk_labels", [])),
                source_ref=f"dialectic:{session}:r{rnd}:{phase}:{role}",
                meta={"session": session, "round": rnd, "phase": phase,
                      "role": role, "topic": topic,
                      "evidence_independence": independence},
                now=now)
            thoughts_added += int(created)
            entry = {"round": rnd, "phase": phase, "role": role,
                     "thought_id": tid, "created": created,
                     "evidence_independence": independence,
                     "text": text}
            turns.append(entry)
            round_turns.append(entry)
            # Anti-echo tracking (competition entry): stance,
            # external evidence, red-team cadence.
            stance = str(turn.get("stance") or (
                "dissent" if phase in DISSENT_PHASES else
                "agree" if phase in ("claim", "decision") else
                "neutral")).lower()
            entry["stance"] = stance
            if stance == "agree":
                agree_streak += 1
                if agree_streak >= UNANIMITY_TURNS:
                    unanimity_penalties += 1
                    confidence_factor *= (1.0 - UNANIMITY_PENALTY)
                    agree_streak = 0
            elif stance == "dissent":
                agree_streak = 0
            if turn.get("external_evidence") or turn.get("external_url"):
                external_evidence_turns += 1
                turns_since_external = 0
                entry["external_evidence"] = True
            else:
                turns_since_external += 1
            if phase == "counterargument" and role in (
                    "supervisor", "evolution-competition"):
                entry["red_team"] = True
                red_team_turns += 1
                last_red_team_turn = len(turns)
                if "no counterargument" in text.lower():
                    echo_chamber_flag = True
            if turns_since_external > EXTERNAL_EVIDENCE_MAX_TURNS:
                stop_reason = "no-external-evidence-10-turns"
                stop_now = True
                break
            if len(turns) - last_red_team_turn >= RED_TEAM_EVERY_TURNS \
                    and thoughts_added < max_thoughts:
                # Red-team quota: inject a counterargument turn.
                rt_speaker = participants.get("supervisor", local)
                rt_context = {"round": rnd, "session": session,
                              "counter_index": len(seen_counter),
                              "novel_counterarguments":
                                  novel_counter_total,
                              "turns_so_far": len(turns),
                              "red_team": True}
                rt = rt_speaker.speak("supervisor", "counterargument",
                                      topic, rt_context)
                rt_text = str(rt["text"]).strip()
                if "no counterargument" in rt_text.lower():
                    echo_chamber_flag = True
                if _hash(rt_text) not in seen_counter:
                    seen_counter.add(_hash(rt_text))
                    novel_this_round += 1
                    novel_counter_total += 1
                rt_id, rt_created = thoughts.add_thought(
                    register, "counterargument", rt_text,
                    source="supervisor",
                    source_trust=getattr(rt_speaker, "trust", 0.85),
                    confidence=float(rt.get("confidence", 0.75)),
                    item_id=item_id,
                    domain_labels=["dialectic", "supervisor",
                                   "red-team"],
                    risk_labels=["echo-chamber"],
                    source_ref=f"dialectic:{session}:r{rnd}:red-team:"
                               f"{len(turns)}",
                    meta={"session": session, "round": rnd,
                          "phase": "counterargument",
                          "role": "supervisor", "topic": topic,
                          "red_team": True, "quota_forced": True},
                    now=now)
                thoughts_added += int(rt_created)
                rt_entry = {"round": rnd, "phase": "counterargument",
                            "role": "supervisor", "thought_id": rt_id,
                            "created": rt_created, "text": rt_text,
                            "stance": "dissent", "red_team": True}
                turns.append(rt_entry)
                round_turns.append(rt_entry)
                red_team_turns += 1
                red_team_forced += 1
                last_red_team_turn = len(turns)
                agree_streak = 0
                turns_since_external += 1
                if turns_since_external > EXTERNAL_EVIDENCE_MAX_TURNS:
                    stop_reason = "no-external-evidence-10-turns"
                    stop_now = True
                    break
        # Dissent quota: >=1/3 counterargument/uncertainty turns.
        dissent = sum(1 for t in round_turns
                      if t["phase"] in DISSENT_PHASES)
        if round_turns and dissent / len(round_turns) < DISSENT_QUOTA:
            dissent_forced_rounds += 1
            text = (f"Dissent quota forced in round {rnd}: only "
                    f"{dissent}/{len(round_turns)} dissent turns; "
                    f"agreement without counterargument is not "
                    f"evidence. Strongest open objection stands "
                    f"unresolved until evidence answers it.")
            tid, created = thoughts.add_thought(
                register, "counterargument", text, source="supervisor",
                source_trust=0.85, confidence=0.8, item_id=item_id,
                domain_labels=["dialectic", "supervisor"],
                risk_labels=["echo-chamber"],
                source_ref=f"dialectic:{session}:r{rnd}:quota",
                meta={"session": session, "round": rnd,
                      "phase": "counterargument", "role": "supervisor",
                      "topic": topic, "quota_forced": True}, now=now)
            thoughts_added += int(created)
            turns.append({"round": rnd, "phase": "counterargument",
                          "role": "supervisor", "thought_id": tid,
                          "created": created, "text": text})
            novel_this_round += int(created)
        # Entropy/diversity gate over this round's planned turns
        # (quota-forced dissent excluded: remedy, not signal).
        div = round_diversity([t["text"] for t in round_turns],
                              seen_turn_hashes)
        seen_turn_hashes.update(_hash(t["text"]) for t in round_turns)
        div["round"] = rnd
        diversity_rounds.append(div)
        if div["gate_tripped"]:
            entropy_trip_streak += 1
            text = (f"Entropy gate tripped in round {rnd}: novelty "
                    f"{div['novelty_rate']}, diversity "
                    f"{div['diversity']}. Turns are repeating; "
                    "agreement here is echo, not evidence. A "
                    "different-family dissent is required.")
            tid, created = thoughts.add_thought(
                register, "counterargument", text, source="supervisor",
                source_trust=0.85, confidence=0.8, item_id=item_id,
                domain_labels=["dialectic", "supervisor"],
                risk_labels=["echo-chamber"],
                source_ref=f"dialectic:{session}:r{rnd}:entropy",
                meta={"session": session, "round": rnd,
                      "phase": "counterargument", "role": "supervisor",
                      "topic": topic, "entropy_gate": div}, now=now)
            thoughts_added += int(created)
            turns.append({"round": rnd, "phase": "counterargument",
                          "role": "supervisor", "thought_id": tid,
                          "created": created, "text": text})
            if entropy_trip_streak >= ENTROPY_TRIP_ROUNDS:
                model_switch_required = True
                stop_reason = "entropy-circuit-breaker"
                break
        else:
            entropy_trip_streak = 0
        if stop_now:
            break
        no_evidence_streak = 0 if new_evidence else no_evidence_streak + 1
        conclusion_hash = _hash(conclusion)
        # ATLAS EVI stopping + round product requirement.
        from .atlas import evi_decision, validate_round_product
        p_change = (0.5 if novel_this_round and new_evidence else
                    0.25 if novel_this_round or new_evidence else 0.02)
        evi = evi_decision(p_change, value_if_change, round_cost)
        evi["round"] = rnd
        round_evi.append(evi)
        product = validate_round_product({
            "artifact": conclusion if conclusion_hash != last_conclusion_hash else "",
            "test": "premise-check" if any(
                t["phase"] == "premise-check" for t in round_turns) else "",
            "counterexample": "novel counterargument" if novel_this_round else "",
            "stop_decision": ""})
        product["round"] = rnd
        round_products.append(product)
        if stop_reason != "budget-thoughts" and rnd < rounds \
                and not evi["continue"]:
            stop_reason = "evi-below-cost"
            break
        if stop_reason != "budget-thoughts" and not product["valid"]:
            stop_reason = "no-round-product"
            break
        if stop_reason == "budget-thoughts":
            break
        if rnd >= 2 and novel_this_round == 0 and \
                conclusion_hash == last_conclusion_hash:
            stop_reason = "counterarguments-stopped-changing-content"
            break
        if no_evidence_streak >= NO_EVIDENCE_ROUNDS:
            stop_reason = "no-new-evidence-3-rounds"
            break
        last_conclusion_hash = conclusion_hash
    else:
        rnd = rounds

    minority_opinions = [
        {"round": t["round"], "phase": t["phase"], "role": t["role"],
         "thought_id": t["thought_id"], "text": t["text"]}
        for t in turns if t["phase"] in DISSENT_PHASES]
    fates = _premise_fates(register, conclusion)
    # Outcome backtest link: freeze-time prediction backtest state.
    try:
        from .core import prediction_backtest
        backtest = prediction_backtest(register, now=now)
        backtest_link = {k: backtest.get(k) for k in
                         ("predictions_logged", "scored_items",
                          "excluded_hindsight_or_unknown",
                          "precision", "recall")
                         if k in backtest}
    except Exception as exc:  # predictions table may not exist yet
        backtest_link = {"unavailable": type(exc).__name__}
    frozen_text = (f"Frozen conclusion on '{topic}' after {rnd} "
                   f"round(s), stop={stop_reason}: {conclusion} "
                   f"Premise fates: "
                   + (", ".join(f"{f['subject']}={f['fate']}"
                                for f in fates) or "no premises")
                   + f". Minority opinions preserved: "
                     f"{len(minority_opinions)} (thought ids "
                     f"{[m['thought_id'] for m in minority_opinions]}). "
                     f"Blind initial opinions: {len(blind_opinions)}. "
                     f"Independent evidence sources: "
                     f"{len(set(evidence_tags))}."
                   + f" Backtest at freeze: "
                     f"{json.dumps(backtest_link, sort_keys=True)}.")
    frozen_id, frozen_created = thoughts.add_thought(
        register, "decision", frozen_text, source="decision-proxy",
        source_trust=0.8, confidence=round(0.7 * confidence_factor, 4),
        item_id=item_id,
        domain_labels=["dialectic", "reporter", "frozen-conclusion"],
        risk_labels=["unmeasured"] if any(
            f["fate"] == "undecided" for f in fates) else [],
        source_ref=f"dialectic:{session}:frozen",
        meta={"session": session, "topic": topic, "stop_reason": stop_reason,
              "rounds": rnd, "premise_fates": fates,
              "backtest_link": backtest_link}, now=now)
    thoughts_added += int(frozen_created)
    register.audit("dialectic-converse",
                   f"topic '{topic}' rounds={rnd} stop={stop_reason} "
                   f"thoughts+{thoughts_added}", now, reversible=True)
    roles_spoken = sorted({t["role"] for t in turns})
    return {
        "mode": ("template-non-intelligent" if template_mode
                 else "model-participants"),
        "intelligent": not template_mode,
        "opinions_claim_allowed": not template_mode,
        "model_backed_roles": model_roles,
        "template_warning": (
            "deterministic templates rephrasing register counts; "
            "not twelve opinions, not deliberation"
            if template_mode else ""),
        "topic": topic, "session": session, "rounds_run": rnd,
        "stop_reason": stop_reason, "turns": len(turns),
        "thoughts_added": thoughts_added,
        "roles_total": len(ROLES), "roles_spoken": roles_spoken,
        "dissent_turns": sum(1 for t in turns
                             if t["phase"] in DISSENT_PHASES),
        "dissent_quota_forced_rounds": dissent_forced_rounds,
        "novel_counterarguments": novel_counter_total,
        "conclusion": conclusion, "frozen_thought_id": frozen_id,
        "blind_opinions": blind_opinions,
        "minority_opinions": minority_opinions,
        "evidence_independence_tags": evidence_tags,
        "independent_evidence_sources": len(set(evidence_tags)),
        "round_evi": round_evi, "round_products": round_products,
        "diversity_rounds": diversity_rounds,
        "model_switch_required": model_switch_required,
        "red_team_turns": red_team_turns,
        "red_team_forced": red_team_forced,
        "echo_chamber_flag": echo_chamber_flag,
        "unanimity_penalties": unanimity_penalties,
        "confidence_factor": round(confidence_factor, 4),
        "external_evidence_turns": external_evidence_turns,
        "turns_since_external_evidence": turns_since_external,
        "premise_fates": fates, "backtest_link": backtest_link,
        "turn_detail": turns,
    }


def converse_aggregate(result):
    """Anonymized counts only: no topic text, no turn text, no
    premise subjects. Safe for public metrics."""
    fates = {}
    for f in result["premise_fates"]:
        fates[f["fate"]] = fates.get(f["fate"], 0) + 1
    return {
        "mode": result.get("mode", "unknown"),
        "intelligent": result.get("intelligent", False),
        "opinions_claim_allowed":
            result.get("opinions_claim_allowed", False),
        "model_backed_roles": result.get("model_backed_roles", []),
        "rounds_run": result["rounds_run"],
        "stop_reason": result["stop_reason"],
        "turns": result["turns"],
        "thoughts_added": result["thoughts_added"],
        "roles_total": result["roles_total"],
        "roles_spoken": len(result["roles_spoken"]),
        "dissent_turns": result["dissent_turns"],
        "dissent_quota_forced_rounds":
            result["dissent_quota_forced_rounds"],
        "novel_counterarguments": result["novel_counterarguments"],
        "blind_opinions": len(result.get("blind_opinions", [])),
        "minority_opinions_preserved":
            len(result.get("minority_opinions", [])),
        "independent_evidence_sources":
            result.get("independent_evidence_sources", 0),
        "evidence_turns": len(result.get("evidence_independence_tags", [])),
        "rounds_with_product": sum(
            1 for p in result.get("round_products", []) if p["valid"]),
        "evi_last": (result["round_evi"][-1]["evi"]
                     if result.get("round_evi") else None),
        "diversity_rounds": result.get("diversity_rounds", []),
        "entropy_gate_trips": sum(
            1 for d in result.get("diversity_rounds", [])
            if d["gate_tripped"]),
        "model_switch_required": bool(
            result.get("model_switch_required")),
        "red_team_turns": result.get("red_team_turns", 0),
        "red_team_forced": result.get("red_team_forced", 0),
        "echo_chamber_flag": bool(result.get("echo_chamber_flag")),
        "unanimity_penalties": result.get("unanimity_penalties", 0),
        "confidence_factor": result.get("confidence_factor", 1.0),
        "external_evidence_turns":
            result.get("external_evidence_turns", 0),
        "premise_fates": fates,
        "backtest_link": result["backtest_link"],
    }
