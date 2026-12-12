"""Neural vessel: tiny trainable nets over thoughts, objects and beliefs.

Stdlib only (numpy is used opportunistically for matrix-vector products
when importable, never required; the pure-Python path is the reference).
Self-contained, deterministic given a seed, copy-one-file like the other
modules. This is the learned-parameters vessel the rest of the system
was missing: everything else in modules/ is rules, Beta posteriors and
bookkeeping; here, and only here, parameters are fitted by gradient
descent and must earn their keep against baselines on a frozen holdout.

    from neural import NeuralVessel, run_experiment
    vessel = NeuralVessel(dim=32)
    vessel.add_thought("t1", "revenue grew after the price change",
                       source="owner", asserted_confidence=0.8)
    vessel.add_thought("t2", "churn fell in the same cohort",
                       source="auto", asserted_confidence=0.6)
    vessel.link("t2", "t1", kind="support")
    vessel.propagate()                       # GNN message passing
    vessel.predict("t1")                     # credibility/outcome in [0,1]
    report = run_experiment()                # train + frozen holdout
    report["holdout"]["mlp"], report["holdout"]["logistic"]

Four parts:

1. Embeddings. ``HashingEmbedder`` maps thought/object text (plus word
   bigrams) to a fixed-dim unit vector by signed feature hashing: no
   vocabulary, no training, collisions are the price. ``EmbeddingTable``
   is the trainable counterpart: one vector per id (thought, object,
   source, kind), updated by gradient steps, with nearest neighbours.
2. ``MLP``: one hidden tanh layer, sigmoid output, manual backprop,
   SGD with momentum and L2. Predicts credibility/outcome probability
   from numeric features plus an embedding.
3. ``BeliefGNN``: one message-passing layer over the belief graph.
   Support edges pull neighbours together, refute edges push the
   message sign-flipped; weights are trained end to end by backprop
   through the aggregation. Transductive: holdout nodes' features and
   edges participate in propagation, their labels never do.
4. Training/evaluation discipline. ``generate_synthetic`` and
   ``generate_backtest_rows`` produce labeled data (the latter mimics
   thought-ledger rows resolved later, split by time); the holdout is
   frozen by content hash before training, evaluated through a
   one-shot vault, and always reported next to baselines (base rate,
   asserted-confidence heuristic, logistic regression on the same
   inputs). A net that cannot beat logistic regression on frozen
   holdout is decoration, and the report says so in those terms.

Honest limits (see HONEST_LIMITS and docs/27-neural-vessel.md): this is
a tiny net (hundreds to a few thousand parameters) trained on synthetic
or backtest-style data whose generating process we wrote, so holdout
scores measure fit to our own assumptions, not to the world; there is
a hard synthetic ceiling and no path from here to a foundation model
without real labeled outcomes at scale. Hashing embeddings carry no
semantics beyond token overlap. Nothing here overrides the credibility
engine: a prediction is one more asserted input to it, capped like any
model source, never a rival weight.
"""
from __future__ import annotations

import hashlib
import math
import random
import re
from dataclasses import dataclass, field

try:  # optional acceleration only; pure Python below is the reference
    import numpy as _np
    HAS_NUMPY = True
except Exception:  # pragma: no cover - depends on environment
    _np = None
    HAS_NUMPY = False

__all__ = [
    "HAS_NUMPY", "HONEST_LIMITS",
    "HashingEmbedder", "EmbeddingTable", "cosine", "nearest",
    "MLP", "LogisticRegression", "BeliefGNN", "BeliefGraph",
    "Example", "FrozenSplit", "HoldoutVault", "frozen_split",
    "generate_synthetic", "generate_backtest_rows",
    "log_loss", "brier", "auc", "accuracy", "ece", "metrics",
    "train_model", "run_experiment", "run_graph_experiment",
    "train_embedding_classifier", "NeuralVessel",
]

HONEST_LIMITS = (
    "tiny net: hundreds to a few thousand parameters, not a foundation model",
    "synthetic/backtest-style labels come from a generating process we "
    "wrote; holdout scores measure fit to our assumptions (synthetic ceiling)",
    "hashing embeddings encode token overlap only, no semantics",
    "GNN evaluation is transductive: holdout features/edges propagate, "
    "only labels are withheld",
    "a prediction is an input to the credibility engine, never a rival "
    "weight and never authority to act",
    "beating logistic regression on synthetic data proves the training "
    "loop works, not that the model knows anything about the world",
)

_TOKEN = re.compile(r"[a-z0-9]+|[^\x00-\x7f]")


def _clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, float(v)))


def _sigmoid(x):
    return 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, x))))


def _tanh(x):
    return math.tanh(max(-15.0, min(15.0, x)))


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _matvec(W, x):
    """W (rows x cols) times x. Numpy fast path, identical math."""
    if HAS_NUMPY and len(W) * len(x) >= 4096:
        return (_np.asarray(W, dtype=float) @ _np.asarray(x, dtype=float)
                ).tolist()
    return [_dot(row, x) for row in W]


def _norm(v):
    n = math.sqrt(_dot(v, v))
    return [x / n for x in v] if n > 0 else list(v)


