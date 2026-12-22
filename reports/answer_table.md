# Zippto Night Owl business answer table

**Validation:** Every answer passed independent Python/Decimal and DuckDB SQL comparison. No significance test is claimed for the experiment comparison.

## Financial treatment

Refund rows are separate negative GMV events linked to delivered parents. Net GMV is delivered GMV plus signed refund GMV. Recognized net revenue applies the cost sheet formula once to delivered GMV less discounts plus signed refund GMV less refund-row discounts, then adds delivered and refund delivery fees. Refunds therefore reduce both net GMV and recognized net revenue by the goods-margin portion, but each refund is applied only once in each measure. Contribution margin subtracts rider, packaging, and the full enabled-store night cost ledger; the full fixed store cost is subtracted before dividing night contribution by night orders so zero-order store-nights cannot vanish.

## Question 1

**Answer:** 316,981

**Method:** Count cleaned delivered order entities in the full 16-week cohort window.

**Numerator:** 316981  
**Denominator:** N/A  
**Units:** delivered orders  
**Validation:** PASS: DuckDB SQL = independent Python

```sql
SELECT COUNT(*) AS delivered_orders
FROM delivered_order_financials
WHERE cohort_date_ist >= DATE '2026-08-03' AND cohort_date_ist < DATE '2026-11-23';
```

## Question 2

**Answer:** Bengaluru: INR 32,123,771.74; Mumbai: INR 29,164,027.49; Gurugram: INR 17,017,372.66; Hyderabad: INR 16,815,852.52

**Method:** For each delivered parent placed since launch, add its linked signed refund GMV once; group by normalized parent city and rank descending.

**Numerator:** Bengaluru: 32,123,771.74 INR net GMV; Mumbai: 29,164,027.49 INR net GMV; Gurugram: 17,017,372.66 INR net GMV; Hyderabad: 16,815,852.52 INR net GMV  
**Denominator:** N/A (city aggregation)  
**Units:** INR net GMV  
**Validation:** PASS: DuckDB SQL = independent Python

```sql
SELECT city, SUM(net_gmv) AS net_gmv_inr
FROM since_launch_orders
GROUP BY city
ORDER BY net_gmv_inr DESC, city;
```

## Question 3

**Answer:** 16.89%

**Method:** Since-launch night delivered orders divided by all since-launch delivered orders.

**Numerator:** 29343  
**Denominator:** 173726  
**Units:** % of delivered orders  
**Validation:** PASS: DuckDB SQL = independent Python

```sql
SELECT COUNT(*) FILTER (WHERE daypart = 'night') AS night_orders,
       COUNT(*) AS delivered_orders,
       100.0 * COUNT(*) FILTER (WHERE daypart = 'night') / NULLIF(COUNT(*), 0) AS night_order_share_pct
FROM since_launch_orders;
```

## Question 4

**Answer:** Night: INR 475.08/order; day: INR 575.30/order

**Method:** Arithmetic mean of delivered-order GMV separately for IST hours 00:00–03:59 and all other hours since launch.

**Numerator:** Night INR 13,940,154.26; day INR 83,063,651.18  
**Denominator:** Night 29,343; day 144,383 delivered orders  
**Units:** INR/order  
**Validation:** PASS: DuckDB SQL = independent Python

```sql
SELECT daypart, AVG(gmv_num) AS average_gmv_inr, SUM(gmv_num) AS gmv_numerator_inr, COUNT(*) AS order_denominator
FROM since_launch_orders
GROUP BY daypart ORDER BY CASE daypart WHEN 'night' THEN 0 ELSE 1 END;
```

## Question 5

**Answer:** Night: 80.31%; day: 66.58%

**Method:** Delivered orders with delivered_minutes <= promised_minutes divided by delivered orders, by daypart.

**Numerator:** Night 23,566; day 96,136 on time  
**Denominator:** Night 29,343; day 144,383 delivered  
**Units:** % on time  
**Validation:** PASS: DuckDB SQL = independent Python

