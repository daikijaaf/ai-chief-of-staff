"""Business layer: run Agent-Ready JP as an outcome-based service.

Outcome-based billing (成果報酬) is only defensible when four things
hold, and this package exists to make them hold mechanically:

1. The outcome is *measured* — two metrics only, both defined in
   writing: the agent task-completion rate (tasks.py, deterministic
   simulation over a bounded crawl) and the AI citation /
   recommendation rate (citations.py, a versioned Japanese question
   panel judged against recorded model answers).
2. There is a *baseline* — a measurement frozen before any change,
   with the exact conditions recorded (measure.py).
3. There is an *evidence trail* — every applied optimization is
   appended to the engagement's log with its expected effect
   (evidence.py).
4. The fee is *reproducible* — the calculator prints every input and
   intermediate step, so a third party can recompute the invoice from
   the frozen measurements alone (fees.py).

Standard library only. The single exception is the live citation
panel, which calls a real model through the existing Anthropic helper
(and is opt-in; a dry-run judge over recorded answers is always
available).
"""
