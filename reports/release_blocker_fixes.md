# Zippto Night Owl — Release Blocker Fixes and Data Safety Audit

**Audit date:** 22 December 2026  
**Scope:** Night Network composition and interaction hooks, responsive styling, existing repository file inventory, public-release data exposure and automated checks.  
**No data files were published or deleted. No analytical calculations or validated report values were changed.**

## Issues fixed

### Night Network appearance and layout

- Reduced scene over-lighting and changed the site plane to a dark, unlit material so landmarks separate from the ground and glass skyline.
- Darkened the streets and differentiated stone, roof, glass and brass materials. Added façade apertures and a columned pediment to the Vidhana Soudha reconstruction; emphasized the main landmark’s gold selection ring.
- Tightened the initial and focus camera framing. Focus now approaches the selected city landmark/store more closely.
- Removed the small geographic disclaimer that crossed the header controls. The surrounding Night Network caption and methodology still state that nodes/connections are schematic and landmarks illustrative.
- Compressed the four KPI panels into a mobile row, constrained the scene side card, and added narrow-width rules for the scene timeline/controls. Existing Streamlit table containers now allow horizontal overflow instead of clipping it.

### 3D interactions

- Replaced click-only picking with pointer down/move/up selection. A tap/click selects the nearest store or landmark; a pointer movement over 7 px is treated as a camera gesture and does not select an object.
- Enabled camera pan and zoom explicitly. OrbitControls retains rotation and damping; the canvas disables browser touch gestures so one-finger rotation and multi-touch controls can reach the scene. Reset view remains available.
- A picked landmark now uses its own focus target and updates the landmark detail card. City changes clear the selected landmark and store and reset the hour, keeping scene state synchronized.
- Added tests covering tap-versus-drag selection hooks, raycast targets, landmark focus, touch handling, responsive breakpoints and camera controls.

## Live inspection

The local Streamlit dashboard was launched at `http://127.0.0.1:8501/`. The live interface was inspected at a **1280 × 720 desktop-sized viewport**. I switched through Bengaluru, Mumbai, Gurugram and Hyderabad and checked each rendered landmark and its live city totals. The mobile and tablet CSS breakpoints are present and asserted by automated tests, but the available live browser did not expose controllable 520 px and 900 px viewport sizes. Camera gestures and canvas object selection were validated at the source/test-contract level; direct pointer manipulation of the embedded WebGL canvas could not be exercised in this browser session.

Observed landmarks: Vidhana Soudha’s stepped civic mass, central dome and columned front; Mumbai’s Gateway arch with the bridge/harbour composition; Gurugram’s commercial pavilion and glass skyline; Hyderabad’s Charminar silhouette with four minarets. All are code-built illustrative reconstructions. Store markers and connections remain schematic; no GPS/routes are claimed.

## Public-release file classification

This classification is about the content visible in this checkout, not permission to redistribute it. No source license, data license, owner consent or public-release approval was found that establishes permission for the project or its dataset.

### A. Safe to publish from a data-exposure perspective

These files contain application/analysis code, dependency declarations, or third-party license notices and do not embed the observed row-level customer/order tables:

- `dashboard/app.py`
- `dashboard/components/**`
- `dashboard/pages/**`
- `dashboard/styles/**`
- `dashboard/utils/**`
- `src/**`
- `scripts/**`
- `sql/**`
- `tests/**`
- `requirements.txt`
- `dashboard/THIRD_PARTY_NOTICES.md`

This is not an intellectual-property or license clearance. The code still needs the project owner’s normal source review before redistribution.

### B. Requires data-owner/business permission before publication

These files have aggregate, cost, schema or internal-methodology content rather than direct row-level customer records, but can disclose commercial performance, experiment outcomes, operating costs, internal decisions or data structure:

- `docs/**`, including the cleaning decisions and unresolved-decision record
- `data/raw/cost_sheet.json` and `data/raw/cost_rider_by_hour.csv` (unit costs and financial assumptions)
- `data/raw/stores.csv` and `data/raw/riders.csv` (operational identifiers and city assignments)
- `data/raw/questions.md` and `data/raw/README.md`
- `data/processed/pipeline_summary.json` (aggregate population and cleaning counts)
- `reports/answer_table.csv`, `reports/answer_table.md`, `reports/city_economics.csv`, `reports/hourly_economics.csv`
- `reports/experiment_metrics.csv`, `reports/experiment_weekly.csv`, `reports/experiment_randomization.csv`, and `reports/experiment_visuals/**`
- `reports/analysis_lineage.json` and `reports/experiment_lineage.json` (input/output hashes and run metadata)
- `reports/**` audit, review, validation and methodology documents

