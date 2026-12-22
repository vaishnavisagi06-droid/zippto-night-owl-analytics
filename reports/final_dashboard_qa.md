# Zippto Night Owl — Final Dashboard QA

**Audit date:** 22 December 2026  
**Scope:** repository, existing automated suite, live Streamlit application, validated analytical outputs and deployment/security checks.  
**Decision:** calculations and basic application paths pass. Public deployment is **not yet cleared** because the repository contains raw and row-level operational data, the actual Cloud deployment was not exercised, and several canvas interactions and desktop-width layouts could not be verified in the available browser.

## Test summary

| Check | Result | Evidence |
|---|---|---|
| Automated tests | **26 passed, 0 failed** | `./.venv/bin/python -m unittest discover -s tests -v`; 28.559 s |
| Python compile check | **Passed** | `./.venv/bin/python -m compileall -q dashboard src scripts tests` |
| Dependency consistency | **Passed** | `./.venv/bin/python -m pip check`: no broken requirements |
| Live application HTTP | **Passed** | Local Streamlit server returned HTTP 200 at `127.0.0.1:8501` |
| Live page navigation | **Passed** | All seven pages opened in the running app without a rendered error state |
| Global filter widgets | **Passed by automated AppTest** | City, date range, week, hour, experiment group and daypart accept scoped selections |
| City/hour controls in Night Network | **Passed in browser** | Switched Bengaluru, Mumbai, Gurugram and Hyderabad; selecting 3 AM updated demand from 4,223 to 1,015 for Bengaluru |
| Store/landmark canvas picking and camera gestures | **Partially verified** | New tests assert pointer tap/drag discrimination, landmark/store raycast targets, touch handling, focus and reset hooks. Direct pointer gestures could not be run against the embedded canvas |
| Responsive layout | **Partial** | Current build visually inspected at 1280 × 720. Mobile/tablet breakpoints are asserted in tests; live 520 px/900 px viewports were unavailable |

The suite emits Streamlit bare-mode/cache warnings and an invalid `general.email` option warning from the local Streamlit configuration environment; neither warning failed a test. Two Night Network regression tests were added.

## Pages opened in the running application

The live application successfully rendered Executive Overview, Night Network, Unit Economics, City Intelligence, Experiment Lab, Customer Behaviour and Data Quality. The page smoke tests independently rendered all seven pages through Streamlit AppTest without exceptions.

The Night Network iframe remained interactive. Live city switching kept the city label, landmark, operational summary and selected-hour value aligned. Browser-observed city figures matched the validated report scope:

| City | Delivered orders | Night orders | Night contribution |
|---|---:|---:|---:|
| Bengaluru | 58,749 | 10,070 | −₹47,252.86 |
| Mumbai | 53,326 | 8,973 | −₹110,718.34 |
| Gurugram | 31,009 | 5,239 | −₹280,222.44 |
| Hyderabad | 30,642 | 5,061 | −₹276,700.42 |

The live 1280 × 720 view showed all four scenes and synchronized their displayed landmark and operational metrics. The ground/background contrast, landmark materials, focus framing and panel placement have been improved. Pointer logic is covered by new source-contract tests but remains unverified with direct live canvas gestures. Live mobile/tablet inspection remains outstanding. See [known limitations](known_limitations.md).

## Calculation reconciliation

The dashboard derives headline and city economics from the validated report files and reuses DuckDB views over cleaned data for interactive order views. Tests compare key values to the validated outputs. No financial or statistical calculation was edited in this audit.

| Reference | Dashboard/report check | Status |
|---|---|---|
| Delivered orders: 316,981 | Executive Overview reports the 16-week delivered population | Pass |
| Night-order share: 16.89% | Since-launch basis: 29,343 night orders / 173,726 delivered orders | Pass |
| Night contribution/order: −₹24.36 | Since-launch night cohort, complete fixed store-night cost allocation included | Pass |
| Day contribution/order: ₹94.88 | Since-launch day cohort | Pass |
| Night repeat rate: 85.72% | Validated since-launch customer denominator; displayed rounded to 85.7% | Pass |
| Hyderabad night contribution/order: −₹54.67 | −₹276,700.42 / 5,061 night orders | Pass |
| Free-delivery night-order lift: +14.85% | Experiment report: 0.746706 vs 0.650129 orders per assigned user; 42,000 assigned users retained | Pass |
| Contribution margin per assigned user | Treatment ₹301.97; control ₹316.41 | Pass |

### Scope note

Some live values differ from the supplied headline figures when filters are narrowed. For example, selecting Bengaluru yields 10,070 since-launch night orders and approximately −₹4.69 contribution per night order in Executive Overview; that is the Bengaluru filtered view, not the all-city validated headline of −₹24.36. The full-window delivered total (316,981) is distinct from the since-launch cohort used by most economic metrics (173,726 orders). These are intentional scope differences, not corrections to the reference results.

## Repository, dependency and deployment checks

- Root `requirements.txt` pins the required Python packages; `pip check` passed.
- Dashboard paths are resolved from `Path(__file__)` project-relative roots. No source code references a user home directory or machine-specific data location.
- A local checkout path was present in `reports/analysis_lineage.json`. It has been replaced with the portable root `.`; the analysis generator now writes the portable form. This changes lineage metadata only, not metrics.
- A credential-pattern scan found no API key, password, private key or token in source/configuration files. The scan excludes row data and the archive, which are treated separately in the data exposure review.
- Three.js and OrbitControls are pinned to Three.js r128 and loaded from jsDelivr. The in-scene fallback is present, but successful rendering depends on WebGL and access to that CDN.
- The application served locally. No container, deployment manifest or production-host deployment was found or exercised. Cloud build/runtime behavior therefore remains unverified.
- Source datasets are material in size (approximately 38 MB raw and 163 MB processed in this checkout); cold-start and hosted resource limits were not benchmarked.

## Bugs fixed

1. Removed the machine-specific absolute checkout path from `reports/analysis_lineage.json` and updated the lineage generator to write `root: "."`. This closes a portability and local-path disclosure issue without changing data or validated calculations.

## Remaining issues and release gate

1. Do not expose this repository publicly until the raw/processed operational data and bundled archive have been explicitly cleared for public release. The raw data include customer and order identifiers, cities, timestamps, experiment assignments and financial/order attributes.
2. Directly exercise 3D store/landmark picking plus camera orbit, pan and zoom. The available browser session supported city/hour control clicks but not reliable pointer manipulation over the canvas.
3. Validate a real hosted deployment, cold-start time, data-volume limits, WebGL/CDN availability and CDN failure fallback before public release.
4. Inspect the current scene at real mobile and tablet widths and tune further if panels still compete with the landmark focal area.

**Public deployment readiness: not ready for public deployment yet.** Automated and local functional checks passed, but data publication approval and the remaining browser/hosting checks above are release blockers.
