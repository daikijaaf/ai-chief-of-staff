# Agent-Ready JP (agent-ready-jp-lab)

A diagnostic tool that measures how hard a website is for an AI agent to use, specialized for Japanese sites. Enter a URL and it fetches the top page, scores agent usability out of 100, and returns per-item evidence and improvement feedback (in Japanese). The same diagnostic also runs as a browser app (`web/`).

Note: this lab targets the Japanese market, and some bundled data (question panels, fixtures, check strings, and the feedback text itself) is in Japanese.

- **Who it is for**: site operators who want their site ready to be used by AI agents acting on users' behalf (search, purchasing, reservations), especially operators of Japanese e-commerce, finance, municipal, transport, media, and SaaS sites.
- **The Japanese specialization**: on top of general items (llms.txt, robots.txt AI-crawler policy, structured data, etc.), it scores barriers specific to Japanese sites: presence of furigana (phonetic name) fields, postal-code-to-address structure, prefecture selects, full-width/half-width input constraints, Japanese CAPTCHAs, machine readability of Japanese-era and Japanese-format dates and phone numbers, links to the legally required commerce disclosure page (Specified Commercial Transactions Act), and lingering Shift_JIS/EUC encodings.
- **Origin**: the structure and approach take public information about Ora's (ora.ai) agent-readiness diagnostic in the US as a reference (TechCrunch, 2026-12-02). The implementation is entirely original; no trademarks or wording are copied. That company's claim that "agents consume up to 45× the tokens on human-oriented sites" is their claim and is unverified. It is not used in this tool's scoring (G10 is a proxy measured with our own rough estimate).

## Results (three-layer reporting)

- **Layer 1 (outcomes)**: the unit of outcome is "a site whose diagnosis completed and was reported with per-item evidence". **8 sites** became outcomes in live measurement (table below). Failed fetch attempts are also recorded as failures (`results/measurement.md`).
- **Layer 2 (cost)**: cost per outcome. The measurement path uses no APIs at all, so API cost is 0. Cost is local computation and ordinary HTTP fetches only.
- **Layer 3 (breakdown)**: per-site scores and per-item evidence are all in `results/measurement.json` / `results/measurement.md`.

## Diagnostic items and weights (100 points total)

General items 60 points + Japanese-specific items 40 points. The weights are published as the specification (the same table is in `docs/generated/PRD.md`).

| ID | Class | Item | Weight | What it checks |
|---|---|---|---:|---|
| G1 | General | llms.txt present | 8 | Whether /llms.txt can be fetched and has substantive content |
| G2 | General | robots.txt AI-crawler policy | 8 | Whether 14 crawler types (GPTBot, ClaudeBot, Google-Extended, etc.) can fetch the top page |
| G3 | General | Structured data (JSON-LD etc.) | 7 | Whether JSON-LD exists and parses as JSON |
| G4 | General | Semantic HTML | 8 | Number of h1s, heading-hierarchy skips, landmarks, image alt attributes |
| G5 | General | meta description / OGP | 5 | Presence and length of description, og:title, etc. |
| G6 | General | Sitemap | 4 | Sitemap line in robots.txt or /sitemap.xml |
| G7 | General | Form labels and autocomplete | 6 | Label association rate; autocomplete rate on personal-information fields |
| G8 | General | CAPTCHA presence (general) | 4 | Whether the initial HTML shows traces of a CAPTCHA |
| G9 | General | Body text in initial HTML | 5 | Whether body text is available without executing JS (proxy for JS dependence) |
| G10 | General | Token efficiency (proxy for the agent tax) | 5 | Rough token count of the whole HTML ÷ rough token count of extracted body text |
| J1 | Japanese | lang="ja" declaration | 5 | Whether lang is ja on a Japanese page (non-Japanese pages are not judged) |
| J2 | Japanese | Character encoding (UTF-8?) | 5 | UTF-8 declaration vs. Shift_JIS/EUC etc. |
| J3 | Japanese | Japanese-specific form barriers | 10 | Furigana fields, postal-code structure, prefecture select, full/half-width constraints (inputmode/pattern) |
| J4 | Japanese | Absence of Japanese CAPTCHA | 4 | Signs of a Japanese CAPTCHA such as "enter the characters in the image" |
| J5 | Japanese | Low dependence on text inside images | 5 | Body-text volume relative to image count (text inside images cannot be read) |
| J6 | Japanese | Machine readability of dates and phone numbers | 6 | Share in ISO format, time elements, tel: links, international format (Japanese-era/Japanese formats lose points) |
| J7 | Japanese | Links to pages required for Japanese e-commerce | 5 | Links to the Specified Commercial Transactions Act page, privacy policy, contact, returns (judged only for commerce sites) |

