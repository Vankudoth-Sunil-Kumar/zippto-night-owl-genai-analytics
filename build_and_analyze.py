import json
import duckdb
import pandas as pd
import numpy as np
from scipy import stats

data_dir = r"C:\Users\vanku\.gemini\antigravity\scratch\zippto-night-owl\data"
out_dir = r"C:\Users\vanku\.gemini\antigravity\scratch\zippto-night-owl"

with open(f"{data_dir}/cost_sheet.json") as f:
    cost_sheet = json.load(f)

con = duckdb.connect(f"{out_dir}/zippto.duckdb")

# 1. Load raw tables
con.execute(f"""
CREATE OR REPLACE TABLE raw_orders AS
SELECT * FROM read_csv_auto('{data_dir}/orders.csv', all_varchar=True);
""")
con.execute(f"CREATE OR REPLACE TABLE customers AS SELECT * FROM read_csv_auto('{data_dir}/customers.csv');")
con.execute(f"CREATE OR REPLACE TABLE stores AS SELECT * FROM read_csv_auto('{data_dir}/stores.csv');")
con.execute(f"CREATE OR REPLACE TABLE riders AS SELECT * FROM read_csv_auto('{data_dir}/riders.csv');")
con.execute(f"CREATE OR REPLACE TABLE experiment_assignment AS SELECT * FROM read_csv_auto('{data_dir}/experiment_assignment.csv');")
con.execute(f"CREATE OR REPLACE TABLE cost_rider_by_hour AS SELECT * FROM read_csv_auto('{data_dir}/cost_rider_by_hour.csv');")

# 2. Clean orders:
# - Remove test orders (is_test = 'true' or 'True')
# - Deduplicate by order_id
# - Standardize city
# - Convert timestamps to IST (naive TIMESTAMP in IST)
#   legacy_pos -> UTC ('...Z'), add 5h 30m
#   app -> already IST ('YYYY-MM-DD HH:MM:SS')
con.execute("""
CREATE OR REPLACE TABLE clean_orders_all AS
WITH deduped AS (
    SELECT *,
           ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY created_at) AS rn
    FROM raw_orders
    WHERE LOWER(is_test) != 'true'
)
SELECT
    order_id,
    customer_id,
    store_id,
    rider_id,
    CASE
        WHEN LOWER(TRIM(city)) IN ('bengaluru', 'bangalore', 'blr') THEN 'Bengaluru'
        WHEN LOWER(TRIM(city)) IN ('mumbai', 'bombay') THEN 'Mumbai'
        WHEN LOWER(TRIM(city)) IN ('gurugram', 'gurgaon') THEN 'Gurugram'
        WHEN LOWER(TRIM(city)) IN ('hyderabad', 'hyd') THEN 'Hyderabad'
        ELSE TRIM(city)
    END AS city,
    CASE
        WHEN source_system = 'legacy_pos' THEN
            CAST(strptime(REPLACE(created_at, 'Z', ''), '%Y-%m-%dT%H:%M:%S') AS TIMESTAMP) + INTERVAL '5 hours 30 minutes'
        ELSE
            CAST(strptime(created_at, '%Y-%m-%d %H:%M:%S') AS TIMESTAMP)
    END AS created_at_ist,
    source_system,
    status,
    CAST(gmv AS DOUBLE) AS gmv,
    CAST(discount AS DOUBLE) AS discount,
    CAST(delivery_fee AS DOUBLE) AS delivery_fee,
    promo_code,
    CAST(promised_minutes AS INTEGER) AS promised_minutes,
    CAST(delivered_minutes AS DOUBLE) AS delivered_minutes
FROM deduped
WHERE rn = 1;
""")

# 3. Create refunds lookup and delivered_orders enriched table
con.execute("""
CREATE OR REPLACE TABLE refunds_by_order AS
SELECT
    REPLACE(order_id, '-R', '') AS base_order_id,
    SUM(ABS(gmv)) AS refunded_gmv
FROM clean_orders_all
WHERE status = 'REFUNDED'
GROUP BY 1;
""")

