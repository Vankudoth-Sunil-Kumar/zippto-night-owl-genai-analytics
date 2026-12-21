-- Zippto Night Owl: 12 Business Questions (DuckDB SQL)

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
GROUP BY hour_band;

-- Q5: On-time % for night and day orders since launch
SELECT hour_band, ROUND(100.0 * AVG(is_on_time), 2) AS on_time_pct
FROM delivered_orders
WHERE since_launch = TRUE
GROUP BY hour_band;

-- Q8: Night repeat rate (customers with >= 2 night orders since launch)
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

-- Q9: Refund rate (refunded GMV as % of GMV) for night and day since launch
SELECT hour_band, ROUND(100.0 * SUM(refunded_gmv) / SUM(gmv), 2) AS refund_rate_pct
FROM delivered_orders
WHERE since_launch = TRUE
GROUP BY hour_band;

-- Q10: Duplicate order rows removed (non-test)
SELECT COUNT(*) - COUNT(DISTINCT order_id) AS dup_rows_removed
FROM raw_orders
WHERE LOWER(is_test) != 'true';

-- Q11: Raw rows with timestamps in UTC
SELECT COUNT(*) AS utc_raw_rows
FROM raw_orders
WHERE source_system = 'legacy_pos';