def cosine(a, b):
    na, nb = math.sqrt(_dot(a, a)), math.sqrt(_dot(b, b))
    if na == 0 or nb == 0:
        return 0.0
    return _dot(a, b) / (na * nb)


def nearest(query, vectors, k=5, exclude=None):
    """[(id, cosine)] best first, deterministic tie-break by id."""
    scored = [(cosine(query, v), i) for i, v in vectors.items()
              if i != exclude]
    scored.sort(key=lambda t: (-t[0], str(t[1])))
    return [(i, s) for s, i in scored[:k]]


# ---------------------------------------------------------------- embeddings

class HashingEmbedder:
    """Signed feature hashing over word unigrams + bigrams.

    Deterministic across runs and machines (blake2b, not hash()).
    Same text -> same vector; paraphrases with no shared tokens are
    orthogonal, which is the honest price of no trained semantics.
    """

    def __init__(self, dim=32, bigrams=True):
        if dim < 2:
            raise ValueError("dim must be >= 2")
        self.dim = dim
        self.bigrams = bigrams

    def tokens(self, text):
        toks = _TOKEN.findall(str(text).lower())
        if self.bigrams:
            toks = toks + [a + " " + b for a, b in zip(toks, toks[1:])]
        return toks

    def embed(self, text):
        vec = [0.0] * self.dim
        for tok in self.tokens(text):
            h = hashlib.blake2b(tok.encode("utf-8"), digest_size=8).digest()
            idx = int.from_bytes(h[:4], "little") % self.dim
            sign = 1.0 if h[4] & 1 else -1.0
            vec[idx] += sign
        return _norm(vec)

    def embed_object(self, obj):
        """Thought/object dict -> vector. Text dominates; kind/source
        enter as prefixed tokens so 'owner:fact' differs from 'auto:fact'
        without pretending the difference is semantic."""
        parts = [str(obj.get("text", ""))]
        for key in ("kind", "source", "thought_type"):
            if obj.get(key):
                parts.append("%s:%s" % (key, obj[key]))
        return self.embed(" ".join(parts))

    def similarity(self, a, b):
        return cosine(self.embed(a), self.embed(b))


class EmbeddingTable:
    """Trainable per-id vectors (thoughts, objects, sources, kinds).

    Unknown ids get a deterministic hashing-style init on first use, so
    the table can grow online; ``update`` applies one SGD step given
    dL/dvec. Vectors are not renormalized after updates (magnitude is
    allowed to carry signal); ``get(unit=True)`` normalizes on read.
    """

    def __init__(self, dim=32, seed=0, init_scale=0.1):
        self.dim = dim
        self.seed = seed
        self.init_scale = init_scale
        self.vectors = {}

    def _init(self, ident):
        rng = random.Random("emb:%s:%s" % (self.seed, ident))
        return [rng.gauss(0.0, self.init_scale) for _ in range(self.dim)]

    def get(self, ident, unit=False):
        if ident not in self.vectors:
            self.vectors[ident] = self._init(ident)
        v = self.vectors[ident]
        return _norm(v) if unit else list(v)

    def set(self, ident, vec):
        if len(vec) != self.dim:
            raise ValueError("vector dim mismatch")
        self.vectors[ident] = [float(x) for x in vec]

    def update(self, ident, grad, lr):
        v = self.get(ident)
        self.vectors[ident] = [x - lr * g for x, g in zip(v, grad)]

    def nearest(self, ident_or_vec, k=5):
        if isinstance(ident_or_vec, (list, tuple)):
            return nearest(list(ident_or_vec), self.vectors, k=k)
        return nearest(self.get(ident_or_vec), self.vectors, k=k,
                       exclude=ident_or_vec)

    def to_dict(self):
        return {"dim": self.dim, "seed": self.seed,
                "vectors": {str(k): v for k, v in self.vectors.items()}}

    @classmethod
    def from_dict(cls, d):
        t = cls(dim=d["dim"], seed=d.get("seed", 0))
        t.vectors = {k: [float(x) for x in v]
                     for k, v in d["vectors"].items()}
        return t


# ------------------------------------------------------------------- models

