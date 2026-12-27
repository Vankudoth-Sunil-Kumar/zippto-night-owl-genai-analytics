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
            ROUND(100.0 * SUM(CASE WHEN day_orders >= 2 THEN 1 ELSE 0 END) / NULLIF(COUNT(*), 0), 2) AS day_repeat_rate_pct,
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

    cohort_df = con.execute(
        f"""
        WITH cust_first AS (
            SELECT d.customer_id, MIN(d.week_num) AS cohort_week
            FROM delivered_orders d
            LEFT JOIN experiment_assignment e ON d.customer_id = e.customer_id
            WHERE {where_sql}
            GROUP BY d.customer_id
        ),
        activity AS (
            SELECT cf.cohort_week, (d.week_num - cf.cohort_week) AS week_offset, COUNT(DISTINCT d.customer_id) AS active_users
            FROM delivered_orders d
            JOIN cust_first cf ON d.customer_id = cf.customer_id
            LEFT JOIN experiment_assignment e ON d.customer_id = e.customer_id
            WHERE {where_sql} AND (d.week_num - cf.cohort_week) BETWEEN 0 AND 4
            GROUP BY 1, 2
        ),
        sizes AS (
            SELECT cohort_week, active_users AS cohort_size FROM activity WHERE week_offset = 0
        )
        SELECT a.cohort_week, a.week_offset, a.active_users,
               ROUND(100.0 * a.active_users / NULLIF(s.cohort_size, 0), 1) AS retention_pct
        FROM activity a
        JOIN sizes s ON a.cohort_week = s.cohort_week
        ORDER BY a.cohort_week, a.week_offset;
        """
    ).df()

    return {"segments": seg_df, "frequency": freq_df, "day_orders_test": day_orders_test, "cohorts": cohort_df}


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
    z80 = float(stats.t.ppf(0.90, n - 2))
    fut_rows = []
    for w in fut_weeks:
        pred = slope * w + intercept
        se_pred = s_err * np.sqrt(1.0 + 1.0 / n + ((w - x_mean) ** 2) / s_xx)
        m95 = t_crit * se_pred
        m80 = z80 * se_pred
        fut_rows.append({
            "week_num": int(w),
            "orders": max(0, int(round(pred))),
            "type": "Forecast",
            "pi_80_low": max(0, int(round(pred - m80))),
            "pi_80_high": max(0, int(round(pred + m80))),
            "pi_low": max(0, int(round(pred - m95))),
            "pi_high": max(0, int(round(pred + m95))),
        })

    hist["type"] = "Actual"
    hist["pi_80_low"] = hist["orders"]
    hist["pi_80_high"] = hist["orders"]
    hist["pi_low"] = hist["orders"]
    hist["pi_high"] = hist["orders"]
    return pd.concat([hist, pd.DataFrame(fut_rows)], ignore_index=True)


