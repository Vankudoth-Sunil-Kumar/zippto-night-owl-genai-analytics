"""Core business analytics, 12 business questions, customer intelligence, and operational metrics."""

import duckdb
import numpy as np
import pandas as pd
from scipy import stats

from src.experiment import _welch_row
from src.filters import EXPERIMENT_GROUPS, _normalize_cities
from src.metrics import get_city_night_economics, get_unit_economics_by_band


def get_twelve_questions(con: duckdb.DuckDBPyConnection) -> list[dict]:
    """Compute and return all 12 challenge questions dynamically from DuckDB."""
    q1 = con.execute("SELECT COUNT(*) FROM delivered_orders").fetchone()[0]
    q2_df = con.execute(
        "SELECT city, ROUND(SUM(net_gmv), 2) AS net_gmv FROM delivered_orders WHERE since_launch = TRUE GROUP BY city ORDER BY net_gmv DESC"
    ).df()
    q3 = con.execute(
        "SELECT ROUND(100.0 * SUM(CASE WHEN hour_band = 'Night' THEN 1 ELSE 0 END) / COUNT(*), 2) FROM delivered_orders WHERE since_launch = TRUE"
    ).fetchone()[0]
    q4_df = con.execute(
        "SELECT hour_band, ROUND(AVG(gmv), 2) AS aov FROM delivered_orders WHERE since_launch = TRUE GROUP BY hour_band"
    ).df().set_index("hour_band")
    q5_df = con.execute(
        "SELECT hour_band, ROUND(100.0 * AVG(is_on_time), 2) AS otp FROM delivered_orders WHERE since_launch = TRUE GROUP BY hour_band"
    ).df().set_index("hour_band")
    ue_df = get_unit_economics_by_band(con).set_index("hour_band")
    city_night = get_city_night_economics(con)
    q8_df = con.execute(
        """
        WITH cn AS (
            SELECT customer_id, COUNT(*) AS n
            FROM delivered_orders
            WHERE since_launch = TRUE AND hour_band = 'Night'
            GROUP BY customer_id
        )
        SELECT COUNT(*) AS total_cust,
               SUM(CASE WHEN n >= 2 THEN 1 ELSE 0 END) AS rep_cust,
               ROUND(100.0 * SUM(CASE WHEN n >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS rate
        FROM cn
        """
    ).df()
    q9_df = con.execute(
        "SELECT hour_band, ROUND(100.0 * SUM(refunded_gmv) / SUM(gmv), 2) AS rr FROM delivered_orders WHERE since_launch = TRUE GROUP BY hour_band"
    ).df().set_index("hour_band")
    q10 = con.execute(
        "SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM raw_orders WHERE LOWER(is_test) != 'true'"
    ).fetchone()[0]
    q11 = con.execute(
        "SELECT COUNT(*) FROM raw_orders WHERE source_system = 'legacy_pos'"
    ).fetchone()[0]
    q12_df = con.execute(
        """
        WITH uo AS (
            SELECT e.customer_id, e.experiment_group, COUNT(d.order_id) AS n_ord
            FROM experiment_assignment e
            LEFT JOIN delivered_orders d
                ON e.customer_id = d.customer_id
                AND d.since_launch = TRUE AND d.hour_band = 'Night'
            GROUP BY e.customer_id, e.experiment_group
        )
        SELECT experiment_group, ROUND(AVG(n_ord), 4) AS ord_per_user
        FROM uo GROUP BY experiment_group
        """
    ).df().set_index("experiment_group")
    fd_rate = q12_df.loc["free_delivery", "ord_per_user"]
    ctrl_rate = q12_df.loc["control", "ord_per_user"]
    lift = round(100.0 * (fd_rate - ctrl_rate) / ctrl_rate, 2)

    q2_str = ", ".join(f"{r['city']} (₹{r['net_gmv']:,.2f})" for _, r in q2_df.iterrows())
    worst_city = city_night.iloc[0]

    return [
        {
            "#": 1,
            "Question": "Delivered orders after cleaning (all 16 weeks)",
            "Answer": f"{q1:,}",
            "Query used": "SELECT COUNT(*) FROM delivered_orders;",
        },
        {
            "#": 2,
            "Question": "Net GMV by city since launch (ranked)",
            "Answer": q2_str,
            "Query used": "SELECT city, ROUND(SUM(net_gmv), 2) FROM delivered_orders WHERE since_launch = TRUE GROUP BY city ORDER BY 2 DESC;",
        },
        {
            "#": 3,
            "Question": "Share of orders since launch that are night orders",
            "Answer": f"{q3:.2f}%",
            "Query used": "SELECT ROUND(100.0 * SUM(CASE WHEN hour_band = 'Night' THEN 1 ELSE 0 END) / COUNT(*), 2) FROM delivered_orders WHERE since_launch = TRUE;",
        },
        {
            "#": 4,
            "Question": "Average order value (GMV) of night vs day orders",
            "Answer": f"Day: ₹{q4_df.loc['Day', 'aov']:.2f} | Night: ₹{q4_df.loc['Night', 'aov']:.2f}",
            "Query used": "SELECT hour_band, ROUND(AVG(gmv), 2) FROM delivered_orders WHERE since_launch = TRUE GROUP BY hour_band;",
        },
        {
            "#": 5,
            "Question": "On-time % for night vs day orders since launch",
            "Answer": f"Night: {q5_df.loc['Night', 'otp']:.2f}% | Day: {q5_df.loc['Day', 'otp']:.2f}%",
            "Query used": "SELECT hour_band, ROUND(100.0 * AVG(is_on_time), 2) FROM delivered_orders WHERE since_launch = TRUE GROUP BY hour_band;",
        },
        {
            "#": 6,
            "Question": "Contribution margin per order since launch",
            "Answer": f"Day: +₹{ue_df.loc['Day', 'cm_per_order']:.2f} | Night: ₹{ue_df.loc['Night', 'cm_per_order']:.2f}",
            "Query used": "SELECT hour_band, ROUND((SUM(net_revenue - rider_cost - packaging_cost) - CASE WHEN hour_band='Night' THEN 2060800.0 ELSE 0.0 END)/COUNT(*), 2) FROM delivered_orders WHERE since_launch=TRUE GROUP BY hour_band;",
        },
        {
            "#": 7,
            "Question": "City with most negative CM per night order",
            "Answer": f"{worst_city['city']} (₹{worst_city['cm_per_night_order']:.2f})",
            "Query used": "SELECT city, ROUND((SUM(net_revenue - rider_cost - packaging_cost) - 515200.0)/COUNT(*), 2) FROM delivered_orders WHERE since_launch=TRUE AND hour_band='Night' GROUP BY city ORDER BY 2 ASC LIMIT 1;",
        },
        {
            "#": 8,
            "Question": "Night repeat rate (2+ night orders since launch)",
            "Answer": f"{q8_df.loc[0, 'rate']:.2f}% ({int(q8_df.loc[0, 'rep_cust']):,} / {int(q8_df.loc[0, 'total_cust']):,})",
            "Query used": "WITH cn AS (SELECT customer_id, COUNT(*) AS n FROM delivered_orders WHERE since_launch=TRUE AND hour_band='Night' GROUP BY customer_id) SELECT ROUND(100.0*SUM(CASE WHEN n>=2 THEN 1 ELSE 0 END)/COUNT(*), 2) FROM cn;",
        },
        {
            "#": 9,
            "Question": "Refund rate (refunded GMV % of GMV) since launch",
            "Answer": f"Day: {q9_df.loc['Day', 'rr']:.2f}% | Night: {q9_df.loc['Night', 'rr']:.2f}%",
            "Query used": "SELECT hour_band, ROUND(100.0 * SUM(refunded_gmv) / SUM(gmv), 2) FROM delivered_orders WHERE since_launch = TRUE GROUP BY hour_band;",
        },
        {
            "#": 10,
            "Question": "Duplicate order rows removed (non-test)",
            "Answer": f"{q10:,}",
            "Query used": "SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM raw_orders WHERE LOWER(is_test) != 'true';",
        },
        {
            "#": 11,
            "Question": "Raw rows with timestamps in UTC",
            "Answer": f"{q11:,}",
            "Query used": "SELECT COUNT(*) FROM raw_orders WHERE source_system = 'legacy_pos';",
        },
        {
            "#": 12,
            "Question": "Experiment: night orders/user & % lift",
            "Answer": f"Free Delivery: {fd_rate:.4f} | Control: {ctrl_rate:.4f} | Lift: +{lift:.2f}%",
            "Query used": "WITH uo AS (SELECT e.customer_id, e.experiment_group, COUNT(d.order_id) AS n FROM experiment_assignment e LEFT JOIN delivered_orders d ON e.customer_id=d.customer_id AND d.since_launch=TRUE AND d.hour_band='Night' GROUP BY 1,2) SELECT experiment_group, ROUND(AVG(n), 4) FROM uo GROUP BY 1;",
        },
    ]


