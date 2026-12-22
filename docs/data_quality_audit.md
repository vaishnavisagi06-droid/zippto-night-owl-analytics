# Zippto Night Owl data quality audit

## Scope and result

Read-only inspection of all files in `data/raw/`, followed by an independent audit of `scripts/clean_pipeline.py` and its outputs. Raw files remain unchanged. The current pipeline writes normalized artifacts to `data/processed/`. No final business answers were calculated.

## Source inventory

| File | Rows / objects | Summary |
|---|---:|---|
| `orders.csv` | 340,249 rows | 15 columns; 321,328 delivered, 10,128 refunded, 8,793 cancelled |
| `customers.csv` | 42,000 rows | Unique customer key |
| `stores.csv` | 28 rows | Unique store key; 16 night-enabled |
| `riders.csv` | 240 rows | Unique rider key |
| `experiment_assignment.csv` | 42,000 rows | Unique customer assignments; free_delivery 21,098, control 20,902 |
| `cost_rider_by_hour.csv` | 24 rows | Complete unique hours 0–23 |
| `cost_sheet.json` | 1 object | Valid JSON; gross margin, packaging, night-store cost, notes |
| `questions.md` | 12 questions | Read and mapped in analysis plan |
| `README.md` | 1 document | Dataset/version context read |

All nonblank numeric source values parsed. No missing identifiers, city, timestamp, status, promised duration, or test flag were observed. `promo_code` is blank on 280,899 rows and is now treated as no promo under the approved policy; the original string is retained. `delivered_minutes` is blank on 18,921 rows, exactly all refund and cancellation rows. This is expected for non-delivered rows in the current source.

## Corrected findings and applied decisions

| Issue | Affected count | Corrected conclusion / pipeline treatment |
|---|---:|---|
| Repeated order IDs | 3,702 IDs, each with two rows | Raw literal comparison: 1,133 exact groups (2,266 rows) and 2,569 conflicting groups (5,138 rows). |
| Exact repeated order groups | 1,133 groups | One copy removed where non-test. |
| Conflicting repeated order groups | 2,569 groups | Differences were city and/or timestamp/source system. Approved city and timezone normalization makes meaningful fields agree for every non-test group. 0 unresolved order conflict groups. |
| Test-only duplicate groups | 17 groups / 34 rows | Every row in these groups has `is_test=True`; all 34 are excluded by test policy. These groups are not deduplicated into analysis data. |
| Duplicate copies removed in non-test repeated groups | 3,685 rows | One canonical event retained per resolved repeated ID; source row number is deterministic tie-breaker only after normalized business fields match. |
| Refund rows | 10,128 rows | Every row has negative GMV and `status=REFUNDED`. |
| Refund parent linkage (corrected) | 10,128 refund rows; 10,005 distinct refund IDs | Removing `-R` from each refund ID yields a matching delivered parent order ID for all 10,128 source refund rows (10,005 distinct parents). This corrects the prior audit’s erroneous zero-match conclusion. |
| Repeated refund IDs | 123 groups / 246 rows | 42 pairs are literal exact duplicate records; 81 pairs differ in city and/or timestamp/source text but agree after approved city/timezone normalization. All are repeated copies of the same refund event ID, not separate events. One copy per refund ID is retained; 123 repeat copies are not double-counted. |
| Remaining refund financial conflicts | 0 groups | All duplicate refund groups agree on GMV, discount, fee, status, parent, and other meaningful fields after normalization. Conflict review artifact is provided for traceability. |
| Timezone-naive timestamps | 238,025 rows | All from `app`; interpreted as IST under D-01. `timestamp_provenance=ASSUMED_IST_APP_NAIVE`. |
| Explicit UTC timestamps | 102,224 rows | All end in `Z`, from `legacy_pos`; interpreted as UTC and converted to IST. `timestamp_provenance=UTC_Z`. |
| Evidence supporting app=IST | 1,547 cross-source duplicate pairs | In all timestamp-different order-ID duplicate groups, UTC `Z` converted to IST equals the naive app timestamp exactly. This cross-source match supports the approved app=IST interpretation. |
| City spelling variants | 102,359 rows use a noncanonical literal | Applied approved mappings after trimming surrounding whitespace. Original values remain in `city_original`; normalized canonical values are in `city` and `city_normalized`. |
| Test rows | 917 rows | All rows with `is_test=True` excluded; all 917 use `C_TEST_QA` absent from customer dimension (886 delivered, 31 cancelled). |
| Missing customer reference | 917 rows | All are the test rows above; excluded. Store and rider references are complete. |
| Late delivery outcome | 103,435 rows | Delivered duration exceeds promised duration. This is a valid outcome candidate, not malformed data. |
| Negative GMV | 10,128 rows | Exactly the refund population. Discount remains authoritative as a separate field. |
| Refund event timestamps after full-window cutoff | 36 rows | All 36 refund event timestamps are after 2026-11-23 00:00 IST, but every linked delivered parent order timestamp is within the approved full window. The current pipeline retains them and assigns cohort/window membership using parent order time. |
| Non-test order-cohort timestamps outside full reporting window | 0 rows | Independently recomputed from source timestamps; every non-test order/cohort is within the half-open reporting interval. |
| Dimension duplicate keys | 0 | Customer, store, rider, and experiment assignment keys are unique. |
| Other parse/status defects | 0 observed | Numeric fields parse, statuses are in the observed three-value domain, hourly rider lookup covers 0–23. |

