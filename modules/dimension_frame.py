"""20次元思考フレーム (Twenty-Dimension Mind Frame).

Thinking / cognition / mind as 20 strict axes. "Dimension" is used
strictly: an axis earns the name only if it (a) can move while the
others are held, (b) changes a judgment when it moves, and (c) is
backed by register data (observable fields + credibility), updated
by evidence, never by assertion. Axes that fail this are facets,
not dimensions, and belong in registries (language, culture, ...).

Honest coupling: strict statistical independence is false. Declared
couplings (credibility~uncertainty~proof, cost~risk~impact,
body~emotion) are named in COUPLINGS and audited; operational
independence means each axis can still be set, measured, and gated
separately. Unmeasured is None, never 0: absence of measurement is
not a low value.

Composition (not a 21st dimension): vertical 14 sublayers x
horizontal 10 lateral variants with transition gates
(modules.thinking_harness), pseudo body/emotion/unconscious and
owner link (modules.pseudo_embodiment), credibility as the center
(modules.credibility), proof as the cap on claim strength.
Owner link is cross-cutting: it binds value (owner values),
other_perspective (owner first), self_correction (correction
supremacy), and the hard stops; it is not itself an axis because
it does not move independently of those.

No composite score: a single number would inflate. Report measured
coverage x/20, per-axis value+credibility, weakest measured axis,
and the proof cap. Claim strength may not exceed proof.
"""
from __future__ import annotations
from dataclasses import dataclass, field

FRAME_NAME_JA = "20次元思考フレーム"
FRAME_NAME_EN = "Twenty-Dimension Mind Frame"

# (id, ja, question, register fields, update rule, failure mode)
DIMENSIONS = [
 ("vertical_depth","縦の深さ","Which of the 14 sublayers is this claim on?",
  "sublayer,parent7","name sublayer per claim; descend/ascend gated",
  "affect argued as cognition"),
 ("lateral_jump","横の跳躍","Which lateral variant generated this hypothesis?",
  "lateral_variant,premise_named","hypothesis only until return gate",
  "free association sold as conclusion"),
 ("time","時間","Past evidence, present state, future prediction: which?",
  "source_ts,horizon,prediction_id","freshness decay; predictions scored at due",
  "stale premise treated as current"),
 ("other_perspective","他者の視点","Whose view besides mine: owner, counterpart, third party?",
  "perspective,third_party_eval","Solomon distance; minority preserved",
  "single-view certainty"),
 ("possibility","可能性","What counterfactuals/options exist, priced?",
  "options,counterfactuals","option set before decision; EVI priced",
  "first option becomes the decision"),
 ("value","価値","Whose value decides ties; owner's stated value?",
  "value_source,owner_value_ref","owner-stated only; inference correctable",
  "value smuggling"),
 ("self_correction","自己修正","What definition/premise changed, by what evidence?",
  "premise_fates,corrections","10-layer redefinition; correction supremacy",
  "definitions frozen or silently drifted"),
 ("federation","連邦","What did other agents/models contribute, independently?",
  "contributors,family,independence","different-family judge; anti-echo quorum",
  "same-family echo counted as consensus"),
 ("credibility","信用度","How credible is each datum/claim, from what source?",
  "credibility,source_trust,corroboration","source x freshness x outcome; decay not delete",
  "credibility mistaken for truth"),
 ("uncertainty","不確実性","What is unknown, and how wide is the interval?",
  "uncertainty,interval,unmeasured","named, never hidden; drives depth pricing",
  "point estimate without interval"),
 ("impact","影響","What changes if this is wrong/right, for whom?",
  "impact,affected","impact x uncertainty prices attention",
  "deep work on trivial axes"),
 ("cost","コスト","Time/compute/money spent and forecast?",
  "cost_actual,cost_estimate","measured cost-per-outcome; small-first",
  "unpriced depth, owner time stolen"),
 ("risk","リスク","What harm, reversibility tier, hard stop?",
  "risk,reversibility,hard_stop","tighten-only; stops never loosened by state",
  "irreversible act on reversible evidence"),
 ("body_state","身体状態","Pseudo-body resource/fatigue proxy reading?",
  "resource_state,fatigue_proxy,felt=False","interoception proxies; tighten-only",
  "proxy claimed as felt body"),
 ("emotion_state","感情状態","Observable affect appraisal, owner-corrected?",
  "valence,arousal,owner_corrected","observables only; decays to unmeasured",
  "inferred feeling treated as fact"),
 ("unconscious_surfacing","無意識の浮上","What latent association surfaced, as hypothesis?",
  "incubation,latent_links,credibility","hypothesis only; return gate decides",
  "latent association sold as knowledge"),
 ("memory_decay","記憶の減衰","What is decaying, restorable, or stale?",
  "weight,last_reinforced,decay","forgetting = weight decay, restore on evidence",
  "deletion or immortal stale premises"),
 ("prediction","予測","What was predicted, when due, scored how?",
  "prediction,due,outcome,brier","log before outcome; calibration >=200 to claim",
  "hindsight scored as foresight"),
 ("learning","学習","What changed in weights/model from outcomes?",
  "weight_delta,correction_id,holdout","corrections weighted; holdout frozen",
  "volume of synthetic data claimed as learning"),
 ("proof","証明","What evidence, holdout, blind label, reproduction?",
  "evidence,holdout,blind_labels,reproduced","weakest link caps every claim",
  "vessel size claimed as capability"),
]
DIM_IDS = [d[0] for d in DIMENSIONS]

