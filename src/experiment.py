"""A/B Experiment analysis for Zippto Night Owl free-delivery test (strictly customer-level inference)."""

import duckdb
import numpy as np
import pandas as pd
from scipy import stats

from src.metrics import CANONICAL_CITIES, get_night_window_metadata

EXPERIMENT_GROUPS = {"free_delivery", "control"}


def _normalize_city_list(city: str | list[str] | None) -> list[str]:
    if not city or city == "All":
        return []
    items = [city] if isinstance(city, str) else list(city)
    cleaned = [c for c in items if c and c != "All"]
    for c in cleaned:
        if c not in CANONICAL_CITIES:
            raise ValueError(f"Invalid city '{c}'. Must be one of {sorted(CANONICAL_CITIES)}.")
    return cleaned


def _validate_exp_group(experiment_group: str | None) -> str | None:
    if not experiment_group or experiment_group == "All":
        return None
    if experiment_group not in EXPERIMENT_GROUPS:
        raise ValueError(f"Invalid experiment_group '{experiment_group}'.")
    return experiment_group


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
    city: str | list[str] = "All",
    start_date: str | None = None,
    end_date: str | None = None,
    week_range: tuple[int, int] = (9, 16),
    since_launch_only: bool = True,
    hour_band: str = "All",
) -> str:
    """Build a clean WHERE clause scoped strictly to delivered_orders alias `d` using whitelisted values."""
    clauses = [f"d.week_num BETWEEN {int(week_range[0])} AND {int(week_range[1])}"]
    if start_date and end_date:
        clauses.append(f"d.order_date BETWEEN DATE '{start_date}' AND DATE '{end_date}'")
    cities = _normalize_city_list(city)
    if cities:
        in_list = ", ".join(f"'{c}'" for c in cities)
        clauses.append(f"d.city IN ({in_list})")
    if since_launch_only:
        clauses.append("d.since_launch = TRUE")
    if hour_band == "Day":
        clauses.append("1 = 0")  # Experiment only evaluates Night orders
    else:
        clauses.append("d.hour_band = 'Night'")
    return " AND ".join(clauses)


