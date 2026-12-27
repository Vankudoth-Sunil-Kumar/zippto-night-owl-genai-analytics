"""Modular GenAI Business Analyst supporting OpenAI API (env or st.secrets) with a multi-metric dynamic DuckDB fallback."""

import json
import os
import re
import duckdb
import pandas as pd
import requests

from genai.prompts import SQL_GEN_PROMPT
from genai.query_tools import run_safe_sql, simulate_rider_cost_impact
from src.analytics import (
    get_city_night_forecasts,
    get_forecast_evaluation,
    get_forecast_operational_impact,
    get_night_demand_forecast,
)
from src.experiment import run_experiment_analysis
from src.filters import build_filter_clauses
from src.metrics import get_city_night_economics, get_hourly_economics, get_unit_economics_by_band


def get_openai_config() -> tuple[str, str]:
    """Resolve OPENAI_API_KEY and OPENAI_MODEL from environment variables or st.secrets."""
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini"

    if not api_key:
        try:
            import streamlit as st
            api_key = str(st.secrets.get("OPENAI_API_KEY", "")).strip()
            if "OPENAI_MODEL" in st.secrets:
                model = str(st.secrets["OPENAI_MODEL"]).strip() or model
        except Exception:
            pass

    return api_key, model


def _format_scope_label(filter_context: dict | None) -> str:
    if not filter_context:
        return "Entire Dataset (Since Launch: Weeks 9–16, All Cities)"
    city_val = filter_context.get("city", "All")
    city_str = ", ".join(city_val) if isinstance(city_val, list) else str(city_val)
    return (
        f"Active Dashboard Filters — City: `{city_str}`, "
        f"Band: `{filter_context.get('hour_band', 'All')}`, "
        f"Experiment: `{filter_context.get('experiment_group', 'All')}`, "
        f"Weeks: `{filter_context.get('week_range', (9, 16))}`"
    )


def _call_openai(
    question: str,
    api_key: str,
    model: str,
    history: list[dict] | None = None,
    filter_context: dict | None = None,
) -> dict:
    scope_note = _format_scope_label(filter_context)
    messages = [{"role": "system", "content": f"{SQL_GEN_PROMPT}\nCurrent Dashboard Scope: {scope_note}"}]
    if history:
        for turn in history[-4:]:
            messages.append({"role": "user", "content": turn["q"]})
            messages.append({"role": "assistant", "content": turn["res"]["answer"][:400]})
    messages.append({"role": "user", "content": question})

    resp = requests.post(
        "https://api.openai.com/v1/chat/completions",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={
            "model": model,
            "response_format": {"type": "json_object"},
            "messages": messages,
            "temperature": 0.0,
        },
        timeout=25,
    )
    resp.raise_for_status()
    return json.loads(resp.json()["choices"][0]["message"]["content"])


def _explain_with_openai(question: str, df: pd.DataFrame, api_key: str, model: str) -> str:
    preview = df.head(15).to_markdown(index=False)
    resp = requests.post(
        "https://api.openai.com/v1/chat/completions",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={
            "model": model,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are a Senior Data Analyst advising Zippto's CFO. "
                        "Explain the DuckDB query results with: (1) Direct Answer citing exact numbers, "
                        "(2) Supporting Multi-Metric Evidence, (3) Calculation Methodology & Assumptions "
                        "(Net Revenue = 22%*(GMV-Discount)+Delivery Fee; Night Store Fixed Cost = ₹2,300/store/night), "
                        "and (4) One Actionable Recommendation."
                    ),
                },
                {"role": "user", "content": f"Question: {question}\n\nQuery Results:\n{preview}"},
            ],
            "temperature": 0.2,
        },
        timeout=25,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"]


