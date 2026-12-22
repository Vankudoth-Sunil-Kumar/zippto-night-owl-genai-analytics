"""A/B Experiment analysis for Zippto Night Owl free-delivery test (strictly customer-level inference)."""

import duckdb
import numpy as np
import pandas as pd
from scipy import stats

from src.metrics import get_night_window_metadata


def _welch_df(var_a: float, n_a: int, var_b: float, n_b: int) -> float:
    """Compute Welch-Satterthwaite degrees of freedom safely."""
    if n_a < 2 or n_b < 2:
        return 1.0
    num = (var_a / n_a + var_b / n_b) ** 2
    den = ((var_a / n_a) ** 2) / (n_a - 1) + ((var_b / n_b) ** 2) / (n_b - 1)
    return float(num / den) if den > 0 else float(n_a + n_b - 2)


def _welch_row(metric: str, a: np.ndarray, b: np.ndarray) -> dict:
    """Compute Welch's t-test and 95% CI with edge-case handling for empty, small, or zero-variance arrays."""
    n_a, n_b = len(a), len(b)
    mean_a = float(np.mean(a)) if n_a > 0 else 0.0
    mean_b = float(np.mean(b)) if n_b > 0 else 0.0
    diff = mean_a - mean_b
    rel_lift = (100.0 * diff / mean_b) if mean_b != 0 else 0.0

    if n_a < 2 or n_b < 2:
        return {
            "Metric": metric,
            "Free Delivery": round(mean_a, 4),
            "Control": round(mean_b, 4),
            "Abs Lift": round(diff, 4),
            "Rel Lift (%)": round(rel_lift, 2),
            "Welch df": 0.0,
            "95% CI Low": round(diff, 4),
            "95% CI High": round(diff, 4),
            "p-value": 1.0,
            "Significant (p<0.05)": False,
        }

    var_a, var_b = float(np.var(a, ddof=1)), float(np.var(b, ddof=1))
    se = float(np.sqrt(var_a / n_a + var_b / n_b))
    df_w = _welch_df(var_a, n_a, var_b, n_b)

    if se == 0.0:
        ci_low, ci_high, p_val = diff, diff, 1.0
    else:
        t_crit = float(stats.t.ppf(0.975, df_w))
        ci_low, ci_high = diff - t_crit * se, diff + t_crit * se
        _, raw_p = stats.ttest_ind(a, b, equal_var=False)
        p_val = 1.0 if np.isnan(raw_p) else float(raw_p)

    return {
        "Metric": metric,
        "Free Delivery": round(mean_a, 4),
        "Control": round(mean_b, 4),
        "Abs Lift": round(diff, 4),
        "Rel Lift (%)": round(rel_lift, 2),
        "Welch df": round(df_w, 1),
        "95% CI Low": round(ci_low, 4),
        "95% CI High": round(ci_high, 4),
        "p-value": p_val,
        "Significant (p<0.05)": bool(p_val < 0.05),
    }


def _build_order_where(
    city: str = "All",
    start_date: str | None = None,
    end_date: str | None = None,
    week_range: tuple[int, int] = (9, 16),
    since_launch_only: bool = True,
    hour_band: str = "All",
) -> str:
    """Build a clean WHERE clause scoped strictly to delivered_orders alias `d`."""
    clauses = [f"d.week_num BETWEEN {int(week_range[0])} AND {int(week_range[1])}"]
    if start_date and end_date:
        clauses.append(f"d.order_date BETWEEN DATE '{start_date}' AND DATE '{end_date}'")
    if city and city != "All":
        clauses.append(f"d.city = '{city}'")
    if since_launch_only:
        clauses.append("d.since_launch = TRUE")
    if hour_band == "Day":
        clauses.append("1 = 0")  # Experiment only evaluates Night orders
    else:
        clauses.append("d.hour_band = 'Night'")
    return " AND ".join(clauses)


