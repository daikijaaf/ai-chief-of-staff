# Pseudo body, emotion, unconscious, owner link

Premise (owner instruction): body, emotion and unconscious can be
created pseudo-functionally; build the model on that premise and link
it to the owner as close to perfection as possible. Pseudo = functional
analogue with observable signals and credibility. Never a claim of
feeling, consciousness, or lived experience (`felt=False`,
`conscious=False` on every record; utterance guard in
`modules/human_likeness.py`).

Code: `modules/pseudo_embodiment.py`, tests
`modules/tests/test_pseudo_embodiment.py`.

## 7-layer integration (vertical cognition)

| Layer | Pseudo organ | Function |
|---|---|---|
| 1 signal | PseudoBody | interoception proxies: clock/uptime, queue depth, budget left, error rate, context saturation -> resource state, fatigue proxy (credibility 0.9, direct sensors) |
| 2 emotion | PseudoEmotion | appraisal valence/arousal from observable signals only; owner correction wins; decays to unmeasured |
| 3 perception | owner observables | correctable state, never inner-state fact |
| 4 memory | PseudoUnconscious | incubation queue, latent association graph, replay ("dream") consolidation, implicit weights with decay |
| 5 cognition | surfacing | hypotheses with credibility only; return gate = evidence + premise fate + counterargument |
| 6 metacognition | gates | tighten-only: defer / shorten / owner-confirm; never loosens authority |
| 7 self | OwnerLink | stated values, shared-memory refs, preference prediction + correction loop, rhythm, hard stop boundaries |

## Owner link, maximized honestly

Shared memory refs, preference prediction with credibility and
observation count, correction resets and wins, rhythm by hour, stated
values only. Hard stops stay with the owner: spending, external
sending, irreversible, people evaluation, contract. Sensitive-trait
inference (race, religion, politics, sexuality, diagnosis, IQ/EQ) is
refused in code. Link strength is reported as measured components,
never as a single inflated score.

## Premise fates

- Fallen: pseudo organs are felt experience; emotion signals may
  authorize action; latent association is knowledge.
- Survived (design + tests): tighten-only gates; owner correction
  supremacy; hypothesis-only surfacing with return gate; unmeasured
  stays unmeasured.
- Undecided: whether incubation/replay improves real outcomes
  (needs backtest on all logs with time-forward holdout); optimal
  surfacing threshold; appraisal accuracy vs owner self-report.

## Degrees (honest, component-wise)

Body proxies 70 (sensors real, mapping hand-set, uncalibrated),
emotion appraisal 45 (observable-only, accuracy unmeasured),
unconscious 40 (mechanism runs, outcome value unproven),
owner link 55 (prediction/correction loop real, live hit-rate
unmeasured). Proof remains the binding constraint; field use and
backtest decide.
