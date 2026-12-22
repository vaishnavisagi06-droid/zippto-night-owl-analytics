-- Validation checks; run after schema.sql and business_questions.sql.
WITH checks AS (
  SELECT 'raw rows reconcile to one disposition each' AS check_name,
         (SELECT COUNT(*) FROM raw_orders) = (SELECT COUNT(*) FROM row_disposition)
         AND (SELECT COUNT(DISTINCT source_row_number) FROM row_disposition) = (SELECT COUNT(*) FROM raw_orders) AS passed,
         CAST((SELECT COUNT(*) FROM row_disposition) AS VARCHAR) AS observed,
         CAST((SELECT COUNT(*) FROM raw_orders) AS VARCHAR) AS expected
  UNION ALL
  SELECT 'clean rows equal included dispositions',
         (SELECT COUNT(*) FROM clean_orders) = (SELECT COUNT(*) FROM row_disposition WHERE disposition = 'included'),
         CAST((SELECT COUNT(*) FROM clean_orders) AS VARCHAR),
         CAST((SELECT COUNT(*) FROM row_disposition WHERE disposition = 'included') AS VARCHAR)
  UNION ALL
  SELECT 'clean order IDs unique',
         (SELECT COUNT(*) FROM clean_orders) = (SELECT COUNT(DISTINCT order_id) FROM clean_orders),
         CAST((SELECT COUNT(DISTINCT order_id) FROM clean_orders) AS VARCHAR),
         CAST((SELECT COUNT(*) FROM clean_orders) AS VARCHAR)
  UNION ALL
  SELECT 'all test rows excluded',
         (SELECT COUNT(*) FROM clean_orders WHERE is_test = 'True') = 0
         AND (SELECT COUNT(*) FROM row_disposition WHERE disposition = 'excluded_test') =
             (SELECT COUNT(*) FROM raw_orders WHERE is_test = 'True'),
         CAST((SELECT COUNT(*) FROM row_disposition WHERE disposition = 'excluded_test') AS VARCHAR),
         CAST((SELECT COUNT(*) FROM raw_orders WHERE is_test = 'True') AS VARCHAR) || ' excluded; 0 retained'
  UNION ALL
  SELECT 'duplicate copies resolve to included canonical rows',
         (SELECT COUNT(*) FROM row_disposition d LEFT JOIN row_disposition c
          ON TRY_CAST(d.canonical_source_row AS BIGINT) = TRY_CAST(c.source_row_number AS BIGINT)
          WHERE d.disposition = 'duplicate_copy_removed'
            AND (d.canonical_source_row = '' OR c.disposition <> 'included' OR c.order_id <> d.order_id)) = 0,
         CAST((SELECT COUNT(*) FROM row_disposition WHERE disposition = 'duplicate_copy_removed') AS VARCHAR), 'all canonical references valid'
  UNION ALL
  SELECT 'all refund rows have delivered parents',
         (SELECT COUNT(*) FROM refund_linkage WHERE parent_found_delivered <> 'True') = 0
         AND (SELECT COUNT(*) FROM refund_linkage) = (SELECT COUNT(*) FROM raw_orders WHERE status = 'REFUNDED'),
         CAST((SELECT COUNT(*) FROM refund_linkage WHERE parent_found_delivered = 'True') AS VARCHAR),
         CAST((SELECT COUNT(*) FROM raw_orders WHERE status = 'REFUNDED') AS VARCHAR)
  UNION ALL
  SELECT 'refund events represented once in clean output',
         (SELECT COUNT(*) FROM clean_orders WHERE status = 'REFUNDED') =
         (SELECT COUNT(DISTINCT refund_order_id) FROM refund_linkage
          WHERE TRY_CAST(SUBSTR(parent_created_at_ist, 1, 10) AS DATE) >= DATE '2026-08-03'
            AND TRY_CAST(SUBSTR(parent_created_at_ist, 1, 10) AS DATE) < DATE '2026-11-23'),
         CAST((SELECT COUNT(*) FROM clean_orders WHERE status = 'REFUNDED') AS VARCHAR),
         CAST((SELECT COUNT(DISTINCT refund_order_id) FROM refund_linkage
          WHERE TRY_CAST(SUBSTR(parent_created_at_ist, 1, 10) AS DATE) >= DATE '2026-08-03'
            AND TRY_CAST(SUBSTR(parent_created_at_ist, 1, 10) AS DATE) < DATE '2026-11-23') AS VARCHAR)
  UNION ALL
  SELECT 'store-night calendar is complete',
         (SELECT COUNT(*) FROM store_night_calendar) =
           (SELECT COUNT(*) FROM stores WHERE night_enabled = 'True') * DATE_DIFF('day', DATE '2026-09-28', DATE '2026-11-23')
         AND (SELECT COUNT(DISTINCT store_id || '/' || night_start_date_ist) FROM store_night_calendar) = (SELECT COUNT(*) FROM store_night_calendar),
         CAST((SELECT COUNT(*) FROM store_night_calendar) AS VARCHAR),
         CAST((SELECT COUNT(*) FROM stores WHERE night_enabled = 'True') * DATE_DIFF('day', DATE '2026-09-28', DATE '2026-11-23') AS VARCHAR)
  UNION ALL
  SELECT 'fixed store cost present for every store-night',
         (SELECT COUNT(*) FROM store_night_calendar WHERE fixed_store_night_cost_num <>
             (SELECT CAST(night_store_cost_per_store_per_night_inr AS DECIMAL(18,2)) FROM cost_sheet)) = 0
         AND (SELECT SUM(fixed_store_night_cost_num) FROM store_night_calendar) =
             (SELECT COUNT(*) FROM store_night_calendar) *
             (SELECT CAST(night_store_cost_per_store_per_night_inr AS DECIMAL(18,2)) FROM cost_sheet),
         CAST((SELECT SUM(fixed_store_night_cost_num) FROM store_night_calendar) AS VARCHAR),
         'calendar rows × cost_sheet rate'
  UNION ALL
  SELECT 'calendar order counts reconcile',
         (SELECT COUNT(*) FROM (
            SELECT c.store_id, c.night_start_date_ist, c.delivered_night_order_count_num,
                   COALESCE(o.order_count, 0) AS recomputed_count
            FROM store_night_calendar c
            LEFT JOIN (
              SELECT store_id, SUBSTR(created_at_ist, 1, 10) AS order_date, COUNT(*) AS order_count
              FROM clean_orders
              WHERE status = 'DELIVERED' AND CAST(SUBSTR(cohort_created_at_ist, 1, 10) AS DATE) >= DATE '2026-09-28'
                AND CAST(SUBSTR(cohort_created_at_ist, 1, 10) AS DATE) < DATE '2026-11-23'
                AND TRY_CAST(SUBSTR(created_at_ist, 12, 2) AS INTEGER) < 4
              GROUP BY store_id, SUBSTR(created_at_ist, 1, 10)
            ) o ON c.store_id = o.store_id AND c.night_start_date_ist = o.order_date
            WHERE c.delivered_night_order_count_num <> COALESCE(o.order_count, 0)
         )) = 0,
         CAST((SELECT SUM(delivered_night_order_count_num) FROM store_night_calendar) AS VARCHAR), 'matches independent store/date recomputation'
  UNION ALL
  SELECT 'no order/refund conflicts quarantined',
         (SELECT COUNT(*) FROM read_csv('data/processed/quarantined_conflicts.csv', header=true, all_varchar=true)) = 0,
         CAST((SELECT COUNT(*) FROM read_csv('data/processed/quarantined_conflicts.csv', header=true, all_varchar=true)) AS VARCHAR), '0'
  UNION ALL
  SELECT 'night and day reconcile to launch delivered population',
         (SELECT COUNT(*) FROM since_launch_orders) = (SELECT COUNT(*) FROM since_launch_orders WHERE daypart = 'night') + (SELECT COUNT(*) FROM since_launch_orders WHERE daypart = 'day'),
         CAST((SELECT COUNT(*) FROM since_launch_orders WHERE daypart = 'night') + (SELECT COUNT(*) FROM since_launch_orders WHERE daypart = 'day') AS VARCHAR),
         CAST((SELECT COUNT(*) FROM since_launch_orders) AS VARCHAR)
  UNION ALL
  SELECT 'city net GMV reconciles to overall net GMV',
         ABS((SELECT SUM(net_gmv) FROM since_launch_orders) - (SELECT SUM(city_gmv) FROM (SELECT city, SUM(net_gmv) AS city_gmv FROM since_launch_orders GROUP BY city))) < 0.001,
         CAST((SELECT SUM(net_gmv) FROM since_launch_orders) AS VARCHAR),
         CAST((SELECT SUM(city_gmv) FROM (SELECT city, SUM(net_gmv) AS city_gmv FROM since_launch_orders GROUP BY city)) AS VARCHAR)
  UNION ALL
  SELECT 'experiment groups reconcile to assigned users',
         (SELECT COUNT(*) FROM experiment_assignment) = (SELECT COUNT(*) FROM customers WHERE customer_id IN (SELECT customer_id FROM experiment_assignment))
         AND (SELECT COUNT(*) FROM experiment_assignment) =
             (SELECT COUNT(*) FILTER (WHERE experiment_group = 'free_delivery') + COUNT(*) FILTER (WHERE experiment_group = 'control') FROM experiment_assignment),
         CAST((SELECT COUNT(*) FROM experiment_assignment) AS VARCHAR), 'all assigned users in the two declared groups'
  UNION ALL
  SELECT 'refund signed GMV reconciles after repeat-copy removal',
         ABS((SELECT SUM(gmv_num) FROM clean_orders WHERE status = 'REFUNDED') -
             (SELECT SUM(event_gmv) FROM (SELECT order_id, AVG(TRY_CAST(gmv AS DECIMAL(18,2))) AS event_gmv FROM raw_orders WHERE status = 'REFUNDED' GROUP BY order_id))) < 0.001,
         CAST((SELECT SUM(gmv_num) FROM clean_orders WHERE status = 'REFUNDED') AS VARCHAR),
         CAST((SELECT SUM(event_gmv) FROM (SELECT order_id, AVG(TRY_CAST(gmv AS DECIMAL(18,2))) AS event_gmv FROM raw_orders WHERE status = 'REFUNDED' GROUP BY order_id)) AS VARCHAR)
)
SELECT * FROM checks ORDER BY check_name;
