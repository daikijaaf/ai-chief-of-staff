# Vessel friction (separate evolution)

Definition: vessel = credibility-centered minimum mechanism; score from
measured friction, not size. Measured 2026-12-12: cold import 0.14s,
benchmark cycle 0.41s, parallel waves 49.2 -> 2359.4 tasks/s at
inflight50 (48.0x), shortest gated cycle 0.042s simulated I/O,
cost/outcome $0 local. Provider rate-limit simulation (5/10/25)
caps throughput ~810-818/s; real provider limits unmeasured.
Friction score 86 (provider component capped 50, simulation only).
Vessel overall 92 -> 90: coverage high, friction measured lower.
Premise fates: bigger vessel better = fallen; parallel50 removes
provider limits = fallen; friction measured = survived.
Next: live provider limit recording, CPU pool measurement.
