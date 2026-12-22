# Independent validation of Zippto Night Owl cleaning pipeline

**Status:** Passed after one genuine defect was identified and corrected. No business calculations were performed.  
**Scope:** `scripts/clean_pipeline.py` and the seven requested artifacts in `data/processed/`, independently compared with `data/raw/orders.csv`, `data/raw/stores.csv`, and approved policy definitions. Raw files were not modified.

## Executive result

The current materialized outputs pass all 9 automated checks in `tests/test_clean_pipeline_outputs.py`. One initial check failed: the cleaner filtered refunds on their own event timestamps, which would have excluded 36 refunds whose delivered parent orders were in-window. The cleaner was corrected to use the parent order’s IST timestamp for refund cohort/window membership while preserving the refund event timestamp. The suite was rerun against regenerated outputs and passed.

No critical check remains failed. The quarantine file has zero rows, and independent normalized comparisons find no remaining financial or delivery conflicts.

## 1. Complete row disposition reconciliation

Raw `orders.csv` has 340,249 data rows. Current disposition counts are:

| Disposition | Rows |
|---|---:|
| Included in clean output | 335,647 |
| Excluded test rows | 917 |
| Duplicate copies removed | 3,685 |
| Excluded outside order-cohort window | 0 |
| **Total** | **340,249** |

Reconciliation equation:

`340,249 = 335,647 + 917 + 3,685 + 0`

Every source row has one unique source row number and exactly one disposition. `orders_clean.csv` has 335,647 rows, equal to the `included` disposition count. `pipeline_summary.json` agrees with the artifacts.

## 2. Why 3,685 duplicate copies were removed, not 3,702

There are 3,702 repeated order IDs, each appearing twice. Each repeated ID group would contribute one duplicate copy if it were eligible for deduplication. Seventeen groups (34 rows total) are test-only groups. All their rows are excluded under `is_test=True`, so those groups contribute zero rows to the `duplicate_copy_removed` category. The remaining 3,685 non-test repeated-ID groups each contribute one removed copy:

`3,702 repeated-ID groups − 17 test-only groups = 3,685 removed non-test copies`

The raw repeated groups classify as 1,133 exact and 2,569 conflicting. The 17 test-only groups comprise 6 exact and 11 conflicting groups. The non-test groups therefore comprise 1,127 raw-exact and 2,558 raw-conflicting groups; approved timestamp and city normalization resolves all 3,685.

All 3,685 `duplicate_copy_removed` rows have a nonblank canonical source row. Independent checks confirm each referenced canonical row:

- exists in `row_disposition.csv` and `orders_clean.csv`;
- is marked `included`;
- has the same `order_id`;
- has the same normalized IST timestamp and normalized city.

No removed copy points to a missing, excluded, or quarantined canonical record.

## 3. Independent timezone conversion

| Source system | Raw timestamp evidence | Rows | Independent interpretation |
|---|---|---:|---|
| `app` | Timezone-naive text | 238,025 | Attach `Asia/Kolkata` per approved policy |
| `legacy_pos` | Timestamp ends in `Z` | 102,224 | Parse as UTC, then convert to `Asia/Kolkata` |

The auditor independently recomputed IST timestamps with Python `zoneinfo` from each source string and `source_system`, then compared all 340,249 values in `row_disposition.csv`. All matched. The saved provenance is `ASSUMED_IST_APP_NAIVE` for app and `UTC_Z` for legacy POS.

There are 1,547 cross-source duplicate pairs with different timestamp representations. Every app-naive timestamp equals the corresponding legacy `Z` timestamp after conversion to IST. This independently supports the approved app=IST assumption.

## 4. Night and reporting boundary tests

Night is independently evaluated as local IST hour `[00:00, 04:00)`:

| IST time | Expected night? | Result |
|---|---:|---:|
| 23:59 | No | Pass |
| 00:00 | Yes | Pass |
| 03:59 | Yes | Pass |
| 04:00 | No | Pass |

The full reporting interval is half-open `[2026-08-03 00:00 IST, 2026-11-23 00:00 IST)`. The since-launch interval is `[2026-09-28 00:00 IST, 2026-11-23 00:00 IST)`. The start is included and the end is excluded.

## 5. Test and out-of-window rows

All 917 raw rows with `is_test=True` are marked `excluded_test`; none appear in `orders_clean.csv`. Their status breakdown is 886 delivered and 31 cancelled.

There are 36 non-test rows whose **own event timestamps** fall after the full-window end. All 36 are refund rows, and each refund parent’s delivered-order timestamp is inside the window. The cleaner now records both `created_at_ist` (refund event time) and `cohort_created_at_ist` (parent order time), with `window_basis=parent_order_created_at_ist`. All 36 are included as parent-order cohort refunds. Independent recomputation finds 0 non-test order-cohort timestamps outside the full window and 0 rows with disposition `excluded_outside_reporting_window`.

### Initial failed check and correction

