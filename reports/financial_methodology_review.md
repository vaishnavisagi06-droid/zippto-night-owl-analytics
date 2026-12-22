# Independent financial methodology review

**Subject:** Zippto Night Owl business analysis, before experimentation  
**Result:** The reviewed business results and financial formula are supported by the source definitions and reconcile to the generated reports. No calculation changes were required.

## 1. Contribution margin formula

### Source definition

`data/raw/cost_sheet.json` specifies:

- Gross margin on goods: **22%**.
- Net revenue: **22% × (GMV − discount) + delivery fee**.
- Packaging: **INR 7 per order**.
- Night-enabled store fixed cost: **INR 2,300 per store per night**, for every night since launch.

The rider lookup in `data/raw/cost_rider_by_hour.csv` is:

| IST hours | Rider cost/order |
|---|---:|
| 00–03 | INR 58 |
| 04–05 | INR 42 |
| 06–21 | INR 34 |
| 22–23 | INR 42 |

Both the DuckDB SQL (`sql/business_questions.sql`, shared `delivered_order_financials` view) and Python (`src/analytics/unit_economics.py`) implement the following order-cohort revenue formula:

`recognized net revenue = 0.22 × (delivered GMV − delivered discount + signed refund GMV − refund discount) + delivered delivery fee + refund delivery fee`

Then:

`contribution = recognized net revenue − rider cost − packaging cost − allocated night store cost`

For the night/day result, the complete night store ledger is subtracted from aggregate night contribution before division by night delivered orders. This preserves any zero-order store-night cost instead of losing it in an order-only join.

### Treatment checks

| Item | Implemented treatment | Review |
|---|---|---|
| Gross margin | Uses `gross_margin_on_goods` loaded from `cost_sheet.json` (0.22) | Matches source definition |
| Delivered discounts | Subtracted from delivered GMV before applying the 22% goods margin | Matches `(GMV − discount)` |
| Refund GMV | Signed negative refund GMV is added once to parent GMV in net GMV and to the same goods-margin base in recognized revenue | Matches negative refund-row representation; no second post-revenue subtraction |
| Refund discounts | Refund-row discount is subtracted inside the same `(GMV − discount)` formula | Correct row-level application; all **10,005 retained refund events** have discount `0.0`, so this term makes no numerical change in this dataset |
| Delivery fee | Delivered fee is added outside gross margin | Matches cost sheet |
| Refund delivery fee | Refund-row fee is added with its stored sign, outside gross margin | Correct row-level application; all **10,005 retained refund events** have fee `0.0`, so this term makes no numerical change in this dataset |
| Rider cost | Joined by the delivered parent order’s IST hour from the 24-hour lookup | Correct time basis and rate mapping |
| Packaging | INR 7 per eligible delivered order, loaded from `cost_sheet.json` | Matches source definition |
| Night store cost | Full enabled-store × night calendar cost is included in night contribution; calendar cost is also allocated by store-night to order/hour/city detail | Matches source note, including zero-order-night behavior |

Refunds and the associated refund discount and fee fields are included because the cost sheet defines recognized revenue row-wise as margin on `(GMV − discount)` plus delivery fee, and refund rows are separate signed financial rows linked to delivered parents. Applying that formula to the linked refund event means negative refund GMV reduces net GMV and reduces the goods-margin component of recognized net revenue. Refund discounts and fees follow their own row values. Each refund event is aggregated once to its parent; it is not also subtracted a second time after recognized net revenue is calculated.

### Night contribution reconciliation

The executed inputs for since-launch night delivered orders are:

- Recognized net revenue: **INR 3,253,201.9488**
- Rider cost: **INR 1,701,894.00**
- Packaging: **INR 205,401.00**
- Night store fixed cost: **INR 2,060,800.00**
- Night delivered orders: **29,343**

The underlying night revenue terms independently recompute as `0.22 × (INR 13,940,154.26 delivered GMV − INR 318,078.94 discounts − INR 378,998.28 signed refund amount) + INR 339,725.00 delivery fees = INR 3,253,201.9488 recognized net revenue`. Refund discount and refund delivery-fee totals are both zero.

Equation:

`3,253,201.9488 − 1,701,894 − 205,401 − 2,060,800 = −714,893.0512`

`−714,893.0512 / 29,343 = −INR 24.363325… per night order`, reported as **−INR 24.36/order**.

This matches the assignment definition: recognized net revenue after discounts/refunds, less rider, packaging, and the full night store cost. The cost components in `reports/answer_table.csv` and the unrounded output from SQL/Python agree.

## 2. Duplicate count

Independent raw grouping by `order_id` confirms **3,702** repeated-ID groups, with two rows in each group:

| Raw duplicate category | Raw groups |
|---|---:|
| Exact duplicate groups | 1,133 |
| Conflicting duplicate groups | 2,569 |
| **Total repeated-ID groups** | **3,702** |