## Cost audit and generated store-night calendar

Rider rates are INR 58/order at hours 00–03, INR 42 at 04–05 and 22–23, and INR 34 at 06–21. All timestamps are converted to IST before selecting an hour.

The fixed store cost is INR 2,300 per night for each night-enabled store. The pipeline creates the full 16-store × 56-night-start calendar from 2026-09-28 through 2026-11-22 (896 store-night rows). Every row retains fixed cost. For a nonzero delivered-night-order count, cost per order is fixed cost divided by that count; for a zero-order night, per-order allocation is blank and the fixed cost remains explicit in `zero_order_night_cost_retained_inr`. This run has 0 zero-order store-nights; the complete calendar still supports and retains such nights if present in another run.

## Corrected refund conclusion and cohort boundary

The earlier audit used an incorrect result for parent matching. Verification now uses delivered `order_id` values and the `-R` suffix rule: all 10,128 refund rows map to delivered parents. The prior statement that there were zero matches is withdrawn. Repeated refund IDs are separately reviewed and deduplicated as repeated copies after normalization.

The first independent pass found another issue: the pipeline filtered every row using its own `created_at_ist`, which marked 36 late refund event rows outside the full reporting window. All 36 linked parents were placed before the cutoff (last order day, 2026-11-22). Because refund metrics are attributed to the parent-order cohort, excluding these rows would omit valid refunds for in-window orders. This was a genuine defect. The cleaner now uses the parent order’s IST timestamp as `cohort_created_at_ist` for refund window inclusion and retains the refund’s event `created_at_ist` separately. After the correction, disposition reconciliation has no non-test out-of-window cohorts; all 36 late refund events remain included.

Signed GMV reconciliation across the refund rows: raw refund rows total -INR 3,414,789.14; one row per 10,005 distinct refund IDs totals -INR 3,374,553.45; the 123 duplicate copies account for -INR 40,235.69. Equation: `-3,414,789.14 = -3,374,553.45 + -40,235.69`. All 10,005 distinct refund events fall within the order cohort window after parent attribution; the cleaned refund rows total -INR 3,374,553.45.

## Pipeline outputs

- `orders_clean.csv`: normalized, non-test, deduplicated rows in the approved full order-cohort window; refund rows use parent-order timestamp for cohort inclusion and preserve their own event timestamp too.
- `row_disposition.csv`: one disposition for every source order row, with source row number, normalized and original values, reason, and canonical row reference where applicable.
- `refund_linkage.csv`: each source refund row and its verified delivered parent, including parent IST timestamp.
- `refund_duplicate_review.csv`: row-level evidence for the 123 repeated refund IDs.
- `duplicate_group_review.csv`: resolved repeated non-test order groups.
- `quarantined_conflicts.csv`: remaining order conflict rows; currently header-only because none remain.
- `store_night_calendar.csv`: complete enabled-store/night calendar, including zero-order nights.
- `pipeline_summary.json`: reconciled run counts and windows.

## Decision log

All approved decisions and their status are recorded in [unresolved_decisions.md](unresolved_decisions.md). The pipeline stops with a nonzero exit if unresolved order or refund business conflicts appear in a future run; it does not choose a financial value.