def run_experiment_analysis(
    con: duckdb.DuckDBPyConnection,
    city: str | list[str] = "All",
    start_date: str | None = None,
    end_date: str | None = None,
    week_range: tuple[int, int] = (9, 16),
    since_launch_only: bool = True,
    experiment_group: str = "All",
    hour_band: str = "All",
) -> dict:
    """Run customer-level inferential tests, pre-period placebo, SRM, city breakdown, and weekly novelty decay."""
    order_where = _build_order_where(
        city=city,
        start_date=start_date,
        end_date=end_date,
        week_range=week_range,
        since_launch_only=since_launch_only,
        hour_band=hour_band,
    )

    cities = _normalize_city_list(city)
    valid_exp = _validate_exp_group(experiment_group)

    outer_clauses = []
    if cities:
        in_list = ", ".join(f"'{c}'" for c in cities)
        outer_clauses.append(f"c.city IN ({in_list})")
    if valid_exp:
        outer_clauses.append(f"e.experiment_group = '{valid_exp}'")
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

    meta = get_night_window_metadata(
        con,
        city=cities[0] if len(cities) == 1 else "All",
        start_date=start_date,
        end_date=end_date,
        week_range=week_range,
        since_launch_only=since_launch_only,
        hour_band=hour_band,
    )
    if len(cities) > 1:
        num_stores = con.execute(
            f"SELECT COUNT(*) FROM stores WHERE night_enabled = TRUE AND city IN ({', '.join(repr(c) for c in cities)})"
        ).fetchone()[0]
        total_fixed = meta["num_nights"] * num_stores * meta["night_store_cost_per_night"]
    else:
        total_fixed = meta["total_night_store_cost"]

    # Allocate fixed night-store cost across the FULL eligible randomized population (not narrowed by experiment_group filter)
    if cities:
        in_list = ", ".join(f"'{c}'" for c in cities)
        n_eligible_users = con.execute(
            f"SELECT COUNT(*) FROM experiment_assignment e JOIN customers c ON e.customer_id = c.customer_id WHERE c.city IN ({in_list})"
        ).fetchone()[0]
    else:
        n_eligible_users = con.execute("SELECT COUNT(*) FROM experiment_assignment").fetchone()[0]
    fixed_per_user = (total_fixed / n_eligible_users) if n_eligible_users > 0 else 0.0
    df_users["contribution_margin"] = df_users["var_margin"] - fixed_per_user

    fd = df_users[df_users["experiment_group"] == "free_delivery"]
    ctrl = df_users[df_users["experiment_group"] == "control"]

    if len(fd) > 0 and len(ctrl) > 0:
        chi2_srm, p_srm = stats.chisquare([len(fd), len(ctrl)], f_exp=[len(df_users) / 2, len(df_users) / 2])
    else:
        chi2_srm, p_srm = 0.0, 1.0

    # Pre-period placebo check (Weeks 1-8 before launch)
    pre_df = con.execute(
        f"""
        SELECT
            e.customer_id,
            e.experiment_group,
            COUNT(d.order_id) AS pre_orders
        FROM experiment_assignment e
        JOIN customers c ON e.customer_id = c.customer_id
        LEFT JOIN delivered_orders d
            ON e.customer_id = d.customer_id AND d.since_launch = FALSE
        {outer_where}
        GROUP BY e.customer_id, e.experiment_group
        """
    ).df()
    pre_fd = pre_df[pre_df["experiment_group"] == "free_delivery"]["pre_orders"].values
    pre_ctrl = pre_df[pre_df["experiment_group"] == "control"]["pre_orders"].values
    placebo_row = _welch_row("Pre-Period Orders / User (W1–W8 Placebo)", pre_fd, pre_ctrl)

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

    exp_filter = f"AND e.experiment_group = '{valid_exp}'" if valid_exp else ""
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

    # Weekly novelty with per-week 95% CI & regression decay test
    wk_user_df = con.execute(
        f"""
        SELECT
            d.week_num,
            e.customer_id,
            e.experiment_group,
            COUNT(d.order_id) AS orders
        FROM delivered_orders d
        JOIN experiment_assignment e ON d.customer_id = e.customer_id
        WHERE {order_where} {exp_filter}
        GROUP BY d.week_num, e.customer_id, e.experiment_group
        """
    ).df()

    wk_rows = []
    if not wk_user_df.empty and len(fd) > 0 and len(ctrl) > 0:
        fd_ids = set(fd["customer_id"])
        ctrl_ids = set(ctrl["customer_id"])
        for wk in sorted(wk_user_df["week_num"].unique()):
            sub = wk_user_df[wk_user_df["week_num"] == wk]
            counts = dict(zip(sub["customer_id"], sub["orders"]))
            a_vec = np.array([counts.get(cid, 0) for cid in fd_ids], dtype=float)
            b_vec = np.array([counts.get(cid, 0) for cid in ctrl_ids], dtype=float)
            w_res = _welch_row(f"Week {wk}", a_vec, b_vec)
            ctrl_mean = w_res["Control"]
            ci_low_pct = (100.0 * w_res["95% CI Low"] / ctrl_mean) if ctrl_mean > 0 else 0.0
            ci_high_pct = (100.0 * w_res["95% CI High"] / ctrl_mean) if ctrl_mean > 0 else 0.0
            wk_rows.append({
                "week_num": int(wk),
                "free_delivery": int(a_vec.sum()),
                "control": int(b_vec.sum()),
                "fd_per_user": w_res["Free Delivery"],
                "ctrl_per_user": ctrl_mean,
                "lift_pct": w_res["Rel Lift (%)"],
                "ci_low_pct": round(ci_low_pct, 2),
                "ci_high_pct": round(ci_high_pct, 2),
                "p_value": w_res["p-value"],
                "significant": w_res["Significant (p<0.05)"],
            })
    piv = pd.DataFrame(wk_rows) if wk_rows else pd.DataFrame(columns=["week_num", "lift_pct", "ci_low_pct", "ci_high_pct", "p_value", "significant"])

    if len(piv) >= 3:
        reg = stats.linregress(piv["week_num"].values, piv["lift_pct"].values)
        decay_test = {
            "slope_pct_per_week": round(float(reg.slope), 2),
            "r_squared": round(float(reg.rvalue ** 2), 4),
            "p_value": float(reg.pvalue),
            "is_decaying": bool(reg.slope < 0 and reg.pvalue < 0.05),
        }
    else:
        decay_test = {"slope_pct_per_week": 0.0, "r_squared": 0.0, "p_value": 1.0, "is_decaying": False}

    return {
        "srm": {"fd_n": len(fd), "ctrl_n": len(ctrl), "chi2": float(chi2_srm), "p_value": float(p_srm)},
        "placebo": placebo_row,
        "summary": pd.DataFrame(summary_rows),
        "descriptive_orders": desc_orders,
        "city_breakdown": pd.DataFrame(city_rows),
        "weekly_novelty": piv,
        "decay_test": decay_test,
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
    decay = exp.get("decay_test", {})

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
        p_last = float(nov["p_value"].iloc[-1]) if "p_value" in nov.columns else 1.0
        nov_text = (
            f" Weekly lift decayed from {l1:+.2f}% (Week {w1}) to {l_last:+.2f}% (Week {w_last}, p={p_last:.3f}); "
            f"regression slope = {decay.get('slope_pct_per_week', 0.0):+.2f}%/wk (p={decay.get('p_value', 1.0):.4f})."
        )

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
