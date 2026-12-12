# Thinking harness audit and strengthening

## Why shallow answers happened (evidence)
- The chain scheduler ordered steps but never inspected answer
  content. No gate rejected missing premise fates, evidence,
  counterargument, or quantitative degree. Speed pressure won.
- Default chain had 13 steps; owner hierarchy has 22 (premise
  attack, evidence, counterargument, minority, uncertainty, cost,
  risk, time estimate, backtest were missing as named steps).
- Skill playbook described cycles, not a deep-thinking default
  trigger or rejection rule.
- Measured: a typical shallow degree answer audits 14/100, missing
  6 of 7 gates (modules/thinking_harness.py audit_answer).

## Fix
- modules/thinking_harness.py: 22-step chain, deep-mode triggers
  (definition/evaluation/strategy/design/why/perfection and JA
  equivalents, long prompts), answer audit gates (premise fates,
  evidence, counterargument/minority, quantitative degree,
  uncertainty, cost/risk/time, substance length), empty-spin stop
  (2 cycles without new evidence), enforced scaffold generator
  with dynamic order by credibility/impact/uncertainty/risk/time.
- Skill (repo + local): deep thinking is default for substantial
  work; shallow audit failure means rewrite before delivery.

## Premise fates
- "Ordering steps produces deep thinking": fallen.
- "Gates on content enforce depth": survived in tests, field
  proof pending (audit is keyword-based, gameable; stated limit).
- "Speed and depth trade off": undecided; dynamic chain prices it.

## Limits
Keyword gates can be gamed by inserting gate words without thought.
Next proof: blind human rating of gated vs ungated answers.