### Scoring rules

- Each item is rated as a ratio (0–1); points = weight × ratio. Total score = round(100 × points earned ÷ sum of judgeable weights).
- **Items that cannot be judged are marked "not judgeable" and removed from the denominator; no score is guessed** (e.g. G7/J3 on a page with no form, J7 on a non-commerce site, J1 on a non-Japanese page).
- Rough token estimate (G10): 1 CJK character = 1 token; other runs of non-whitespace characters count 4 characters = 1 token. The same estimate is used for numerator and denominator, so it is meaningful as a ratio, not as an absolute count. The method is stated in every result report.

## Live results (fetched 2026-12-06, top page only)

| Site | Score | Token efficiency (×) | Main deductions |
|---|---:|---:|---|
| Yahoo! Shopping (major e-commerce) | 56 | 63.8 | No llms.txt, no structured data, no sitemap, no links to disclosure pages etc. |
| MUFG Bank (bank) | 61 | 8.2 | No llms.txt, form fields without labels, dates only in Japanese format, not machine-readable |
| Tokyo Metropolitan Government (municipality) | 66 | 28.3 | No llms.txt, no structured data |
| Keio Corporation (railway) | 62 | 6.8 | No llms.txt, no sitemap, date/phone machine readability |
| Yahoo! News (news) | 68 | 22.4 | No llms.txt, robots.txt rejects AI crawlers |
| SampleSaaS (SaaS) | 77 | 7.7 | Only the missing llms.txt |
| Vercel (overseas comparison) | 89 | 155.9 | Only token efficiency heavily deducted (huge HTML) |
| MongoDB (overseas comparison) | 78 | 68.8 | Form labels/autocomplete |

- llms.txt was missing on 7 of the 8 measured sites (only Vercel had one).
- Sites that could not be fetched (recorded as failures and replaced): Rakuten Ichiba (HTTP 200 but only a bot-block page), Amazon.co.jp (HTTP 202, no body), ZOZO, JR East, JR West, Tokyo Metro, JR Central, JR Kyushu, NHK News, Asahi Shimbun (all HTTP 403). Vercel timed out on the first attempt and succeeded on retry. Details are in the "sites that could not be fetched" section of `results/measurement.md`.
- Fetch conditions: presents a browser User-Agent, GET only, never submits forms. The only additional fetches are same-origin /robots.txt, /llms.txt, and the sitemap.

## Generating an agent-facing summary (llms.txt draft)

