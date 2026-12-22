"""Zippto Night Owl – GenAI Analytics Platform (6-Page SaaS Dashboard)."""

import sys
from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.database import get_connection
from src.cleaning import get_data_quality_report
from src.filters import build_filter_clauses
from src.metrics import (
    get_city_night_economics,
    get_hourly_economics,
    get_night_window_metadata,
    get_store_economics,
    get_unit_economics_by_band,
)
from src.analytics import (
    get_customer_intelligence,
    get_night_demand_forecast,
    get_twelve_questions,
)
from src.experiment import get_dynamic_experiment_recommendation, run_experiment_analysis
from genai.assistant import ask_business_analyst

st.set_page_config(
    page_title="Zippto Night Owl | GenAI Analytics",
    page_icon="🦉",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Premium Dark Navy SaaS Styling
st.markdown(
    """
    <style>
    .stApp { background-color: #0B1120; color: #F8FAFC; }
    div[data-testid="stMetric"] {
        background: linear-gradient(145deg, #111827, #162033);
        border: 1px solid #1E293B;
        border-radius: 12px;
        padding: 14px 18px;
        box-shadow: 0 4px 14px rgba(0,0,0,0.25);
    }
    div[data-testid="stMetricLabel"] { color: #94A3B8; font-size: 0.85rem; }
    div[data-testid="stMetricValue"] { color: #F8FAFC; font-weight: 700; }
    .insight-card {
        background-color: #111827;
        border-left: 4px solid #2DD4BF;
        border-radius: 8px;
        padding: 14px 18px;
        margin: 8px 0;
        border-top: 1px solid #1E293B;
        border-right: 1px solid #1E293B;
        border-bottom: 1px solid #1E293B;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_resource
def init_db():
    return get_connection(read_only=True)


con = init_db()

# Sidebar Navigation & Global Filters
st.sidebar.title("🦉 Zippto Night Owl")
st.sidebar.caption("GenAI Analytics Platform · India AI Open")

page = st.sidebar.radio(
    "Navigation",
    [
        "1. Executive Overview",
        "2. Profitability & Unit Economics",
        "3. Customer Intelligence",
        "4. A/B Experiment Analysis",
        "5. Operations Analytics",
        "6. GenAI Business Analyst",
    ],
)

st.sidebar.divider()
st.sidebar.subheader("Global Filters")

if st.sidebar.button("↺ Reset Filters", use_container_width=True):
    st.session_state.clear()
    st.rerun()

cities = ["All"] + [
    r[0] for r in con.execute("SELECT DISTINCT city FROM delivered_orders ORDER BY city").fetchall()
]
sel_city = st.sidebar.selectbox("City", cities, key="f_city")
sel_band = st.sidebar.selectbox("Hour Band (Night = 00:00–04:00 IST)", ["All", "Night", "Day"], key="f_band")
sel_exp = st.sidebar.selectbox("Experiment Group", ["All", "free_delivery", "control"], key="f_exp")
since_launch_only = st.sidebar.checkbox("Since Launch Only (Week 9+)", value=True, key="f_launch")

min_d, max_d = con.execute("SELECT MIN(order_date), MAX(order_date) FROM delivered_orders").fetchone()
default_start = pd.to_datetime("2026-09-28").date() if since_launch_only else min_d
date_range = st.sidebar.date_input("Date Range", value=(default_start, max_d), min_value=min_d, max_value=max_d)
week_range = st.sidebar.slider("Week Range", 1, 16, (9, 16) if since_launch_only else (1, 16), key="f_week")

start_str = str(date_range[0]) if isinstance(date_range, (list, tuple)) and len(date_range) == 2 else str(default_start)
end_str = str(date_range[1]) if isinstance(date_range, (list, tuple)) and len(date_range) == 2 else str(max_d)

filter_parts = build_filter_clauses(
    city=sel_city,
    hour_band=sel_band,
    experiment_group=sel_exp,
    since_launch_only=since_launch_only,
    start_date=start_str,
    end_date=end_str,
    week_range=week_range,
)
where_sql = filter_parts["combined_where"]

filter_context = {
    "city": sel_city,
    "hour_band": sel_band,
    "experiment_group": sel_exp,
    "since_launch_only": since_launch_only,
    "start_date": start_str,
    "end_date": end_str,
    "week_range": week_range,
}

PLOT_LAYOUT = dict(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(17,24,39,0.6)")

# ==============================================================================
# PAGE 1: EXECUTIVE OVERVIEW
# ==============================================================================
if page == "1. Executive Overview":
    st.title("Executive Overview")
    st.caption("High-level business health, Night vs. Day comparison, and the 12 Challenge Questions")

    kpi = con.execute(
        f"""
        SELECT
            COUNT(*) AS orders,
            COALESCE(SUM(d.net_gmv), 0) AS net_gmv,
            COALESCE(SUM(d.net_revenue), 0) AS net_rev,
            COALESCE(SUM(d.net_revenue - d.rider_cost - d.packaging_cost), 0) AS var_cm,
            COALESCE(AVG(d.gmv), 0) AS aov,
            COUNT(DISTINCT d.customer_id) AS active_customers
        FROM delivered_orders d
        LEFT JOIN experiment_assignment e ON d.customer_id = e.customer_id
        WHERE {where_sql}
        """
    ).df().iloc[0]

    meta = get_night_window_metadata(
        con,
        city=sel_city,
        start_date=start_str,
        end_date=end_str,
        week_range=week_range,
        since_launch_only=since_launch_only,
        hour_band=sel_band,
    )
    fixed_night_cost = meta["total_night_store_cost"] if int(kpi["orders"]) > 0 or sel_band in ("All", "Night") else 0.0
    total_cm = float(kpi["var_cm"]) - float(fixed_night_cost)

    c1, c2, c3, c4, c5, c6, c7 = st.columns(7)
    c1.metric("Delivered Orders", f"{int(kpi['orders']):,}")
    c2.metric("Net GMV", f"₹{kpi['net_gmv']:,.0f}")
    c3.metric("Net Revenue", f"₹{kpi['net_rev']:,.0f}")
    c4.metric("Variable Margin", f"₹{kpi['var_cm']:,.0f}")
    c5.metric("Contribution Margin", f"₹{total_cm:,.0f}", delta=f"-₹{fixed_night_cost:,.0f} fixed" if fixed_night_cost > 0 else "No night fixed cost")
    c6.metric("AOV (GMV)", f"₹{kpi['aov']:,.2f}")
    c7.metric("Active Customers", f"{int(kpi['active_customers']):,}")

    city_df = con.execute(
        f"""
        SELECT d.city, COUNT(*) AS orders, ROUND(SUM(d.net_gmv), 2) AS net_gmv,
               ROUND(AVG(d.net_revenue - d.rider_cost - d.packaging_cost), 2) AS var_cm_per_order
        FROM delivered_orders d
        LEFT JOIN experiment_assignment e ON d.customer_id = e.customer_id
        WHERE {where_sql}
        GROUP BY d.city ORDER BY net_gmv DESC
        """
    ).df()
    band_df = con.execute(
        f"""
        SELECT d.hour_band, COUNT(*) AS orders, ROUND(SUM(d.net_gmv), 2) AS net_gmv,
               ROUND(AVG(d.gmv), 2) AS aov, ROUND(100.0 * AVG(d.is_on_time), 2) AS on_time_pct
        FROM delivered_orders d
        LEFT JOIN experiment_assignment e ON d.customer_id = e.customer_id
        WHERE {where_sql}
        GROUP BY d.hour_band
        """
    ).df()

    if int(kpi["orders"]) == 0:
        st.warning("No delivered orders match the selected filters.")
    else:
        col1, col2 = st.columns(2)
        with col1:
            fig = px.bar(city_df, x="city", y="net_gmv", color="var_cm_per_order",
                         color_continuous_scale="Teal", title="Net GMV & Variable Margin/Order by City")
            fig.update_layout(**PLOT_LAYOUT)
            st.plotly_chart(fig, use_container_width=True)

        with col2:
            fig2 = px.bar(band_df, x="hour_band", y="orders", color="hour_band",
                          color_discrete_map={"Night": "#38BDF8", "Day": "#2DD4BF"},
                          title="Night vs. Day Order Volume")
            fig2.update_layout(**PLOT_LAYOUT)
            st.plotly_chart(fig2, use_container_width=True)

        if not city_df.empty:
            top_city = city_df.iloc[0]
            st.markdown(
                f"<div class='insight-card'><b>Dynamic Insight:</b> In the selected slice, <b>{top_city['city']}</b> leads Net GMV at <b>₹{top_city['net_gmv']:,.0f}</b> across <b>{int(top_city['orders']):,}</b> orders (Variable Margin: ₹{top_city['var_cm_per_order']:.2f}/order; Total CM incl. night fixed cost: ₹{total_cm:,.0f}).</div>",
                unsafe_allow_html=True,
            )

        st.download_button(
            "⬇ Download Filtered City Summary (CSV)",
            data=city_df.to_csv(index=False).encode("utf-8"),
            file_name="zippto_filtered_city_summary.csv",
            mime="text/csv",
        )

    with st.expander("📋 The 12 Business Questions (Live from DuckDB)", expanded=False):
        st.dataframe(pd.DataFrame(get_twelve_questions(con)), use_container_width=True, hide_index=True)

    with st.expander("🧹 Data Quality Audit Report", expanded=False):
        st.dataframe(get_data_quality_report(con), use_container_width=True, hide_index=True)

# ==============================================================================
# PAGE 2: PROFITABILITY & UNIT ECONOMICS
# ==============================================================================
elif page == "2. Profitability & Unit Economics":
    st.title("Profitability & Unit Economics")
    st.caption("Full P&L waterfall: Net Revenue = 22% × (GMV − Discount) + Delivery Fee | Fixed Night Store Cost = ₹2,300/store/night")

    ue_df = get_unit_economics_by_band(
        con,
        where_sql=where_sql,
        city=sel_city,
        start_date=start_str,
        end_date=end_str,
        week_range=week_range,
        since_launch_only=since_launch_only,
        hour_band=sel_band,
    )
    meta = get_night_window_metadata(
        con,
        city=sel_city,
        start_date=start_str,
        end_date=end_str,
        week_range=week_range,
        since_launch_only=since_launch_only,
        hour_band=sel_band,
    )

    if ue_df.empty:
        st.warning("No delivered orders match the selected filters.")
    else:
        night_df = ue_df[ue_df["hour_band"] == "Night"]
        day_df = ue_df[ue_df["hour_band"] == "Day"]

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Day CM / Order", f"+₹{day_df.iloc[0]['cm_per_order']:.2f}" if not day_df.empty else "N/A")
        c2.metric("Night Var. Margin / Order", f"+₹{night_df.iloc[0]['var_cm_per_order']:.2f}" if not night_df.empty else "N/A")
        c3.metric(
            "Night Fixed Cost / Order",
            f"-₹{meta['total_night_store_cost'] / night_df.iloc[0]['orders']:.2f}" if not night_df.empty and night_df.iloc[0]['orders'] > 0 else "N/A",
        )
        c4.metric("Night Net CM / Order", f"₹{night_df.iloc[0]['cm_per_order']:.2f}" if not night_df.empty else "N/A")

        st.subheader("Band-Level Unit Economics (Filtered Slice)")
        st.dataframe(ue_df, use_container_width=True, hide_index=True)

        col1, col2 = st.columns(2)
        with col1:
            city_ue = get_city_night_economics(
                con,
                where_sql=where_sql,
                city=sel_city,
                start_date=start_str,
                end_date=end_str,
                week_range=week_range,
                since_launch_only=since_launch_only,
                hour_band=sel_band,
            )
            if not city_ue.empty:
                fig_c = px.bar(city_ue, x="city", y="cm_per_night_order", color="cm_per_night_order",
                               color_continuous_scale="RdYlGn", title="Night Contribution Margin / Order by City (₹)")
                fig_c.update_layout(**PLOT_LAYOUT)
                st.plotly_chart(fig_c, use_container_width=True)
            else:
                st.info("No Night store-night data for the current filter selection.")

        with col2:
            hr_ue = get_hourly_economics(con, where_sql)
            if not hr_ue.empty:
                fig_h = px.line(hr_ue, x="order_hour", y="var_cm_per_order", markers=True,
                                title="Variable Margin / Order by Hour of Day (IST)")
                fig_h.update_traces(line_color="#38BDF8")
                fig_h.update_layout(**PLOT_LAYOUT)
                st.plotly_chart(fig_h, use_container_width=True)

        st.subheader("City Break-Even & Store-Level Night Economics")
        if not city_ue.empty:
            st.dataframe(city_ue[["city", "night_stores", "night_orders", "breakeven_orders", "var_cm_per_order", "night_store_cost", "contribution_margin", "cm_per_night_order"]], use_container_width=True, hide_index=True)
        with st.expander("🏬 Store-Level Night Economics (Night-Enabled Stores)"):
            st.dataframe(
                get_store_economics(
                    con,
                    where_sql=where_sql,
                    city=sel_city,
                    start_date=start_str,
                    end_date=end_str,
                    week_range=week_range,
                    since_launch_only=since_launch_only,
                    hour_band=sel_band,
                ),
                use_container_width=True,
                hide_index=True,
            )

# ==============================================================================
# PAGE 3: CUSTOMER INTELLIGENCE
# ==============================================================================
elif page == "3. Customer Intelligence":
    st.title("Customer Intelligence")
    st.caption("Night-Active vs. Day-Only segments, order frequency, and retention")

    ci = get_customer_intelligence(con, where_sql)
    seg_df = ci["segments"]
    freq_df = ci["frequency"]

    if seg_df.empty and freq_df.empty:
        st.warning("No customer records match the selected filters.")
    else:
        col1, col2 = st.columns(2)
        with col1:
            if not seg_df.empty:
                fig_s = px.bar(seg_df, x="segment", y="avg_day_orders", color="segment",
                               color_discrete_map={"Night-Active": "#38BDF8", "Day-Only": "#2DD4BF"},
                               text="avg_day_orders", title="Do Night Users Order More During the Day?")
                fig_s.update_layout(**PLOT_LAYOUT)
                st.plotly_chart(fig_s, use_container_width=True)

        with col2:
            if not freq_df.empty:
                fig_f = px.bar(freq_df, x="frequency_bucket", y="customers", color="customers",
                               color_continuous_scale="Blues", title="Customer Order Frequency Distribution")
                fig_f.update_layout(**PLOT_LAYOUT)
                st.plotly_chart(fig_f, use_container_width=True)

        st.dataframe(seg_df, use_container_width=True, hide_index=True)

# ==============================================================================
# PAGE 4: A/B EXPERIMENT ANALYSIS
# ==============================================================================
elif page == "4. A/B Experiment Analysis":
    st.title("A/B Experiment Analysis: Free Delivery vs. Control")
    st.caption("Randomization unit: Customer | Welch's t-test with Welch-Satterthwaite degrees of freedom")

    exp = run_experiment_analysis(
        con,
        city=sel_city,
        start_date=start_str,
        end_date=end_str,
        week_range=week_range,
        since_launch_only=since_launch_only,
        experiment_group=sel_exp,
        hour_band=sel_band,
    )
    srm = exp["srm"]
    rec = get_dynamic_experiment_recommendation(exp)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Free Delivery Users", f"{srm['fd_n']:,}")
    c2.metric("Control Users", f"{srm['ctrl_n']:,}")
    c3.metric("SRM Check (p-value)", f"{srm['p_value']:.4f}", delta="Balanced" if srm["p_value"] > 0.05 else "Imbalanced")
    c4.metric("Dynamic Recommendation", rec["decision"])

    st.subheader("Customer-Level Inferential Metrics (Welch's t-test & 95% CI, n = Assigned Users)")
    st.dataframe(exp["summary"], use_container_width=True, hide_index=True)

    with st.expander("Descriptive Order-Level Averages (Not Independent Tests — Within-User Clustering Applies)"):
        if exp["descriptive_orders"].empty:
            st.info("No night orders match the current filter selection.")
        else:
            st.dataframe(exp["descriptive_orders"], use_container_width=True, hide_index=True)

    col1, col2 = st.columns(2)
    with col1:
        nov = exp["weekly_novelty"]
        if not nov.empty:
            fig_nov = px.bar(nov, x="week_num", y="lift_pct", color="lift_pct",
                             color_continuous_scale="Teal", title="Weekly Lift (%) — Novelty Decay")
            fig_nov.update_layout(**PLOT_LAYOUT)
            st.plotly_chart(fig_nov, use_container_width=True)
        else:
            st.info("Weekly lift requires both free_delivery and control orders in the selected slice.")

    with col2:
        city_exp = exp["city_breakdown"]
        if not city_exp.empty:
            fig_ce = px.bar(city_exp, x="City", y=["Orders Lift (%)", "Var Margin/User Lift (%)"],
                            barmode="group", title="City-Wise Experiment Impact (%)")
            fig_ce.update_layout(**PLOT_LAYOUT)
            st.plotly_chart(fig_ce, use_container_width=True)

    if not city_exp.empty:
        st.dataframe(city_exp, use_container_width=True, hide_index=True)
    st.markdown(
        f"<div class='insight-card'><b>Dynamic Decision Rationale:</b> {rec['rationale']}</div>",
        unsafe_allow_html=True,
    )

# ==============================================================================
# PAGE 5: OPERATIONS ANALYTICS
# ==============================================================================
elif page == "5. Operations Analytics":
    st.title("Operations Analytics & Demand Forecast")
    st.caption("Hourly order load, rider cost efficiency, on-time %, and 4-week night demand forecast")

    hr_df = get_hourly_economics(con, where_sql)
    if hr_df.empty:
        st.warning("No operational records match the selected filters.")
    else:
        col1, col2 = st.columns(2)
        with col1:
            fig_o = px.bar(hr_df, x="order_hour", y="orders", color="hour_band",
                           color_discrete_map={"Night": "#38BDF8", "Day": "#2DD4BF"},
                           title="Delivered Orders by Hour (IST)")
            fig_o.update_layout(**PLOT_LAYOUT)
            st.plotly_chart(fig_o, use_container_width=True)

        with col2:
            fig_otp = px.line(hr_df, x="order_hour", y="on_time_pct", markers=True,
                              title="On-Time Delivery % by Hour (IST)")
            fig_otp.update_traces(line_color="#2DD4BF")
            fig_otp.update_layout(**PLOT_LAYOUT)
            st.plotly_chart(fig_otp, use_container_width=True)

    fc_df = get_night_demand_forecast(con, city=sel_city, experiment_group=sel_exp)
    fc_scope = f"City: {sel_city} | Group: {sel_exp}" if (sel_city != "All" or sel_exp != "All") else "Company-Wide (All Cities)"
    if fc_df.empty:
        st.info(f"Not enough night order weeks to forecast for {fc_scope}.")
    else:
        fig_fc = px.line(fc_df, x="week_num", y="orders", color="type", markers=True,
                         title=f"4-Week Night Demand Forecast (Weeks 17–20) — {fc_scope}")
        fig_fc.update_layout(**PLOT_LAYOUT)
        st.plotly_chart(fig_fc, use_container_width=True)

# ==============================================================================
# PAGE 6: GENAI BUSINESS ANALYST
# ==============================================================================
elif page == "6. GenAI Business Analyst":
    st.title("🤖 GenAI Business Analyst")
    st.caption(
        f"Active Scope — City: {sel_city} | Band: {sel_band} | Experiment: {sel_exp} | Weeks: {week_range[0]}–{week_range[1]}"
    )

    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    sample_qs = [
        "Which city is losing the most money during night hours?",
        "Is free delivery actually profitable?",
        "Which hour has the highest contribution margin?",
        "What happens if rider costs increase by 10%?",
        "Why is Hyderabad performing differently from Patna?",
    ]
    st.write("**Quick Questions:**")
    cols = st.columns(len(sample_qs))
    selected_q = None
    for idx, q in enumerate(sample_qs):
        if cols[idx].button(q, key=f"sq_{idx}", use_container_width=True):
            selected_q = q

    user_q = st.chat_input("Ask a business question about Zippto Night Owl...")
    query_to_run = selected_q or user_q

    if query_to_run:
        res = ask_business_analyst(
            con,
            query_to_run,
            history=st.session_state.chat_history,
            filter_context=filter_context,
        )
        st.session_state.chat_history.append({"q": query_to_run, "res": res})

    for item in reversed(st.session_state.chat_history):
        res = item["res"]
        with st.container():
            st.markdown(f"#### ❓ {item['q']}")
            if res.get("is_live_llm"):
                st.success(f"Engine: **{res['mode']}** | {res.get('scope', '')}")
            else:
                st.info(f"Engine: **{res['mode']}** | {res.get('scope', '')}")
            st.markdown(res["answer"])
            if res.get("sql"):
                with st.expander("🔍 Supporting SQL / Methodology"):
                    st.code(res["sql"], language="sql")
            df = res.get("data")
            if isinstance(df, pd.DataFrame) and not df.empty:
                st.dataframe(df, use_container_width=True, hide_index=True)
                if res.get("chart_type") == "bar" and len(df.columns) >= 2:
                    fig = px.bar(df, x=df.columns[0], y=df.columns[-1])
                    fig.update_layout(**PLOT_LAYOUT)
                    st.plotly_chart(fig, use_container_width=True)
                elif res.get("chart_type") == "line" and len(df.columns) >= 2:
                    fig = px.line(df, x=df.columns[0], y=df.columns[-1], markers=True)
                    fig.update_layout(**PLOT_LAYOUT)
                    st.plotly_chart(fig, use_container_width=True)
            st.divider()
