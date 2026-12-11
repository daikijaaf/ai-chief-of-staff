# Execution records (real-model runs)

The per-question execution records of the R3 real-model path are kept
in two archives in this folder, so the full record set is published
without splitting it across hundreds of small uploads:

- `runs.zip`: 82 answer-generation records (one JSON per question and
  mode: timestamp, model ID, full prompt, output, token usage).
- `checks.zip`: 51 stage-2 support-check records from the tuning
  pilot, the probe, and the confirmation-split measurement.

The per-item reader verdicts are in `reader_verdicts.json`, and the
aggregated results are in `stage2_results.json` / `stage2_results.md`.
The archives were created on 2026-12-06 from the run outputs of the
same day; their contents are the records as produced, unedited.