class MLP:
    """input -> hidden tanh -> sigmoid. Manual backprop, momentum, L2."""

    def __init__(self, input_dim, hidden_dim=16, seed=0, l2=1e-4):
        rng = random.Random(seed)
        s1 = math.sqrt(2.0 / (input_dim + hidden_dim))
        s2 = math.sqrt(2.0 / (hidden_dim + 1))
        self.input_dim, self.hidden_dim, self.l2 = input_dim, hidden_dim, l2
        self.W1 = [[rng.gauss(0, s1) for _ in range(input_dim)]
                   for _ in range(hidden_dim)]
        self.b1 = [0.0] * hidden_dim
        self.W2 = [rng.gauss(0, s2) for _ in range(hidden_dim)]
        self.b2 = 0.0
        self._vel = None  # momentum buffers, lazily zeroed

    @property
    def n_params(self):
        return (self.hidden_dim * self.input_dim + self.hidden_dim
                + self.hidden_dim + 1)

    def _forward(self, x):
        h = [_tanh(v + b) for v, b in zip(_matvec(self.W1, x), self.b1)]
        return h, _sigmoid(_dot(self.W2, h) + self.b2)

    def predict(self, x):
        return self._forward(x)[1]

    def gradients(self, x, y):
        """d(BCE + L2)/d params for one example, as nested lists."""
        h, p = self._forward(x)
        dz = p - y
        gW2 = [dz * hj + self.l2 * w for hj, w in zip(h, self.W2)]
        dh = [dz * w * (1.0 - hj * hj) for hj, w in zip(h, self.W2)]
        gW1 = [[dhi * xj + self.l2 * wij for xj, wij in zip(x, row)]
               for dhi, row in zip(dh, self.W1)]
        return {"W1": gW1, "b1": dh, "W2": gW2, "b2": dz}

    def step(self, x, y, lr=0.05, momentum=0.9):
        g = self.gradients(x, y)
        if self._vel is None:
            self._vel = {"W1": [[0.0] * self.input_dim
                                 for _ in range(self.hidden_dim)],
                         "b1": [0.0] * self.hidden_dim,
                         "W2": [0.0] * self.hidden_dim, "b2": 0.0}
        v = self._vel
        for i in range(self.hidden_dim):
            for j in range(self.input_dim):
                v["W1"][i][j] = momentum * v["W1"][i][j] - lr * g["W1"][i][j]
                self.W1[i][j] += v["W1"][i][j]
            v["b1"][i] = momentum * v["b1"][i] - lr * g["b1"][i]
            self.b1[i] += v["b1"][i]
            v["W2"][i] = momentum * v["W2"][i] - lr * g["W2"][i]
            self.W2[i] += v["W2"][i]
        v["b2"] = momentum * v["b2"] - lr * g["b2"]
        self.b2 += v["b2"]
        return p_loss(self.predict(x), y)

    def to_dict(self):
        return {"input_dim": self.input_dim, "hidden_dim": self.hidden_dim,
                "l2": self.l2, "W1": self.W1, "b1": self.b1,
                "W2": self.W2, "b2": self.b2}

    @classmethod
    def from_dict(cls, d):
        m = cls(d["input_dim"], d["hidden_dim"], l2=d.get("l2", 1e-4))
        m.W1 = [[float(v) for v in row] for row in d["W1"]]
        m.b1 = [float(v) for v in d["b1"]]
        m.W2 = [float(v) for v in d["W2"]]
        m.b2 = float(d["b2"])
        return m


class LogisticRegression:
    """The baseline every net here must beat on frozen holdout."""

    def __init__(self, input_dim, seed=0, l2=1e-4):
        rng = random.Random(seed)
        self.input_dim, self.l2 = input_dim, l2
        self.w = [rng.gauss(0, 0.01) for _ in range(input_dim)]
        self.b = 0.0
        self._vw = [0.0] * input_dim
        self._vb = 0.0

    @property
    def n_params(self):
        return self.input_dim + 1

    def predict(self, x):
        return _sigmoid(_dot(self.w, x) + self.b)

    def step(self, x, y, lr=0.05, momentum=0.9):
        dz = self.predict(x) - y
        for j in range(self.input_dim):
            self._vw[j] = (momentum * self._vw[j]
                           - lr * (dz * x[j] + self.l2 * self.w[j]))
            self.w[j] += self._vw[j]
        self._vb = momentum * self._vb - lr * dz
        self.b += self._vb
        return p_loss(self.predict(x), y)


def p_loss(p, y):
    p = _clamp(p, 1e-9, 1 - 1e-9)
    return -(y * math.log(p) + (1 - y) * math.log(1 - p))


# ------------------------------------------------------------- belief graph

@dataclass
class BeliefGraph:
    """Nodes carry feature vectors; edges are support (+1) or refute (-1)."""
    features: dict = field(default_factory=dict)   # id -> list[float]
    edges: list = field(default_factory=list)      # (src, dst, sign, weight)

    def add_node(self, ident, features):
        self.features[ident] = [float(v) for v in features]

    def add_edge(self, src, dst, kind="support", weight=1.0):
        if kind not in ("support", "refute"):
            raise ValueError("kind must be support or refute")
        sign = 1.0 if kind == "support" else -1.0
        self.edges.append((src, dst, sign, float(weight)))

    def neighbours(self):
        """dst -> [(src, signed_weight)], both directions (belief
        propagation is symmetric here; direction is kept in edges)."""
        adj = {i: [] for i in self.features}
        for src, dst, sign, w in self.edges:
            if src in adj and dst in adj:
                adj[dst].append((src, sign * w))
                adj[src].append((dst, sign * w))
        return adj


