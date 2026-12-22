# Zippto Night Owl Analytics

**Night Operations: Growth vs Profitability**

Zippto Night Owl is an end-to-end analytics project examining whether overnight delivery creates durable customer demand and sustainable unit economics across four Indian cities. It combines a documented cleaning pipeline, DuckDB and Python analysis, customer-level experiment inference, and a Streamlit dashboard with an illustrative 3D city logistics view.

> **Data notice:** This project includes the example assignment dataset and validated analytical outputs at the project author's direction for reproducibility. The provided files use pseudonymous identifiers and contain no direct contact or geographic-coordinate fields. No separate dataset license text was found in the supplied files; this project does not grant downstream rights beyond the terms of the original assignment source.

## Business question

Night delivery may serve customers who need an order between midnight and 04:00 IST, but demand alone does not establish that the operating model is profitable. The analysis compares night and day performance, fully loaded city economics, repeat and crossover behaviour, and the observed free-delivery experiment groups.

## Objectives

- Preserve raw inputs and produce a row-level disposition for every raw order row.
- Normalize timestamps and city spellings using documented policies without silently changing financial values.
- Reconcile delivered orders, linked refunds and the complete enabled-store/night calendar.
- Calculate business metrics and contribution economics with executable DuckDB SQL and independent Python calculations.
- Evaluate treatment and control outcomes using all assigned users, including users with zero orders.
- Surface validated results and limitations in an interactive dashboard.

## Architecture

```mermaid
flowchart LR
    A[Provided assignment data<br/>data/raw/] --> B[Cleaning pipeline<br/>scripts/clean_pipeline.py]
    B --> C[Clean orders, refund links,<br/>dispositions and store-night calendar]
    C --> D[DuckDB schema and business SQL]
    D --> E[Python financial validation<br/>src/analytics]
    C --> F[Experiment analysis<br/>src/experimentation]
    E --> G[Validated aggregate outputs<br/>reports/]
    F --> G
    G --> H[Streamlit analytics dashboard]
    C --> H
    H --> I[Illustrative 3D Night Network]
```

## Project structure

| Path | Purpose |
|---|---|
| `dashboard/app.py` | Streamlit application entry point |
| `dashboard/pages/` | Executive Overview, Night Network, Unit Economics, City Intelligence, Experiment Lab, Customer Behaviour and Data Quality |
| `dashboard/components/` | Reusable charts, UI and interactive 3D Night Network component |
| `dashboard/utils/` | Data loading, filters and formatting shared across pages |
| `.streamlit/config.toml` | Repository-wide Streamlit theme and server configuration |
| `scripts/clean_pipeline.py` | Data cleaning and row-level disposition pipeline |
| `sql/schema.sql` | DuckDB source registrations and analytical views |
| `sql/business_questions.sql` | Executable SQL for the business questions |
| `sql/validation.sql` | SQL reconciliation checks |
| `src/analytics/` | Business metrics, unit economics and independent calculations |
| `src/experimentation/` | Randomization checks, customer metrics, bootstrap inference and weekly analysis |
| `tests/` | Pipeline, dashboard, experiment and 3D component tests |
| `docs/` | Data dictionary, quality audit, relationships and analysis plan |
| `reports/` | Validated aggregate analysis outputs, experiment results, QA reports and CFO deliverables |

## Data cleaning methodology

The cleaning implementation preserves the raw inputs and writes separate outputs. Its documented contract includes:

- Naive app timestamps are interpreted as IST based on cross-source duplicate matching; timestamps ending in `Z` are UTC. Source strings and timezone provenance are retained, and classification happens after conversion to IST.
- Approved city aliases are normalized while original values remain available.
- Test orders are excluded. Blank promo codes mean no promo; `discount` remains the authoritative monetary discount.
- Exact duplicates are distinguished from repeated IDs whose business fields agree after timestamp and city normalization. Remaining meaningful conflicts are quarantined rather than selected by arbitrary financial or delivery values.
- Refund IDs are linked to delivered parents after removing `-R`. Repeated copies of the same refund event are not counted twice; conflicts are retained for review.
- Night means 00:00 to before 04:00 IST. Reporting windows are half-open: `[2026-08-03 00:00 IST, 2026-11-23 00:00 IST)` for the full 16 weeks and `[2026-09-28 00:00 IST, 2026-11-23 00:00 IST)` since launch.
- A complete enabled-store by night-start-date calendar retains every fixed store-night cost, including a zero-order night if one occurs.

## Financial methodology

**Gross GMV** is delivered-order GMV before linked refunds. **Net GMV** adds the signed linked refund GMV once. **Gross GMV per delivered order** is gross delivered GMV divided by delivered orders; it is distinct from net GMV per order.

