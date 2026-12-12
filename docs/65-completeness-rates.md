# 65. Completeness rates and overlap (v1.68.0)

Gap: missing-field counts (due / source_ts / definition_of_done)
carried no denominator and no overlap. A bare "67 missing due"
cannot distinguish 67/70 from 67/700, nor scattered single gaps
from a register where no open item is fully specified.

## Dialectic

- Premise "missing count is actionable" fell: severity and the
  right fix (backfill one field vs rethink intake) depend on the
  rate and on whether gaps concentrate in the same items.
- Premise "name the incomplete items" fell: titles are private
  register content; the gate output is published as anonymized
  aggregates, so attribution must stay count-only.
- Competition: rates only / titles / rates + overlap counts.
  Rates + overlap won.
- Premise "no open items means rate 0" fell: unidentifiable is
  not zero (docs/54); rates return None at open_total=0.

## Backtest (live register copy, anonymized aggregates)

- open_total 82; missing due 67 (0.8171), source_ts 64 (0.7805),
  definition_of_done 78 (0.9512).
- missing_any 82/82 (1.0), missing_all 52 (0.6341),
  fully_specified 0 (0.0): every open item lacks at least one of
  due, source timestamp, or definition of done, and a majority
  lack all three. The bare counts hid the zero.
- Violations unchanged (false_overdue 2 historical,
  stale_expected_jobs 2 structural, rest 0).

## Change

check_invariants gains a completeness block: open_total,
per-field missing rates, missing_any / missing_all /
fully_specified counts and rates (None when open_total=0).
2 tests: rates + overlap on a mixed register, None rates on an
empty register. 287 starter tests pass.

Classification: Update (measurement attribution). Proof 31 held:
this measures the hole, it does not fill it. Spend $0.