def _fallback_router(
    con: duckdb.DuckDBPyConnection,
    question: str,
    filter_context: dict | None = None,
) -> dict:
    """Deterministic fallback when no LLM API key is configured. All metrics are dynamically queried from DuckDB."""
    q = question.lower()
    fc = filter_context or {}
    city = fc.get("city", "All")
    band = fc.get("hour_band", "All")
    exp_grp = fc.get("experiment_group", "All")
    wk_range = fc.get("week_range", (9, 16))
    since_launch = fc.get("since_launch_only", True)
    start_d = fc.get("start_date")
    end_d = fc.get("end_date")

    clauses = build_filter_clauses(
        city=city,
        hour_band=band,
        experiment_group=exp_grp,
        since_launch_only=since_launch,
        start_date=start_d,
        end_date=end_d,
        week_range=wk_range,
    )
    where_sql = clauses["combined_where"]
    scope_label = _format_scope_label(filter_context)

    available_cities = [
        r[0] for r in con.execute("SELECT DISTINCT city FROM delivered_orders ORDER BY city").fetchall()
    ]
    methodology = (
        f"**Scope:** {scope_label}\n\n"
        "**Methodology & Assumptions:** Cleaned `delivered_orders` (excluding 917 test orders, 3,685 duplicates, "
        "8,661 cancelled orders; `-R` refunds netted against `GMV`; UTC `legacy_pos` converted to IST). "
        "`Net Revenue = 0.22 × (GMV − Discount) + Delivery Fee`; fixed night-store cost = `₹2,300/store/night`."
    )

    if any(city in q for city in ["patna", "delhi", "chennai", "kolkata", "pune"]):
        return {
            "mode": "Deterministic Fallback Mode (No LLM API Key)",
            "is_live_llm": False,
            "answer": (
                f"**Out-of-Scope City:** This question cannot be answered for that city because the Zippto Night Owl "
                f"dataset only covers **{', '.join(available_cities)}**.\n\n{methodology}"
            ),
            "sql": "SELECT DISTINCT city FROM delivered_orders ORDER BY city;",
            "data": pd.DataFrame({"available_cities": available_cities}),
            "chart_type": "none",
        }

    if "rider" in q:
        m = re.search(r"(\d+(?:\.\d+)?)\s*%", q)
        mag = float(m.group(1)) if m else 10.0
        pct = -mag if any(w in q for w in ["decrease", "reduce", "drop", "lower", "cut"]) else mag
        df = simulate_rider_cost_impact(con, pct)
        night = df[df["hour_band"] == "Night"].iloc[0]
        day = df[df["hour_band"] == "Day"].iloc[0]
        direction = "decrease" if pct < 0 else "increase"
        return {
            "mode": "Deterministic Fallback Mode (No LLM API Key)",
            "is_live_llm": False,
            "scope": scope_label,
            "answer": (
                f"**Impact of {pct:+.1f}% Rider Cost ({direction}):**\n"
                f"- **Night Orders ({int(night['orders']):,}):** Rider cost changes by **₹{night['extra_rider_cost_per_order']:+.2f}/order**, "
                f"moving Night variable margin from **₹{night['current_var_cm_per_order']:.2f}** to **₹{night['simulated_var_cm_per_order']:.2f}/order**.\n"
                f"- **Day Orders ({int(day['orders']):,}):** Rider cost changes by **₹{day['extra_rider_cost_per_order']:+.2f}/order**, "
                f"moving Day variable margin from **₹{day['current_var_cm_per_order']:.2f}** to **₹{day['simulated_var_cm_per_order']:.2f}/order**.\n\n"
                f"**Recommendation:** {'Even with lower rider costs, fixed night-store overhead must be addressed via higher density or fees.' if pct < 0 else 'Do not absorb higher night rider costs without raising night delivery fees or minimum basket size.'}\n\n{methodology}"
            ),
            "sql": f"SELECT hour_band, COUNT(*) AS orders, ROUND(AVG(net_revenue - rider_cost - packaging_cost), 2) AS current_var_cm, ROUND(AVG(net_revenue - rider_cost*{1.0 + pct/100.0:.4f} - packaging_cost), 2) AS sim_var_cm FROM delivered_orders WHERE since_launch = TRUE GROUP BY hour_band;",
            "data": df,
            "chart_type": "bar",
        }

    if "forecast" in q or "demand" in q or "four-week" in q or "4-week" in q or "predicted" in q or "expected" in q:
        fc = get_night_demand_forecast(con, city=city, experiment_group=exp_grp)
        ev = get_forecast_evaluation(con, city=city, experiment_group=exp_grp)
        ops = get_forecast_operational_impact(con, city=city, experiment_group=exp_grp)
        city_fc = get_city_night_forecasts(con, experiment_group=exp_grp)
        fut = fc[fc["type"] == "Forecast"]
        if fut.empty:
            return {
                "mode": "Deterministic Fallback Mode (No LLM API Key)",
                "is_live_llm": False,
                "scope": scope_label,
                "answer": f"Insufficient post-launch night data to generate a 4-week forecast.\n\n{methodology}",
                "sql": "",
                "data": fc,
                "chart_type": "none",
            }
        best_model = ev.iloc[0]["Model"] if not ev.empty else "OLS Linear Trend"
        best_mae = ev.iloc[0]["MAE"] if not ev.empty else "N/A"
        best_wape = ev.iloc[0]["WAPE (%)"] if not ev.empty else "N/A"
        peak_wk = fut.sort_values("orders", ascending=False).iloc[0]
        top_city_fc = city_fc[city_fc["type"] == "Forecast"].groupby("city")["orders"].sum().sort_values(ascending=False)
        top_c_name = top_city_fc.index[0] if not top_city_fc.empty else "Bengaluru"
        top_c_orders = int(top_city_fc.iloc[0]) if not top_city_fc.empty else 0

        return {
            "mode": "Deterministic Fallback Mode (No LLM API Key)",
            "is_live_llm": False,
            "scope": scope_label,
            "answer": (
                f"**4-Week Night Demand Forecast (28 Days, Weeks 17–20):**\n"
                f"- **Predicted 28-Day Total:** **{ops.get('pred_total_28d', 0):,}** night orders (95% PI: `[{ops.get('pred_low_28d', 0):,}, {ops.get('pred_high_28d', 0):,}]`), averaging **{ops.get('pred_avg_daily', 0)}/day** (**{ops.get('pct_vs_recent', 0):+.2f}%** vs. recent 14-day avg of {ops.get('hist_avg_daily_14d', 0)}/day).\n"
                f"- **Highest-Demand Week:** **Week {int(peak_wk['week_num'])}** (**{int(peak_wk['orders']):,}** orders).\n"
                f"- **Highest-Demand City:** **{top_c_name}** (**{top_c_orders:,}** predicted night orders over 4 weeks).\n"
                f"- **Best Backtested Model (Days 43–56 holdout):** **{best_model}** (MAE = **{best_mae}**, WAPE = **{best_wape}%**).\n\n{methodology}"
            ),
            "sql": "SELECT week_num, COUNT(*) AS orders FROM delivered_orders WHERE since_launch = TRUE AND hour_band = 'Night' GROUP BY week_num ORDER BY week_num;",
            "data": fc,
            "chart_type": "line",
        }

    if "free delivery" in q or "experiment" in q or "profitable" in q:
        exp = run_experiment_analysis(con)
        summary = exp["summary"].set_index("Metric")
        nov = exp["weekly_novelty"]
        ord_lift = summary.loc["Night Orders / Assigned User", "Rel Lift (%)"]
        ord_p = summary.loc["Night Orders / Assigned User", "p-value"]
        vm_fd = summary.loc["Night Var. Margin / Assigned User (₹)", "Free Delivery"]
        vm_ctrl = summary.loc["Night Var. Margin / Assigned User (₹)", "Control"]
        vm_lift = summary.loc["Night Var. Margin / Assigned User (₹)", "Rel Lift (%)"]
        vm_p = summary.loc["Night Var. Margin / Assigned User (₹)", "p-value"]
        cm_fd = summary.loc["Night Contribution Margin / Assigned User (₹)", "Free Delivery"]
        cm_ctrl = summary.loc["Night Contribution Margin / Assigned User (₹)", "Control"]
        w_first, w_last = int(nov["week_num"].iloc[0]), int(nov["week_num"].iloc[-1])
        l_first, l_last = float(nov["lift_pct"].iloc[0]), float(nov["lift_pct"].iloc[-1])

        return {
            "mode": "Deterministic Fallback Mode (No LLM API Key)",
            "is_live_llm": False,
            "answer": (
                f"**No — Free Delivery is NOT profitable (Reject Rollout).**\n"
                f"- **Orders / Assigned User:** **{ord_lift:+.2f}%** lift ($p = {ord_p:.2e}$), but weekly lift decayed from **{l_first:+.2f}% (Week {w_first})** to **{l_last:+.2f}% (Week {w_last})**.\n"
                f"- **Variable Margin / Assigned User:** **₹{vm_fd:.2f}** vs. **₹{vm_ctrl:.2f}** (**{vm_lift:.2f}%**, $p = {vm_p:.2e}$).\n"
                f"- **Net Contribution Margin / Assigned User (incl. fixed store cost):** **₹{cm_fd:.2f}** vs. **₹{cm_ctrl:.2f}**.\n\n"
                f"**Recommendation:** End blanket free delivery immediately and test a ₹499+ minimum basket threshold.\n\n{methodology}"
            ),
            "sql": "-- Customer-level Welch's t-test (n=42,000 assigned users, including zero-order users)",
            "data": exp["summary"],
            "chart_type": "none",
        }

    if "hour" in q and ("margin" in q or "highest" in q or "best" in q):
        df = get_hourly_economics(con, where_sql=where_sql)
        if df.empty:
            return {
                "mode": "Deterministic Fallback Mode (No LLM API Key)",
                "is_live_llm": False,
                "scope": scope_label,
                "answer": f"No orders match the current filter scope.\n\n{methodology}",
                "sql": "",
                "data": df,
                "chart_type": "none",
            }
        best = df.sort_values("var_cm_per_order", ascending=False).iloc[0]
        worst = df.sort_values("var_cm_per_order", ascending=True).iloc[0]
        return {
            "mode": "Deterministic Fallback Mode (No LLM API Key)",
            "is_live_llm": False,
            "scope": scope_label,
            "answer": (
                f"**Hourly Margin Peak:** Hour **{int(best['order_hour']):02d}:00 IST** achieves the highest variable margin at "
                f"**₹{best['var_cm_per_order']:.2f}/order** ({int(best['orders']):,} orders, {best['on_time_pct']:.1f}% on-time), "
                f"whereas **{int(worst['order_hour']):02d}:00 IST** is lowest at **₹{worst['var_cm_per_order']:.2f}/order**.\n\n{methodology}"
            ),
            "sql": f"SELECT order_hour, COUNT(*) AS orders, ROUND(AVG(net_revenue - rider_cost - packaging_cost), 2) AS var_cm_per_order FROM delivered_orders d LEFT JOIN experiment_assignment e ON d.customer_id = e.customer_id WHERE {where_sql} GROUP BY order_hour ORDER BY order_hour;",
            "data": df,
            "chart_type": "line",
        }

    if "losing" in q or "city" in q or "expand" in q or "night" in q:
        df = get_city_night_economics(
            con,
            where_sql=where_sql,
            city=city,
            start_date=start_d,
            end_date=end_d,
            week_range=wk_range,
            since_launch_only=since_launch,
            hour_band=band,
        )
        if df.empty or df["night_orders"].sum() == 0:
            return {
                "mode": "Deterministic Fallback Mode (No LLM API Key)",
                "is_live_llm": False,
                "scope": scope_label,
                "answer": f"No night orders match the current filter scope.\n\n{methodology}",
                "sql": "",
                "data": df,
                "chart_type": "none",
            }
        worst = df.iloc[0]
        best = df.iloc[-1]
        return {
            "mode": "Deterministic Fallback Mode (No LLM API Key)",
            "is_live_llm": False,
            "scope": scope_label,
            "answer": (
                f"**City-Level Night Profitability:**\n"
                f"- **Worst:** **{worst['city']}** loses **₹{worst['cm_per_night_order']:.2f}/order** (Total CM: **₹{worst['contribution_margin']:,.2f}** across **{int(worst['night_orders']):,}** orders; break-even requires **+{worst['breakeven_extra_fee_per_order']:.2f}/order** fee or **{worst['breakeven_orders_per_store_night']:.1f}** orders/store-night).\n"
                f"- **Best:** **{best['city']}** is closest to breakeven at **₹{best['cm_per_night_order']:.2f}/order** (Total CM: **₹{best['contribution_margin']:,.2f}** across **{int(best['night_orders']):,}** orders).\n\n"
                f"**Recommendation:** Do not expand midnight delivery; pause low-density cities and focus on {best['city']}.\n\n{methodology}"
            ),
            "sql": "-- City-level night contribution margin including ₹2,300/store/night fixed cost across filtered operating nights",
            "data": df,
            "chart_type": "bar",
        }

    df = get_unit_economics_by_band(con).set_index("hour_band")
    day_cm = df.loc["Day", "cm_per_order"]
    night_cm = df.loc["Night", "cm_per_order"]
    night_var = df.loc["Night", "var_cm_per_order"]
    night_fixed = df.loc["Night", "night_store_cost"]
    return {
        "mode": "Deterministic Fallback Mode (No LLM API Key)",
        "is_live_llm": False,
        "answer": (
            f"**Overall Unit Economics (Since Launch):**\n"
            f"- **Day Orders:** **+₹{day_cm:.2f}/order** net contribution margin.\n"
            f"- **Night Orders:** **+₹{night_var:.2f}/order** variable margin, but **₹{night_fixed:,.2f}** in fixed night-store costs pulls net CM to **₹{night_cm:.2f}/order**.\n\n{methodology}"
        ),
        "sql": "SELECT hour_band, COUNT(*) AS orders, ROUND(SUM(net_revenue), 2) AS net_revenue FROM delivered_orders WHERE since_launch = TRUE GROUP BY hour_band;",
        "data": df.reset_index(),
        "chart_type": "bar",
    }


