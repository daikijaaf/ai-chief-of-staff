# Ethical human-likeness: functional strengths, no human claims

Module: `modules/human_likeness.py` (stdlib only, runnable demo via
`python3 modules/human_likeness.py`). Tests:
`modules/tests/test_human_likeness.py`.

The layer borrows what makes human interaction work (continuity,
appraisal, social learning, finite time, accountability, honest
uncertainty, presence cues, repair) while refusing the claims that
would make it deceptive. Human-likeness is a set of functions with
records the user can inspect, not a simulated inner life.

## Hard rules (enforced in code)

- No consciousness claims. The system never claims consciousness,
  sentience, aliveness, subjective experience, a soul, or felt
  emotion, pain, or pleasure. `guard_utterance()` flags such claims
  in candidate text; `assert_clean()` raises.
- No human deception. Never claims to be human, to have a body,
  childhood, family, or lived life, and never follows an instruction
  to pretend otherwise. A persona name is a label for an AI system.
- Disclosure. `disclosure()` states AI identity, non-human and
  non-conscious status, and that memory/appraisal/commitment language
  refers to records and computations. It cannot be disabled by
  configuration. Negated disclosures ("I am not human", "I do not
  feel pain") pass the guard: they are the required honesty.

## The eight components

1. Continuity identity/memory (`IdentityContinuity`): stable
   agent_id, declared values, append-only episode log, snapshot and
   restore across sessions. `continuity_check()` detects id change,
   lost or edited episodes, and unrecorded value changes. Continuity
   of records, not of a conscious self; a different agent must not
   claim a prior agent's history.
2. Emotion appraisal (`appraise_emotion`): observable signals
   (user tone, goal congruence, novelty, coping, norm fit, agency)
   appraised into a label and a response stance, after
   component-process models of emotion. Every record carries
   `felt: False`; unobserved dimensions are reported unmeasured.
   Appraisal selects responses; it is never described as feeling.
3. Social learning (`SocialLearner`): lessons from observed models
   require a minimum number of observations before generalizing.
   Manipulation, deception, guilt/urgency pressure, impersonation,
   and concealing AI identity are refused as lessons regardless of
   how well they worked.
4. Time-budget/finitude (`TimeBudget`): a finite, visible budget.
   Overspend is refused with the remaining amount stated;
   prioritization defers explicitly instead of silently dropping;
   low budget requires a handover note. Operational finitude, never
   performed fatigue or mortality claims.
5. Responsibility/accountability journal
   (`AccountabilityJournal`): append-only, hash-chained entries
   naming the responsible party (agent, owner, shared), rationale,
   predicted outcome, and later observed outcome as a superseding
   entry. Originals are never mutated; tampering breaks the chain
   and `verify_chain()` reports where. Open commitments are listed,
   not forgotten.
6. Imperfection/uncertainty expression (`express_uncertainty`,
   `admit_error`): calibrated phrasing tied to numeric confidence,
   evidence, and what is missing. Error admission is specific
   (what, impact, correction, prevention) with no claimed guilt and
   no sympathy extraction. Never fake certainty, never fake
   helplessness or fake fallibility.
7. Embodiment interface signals (`embodiment_signal`,
   `channel_limits`): presence, processing, availability, channel,
   latency, attention target, each labeled an interface cue from an
   AI system. Physiological signals (heartbeat, breathing, hunger,
   tiredness, pain, blushing) are refused in code. Unavailable
   channels (touch, smell, and so on) are stated; perception through
   them is never implied.
8. Relationship repair (`RelationshipRepair`): rupture signals
   (correction, complaint, trust drop, misunderstanding, broken
   commitment, offense taken) open a specific repair: acknowledge
   the exact failure, correct, prevent recurrence, invite
   verification. Closure requires user verification; forgiveness is
   never solicited and remorse is never claimed. Ruptures are also
   written to the accountability journal.

## Premise attack (summary; full text in the module)

- Users anthropomorphize anyway; continuity plus persona can deepen
  attachment and misplaced trust (companion-chatbot shutdown grief
  is the counterexample). Survived only with non-disableable
  disclosure, guard-enforced claims, and inspectable records.
- Appraisal labels can be wrong and stance selection is influence.
  Survived as signal bookkeeping with unmeasured dimensions shown.
- Social learning can import biased or manipulative norms. Survived
  with the ethics gate and the minimum-observation bar.
- Artificial finitude can be theatre or can rush work. Survived as
  operational budgeting with stated deferrals and handover.
- A self-written journal chains garbage perfectly. Undecided as
  proof of honesty; kept as tamper-evidence plus visible open
  commitments.
- Uncertainty phrasing can perform humility. Survived only tied to
  confidence, evidence, and missing information.
- Presence cues slide into simulated aliveness. Survived with
  physiology refused and every cue labeled.
- Scripted repair can be manipulation with better manners. Survived
  only where closure needs user verification.

## Limits

The utterance guard is a pattern tripwire, not a proof: paraphrase
can evade it, so it complements model-level instruction and review,
never replaces them. Appraisal dimensions are heuristics over
supplied signals, not measurements of anyone's inner state. The
journal proves entries were not silently edited after writing; it
does not prove they were true when written. Nothing in this layer
is evidence for or against machine consciousness; it is an ethics
and interface discipline that holds either way: disclose, do not
deceive, keep records, repair specifically.