def run_experiment_analysis(
    con: duckdb.DuckDBPyConnection,
    city: str = "All",
    start_date: str | None = None,
    end_date: str | None = None,
    week_range: tuple[int, int] = (9, 16),
    since_launch_only: bool = True,
    experiment_group: str = "All",
    hour_band: str = "All",
) -> dict:
    """Run customer-level inferential tests (including zero-order users and CM/user), SRM, city breakdown, and weekly novelty."""
    order_where = _build_order_where(
        city=city,
        start_date=start_date,
        end_date=end_date,
        week_range=week_range,
        since_launch_only=since_launch_only,
        hour_band=hour_band,
    )

    outer_clauses = []
    if city and city != "All":
        outer_clauses.append(f"c.city = '{city}'")
    if experiment_group and experiment_group != "All":
        outer_clauses.append(f"e.experiment_group = '{experiment_group}'")
    outer_where = f"WHERE {' AND '.join(outer_clauses)}" if outer_clauses else ""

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
            COALESCE(SUM(d.net_revenue - d.rider_cost - d.packaging_cost), 0.0) AS var_margin,
            AVG(d.gmv) AS customer_avg_basket
        FROM experiment_assignment e
        JOIN customers c ON e.customer_id = c.customer_id
        LEFT JOIN (
            SELECT d.*
            FROM delivered_orders d
            WHERE {order_where}
        ) d ON e.customer_id = d.customer_id
        {outer_where}
        GROUP BY e.customer_id, e.experiment_group, c.city
        """
    ).df()

    # Allocate fixed night-store cost equally across assigned users in scope for Contribution Margin / Assigned User
    meta = get_night_window_metadata(
        con,
        city=city,
        start_date=start_date,
        end_date=end_date,
        week_range=week_range,
        since_launch_only=since_launch_only,
        hour_band=hour_band,
    )
    n_total_users = len(df_users)
    fixed_per_user = (meta["total_night_store_cost"] / n_total_users) if n_total_users > 0 else 0.0
    df_users["contribution_margin"] = df_users["var_margin"] - fixed_per_user

    fd = df_users[df_users["experiment_group"] == "free_delivery"]
    ctrl = df_users[df_users["experiment_group"] == "control"]

    if len(fd) > 0 and len(ctrl) > 0:
        chi2_srm, p_srm = stats.chisquare([len(fd), len(ctrl)], f_exp=[len(df_users) / 2, len(df_users) / 2])
    else:
        chi2_srm, p_srm = 0.0, 1.0

    # Customer-level AOV among converting buyers (1 independent observation per buyer)
    fd_buyers = fd["customer_avg_basket"].dropna().values
    ctrl_buyers = ctrl["customer_avg_basket"].dropna().values

    summary_rows = [
        _welch_row("Night Conversion Rate", fd["converted"].values, ctrl["converted"].values),
        _welch_row("Night Orders / Assigned User", fd["night_orders"].values, ctrl["night_orders"].values),
        _welch_row("Night GMV / Assigned User (₹)", fd["total_gmv"].values, ctrl["total_gmv"].values),
        _welch_row("Night Net Revenue / Assigned User (₹)", fd["total_net_rev"].values, ctrl["total_net_rev"].values),
        _welch_row("Night Var. Margin / Assigned User (₹)", fd["var_margin"].values, ctrl["var_margin"].values),
        _welch_row("Night Contribution Margin / Assigned User (₹)", fd["contribution_margin"].values, ctrl["contribution_margin"].values),
        _welch_row("Customer Avg Basket (Buyers, ₹)", fd_buyers, ctrl_buyers),
    ]

    # Descriptive order-level averages (not used for independent-sample p-values due to within-user clustering)
    exp_filter = f"AND e.experiment_group = '{experiment_group}'" if experiment_group and experiment_group != "All" else ""
    desc_orders = con.execute(
        f"""
        SELECT
            e.experiment_group,
            COUNT(*) AS orders,
            ROUND(AVG(d.gmv), 2) AS avg_order_gmv,
            ROUND(AVG(d.net_revenue - d.rider_cost - d.packaging_cost), 2) AS avg_var_margin_per_order
        FROM delivered_orders d
        JOIN experiment_assignment e ON d.customer_id = e.customer_id
        WHERE {order_where} {exp_filter}
        GROUP BY e.experiment_group
        ORDER BY e.experiment_group;
        """
    ).df()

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
        WHERE {order_where} {exp_filter}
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
        "descriptive_orders": desc_orders,
        "city_breakdown": pd.DataFrame(city_rows),
        "weekly_novelty": piv,
    }


def get_dynamic_experiment_recommendation(exp: dict) -> dict:
    """Compute a dynamic rollout recommendation from customer-level contribution margin, CIs, and p-values."""
    summary_df = exp.get("summary")
    if summary_df is None or summary_df.empty:
        return {"decision": "INSUFFICIENT DATA", "rationale": "No experiment records match the selected filters."}

    s = summary_df.set_index("Metric")
    cm_row = s.loc["Night Contribution Margin / Assigned User (₹)"]
    ord_row = s.loc["Night Orders / Assigned User"]
    nov = exp.get("weekly_novelty")

    cm_diff = float(cm_row["Abs Lift"])
    cm_ci_low = float(cm_row["95% CI Low"])
    cm_ci_high = float(cm_row["95% CI High"])
    cm_p = float(cm_row["p-value"])
    cm_sig = bool(cm_row["Significant (p<0.05)"])

    ord_lift = float(ord_row["Rel Lift (%)"])
    ord_p = float(ord_row["p-value"])

    nov_text = ""
    if nov is not None and len(nov) >= 2 and "lift_pct" in nov.columns:
        w1, w_last = int(nov["week_num"].iloc[0]), int(nov["week_num"].iloc[-1])
        l1, l_last = float(nov["lift_pct"].iloc[0]), float(nov["lift_pct"].iloc[-1])
        nov_text = f" Weekly order lift moved from {l1:+.2f}% (Week {w1}) to {l_last:+.2f}% (Week {w_last})."

    if cm_sig and cm_diff < 0:
        decision = "REJECT Rollout"
        rationale = (
            f"Customer-level Night Contribution Margin / Assigned User changed by ₹{cm_diff:+.2f}/user "
            f"(95% CI [₹{cm_ci_low:+.2f}, ₹{cm_ci_high:+.2f}], p = {cm_p:.2e}). "
            f"Although Night Orders / Assigned User lifted {ord_lift:+.2f}% (p = {ord_p:.2e}), "
            f"free delivery significantly destroys customer-level contribution margin.{nov_text}"
        )
    elif cm_sig and cm_diff > 0:
        decision = "APPROVE Rollout"
        rationale = (
            f"Customer-level Night Contribution Margin / Assigned User improved by ₹{cm_diff:+.2f}/user "
            f"(95% CI [₹{cm_ci_low:+.2f}, ₹{cm_ci_high:+.2f}], p = {cm_p:.2e}) with {ord_lift:+.2f}% order lift.{nov_text}"
        )
    else:
        decision = "INCONCLUSIVE — Extend Test"
        rationale = (
            f"Customer-level Night Contribution Margin / Assigned User change (₹{cm_diff:+.2f}/user, "
            f"95% CI [₹{cm_ci_low:+.2f}, ₹{cm_ci_high:+.2f}], p = {cm_p:.3f}) is not statistically significant.{nov_text}"
        )

    return {"decision": decision, "rationale": rationale}
