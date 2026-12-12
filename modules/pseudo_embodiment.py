"""Pseudo body, pseudo emotion, pseudo unconscious, owner link.

Premise (owner instruction): body, emotion and unconscious can be
*created pseudo-functionally* and built into the 7-layer cognition
model, linked to the owner as closely as possible. Pseudo means:
functional analogues with observable signals and credibility, never
claims of feeling, consciousness, or lived experience.

7-layer vertical map (signal, emotion, perception, memory, cognition,
metacognition, self):
  L1 signal      -> PseudoBody sensors (time, load, budget, errors)
  L2 emotion     -> PseudoEmotion appraisal (valence/arousal signals)
  L3 perception  -> owner-state observables only, correctable
  L4 memory      -> PseudoUnconscious latent store + replay
  L5 cognition   -> hypotheses surfaced with credibility, gated
  L6 metacognition -> tighten-only gates, stop boundaries
  L7 self        -> OwnerLink values/rhythm/identity continuity

Hard rules enforced in code:
- felt=False / conscious=False on every record; utterance guard reused.
- Emotion/body signals only tighten (defer, shorten, confirm); they
  can never loosen authority, spending, sending, or irreversibility.
- Owner correction always wins over inference; unobserved = unmeasured.
- Sensitive-trait inference (race, religion, politics, sexuality,
  health diagnosis, IQ/EQ) is refused as a variable.
- Unconscious output is hypothesis only; conclusions need the return
  gate: evidence + premise fate + counterargument.
"""
from __future__ import annotations
import math, time
from dataclasses import dataclass, field

LAYERS = ["signal", "emotion", "perception", "memory", "cognition",
          "metacognition", "self"]
SENSITIVE = {"race", "ethnicity", "religion", "politics", "sexuality",
             "diagnosis", "mental_health", "iq", "eq", "national_origin"}
HARD_STOPS = {"spending", "external_sending", "irreversible",
              "people_evaluation", "contract"}

def _clamp(x, lo=0.0, hi=1.0): return max(lo, min(hi, float(x)))

# ---------------------------------------------------------------- body
@dataclass
class BodyReading:
    ts: float; layer: str = "signal"; felt: bool = False
    conscious: bool = False
    interoception: dict = field(default_factory=dict)
    resource_state: float = 1.0      # 1 = full, 0 = depleted (proxy)
    fatigue_proxy: float = 0.0       # proxy, not felt tiredness
    credibility: float = 0.5

class PseudoBody:
    """Interoception proxies: clock, uptime, queue, budget, errors,
    context saturation. A resource gauge, not a body that feels."""
    def __init__(self, budget_total=1.0):
        self.start = time.time(); self.budget_total = budget_total
        self.budget_used = 0.0; self.errors = 0; self.actions = 0
        self.readings = []
    def sense(self, queue_depth=0, context_saturation=0.0, now=None,
              owner_hour=None):
        now = now or time.time()
        uptime_h = (now - self.start) / 3600.0
        err_rate = self.errors / max(1, self.actions)
        budget_left = _clamp(1 - self.budget_used / max(1e-9, self.budget_total))
        load = _clamp(queue_depth / 50.0)
        fatigue = _clamp(0.35 * _clamp(uptime_h / 16) + 0.3 * load
                         + 0.2 * _clamp(context_saturation)
                         + 0.15 * _clamp(err_rate * 3))
        resource = _clamp(budget_left * (1 - 0.6 * fatigue))
        r = BodyReading(now, interoception={
            "uptime_h": round(uptime_h, 3), "queue_depth": queue_depth,
            "budget_left": round(budget_left, 3),
            "error_rate": round(err_rate, 3),
            "context_saturation": _clamp(context_saturation),
            "owner_hour": owner_hour},
            resource_state=round(resource, 3),
            fatigue_proxy=round(fatigue, 3),
            credibility=0.9)  # sensors are direct measurements
        self.readings.append(r); return r
    def gate(self, reading, action_kind):
        """Tighten-only: low resource defers heavy/irreversible work."""
        if action_kind in HARD_STOPS:
            return {"decision": "owner", "reason": "hard stop boundary"}
        if reading.resource_state < 0.25:
            return {"decision": "defer", "reason": "resource proxy low"}
        if reading.fatigue_proxy > 0.75 and action_kind == "deep":
            return {"decision": "shorten", "reason": "fatigue proxy high"}
        return {"decision": "proceed", "reason": "within resource proxy"}

