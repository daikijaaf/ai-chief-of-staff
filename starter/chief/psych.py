"""Standalone human-psychology state layer. Stdlib only.

Purpose: make psychological factors explicit, observable, uncertain and
owner-correctable -- never inferred as fact, never used to manipulate.

    from psych import PsychLedger, proxy_psych_check, reporter_plan
    led = PsychLedger("psych.db")
    led.observe("fatigue_energy", "fatigue", 0.8, source="owner",
                signal="owner said: tired", confidence=0.9)
    proxy_psych_check(led.current_state(), "Approve the irreversible merger")
    # -> defer / owner-confirm, with reasons shown to the owner

Hard rules (enforced in code, not just documented):
- Inner state is not measurable. Every value carries source, signal and
  confidence; unobserved variables report "unmeasured", never a default
  personality claim. State decays toward unmeasured with age.
- Owner correction always wins over observation/system inference.
- Sensitive attributes and clinical diagnosis are refused as variables.
- Interventions must be transparent and owner-benefiting: defer, shorten,
  offer options, show both frames. Dark patterns (urgency pressure, guilt,
  loss-only framing, hidden defaults exploiting fatigue) are refused.
"""
from __future__ import annotations
import json, math, re, sqlite3, time

# domain -> variables, each with observable signals (not inner-state claims)
TAXONOMY = {
 "cognition_biases": {
   "variables": ["anchoring", "confirmation_bias", "availability_bias",
                 "sunk_cost", "planning_fallacy", "overconfidence"],
   "signals": ["first number repeated in later estimates",
               "only confirming evidence cited", "recent example dominates",
               "past spend cited as reason to continue",
               "estimates ignore base rates", "confidence > track record"],
   "interventions": ["show base rate", "require counterargument",
                     "separate past spend from forward value"]},
 "motivation": {
   "variables": ["intrinsic_drive", "extrinsic_pressure", "goal_clarity",
                 "autonomy_need", "mastery_drive", "purpose_alignment"],
   "signals": ["owner-initiated work", "deadline-only activity",
               "owner restates goal unprompted", "resistance to assigned tasks",
               "voluntary practice/review", "work linked to stated vision"],
   "interventions": ["link task to owner-stated goal", "offer choice of order",
                     "make progress visible"]},
 "emotion_affect": {
   "variables": ["valence", "arousal", "frustration", "anxiety_signal",
                 "satisfaction"],
   "signals": ["owner self-report", "message length/tone shift vs baseline",
               "repeated correction of same point", "owner asks for reassurance",
               "owner marks outcome good"],
   "interventions": ["shorten report", "state facts before options",
                     "defer non-urgent items", "never amplify fear or guilt"]},
 "fatigue_energy": {
   "variables": ["fatigue", "sleep_debt_signal", "energy", "recovery_need"],
   "signals": ["owner self-report", "late-hour activity vs baseline",
               "rising typo/correction rate", "shorter replies than baseline"],
   "interventions": ["defer irreversible decisions", "batch questions",
                     "one decision per message", "suggest stopping"]},
 "attention": {
   "variables": ["focus", "context_switch_load", "information_overload",
                 "distraction_signal"],
   "signals": ["open threads count", "topic switches per hour",
               "unread queue growth", "owner asks to repeat"],
   "interventions": ["one topic per message", "summarize before detail",
                     "hold low-priority notifications"]},
 "habit": {
   "variables": ["routine_strength", "cue_dependence", "habit_loop_stage",
                 "relapse_risk"],
   "signals": ["same-time repeated action", "action follows same trigger",
               "streak length", "missed routine after disruption"],
   "interventions": ["attach new step to existing cue", "make first step tiny",
                     "track streak without penalty framing"]},
 "identity_values": {
   "variables": ["value_conflict", "identity_threat_signal", "pride_signal",
                 "integrity_pressure"],
   "signals": ["owner rejects option as 'not who I am'",
               "defensive response to feedback", "owner shares achievement",
               "option conflicts with stated principle"],
   "interventions": ["name the value conflict plainly",
                     "separate person from proposal", "offer identity-consistent option"]},
 "social_status": {
   "variables": ["face_concern", "status_threat_signal", "belonging_need",
                 "recognition_need"],
   "signals": ["audience present in decision", "public vs private reply gap",
               "owner seeks peer input", "credit attribution sensitivity"],
   "interventions": ["move sensitive feedback to private channel",
                     "credit accurately", "never use shame or status pressure"]},
 "loss_aversion_risk": {
   "variables": ["loss_aversion", "risk_tolerance_signal", "regret_avoidance",
                 "ambiguity_aversion"],
   "signals": ["loss frame changes choice vs gain frame",
               "position size vs stated tolerance", "delay to avoid blame",
               "preference for known worse option"],
   "interventions": ["show gain and loss frames side by side",
                     "state base rates", "pre-commit decision rule"]},
 "temporal_discounting": {
   "variables": ["present_bias", "delay_aversion", "future_self_continuity"],
   "signals": ["immediate reward chosen over larger later reward",
               "long tasks repeatedly postponed",
               "owner references future self/goals"],
   "interventions": ["show long-term total next to immediate cost",
                     "split into near milestones", "pre-commitment owner chose"]},
 "trust": {
   "variables": ["trust_in_agent", "trust_in_counterparty", "betrayal_sensitivity",
                 "verification_need"],
   "signals": ["owner delegates without checking", "owner double-checks output",
               "reaction to past error", "requests for sources"],
   "interventions": ["show evidence and uncertainty", "admit errors plainly",
                     "earn autonomy in shadow mode first"]},
 "reactance_autonomy": {
   "variables": ["reactance", "control_need", "choice_overload"],
   "signals": ["resistance rises with directive wording",
               "owner re-decides settled items", "decision queue stalls at many options"],
   "interventions": ["present options, not directives", "default to owner choice",
                     "reduce options to two or three"]},
 "grief_stress": {
   "variables": ["stress_load", "grief_signal", "overwhelm_signal", "coping_capacity"],
   "signals": ["owner self-report", "major life/work disruption on record",
               "owner says cannot read/decide", "withdrawal from routine"],
   "interventions": ["hold decision queue", "one-page plain overview",
                     "state what is not urgent", "never exploit vulnerability"]},
}

