# Approved decisions and unresolved items

## Decision log

| ID | Area | Approved policy / decision | Status and evidence |
|---|---|---|---|
| D-01 | Timezones | Naive `app` timestamps are interpreted as Asia/Kolkata (IST); timestamps ending in `Z` are UTC; convert all to IST before time filters/classification. Preserve original string and provenance. | Implemented. Evidence: all 1,547 cross-source duplicate pairs with different timestamp representations match to the same instant after interpreting app as IST and converting UTC `Z` to IST. |
| D-02 | Order duplicates | Remove one of 1,133 literal exact duplicate groups. For other repeated IDs, normalize timestamp and city, then compare meaningful business fields. Retain one deterministic canonical source row only when fields agree; quarantine any group with remaining field conflict. | Implemented. All 3,685 non-test repeated-ID groups agree after normalization; 0 unresolved order conflicts. Seventeen repeated-ID groups contain only test rows and are excluded under D-05. |
| D-03 | Refund linkage and repeats | Remove `-R` to derive the parent ID. Confirm parent is delivered. Repeated refund IDs are repeated records when their meaningful fields agree after normalization; do not double count. Quarantine remaining financial conflicts. Assign refund cohort/window by the linked parent order timestamp while retaining the refund event timestamp. | Implemented. All 10,128 refund rows match delivered parents. 123 repeated IDs: 42 exact duplicate pairs and 81 normalized same-event pairs; 0 remaining refund conflicts. |
| D-04 | City mapping | Apply Bombay/mumbai → Mumbai; bengaluru/Bangalore/BLR → Bengaluru; Gurgaon/gurugram → Gurugram; hyderabad/Hyd → Hyderabad. Preserve original city. | Implemented, with outer whitespace trimmed before case-insensitive mapping so the observed trailing-space values are mapped. Original order city is retained as `city_original`. |
| D-05 | Test rows | Exclude every row with `is_test=True`. | Implemented: 917 rows excluded. |
| D-06 | Promotions | Blank `promo_code` means no promo. The `discount` field remains the authoritative monetary discount. | Implemented via `promo_code_normalized` and `has_promo`; original field and discount are retained. |
| D-07 | Reporting windows | Full window `[2026-08-03 00:00 IST, 2026-11-23 00:00 IST)`; since-launch `[2026-09-28 00:00 IST, 2026-11-23 00:00 IST)`. Store-night accrual uses 56 starts, Sep 28 through Nov 22. Refunds inherit the linked parent order’s cohort timestamp. | Implemented. 36 refund event timestamps are after the full-window cutoff, but their linked delivered parents are inside the window; all 36 are retained. No non-test parent/order cohort timestamps are outside the full window. |
| D-08 | Store-night costs | Create complete enabled-store × night-start-date calendar, include zero-order nights, allocate INR 2,300 across relevant delivered night orders, and retain zero-order cost. | Implemented in `data/processed/store_night_calendar.csv`; cost remains explicit on every row, per-order allocation is blank for zero-order nights, and the full fixed cost is retained in a separate field. |
| D-09 | Raw-file handling | Raw files are immutable inputs; all transformations and artifacts are separate. | Implemented. Pipeline reads `data/raw/orders.csv` and dimensions and writes only to `data/processed/`. |

## Remaining unresolved items

No unresolved timezone, city, duplicate, refund-linkage, promo, or reporting-window policy remains from the approved list. The pipeline found zero order or refund groups with a remaining meaningful business/financial conflict after approved normalization. It writes a quarantine file and exits with an error if a future run finds one.

No final business answers have been calculated. Store-night calendar counts and allocations are pipeline support artifacts, not final business metrics.