class BeliefGNN:
    """One message-passing layer, trained end to end.

        agg_i = sum_j s_ij * x_j / sum_j |s_ij|     (s = +/- weight)
        h_i   = tanh(W_self x_i + W_msg agg_i + b)
        p_i   = sigmoid(w . h_i + b2)

    Refute edges flip the message sign: a refuted neighbour's features
    argue the opposite way. That is a modelling choice, not logic;
    it works when refutation is homophily with a minus sign, and the
    graph experiment generates exactly that world, so read its margin
    as an upper bound (synthetic ceiling again).
    """

    def __init__(self, input_dim, hidden_dim=12, seed=0, l2=1e-4):
        rng = random.Random(seed)
        s = math.sqrt(2.0 / (input_dim + hidden_dim))
        self.input_dim, self.hidden_dim, self.l2 = input_dim, hidden_dim, l2
        self.Ws = [[rng.gauss(0, s) for _ in range(input_dim)]
                   for _ in range(hidden_dim)]
        self.Wm = [[rng.gauss(0, s) for _ in range(input_dim)]
                   for _ in range(hidden_dim)]
        self.b1 = [0.0] * hidden_dim
        self.W2 = [rng.gauss(0, math.sqrt(2.0 / (hidden_dim + 1)))
                   for _ in range(hidden_dim)]
        self.b2 = 0.0

    @property
    def n_params(self):
        return 2 * self.hidden_dim * self.input_dim + 2 * self.hidden_dim + 1

    def aggregate(self, graph):
        adj = graph.neighbours()
        agg = {}
        for ident, nbrs in adj.items():
            denom = sum(abs(w) for _, w in nbrs)
            if denom == 0:
                agg[ident] = [0.0] * self.input_dim
                continue
            acc = [0.0] * self.input_dim
            for src, w in nbrs:
                for j, v in enumerate(graph.features[src]):
                    acc[j] += w * v
            agg[ident] = [v / denom for v in acc]
        return agg

    def _forward(self, graph):
        agg = self.aggregate(graph)
        h, p = {}, {}
        for ident, x in graph.features.items():
            pre = [a + b_ + bias for a, b_, bias in
                   zip(_matvec(self.Ws, x), _matvec(self.Wm, agg[ident]),
                       self.b1)]
            h[ident] = [_tanh(v) for v in pre]
            p[ident] = _sigmoid(_dot(self.W2, h[ident]) + self.b2)
        return agg, h, p

    def predict_all(self, graph):
        return self._forward(graph)[2]

    def propagate_embeddings(self, graph, steps=2, alpha=0.5):
        """Untrained smoothing for retrieval: x <- norm((1-a)x + a*agg).
        Signed: refuters push representations apart. Returns new dict;
        the graph itself is not mutated."""
        cur = {i: list(v) for i, v in graph.features.items()}
        for _ in range(steps):
            probe = BeliefGraph(features=cur, edges=graph.edges)
            agg = self.aggregate(probe)
            cur = {i: _norm([(1 - alpha) * x + alpha * a
                              for x, a in zip(cur[i], agg[i])])
                   for i in cur}
        return cur

    def train_epoch(self, graph, labels, lr=0.05):
        """One full-batch gradient step over labeled nodes only.
        Returns mean BCE on those nodes (before the step)."""
        agg, h, p = self._forward(graph)
        adj = graph.neighbours()
        ids = [i for i in labels if i in graph.features]
        if not ids:
            return 0.0
        n = float(len(ids))
        gWs = [[self.l2 * w for w in row] for row in self.Ws]
        gWm = [[self.l2 * w for w in row] for row in self.Wm]
        gb1 = [0.0] * self.hidden_dim
        gW2 = [self.l2 * w for w in self.W2]
        gb2 = 0.0
        loss = 0.0
        for ident in ids:
            y = labels[ident]
            loss += p_loss(p[ident], y)
            dz = (p[ident] - y) / n
            for k in range(self.hidden_dim):
                gW2[k] += dz * h[ident][k]
            gb2 += dz
            dh = [dz * w * (1.0 - hj * hj)
                  for hj, w in zip(h[ident], self.W2)]
            x, a = graph.features[ident], agg[ident]
            for k in range(self.hidden_dim):
                gb1[k] += dh[k]
                for j in range(self.input_dim):
                    gWs[k][j] += dh[k] * x[j]
                    gWm[k][j] += dh[k] * a[j]
        for k in range(self.hidden_dim):
            for j in range(self.input_dim):
                self.Ws[k][j] -= lr * gWs[k][j]
                self.Wm[k][j] -= lr * gWm[k][j]
            self.b1[k] -= lr * gb1[k]
            self.W2[k] -= lr * gW2[k]
        self.b2 -= lr * gb2
        return loss / n


# -------------------------------------------------------------------- data

@dataclass
class Example:
    id: str
    x: list
    y: float                 # 0/1 outcome (partial scores allowed)
    asserted: float = 0.5    # confidence the source claimed, for baseline
    ts: float = 0.0          # ordering key for backtest-style splits
    meta: dict = field(default_factory=dict)


@dataclass(frozen=True)
class FrozenSplit:
    train_ids: tuple
    holdout_ids: tuple
    fingerprint: str         # hash of holdout ids + labels, set pre-training

    def check(self, examples):
        by_id = {e.id: e for e in examples}
        assert not set(self.train_ids) & set(self.holdout_ids), "leak"
        fp = _fingerprint([by_id[i] for i in self.holdout_ids])
        assert fp == self.fingerprint, "holdout changed after freezing"
        return True