def get_forecast_evaluation(
    con: duckdb.DuckDBPyConnection,
    city: str | list[str] = "All",
    experiment_group: str = "All",
) -> pd.DataFrame:
    """Chronological holdout validation (Train: Days 1-42, Test: Days 43-56) across 5 forecasting models."""
    daily = get_daily_night_forecast(con, city=city, experiment_group=experiment_group)
    if daily.empty:
        return pd.DataFrame(columns=["Model", "Train Window", "Val Window", "MAE", "RMSE", "WAPE (%)", "sMAPE (%)"])

    act = daily[daily["type"] == "Actual"].copy().reset_index(drop=True)
    if len(act) < 28:
        return pd.DataFrame(columns=["Model", "Train Window", "Val Window", "MAE", "RMSE", "WAPE (%)", "sMAPE (%)"])

    split_idx = max(14, len(act) - 14)
    train = act["orders"].values[:split_idx].astype(float)
    test = act["orders"].values[split_idx:].astype(float)
    h = len(test)

    # 1. Naive (Last Day)
    p_naive = np.full(h, train[-1])

    # 2. Seasonal Naive (7-day weekly seasonality)
    p_snaive = np.array([train[-(7 - (i % 7))] for i in range(h)], dtype=float)

    # 3. 7-Day Rolling Average
    p_roll7 = np.full(h, float(np.mean(train[-7:])))

    # 4. OLS Linear Trend
    x_tr = np.arange(len(train), dtype=float)
    slope, intercept = np.polyfit(x_tr, train, 1)
    p_ols = np.maximum(0.0, slope * np.arange(len(train), len(train) + h, dtype=float) + intercept)

    # 5. Simple Exponential Smoothing (alpha=0.3)
    level = train[0]
    for v in train[1:]:
        level = 0.3 * v + 0.7 * level
    p_ses = np.full(h, level)

    def _score(name: str, pred: np.ndarray) -> dict:
        mae = float(np.mean(np.abs(test - pred)))
        rmse = float(np.sqrt(np.mean((test - pred) ** 2)))
        denom_sum = float(np.sum(np.abs(test)))
        wape = float(np.sum(np.abs(test - pred)) / denom_sum * 100.0) if denom_sum > 0 else 0.0
        smape_denom = np.abs(test) + np.abs(pred)
        valid = smape_denom > 0
        smape = float(np.mean(2.0 * np.abs(test[valid] - pred[valid]) / smape_denom[valid]) * 100.0) if np.any(valid) else 0.0
        return {
            "Model": name,
            "Train Window": f"Days 1–{split_idx}",
            "Val Window": f"Days {split_idx + 1}–{len(act)}",
            "MAE": round(mae, 2),
            "RMSE": round(rmse, 2),
            "WAPE (%)": round(wape, 2),
            "sMAPE (%)": round(smape, 2),
        }

    df_eval = pd.DataFrame([
        _score("Seasonal Naive (7-Day)", p_snaive),
        _score("7-Day Rolling Average", p_roll7),
        _score("Exponential Smoothing (SES)", p_ses),
        _score("Naive (Last-Day)", p_naive),
        _score("OLS Linear Trend", p_ols),
    ]).sort_values("MAE").reset_index(drop=True)
    return df_eval


def get_daily_night_forecast(
    con: duckdb.DuckDBPyConnection,
    city: str | list[str] = "All",
    experiment_group: str = "All",
) -> pd.DataFrame:
    """28-day daily night order forecast preserving zero-order dates, with 80% and 95% prediction intervals."""
    clauses = ["d.since_launch = TRUE", "d.hour_band = 'Night'"]
    cities = _normalize_cities(city)
    if cities:
        clauses.append(f"d.city IN ({', '.join(repr(c) for c in cities)})")
    if experiment_group and experiment_group not in ("All", "Both"):
        clauses.append(f"e.experiment_group = '{experiment_group}'")

    raw_hist = con.execute(
        f"""
        WITH cal AS (
            SELECT CAST(range AS DATE) AS order_date
            FROM range(DATE '2026-09-28', DATE '2026-11-23', INTERVAL '1 day')
        ),
        obs AS (
            SELECT d.order_date, COUNT(*) AS orders
            FROM delivered_orders d
            LEFT JOIN experiment_assignment e ON d.customer_id = e.customer_id
            WHERE {' AND '.join(clauses)}
            GROUP BY d.order_date
        )
        SELECT c.order_date, COALESCE(o.orders, 0) AS orders
        FROM cal c
        LEFT JOIN obs o ON c.order_date = o.order_date
        ORDER BY c.order_date
        """
    ).df()
    if len(raw_hist) < 14:
        return pd.DataFrame()

    hist = raw_hist.copy()
    hist["day_idx"] = np.arange(len(hist), dtype=float)
    x = hist["day_idx"].values
    y = hist["orders"].values.astype(float)
    n = len(x)
    slope, intercept = np.polyfit(x, y, 1)
    s_err = float(np.sqrt(np.sum((y - (slope * x + intercept)) ** 2) / (n - 2)))
    t95 = float(stats.t.ppf(0.975, n - 2))
    t80 = float(stats.t.ppf(0.90, n - 2))
    x_mean, s_xx = float(np.mean(x)), float(np.sum((x - np.mean(x)) ** 2))
    last_date = pd.to_datetime(hist["order_date"].iloc[-1])

    # Weekday seasonal adjustment from last 4 weeks
    hist["dow"] = pd.to_datetime(hist["order_date"]).dt.dayofweek
    dow_mean = hist.groupby("dow")["orders"].mean()
    overall_mean = float(hist["orders"].mean()) if hist["orders"].mean() > 0 else 1.0
    dow_factor = (dow_mean / overall_mean).to_dict()

    fut = []
    for i in range(1, 29):
        xi = float(n - 1 + i)
        f_date = (last_date + pd.Timedelta(days=i)).date()
        base_pred = slope * xi + intercept
        seas_pred = base_pred * dow_factor.get(pd.to_datetime(f_date).dayofweek, 1.0)
        se = s_err * np.sqrt(1.0 + 1.0 / n + ((xi - x_mean) ** 2) / s_xx)
        fut.append({
            "order_date": f_date,
            "orders": max(0, int(round(seas_pred))),
            "type": "Forecast",
            "pi_80_low": max(0, int(round(seas_pred - t80 * se))),
            "pi_80_high": max(0, int(round(seas_pred + t80 * se))),
            "pi_low": max(0, int(round(seas_pred - t95 * se))),
            "pi_high": max(0, int(round(seas_pred + t95 * se))),
        })
    hist_out = hist[["order_date", "orders"]].copy()
    hist_out["type"] = "Actual"
    hist_out["pi_80_low"] = hist_out["orders"]
    hist_out["pi_80_high"] = hist_out["orders"]
    hist_out["pi_low"] = hist_out["orders"]
    hist_out["pi_high"] = hist_out["orders"]
    return pd.concat([hist_out, pd.DataFrame(fut)], ignore_index=True)