The first audit run found a genuine defect: filtering these 36 rows by refund-event time would omit refunds for in-window parent orders. This conflicted with the planned parent-order cohort attribution. The cleaner was corrected, outputs regenerated, and all tests rerun. The 36 late event timestamps are retained, with their original event timestamps/provenance intact. The current run has no failed checks.

## 6. Refund linkage and monetary reconciliation

Raw status `REFUNDED` occurs on 10,128 rows. `refund_linkage.csv` contains 10,128 rows; every refund ID ends in `-R`, removing that suffix yields a delivered parent ID, and `parent_found_delivered=True` for all rows. The 10,128 rows represent 10,005 distinct refund IDs/parents because 123 refund IDs each have a repeated second source row.

`refund_duplicate_review.csv` has 246 rows for those 123 pairs:

- 42 pairs are literal exact duplicate records.
- 81 pairs differ in raw city and/or timestamp/source text but normalize to the same business event.
- For all 123 pairs, GMV, discount, delivery fee, and status agree. No separate financial event is evidenced by the repeated ID.
- One copy per refund ID is retained; repeat copies are not double-counted.

Signed GMV reconciliation across all refund source rows:

- All 10,128 rows: **−INR 3,414,789.14**
- One row per 10,005 distinct refund IDs: **−INR 3,374,553.45**
- 123 repeated copies: **−INR 40,235.69**

Equation:

`−3,414,789.14 = −3,374,553.45 + −40,235.69`

The cleaned output contains 10,005 refund events, totaling −INR 3,374,553.45. The 36 late refund event timestamps remain included because their parents are in-window.

## 7. Store-night calendar and cost coverage

The independent expected key set is 16 night-enabled stores × 56 dates from 2026-09-28 through 2026-11-22:

`16 × 56 = 896` expected store-night keys.

`store_night_calendar.csv` has 896 unique keys and matches the full expected Cartesian product. Each city contributes 4 enabled stores × 56 dates = 224 rows. All dates are present.

For each store-date, the auditor recomputed delivered night-order counts from `orders_clean.csv` using IST `[00:00, 04:00)`. Every row’s count matched. Counts range from 10 to 66, for 29,343 delivered night orders across the calendar. Therefore zero zero-order store-nights is explained by the data: every one of the 896 store-dates has at least 10 eligible night orders.

Every calendar row has fixed cost INR 2,300.00. Reconciliation:

`896 store-nights × INR 2,300.00 = INR 2,060,800.00`

For positive counts, the per-order allocation equals INR 2,300 divided by that store-night’s delivered night-order count; zero-order rows would retain INR 2,300 and have a blank per-order allocation. There are no such rows in this snapshot. Fixed costs are present on all 896 rows and are not omitted.

## 8. City mapping verification

For every raw order row, the auditor independently trimmed outer whitespace and applied the approved case-insensitive mapping:

- `Bombay`, `mumbai` → `Mumbai`
- `bengaluru`, `Bangalore`, `BLR` → `Bengaluru`
- `Gurgaon`, `gurugram` → `Gurugram`
- `hyderabad`, `Hyd` → `Hyderabad`

All 340,249 `city_normalized` values in the disposition table match the independent result. For all 335,647 included rows, `city_original` equals the raw city and clean `city` equals the independently mapped value. No unknown variant was found.

## 9. Financial and delivery conflict checks

The auditor independently grouped non-test source rows by `order_id`, normalized city and IST timestamp, and compared order/customer/store/rider IDs, status, GMV, discount, delivery fee, promo code, promised minutes, delivered minutes, and test flag. All 3,685 eligible duplicate groups have one normalized business signature. `source_system` is treated as provenance, not as a financial/delivery business field.

`quarantined_conflicts.csv` has 0 data rows. `pipeline_summary.json` reports 0 unresolved order conflicts and 0 unresolved refund conflicts. The cleaned order IDs are unique. No financial or delivery conflict remains.

## 10. Automated tests and evidence files

Command run:

```text
python3 -m unittest -v tests/test_clean_pipeline_outputs.py
```

Result: **9 tests passed**. The suite independently covers disposition counts, valid canonical rows, timezone conversion and cross-source evidence, the four night boundaries, test exclusions, late refund cohort handling, refund linkage and monetary reconciliation, the full store-night Cartesian product/cost allocation, city mapping, duplicate conflict signatures, and summary reconciliation.

Evidence inspected:

- `scripts/clean_pipeline.py`
- `data/processed/orders_clean.csv`
- `data/processed/row_disposition.csv`
- `data/processed/refund_linkage.csv`
- `data/processed/refund_duplicate_review.csv`
- `data/processed/quarantined_conflicts.csv`
- `data/processed/store_night_calendar.csv`
- `data/processed/pipeline_summary.json`
- `tests/test_clean_pipeline_outputs.py`

**Final gate:** No critical validation check fails after the parent-cohort refund correction. The data is clear for the next approved step; this report does not calculate any business answers.
