# GitHub public-release safety audit

**Review date:** 22 December 2026  
**Repository:** local project directory; no GitHub remote exists  
**Release status:** Preparation only. No GitHub repository was created and nothing was pushed.

## Executive assessment

Following the project owner's explicit instruction, the repository is prepared to include the provided example assignment inputs, cleaned data, experiment outputs, reports, SQL, scripts and dashboard assets. The provided schemas contain pseudonymous customer/order/rider/store identifiers, but no direct contact fields, addresses or GPS coordinates. Pattern scans found no email-like or telephone-like values in the raw CSVs.

No dataset license or redistribution terms were found in the supplied files. The owner has directed publication of this example assignment project; that does not establish broader reuse rights for third parties. The repository includes the provided data for this project while disclosing that downstream use remains subject to the original assignment source's terms.

The `.gitignore` excludes local environments, credentials, local databases, temporary render output and caches. It does not ignore the authorized `data/raw/`, `data/processed/`, `docs/` or `reports/` project content.

## A. Authorized for this project release

The following are included in the local release commit under the project owner's direction. Raw and processed records contain pseudonymous identifiers and data-derived operational values; their inclusion is intentional for project reproducibility, not a claim that unrelated third-party data can be reused:

- `README.md`, `.gitignore`, `requirements.txt`
- `dashboard/app.py`, `dashboard/__init__.py`
- `dashboard/components/__init__.py`, `dashboard/components/charts.py`, `dashboard/components/night_network.py`, `dashboard/components/ui.py`
- `dashboard/pages/__init__.py`, `dashboard/pages/city_performance.py`, `dashboard/pages/customer_behaviour.py`, `dashboard/pages/data_quality.py`, `dashboard/pages/experiment_analysis.py`, `dashboard/pages/night_network.py`, `dashboard/pages/overview.py`, `dashboard/pages/unit_economics.py`
- `dashboard/styles/main.css`, `dashboard/utils/__init__.py`, `dashboard/utils/data.py`, `dashboard/utils/filters.py`, `dashboard/utils/formatting.py`
- `dashboard/.streamlit/config.toml` (theme and app settings only; no secrets found)
- `dashboard/THIRD_PARTY_NOTICES.md`
- `scripts/clean_pipeline.py`
- `sql/schema.sql`, `sql/business_questions.sql`, `sql/validation.sql`
- `src/analytics/business_metrics.py`, `src/analytics/run_analysis.py`, `src/analytics/unit_economics.py`
- `src/experimentation/bootstrap.py`, `src/experimentation/experiment_pipeline.py`, `src/experimentation/metrics.py`, `src/experimentation/novelty_analysis.py`, `src/experimentation/randomization.py`, `src/experimentation/statistical_tests.py`
- `tests/test_clean_pipeline_outputs.py`, `tests/test_dashboard.py`, `tests/test_experiment_pipeline.py`, `tests/test_night_network.py`
- `reports/github_public_release_audit.md`
- `data/raw/README.md`, `data/raw/cost_rider_by_hour.csv`, `data/raw/cost_sheet.json`, `data/raw/customers.csv`, `data/raw/experiment_assignment.csv`, `data/raw/orders.csv`, `data/raw/questions.md`, `data/raw/riders.csv`, `data/raw/stores.csv`
- `data/processed/duplicate_group_review.csv`, `data/processed/orders_clean.csv`, `data/processed/pipeline_summary.json`, `data/processed/quarantined_conflicts.csv`, `data/processed/refund_duplicate_review.csv`, `data/processed/refund_linkage.csv`, `data/processed/row_disposition.csv`, `data/processed/store_night_calendar.csv`
- `docs/analysis_plan.md`, `docs/data_dictionary.md`, `docs/data_quality_audit.md`, `docs/data_relationships.md`, `docs/unresolved_decisions.md`
- All aggregate analysis, experiment and QA artifacts under `reports/`, including the PDF/DOCX CFO report and report-generation source
- `1797833337810-zippto_night_owl_v1.1.zip` (the original example assignment archive; retained as the source package)

The 3D component contains illustrative landmark geometry and uses a pinned Three.js browser script from jsDelivr. Store activity comes from runtime data; network links are schematic and are disclosed as not geolocated. The code itself contains no customer records or actual delivery route geometry.

## B. Rights not established by supplied files

No project file contains a license or rights statement for downstream reuse of the assignment data. The data is included per the project owner's direction; anyone reusing or redistributing it outside this project should check the original assignment provider's terms. No additional in-repository asset was identified that needs separate clearance beyond those source terms.

## C. Must remain private or excluded from Git

These are local machine, credential or temporary artifacts and are not needed for project reproducibility:

- `.venv/`: generated interpreter wrappers and metadata contain machine-specific absolute paths; do not publish the environment directory.
- `tmp/`: contains rendered CFO report pages, draft PDFs and generated charts; these are local working artifacts and may contain derived financial figures.
- Generated `__pycache__/`, `.DS_Store`, logs, local databases, credentials and other build/cache artifacts if present.

The scan found no email-like or phone-like values in raw CSV values, no direct contact/geographic columns, and no API token, private key or populated `.env` file in project source/configuration. The 3D code loads a pinned Three.js release from jsDelivr; this is an external dependency, not a credential. `.venv` contains expected local interpreter paths and is excluded.

## File-by-file classification summary

| Path family | Classification | Reason |
|---|---|---|
| App, analytics, SQL, tests, data, docs and reports | A | Included by project-owner direction; data uses pseudonymous IDs, and no direct contact or GPS fields were found |
| Dataset reuse rights | B | Source terms/license are absent; downstream reuse rights remain unverified |
| `.venv/`, `tmp/`, caches, credentials/local databases if present | C | Local machine paths, temporary output, secrets or unneeded generated artifacts |

## Git, test and GitHub CLI status

- A local `main` repository contains the prepared initial-release commit, including code, assignment inputs, validated processed data, documentation and reports. The working tree is clean after the local commit. No remote exists and no existing remote was changed.
- The existing test suite was run with `./.venv/bin/python -m unittest discover -s tests -v`: **26 passed, 0 failed**. `pytest` is not a project dependency and is not installed; the tests use `unittest`.
- `gh` (GitHub CLI) is **not installed**, so `gh auth status` cannot run and no authenticated GitHub account or username can be identified from this environment.
- The local commit uses the required message, `Initial release: Zippto Night Owl Analytics`. No remote was configured, no GitHub account authentication was changed, and no files were pushed. This keeps the required account/visibility confirmation as the hard stop.

## Permission and publication status

The project owner has explicitly directed inclusion of the provided example dataset and analysis artifacts. No separate dataset license was found; external reuse terms are therefore not confirmed. GitHub publication is still blocked until the user confirms the account, repository visibility and repository-creation authorization. No remote has been created and nothing has been pushed.
