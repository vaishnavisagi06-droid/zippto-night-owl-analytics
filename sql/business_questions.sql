-- Zippto Night Owl business question queries. Run after sql/schema.sql from repo root.
-- Shared analytical views keep all questions on the same cleaned order cohort.
CREATE OR REPLACE TEMP VIEW refund_by_parent AS
SELECT cohort_order_id AS parent_order_id,
       SUM(gmv_num) AS refund_gmv,
       SUM(discount_num) AS refund_discount,
       SUM(delivery_fee_num) AS refund_delivery_fee,
       COUNT(*) AS refund_event_count
FROM clean_orders
WHERE status = 'REFUNDED'
GROUP BY cohort_order_id;

CREATE OR REPLACE TEMP VIEW unit_cost_inputs AS
SELECT CAST(gross_margin_on_goods AS DECIMAL(8,4)) AS gross_margin_on_goods,
       CAST(packaging_cost_per_order AS DECIMAL(18,2)) AS packaging_cost_per_order,
       CAST(night_store_cost_per_store_per_night_inr AS DECIMAL(18,2)) AS night_store_cost_per_store_per_night_inr
FROM cost_sheet;

CREATE OR REPLACE TEMP VIEW delivered_order_financials AS
SELECT d.order_id,
       d.customer_id,
       d.store_id,
       d.city,
       d.cohort_date_ist,
       d.created_at_ist,
       d.hour_ist,
       CASE WHEN d.hour_ist < 4 THEN 'night' ELSE 'day' END AS daypart,
       d.gmv_num,
       d.discount_num,
       d.delivery_fee_num,
       d.promised_minutes_num,
       d.delivered_minutes_num,
       COALESCE(r.refund_gmv, 0::DECIMAL(18,2)) AS refund_gmv,
       COALESCE(r.refund_discount, 0::DECIMAL(18,2)) AS refund_discount,
       COALESCE(r.refund_delivery_fee, 0::DECIMAL(18,2)) AS refund_delivery_fee,
       d.gmv_num + COALESCE(r.refund_gmv, 0::DECIMAL(18,2)) AS net_gmv,
       ci.gross_margin_on_goods *
         (d.gmv_num - d.discount_num + COALESCE(r.refund_gmv, 0::DECIMAL(18,2)) - COALESCE(r.refund_discount, 0::DECIMAL(18,2)))
         + d.delivery_fee_num + COALESCE(r.refund_delivery_fee, 0::DECIMAL(18,2)) AS recognized_net_revenue
FROM clean_orders d
LEFT JOIN refund_by_parent r ON r.parent_order_id = d.order_id
CROSS JOIN unit_cost_inputs ci
WHERE d.status = 'DELIVERED' AND d.is_test = 'False';

CREATE OR REPLACE TEMP VIEW since_launch_orders AS
SELECT * FROM delivered_order_financials
WHERE cohort_date_ist >= DATE '2026-09-28' AND cohort_date_ist < DATE '2026-11-23';

CREATE OR REPLACE TEMP VIEW order_economics AS
SELECT o.*,
       h.rider_cost_per_order AS rider_cost_inr,
       ci.packaging_cost_per_order AS packaging_cost_inr,
       CASE WHEN o.daypart = 'night' THEN COALESCE(c.allocated_cost_per_order_num, 0::DECIMAL(18,8)) ELSE 0::DECIMAL(18,8) END AS allocated_store_night_cost_inr,
       o.recognized_net_revenue - h.rider_cost_per_order - ci.packaging_cost_per_order
         - CASE WHEN o.daypart = 'night' THEN COALESCE(c.allocated_cost_per_order_num, 0::DECIMAL(18,8)) ELSE 0::DECIMAL(18,8) END AS contribution_inr
FROM since_launch_orders o
LEFT JOIN rider_cost_by_hour h ON h.hour_ist = o.hour_ist
LEFT JOIN store_night_calendar c
  ON c.store_id = o.store_id AND c.night_date = o.cohort_date_ist AND o.daypart = 'night'
CROSS JOIN unit_cost_inputs ci;

-- QUESTION 1: delivered orders across the full approved 16-week cohort window.
SELECT COUNT(*) AS delivered_orders
FROM delivered_order_financials
WHERE cohort_date_ist >= DATE '2026-08-03' AND cohort_date_ist < DATE '2026-11-23';

-- QUESTION 2: net GMV by city, ordered from highest to lowest.
SELECT city, SUM(net_gmv) AS net_gmv_inr
FROM since_launch_orders
GROUP BY city
ORDER BY net_gmv_inr DESC, city;

