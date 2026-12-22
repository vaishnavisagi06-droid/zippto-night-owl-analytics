# Zippto Night Owl dashboard validation

**Project:** Midnight Economics & Growth Analytics  
**Validation date:** 22 December 2026  
**Application:** Streamlit, Pandas, DuckDB, Plotly

## Result

The dashboard is implemented and passed the automated checks and local UI review below. The dashboard consumes the validated analytical artifacts and existing DuckDB SQL definitions; it does not reimplement the 12 business-question calculations or synthesize data.

## Reused validated sources

- `reports/answer_table.csv` for the 12 validated business answers and SQL/methodology lineage.
- `reports/city_economics.csv` and `reports/hourly_economics.csv` for city and hourly economics.
- `reports/experiment_metrics.csv`, `reports/experiment_weekly.csv`, and experiment lineage for assignment-group inference and weekly views.
- `data/processed/orders_clean.csv`, `data/processed/refund_linkage.csv`, `data/processed/store_night_calendar.csv`, and raw assignment/customer/cost inputs for scoped details and customer behavior.
- `sql/schema.sql` and `sql/business_questions.sql` to construct the existing DuckDB analytical views.

The dashboard files are under `dashboard/`: `app.py`, six page modules, reusable chart/UI components, data/formatting/filter utilities, and responsive CSS. Deployment dependencies are in the root `requirements.txt`.

## KPI reconciliation

Headline KPI cards were checked against `reports/answer_table.csv`. The overview uses the same since-launch reporting window and definitions as the validated report.

| KPI | Dashboard value | Validated source |
|---|---:|---|
| Total delivered orders (all 16 weeks) | 316,981 | Q1 |
| Net GMV since launch | INR 95,121,024.41 | Q2 city totals |
| Average order value since launch | INR 558.37/order | Q4 daypart GMV and order counts |
| Night-order share | 16.89% | Q3 |
| Night contribution margin/order | INR -24.36/order | Q6 |
| Day contribution margin/order | INR 94.88/order | Q6 |
| Night repeat rate | 85.72% | Q8 |
| On-time delivery | 68.90% | Q5 combined day/night numerator over eligible orders |

City net GMV in the dashboard comes from the validated city economics output. The city rows sum to INR 95,121,024.41. The hourly charts use the validated hourly economics output. Night and day order counts reconcile to 173,726 since-launch delivered orders (29,343 night + 144,383 day).

The unit-economics view displays the full enabled-store × night-start-date calendar. The fixed costs shown reconcile to the validated 896 store-night records and INR 2,060,800 total fixed night store cost, including every calendar row. Existing source data has zero zero-order store-nights; the view does not omit calendar costs based on order activity.

## Experiment reconciliation

All 42,000 assigned users are retained in the experiment denominator, including zero-order customers. Experiment values and inference come from the validated experiment artifacts.

| Check | Dashboard value | Validated source |
|---|---:|---|
| Treatment / control assigned users | 21,098 / 20,902 | `experiment_metrics.csv` |
| Night orders per assigned user | 0.746706 / 0.650129 | Experiment metrics and requested descriptive reconciliation |
| Relative night orders/user lift | +14.855% (shown rounded as +14.9%) | Experiment metrics |
| Night conversion difference | +0.3531 percentage points; 95% CI -0.4308 to +1.1368 pp; p=0.3773 | Experiment metrics |
| Contribution margin/user difference | -INR 14.4464 | Experiment metrics |
| Estimated total contribution difference | -INR 304,789.75 (shown rounded to -INR 304,790) | Per-user difference × 21,098 treatment users |
| Week 1 to week 8 night-order lift | +36.57% to approximately 0% | `experiment_weekly.csv` |

The page displays Holm-adjusted p-values where present and calls out that assignment-group contrasts are descriptive unless randomisation and implementation are verified. Weekly patterns are labelled exploratory and are not a causal persistence estimate.

## Page and interaction checks

All six pages rendered without exceptions in Streamlit `AppTest` and were visited in the live local app:

1. Executive overview
2. Unit economics
3. City performance
4. Experiment analysis
5. Customer behaviour
6. Data quality

Live checks confirmed Plotly charts render on the overview, unit economics, experiment and weekly novelty views; city and quality views showed populated tables/reconciliation information. The local app was also inspected at a 600 px viewport: sidebar collapsed by default, KPI cards stacked into a single column, and heading/subtitle remained legible.

The shared sidebar exposes city, reporting week, date range, IST hour band, experiment group and night/day filters. Automated tests confirm each filter accepts scoped selections and that order-level filters change the scoped population. Filter-sensitive order, economics and customer views use the filtered population consistently. Experiment inferential statistics are reported from their pre-aggregated validated experiment artifacts and do not change with city, hour-band, or daypart filtering; this limitation is disclosed in the app. Data-quality counts describe the full source and are not filter-sensitive. Validated headline cards remain full-report totals so they continue to match `answer_table.csv`.

Customer cohort and behavior summaries use cleaned order data and the complete customer assignment/customer set. No independent “bonus” retention output was found in the repository; the customer page does not claim to reproduce one and discloses the source used for its views.

## Automated verification

Executed from the repository root:

```text
.venv/bin/python -m unittest discover -s tests -v
Ran 19 tests in 21.546s
OK
```

Coverage includes the existing cleaning-artifact reconciliation tests, experiment pipeline checks, dashboard KPI/source reconciliation, assignment denominator preservation, filter population changes, acceptance of filter selections, and smoke rendering of all six pages.

Python syntax check:

```text
.venv/bin/python -m py_compile dashboard/app.py dashboard/pages/*.py dashboard/utils/*.py dashboard/components/*.py
Passed
```

Streamlit bare-mode tests emit expected runtime-context/cache warnings; they did not fail tests. A pre-existing `general.email` Streamlit configuration warning was also non-blocking. No dashboard validation test failed.

## Run locally

```bash
.venv/bin/streamlit run dashboard/app.py --server.port 8501 --server.address 127.0.0.1
```

The application was running at `http://127.0.0.1:8501/` during live verification.
