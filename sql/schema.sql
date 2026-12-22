-- Zippto Night Owl source schemas. Run from the repository root.
-- all_varchar preserves source strings; typed numeric/date fields are exposed below.
CREATE OR REPLACE VIEW clean_orders AS
SELECT *,
       TRY_CAST(gmv AS DECIMAL(18,2)) AS gmv_num,
       TRY_CAST(discount AS DECIMAL(18,2)) AS discount_num,
       TRY_CAST(delivery_fee AS DECIMAL(18,2)) AS delivery_fee_num,
       TRY_CAST(promised_minutes AS INTEGER) AS promised_minutes_num,
       TRY_CAST(delivered_minutes AS DECIMAL(8,2)) AS delivered_minutes_num,
       TRY_CAST(SUBSTR(created_at_ist, 12, 2) AS INTEGER) AS hour_ist,
       CAST(SUBSTR(cohort_created_at_ist, 1, 10) AS DATE) AS cohort_date_ist,
       CAST(SUBSTR(created_at_ist, 1, 10) AS DATE) AS event_date_ist
FROM read_csv('data/processed/orders_clean.csv', header = true, all_varchar = true);

CREATE OR REPLACE VIEW refund_linkage AS
SELECT *,
       TRY_CAST(refund_gmv AS DECIMAL(18,2)) AS refund_gmv_num,
       TRY_CAST(parent_created_at_ist AS TIMESTAMPTZ) AS parent_created_at_tz
FROM read_csv('data/processed/refund_linkage.csv', header = true, all_varchar = true);

CREATE OR REPLACE VIEW store_night_calendar AS
SELECT *,
       CAST(night_start_date_ist AS DATE) AS night_date,
       TRY_CAST(delivered_night_order_count AS INTEGER) AS delivered_night_order_count_num,
       TRY_CAST(fixed_store_night_cost_inr AS DECIMAL(18,2)) AS fixed_store_night_cost_num,
       TRY_CAST(allocated_cost_per_delivered_night_order_inr AS DECIMAL(18,8)) AS allocated_cost_per_order_num,
       TRY_CAST(zero_order_night_cost_retained_inr AS DECIMAL(18,2)) AS zero_order_cost_num
FROM read_csv('data/processed/store_night_calendar.csv', header = true, all_varchar = true);

CREATE OR REPLACE VIEW rider_cost_by_hour AS
SELECT TRY_CAST(hour AS INTEGER) AS hour_ist,
       TRY_CAST(rider_cost_per_order AS DECIMAL(18,2)) AS rider_cost_per_order
FROM read_csv('data/raw/cost_rider_by_hour.csv', header = true, all_varchar = true);

CREATE OR REPLACE VIEW raw_orders AS
SELECT * FROM read_csv('data/raw/orders.csv', header = true, all_varchar = true);

CREATE OR REPLACE VIEW row_disposition AS
SELECT * FROM read_csv('data/processed/row_disposition.csv', header = true, all_varchar = true);

CREATE OR REPLACE VIEW refund_duplicate_review AS
SELECT * FROM read_csv('data/processed/refund_duplicate_review.csv', header = true, all_varchar = true);

CREATE OR REPLACE VIEW experiment_assignment AS
SELECT * FROM read_csv('data/raw/experiment_assignment.csv', header = true, all_varchar = true);

CREATE OR REPLACE VIEW customers AS
SELECT * FROM read_csv('data/raw/customers.csv', header = true, all_varchar = true);

CREATE OR REPLACE VIEW stores AS
SELECT * FROM read_csv('data/raw/stores.csv', header = true, all_varchar = true);

CREATE OR REPLACE VIEW cost_sheet AS
SELECT * FROM read_json_auto('data/raw/cost_sheet.json');