-- QUESTION 3: night share of since-launch delivered orders.
SELECT COUNT(*) FILTER (WHERE daypart = 'night') AS night_orders,
       COUNT(*) AS delivered_orders,
       100.0 * COUNT(*) FILTER (WHERE daypart = 'night') / NULLIF(COUNT(*), 0) AS night_order_share_pct
FROM since_launch_orders;

-- QUESTION 4: average delivered GMV by daypart since launch.
SELECT daypart, AVG(gmv_num) AS average_gmv_inr, SUM(gmv_num) AS gmv_numerator_inr, COUNT(*) AS order_denominator
FROM since_launch_orders
GROUP BY daypart ORDER BY CASE daypart WHEN 'night' THEN 0 ELSE 1 END;

-- QUESTION 5: on-time delivered orders by daypart since launch.
SELECT daypart,
       COUNT(*) FILTER (WHERE delivered_minutes_num <= promised_minutes_num) AS on_time_orders,
       COUNT(*) AS delivered_orders,
       100.0 * COUNT(*) FILTER (WHERE delivered_minutes_num <= promised_minutes_num) / NULLIF(COUNT(*), 0) AS on_time_pct
FROM since_launch_orders
GROUP BY daypart ORDER BY CASE daypart WHEN 'night' THEN 0 ELSE 1 END;

-- QUESTION 6: contribution margin per delivered order by daypart.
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

-- QUESTION 7: city with the most negative night contribution margin per night order.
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

-- QUESTION 8: repeat rate among customers with at least one night delivered order.
WITH per_customer AS (
  SELECT customer_id, COUNT(*) AS night_orders
  FROM since_launch_orders WHERE daypart = 'night'
  GROUP BY customer_id
)
SELECT COUNT(*) FILTER (WHERE night_orders >= 2) AS repeat_customers,
       COUNT(*) AS night_customers,
       100.0 * COUNT(*) FILTER (WHERE night_orders >= 2) / NULLIF(COUNT(*), 0) AS night_repeat_rate_pct
FROM per_customer;

-- QUESTION 9: linked refunded GMV as a percentage of delivered GMV by parent-order daypart.
SELECT daypart,
       SUM(ABS(refund_gmv)) AS refunded_gmv_inr,
       SUM(gmv_num) AS delivered_gmv_inr,
       100.0 * SUM(ABS(refund_gmv)) / NULLIF(SUM(gmv_num), 0) AS refund_rate_pct
FROM since_launch_orders
GROUP BY daypart ORDER BY CASE daypart WHEN 'night' THEN 0 ELSE 1 END;

-- QUESTION 10: duplicate copy rows removed by the validated disposition pipeline.
SELECT COUNT(*) AS duplicate_order_rows_removed
FROM row_disposition WHERE disposition = 'duplicate_copy_removed';

-- QUESTION 11: raw source rows explicitly stamped in UTC.
SELECT COUNT(*) AS raw_utc_stamped_rows
FROM raw_orders WHERE ENDS_WITH(created_at, 'Z');

-- QUESTION 12: night delivered orders per assigned user; all assigned users included.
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

-- SUPPORT: HOURLY ECONOMICS
WITH hourly AS (
  SELECT hour_ist, COUNT(*) AS orders,
         SUM(gmv_num) AS gmv_inr, SUM(net_gmv) AS net_gmv_inr,
         SUM(recognized_net_revenue) AS recognized_net_revenue_inr,
         SUM(rider_cost_inr) AS rider_cost_inr,
         SUM(packaging_cost_inr) AS packaging_cost_inr,
         SUM(allocated_store_night_cost_inr) AS allocated_store_night_cost_inr,
         SUM(contribution_inr) AS contribution_inr
  FROM order_economics GROUP BY hour_ist
)
SELECT h.hour_ist, CASE WHEN h.hour_ist < 4 THEN 'night' ELSE 'day' END AS daypart,
       COALESCE(a.orders, 0) AS orders,
       COALESCE(a.gmv_inr, 0) AS gmv_inr, COALESCE(a.net_gmv_inr, 0) AS net_gmv_inr,
       COALESCE(a.recognized_net_revenue_inr, 0) AS recognized_net_revenue_inr,
       COALESCE(a.rider_cost_inr, 0) AS rider_cost_inr,
       COALESCE(a.packaging_cost_inr, 0) AS packaging_cost_inr,
       COALESCE(a.allocated_store_night_cost_inr, 0) AS allocated_store_night_cost_inr,
       COALESCE(a.contribution_inr, 0) AS contribution_inr,
       a.contribution_inr / NULLIF(a.orders, 0) AS contribution_per_order_inr
FROM range(24) AS h(hour_ist)
LEFT JOIN hourly a USING (hour_ist)
ORDER BY h.hour_ist;
