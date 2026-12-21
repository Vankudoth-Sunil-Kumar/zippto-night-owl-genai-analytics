import duckdb
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from pathlib import Path

st.set_page_config(page_title="Zippto Night Owl | Analytics Dashboard", page_icon="🦉", layout="wide")

DB_PATH = Path(__file__).parent / "zippto.duckdb"

@st.cache_resource
def get_conn():
    return duckdb.connect(str(DB_PATH), read_only=True)

con = get_conn()

st.title("🦉 Zippto Night Owl: Late-Night Delivery Analytics")
st.caption("India AI Open 2026 · Data Analyst (Gen AI) Build · Cleaned Dataset (316,981 Delivered Orders)")

# Sidebar Filters
st.sidebar.header("Filters")
cities = ["All"] + [r[0] for r in con.execute("SELECT DISTINCT city FROM delivered_orders ORDER BY city").fetchall()]
sel_city = st.sidebar.selectbox("City", cities)

hour_bands = ["All", "Night", "Day"]
sel_band = st.sidebar.selectbox("Hour Band (Night = 00:00–04:00 IST)", hour_bands)

since_launch_only = st.sidebar.checkbox("Since Launch Only (Week 9+, >= 28 Sep 2026)", value=True)

exp_groups = ["All", "free_delivery", "control"]
sel_exp = st.sidebar.selectbox("Experiment Group", exp_groups)

week_range = st.sidebar.slider("Week Range", 1, 16, (9, 16) if since_launch_only else (1, 16))

# Build WHERE clause
where_clauses = [f"d.week_num BETWEEN {week_range[0]} AND {week_range[1]}"]
if sel_city != "All":
    where_clauses.append(f"d.city = '{sel_city}'")
if sel_band != "All":
    where_clauses.append(f"d.hour_band = '{sel_band}'")
if since_launch_only:
    where_clauses.append("d.since_launch = TRUE")
if sel_exp != "All":
    where_clauses.append(f"e.experiment_group = '{sel_exp}'")

where_sql = " AND ".join(where_clauses)

# Fetch filtered summary
kpi_df = con.execute(f"""
SELECT
    COUNT(*) AS orders,
    ROUND(SUM(d.net_gmv), 2) AS net_gmv,
    ROUND(AVG(d.gmv), 2) AS aov,
    ROUND(100.0 * AVG(d.is_on_time), 2) AS on_time_pct,
    ROUND(AVG(d.net_revenue - d.rider_cost - d.packaging_cost), 2) AS var_cm_per_order,
    COUNT(DISTINCT d.customer_id) AS unique_customers
FROM delivered_orders d
LEFT JOIN experiment_assignment e ON d.customer_id = e.customer_id
WHERE {where_sql}
""").df()

repeat_df = con.execute(f"""
WITH c AS (
    SELECT d.customer_id, COUNT(*) AS cnt
    FROM delivered_orders d
    LEFT JOIN experiment_assignment e ON d.customer_id = e.customer_id
    WHERE {where_sql}
    GROUP BY d.customer_id
)
SELECT ROUND(100.0 * SUM(CASE WHEN cnt >= 2 THEN 1 ELSE 0 END) / NULLIF(COUNT(*), 0), 2) AS repeat_rate
FROM c
""").df()

c1, c2, c3, c4, c5, c6 = st.columns(6)
c1.metric("Delivered Orders", f"{int(kpi_df['orders'][0]):,}")
c2.metric("Net GMV", f"₹{kpi_df['net_gmv'][0]:,.0f}")
c3.metric("AOV (GMV)", f"₹{kpi_df['aov'][0]:,.2f}")
c4.metric("Var. Margin / Order", f"₹{kpi_df['var_cm_per_order'][0]:,.2f}")
c5.metric("On-Time %", f"{kpi_df['on_time_pct'][0]:.2f}%")
c6.metric("Repeat Rate", f"{repeat_df['repeat_rate'][0]:.2f}%")

tab1, tab2, tab3, tab4 = st.tabs(["📊 Overview & Drill-Down", "🧪 Experiment & Novelty", "📈 Forecast & Halo (Bonus)", "💬 Ask the Data (Bonus)"])

with tab1:
    col1, col2 = st.columns(2)
    with col1:
        city_df = con.execute(f"""
        SELECT d.city, COUNT(*) AS orders, ROUND(SUM(d.net_gmv), 2) AS net_gmv,
               ROUND(AVG(d.net_revenue - d.rider_cost - d.packaging_cost), 2) AS var_cm_per_order
        FROM delivered_orders d
        LEFT JOIN experiment_assignment e ON d.customer_id = e.customer_id
        WHERE {where_sql}
        GROUP BY d.city ORDER BY net_gmv DESC
        """).df()
        fig_city = px.bar(city_df, x="city", y="net_gmv", color="var_cm_per_order",
                          title="Net GMV & Variable Margin/Order by City",
                          labels={"net_gmv": "Net GMV (₹)", "var_cm_per_order": "Var CM/Order (₹)"})
        st.plotly_chart(fig_city, use_container_width=True)

    with col2:
        wk_df = con.execute(f"""
        SELECT d.week_num, d.hour_band, COUNT(*) AS orders
        FROM delivered_orders d
        LEFT JOIN experiment_assignment e ON d.customer_id = e.customer_id
        WHERE {where_sql}
        GROUP BY d.week_num, d.hour_band ORDER BY d.week_num
        """).df()
        fig_wk = px.line(wk_df, x="week_num", y="orders", color="hour_band", markers=True,
                         title="Weekly Order Volume by Hour Band",
                         labels={"week_num": "Week", "orders": "Delivered Orders"})
        st.plotly_chart(fig_wk, use_container_width=True)

