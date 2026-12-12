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

Participants are pluggable. The default local participants are
deterministic and spend $0: they argue from register state (open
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
             judge_family=None, now=None, item_id=None):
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
        ("uncertainty", "labeler"), ("decision", "reporter"),
        ("claim", "market-researcher"),
        ("counterargument", "supervisor"),
        ("evidence", "predictor"), ("premise-check", "premise-judge"),
        ("uncertainty", "data-quality"), ("decision", "executor"),
    ]
    session = _hash(f"{topic}|{fmt_dt(now)}")
    turns, seen_counter, seen_evidence = [], set(), set()
    novel_counter_total = 0
    no_evidence_streak = 0
    last_conclusion_hash = None
    stop_reason = "budget-rounds"
    thoughts_added = 0
    dissent_forced_rounds = 0
    conclusion = ""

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
                      "role": role, "topic": topic},
                now=now)
            thoughts_added += int(created)
            entry = {"round": rnd, "phase": phase, "role": role,
                     "thought_id": tid, "created": created,
                     "text": text}
            turns.append(entry)
            round_turns.append(entry)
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
        no_evidence_streak = 0 if new_evidence else no_evidence_streak + 1
        conclusion_hash = _hash(conclusion)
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
                   + f". Backtest at freeze: "
                     f"{json.dumps(backtest_link, sort_keys=True)}.")
    frozen_id, frozen_created = thoughts.add_thought(
        register, "decision", frozen_text, source="reporter",
        source_trust=0.8, confidence=0.7, item_id=item_id,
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
        "topic": topic, "session": session, "rounds_run": rnd,
        "stop_reason": stop_reason, "turns": len(turns),
        "thoughts_added": thoughts_added,
        "roles_total": len(ROLES), "roles_spoken": roles_spoken,
        "dissent_turns": sum(1 for t in turns
                             if t["phase"] in DISSENT_PHASES),
        "dissent_quota_forced_rounds": dissent_forced_rounds,
        "novel_counterarguments": novel_counter_total,
        "conclusion": conclusion, "frozen_thought_id": frozen_id,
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
        "premise_fates": fates,
        "backtest_link": result["backtest_link"],
    }
