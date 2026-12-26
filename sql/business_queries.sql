-- Zippto Night Owl: All 12 Business Questions (DuckDB SQL)

-- Q1: Delivered orders after cleaning (all 16 weeks)
SELECT COUNT(*) AS delivered_orders FROM delivered_orders;

-- Q2: Net GMV by city since launch, ranked
SELECT city, ROUND(SUM(net_gmv), 2) AS net_gmv
FROM delivered_orders
WHERE since_launch = TRUE
GROUP BY city
ORDER BY net_gmv DESC;

-- Q3: Share of orders since launch that are night orders (%)
SELECT ROUND(100.0 * SUM(CASE WHEN hour_band = 'Night' THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_share_pct
FROM delivered_orders
WHERE since_launch = TRUE;

-- Q4: Average order value (GMV) of night and day orders since launch
SELECT hour_band, ROUND(AVG(gmv), 2) AS aov_gmv
FROM delivered_orders
WHERE since_launch = TRUE
GROUP BY hour_band
ORDER BY hour_band;

-- Q5: On-time % (delivered within promised minutes) for night and day orders since launch
SELECT hour_band, ROUND(100.0 * AVG(is_on_time), 2) AS on_time_pct
FROM delivered_orders
WHERE since_launch = TRUE
GROUP BY hour_band
ORDER BY hour_band;

-- Q6: Contribution margin per order for night and day orders since launch (including zero-order store-nights)
WITH win AS (
    SELECT (DATE_DIFF('day', DATE '2026-09-28', MAX(order_date)) + 1)
           * (SELECT COUNT(*) FROM stores WHERE night_enabled = TRUE)
           * 2300.0 AS fixed_night_cost
    FROM delivered_orders
)
SELECT
    d.hour_band,
    ROUND((SUM(d.net_revenue - d.rider_cost - d.packaging_cost)
           - CASE WHEN d.hour_band = 'Night' THEN MAX(w.fixed_night_cost) ELSE 0.0 END) / COUNT(*), 2) AS cm_per_order
FROM delivered_orders d
CROSS JOIN win w
WHERE d.since_launch = TRUE
GROUP BY d.hour_band
ORDER BY d.hour_band;

-- Q7: City with most negative contribution margin per night order
WITH city_fixed AS (
    SELECT s.city,
           COUNT(*) * (SELECT DATE_DIFF('day', DATE '2026-09-28', MAX(order_date)) + 1 FROM delivered_orders) * 2300.0 AS fixed_cost
    FROM stores s
    WHERE s.night_enabled = TRUE
    GROUP BY s.city
)
SELECT
    d.city,
    ROUND((SUM(d.net_revenue - d.rider_cost - d.packaging_cost) - MAX(cf.fixed_cost)) / COUNT(*), 2) AS cm_per_night_order
FROM delivered_orders d
JOIN city_fixed cf ON d.city = cf.city
WHERE d.since_launch = TRUE AND d.hour_band = 'Night'
GROUP BY d.city
ORDER BY cm_per_night_order ASC
LIMIT 1;

-- Q8: Night repeat rate (customers with >= 2 night orders since launch)
WITH cust_nights AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM delivered_orders
    WHERE since_launch = TRUE AND hour_band = 'Night'
    GROUP BY customer_id
)
SELECT
    ROUND(100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS repeat_rate_pct
FROM cust_nights;

-- Q9: Refund rate (refunded GMV as % of GMV) for night and day since launch
SELECT hour_band, ROUND(100.0 * SUM(refunded_gmv) / SUM(gmv), 2) AS refund_rate_pct
FROM delivered_orders
WHERE since_launch = TRUE
GROUP BY hour_band
ORDER BY hour_band;

-- Q10: Duplicate order rows removed (non-test)
SELECT COUNT(*) - COUNT(DISTINCT order_id) AS dup_rows_removed
FROM raw_orders
WHERE LOWER(is_test) != 'true';

-- Q11: Raw rows with timestamps in UTC
SELECT COUNT(*) AS utc_raw_rows
FROM raw_orders
WHERE source_system = 'legacy_pos';

-- Q12: Experiment night orders per assigned user and % lift since launch
WITH uo AS (
    SELECT e.customer_id, e.experiment_group, COUNT(d.order_id) AS n_ord
    FROM experiment_assignment e
    LEFT JOIN delivered_orders d
        ON e.customer_id = d.customer_id AND d.since_launch = TRUE AND d.hour_band = 'Night'
    GROUP BY e.customer_id, e.experiment_group
),
grp AS (
    SELECT experiment_group, AVG(n_ord) AS ord_per_user
    FROM uo
    GROUP BY experiment_group
)
SELECT
    ROUND(MAX(CASE WHEN experiment_group = 'free_delivery' THEN ord_per_user END), 4) AS fd_per_user,
    ROUND(MAX(CASE WHEN experiment_group = 'control' THEN ord_per_user END), 4) AS ctrl_per_user,
    ROUND(100.0 * (
        MAX(CASE WHEN experiment_group = 'free_delivery' THEN ord_per_user END)
        - MAX(CASE WHEN experiment_group = 'control' THEN ord_per_user END)
    ) / MAX(CASE WHEN experiment_group = 'control' THEN ord_per_user END), 2) AS lift_pct
FROM grp;
