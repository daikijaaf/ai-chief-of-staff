# Expert-review fixes (v1.26)

Five defects an expert reviewer found, and the code-level fix for
each. All enforced in code, not just documented.

1. **Role write permissions + authenticated identity**
   (`chief/identity.py`). Each of the 12 roles may write only the
   thought types, label surfaces, and item kinds its mandate
   covers; violations raise PermissionError. Human/owner label
   priority (10x weight) requires an authenticated principal:
   token possession (`CHIEF_OWNER_TOKEN` expected,
   `CHIEF_OWNER_TOKEN_PRESENTED` presented, constant-time compare).
   A self-declared `source="owner"` string mints nothing. Default
   label/thought source is now `auto`, not `manual`.
2. **Free-judge router connected** (`chief.strength.RouterJudge`,
   CLI `premise-check --judge free-router --declare-synthetic`).
   The router picks a different-family judge (executor/author/
   attacker families excluded), the verdict feeds the tighten-only
   premise gate, and the answering provider/model is recorded.
3. **Private-content refusal default-on** (`chief.providers`).
   `Router.chat()` refuses undeclared payloads before any network
   call. Synthetic routing requires explicit
   `synthetic_declared=True`; private routing only reaches
   private-ok providers. Forgetting an argument cannot leak.
4. **Template dialectic labeled non-intelligent**
   (`chief.dialectic`). Local-participant runs return
   `mode="template-non-intelligent"`, `intelligent=False`,
   `opinions_claim_allowed=False`. Twelve role-shaped templates
   rephrasing register counts are not twelve opinions; only
   model-backed runs may claim deliberation.
5. **Real-chat labeling pack** (`chief.labeling`, CLI
   `labeling-pack` / `labeling-score`). Anonymized sampling,
   blind deck/CLI (predictions never shown), sha256 hash-frozen
   manifest (scoring refuses a changed pack), precision/recall/
   exact with Wilson 95% confidence intervals, n always printed.
   No labels are fabricated; an unlabeled pack scores unmeasured.
   The pack is private operator data; only aggregate scores are
   publishable.

Remaining honest limits: paraphrase evasion of keyword gates,
calibration unproven until predictions resolve, and real-chat
accuracy unmeasured until a human labels the pack.
