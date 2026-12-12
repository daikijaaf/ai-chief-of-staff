# Duplicate-label semantics: state return is not a duplicate (v1.61.0)

Gap: `duplicate_label_assertions_7d` rose 0 -> 2 between the 13:29
and 15:29 cycles with no code change in between. A violation count
that moves on its own is either a live regression or a wrong check;
either way it is the next falsifiable claim.

## Dialectic

- Premise: "same (item, label, source, weight) within 7 days =
  duplicate." Counterexample from the live register (anonymized):
  both flagged items read overdue-risk/auto 0.7 -> 0.95 -> 0.7. The
  0.95 was the pre-fix false overdue (docs/51); the second 0.7 is
  the post-fix correction. Premise fell: it ignores intervening
  assertions, so a state that changed and changed back counts as a
  flood.
- Second defect in the same premise: counting all same-weight
  pairs inflates combinatorially (n consecutive repeats count
  n(n-1)/2), so the number was never a count of duplicate events.
- Competition: (A) drop the check, (B) widen the window, (C) count
  only adjacent repeats: same triple and weight within 7 days with
  no intervening assertion for that triple. A loses flood
  detection, B changes nothing about the false positive, C won.
  An intervening invalidation also breaks adjacency, which is
  correct: re-asserting after invalidation is a new claim.

## Backtest (all-data, anonymized aggregates)

Live register copy: duplicate_label_assertions_7d 2 -> 0; every
other violation and missing count unchanged (false_overdue 2
historical, stale_expected_jobs 2, open_without_fresh_prediction
62). Synthetic pins: consecutive repeat = 1, weight return = 0,
three-repeat flood = 2 (adjacent, not 3 combinatorial).

## Labeled thought

{premise: "same weight within 7d = duplicate", fate: fell,
counterexample: "0.7->0.95->0.7 correction sequence",
competition: "drop vs widen vs adjacent-only; adjacent won",
evidence: "live dup 2->0, others unchanged; 283 starter tests",
uncertainty: "stale_expected_jobs=2 (15-min cadence vs hourly
runner) still undecided which side is wrong"}

Proof 31 held; a corrected false positive is not new capability.
$0 spent.