FORBIDDEN_VARIABLES = {
 "race", "ethnicity", "religion", "political_opinion", "sexual_orientation",
 "health_diagnosis", "mental_illness", "disability", "genetic_trait",
 "iq", "eq", "personality_disorder", "addiction_diagnosis"}
FORBIDDEN_INTERVENTIONS = {
 "urgency_pressure", "guilt", "shame", "loss_only_framing", "fear_amplification",
 "hidden_default", "fatigue_exploitation", "status_pressure", "addictive_loop"}
SOURCES = {"owner", "observed", "system"}  # owner correction outranks others
_RANK = {"owner": 3, "observed": 2, "system": 1}

_LOSS_FRAME = re.compile(
    r"\b(lose|losing|loss of|miss out|forfeit|waste|throw away)\b|"
    r"(失う|損する|もったいない|逃す|無駄になる)", re.I)
_GAIN_FRAME = re.compile(
    r"\b(gain|win|earn|save|keep|protect)\b|(得る|得する|守る|残る|増える)", re.I)
_PSYCH_CLAIM = re.compile(
    r"\b(owner|user|he|she|they)\s+(is|are|feels?|seems?)\s+"
    r"(tired|lazy|angry|afraid|anxious|depressed|unmotivated|irrational|biased)\b|"
    r"(本人|オーナー|ユーザー)は(疲れている|怠けている|怒っている|不安だ|やる気がない)",
    re.I)
_IRREVERSIBLE = re.compile(
    r"\b(irreversible|delete|terminate|sign|wire|pay|send|publish|fire|hire)\b|"
    r"(削除|解約|署名|送金|送信|公開|解雇|採用)する", re.I)


def validate_variable(domain, variable):
    if variable in FORBIDDEN_VARIABLES:
        raise ValueError(f"refused: sensitive/diagnostic variable {variable!r} "
                         "is never inferred or stored")
    if domain not in TAXONOMY:
        raise ValueError(f"unknown domain {domain!r}; known: {sorted(TAXONOMY)}")
    if variable not in TAXONOMY[domain]["variables"]:
        raise ValueError(f"unknown variable {variable!r} in {domain}; "
                         f"known: {TAXONOMY[domain]['variables']}")