The 17 repeated-ID groups containing only test rows consist of **6 exact** and **11 conflicting** groups. Their **34 rows** are excluded by the `is_test=True` rule, so those groups do not generate `duplicate_copy_removed` dispositions. The non-test repeated groups are:

| Non-test category | Groups | Duplicate copies removed |
|---|---:|---:|
| Exact | 1,127 | 1,127 |
| Conflicting, then same meaningful fields after approved city/time normalization | 2,558 | 2,558 |
| **Total** | **3,685** | **3,685** |

Equation:

`3,702 raw repeated-ID groups − 17 test-only groups = 3,685 duplicate copies removed`

All 3,685 removed-copy rows point to an included canonical row with the same `order_id` and matching normalized business fields. The 17 test-only groups (34 rows) are excluded from the final analytical population as tests. The other 3,685 groups each retain one canonical row in the population. Therefore the correct Question 10 answer is **3,685 duplicate order rows removed**; 3,702 is the repeated-group count, not the removed-copy count.

## 3. Store-night allocation

Independent grid check:

- Night-enabled stores: **16** (4 in each city).
- Night-start dates: **56**, from 2026-09-28 through 2026-11-22 inclusive.
- Calendar rows: **16 × 56 = 896** distinct store-night keys.
- Fixed cost per record: **INR 2,300**.
- Total fixed cost: **896 × INR 2,300 = INR 2,060,800**.

City allocation is four enabled stores × 56 nights × INR 2,300:

| City | Store-night rows | Fixed cost |
|---|---:|---:|
| Bengaluru | 224 | INR 515,200 |
| Mumbai | 224 | INR 515,200 |
| Gurugram | 224 | INR 515,200 |
| Hyderabad | 224 | INR 515,200 |
| **Total** | **896** | **INR 2,060,800** |

Every calendar row has a delivered night-order count from 10 to 66. There are **zero zero-order store-nights** in this extract; no fixed cost is omitted. If a zero-order store-night were present, the fixed cost would remain in the full calendar and aggregate night contribution, while its per-order allocation would remain blank. This treatment is visible in both the full-ledger subtraction and the zero-order fields in the source calendar.

The city-level night contribution amounts in `reports/city_economics.csv` are:

- Bengaluru: INR −47,252.8580
- Mumbai: INR −110,717.8748
- Gurugram: INR −280,221.9020
- Hyderabad: INR −276,700.4164

Equation:

`−47,252.8580 − 110,717.8748 − 280,221.9020 − 276,700.4164 = −714,893.0512`

Thus city night contribution sums exactly to the aggregate night contribution before report rounding.

## 4. Reconciliations

### City net GMV

| City | Net GMV since launch |
|---|---:|
| Bengaluru | INR 32,123,771.74 |
| Mumbai | INR 29,164,027.49 |
| Gurugram | INR 17,017,372.66 |
| Hyderabad | INR 16,815,852.52 |
| **Total** | **INR 95,121,024.41** |

The sum equals total delivered GMV less the absolute value of linked refunds for the same parent-order cohort:

`INR 97,003,805.44 gross delivered GMV − INR 1,882,781.03 refunded GMV = INR 95,121,024.41 net GMV`

### Night/day order and GMV split

`29,343 night + 144,383 day = 173,726 since-launch delivered orders`

`INR 13,940,154.26 night GMV + INR 83,063,651.18 day GMV = INR 97,003,805.44 gross delivered GMV`

Net of refunds by parent-order cohort:

`INR 13,561,155.98 night net GMV + INR 81,559,868.43 day net GMV = INR 95,121,024.41 total net GMV`

The component refunds are INR 378,998.28 for night parents and INR 1,503,782.75 for day parents. Gross and net values reconcile without treating a refund row as an extra delivered order.

### Refund rates and cohort

Refunds are linked and classified by the **parent delivered order’s** city, IST time, and daypart. The refund event is not counted as another delivered order. The generated answer table uses absolute refund GMV divided by delivered GMV:

- Night: INR 378,998.28 / INR 13,940,154.26 = **2.72%**.
- Day: INR 1,503,782.75 / INR 83,063,651.18 = **1.81%**.

This is the right parent-order cohort for both periods; late refund-event timestamps do not move refunds out of the parent cohort.

### Experiment denominators

The denominators use every assigned user, including users with zero night orders:

`21,098 free_delivery + 20,902 control = 42,000 assigned users`

- Free delivery: 15,754 night orders / 21,098 assigned users = 0.746706 orders per assigned user.
- Control: 13,589 night orders / 20,902 assigned users = 0.650129 orders per assigned user.
- Descriptive lift: `(0.7467058489 / 0.6501291742 − 1) × 100 = 14.85%`.

No statistical significance claim is made.

## Review conclusion

The SQL formula, Python Decimal formula, cost sheet, linked refund records, duplicate dispositions, store-night calendar, and generated reports agree. City net GMV, daypart order/GMV splits, city contribution, refund rates, and experiment denominators reconcile. **No genuine financial or reconciliation error was found, and no validated result was changed.**