def get_forecast_operational_impact(
    con: duckdb.DuckDBPyConnection,
    city: str | list[str] = "All",
    experiment_group: str = "All",
) -> dict:
    """Translate 28-day forecast into expected rider cost, fixed night-store cost, and CM scenarios."""
    daily = get_daily_night_forecast(con, city=city, experiment_group=experiment_group)
    if daily.empty:
        return {}
    fut = daily[daily["type"] == "Forecast"]
    act = daily[daily["type"] == "Actual"]

    pred_total = int(fut["orders"].sum())
    pred_low = int(fut["pi_low"].sum())
    pred_high = int(fut["pi_high"].sum())
    pred_avg_daily = round(float(fut["orders"].mean()), 1)
    hist_avg_daily = round(float(act["orders"].tail(14).mean()), 1)
    pct_vs_recent = round(100.0 * (pred_avg_daily - hist_avg_daily) / hist_avg_daily, 2) if hist_avg_daily > 0 else 0.0

    # Pull actual unit economics from DuckDB (no invented wages/costs)
    cities = _normalize_cities(city)
    city_clause = f"AND d.city IN ({', '.join(repr(c) for c in cities)})" if cities else ""
    unit = con.execute(
        f"""
        SELECT
            COALESCE(AVG(d.net_revenue), 0.0) AS avg_net_rev,
            COALESCE(AVG(d.rider_cost), 58.0) AS avg_rider_cost,
            COALESCE(AVG(d.packaging_cost), 7.0) AS avg_pkg_cost
        FROM delivered_orders d
        WHERE d.since_launch = TRUE AND d.hour_band = 'Night' {city_clause}
        """
    ).fetchone()
    avg_net_rev, avg_rider, avg_pkg = float(unit[0]), float(unit[1]), float(unit[2])
    var_cm_unit = avg_net_rev - avg_rider - avg_pkg

    store_clause = f"AND city IN ({', '.join(repr(c) for c in cities)})" if cities else ""
    n_stores = con.execute(f"SELECT COUNT(*) FROM stores WHERE night_enabled = TRUE {store_clause}").fetchone()[0]
    fixed_28d = 28 * n_stores * 2300.0

    return {
        "pred_total_28d": pred_total,
        "pred_low_28d": pred_low,
        "pred_high_28d": pred_high,
        "pred_avg_daily": pred_avg_daily,
        "hist_avg_daily_14d": hist_avg_daily,
        "pct_vs_recent": pct_vs_recent,
        "expected_rider_cost": round(pred_total * avg_rider, 2),
        "expected_fixed_store_cost": round(fixed_28d, 2),
        "expected_cm_base": round(pred_total * var_cm_unit - fixed_28d, 2),
        "expected_cm_low": round(pred_low * var_cm_unit - fixed_28d, 2),
        "expected_cm_high": round(pred_high * var_cm_unit - fixed_28d, 2),
    }


def get_city_night_forecasts(con: duckdb.DuckDBPyConnection, experiment_group: str = "All") -> pd.DataFrame:
    """4-week forecast (Weeks 17-20) per canonical city."""
    frames = []
    for c in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]:
        df_c = get_night_demand_forecast(con, city=[c], experiment_group=experiment_group)
        if not df_c.empty:
            df_c["city"] = c
            frames.append(df_c)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
