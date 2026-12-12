# Owner-proxy labels (v1.58.0)

The owner delegated labeling to the agent itself ("label in my
place"). That delegation is recorded, and the labels are recorded
as **proxy labels, not human gold**. `modules/proxy_labels.py`
enforces the distinction in code: every record carries
`evidence_kind: "proxy"` and `human_gold: false`, and
`claim_allowed` refuses proxy evidence for human_gold,
human_labels, real_chat_precision, link_hit_rate, happiness, and
calibration at any n. Proxy labels can score a machine extractor
against the proxy, resolve disagreements, and seed training at
proxy weight. They cannot raise proof.

## Measured (anonymized aggregates only; lines stay private)

- Mixed pack: 237 proxy labels. Distribution: decision 103,
  action 52, none 38, risk 22, watchlist 14, question 5,
  commitment 3. Machine prediction was non-null on 3/237 lines;
  exact match vs proxy 38/237 (0.160), recall vs proxy 0.000
  (tp 0, fp 3, fn 199).
- Japanese pack: 231 proxy labels. Distribution: decision 83,
  none 75, risk 33, action 20, watchlist 9, question 7,
  commitment 4. Machine prediction non-null on 0/231; exact match
  vs proxy 75/231 (0.325, all of it proxy-none), recall vs proxy
  0.000 (fn 156).
- Disagreement 10: proxy sided with the provisional prelabel 7,
  the alternative 2, neither 1. Rule prediction was none on all 10.

## Reading

The rule extractor abstains on essentially all real pilot lines.
Against proxy labels its recall is zero in both packs. That is a
real, useful negative result about the extractor, obtained without
human labeling time. It is not a real-chat precision/recall
measurement: the reference labels are the agent's own, decision-
heavy (186/468), and may overlabel. Human gold remains 0 valid
for these packs; proof stays 31.

Premise fates: fallen - owner delegation converts agent labels
into human gold; the rule extractor covers real lines. Survived -
proxy labels are useful for extractor diagnosis and disagreement
resolution at proxy weight. Undecided - proxy-vs-owner agreement
rate; it becomes measurable only if the owner ever labels a sample,
which is no longer required for the diagnosis above.