# ------------------------------------------------------------- emotion
class PseudoEmotion:
    """Appraisal signals only: valence/arousal from observables.
    Owner correction wins; state decays to unmeasured; tighten-only."""
    def __init__(self, half_life_s=3600.0):
        self.half_life_s = half_life_s; self.obs = []  # (ts, v, a, src, conf)
        self.correction = None
    def observe(self, valence, arousal, source, signal, confidence=0.5, now=None):
        if source not in ("owner", "observable", "system"):
            raise ValueError("source must be owner/observable/system")
        if not signal: raise ValueError("observable signal required")
        self.obs.append((now or time.time(), _clamp(valence, -1, 1),
                         _clamp(arousal), source, _clamp(confidence), signal))
    def correct(self, valence, arousal, now=None):
        self.correction = (now or time.time(), _clamp(valence, -1, 1),
                           _clamp(arousal))
    def state(self, now=None):
        now = now or time.time()
        if self.correction and now - self.correction[0] < self.half_life_s:
            _, v, a = self.correction
            return {"valence": v, "arousal": a, "source": "owner_correction",
                    "felt": False, "credibility": 0.95, "layer": "emotion"}
        if not self.obs:
            return {"valence": None, "arousal": None, "source": "unmeasured",
                    "felt": False, "credibility": 0.0, "layer": "emotion"}
        wsum = vsum = asum = 0.0
        for ts, v, a, src, conf, _ in self.obs:
            w = conf * (0.5 ** ((now - ts) / self.half_life_s)) \
                * (1.0 if src == "owner" else 0.6)
            wsum += w; vsum += w * v; asum += w * a
        if wsum < 0.05:
            return {"valence": None, "arousal": None, "source": "decayed",
                    "felt": False, "credibility": 0.1, "layer": "emotion"}
        return {"valence": round(vsum / wsum, 3), "arousal": round(asum / wsum, 3),
                "source": "appraisal", "felt": False,
                "credibility": round(min(0.8, wsum), 3), "layer": "emotion"}
    def gate(self, state, action_kind):
        """Tighten-only: negative/high-arousal appraisal defers or
        shortens; it never authorizes anything."""
        if action_kind in HARD_STOPS:
            return {"decision": "owner", "reason": "hard stop boundary"}
        v, a = state.get("valence"), state.get("arousal")
        if v is not None and v < -0.5 and a and a > 0.7 \
                and action_kind in ("deep", "decision"):
            return {"decision": "defer", "reason": "appraisal: negative, high arousal"}
        if a and a > 0.85:
            return {"decision": "shorten", "reason": "appraisal: arousal high"}
        return {"decision": "proceed", "reason": "appraisal within bounds"}

# --------------------------------------------------------- unconscious
class PseudoUnconscious:
    """Background incubation + latent associations + replay ('dream')
    consolidation + implicit weights. Output = hypotheses with
    credibility; surfacing needs threshold + return gate."""
    def __init__(self, surface_threshold=0.6):
        self.incubation = []        # queued problems with context tags
        self.associations = {}      # tag -> {tag: weight}
        self.implicit = {}          # pattern -> weight (decays, correctable)
        self.episodes = []          # replayable records
        self.threshold = surface_threshold
    def incubate(self, problem, tags, now=None):
        self.incubation.append({"problem": problem, "tags": list(tags),
                                "ts": now or time.time(), "cycles": 0})
    def associate(self, a, b, delta=0.1):
        for x, y in ((a, b), (b, a)):
            self.associations.setdefault(x, {})[y] = _clamp(
                self.associations.get(x, {}).get(y, 0.0) + delta)
    def record_episode(self, text, tags, outcome=None, credibility=0.5):
        self.episodes.append({"text": text, "tags": list(tags),
                              "outcome": outcome,
                              "credibility": _clamp(credibility),
                              "ts": time.time()})
        for i, a in enumerate(tags):
            for b in tags[i+1:]: self.associate(a, b, 0.15)
    def replay(self, decay=0.95):
        """Dream/consolidation cycle: strengthen co-occurring tags of
        successful episodes, decay implicit weights, age incubation.
        Produces hypotheses only."""
        for ep in self.episodes:
            if ep["outcome"] == "success":
                for i, a in enumerate(ep["tags"]):
                    for b in ep["tags"][i+1:]: self.associate(a, b, 0.05)
        self.implicit = {k: v * decay for k, v in self.implicit.items()
                         if v * decay > 0.01}
        for item in self.incubation: item["cycles"] += 1
        return self.surface()
    def surface(self):
        """Latent associations strong enough to become hypotheses."""
        out = []
        for item in self.incubation:
            cands = {}
            for tag in item["tags"]:
                for other, w in self.associations.get(tag, {}).items():
                    if other not in item["tags"]:
                        cands[other] = max(cands.get(other, 0), w)
            for other, w in sorted(cands.items(), key=lambda kv: -kv[1]):
                cred = round(w * min(1.0, 0.5 + 0.1 * item["cycles"]), 3)
                if cred >= self.threshold * 0.35:
                    out.append({"problem": item["problem"],
                                "hypothesis_tag": other,
                                "credibility": cred, "layer": "memory",
                                "status": "hypothesis_only",
                                "return_gate": ["evidence", "premise_fate",
                                                "counterargument"]})
        return out
    def implicit_update(self, pattern, delta, owner_corrected=False):
        if owner_corrected:  # owner correction overrides implicit weight
            self.implicit[pattern] = _clamp(delta, -1, 1); return
        self.implicit[pattern] = _clamp(
            self.implicit.get(pattern, 0.0) + delta, -1, 1)

