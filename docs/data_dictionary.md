# Zippto Night Owl data dictionary

## Scope and conventions

This dictionary describes the files in `data/raw/` as inspected in the delivered v1.1 snapshot. CSV values are physically text; the types below are inferred logical types and have not been written back to source. Row counts exclude headers. No raw file was modified.

## File inventory

| File | Rows / objects | Purpose |
|---|---:|---|
| `orders.csv` | 340,249 rows | Order, refund, and cancellation event rows |
| `customers.csv` | 42,000 rows | Customer dimension |
| `stores.csv` | 28 rows | Store dimension and night-enabled flag |
| `riders.csv` | 240 rows | Rider dimension |
| `experiment_assignment.csv` | 42,000 rows | Customer-level experiment assignment |
| `cost_sheet.json` | 1 JSON object, 4 keys | Margin and fixed cost inputs plus notes |
| `cost_rider_by_hour.csv` | 24 rows | Hourly rider cost lookup |
| `questions.md` | 12 numbered questions | Business definitions and requested analyses |
| `README.md` | 1 document | Dataset context/version notes |

## `orders.csv`

340,249 rows; 15 columns. `order_id` has 336,547 distinct values. Status counts: `DELIVERED` 321,328, `REFUNDED` 10,128, `CANCELLED` 8,793. `is_test=True` on 917 rows; false on 339,332.

| Column | Logical type | Null/blank rows | Observed domain / notes |
|---|---|---:|---|
| `order_id` | string identifier | 0 | 336,547 distinct values; refunds use IDs ending `-R`; test IDs observed with `T` prefix |
| `customer_id` | string identifier | 0 | One value, `C_TEST_QA`, is absent from `customers.csv`; occurs on 917 test rows, excluded by approved policy |
| `store_id` | string identifier | 0 | All observed IDs found in `stores.csv` |
| `rider_id` | string identifier | 0 | All observed IDs found in `riders.csv` |
| `city` | string category | 0 | 13 literal spellings/variants; approved mappings are applied in processed output and original values are retained |
| `created_at` | timestamp text | 0 | 102,224 values end in `Z` and are UTC; 238,025 timezone-naive app values are interpreted as IST under approved policy. Original text and provenance are retained |
| `source_system` | string category | 0 | `app` 238,025; `legacy_pos` 102,224. In this snapshot naive timestamps are all `app`, and `Z` timestamps all `legacy_pos` |
| `status` | string category | 0 | `DELIVERED`, `REFUNDED`, `CANCELLED` |
| `gmv` | decimal currency amount (INR by context) | 0 | Parseable; observed range -3,166.67 to 4,088.40. All 10,128 negative values are refund rows |
| `discount` | decimal currency amount | 0 | Parseable; range 0–75; 280,899 values are 0 |
| `delivery_fee` | decimal currency amount | 0 | Parseable; values 0, 15, 25 |
| `promo_code` | string category / optional | 280,899 | Blank on 280,899 rows; nonblank values `SAVE15`, `NIGHT15` |
| `promised_minutes` | integer duration | 0 | Values 10 or 15 |
| `delivered_minutes` | decimal duration | 18,921 | Nonblank values 4–27; blank on every refund and cancellation row (10,128 + 8,793) |
| `is_test` | boolean text | 0 | Literal values `True`, `False` |

## `customers.csv`

42,000 rows; 3 columns. `customer_id` is unique. City values are the four canonical names used by the approved order city mapping.

| Column | Logical type | Blank rows | Notes |
|---|---|---:|---|
| `customer_id` | string identifier | 0 | 42,000 distinct |
| `city` | string category | 0 | `Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad` |
| `signup_date` | date | 0 | 400 distinct ISO-looking date strings; observed values include 2025 and 2026 |

## `stores.csv`

28 rows; 3 columns. `store_id` is unique. Each of the four cities has 7 stores: 4 `night_enabled=True`, 3 false (16 enabled, 12 not enabled overall).

| Column | Logical type | Blank rows | Notes |
|---|---|---:|---|
| `store_id` | string identifier | 0 | 28 distinct |
| `city` | string category | 0 | Four city values listed above |
| `night_enabled` | boolean text | 0 | `True` / `False` |

## `riders.csv`

240 rows; 2 columns. `rider_id` is unique. There are 60 riders per each of the four city values.

| Column | Logical type | Blank rows | Notes |
|---|---|---:|---|
| `rider_id` | string identifier | 0 | 240 distinct |
| `city` | string category | 0 | Four city values listed above |

## `experiment_assignment.csv`

42,000 rows; 3 columns. `customer_id` is unique and each row has a customer assignment.

| Column | Logical type | Blank rows | Notes |
|---|---|---:|---|
| `customer_id` | string identifier | 0 | All 42,000 values match customer dimension IDs |
| `experiment_group` | string category | 0 | `free_delivery` 21,098; `control` 20,902 |
| `assigned_at` | date | 0 | One observed value, `2026-09-28`; no time or timezone in the field |

## `cost_rider_by_hour.csv`

24 rows; one row for each integer hour 0–23. Both columns parse as integers/decimal amounts. `hour` is unique and has no gaps. Rider cost per order: hours 00–03 = INR 58; 04–05 = INR 42; 06–21 = INR 34; 22–23 = INR 42. The pipeline resolves order-hour assignment by converting all timestamps to IST first.

| Column | Logical type | Blank rows | Notes |
|---|---|---:|---|
| `hour` | integer | 0 | 0 through 23 |
| `rider_cost_per_order` | decimal currency amount | 0 | INR by context; values 34, 42, 58 |

## `cost_sheet.json`

One object with four keys:

| Key | Logical type | Value / meaning |
|---|---|---|
| `gross_margin_on_goods` | decimal ratio | 0.22 |
| `packaging_cost_per_order` | decimal currency amount | INR 7.00 |
| `night_store_cost_per_store_per_night_inr` | decimal currency amount | INR 2,300.00 |
| `notes` | string | Net revenue formula and instruction that night store cost applies on every night since launch, including spreading cost over that store-night’s orders |

## `questions.md` and `README.md`

The question file contains 12 metric requests and defines night as 00:00–04:00 IST and since-launch start as 2026-09-28 00:00 IST. Approved reporting windows are `[2026-08-03 00:00 IST, 2026-11-23 00:00 IST)` and `[2026-09-28 00:00 IST, 2026-11-23 00:00 IST)` for since launch. Refund IDs ending in `-R` link to delivered parents after removing the suffix; approved mapping and duplicate handling are recorded in `docs/unresolved_decisions.md`.
