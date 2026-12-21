"""A/B Experiment analysis for Zippto Night Owl free-delivery test."""

import duckdb
import numpy as np
import pandas as pd
from scipy import stats


def _welch_df(var_a: float, n_a: int, var_b: float, n_b: int) -> float:
    """Compute Welch-Satterthwaite degrees of freedom."""
    num = (var_a / n_a + var_b / n_b) ** 2
    den = ((var_a / n_a) ** 2) / (n_a - 1) + ((var_b / n_b) ** 2) / (n_b - 1)
    return float(num / den) if den > 0 else float(n_a + n_b - 2)


def _welch_row(metric: str, a: np.ndarray, b: np.ndarray) -> dict:
    n_a, n_b = len(a), len(b)
    mean_a, mean_b = float(np.mean(a)), float(np.mean(b))
    var_a, var_b = float(np.var(a, ddof=1)), float(np.var(b, ddof=1))
    diff = mean_a - mean_b
    rel_lift = (100.0 * diff / mean_b) if mean_b != 0 else 0.0
    se = float(np.sqrt(var_a / n_a + var_b / n_b))
    df_w = _welch_df(var_a, n_a, var_b, n_b)
    t_crit = float(stats.t.ppf(0.975, df_w)) if se > 0 else 0.0
    ci_low, ci_high = diff - t_crit * se, diff + t_crit * se
    _, p_val = stats.ttest_ind(a, b, equal_var=False)
    return {
        "Metric": metric,
        "Free Delivery": round(mean_a, 4),
        "Control": round(mean_b, 4),
        "Abs Lift": round(diff, 4),
        "Rel Lift (%)": round(rel_lift, 2),
        "Welch df": round(df_w, 1),
        "95% CI Low": round(ci_low, 4),
        "95% CI High": round(ci_high, 4),
        "p-value": float(p_val),
        "Significant (p<0.05)": bool(p_val < 0.05),
    }


def run_experiment_analysis(
    con: duckdb.DuckDBPyConnection,
    city: str = "All",
    where_sql: str = "d.since_launch = TRUE",
) -> dict:
    """Run user-level, order-level, city-level, SRM, and weekly novelty experiment analysis."""
    city_clause = f"WHERE c.city = '{city}'" if city and city != "All" else ""

    df_users = con.execute(
        f"""
        SELECT
            e.customer_id,
            e.experiment_group,
            c.city,
            COUNT(d.order_id) AS night_orders,
            CASE WHEN COUNT(d.order_id) > 0 THEN 1 ELSE 0 END AS converted,
            COALESCE(SUM(d.gmv), 0.0) AS total_gmv,
            COALESCE(SUM(d.net_revenue), 0.0) AS total_net_rev,
            COALESCE(SUM(d.net_revenue - d.rider_cost - d.packaging_cost), 0.0) AS var_margin
        FROM experiment_assignment e
        JOIN customers c ON e.customer_id = c.customer_id
        LEFT JOIN (
            SELECT d.*
            FROM delivered_orders d
            LEFT JOIN experiment_assignment e2 ON d.customer_id = e2.customer_id
            WHERE {where_sql} AND d.hour_band = 'Night'
        ) d ON e.customer_id = d.customer_id
        {city_clause}
        GROUP BY e.customer_id, e.experiment_group, c.city
        """
    ).df()

    fd = df_users[df_users["experiment_group"] == "free_delivery"]
    ctrl = df_users[df_users["experiment_group"] == "control"]

    chi2_srm, p_srm = stats.chisquare([len(fd), len(ctrl)], f_exp=[len(df_users) / 2, len(df_users) / 2])

    df_orders = con.execute(
        f"""
        SELECT
            e.experiment_group,
            d.city,
            d.gmv,
            (d.net_revenue - d.rider_cost - d.packaging_cost) AS var_margin
        FROM delivered_orders d
        JOIN experiment_assignment e ON d.customer_id = e.customer_id
        WHERE {where_sql} AND d.hour_band = 'Night'
        """
    ).df()
    fd_o = df_orders[df_orders["experiment_group"] == "free_delivery"]
    ctrl_o = df_orders[df_orders["experiment_group"] == "control"]

    summary_rows = [
        _welch_row("Night Conversion Rate", fd["converted"].values, ctrl["converted"].values),
        _welch_row("Night Orders / User", fd["night_orders"].values, ctrl["night_orders"].values),
        _welch_row("Night GMV / User (₹)", fd["total_gmv"].values, ctrl["total_gmv"].values),
        _welch_row("Night Net Revenue / User (₹)", fd["total_net_rev"].values, ctrl["total_net_rev"].values),
        _welch_row("Night Var. Margin / User (₹)", fd["var_margin"].values, ctrl["var_margin"].values),
    ]
    if len(fd_o) > 1 and len(ctrl_o) > 1:
        summary_rows.extend([
            _welch_row("Night AOV / Order (₹)", fd_o["gmv"].values, ctrl_o["gmv"].values),
            _welch_row("Night Var. Margin / Order (₹)", fd_o["var_margin"].values, ctrl_o["var_margin"].values),
        ])

    city_rows = []
    for c_name in sorted(df_users["city"].unique()):
        c_fd = fd[fd["city"] == c_name]
        c_ctrl = ctrl[ctrl["city"] == c_name]
        r_ord = _welch_row(f"{c_name}: Orders/User", c_fd["night_orders"].values, c_ctrl["night_orders"].values)
        r_vm = _welch_row(f"{c_name}: Var Margin/User", c_fd["var_margin"].values, c_ctrl["var_margin"].values)
        city_rows.append({
            "City": c_name,
            "FD Users": len(c_fd),
            "Ctrl Users": len(c_ctrl),
            "Orders Lift (%)": r_ord["Rel Lift (%)"],
            "Orders p-val": r_ord["p-value"],
            "Var Margin/User Lift (%)": r_vm["Rel Lift (%)"],
            "Var Margin p-val": r_vm["p-value"],
        })

    wk_df = con.execute(
        f"""
        SELECT d.week_num, e.experiment_group, COUNT(d.order_id) AS orders
        FROM delivered_orders d
        JOIN experiment_assignment e ON d.customer_id = e.customer_id
        WHERE {where_sql} AND d.hour_band = 'Night'
        GROUP BY d.week_num, e.experiment_group
        ORDER BY d.week_num
        """
    ).df()
    if not wk_df.empty:
        piv = wk_df.pivot(index="week_num", columns="experiment_group", values="orders").fillna(0).reset_index()
        if "free_delivery" in piv.columns and "control" in piv.columns and len(fd) > 0 and len(ctrl) > 0:
            piv["fd_per_user"] = piv["free_delivery"] / len(fd)
            piv["ctrl_per_user"] = piv["control"] / len(ctrl)
            piv["lift_pct"] = 100.0 * (piv["fd_per_user"] - piv["ctrl_per_user"]) / piv["ctrl_per_user"].replace(0, np.nan)
        else:
            piv["lift_pct"] = 0.0
    else:
        piv = pd.DataFrame(columns=["week_num", "lift_pct"])

    return {
        "srm": {"fd_n": len(fd), "ctrl_n": len(ctrl), "chi2": float(chi2_srm), "p_value": float(p_srm)},
        "summary": pd.DataFrame(summary_rows),
        "city_breakdown": pd.DataFrame(city_rows),
        "weekly_novelty": piv,
    }
