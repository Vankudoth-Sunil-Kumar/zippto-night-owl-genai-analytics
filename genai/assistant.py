"""Modular GenAI Business Analyst supporting OpenAI/Gemini APIs with a clearly labelled deterministic fallback."""

import json
import os
import duckdb
import pandas as pd
import requests

from genai.prompts import SQL_GEN_PROMPT
from genai.query_tools import run_safe_sql, simulate_rider_cost_impact
from src.analytics import get_customer_intelligence
from src.experiment import run_experiment_analysis
from src.metrics import get_city_night_economics, get_hourly_economics, get_unit_economics_by_band


def _call_openai(question: str, api_key: str) -> dict:
    resp = requests.post(
        "https://api.openai.com/v1/chat/completions",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={
            "model": os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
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


def _explain_with_openai(question: str, df: pd.DataFrame, api_key: str) -> str:
    preview = df.head(15).to_markdown(index=False)
    resp = requests.post(
        "https://api.openai.com/v1/chat/completions",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={
            "model": os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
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
    """Deterministic fallback when no LLM API key is configured. Clearly labelled as Fallback Mode."""
    q = question.lower()

    if any(city in q for city in ["patna", "delhi", "chennai", "kolkata", "pune"]):
        return {
            "mode": "Fallback Mode (No LLM API Key)",
            "answer": "This question cannot be fully answered because the Zippto Night Owl dataset only covers **Bengaluru, Mumbai, Gurugram, and Hyderabad**.",
            "sql": "-- Dataset cities: Bengaluru, Mumbai, Gurugram, Hyderabad",
            "data": pd.DataFrame(),
            "chart_type": "none",
        }

    if "rider" in q and ("10%" in q or "increase" in q):
        df = simulate_rider_cost_impact(con, 10.0)
        return {
            "mode": "Fallback Mode (No LLM API Key)",
            "answer": "A **10% rider cost increase** raises Night rider cost by **₹5.80/order** (from ₹58.00 to ₹63.80), cutting Night variable margin from **₹45.87** to **₹40.07/order** and worsening overall Night contribution margin to **-₹30.16/order**.",
            "sql": "SELECT hour_band, AVG(net_revenue - rider_cost - packaging_cost) AS current_var_cm, AVG(net_revenue - rider_cost*1.1 - packaging_cost) AS sim_var_cm FROM delivered_orders WHERE since_launch = TRUE GROUP BY hour_band;",
            "data": df,
            "chart_type": "bar",
        }

    if "free delivery" in q or "experiment" in q or "profitable" in q:
        exp = run_experiment_analysis(con)
        df = exp["summary"]
        return {
            "mode": "Fallback Mode (No LLM API Key)",
            "answer": "**No — free delivery is not profitable.** While it lifted night orders/user by **+14.85%** overall (p = 1.66e-10), the lift decayed from **+36.57% in Week 9 to -0.03% in Week 16** (novelty effect), and it reduced variable margin/order by **-41.77%** (₹34.43 vs ₹59.13).",
            "sql": "-- Computed via Welch's t-test on experiment_assignment + delivered_orders (since_launch=TRUE, hour_band='Night')",
            "data": df,
            "chart_type": "none",
        }

    if "hour" in q and ("margin" in q or "highest" in q or "best" in q):
        df = get_hourly_economics(con)
        best = df.sort_values("var_cm_per_order", ascending=False).iloc[0]
        return {
            "mode": "Fallback Mode (No LLM API Key)",
            "answer": f"Hour **{int(best['order_hour']):02d}:00 IST** has the highest variable contribution margin at **₹{best['var_cm_per_order']:.2f}/order** across **{int(best['orders']):,}** orders.",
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
            "answer": f"**{worst['city']}** is losing the most per night order at **₹{worst['cm_per_night_order']:.2f}/order** (followed by Gurugram at -₹53.49). **{best['city']}** is closest to breakeven at **₹{best['cm_per_night_order']:.2f}/order**. Recommendation: do not expand midnight delivery; pause Hyderabad/Gurugram and optimize Bengaluru/Mumbai.",
            "sql": "-- City-level night contribution margin including ₹2,300/store/night fixed cost",
            "data": df,
            "chart_type": "bar",
        }

    df = get_unit_economics_by_band(con)
    return {
        "mode": "Fallback Mode (No LLM API Key)",
        "answer": "Here is the overall Day vs. Night unit economics breakdown since launch: Day orders earn **+₹94.88/order**, while Night orders lose **-₹24.36/order** after ₹2,060,800 in fixed night-store costs.",
        "sql": "SELECT hour_band, COUNT(*) AS orders, ROUND(SUM(net_revenue), 2) AS net_revenue FROM delivered_orders WHERE since_launch = TRUE GROUP BY hour_band;",
        "data": df,
        "chart_type": "bar",
    }


def ask_business_analyst(con: duckdb.DuckDBPyConnection, question: str) -> dict:
    """Answer a natural-language business question using OpenAI (if configured) or clearly labelled Fallback Mode."""
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        return _fallback_router(con, question)

    try:
        plan = _call_openai(question, api_key)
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
        explanation = _explain_with_openai(question, df, api_key)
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
