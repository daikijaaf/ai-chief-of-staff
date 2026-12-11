# user-spend-model-lab

**Theme: where and how users spend their time and money each month on purchases (tangible and intangible alike)**

Note: this lab targets the Japanese market, and some bundled data (category labels, taxonomy documents) is in Japanese.

v2: rebuilt with the same design method as the author's existing model, **Content Taxonomy Explorer** (built on Google Apps Script): hierarchy × attribute labels × coefficient allocation × recomputation verification. The v1 approach ("classify 338 synthetic purchase records on two axes") was retired.

**Honest premise about the data**: the only measured inputs in this model are the published figures from the 2024 Family Income and Expenditure Survey (the anchors). Leaf-level amounts, counts, and times are all **estimates** produced by allocating the anchors with attribute labels and coefficients; they are not measurements. Every coefficient is an assumption, with a stated reason for each value. No measured anchor could be obtained for the time side, so time figures are estimates inside the coefficient model only.

## Precision: comparison with the Explorer

| Metric | Content Taxonomy Explorer | v1 (retired) | v2 (this version) |
|---|---:|---:|---:|
| Leaves | 136 | (15 classes) | **1,376 (10.1×)** |
| Hierarchy | 4 levels | 2 axes | 5 levels (nature → domain → category → item → purchase form) |
| Attribute groups | 39 | 0 (axes only) | **39** (136 labels) |
| Labeling coverage | (shown in UI) | - | **100%** (53,664 cells; of these, 12,384 cells = 23.1% carry a provisional flag, with reasons) |
| Measured anchors | Usage time for 6 behavior classes | 10 reference expense categories (not used in the model) | **70 points** (households of 2+: 50 middle categories + 10 major categories; single-person: 10 major categories) |
| Numeric fields per leaf | 5 | - | **7** (amounts × 2 household types, count, amount per purchase, purchase time, consumption time, share of total) |
| Recomputation match checks | 680/680 | none | **9,894/9,894 (14.6×, all matching)** |
| Interface | Apps Script (change coefficients → recompute) | none | Static HTML Explorer (search, filter, compare, change coefficients → recompute) |

Against the goal of "10× the Explorer", leaf count reached 10.1× and verification checks 14.6×. Attribute groups are equal at 39, and labeling covers 100% of cells.

## Results (three-layer reporting)

### Layer 1: outcome count and achievement rate

The unit of outcome is **"a leaf value independently recomputed from coefficients and labels that matches the stored value"**. Recomputation uses an independent implementation that shares no calculation code with the model.

- Current value: **9,894 of 9,894 matching (achievement rate 1.000)** — 7 fields × 1,376 leaves, plus hierarchy totals and anchor reconciliation (`output/verification.json`)
- Classifier gold check (the retained v1 mechanism): of 34 records, item accuracy 1.000 and leaf accuracy 1.000. However, the gold labels are the author's own expected labels, **not third-party human confirmation** (`data/LABELING.md`)

### Layer 2: cost per outcome (processing cost)

No external APIs are used, so monetary cost is ¥0. The full pipeline (model computation, recomputation verification, evaluation, Explorer generation, document generation) runs in about 9 seconds measured (standard library only; openpyxl for xlsx generation).

### Layer 3: usage and intermediate indicators

- Continuing expenditure the person does not actively operate (S2) is ¥61,296 per month, **20.4%** of total spending (allocation for households of 2+). This is the v2 form of what v1 wanted to see: "money that goes out without being operated"
- Reconciliation against major-category anchors: model totals differ from published figures by −¥2 to +¥1 per category, due to rounding of middle categories on the published side (recorded)
- Totals: households of 2+ ¥300,244 (published total ¥300,243); single-person ¥169,549 (published ¥169,547). Both differences are rounding on the published side

## Structure

- **Hierarchy** (canonical text in `docs/TAXONOMY.md`, machine-readable in `data/hierarchy.json`): level 1 spending nature (2) → level 2 domain (13) → level 3 category (35) → level 4 item (314) → level 5 leaf = item × purchase form (1,376). Purchase forms split only combinations of channel, payment, and decision-making that actually exist; there is no padding
- **Attributes**: 39 groups, 136 labels. The 9 groups with no counterpart in published statistics (bias/preference groups) carry a provisional flag plus a reason on every cell
- **Anchors**: `data/anchors.json`. Published figures from the Statistics Bureau of Japan, "Family Income and Expenditure Survey [Income and Expenditure] 2024 annual average results" (with source, URL, and retrieval date)
- **Coefficients**: `data/coefficients.json`. All assumptions, each with a reason

## How to run

```bash
python build_taxonomy.py        # regenerate hierarchy data (data/hierarchy.json)
python -m spend_lab model       # coefficient model computation + workbook generation
python -m spend_lab verify      # check all values by independent recomputation
python -m spend_lab evaluate    # classifier gold check
python -m spend_lab explorer    # generate the Explorer page (site/explorer.html)
python -m spend_lab docs        # regenerate docs/generated/
python -m spend_lab all         # everything
python -m unittest discover -s tests   # 24 tests
```

Runs without an API key.

## Outputs

- `site/explorer.html`: Explorer page (single file). Hierarchy expansion, search, attribute filters, leaf comparison (up to 3), coefficient panel (edit and recompute immediately)
- `output/model_v2.json`: all leaf values, hierarchy totals, and anchor reconciliation
- `output/verification.json`: recomputation match results (9,894/9,894)
- `output/model_summary.md`: level-1 and domain allocations and the anchor reconciliation table
- `output/spend_model.xlsx`: workbook (Summary / Anchors / Hierarchy / Leaves / Attributes / Coefficients / Verification)
- `output/evaluation.json`: classifier gold evaluation and mismatch list

## Documents

- `docs/TAXONOMY.md`: canonical taxonomy (human-readable version)
- `data/LABELING.md`: how attribute labels and gold labels are assigned, and the provisional-flag rules
- `docs/generated/`: BRD, PRD, SDD, TSD, and TRACEABILITY, auto-generated

## Known limitations

- Leaf amounts and times are estimates, not measurements. Only the anchors are measured
- Rent leaf amounts are an allocation within the survey's average picture (which includes owner-occupier households), not a typical rent for renter households
- Middle categories for single-person households are not published, so the single-person model allocates from major categories. Single-person education is a negligible published ¥9 per month, so single-person amounts on education leaves are effectively zero
- Item-level spending amounts (the item classification table in the survey annual report) exist on e-Stat, but could not be obtained mechanically with sources attached, so anchors stop at the middle-category level
- No measured anchor for the time side (Survey on Time Use and Leisure Activities) has been obtained yet

---

Large generated artifacts omitted from this copy; regenerate with `python build_taxonomy.py && python -m spend_lab all` (this also restores `data/hierarchy.json`, which the tests require).