```sql
SELECT daypart,
       COUNT(*) FILTER (WHERE delivered_minutes_num <= promised_minutes_num) AS on_time_orders,
       COUNT(*) AS delivered_orders,
       100.0 * COUNT(*) FILTER (WHERE delivered_minutes_num <= promised_minutes_num) / NULLIF(COUNT(*), 0) AS on_time_pct
FROM since_launch_orders
GROUP BY daypart ORDER BY CASE daypart WHEN 'night' THEN 0 ELSE 1 END;
```

## Question 6

**Answer:** Night: INR -24.36/order; day: INR 94.88/order

**Method:** Recognized net revenue = 22% × (delivered GMV − discount + signed linked refund GMV − refund discount) + delivery fees and refund fees; subtract rider cost and INR 7 packaging. Subtract full enabled-store night cost from night contribution before dividing by night orders.

**Numerator:** Night INR -714,893.05; day INR 13,699,481.55  
**Denominator:** Night 29,343; day 144,383 delivered orders  
**Units:** INR/order  
**Validation:** PASS: DuckDB SQL = independent Python

```sql
-- Subtract the full store-night calendar from aggregate night contribution so
-- fixed costs remain present even for store-nights without orders.
SELECT daypart,
       SUM(recognized_net_revenue - rider_cost_inr - packaging_cost_inr)
         - CASE WHEN daypart = 'night' THEN (SELECT SUM(fixed_store_night_cost_num) FROM store_night_calendar) ELSE 0 END AS total_contribution_inr,
       COUNT(*) AS order_denominator,
       (SUM(recognized_net_revenue - rider_cost_inr - packaging_cost_inr)
         - CASE WHEN daypart = 'night' THEN (SELECT SUM(fixed_store_night_cost_num) FROM store_night_calendar) ELSE 0 END)
         / NULLIF(COUNT(*), 0) AS contribution_per_order_inr,
       SUM(recognized_net_revenue) AS recognized_net_revenue_inr,
       SUM(rider_cost_inr) AS rider_cost_inr,
       SUM(packaging_cost_inr) AS packaging_cost_inr,
       CASE WHEN daypart = 'night' THEN (SELECT SUM(fixed_store_night_cost_num) FROM store_night_calendar) ELSE 0 END AS store_night_cost_inr
FROM order_economics
GROUP BY daypart ORDER BY CASE daypart WHEN 'night' THEN 0 ELSE 1 END;
```

## Question 7

**Answer:** Hyderabad: INR -54.67/night order

**Method:** For each city, sum night recognized net revenue less rider and packaging costs, subtract all fixed store-night costs in that city, then divide by city night delivered orders.

**Numerator:** Hyderabad INR -276,700.42 contribution  
**Denominator:** 5,061 night orders  
**Units:** city; INR/night order  
**Validation:** PASS: DuckDB SQL = independent Python

```sql
WITH city_order_base AS (
  SELECT city, SUM(recognized_net_revenue - rider_cost_inr - packaging_cost_inr) AS pre_store_contribution_inr,
         COUNT(*) AS night_order_denominator
  FROM order_economics WHERE daypart = 'night' GROUP BY city
), city_fixed_cost AS (
  SELECT city, SUM(fixed_store_night_cost_num) AS store_night_cost_inr
  FROM store_night_calendar GROUP BY city
)
SELECT b.city,
       b.pre_store_contribution_inr - COALESCE(c.store_night_cost_inr, 0) AS night_contribution_inr,
       b.night_order_denominator,
       (b.pre_store_contribution_inr - COALESCE(c.store_night_cost_inr, 0)) / NULLIF(b.night_order_denominator, 0) AS night_contribution_per_order_inr
FROM city_order_base b LEFT JOIN city_fixed_cost c USING (city)
ORDER BY night_contribution_per_order_inr ASC, city;
```

## Question 8

**Answer:** 85.72%

**Method:** Customers with at least two since-launch night delivered orders divided by customers with at least one; one count per cleaned order.

**Numerator:** 7687  
**Denominator:** 8968  
**Units:** % of night customers  
**Validation:** PASS: DuckDB SQL = independent Python

```sql
WITH per_customer AS (
  SELECT customer_id, COUNT(*) AS night_orders
  FROM since_launch_orders WHERE daypart = 'night'
  GROUP BY customer_id
)
SELECT COUNT(*) FILTER (WHERE night_orders >= 2) AS repeat_customers,
       COUNT(*) AS night_customers,
       100.0 * COUNT(*) FILTER (WHERE night_orders >= 2) / NULLIF(COUNT(*), 0) AS night_repeat_rate_pct
FROM per_customer;
```