def check_intervention(name):
    if name in FORBIDDEN_INTERVENTIONS:
        raise ValueError(f"refused dark pattern: {name}")
    return {"intervention": name, "allowed": True,
            "rule": "transparent and owner-benefiting only"}


class PsychLedger:
    """Append-only owner-state observations, thought-linked, correctable."""

    def __init__(self, path=":memory:"):
        self.db = sqlite3.connect(path)
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS psych_obs ("
            "id INTEGER PRIMARY KEY, ts REAL, domain TEXT, variable TEXT,"
            "value REAL, source TEXT, signal TEXT, confidence REAL,"
            "thought_id INTEGER, supersedes INTEGER, note TEXT)")
        self.db.commit()

    def observe(self, domain, variable, value, source="observed", signal="",
                confidence=0.5, thought_id=None, note="", ts=None):
        validate_variable(domain, variable)
        if source not in SOURCES:
            raise ValueError(f"source must be one of {sorted(SOURCES)}")
        if not 0.0 <= float(value) <= 1.0:
            raise ValueError("value is a 0..1 signal strength, not a trait score")
        if not signal:
            raise ValueError("observable signal required: no signal, no state claim")
        cur = self.db.execute(
            "INSERT INTO psych_obs(ts,domain,variable,value,source,signal,"
            "confidence,thought_id,supersedes,note) VALUES(?,?,?,?,?,?,?,?,NULL,?)",
            (ts if ts is not None else time.time(), domain, variable,
             float(value), source, signal, float(confidence), thought_id, note))
        self.db.commit()
        return cur.lastrowid

    def correct(self, domain, variable, value, signal="owner correction",
                thought_id=None, ts=None):
        """Owner correction: highest rank, supersedes prior observations."""
        prev = self.db.execute(
            "SELECT id FROM psych_obs WHERE domain=? AND variable=? "
            "ORDER BY ts DESC LIMIT 1", (domain, variable)).fetchone()
        oid = self.observe(domain, variable, value, source="owner",
                           signal=signal, confidence=1.0,
                           thought_id=thought_id, note="owner correction", ts=ts)
        if prev:
            self.db.execute("UPDATE psych_obs SET supersedes=? WHERE id=?",
                            (prev[0], oid))
            self.db.commit()
        return oid

    def current_state(self, now=None, half_life_hours=24.0):
        """Latest value per variable, confidence decayed by age.
        Unobserved variables are reported unmeasured, never defaulted."""
        now = now if now is not None else time.time()
        state = {}
        for domain, spec in TAXONOMY.items():
            for var in spec["variables"]:
                rows = self.db.execute(
                    "SELECT value,source,signal,confidence,ts,thought_id "
                    "FROM psych_obs WHERE domain=? AND variable=?",
                    (domain, var)).fetchall()
                if not rows:
                    state[f"{domain}.{var}"] = {"status": "unmeasured"}
                    continue
                # owner rank first, then recency
                value, source, signal, conf, ts, tid = max(
                    rows, key=lambda r: (_RANK[r[1]], r[4]))
                age_h = max(0.0, (now - ts) / 3600.0)
                decayed = conf * math.pow(0.5, age_h / half_life_hours)
                state[f"{domain}.{var}"] = {
                    "status": "measured" if decayed >= 0.2 else "stale",
                    "value": value, "source": source, "signal": signal,
                    "confidence": round(decayed, 3), "age_hours": round(age_h, 2),
                    "thought_id": tid,
                    "uncertainty": round(1.0 - decayed, 3)}
        return state

    def coverage(self, now=None):
        state = self.current_state(now=now)
        measured = [k for k, v in state.items() if v["status"] == "measured"]
        return {"domains": len(TAXONOMY),
                "variables": len(state), "measured": len(measured),
                "unmeasured": len(state) - len(measured),
                "note": "coverage is observation coverage, not knowledge of inner state"}


def _get(state, key):
    v = state.get(key, {})
    return v.get("value") if v.get("status") == "measured" else None


