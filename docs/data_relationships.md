# Zippto Night Owl data relationships

## Observed key relationships

| From | Key | To | Observed result |
|---|---|---|---|
| `orders.customer_id` | customer identifier | `customers.customer_id` | 917 unmatched order rows; all are flagged tests with `C_TEST_QA`. Other customer references match. |
| `orders.store_id` | store identifier | `stores.store_id` | All order values match the 28 store keys. |
| `orders.rider_id` | rider identifier | `riders.rider_id` | All order values match the 240 rider keys. |
| `experiment_assignment.customer_id` | customer identifier | `customers.customer_id` | All 42,000 assignments match; one assignment per customer. |
| `orders.order_id` | apparent order/event identifier | within `orders.order_id` | 3,702 repeated IDs: 1,133 exact groups and 2,569 conflicting groups. Each repeated group has two rows. |
| refund `orders.order_id` | refund identifier | delivered `orders.order_id` | Removing `-R` maps all 10,128 refund source rows to a delivered parent (10,005 distinct refund IDs/parents). 123 refund IDs repeat: 42 literal duplicate pairs, 81 normalized same-event pairs; one copy is retained per repeated event. |

## Grain and cautions

- `orders.csv` is an event-row table with delivered, refund, and cancellation rows, repeated IDs, plus test rows. The processed clean table is one row per retained event ID after approved normalization/deduplication.
- `customers`, `stores`, and `riders` are one row per dimension ID in this snapshot. Store and rider city strings use four spellings; order city strings use 13 spellings/variants.
- Experiment assignment is one row per customer and groups are `free_delivery` (21,098) and `control` (20,902). It is an assignment table, not a table of exposed orders.
- Refund rows are all negative GMV, use IDs suffixed `-R`, and have blank delivered minutes. The suffix-derived parent key is verified against delivered order IDs for every refund row.
- Naive `app` timestamps are interpreted as IST and `Z` timestamps as UTC under the approved policy. All are converted to IST, with original strings and provenance retained. Cross-source duplicate evidence supports app=IST.
- The approved city map is applied after trimming outer whitespace; original strings remain available in `city_original`.

## Recommended logical model after decisions

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "customer_id (917 test rows unmatched)"
    STORES ||--o{ ORDERS : "store_id"
    RIDERS ||--o{ ORDERS : "rider_id"
    CUSTOMERS ||--o| EXPERIMENT_ASSIGNMENT : "customer_id"
    ORDERS o|--o{ ORDERS : "refund parent verified by suffix in processed data"
```

The self-relationship shown for refund rows is conceptual only. It is not currently implementable as a verified foreign key.

## Cost relationships

- Map each order’s resolved IST hour to `cost_rider_by_hour.hour` to obtain per-order rider cost. `cost_rider_by_hour` has a complete unique 0–23 domain.
- Join orders to `stores` by `store_id` to determine night eligibility.
- The pipeline builds all 16 `night_enabled=True` stores × 56 night starts from 2026-09-28 through 2026-11-22. It counts delivered night orders, allocates INR 2,300 across relevant orders when the count is positive, and retains the full INR 2,300 on zero-order nights.
- `cost_sheet.json` supplies 22% gross margin on (GMV − discount), packaging INR 7/order, and the store-night cost. Refund rows link to delivered parents through the verified suffix key; city and night attribution follow the parent order after IST conversion.