The experiment and economics reports contain no customer ID columns in their inspected schemas, but their values are business-sensitive. Aggregate does not mean approved for public release.

### C. Keep private; do not include in a public repository or public build

These files contain row-level operational records, persistent identifiers, dates/times, financial/order fields, source-row linkage or a bundled copy of raw data:

- `data/raw/orders.csv` — 340,249 rows; order/customer/store/rider IDs, city, timestamp, status, GMV, discount, delivery fee, delivery measures and test flag
- `data/raw/customers.csv` — 42,000 rows; customer ID, city and signup date
- `data/raw/experiment_assignment.csv` — 42,000 rows; customer ID, experiment group and assignment time
- `data/processed/orders_clean.csv` — 335,647 cleaned row-level orders, including IDs, original/normalized city and timestamps, and provenance
- `data/processed/row_disposition.csv` — 340,249 row-level source dispositions and canonical-row references
- `data/processed/refund_linkage.csv` — 10,128 refund rows linked to parent order IDs and refund GMV
- `data/processed/refund_duplicate_review.csv` — refund IDs, source rows and financial fields
- `data/processed/duplicate_group_review.csv` — duplicate order IDs and source-row references
- `data/processed/quarantined_conflicts.csv` — currently zero records, but it is a row-level conflict artifact and should stay private if populated
- `data/processed/store_night_calendar.csv` — store IDs, dates, order counts and allocated costs by store-night
- `1797833337810-zippto_night_owl_v1.1.zip` — archive contains `orders.csv`, `customers.csv`, `experiment_assignment.csv`, store/rider dimensions, cost files and questions; 8.7 MB compressed / about 39.4 MB uncompressed
- `.venv/**` and all `**/__pycache__/**` — local environment and bytecode; unnecessary for a source release and should be excluded

The raw customer table does not have email, phone or person-name columns. That finding does not establish that customer IDs are anonymous or that the records are synthetic. Treat customer/order identifiers and row-level activity as sensitive until the owner confirms data status and release permission.

## Credentials and repository hygiene

- A credential-pattern scan across source and configuration did not find apparent API keys, passwords, private keys or tokens. This is a pattern scan, not a guarantee that every possible credential format is absent.
- No `.env*` or `secrets.toml` file was found in the inspected project paths.
- No `.git` directory or `.gitignore` file is present in this checkout. There is no tracked-file boundary or ignore policy to rely on. Before any public repository is created, explicitly stage only the approved file set and exclude the private groups above. This audit did not create a repository, publish files, or delete files.
- `reports/analysis_lineage.json` now stores the root as `.` rather than a local user path; the lineage generator matches. No other user-home paths were found in the checked project files.

## Tests

- Full existing and added suite: **26 passed, 0 failed** using `./.venv/bin/python -m unittest discover -s tests -v` (28.559 s).
- The two added Night Network tests cover tap-versus-drag selection logic, raycast target sets, landmark focus, touch-action handling, responsive breakpoints, pan/zoom toggles and reset/focus controls.
- Python `compileall`: passed.
- Embedded scene JavaScript: extracted from generated HTML and passed `node --check`.
- `pip check`: passed; no broken requirements.
- Local dashboard HTTP response: **200**.
- Non-fatal Streamlit bare-mode and local `general.email` configuration warnings remain.

## Remaining blockers

1. Public release requires written data-owner approval or an approved data-removal/aggregation plan for categories B and C. No redistribution permission is inferred here.
2. Verify real canvas taps, camera orbit/pan/zoom/reset and touch gestures in a browser that permits pointer-level interaction with the iframe.
3. Inspect current rendering at actual tablet and phone dimensions; only the 1280 × 720 browser viewport was available for live visual inspection in this pass.
4. Confirm hosted WebGL/CDN behavior and cold-start/resource constraints before making the app public.