con.execute(f"""
CREATE OR REPLACE TABLE delivered_orders AS
SELECT
    o.*,
    COALESCE(r.refunded_gmv, 0.0) AS refunded_gmv,
    (o.gmv - COALESCE(r.refunded_gmv, 0.0)) AS net_gmv,
    EXTRACT(HOUR FROM o.created_at_ist) AS order_hour,
    CAST(o.created_at_ist AS DATE) AS order_date,
    CASE WHEN EXTRACT(HOUR FROM o.created_at_ist) BETWEEN 0 AND 3 THEN 'Night' ELSE 'Day' END AS hour_band,
    CASE WHEN o.created_at_ist >= TIMESTAMP '2026-09-28 00:00:00' THEN TRUE ELSE FALSE END AS since_launch,
    DATE_DIFF('week', TIMESTAMP '2026-08-03 00:00:00', o.created_at_ist) + 1 AS week_num,
    CASE WHEN o.delivered_minutes <= o.promised_minutes THEN 1 ELSE 0 END AS is_on_time,
    -- Net revenue = 22% of (GMV - discount) + delivery fee
    -- Note: if refunded, GMV is reduced by refunded_gmv
    0.22 * ((o.gmv - COALESCE(r.refunded_gmv, 0.0)) - o.discount) + o.delivery_fee AS net_revenue,
    cr.rider_cost_per_order AS rider_cost,
    {cost_sheet['packaging_cost_per_order']} AS packaging_cost
FROM clean_orders_all o
LEFT JOIN refunds_by_order r ON o.order_id = r.base_order_id
LEFT JOIN cost_rider_by_hour cr ON EXTRACT(HOUR FROM o.created_at_ist) = cr.hour
WHERE o.status = 'DELIVERED';
""")

print("=== 12 BUSINESS QUESTIONS ===")

q1 = con.execute("SELECT COUNT(*) FROM delivered_orders;").fetchone()[0]
print(f"Q1. Delivered orders (all 16 weeks): {q1:,}")

q2 = con.execute("""
SELECT city, ROUND(SUM(net_gmv), 2) AS net_gmv
FROM delivered_orders
WHERE since_launch = TRUE
GROUP BY city
ORDER BY net_gmv DESC;
""").df()
print(f"\nQ2. Net GMV by city since launch:\n{q2.to_string(index=False)}")

q3 = con.execute("""
SELECT
    ROUND(100.0 * SUM(CASE WHEN hour_band = 'Night' THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_share_pct
FROM delivered_orders
WHERE since_launch = TRUE;
""").fetchone()[0]
print(f"\nQ3. Share of orders since launch that are night orders: {q3}%")

q4 = con.execute("""
SELECT hour_band, ROUND(AVG(gmv), 2) AS aov_gmv
FROM delivered_orders
WHERE since_launch = TRUE
GROUP BY hour_band;
""").df()
print(f"\nQ4. AOV (GMV) since launch:\n{q4.to_string(index=False)}")

q5 = con.execute("""
SELECT hour_band, ROUND(100.0 * AVG(is_on_time), 2) AS on_time_pct
FROM delivered_orders
WHERE since_launch = TRUE
GROUP BY hour_band;
""").df()
print(f"\nQ5. On-time % since launch:\n{q5.to_string(index=False)}")

# Q6 & Q7: Night store cost = 2300 per night-enabled store per night since launch
# Let's count exact number of nights since launch (2026-09-28 to max_date)
max_date = con.execute("SELECT MAX(order_date) FROM delivered_orders;").fetchone()[0]
min_launch_date = pd.to_datetime("2026-09-28").date()
num_nights = (max_date - min_launch_date).days + 1
num_night_stores = con.execute("SELECT COUNT(*) FROM stores WHERE night_enabled = TRUE;").fetchone()[0]
total_night_store_cost = num_nights * num_night_stores * cost_sheet['night_store_cost_per_store_per_night_inr']
print(f"\n[Night store cost info: {num_nights} nights * {num_night_stores} stores * 2300 = {total_night_store_cost:,.2f} INR]")