with tab2:
    st.subheader("Free Delivery vs. Control (Since Launch, Night Orders)")
    exp_wk = con.execute("""
    SELECT d.week_num, e.experiment_group, COUNT(d.order_id) AS orders
    FROM delivered_orders d
    JOIN experiment_assignment e ON d.customer_id = e.customer_id
    WHERE d.since_launch = TRUE AND d.hour_band = 'Night'
    GROUP BY d.week_num, e.experiment_group ORDER BY d.week_num
    """).df()
    piv = exp_wk.pivot(index="week_num", columns="experiment_group", values="orders").reset_index()
    piv["lift_pct"] = 100.0 * ((piv["free_delivery"] / 21098.0) - (piv["control"] / 20902.0)) / (piv["control"] / 20902.0)
    fig_nov = px.bar(piv, x="week_num", y="lift_pct", title="Weekly Night Order Lift (%) — Novelty Decay (Weeks 9–16)",
                     labels={"week_num": "Week", "lift_pct": "Lift (%)"})
    st.plotly_chart(fig_nov, use_container_width=True)
    st.info("Key Finding: Lift started at +36.6% in Week 9 and decayed to -0.03% by Week 16, while Variable Margin/Order dropped -41.8% (₹34.43 vs ₹59.13).")

with tab3:
    col_a, col_b = st.columns(2)
    with col_a:
        st.subheader("4-Week Night Demand Forecast (Weeks 17–20)")
        hist_night = con.execute("""
        SELECT week_num, COUNT(*) AS orders
        FROM delivered_orders
        WHERE since_launch = TRUE AND hour_band = 'Night'
        GROUP BY week_num ORDER BY week_num
        """).df()
        z = np.polyfit(hist_night["week_num"], hist_night["orders"], 1)
        p = np.poly1d(z)
        fut_weeks = pd.DataFrame({"week_num": [17, 18, 19, 20], "orders": [int(p(w)) for w in [17, 18, 19, 20]], "type": "Forecast"})
        hist_night["type"] = "Actual"
        comb = pd.concat([hist_night, fut_weeks], ignore_index=True)
        fig_fc = px.line(comb, x="week_num", y="orders", color="type", markers=True,
                         title="Night Orders: Actual (W9–W16) vs. Linear Forecast (W17–W20)")
        st.plotly_chart(fig_fc, use_container_width=True)

    with col_b:
        st.subheader("Do Night Users Order More During the Day?")
        halo = con.execute("""
        WITH u AS (
            SELECT customer_id,
                   MAX(CASE WHEN hour_band = 'Night' THEN 1 ELSE 0 END) AS is_night_user,
                   SUM(CASE WHEN hour_band = 'Day' THEN 1 ELSE 0 END) AS day_orders
            FROM delivered_orders WHERE since_launch = TRUE GROUP BY customer_id
        )
        SELECT CASE WHEN is_night_user = 1 THEN 'Night-Active Users' ELSE 'Day-Only Users' END AS segment,
               COUNT(*) AS users, ROUND(AVG(day_orders), 2) AS avg_day_orders
        FROM u GROUP BY is_night_user
        """).df()
        fig_halo = px.bar(halo, x="segment", y="avg_day_orders", text="avg_day_orders",
                          title="Avg Day Orders per User (Since Launch)")
        st.plotly_chart(fig_halo, use_container_width=True)

with tab4:
    st.subheader("💬 Ask the Data")
    q_opt = st.selectbox("Choose a question or write SQL below:", [
        "Which city has the highest night order volume?",
        "What is the average delivery time (minutes) for Night vs Day?",
        "Top 5 promo codes by usage since launch"
    ])
    if q_opt == "Which city has the highest night order volume?":
        st.dataframe(con.execute("SELECT city, COUNT(*) AS night_orders FROM delivered_orders WHERE since_launch=TRUE AND hour_band='Night' GROUP BY city ORDER BY 2 DESC").df())
    elif q_opt == "What is the average delivery time (minutes) for Night vs Day?":
        st.dataframe(con.execute("SELECT hour_band, ROUND(AVG(delivered_minutes), 2) AS avg_mins, ROUND(AVG(promised_minutes), 2) AS avg_promised FROM delivered_orders WHERE since_launch=TRUE GROUP BY hour_band").df())
    else:
        st.dataframe(con.execute("SELECT COALESCE(promo_code, 'NONE') AS promo_code, COUNT(*) AS orders FROM delivered_orders WHERE since_launch=TRUE GROUP BY 1 ORDER BY 2 DESC LIMIT 5").df())
