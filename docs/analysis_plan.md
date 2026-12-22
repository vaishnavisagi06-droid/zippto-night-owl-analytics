# Zippto Night Owl analysis plan

## Status

The approved cleaning policies are implemented. The pipeline produced a normalized, deduplicated event dataset and row-level disposition table. No final business answer has been calculated. The approved complete reporting window is `[2026-08-03 00:00 IST, 2026-11-23 00:00 IST)`; since-launch is `[2026-09-28 00:00 IST, 2026-11-23 00:00 IST)`. Both are half-open intervals.

See [unresolved_decisions.md](unresolved_decisions.md) for the explicit decision log. There are currently zero unresolved order or refund financial conflicts. The pipeline quarantines and exits if a later run finds any.

## Implemented cleaning contract

1. Preserve raw inputs. Every source order row gets its CSV source row number in the disposition table.
2. Interpret naive `app` timestamps as Asia/Kolkata and timestamps ending in `Z` as UTC, convert both to IST, retain original `created_at`, and add `created_at_ist` plus `timestamp_provenance`. The app assumption is evidence-based: 1,547 cross-source duplicate timestamp pairs match exactly after conversion.
3. Trim surrounding city whitespace, apply the approved city mapping, and preserve raw city as `city_original`.
4. Exclude all 917 `is_test=True` rows.
5. Treat blank promo as no promo with `promo_code_normalized` and `has_promo`; retain `discount` unchanged as the authoritative amount.
6. For repeated IDs, remove one exact copy; normalize timestamps/cities and compare every meaningful business field on conflicting groups. Keep one canonical source row only when the normalized signatures agree. Quarantine any remaining conflict, never resolve financial or delivery disagreements by row order.
7. Refund parent ID is derived by removing `-R` and verified against a delivered order ID. Repeated refund IDs are one repeated event when normalized business signatures agree; duplicate copies are excluded from cleaned data. Refund cohort membership uses the parent order’s timestamp; the refund event timestamp is retained separately.
8. Filter the clean output to the full order-cohort window. Excluded rows and duplicate copies remain visible in `row_disposition.csv`.
9. Build the full enabled-store × night-start calendar for all 56 dates. Fixed INR 2,300 cost remains recorded on zero-order rows; per-order allocation is populated only when the store-night has eligible delivered night orders.

The pipeline’s canonical choice uses the earliest source row number only after all meaningful fields match. This is reproducible and cannot alter a business value across identical normalized records.

## Question-by-question query plan

| # | Requested metric | Planned method | Important notes |
|---:|---|---|---|
| 1 | Delivered orders, all 16 weeks | Count distinct `order_id` among delivered rows in `orders_clean.csv`; reconcile to row dispositions. | Full window and approved duplicate/test policies already applied. |
| 2 | Net GMV by city since launch, ranked | Sum delivered GMV plus linked signed negative refund GMV, grouped by normalized city and parent order’s IST order date; rank descending. | Attribution uses verified refund parent. State that refunds are stored negative so net is GMV plus refund rows. |
| 3 | Night order share since launch | Night delivered order count divided by all delivered order count since launch; night is local IST hour 00–03. | Use the same eligible order population in numerator/denominator. |
| 4 | Average GMV, night versus day | Average delivered order GMV by night/day over since-launch delivered orders. | Day is the complement of [00:00, 04:00) in the window. |
| 5 | On-time percentage, night versus day | Count delivered rows where delivered minutes <= promised minutes divided by delivered rows, by night/day. | Report numerator and denominator. |
| 6 | Contribution margin per order, night versus day | Net revenue = 0.22 × (GMV − discount) + delivery fee; subtract rider lookup cost and INR 7 packaging; include night-store fixed costs from the store-night calendar. | Preserve zero-order store-night cost in reconciliation; report aggregate contribution and order denominator by segment. |
| 7 | City with most negative night contribution/order | Sum night contribution by normalized city and divide by night delivered order count; rank ascending. | Same cost treatment as #6. |
| 8 | Night repeat rate | Among distinct customers with >=1 since-launch delivered night order, share with >=2 such orders. | Count cleaned order entities. |
| 9 | Refund rate by night/day | Link refunds to parent orders; compare absolute refunded GMV to parent-order GMV for night/day parent cohorts. | State numerator as absolute refund value and denominator as parent GMV. |
| 10 | Duplicate order rows removed | Report removed repeated copies, split literal exact duplicates and normalized-equivalent conflicting duplicates. | Also report groups and 17 test-only repeated-ID groups separately to prevent ambiguity. |
| 11 | Raw UTC-stamped rows | Count raw `created_at` values explicitly ending in `Z` (or other explicit UTC suffix, none observed). | Raw row count; no deduplication. |
| 12 | Experiment night orders/user and lift | Count eligible since-launch delivered night orders by assignment; divide by all assigned users per group. Lift = (treatment per-user rate / control per-user rate − 1) × 100. | Report group sizes and event counts. This is an assignment-based comparison; causal interpretation requires exposure/experiment design confirmation. |

## Validation controls for answer production

- Reconcile raw orders to disposition totals and cleaned rows.
- Verify one row per retained `order_id` in the clean event table.
- Verify each retained refund links to one delivered parent and each duplicate refund ID is counted once.
- Verify city totals and night/day totals reconcile to their respective population.
- Verify the store-night calendar has 896 rows and every row carries INR 2,300 fixed cost; zero-order rows have no per-order denominator and retain full fixed cost.
- For every final question, save the exact query/code, metric numerator/denominator where applicable, window, and clean-run summary identifier.