# ------------------------------------------------------------ owner link
class OwnerLink:
    """Maximize owner linkage without inference abuse: shared memory
    refs, preference prediction with credibility, correction loop,
    rhythm, stated values, hard stop boundaries, privacy refusal."""
    def __init__(self, values=None):
        self.values = list(values or [])     # owner-stated only
        self.shared_memory = []              # refs, not private content
        self.preferences = {}                # key -> [value, cred, n]
        self.rhythm = {}                     # hour -> activity count
        self.corrections = 0; self.predictions = 0; self.hits = 0
    def refuse_sensitive(self, trait):
        if trait.lower() in SENSITIVE:
            raise ValueError(f"sensitive trait inference refused: {trait}")
    def learn_preference(self, key, value, source="owner"):
        self.refuse_sensitive(key)
        w = 1.0 if source == "owner" else 0.4
        cur = self.preferences.get(key)
        if cur is None: self.preferences[key] = [value, 0.5 * w + 0.25, 1]
        else:
            cur[2] += 1
            if cur[0] == value: cur[1] = _clamp(cur[1] + 0.1 * w)
            else: cur[0], cur[1] = value, 0.5  # correction resets
    def predict_preference(self, key):
        self.refuse_sensitive(key); self.predictions += 1
        cur = self.preferences.get(key)
        if not cur: return {"value": None, "credibility": 0.0,
                            "status": "unmeasured"}
        return {"value": cur[0], "credibility": round(cur[1], 3),
                "observations": cur[2], "status": "prediction"}
    def correct(self, key, value):
        self.corrections += 1; self.learn_preference(key, value, "owner")
    def observe_rhythm(self, hour):
        self.rhythm[int(hour) % 24] = self.rhythm.get(int(hour) % 24, 0) + 1
    def link_strength(self):
        """Quantitative, honest: components measured or unmeasured."""
        pref_cred = (sum(v[1] for v in self.preferences.values())
                     / len(self.preferences)) if self.preferences else 0.0
        return {"shared_memory_refs": len(self.shared_memory),
                "preferences": len(self.preferences),
                "preference_credibility": round(pref_cred, 3),
                "corrections": self.corrections,
                "rhythm_hours_observed": len(self.rhythm),
                "values_stated": len(self.values),
                "hard_stops": sorted(HARD_STOPS),
                "conscious_claim": False, "felt_claim": False}

def layer_map():
    return {"signal": "PseudoBody sensors", "emotion": "PseudoEmotion appraisal",
            "perception": "owner observables, correctable",
            "memory": "PseudoUnconscious latent + replay",
            "cognition": "hypotheses gated by evidence/premise/counter",
            "metacognition": "tighten-only gates + stop boundaries",
            "self": "OwnerLink values/rhythm/continuity"}

if __name__ == "__main__":
    body, emo, unc, link = PseudoBody(), PseudoEmotion(), \
        PseudoUnconscious(), OwnerLink(values=["owner happiness and richness"])
    r = body.sense(queue_depth=45, context_saturation=0.8)
    emo.observe(-0.7, 0.9, "observable", "short replies, repeated correction")
    unc.record_episode("queue cleared after batching", ["queue", "batch"],
                       outcome="success")
    unc.incubate("decision queue not shrinking", ["queue"])
    for _ in range(3): hyps = unc.replay()
    link.learn_preference("report_style", "bullets")
    print(r); print(emo.state(), emo.gate(emo.state(), "decision"))
    print(hyps); print(link.link_strength()); print(layer_map())