def _fingerprint(examples):
    h = hashlib.blake2b(digest_size=16)
    for e in sorted(examples, key=lambda e: e.id):
        h.update(("%s|%s|%s;" % (e.id, e.y, e.ts)).encode())
    return h.hexdigest()


def frozen_split(examples, holdout_frac=0.25, by_time=False, seed=0):
    """Freeze a holdout before any training. by_time=True takes the
    latest examples (backtest discipline: never train on the future);
    otherwise a seeded shuffle. Returns (train, holdout, FrozenSplit)."""
    if not 0 < holdout_frac < 1:
        raise ValueError("holdout_frac in (0,1)")
    ordered = sorted(examples, key=lambda e: (e.ts, e.id)) if by_time \
        else sorted(examples, key=lambda e: e.id)
    if not by_time:
        random.Random(seed).shuffle(ordered)
    cut = max(1, int(round(len(ordered) * (1 - holdout_frac))))
    train, holdout = ordered[:cut], ordered[cut:]
    split = FrozenSplit(tuple(e.id for e in train),
                        tuple(e.id for e in holdout),
                        _fingerprint(holdout))
    split.check(examples)
    return train, holdout, split


class HoldoutVault:
    """One-shot holdout evaluation. Peeking repeatedly and re-tuning is
    how holdouts die; the second evaluate() raises unless the caller
    explicitly owns the contamination with force=True (recorded)."""

    def __init__(self, holdout, split):
        self._holdout = holdout
        self._split = split
        self.evaluations = 0
        self.contaminated = False

    def evaluate(self, predict, force=False):
        if self.evaluations and not force:
            raise RuntimeError("holdout already evaluated; force=True "
                               "records contamination")
        if self.evaluations:
            self.contaminated = True
        self.evaluations += 1
        return metrics([predict(e) for e in self._holdout],
                       [e.y for e in self._holdout])


# Signal / noise vocabularies for synthetic thoughts. Signal words move
# the true logit; noise words only move the embedding. A model that
# memorizes noise words overfits and the holdout shows it.
_SIGNAL = {"verified": 1.1, "measured": 0.9, "replicated": 1.0,
           "audited": 0.8, "rumor": -1.1, "guess": -0.9,
           "unconfirmed": -0.8, "speculation": -0.7}
_NOISE = ("market team report weekly growth users product launch "
          "meeting budget roadmap customer region channel").split()
_SOURCES = {"owner": 0.9, "supervisor": 0.8, "official": 0.8,
            "tool": 0.7, "auto": 0.6, "web": 0.5, "unknown": 0.45}
FEATURE_NAMES = ("source_trust", "asserted_confidence", "corroborations",
                 "refutations", "age_days_log", "corrections",
                 "independence", "text_len_log")


def _thought_features(rng, embedder):
    source = rng.choice(list(_SOURCES))
    trust = _SOURCES[source]
    asserted = _clamp(rng.gauss(0.55 + 0.3 * (trust - 0.5), 0.18), 0.02, 0.98)
    corroborations = rng.choice([0, 0, 1, 1, 2, 3, 5])
    refutations = rng.choice([0, 0, 0, 1, 2])
    age_days = math.exp(rng.gauss(3.0, 1.2))
    corrections = rng.choice([0, 0, 0, 1, 2])
    independence = rng.random()
    words = [rng.choice(_NOISE) for _ in range(rng.randint(3, 8))]
    signal = 0.0
    for w, weight in _SIGNAL.items():
        if rng.random() < 0.14:
            words.append(w)
            signal += weight
    rng.shuffle(words)
    text = " ".join(words)
    numeric = [trust, asserted, math.log1p(corroborations),
               math.log1p(refutations), math.log1p(age_days) / 8.0,
               float(corrections), independence,
               math.log1p(len(words)) / 3.0]
    # Ground truth we invented: interactions a linear model cannot
    # express (asserted confidence helps only from trusted sources and
    # hurts from untrusted ones; corroboration saturates; corrections
    # hurt most when independence is low). This is the synthetic
    # ceiling: beating logistic here proves capacity, not knowledge.
    logit = (-0.6
             + 2.2 * (trust - 0.5)
             + 4.0 * (asserted - 0.5) * (trust - 0.45)
             + 1.1 * math.tanh(corroborations / 2.0)
             - 0.9 * math.tanh(refutations)
             - 0.35 * math.log1p(age_days) / 2.0
             - 0.8 * corrections * (1.2 - independence)
             + 0.55 * signal)
    return source, asserted, text, numeric, _sigmoid(logit)


def generate_synthetic(n=1200, seed=7, dim=16):
    """Labeled synthetic thoughts: numeric features + hashing embedding."""
    rng = random.Random(seed)
    embedder = HashingEmbedder(dim=dim)
    out = []
    for i in range(n):
        source, asserted, text, numeric, p_true = _thought_features(
            rng, embedder)
        y = 1.0 if rng.random() < p_true else 0.0
        out.append(Example(id="syn-%d" % i,
                           x=numeric + embedder.embed(text), y=y,
                           asserted=asserted, ts=float(i),
                           meta={"source": source, "text": text,
                                 "p_true": p_true, "synthetic": True}))
    return out