# Declared couplings: pairs that move together in reality. Naming
# them is the price of calling the rest dimensions.
COUPLINGS = {
 ("credibility","uncertainty"): 0.7,
 ("credibility","proof"): 0.6,
 ("uncertainty","proof"): 0.5,
 ("cost","risk"): 0.4,
 ("impact","risk"): 0.4,
 ("impact","cost"): 0.3,
 ("body_state","emotion_state"): 0.5,
 ("memory_decay","credibility"): 0.4,
 ("prediction","proof"): 0.5,
 ("learning","prediction"): 0.4,
}

def _clamp(x): return max(0.0, min(1.0, float(x)))

@dataclass
class DimensionReading:
    value: float | None = None        # None = unmeasured, never 0
    credibility: float = 0.0          # credibility of the reading
    evidence: str = ""
    source_ts: float | None = None

@dataclass
class DimensionState:
    readings: dict = field(default_factory=dict)  # id -> reading
    felt: bool = False
    conscious: bool = False

    def set(self, dim, value, credibility, evidence="", source_ts=None):
        if dim not in DIM_IDS:
            raise ValueError(f"not a dimension: {dim} (facet? registry)")
        if value is not None and not (0.0 <= float(value) <= 1.0):
            raise ValueError(f"{dim} value out of [0,1]: {value}")
        if not (0.0 <= float(credibility) <= 1.0):
            raise ValueError(f"{dim} credibility out of [0,1]")
        if value is not None and not evidence:
            raise ValueError(f"{dim}: value without evidence refused")
        self.readings[dim] = DimensionReading(
            None if value is None else _clamp(value),
            _clamp(credibility), evidence, source_ts)
        return self

    def coordinate(self) -> dict:
        """Measured coverage, per-axis state, weakest link, proof cap.
        No composite: components only, weakest caps the claim."""
        measured = {k: r for k, r in self.readings.items()
                    if r.value is not None}
        proof = measured.get("proof")
        proof_cap = (proof.value * proof.credibility) if proof else 0.0
        weakest = None
        if measured:
            wid = min(measured, key=lambda k: measured[k].value
                      * measured[k].credibility)
            weakest = {"dimension": wid,
                       "effective": round(measured[wid].value
                                          * measured[wid].credibility, 3)}
        return {
            "frame": FRAME_NAME_JA, "frame_en": FRAME_NAME_EN,
            "measured": f"{len(measured)}/20",
            "unmeasured": [d for d in DIM_IDS if d not in measured],
            "axes": {d: ({"value": self.readings[d].value,
                          "credibility": self.readings[d].credibility}
                         if d in self.readings else
                         {"value": None, "credibility": 0.0})
                     for d in DIM_IDS},
            "weakest_measured": weakest,
            "proof_cap": round(proof_cap, 3),
            "felt": self.felt, "conscious": self.conscious,
            "rule": "claim strength <= proof_cap; unmeasured is not 0; "
                    "no composite score"}

    def claim_allowed(self, strength: float) -> dict:
        cap = self.coordinate()["proof_cap"]
        return {"allowed": float(strength) <= cap + 1e-9,
                "strength": strength, "proof_cap": cap,
                "status": ("within proof" if float(strength) <= cap + 1e-9
                           else "weaken claim to proof_cap or measure proof")}

def independence_audit() -> dict:
    """Strict independence is false; audit declared couplings and
    verify every axis is separately settable/measurable/gated."""
    strong = {f"{a}~{b}": v for (a, b), v in COUPLINGS.items() if v >= 0.5}
    return {"axes": 20, "declared_couplings": len(COUPLINGS),
            "strong_couplings": strong,
            "strict_independence": False,
            "operational_independence": True,
            "criterion": "moves holding others, changes judgment, "
                         "register-backed; else facet, not dimension"}