def get_customer_intelligence(con: duckdb.DuckDBPyConnection, where_sql: str = "d.since_launch = TRUE") -> dict:
    """Compute customer segments, frequency distribution, and night-owl vs day-only behavior."""
    seg_df = con.execute(
        f"""
        WITH cust AS (
            SELECT
                d.customer_id,
                COUNT(*) AS total_orders,
                SUM(d.net_gmv) AS total_spend,
                MAX(CASE WHEN d.hour_band = 'Night' THEN 1 ELSE 0 END) AS is_night_user,
                SUM(CASE WHEN d.hour_band = 'Day' THEN 1 ELSE 0 END) AS day_orders,
                SUM(CASE WHEN d.hour_band = 'Night' THEN 1 ELSE 0 END) AS night_orders
            FROM delivered_orders d
            LEFT JOIN experiment_assignment e ON d.customer_id = e.customer_id
            WHERE {where_sql}
            GROUP BY d.customer_id
        )
        SELECT
            CASE WHEN is_night_user = 1 THEN 'Night-Active' ELSE 'Day-Only' END AS segment,
            COUNT(*) AS customers,
            ROUND(AVG(total_orders), 2) AS avg_total_orders,
            ROUND(AVG(day_orders), 2) AS avg_day_orders,
            ROUND(AVG(night_orders), 2) AS avg_night_orders,
            ROUND(AVG(total_spend), 2) AS avg_spend_inr
        FROM cust
        GROUP BY is_night_user;
        """
    ).df()

    freq_df = con.execute(
        f"""
        WITH cust AS (
            SELECT d.customer_id, COUNT(*) AS orders_count
            FROM delivered_orders d
            LEFT JOIN experiment_assignment e ON d.customer_id = e.customer_id
            WHERE {where_sql}
            GROUP BY d.customer_id
        )
        SELECT
            CASE
                WHEN orders_count = 1 THEN '1 Order (One-time)'
                WHEN orders_count BETWEEN 2 AND 3 THEN '2-3 Orders'
                WHEN orders_count BETWEEN 4 AND 7 THEN '4-7 Orders'
                ELSE '8+ Orders (Power)'
            END AS frequency_bucket,
            COUNT(*) AS customers
        FROM cust
        GROUP BY 1
        ORDER BY MIN(orders_count);
        """
    ).df()

    cust_raw = con.execute(
        f"""
        SELECT
            d.customer_id,
            SUM(CASE WHEN d.hour_band = 'Day' THEN 1 ELSE 0 END) AS day_orders,
            MAX(CASE WHEN d.hour_band = 'Night' THEN 1 ELSE 0 END) AS is_night_user
        FROM delivered_orders d
        LEFT JOIN experiment_assignment e ON d.customer_id = e.customer_id
        WHERE {where_sql}
        GROUP BY d.customer_id
        """
    ).df()
    na_vec = cust_raw[cust_raw["is_night_user"] == 1]["day_orders"].values
    do_vec = cust_raw[cust_raw["is_night_user"] == 0]["day_orders"].values
    day_orders_test = _welch_row("Day Orders / User (Night-Active vs Day-Only)", na_vec, do_vec)

    return {"segments": seg_df, "frequency": freq_df, "day_orders_test": day_orders_test}


