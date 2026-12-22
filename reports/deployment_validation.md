# Streamlit Community Cloud deployment readiness

**Review date:** 22 December 2026  
**Repository:** [vaishnavisagi06-droid/zippto-night-owl-analytics](https://github.com/vaishnavisagi06-droid/zippto-night-owl-analytics)  
**Target branch:** `main`  
**Deployment status:** Repository preparation only. No Community Cloud app has been created; no public app URL is available or claimed.

## Configuration

- **Entry point:** `dashboard/app.py`
- **Repository:** `vaishnavisagi06-droid/zippto-night-owl-analytics`
- **Branch:** `main`
- **Python:** Python 3.12 is the recommended selection in Community Cloud Advanced settings. The available local project environment is Python 3.12; all pinned requirements resolved there.
- **Dependency file:** root `requirements.txt`, pinned for repeatable resolution. It includes the dashboard runtime packages (Streamlit, DuckDB, Pandas and Plotly) and the analysis/report packages used elsewhere in the repository.
- **Streamlit config:** moved from `dashboard/.streamlit/config.toml` to repository-root `.streamlit/config.toml`. Community Cloud requires the single config file at the repository root when the app entry point is nested.
- **Secrets:** none are required. No environment variables are referenced by the dashboard.

Streamlit's current guidance says the app runs from the repository root, the config file belongs at root, and local data files must be committed. It supports released Python versions that still receive security updates and currently documents Python 3.12 as its default. See [Community Cloud file organization](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/file-organization), [deployment instructions](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy), and [dependency setup](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies).

## Paths and data

Dashboard code resolves the project root from `__file__` and reads `data/` and `reports/` via repository-relative paths. No Mac-specific absolute path is required. The required source, processed, report, CSS and 3D source files exist in the repository.

The two largest processed files are `data/processed/orders_clean.csv` (about 76.6 MB) and `data/processed/row_disposition.csv` (about 77.6 MB). GitHub accepted both in the published commit; GitHub warned they exceed its recommended 50 MB size. Together with the raw input files and other assets, the checked-in source/data/report footprint is about 201 MB. Community Cloud must clone that complete repository at startup. Storage and cold-start behavior have not been measured on the hosted service.

The validated order economics view is created from the cleaned CSV by DuckDB and cached with `st.cache_data`. Small validated report tables, customer dimensions and the store-night calendar are also cached; customer behavior cache entries are capped at four filter combinations. Data Quality previously materialized the complete 340,249-row disposition CSV as a Pandas string frame for four counts. It now performs a projected DuckDB aggregate from that file. The four returned counts were independently compared to the prior Pandas calculation and match exactly: 102,224 explicit UTC-Z rows, 238,025 naive app timestamps assigned IST, 102,359 changed city values, and 340,249 source rows.

The application does not load the 77 MB row-disposition dataset into the rest of the dashboard's views. Customer behavior uses the validated since-launch order frame and assigned customer dimensions; its cached filtered outputs are limited to four variants. The 3D scene is generated only when the Night Network page is selected.

## 3D assets and external dependencies

The 3D environment is inline scene code in `dashboard/components/night_network.py`; no separate model or texture files are needed. It loads Three.js r128 and OrbitControls from jsDelivr only when that page is rendered. Browser access to `cdn.jsdelivr.net` and WebGL support are required. The scene provides illustrative architecture and schematic network connections. The real browser/CDN behavior on Community Cloud remains untested.

## Local validation

- The pinned requirements are listed in the repository root `requirements.txt`; current local project runtime is Python 3.12.
- Local `pip check` reported no broken requirements. The dashboard's direct runtime imports are listed, and `python-docx` remains a report-build dependency rather than an app import.
- Data Quality's DuckDB summary matched the earlier Pandas counts exactly.
- The full automated suite passes **27 tests, 0 failures** after this deployment-focused change. A regression test checks Data Quality count equivalence and root Streamlit config location.
- Local cold-load timings in the Python 3.12 environment were about 3.16 seconds for DuckDB order economics, 0.08 seconds for the streamed Data Quality summary, 0.03 seconds for customer dimensions, and under 0.01 seconds for validated reports/store calendar. A process peak RSS sample was about 616 MB; this Mac measurement includes loaded Python/Streamlit libraries and is not a Community Cloud resource measurement. It makes hosted memory verification important.
- Local Streamlit server returned HTTP 200 for `/_stcore/health` and `/`. Automated page smoke tests rendered all seven pages without exceptions.
- No Streamlit Community Cloud deployment has been created. A cold start, fresh visitor session, seven pages, filters, chart behavior, four 3D cities, touch/camera interaction and CFO link access cannot be certified until a hosted URL exists.

## Deployment steps

1. Confirm the latest `main` commit contains the root `.streamlit/config.toml` and optimized Data Quality query.
2. Sign in to [Streamlit Community Cloud](https://share.streamlit.io/) with the GitHub account that can access the public repository.
3. Select **Create app** / **Deploy an app**, then choose repository `vaishnavisagi06-droid/zippto-night-owl-analytics`, branch `main`, and main file path `dashboard/app.py`.
4. Open **Advanced settings**, select **Python 3.12**, leave Secrets blank, and deploy.
5. After build completion, record the actual URL shown by Community Cloud. Open it in a signed-out/private browser session and follow the seven-page, four-city and filter validation checklist before treating it as production-ready.

The official [deployment guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy) describes the repository, branch, entry-point and Python selection. Streamlit notes that its shared compute limits can vary; the [resource-limit guidance](https://docs.streamlit.io/knowledge-base/deploy/resource-limits) recommends caching and reducing large in-memory datasets.

## Remaining deployment checks

- Confirm the deployment-preparation changes are present on the published `main` branch before creating the Cloud app.
- Create the Community Cloud app and capture its actual URL.
- Test a fresh browser session, all seven pages, all four city scenes, filters, charts, three-dimensional controls and the CFO report link on the hosted app.
- Measure hosted cold-start and memory behavior with the two large processed CSVs.
- Confirm CDN loading and WebGL fallback behavior in the hosted browser.

**Readiness conclusion:** the repository is locally prepared for Community Cloud after the documented deployment-prep changes are pushed. A public dashboard deployment and production validation are still pending; no public dashboard URL is known.