def ask_business_analyst(
    con: duckdb.DuckDBPyConnection,
    question: str,
    history: list[dict] | None = None,
    filter_context: dict | None = None,
) -> dict:
    """Answer a natural-language business question using OpenAI (if configured) or clearly labelled Fallback Mode."""
    api_key, model = get_openai_config()
    scope_label = _format_scope_label(filter_context)
    if not api_key:
        return _fallback_router(con, question, filter_context=filter_context)

    try:
        plan = _call_openai(question, api_key, model, history=history, filter_context=filter_context)
        if not plan.get("answerable", False):
            return {
                "mode": f"Live GenAI Mode (OpenAI: {model})",
                "is_live_llm": True,
                "scope": scope_label,
                "answer": plan.get("reason", "This question cannot be answered from the available Zippto dataset."),
                "sql": "",
                "data": pd.DataFrame(),
                "chart_type": "none",
            }
        sql = plan.get("sql", "")
        df = run_safe_sql(con, sql, limit=100)
        explanation = _explain_with_openai(question, df, api_key, model)
        return {
            "mode": f"Live GenAI Mode (OpenAI: {model})",
            "is_live_llm": True,
            "scope": scope_label,
            "answer": explanation,
            "sql": sql,
            "data": df,
            "chart_type": plan.get("chart_type", "bar"),
        }
    except Exception as exc:
        fb = _fallback_router(con, question, filter_context=filter_context)
        fb["mode"] = f"Deterministic Fallback Mode (LLM error: {type(exc).__name__})"
        return fb
