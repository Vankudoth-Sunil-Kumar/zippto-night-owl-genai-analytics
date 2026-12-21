"""Modular GenAI Business Analyst supporting OpenAI API (env or st.secrets) with a dynamic DuckDB fallback."""

import json
import os
import duckdb
import pandas as pd
import requests

from genai.prompts import SQL_GEN_PROMPT
from genai.query_tools import run_safe_sql, simulate_rider_cost_impact
from src.experiment import run_experiment_analysis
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


def _call_openai(question: str, api_key: str, model: str) -> dict:
    resp = requests.post(
        "https://api.openai.com/v1/chat/completions",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={
            "model": model,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": SQL_GEN_PROMPT},
                {"role": "user", "content": question},
            ],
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
                    "content": "Explain the DuckDB query results clearly for a CFO/executive. Cite exact numbers from the table and give one actionable recommendation.",
                },
                {"role": "user", "content": f"Question: {question}\n\nQuery Results:\n{preview}"},
            ],
            "temperature": 0.2,
        },
        timeout=25,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"]


def _fallback_router(con: duckdb.DuckDBPyConnection, question: str) -> dict:
    """Deterministic fallback when no LLM API key is configured. All numbers are dynamically queried from DuckDB."""
    q = question.lower()
    available_cities = [
        r[0] for r in con.execute("SELECT DISTINCT city FROM delivered_orders ORDER BY city").fetchall()
    ]

    if any(city in q for city in ["patna", "delhi", "chennai", "kolkata", "pune"]):
        return {
            "mode": "Fallback Mode (No LLM API Key)",
            "answer": f"This question cannot be fully answered because the Zippto Night Owl dataset only covers **{', '.join(available_cities)}**.",
            "sql": "SELECT DISTINCT city FROM delivered_orders ORDER BY city;",
            "data": pd.DataFrame({"available_cities": available_cities}),
            "chart_type": "none",
        }

    if "rider" in q and ("10%" in q or "increase" in q):
        df = simulate_rider_cost_impact(con, 10.0)
        night = df[df["hour_band"] == "Night"].iloc[0]
        return {
            "mode": "Fallback Mode (No LLM API Key)",
            "answer": (
                f"A **10% rider cost increase** adds **₹{night['extra_rider_cost_per_order']:.2f}/order** to Night orders, "
                f"reducing Night variable margin from **₹{night['current_var_cm_per_order']:.2f}** to "
                f"**₹{night['simulated_var_cm_per_order']:.2f}/order** across **{int(night['orders']):,}** night orders."
            ),
            "sql": "SELECT hour_band, COUNT(*) AS orders, ROUND(AVG(net_revenue - rider_cost - packaging_cost), 2) AS current_var_cm, ROUND(AVG(net_revenue - rider_cost*1.1 - packaging_cost), 2) AS sim_var_cm FROM delivered_orders WHERE since_launch = TRUE GROUP BY hour_band;",
            "data": df,
            "chart_type": "bar",
        }

    if "free delivery" in q or "experiment" in q or "profitable" in q:
        exp = run_experiment_analysis(con)
        summary = exp["summary"].set_index("Metric")
        nov = exp["weekly_novelty"]
        ord_lift = summary.loc["Night Orders / User", "Rel Lift (%)"]
        ord_p = summary.loc["Night Orders / User", "p-value"]
        vm_lift = summary.loc["Night Var. Margin / Order (₹)", "Rel Lift (%)"]
        vm_fd = summary.loc["Night Var. Margin / Order (₹)", "Free Delivery"]
        vm_ctrl = summary.loc["Night Var. Margin / Order (₹)", "Control"]
        w_first, w_last = int(nov["week_num"].iloc[0]), int(nov["week_num"].iloc[-1])
        l_first, l_last = float(nov["lift_pct"].iloc[0]), float(nov["lift_pct"].iloc[-1])

        return {
            "mode": "Fallback Mode (No LLM API Key)",
            "answer": (
                f"**No — free delivery is not profitable.** While it lifted night orders/user by **{ord_lift:+.2f}%** overall "
                f"(p = {ord_p:.2e}), weekly lift decayed from **{l_first:+.2f}% (Week {w_first})** to **{l_last:+.2f}% (Week {w_last})** "
                f"and reduced variable margin/order by **{vm_lift:.2f}%** (₹{vm_fd:.2f} vs ₹{vm_ctrl:.2f})."
            ),
            "sql": "-- Computed via Welch's t-test with Welch-Satterthwaite df on experiment_assignment + delivered_orders",
            "data": exp["summary"],
            "chart_type": "none",
        }

    if "hour" in q and ("margin" in q or "highest" in q or "best" in q):
        df = get_hourly_economics(con)
        best = df.sort_values("var_cm_per_order", ascending=False).iloc[0]
        return {
            "mode": "Fallback Mode (No LLM API Key)",
            "answer": (
                f"Hour **{int(best['order_hour']):02d}:00 IST** has the highest variable contribution margin at "
                f"**₹{best['var_cm_per_order']:.2f}/order** across **{int(best['orders']):,}** orders."
            ),
            "sql": "SELECT order_hour, COUNT(*) AS orders, ROUND(AVG(net_revenue - rider_cost - packaging_cost), 2) AS var_cm_per_order FROM delivered_orders WHERE since_launch = TRUE GROUP BY order_hour ORDER BY order_hour;",
            "data": df,
            "chart_type": "line",
        }

    if "losing" in q or "city" in q or "expand" in q or "night" in q:
        df = get_city_night_economics(con)
        worst = df.iloc[0]
        best = df.iloc[-1]
        return {
            "mode": "Fallback Mode (No LLM API Key)",
            "answer": (
                f"**{worst['city']}** is losing the most per night order at **₹{worst['cm_per_night_order']:.2f}/order** "
                f"(total CM: ₹{worst['contribution_margin']:,.2f}). **{best['city']}** is closest to breakeven at "
                f"**₹{best['cm_per_night_order']:.2f}/order**. Recommendation: pause midnight delivery in {worst['city']} and focus on {best['city']}."
            ),
            "sql": "-- City-level night contribution margin including ₹2,300/store/night fixed cost across all operating nights",
            "data": df,
            "chart_type": "bar",
        }

    df = get_unit_economics_by_band(con).set_index("hour_band")
    day_cm = df.loc["Day", "cm_per_order"]
    night_cm = df.loc["Night", "cm_per_order"]
    night_fixed = df.loc["Night", "night_store_cost"]
    return {
        "mode": "Fallback Mode (No LLM API Key)",
        "answer": (
            f"Since launch, Day orders earn **+₹{day_cm:.2f}/order**, while Night orders lose **₹{night_cm:.2f}/order** "
            f"after **₹{night_fixed:,.2f}** in fixed night-store costs."
        ),
        "sql": "SELECT hour_band, COUNT(*) AS orders, ROUND(SUM(net_revenue), 2) AS net_revenue FROM delivered_orders WHERE since_launch = TRUE GROUP BY hour_band;",
        "data": df.reset_index(),
        "chart_type": "bar",
    }


def ask_business_analyst(con: duckdb.DuckDBPyConnection, question: str) -> dict:
    """Answer a natural-language business question using OpenAI (if configured) or clearly labelled Fallback Mode."""
    api_key, model = get_openai_config()
    if not api_key:
        return _fallback_router(con, question)

    try:
        plan = _call_openai(question, api_key, model)
        if not plan.get("answerable", False):
            return {
                "mode": "GenAI Mode (OpenAI)",
                "answer": plan.get("reason", "This question cannot be answered from the available Zippto dataset."),
                "sql": "",
                "data": pd.DataFrame(),
                "chart_type": "none",
            }
        sql = plan.get("sql", "")
        df = run_safe_sql(con, sql, limit=100)
        explanation = _explain_with_openai(question, df, api_key, model)
        return {
            "mode": "GenAI Mode (OpenAI)",
            "answer": explanation,
            "sql": sql,
            "data": df,
            "chart_type": plan.get("chart_type", "bar"),
        }
    except Exception as exc:
        fb = _fallback_router(con, question)
        fb["mode"] = f"Fallback Mode (LLM error: {type(exc).__name__})"
        return fb