def generate_backtest_rows(n=1200, seed=11, dim=16):
    """Backtest-style rows: thought-ledger-shaped records resolved later,
    ordered by ts, with slow drift in source reliability so a random
    split would flatter the model and a time split does not. Labels are
    still generated by us; 'backtest-style' describes the shape and the
    split discipline, not real history."""
    rng = random.Random(seed)
    embedder = HashingEmbedder(dim=dim)
    out = []
    for i in range(n):
        source, asserted, text, numeric, p_true = _thought_features(
            rng, embedder)
        drift = 0.5 * math.sin(i / max(1, n) * math.pi)  # regime hump
        p = _sigmoid(math.log(p_true / (1 - p_true)) + drift
                     * (numeric[0] - 0.5))
        y = 1.0 if rng.random() < p else 0.0
        out.append(Example(id="bt-%d" % i,
                           x=numeric + embedder.embed(text), y=y,
                           asserted=asserted, ts=float(i),
                           meta={"source": source, "text": text,
                                 "resolved_ts": float(i + rng.randint(1, 90)),
                                 "synthetic": True}))
    return out


# ------------------------------------------------------------------ metrics

def log_loss(preds, ys):
    return sum(p_loss(p, y) for p, y in zip(preds, ys)) / max(1, len(ys))


def brier(preds, ys):
    return sum((p - y) ** 2 for p, y in zip(preds, ys)) / max(1, len(ys))


def accuracy(preds, ys):
    return sum(1 for p, y in zip(preds, ys)
               if (p >= 0.5) == (y >= 0.5)) / max(1, len(ys))


def auc(preds, ys):
    pos = [p for p, y in zip(preds, ys) if y >= 0.5]
    neg = [p for p, y in zip(preds, ys) if y < 0.5]
    if not pos or not neg:
        return 0.5
    wins = sum(1.0 if a > b else 0.5 if a == b else 0.0
               for a in pos for b in neg)
    return wins / (len(pos) * len(neg))


def ece(preds, ys, bins=10):
    """Expected calibration error: |mean pred - mean outcome| per bin."""
    total = 0.0
    for b in range(bins):
        lo, hi = b / bins, (b + 1) / bins
        idx = [i for i, p in enumerate(preds)
               if lo <= p < hi or (b == bins - 1 and p == 1.0)]
        if idx:
            total += len(idx) / len(preds) * abs(
                sum(preds[i] for i in idx) / len(idx)
                - sum(ys[i] for i in idx) / len(idx))
    return total


def metrics(preds, ys):
    preds = [_clamp(p, 1e-9, 1 - 1e-9) for p in preds]
    return {"n": len(ys), "log_loss": log_loss(preds, ys),
            "brier": brier(preds, ys), "auc": auc(preds, ys),
            "accuracy": accuracy(preds, ys), "ece": ece(preds, ys)}


# ----------------------------------------------------------------- training

def train_model(model, train, epochs=40, lr=0.01, seed=0):
    """SGD epochs with per-epoch shuffle; returns train log-loss history.
    Works for MLP and LogisticRegression (same step interface)."""
    rng = random.Random(seed)
    history = []
    order = list(train)
    for epoch in range(epochs):
        rng.shuffle(order)
        # mild decay: late epochs fine-tune instead of bouncing
        step_lr = lr / (1.0 + 0.02 * epoch)
        for e in order:
            model.step(e.x, e.y, lr=step_lr)
        history.append(log_loss([model.predict(e.x) for e in train],
                                [e.y for e in train]))
    return history


def run_experiment(n=1600, seed=7, dim=16, hidden_dim=16, epochs=40,
                   backtest_style=False):
    """Full discipline in one call: generate, freeze holdout, train MLP
    and logistic baseline on train only, evaluate holdout once via the
    vault, report both plus base-rate and asserted-confidence baselines.
    The verdict field refuses to call a loss a win."""
    examples = (generate_backtest_rows(n=n, seed=seed, dim=dim)
                if backtest_style else
                generate_synthetic(n=n, seed=seed, dim=dim))
    train, holdout, split = frozen_split(
        examples, holdout_frac=0.25, by_time=backtest_style, seed=seed)
    input_dim = len(examples[0].x)
    mlp = MLP(input_dim, hidden_dim=hidden_dim, seed=seed)
    logistic = LogisticRegression(input_dim, seed=seed)
    hist_mlp = train_model(mlp, train, epochs=epochs, seed=seed)
    hist_log = train_model(logistic, train, epochs=epochs,
                           lr=0.05, seed=seed)
    base_rate = sum(e.y for e in train) / len(train)

    vault = HoldoutVault(holdout, split)
    holdout_mlp = vault.evaluate(lambda e: mlp.predict(e.x))
    # Baselines are not model selection on holdout; they are reported
    # alongside, computed directly, and the vault stays one-shot for
    # the candidate model. force=True would record contamination.
    ys = [e.y for e in holdout]
    holdout_log = metrics([logistic.predict(e.x) for e in holdout], ys)
    holdout_base = metrics([base_rate] * len(ys), ys)
    holdout_asserted = metrics([e.asserted for e in holdout], ys)
    beats = holdout_mlp["log_loss"] < holdout_log["log_loss"]
    return {
        "kind": "backtest-style (time split)" if backtest_style
                else "synthetic (seeded split)",
        "n": n, "n_train": len(train), "n_holdout": len(holdout),
        "input_dim": input_dim, "mlp_params": mlp.n_params,
        "logistic_params": logistic.n_params,
        "holdout_fingerprint": split.fingerprint,
        "holdout_evaluations": vault.evaluations,
        "train_log_loss": {"mlp_first": hist_mlp[0],
                           "mlp_last": hist_mlp[-1],
                           "logistic_last": hist_log[-1]},
        "holdout": {"mlp": holdout_mlp, "logistic": holdout_log,
                    "base_rate": holdout_base,
                    "asserted_confidence": holdout_asserted},
        "verdict": ("mlp beats logistic on frozen holdout log-loss"
                    if beats else
                    "mlp does NOT beat logistic on frozen holdout; "
                    "keep the baseline"),
        "limits": HONEST_LIMITS,
        "model": mlp,
    }


