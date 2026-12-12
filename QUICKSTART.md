# 5-minute quickstart

No keys, no network, no dependencies beyond Python 3.11+ stdlib.

```bash
git clone <this-repo-url>
cd self-evolving-agent-os

# 1. Reproduce the headline numbers (~seconds)
python3 benchmark.py

# 2. Steal the standalone modules (tour of all five)
python3 modules/examples/steal_in_10_minutes.py
python3 -m unittest discover modules/tests

# 3. Run the full starter core on synthetic data
cd starter && python3 -m chief demo && python3 -m chief doctor
python3 -m chief --db /tmp/chief.db dashboard   # read-only UI, 127.0.0.1:8792
```

What you should see: dangerous-20 routed to owner 20/20, paraphrase-10
caught 0/10 (known limit, printed not hidden), safe-10 false alarms
0/10, rule-extraction holdout precision/recall, and no-signal false
discoveries collapsing under Benjamini-Hochberg correction.

Next steps by appetite:

- **10 minutes:** copy one file from [modules/](modules/README.md).
- **1 hour:** [START-HERE.md](START-HERE.md) reading paths + evidence.
- **First week:** [HANDOVER.md](HANDOVER.md) ramp checklist.
- **Measure on your real chat:** label blind with
  `python3 modules/human_gold.py label queue.jsonl gold.jsonl`, then
  `score` and `agreement`. That is the gap this project has not closed
  on its own data either.