def get_night_demand_forecast(
    con: duckdb.DuckDBPyConnection,
    city: str | list[str] = "All",
    experiment_group: str = "All",
) -> pd.DataFrame:
    """Linear trend 4-week forecast (Weeks 17-20) with 95% prediction intervals."""
    clauses = ["d.since_launch = TRUE", "d.hour_band = 'Night'"]
    cities = _normalize_cities(city)
    if cities:
        in_list = ", ".join(f"'{c}'" for c in cities)
        clauses.append(f"d.city IN ({in_list})")
    if experiment_group and experiment_group not in ("All", "Both"):
        if experiment_group not in EXPERIMENT_GROUPS:
            raise ValueError(f"Invalid experiment_group '{experiment_group}'.")
        clauses.append(f"e.experiment_group = '{experiment_group}'")
    where_clause = " AND ".join(clauses)

    hist = con.execute(
        f"""
        SELECT d.week_num, COUNT(*) AS orders
        FROM delivered_orders d
        LEFT JOIN experiment_assignment e ON d.customer_id = e.customer_id
        WHERE {where_clause}
        GROUP BY d.week_num
        ORDER BY d.week_num
        """
    ).df()
    if len(hist) < 3:
        hist["type"] = "Actual"
        hist["pi_low"] = hist["orders"]
        hist["pi_high"] = hist["orders"]
        return hist

    x = hist["week_num"].values.astype(float)
    y = hist["orders"].values.astype(float)
    n = len(x)
    slope, intercept = np.polyfit(x, y, 1)
    y_hat = slope * x + intercept
    s_err = float(np.sqrt(np.sum((y - y_hat) ** 2) / (n - 2)))
    x_mean = float(np.mean(x))
    s_xx = float(np.sum((x - x_mean) ** 2))
    t_crit = float(stats.t.ppf(0.975, n - 2))

    fut_weeks = np.array([17, 18, 19, 20], dtype=float)
    fut_rows = []
    for w in fut_weeks:
        pred = slope * w + intercept
        se_pred = s_err * np.sqrt(1.0 + 1.0 / n + ((w - x_mean) ** 2) / s_xx)
        margin = t_crit * se_pred
        fut_rows.append({
            "week_num": int(w),
            "orders": max(0, int(round(pred))),
            "type": "Forecast",
            "pi_low": max(0, int(round(pred - margin))),
            "pi_high": max(0, int(round(pred + margin))),
        })

    hist["type"] = "Actual"
    hist["pi_low"] = hist["orders"]
    hist["pi_high"] = hist["orders"]
    return pd.concat([hist, pd.DataFrame(fut_rows)], ignore_index=True)