def generate_belief_graph(n_nodes=240, seed=3, dim=12, noise=0.9):
    """Homophilic belief graph: latent stance drives features and labels;
    support edges join same-stance nodes, refute edges cross stance.
    Returns (graph, labels). Synthetic ceiling applies in full."""
    rng = random.Random(seed)
    graph, labels, stance = BeliefGraph(), {}, {}
    for i in range(n_nodes):
        s = 1 if rng.random() < 0.5 else -1
        stance[i] = s
        feats = [rng.gauss(0.55 * s if j < 4 else 0.0, noise)
                 for j in range(dim)]
        graph.add_node("n%d" % i, feats)
        labels["n%d" % i] = 1.0 if s > 0 else 0.0
    for i in range(n_nodes):
        for _ in range(3):
            j = rng.randrange(n_nodes)
            if j == i:
                continue
            kind = "support" if stance[i] == stance[j] else "refute"
            graph.add_edge("n%d" % i, "n%d" % j, kind=kind)
    return graph, labels


def run_graph_experiment(seed=3, epochs=120):
    """GNN vs feature-only MLP on frozen holdout nodes (labels withheld;
    features/edges still propagate: transductive, stated in the report)."""
    graph, labels = generate_belief_graph(seed=seed)
    ids = sorted(labels, key=lambda i: int(i[1:]))
    rng = random.Random(seed)
    rng.shuffle(ids)
    cut = int(len(ids) * 0.7)
    train_ids, holdout_ids = ids[:cut], ids[cut:]
    train_labels = {i: labels[i] for i in train_ids}

    gnn = BeliefGNN(input_dim=len(next(iter(graph.features.values()))),
                    seed=seed)
    hist = [gnn.train_epoch(graph, train_labels, lr=0.08)
            for _ in range(epochs)]
    gnn_preds = gnn.predict_all(graph)

    mlp = MLP(gnn.input_dim, hidden_dim=12, seed=seed)
    examples = [Example(id=i, x=graph.features[i], y=labels[i])
                for i in train_ids]
    train_model(mlp, examples, epochs=40, seed=seed)

    ys = [labels[i] for i in holdout_ids]
    gnn_m = metrics([gnn_preds[i] for i in holdout_ids], ys)
    mlp_m = metrics([mlp.predict(graph.features[i]) for i in holdout_ids],
                    ys)
    return {"n_nodes": len(ids), "n_train": len(train_ids),
            "n_holdout": len(holdout_ids), "gnn_params": gnn.n_params,
            "train_loss_first": hist[0], "train_loss_last": hist[-1],
            "holdout": {"gnn": gnn_m, "feature_only_mlp": mlp_m},
            "transductive": True, "limits": HONEST_LIMITS}


def train_embedding_classifier(texts, labels, dim=16, epochs=80, lr=0.1,
                               seed=0):
    """Trainable-table demo: mean token embedding -> logistic head,
    backprop into the table. Signal words should end up aligned with
    the head; noise words should not. Returns (table, head_w, history)."""
    table = EmbeddingTable(dim=dim, seed=seed)
    rng = random.Random(seed)
    head = [rng.gauss(0, 0.01) for _ in range(dim)]
    bias = 0.0
    docs = [[t for t in _TOKEN.findall(text.lower())] for text in texts]
    history = []
    for epoch in range(epochs):
        order = list(range(len(docs)))
        rng.shuffle(order)
        for idx in order:
            toks = docs[idx] or ["<empty>"]
            vecs = [table.get(t) for t in toks]
            mean = [sum(v[j] for v in vecs) / len(vecs) for j in range(dim)]
            p = _sigmoid(_dot(head, mean) + bias)
            dz = p - labels[idx]
            grad_mean = [dz * head[j] for j in range(dim)]
            for j in range(dim):
                head[j] -= lr * dz * mean[j]
            bias -= lr * dz
            for t in toks:
                table.update(t, [g / len(toks) for g in grad_mean], lr)
        preds = []
        for toks in docs:
            toks = toks or ["<empty>"]
            vecs = [table.get(t) for t in toks]
            mean = [sum(v[j] for v in vecs) / len(vecs) for j in range(dim)]
            preds.append(_sigmoid(_dot(head, mean) + bias))
        history.append(log_loss(preds, labels))
    return table, head, history