From the same analysis as the diagnosis, it can generate an llms.txt-format draft summarizing the site name, main sections, main links, and links to required information pages. The output states at the top that it is a **draft**. Example: [`results/sample-llms-draft.txt`](results/sample-llms-draft.txt) (generated from the sample site's top page).

## Diagnose → optimize → re-diagnose (effect measurement)

Diagnosis alone does not change a site. This repository includes an optimization layer that fixes the page without rebuilding it.

- **Automatic fixes** (`agent_ready_lab/optimize.py`): on the page's HTML, it only inserts elements and adds attributes. It never deletes or reorders existing elements and does not change the visible body text (verified by tests). Every fix is recorded in a change list, and content inserted by estimation is marked "draft / estimated".
  - Missing `lang` attribute → adds `lang="ja"` if Japanese text dominates (replaces a wrong value)
  - Character encoding: Shift_JIS / EUC-JP declarations are rewritten to UTF-8 (source encoding recorded). If there is no declaration, `<meta charset="utf-8">` is inserted. If the declaration exists only in headers, a note that the server-side Content-Type must change is left under "points needing human confirmation"
  - Missing meta description → inserts a draft extracted from the body (within 120 characters, preferring sentence boundaries). Missing `og:title` / `og:description` are also filled in
  - Missing JSON-LD → generates and inserts minimal structured data, WebPage (plus Organization if there are commerce signals), from the title, headings, and links. Existing invalid JSON-LD is not auto-fixed; it goes to the confirmation list
  - Forms: for inputs without labels, converts preceding label-like text into `<label for>`, or fills in an estimated `aria-label` from nearby text, placeholder, or field name. Estimates and adds `autocomplete` (postal code → postal-code, phone → tel, email → email, name → name, address → street-address, prefecture → address-level1) and `inputmode` (postal code → numeric, etc.)
  - Images: for images without alt, fills in a draft alt in the order title attribute → humanized file name → preceding heading. Images that cannot be estimated get no made-up alt; they are listed as confirmation items
- **Installation pack** (`pack` subcommand): outputs (a) the llms.txt draft, (b) a robots.txt AI-crawler policy proposal (as a diff against the current policy, with comments giving material for the allow/deny decision, but **the policy decision belongs to the site operator** and the proposal does not dictate it), (c) the fixed HTML, (d) the change list, and (e) an effect-measurement report, into one folder.
- **Effect measurement** (`effect` subcommand): fetches once, then scores before the fix / after the fix (same external conditions) / after applying the pack (a simulation assuming llms.txt publication + adoption of robots proposal A) on the same 17 items, and shows per-item changes.

Live measurement (sample SaaS, re-fetched 2026-12-07):

| Stage | Score |
|---|---:|
| At diagnosis | 77 |
| After page fixes | 77 (nothing left to fix on the page itself) |
| After pack application (assumed) | 88 (llms.txt) |

The remaining items are G4 (no h1), G10 (token efficiency), and J5 (dependence on text inside images), all on the manual side. Details: [`results/optimization.md`](results/optimization.md), the full pack: [`results/optimization-pack/`](results/optimization-pack/). For reference, the test fixture (bad example) rises 18 → 50 (after fixes) → 60 (after pack application).

### Separating out items that need manual work

Items that still do not pass on re-diagnosis are separated with reasons. Typical examples: removing a CAPTCHA (a business decision), eliminating JS-rendering dependence (a server-side change), generating a sitemap (needs the full URL list), adding a furigana field or turning prefecture into a select (a form design change), and publishing robots.txt / llms.txt itself (the operator's decision and server configuration). Optimization output is a **draft** and needs human confirmation before publication.

## Business model (performance-based fees)

The full machinery for running this service on performance-based fees is in `agent_ready_lab/business/`. Performance fees hold up only when "outcomes are measurable, a baseline exists, changes leave evidence, and the calculation is reproducible".

### Outcome definitions (only these 2 metrics are billable)

| Metric | Definition | How it is measured |
|---|---|---|
| Agent task completion rate | The share of the target site's main tasks (industry templates: e-commerce / SaaS / travel, 4 tasks each) that a machine can achieve | Limited crawl of the site (GET only, page cap configurable), judged deterministically. The basis for judgment (which page, what was seen) is recorded for every task. Tasks that cannot be judged are removed from the denominator |
| AI citation / recommendation rate | The share of model answers to a fixed industry question panel (20 questions each, fixed and version-controlled in the repository) in which the target brand appears as a "recommendation" (mention rate also reported) | Running against a real model (claude-haiku-4-5, via an Anthropic helper) is opt-in; cost is estimated before running, and it does not run if the estimate exceeds the cap. A dry run that only judges recorded answers is also possible |

The diagnostic score (17 items) is **not billable**. The score is a work tool; outcomes are measured by "can an agent complete the task" and "does AI recommend it". Revenue itself is also not an outcome, because revenue is strongly affected by factors on the target site's side (price, advertising, competitors) and the optimization's contribution cannot be separated.

### Fairness safeguards

- Question panels and check definitions are version-controlled. At each measurement, the check-definition version (a hash computed from items and weights), panel version, crawl cap, and model name are frozen into the measurement record.
- If even one condition differs between baseline and re-measurement, the comparison automatically becomes "not comparable", and no fee is calculated from that difference.
- Changes applied by optimization are automatically accumulated in a per-engagement evidence log (append-only): "when, what was changed, which metric it is expected to affect".
- Fee calculation (fixed fee + improvement points per metric × unit price, cap applied, deterioration not billed, outside the measurement period excluded) outputs all inputs and intermediate steps. With the frozen measurement records, a third party can recompute the same amount. What can be shown if a fee is disputed is this evidence, the frozen records, and the calculation detail.

### Live sample (sample SaaS, placeholder contract terms)

One engagement was run under placeholder terms: fixed fee ¥100,000, task completion rate ¥5,000/pt, citation/recommendation rate ¥8,000/pt, cap ¥500,000, period 2026-12-01 to 2027-03-31 ([`results/business/`](results/business/)).

- Baseline: diagnosis 77, task completion rate 100% (3 judgeable tasks; the application-form task was not judgeable because no matching form was in crawl range), citation panel live run 1: mention rate 80% (16/20), recommendation rate 20% (4/20)
- Re-measurement (optimization applied to the top page is a simulation; citation panel is live run 2): task completion rate 100%, recommendation rate 10%
- Fee: **¥100,000** (fixed fee only. Task improvement +0.00 pt; citation −10.00 pt, deterioration excluded from billing)
- Citation panel API cost actuals: US$0.0823 total for 2 live runs (cap US$1; pre-run estimate cap was US$0.0414 per run)

Sample report: [`results/business/report.md`](results/business/report.md); calculation detail: [`results/business/fee-example.md`](results/business/fee-example.md).

### Business limitations (honest disclosure)

- **The citation/recommendation rate moves even if the site does not change.** In the live measurement above, it moved 20% → 10% on an unchanged site. This is variation from model version and timing, and cannot be separated from the optimization's effect. Contracts need to separately define how measurement runs are taken (e.g. averaging multiple runs).
- The task completion rate is a **proxy measurement** based on static-HTML reachability and machine identifiability. It is not the actual agent success rate. Screens that appear only after login or JS execution are not measured.
- Citation judgment (mention/recommendation) is a deterministic heuristic based on brand-name occurrence and recommendation phrasing. It misses paraphrases and context-based recommendations.

## Usage (Python CLI)

Python 3.12, standard library only. No API key needed (only live citation-panel runs use the Anthropic helper).

```bash
python -m agent_ready_lab diagnose https://example.co.jp/
python -m agent_ready_lab diagnose https://example.co.jp/ --json-out report.json --md-out report.md
python -m agent_ready_lab generate https://example.co.jp/ --out llms-draft.txt
python -m agent_ready_lab optimize https://example.co.jp/ --out page-optimized.html
python -m agent_ready_lab pack https://example.co.jp/ --out-dir pack/
python -m agent_ready_lab effect https://example.co.jp/ --md-out effect.md
python -m agent_ready_lab batch        # save live measurements from agent_ready_lab/sites.json into results/
python -m agent_ready_lab docs         # regenerate docs/generated/
python -m unittest discover -s tests   # tests (no network needed)
```

Performance-fee business module (`biz` subcommand):

```bash
python -m agent_ready_lab biz engagement-add --store results/business client --url https://example.co.jp/ --industry saas --brand-terms "example, example.co.jp" --fixed-fee 100000 --unit-price task_completion=5000 --unit-price citation_recommendation=8000 --cap 500000 --period-start 2026-12-01 --period-end 2027-03-31
python -m agent_ready_lab biz measure --store results/business client --kind baseline --citations live --budget-usd 1
python -m agent_ready_lab biz measure --store results/business client --kind remeasure --optimize-top --citations live --budget-usd 1
python -m agent_ready_lab biz fee --store results/business client --json-out fee.json
python -m agent_ready_lab biz report --store results/business client --out report.md
```

## Web app (`web/`)

A single-page app of static files only. No build needed; open `web/index.html` in a browser or place it on any static hosting.

- **Browser-run diagnosis**: enter a URL and it tries to fetch it. However, most sites cannot be fetched from a browser due to CORS. In that case it automatically switches to "paste HTML to diagnose" (stated in the UI as the specification). Check items and weights are identical to the Python side; **the canonical definition is the Python module (`agent_ready_lab/checks.py`), and `web/checks.js` is its port**.
- **Measured samples**: bundles the Python side's live results (`results/measurement.json`), openable from the app. Regenerate with `python web/build_data.py`.
- **Fixture self-diagnosis mode**: bundles good/bad example HTML and scores them on the spot against expectations (good example 85+, bad example 50 or below, same as the Python tests). Verification record: run in headless Chromium, good example 97 points, bad example 18 points, and **all 17 items' ratios matched the Python implementation**. For optimization too, `web/build_data.py` bundles the Python side's expected values (scores after fixes and after pack application, changed items, whether encoding conversion occurred), and the same screen confirms the match (verification record: good example 97 → 97 → 97, bad example 18 → 50 → 60, exact match).
- **Optimization (browser-run)**: press "optimize" on diagnosed HTML and it shows, inside the browser, the fixed HTML (downloadable), the change list, the split between items handled by the installation pack and items needing manual work, and re-diagnosis before/after/after-pack. Deterministic processing only; no LLM. Measured samples are excluded because their HTML is not bundled.
- **In-browser LLM (optional, opt-in)**: loads Transformers.js (CDN) + LiquidAI LFM2.5-1.2B-JP-202606-ONNX, WebGPU-quantized (model_q4f16.onnx, about 744MB). Before starting, it displays the download size, storage location (the browser's Cache API), how to delete it, and the model's source and license (LFM Open License v1.0), and downloads only if the user explicitly starts it. Its roles are (a) auxiliary judgment of navigation and label clarity (explicitly marked as LLM judgment, shown separately from the deterministic score) and (b) llms.txt draft generation only; **the deterministic score is complete without the LLM**. Main targets are Chrome/Edge desktop (WebGPU); other environments are shown as "unverified".
- **Honest display**: in-browser LLM output is not included in the Python side's live results. Model files are fetched from Hugging Face's CDN (no claim of "nothing is sent externally" is made). Pasted HTML and diagnosis results are processed inside the browser and not sent externally, but URL diagnosis accesses the target site directly.
- **LLM integration verification status**: in this development environment, the headless test browser could not reach the external CDN, so **model loading and inference are unverified**. The existence of the model repository and the `onnx/model_q4f16.onnx` file was confirmed via the Hugging Face API. The deterministic check side (items, scoring, draft generation) is verified in a real browser as described above.

## Honest limitations

- **No JS rendering.** The absence of body text in the initial HTML is itself a diagnostic item (G9). The score is a static-HTML proxy evaluation, not the agent task success rate itself.
- **Top page only.** The state of lower pages is unknown.
- Token counts are the simple rough estimate above, not any model's actual token count.
- Many major Japanese sites reject fetches from non-browsers with 403 or bot-block pages (as in the failure records). Evaluation covers what could be fetched.
- URL diagnosis in the browser app is constrained by CORS. Paste-based diagnosis is the reliable path.
- In-browser LLM output is unverified generated text. Do not use it beyond auxiliary judgment and drafts.
- **Optimization output is a draft.** Descriptions, alt text, and structured data include estimates. Human confirmation is required before publication. Server-side settings (publishing robots.txt, Content-Type headers, sitemaps) and eliminating JS-rendering dependence are outside optimization and separated as manual work.
- After-pack scores are simulations (assumptions). The actual site has not changed.
- The performance-fee live sample is a single engagement (sample SaaS) under placeholder contract terms. Re-measurement tasks/diagnosis simulate optimization applied to the top page, not changes to the real site (only the citation panel was measured on the real site with a real model).

## Documents

- Requirements, design, tests, traceability: `docs/generated/` (regenerate with `python generate_docs.py`; do not edit by hand)
- CI: `.github/workflows/test.yml` (runs tests on Python 3.12)

## License

MIT ([`LICENSE`](LICENSE)). Contains no trademarks or wording from Ora, which served as a structural reference.

---

Large generated artifacts omitted from this copy; regenerate with `python generate_docs.py`.