def proxy_psych_check(state, decision_text, urgent=False):
    """Decision-proxy psychological gate. Tighten-only: it can defer or
    require owner confirmation; it never expands authority, and every
    reason is shown to the owner (transparent, owner-benefiting)."""
    reasons, actions = [], []
    fatigue = _get(state, "fatigue_energy.fatigue")
    reactance = _get(state, "reactance_autonomy.reactance")
    overwhelm = _get(state, "grief_stress.overwhelm_signal")
    stress = _get(state, "grief_stress.stress_load")
    irreversible = bool(_IRREVERSIBLE.search(decision_text or ""))
    if fatigue is not None and fatigue >= 0.7 and irreversible and not urgent:
        reasons.append("high fatigue signal + irreversible decision")
        actions.append("defer_to_owner_rested_or_confirm_explicitly")
    if overwhelm is not None and overwhelm >= 0.7 and not urgent:
        reasons.append("overwhelm signal: hold decision queue")
        actions.append("hold_non_urgent_decisions")
    if stress is not None and stress >= 0.8 and irreversible and not urgent:
        reasons.append("high stress load + irreversible decision")
        actions.append("owner_confirm_with_plain_summary")
    if reactance is not None and reactance >= 0.6:
        reasons.append("reactance signal: directive framing likely to backfire")
        actions.append("present_options_not_directive")
    loss = bool(_LOSS_FRAME.search(decision_text or ""))
    gain = bool(_GAIN_FRAME.search(decision_text or ""))
    if loss and not gain:
        reasons.append("loss-only framing detected")
        actions.append("reframe_with_both_gain_and_loss")
    route = "owner" if any(a.startswith(("defer", "hold", "owner_confirm"))
                           for a in actions) else "proxy_with_psych_notes"
    return {"route": route, "reasons": reasons, "actions": actions,
            "transparent": True,
            "rule": "psych gate tightens only; it never authorizes execution"}


def reporter_plan(state, urgent=False):
    """Timing/tone adaptation from measured signals only."""
    fatigue = _get(state, "fatigue_energy.fatigue")
    overload = _get(state, "attention.information_overload")
    frustration = _get(state, "emotion_affect.frustration")
    plan = {"send_now": True, "length": "normal", "topics": "as_needed",
            "tone": "plain_facts_first", "reasons": []}
    if not urgent and ((fatigue or 0) >= 0.7 or (overload or 0) >= 0.7):
        plan.update(send_now=False, length="one_page_max", topics="one",
                    reasons=["fatigue/overload signal: defer non-urgent report"])
    elif (fatigue or 0) >= 0.5 or (overload or 0) >= 0.5:
        plan.update(length="short", topics="one",
                    reasons=["moderate fatigue/overload: shorten, one topic"])
    if (frustration or 0) >= 0.6:
        plan["tone"] = "facts_then_options_no_reassurance_theatre"
        plan["reasons"].append("frustration signal: facts first, no emotional framing")
    return plan


def premise_psych_check(text, state=None):
    """Flag psychological premises asserted without a measured signal."""
    hits = [m.group(0) for m in _PSYCH_CLAIM.finditer(text or "")]
    return {"flagged": bool(hits), "claims": hits,
            "rule": "psychological premises need an observable signal and "
                    "owner-correctable state entry, or they are unverified",
            "verdict": "unverified_psych_premise" if hits else "pass"}


PREMISE_ATTACK = """
Premise attack (psychology layer):
1. Premise: psychological state can be represented as 0..1 variables.
   Attack: inner state is not directly measurable; numbers invite false
   precision and trait labeling. Counterexample: identical short replies
   mean fatigue one day and focus the next. Fate: survived only as
   signal-strength bookkeeping with source/confidence/decay, never traits.
2. Premise: observing signals helps the owner.
   Attack: observation can become surveillance and manipulation fuel.
   Counterexample: fatigue detection used to time sales pressure.
   Fate: survived with code-enforced bans (dark patterns, sensitive
   variables) and tighten-only, transparent interventions.
3. Premise: taxonomy is comprehensive.
   Attack: 13 domains omit e.g. developmental history, culture-specific
   norms, neurodiversity. Fate: fallen as 'complete'; kept as explicit
   coverage with unmeasured reporting and owner extension.
4. Premise: owner correction fixes errors.
   Attack: owner may not notice or may game self-report.
   Fate: undecided; correction outranks inference, disagreement is logged.
5. Premise: adapting tone/timing is benign.
   Attack: adaptation is influence; even benevolent framing steers choice.
   Fate: survived only where adaptation is disclosed, reversible and
   limited to defer/shorten/options/both-frames.
"""