# ------------------------------------------------------------------- vessel

class NeuralVessel:
    """Facade tying the parts to thoughts/objects in the system.

    Holds a hashing embedder (cold start), a trainable table (learned
    per-id vectors), a belief graph, and optionally a trained MLP.
    ``predict`` without a trained model falls back to a declared prior
    blend and says so in its return value; it never silently invents a
    trained-looking number.
    """

    def __init__(self, dim=32, seed=0):
        self.dim = dim
        self.embedder = HashingEmbedder(dim=dim)
        self.table = EmbeddingTable(dim=dim, seed=seed)
        self.graph = BeliefGraph()
        self.objects = {}
        self.model = None          # MLP over numeric+embedding, if trained
        self._propagated = None

    def add_thought(self, ident, text, source="auto",
                    asserted_confidence=0.5, kind="thought", **features):
        obj = {"id": ident, "text": text, "source": source, "kind": kind,
               "asserted_confidence": asserted_confidence}
        obj.update(features)
        self.objects[ident] = obj
        vec = self.embedder.embed_object(obj)
        self.table.set(ident, vec)
        self.graph.add_node(ident, vec)
        self._propagated = None
        return vec

    add_object = add_thought

    def link(self, src, dst, kind="support", weight=1.0):
        self.graph.add_edge(src, dst, kind=kind, weight=weight)
        self._propagated = None

    def propagate(self, steps=2, alpha=0.5):
        gnn = BeliefGNN(input_dim=self.dim)
        self._propagated = gnn.propagate_embeddings(
            self.graph, steps=steps, alpha=alpha)
        return self._propagated

    def embedding(self, ident, propagated=False):
        if propagated:
            if self._propagated is None:
                self.propagate()
            return list(self._propagated[ident])
        return self.table.get(ident, unit=True)

    def similar(self, ident, k=5, propagated=False):
        vecs = {i: self.embedding(i, propagated=propagated)
                for i in self.objects}
        return nearest(vecs[ident], vecs, k=k, exclude=ident)

    def _numeric(self, obj):
        trust = _SOURCES.get(obj.get("source", "unknown"), 0.45)
        return [trust, float(obj.get("asserted_confidence", 0.5)),
                math.log1p(float(obj.get("corroborations", 0))),
                math.log1p(float(obj.get("refutations", 0))),
                math.log1p(float(obj.get("age_days", 0))) / 8.0,
                float(obj.get("corrections", 0)),
                float(obj.get("independence", 0.5)),
                math.log1p(len(str(obj.get("text", "")).split())) / 3.0]

    def predict(self, ident):
        """{'probability', 'basis'}: trained MLP if present (input must
        match its training layout: 8 numeric + embedding), else an
        explicitly-labelled prior blend of source trust and asserted
        confidence. Either way this is an input to credibility.py,
        capped as a model source, not a rival score."""
        obj = self.objects[ident]
        if self.model is not None:
            x = self._numeric(obj) + self.embedding(ident)[
                :self.model.input_dim - len(FEATURE_NAMES)]
            if len(x) == self.model.input_dim:
                return {"probability": self.model.predict(x),
                        "basis": "trained-mlp"}
        trust = _SOURCES.get(obj.get("source", "unknown"), 0.45)
        p = _sigmoid(1.5 * (trust - 0.5)
                     + 1.0 * (float(obj.get("asserted_confidence", 0.5))
                              - 0.5))
        return {"probability": p, "basis": "untrained-prior-blend"}

    def train_on_synthetic(self, **kwargs):
        report = run_experiment(dim=self.dim, **kwargs)
        self.model = report.pop("model")
        return report


if __name__ == "__main__":
    for style in (False, True):
        r = run_experiment(backtest_style=style)
        print(r["kind"], "| verdict:", r["verdict"])
        for name, m in r["holdout"].items():
            print("  %-22s log_loss=%.4f brier=%.4f auc=%.3f acc=%.3f "
                  "ece=%.3f" % (name, m["log_loss"], m["brier"], m["auc"],
                                m["accuracy"], m["ece"]))
    g = run_graph_experiment()
    print("belief graph (transductive) gnn log_loss=%.4f auc=%.3f | "
          "feature-only mlp log_loss=%.4f auc=%.3f"
          % (g["holdout"]["gnn"]["log_loss"], g["holdout"]["gnn"]["auc"],
             g["holdout"]["feature_only_mlp"]["log_loss"],
             g["holdout"]["feature_only_mlp"]["auc"]))
    vessel = NeuralVessel(dim=32)
    vessel.add_thought("t1", "revenue verified after price change",
                       source="owner", asserted_confidence=0.8)
    vessel.add_thought("t2", "revenue rumor unconfirmed",
                       source="web", asserted_confidence=0.8)
    vessel.link("t2", "t1", kind="refute")
    print("similar to t1:", vessel.similar("t1"))
    print("predict t1:", vessel.predict("t1"),
          "predict t2:", vessel.predict("t2"))
    print("numpy acceleration:", HAS_NUMPY)