## Question 9

**Answer:** Night: 2.72%; day: 1.81%

**Method:** Absolute signed refund GMV linked to each parent-order daypart divided by delivered GMV in the same parent-order daypart. Refunds are not counted as a second delivered order.

**Numerator:** Night INR 378,998.28; day INR 1,503,782.75 refunded GMV  
**Denominator:** Night INR 13,940,154.26; day INR 83,063,651.18 delivered GMV  
**Units:** % of delivered GMV  
**Validation:** PASS: DuckDB SQL = independent Python

```sql
SELECT daypart,
       SUM(ABS(refund_gmv)) AS refunded_gmv_inr,
       SUM(gmv_num) AS delivered_gmv_inr,
       100.0 * SUM(ABS(refund_gmv)) / NULLIF(SUM(gmv_num), 0) AS refund_rate_pct
FROM since_launch_orders
GROUP BY daypart ORDER BY CASE daypart WHEN 'night' THEN 0 ELSE 1 END;
```

## Question 10

**Answer:** 3,685

**Method:** Count rows marked duplicate_copy_removed in the validated row-level disposition table; test-only duplicate groups are excluded as tests.

**Numerator:** 3685  
**Denominator:** N/A  
**Units:** duplicate source rows removed  
**Validation:** PASS: DuckDB SQL = independent Python

```sql
SELECT COUNT(*) AS duplicate_order_rows_removed
FROM row_disposition WHERE disposition = 'duplicate_copy_removed';
```

## Question 11

**Answer:** 102,224

**Method:** Count raw orders.csv rows whose original created_at string ends in explicit UTC marker Z.

**Numerator:** 102224  
**Denominator:** 340,249 raw rows  
**Units:** raw UTC-stamped rows  
**Validation:** PASS: DuckDB SQL = independent Python

```sql
SELECT COUNT(*) AS raw_utc_stamped_rows
FROM raw_orders WHERE ENDS_WITH(created_at, 'Z');
```

## Question 12

**Answer:** Free delivery: 0.746706 orders/user (15,754 / 21,098); control: 0.650129 orders/user (13,589 / 20,902); lift: 14.85%

**Method:** Count since-launch night delivered orders by assigned user, left-join onto every assignment, divide by all assigned users in each group including zero-order users; lift = (treatment rate / control rate − 1) × 100.

**Numerator:** Free delivery 15,754; control 13,589 night orders  
**Denominator:** Free delivery 21,098; control 20,902 assigned users  
**Units:** night orders/assigned user; % lift  
**Validation:** PASS: DuckDB SQL = independent Python

```sql
WITH user_night_orders AS (
  SELECT a.customer_id, a.experiment_group, COUNT(o.order_id) AS night_orders
  FROM experiment_assignment a
  LEFT JOIN since_launch_orders o ON o.customer_id = a.customer_id AND o.daypart = 'night'
  GROUP BY a.customer_id, a.experiment_group
), group_rates AS (
  SELECT experiment_group, COUNT(*) AS assigned_users, SUM(night_orders) AS night_orders,
         SUM(night_orders)::DOUBLE / NULLIF(COUNT(*), 0) AS night_orders_per_assigned_user
  FROM user_night_orders GROUP BY experiment_group
)
SELECT experiment_group, assigned_users, night_orders, night_orders_per_assigned_user,
       100.0 * (MAX(night_orders_per_assigned_user) FILTER (WHERE experiment_group = 'free_delivery') OVER () /
                NULLIF(MAX(night_orders_per_assigned_user) FILTER (WHERE experiment_group = 'control') OVER (), 0) - 1) AS treatment_lift_pct
FROM group_rates ORDER BY CASE experiment_group WHEN 'free_delivery' THEN 0 ELSE 1 END;
```

## Experiment interpretation

The free-delivery group had a higher descriptive night-orders-per-assigned-user rate than control in this extract. This is a descriptive comparison only; no confidence interval, hypothesis test, or statistical significance claim is made.