Recognized net revenue follows the documented cost sheet:

```text
22% × (delivered GMV − discount + signed linked refund GMV − refund discount)
+ delivered delivery fees + refund delivery fees
```

Contribution subtracts rider cost by order hour and ₹7 packaging per delivered order. Night contribution also includes ₹2,300 for every enabled store-night in the full calendar. Refund events are linked once to their parent and are not counted as delivered orders.

## Experiment analysis

The experiment compares `free_delivery` and `control` assignment groups over the since-launch period. Denominators include all 42,000 assigned users, including users with no orders. Binary night conversion uses a two-proportion test; order-frequency and monetary outcomes use customer-level bootstrap inference with 10,000 resamples and a fixed seed. Holm-adjusted p-values are reported for the designated primary metric family.

**Interpretation:** assignment-group contrasts are not automatically causal. The available project inputs do not establish the assignment protocol, treatment exposure/adherence or customer-interference conditions.

## Dashboard and 3D Night Network

The seven dashboard pages cover executive KPIs, the 3D Night Network, unit economics, city performance, experiment analysis, customer behaviour and data quality. Shared controls scope relevant views by city, dates, weeks, hour band, experiment group and daypart.

The Night Network uses Three.js with OrbitControls loaded from jsDelivr. It includes illustrative architectural reconstructions for Bengaluru, Mumbai, Gurugram and Hyderabad. Store activity comes from the authorized data supplied at runtime. Connections and movement are schematic: the project has no customer GPS destinations or actual route geometries, and the visual scene must not be read as a map of real delivery paths or landmark operations.

## Key findings

- Night ordering has repeat demand, but fully loaded night contribution is negative while day contribution is positive in the validated historical analysis.
- Night contribution varies by city; Bengaluru is closest to break-even per order, while Hyderabad and Gurugram have the most negative per-order results.
- Free-delivery assignment is associated with higher night orders per assigned user and lower contribution per assigned user. The night conversion difference is not statistically significant, and the evidence does not establish causality.
- Night-active customers also order during daytime, so night customers should not be treated as exclusively night shoppers.

## CFO recommendation

Do not expand the current night footprint or continue blanket free delivery unchanged. Retain a controlled, city-specific programme while testing delivery density, rider costs and store-night capacity. Require positive fully loaded contribution and reliable experiment exposure measurement before approving expansion. This is a recommendation from historical aggregates, not a forecast.

## Installation and local execution

Use Python 3.12 or a compatible Python version that supports the pinned requirements. The example assignment inputs are included under `data/raw/`; the validated processed data and reports are also included for direct dashboard startup and reproducibility.

```bash
git clone <approved-repository-url>
cd zippto-night-owl-analytics
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

# Rebuild the validated analytical artifacts from the included assignment files:
python scripts/clean_pipeline.py
python src/analytics/run_analysis.py
python src/experimentation/experiment_pipeline.py
streamlit run dashboard/app.py
```

The SQL files are used by the analysis and dashboard code; they can also be executed through DuckDB after the configured local data files exist. The report builder is `reports/build_cfo_report.py`.

## Testing

The existing suite uses Python `unittest`:

```bash
python -m unittest discover -s tests -v
```

Tests read the included source data and validated outputs. They can be run directly after installing the listed dependencies.

## Deployment

The dashboard entry point is `dashboard/app.py`; use that path in Streamlit Community Cloud. Choose Python 3.12 in Advanced settings. Community Cloud reads the repository-wide `.streamlit/config.toml`; the app resolves data through repository-relative paths. The Night Network loads Three.js from jsDelivr, so browser access to that CDN is required. No secrets are needed. If credentials are added for a future feature, use the deployment platform's secret store.

## Known limitations

- Naive app timestamps rely on the documented evidence-based IST assumption.
- Experiment assignment protocol, treatment exposure and adherence details are unavailable; observed group contrasts are not proven causal.
- Precise GPS coordinates and real route geometries are unavailable; 3D network links are schematic.
- Results are historical for August–November 2026 and are not a current forecast.
- The original assignment dataset has no separate redistribution license documented in the supplied files. Raw inputs, validated processed records and derived reports are included under the project owner's direction for this assignment project.

## Data availability and usage restrictions

The project author has directed that the provided example assignment files and data-derived outputs be included for this project. Raw files contain pseudonymous customer, order, rider and store identifiers, but the supplied schemas have no direct contact fields, addresses or GPS coordinates. Reuse and redistribution rights beyond this project are not established by the supplied dataset README or license text; follow the original assignment source's terms. Do not add other personal data, real delivery routes, credentials or unrelated private files.

Source code is prepared for review, but this repository does not yet include a `LICENSE` file. No license is implied for the data or analysis outputs.