q6 = con.execute(f"""
SELECT
    hour_band,
    COUNT(*) AS orders,
    ROUND(SUM(net_revenue), 2) AS total_net_rev,
    ROUND(SUM(rider_cost + packaging_cost), 2) AS total_var_cost,
    CASE WHEN hour_band = 'Night' THEN {total_night_store_cost} ELSE 0.0 END AS night_store_cost,
    ROUND((SUM(net_revenue - rider_cost - packaging_cost) - CASE WHEN hour_band = 'Night' THEN {total_night_store_cost} ELSE 0.0 END) / COUNT(*), 2) AS cm_per_order
FROM delivered_orders
WHERE since_launch = TRUE
GROUP BY hour_band;
""").df()
print(f"\nQ6. Contribution margin per order since launch:\n{q6.to_string(index=False)}")

q7 = con.execute(f"""
WITH city_stores AS (
    SELECT city, COUNT(*) AS night_stores
    FROM stores
    WHERE night_enabled = TRUE
    GROUP BY city
)
SELECT
    d.city,
    COUNT(*) AS night_orders,
    ROUND((SUM(d.net_revenue - d.rider_cost - d.packaging_cost) - (cs.night_stores * {num_nights} * 2300.0)) / COUNT(*), 2) AS cm_per_night_order
FROM delivered_orders d
JOIN city_stores cs ON d.city = cs.city
WHERE d.since_launch = TRUE AND d.hour_band = 'Night'
GROUP BY d.city, cs.night_stores
ORDER BY cm_per_night_order ASC;
""").df()
print(f"\nQ7. Night CM per order by city:\n{q7.to_string(index=False)}")

q8 = con.execute("""
WITH cust_nights AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM delivered_orders
    WHERE since_launch = TRUE AND hour_band = 'Night'
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS night_customers,
    SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_customers,
    ROUND(100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS repeat_rate_pct
FROM cust_nights;
""").df()
print(f"\nQ8. Night repeat rate:\n{q8.to_string(index=False)}")

q9 = con.execute("""
SELECT
    hour_band,
    ROUND(100.0 * SUM(refunded_gmv) / SUM(gmv), 2) AS refund_rate_pct
FROM delivered_orders
WHERE since_launch = TRUE
GROUP BY hour_band;
""").df()
print(f"\nQ9. Refund rate since launch:\n{q9.to_string(index=False)}")

q10 = con.execute("""
SELECT COUNT(*) - COUNT(DISTINCT order_id) AS dup_rows_removed
FROM raw_orders
WHERE LOWER(is_test) != 'true';
""").fetchone()[0]
print(f"\nQ10. Duplicate order rows removed (non-test): {q10:,}")

q11 = con.execute("""
SELECT COUNT(*) AS utc_raw_rows
FROM raw_orders
WHERE source_system = 'legacy_pos';
""").fetchone()[0]
print(f"Q11. Raw rows with timestamps in UTC (legacy_pos): {q11:,}")

q12 = con.execute("""
WITH user_orders AS (
    SELECT
        e.customer_id,
        e.experiment_group,
        COUNT(d.order_id) AS night_orders
    FROM experiment_assignment e
    LEFT JOIN delivered_orders d
        ON e.customer_id = d.customer_id
        AND d.since_launch = TRUE
        AND d.hour_band = 'Night'
    GROUP BY e.customer_id, e.experiment_group
)
SELECT
    experiment_group,
    COUNT(*) AS assigned_users,
    SUM(night_orders) AS total_night_orders,
    ROUND(AVG(night_orders), 4) AS night_orders_per_user
FROM user_orders
GROUP BY experiment_group;
""").df()
print(f"\nQ12. Experiment readout:\n{q12.to_string(index=False)}")
fd = q12.loc[q12['experiment_group'] == 'free_delivery', 'night_orders_per_user'].values[0]
ctrl = q12.loc[q12['experiment_group'] == 'control', 'night_orders_per_user'].values[0]
lift = 100.0 * (fd - ctrl) / ctrl
print(f"Lift: {lift:.2f}%")