def activate(task, credibility=0.5, uncertainty=0.5, risk=0.5,
             impact=0.5, time_budget=60, stuck_cycles=0,
             unanimous=False) -> dict:
    """Which dimensions run for this task, priced dynamically.
    Core axes always run; expensive axes activate on trigger;
    dormant axes are named with reason (cost discipline)."""
    core = ["vertical_depth","lateral_jump","credibility",
            "uncertainty","impact","cost","risk","proof"]
    active = list(core)
    reasons = {d: "core" for d in core}
    def add(dim, why):
        if dim not in active:
            active.append(dim); reasons[dim] = why
    add("time", "freshness/prediction always priced")
    add("value", "owner value decides ties")
    add("self_correction", "premise fates required")
    add("other_perspective", "Solomon distance")
    if uncertainty > 0.6 or credibility < 0.5:
        add("possibility", "high uncertainty: options priced")
        add("federation", "low credibility: independent judge")
        add("prediction", "log prediction before outcome")
    if risk > 0.6:
        add("body_state", "tighten-only check")
        add("emotion_state", "observable appraisal, correctable")
    if stuck_cycles >= 2 or unanimous:
        add("unconscious_surfacing", "incubation hypothesis")
        add("memory_decay", "stale prior suspected")
    add("learning", "outcome updates weights")
    dormant = [d for d in DIM_IDS if d not in active]
    return {"task": task, "active": active, "reasons": reasons,
            "dormant": dormant,
            "dormant_reason": "not triggered; activating costs time "
                              "without changing judgment",
            "coverage": f"{len(active)}/20 active"}

def frame_plan(task, credibility=0.5, uncertainty=0.5, risk=0.5,
               impact=0.5, time_budget=60, stuck_cycles=0,
               unanimous=False) -> dict:
    """Full traversal: 20 dimensions x vertical14/horizontal10
    gated plan x pseudo organs x owner link. Lateral hypothesis
    only; every transition gated; proof caps the conclusion."""
    from modules.thinking_harness import traverse_plan_2x
    plan = traverse_plan_2x(task, credibility, uncertainty, risk,
                            impact, time_budget, stuck_cycles, unanimous)
    return {"frame": FRAME_NAME_JA, "frame_en": FRAME_NAME_EN,
            "dimensions": activate(task, credibility, uncertainty,
                                   risk, impact, time_budget,
                                   stuck_cycles, unanimous),
            "traversal_2x": plan,
            "pseudo_organs": {
                "body_state": "interoception proxies, felt=False, "
                              "tighten-only",
                "emotion_state": "observable appraisal, owner "
                                 "correction wins, decays unmeasured",
                "unconscious_surfacing": "incubation/latent/replay, "
                                         "hypothesis-only, return gate"},
            "owner_link": "cross-cutting, not a 21st axis: binds value "
                          "+ other_perspective + self_correction + "
                          "hard stops; correction supremacy; sensitive-"
                          "trait inference refused",
            "credibility_center": "every reading carries credibility; "
                                  "retrieval/judgment/cost derive from it; "
                                  "forgetting is decay",
            "proof": "weakest link caps claim strength; unmeasured "
                     "proof means proof_cap 0 for capability claims",
            "independence": independence_audit()}

def from_pseudo(body_reading=None, emotion=None, surfaced=None,
                owner_link=None) -> DimensionState:
    """Seed body/emotion/unconscious/value axes from pseudo organs.
    Values are proxies with credibility, never felt states."""
    st = DimensionState()
    if body_reading is not None:
        st.set("body_state", body_reading.resource_state,
               body_reading.credibility,
               evidence="pseudo-body interoception proxy")
    if emotion is not None:
        es = emotion.state() if hasattr(emotion, "state") else emotion
        if es.get("valence") is not None:
            st.set("emotion_state", _clamp(0.5 + 0.5 * es["valence"]),
                   es.get("credibility", 0.0),
                   evidence="observable affect appraisal, correctable")
    if surfaced:
        best = max(surfaced, key=lambda s: s.get("credibility", 0))
        st.set("unconscious_surfacing", best.get("credibility", 0),
               best.get("credibility", 0),
               evidence="latent surfacing, hypothesis-only")
    if owner_link is not None and getattr(owner_link, "values", None):
        st.set("value", 1.0, 0.9,
               evidence="owner-stated values present")
    return st
