"""Zippto Night Owl – GenAI Analytics Platform (7-Page SaaS Dashboard)."""

import sys
from pathlib import Path
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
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

# Consistent Dark Navy Design System (Color-Blind-Safe Palette: Night #38BDF8, Day #2DD4BF)
st.markdown(
    """
    <style>
    html, body, [class*="css"] {
        font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    }
    .stApp { background-color: #0B1120; color: #F8FAFC; }
    div[data-testid="stMetric"] {
        background: linear-gradient(145deg, #111827, #162033);
        border: 1px solid #1E293B;
        border-radius: 12px;
        padding: 14px 16px;
        box-shadow: 0 4px 14px rgba(0,0,0,0.25);
    }
    div[data-testid="stMetricLabel"] { color: #94A3B8; font-size: 0.82rem; font-weight: 500; }
    div[data-testid="stMetricValue"] { color: #F8FAFC; font-weight: 700; font-size: 1.45rem; }
    .filter-chips {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin: 6px 0 16px 0;
    }
    .chip {
        background: #1E293B;
        color: #E2E8F0;
        border: 1px solid #334155;
        border-radius: 999px;
        padding: 4px 12px;
        font-size: 0.78rem;
        font-weight: 500;
    }
    .insight-card {
        background-color: #111827;
        border-left: 4px solid #38BDF8;
        border-radius: 8px;
        padding: 14px 18px;
        margin: 10px 0;
        border-top: 1px solid #1E293B;
        border-right: 1px solid #1E293B;
        border-bottom: 1px solid #1E293B;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

PLOT_LAYOUT = dict(
    template="plotly_dark",
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(17,24,39,0.55)",
    font=dict(family="Inter, sans-serif", color="#E2E8F0"),
    xaxis=dict(gridcolor="rgba(148,163,184,0.12)"),
    yaxis=dict(gridcolor="rgba(148,163,184,0.12)"),
    margin=dict(l=16, r=16, t=44, b=16),
)
COLOR_MAP = {"Night": "#38BDF8", "Day": "#2DD4BF", "Actual": "#38BDF8", "Forecast": "#F59E0B"}


@st.cache_resource
def init_db():
    return get_connection(read_only=True)


con = init_db()


@st.cache_data(ttl=600)
def cached_overview_kpis(where_sql: str, city_key: tuple[str, ...], week_range: tuple[int, int], since_launch_only: bool, hour_band: str):
    kpi = con.execute(
        f"""
        WITH cust_rep AS (
            SELECT d.customer_id, COUNT(*) AS cnt
            FROM delivered_orders d
            LEFT JOIN experiment_assignment e ON d.customer_id = e.customer_id
            WHERE {where_sql}
            GROUP BY d.customer_id
        )
        SELECT
            (SELECT COUNT(*) FROM delivered_orders d LEFT JOIN experiment_assignment e ON d.customer_id = e.customer_id WHERE {where_sql}) AS orders,
            (SELECT COALESCE(SUM(d.net_gmv), 0) FROM delivered_orders d LEFT JOIN experiment_assignment e ON d.customer_id = e.customer_id WHERE {where_sql}) AS net_gmv,
            (SELECT COALESCE(AVG(d.gmv), 0) FROM delivered_orders d LEFT JOIN experiment_assignment e ON d.customer_id = e.customer_id WHERE {where_sql}) AS aov,
            (SELECT COALESCE(SUM(d.net_revenue - d.rider_cost - d.packaging_cost), 0) FROM delivered_orders d LEFT JOIN experiment_assignment e ON d.customer_id = e.customer_id WHERE {where_sql}) AS var_cm,
            (SELECT COALESCE(100.0 * AVG(d.is_on_time), 0) FROM delivered_orders d LEFT JOIN experiment_assignment e ON d.customer_id = e.customer_id WHERE {where_sql}) AS on_time_pct,
            (SELECT COALESCE(100.0 * SUM(CASE WHEN cnt >= 2 THEN 1 ELSE 0 END) / NULLIF(COUNT(*), 0), 0) FROM cust_rep) AS repeat_rate
        """
    ).df().iloc[0].to_dict()

    meta = get_night_window_metadata(
        con,
        city=list(city_key),
        week_range=week_range,
        since_launch_only=since_launch_only,
        hour_band=hour_band,
    )
    fixed_cost = meta["total_night_store_cost"] if (kpi["orders"] > 0 or hour_band in ("All", "Both", "Night")) else 0.0
    total_cm = float(kpi["var_cm"]) - float(fixed_cost)
    kpi["fixed_night_cost"] = fixed_cost
    kpi["total_cm"] = total_cm
    kpi["cm_per_order"] = (total_cm / kpi["orders"]) if kpi["orders"] > 0 else 0.0
    return kpi


@st.cache_data(ttl=600)
def cached_baseline_kpis():
    return cached_overview_kpis("d.since_launch = TRUE", ("Bengaluru", "Gurugram", "Hyderabad", "Mumbai"), (9, 16), True, "All")


# Sidebar Navigation & Global Filters
st.sidebar.title("🦉 Zippto Night Owl")
st.sidebar.caption("India AI Open 2026 · Data Analyst (Gen AI)")

page = st.sidebar.radio(
    "Navigation",
    [
        "1. Overview",
        "2. Unit Economics",
        "3. Experiment",
        "4. Customers",
        "5. Operations",
        "6. Night Demand Forecast",
        "7. Ask the Data",
    ],
)

st.sidebar.divider()
st.sidebar.subheader("Global Filters")

if st.sidebar.button("↺ Reset Filters", use_container_width=True):
    st.session_state.clear()
    st.rerun()

all_cities = ["Bengaluru", "Gurugram", "Hyderabad", "Mumbai"]
sel_cities = st.sidebar.multiselect("City", all_cities, default=all_cities, key="f_cities")
sel_band = st.sidebar.selectbox("Hour Band (Night = 00:00–03:59 IST)", ["Both", "Night", "Day"], key="f_band")
sel_exp = st.sidebar.selectbox("Experiment Group", ["Both", "free_delivery", "control"], key="f_exp")
week_range = st.sidebar.slider("Week Range (Launch = Week 9)", 1, 16, (9, 16), key="f_week")
since_launch_only = st.sidebar.checkbox("Since Launch Only (Week 9+)", value=True, key="f_launch")

band_param = "All" if sel_band == "Both" else sel_band
exp_param = "All" if sel_exp == "Both" else sel_exp
city_param = sel_cities if sel_cities else all_cities

filter_parts = build_filter_clauses(
    city=city_param,
    hour_band=band_param,
    experiment_group=exp_param,
    since_launch_only=since_launch_only,
    week_range=week_range,
)
where_sql = filter_parts["combined_where"]

filter_context = {
    "city": city_param,
    "hour_band": band_param,
    "experiment_group": exp_param,
    "since_launch_only": since_launch_only,
    "week_range": week_range,
}


def render_filter_chips():
    city_lbl = "All Cities" if len(city_param) == len(all_cities) else ", ".join(city_param)
    launch_lbl = "Since Launch (W9+)" if since_launch_only else "All 16 Weeks"
    st.markdown(
        f"""
        <div class="filter-chips">
            <span class="chip">📍 {city_lbl}</span>
            <span class="chip">🕒 Band: {sel_band}</span>
            <span class="chip">🧪 Group: {sel_exp}</span>
            <span class="chip">📅 Weeks {week_range[0]}–{week_range[1]} ({launch_lbl})</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


# ==============================================================================
# PAGE 1: OVERVIEW
# ==============================================================================
if page == "1. Overview":
    st.title("Night orders lose ₹24.36 each after the fixed store cost")
    st.caption("Executive Overview · Baseline comparison against post-launch company totals (Weeks 9–16)")
    render_filter_chips()

    kpi = cached_overview_kpis(where_sql, tuple(city_param), week_range, since_launch_only, band_param)
    base = cached_baseline_kpis()

    c1, c2, c3, c4, c5, c6 = st.columns(6)
    c1.metric("Delivered Orders", f"{int(kpi['orders']):,}", f"{int(kpi['orders'] - base['orders']):+,} vs base")
    c2.metric("Net GMV", f"₹{kpi['net_gmv']:,.0f}", f"₹{kpi['net_gmv'] - base['net_gmv']:+,.0f} vs base")
    c3.metric("AOV (GMV)", f"₹{kpi['aov']:,.2f}", f"₹{kpi['aov'] - base['aov']:+.2f} vs base")
    c4.metric("Margin / Order", f"₹{kpi['cm_per_order']:,.2f}", f"₹{kpi['cm_per_order'] - base['cm_per_order']:+.2f} vs base")
    c5.metric("Repeat Rate", f"{kpi['repeat_rate']:.2f}%", f"{kpi['repeat_rate'] - base['repeat_rate']:+.2f}% vs base")
    c6.metric("On-Time %", f"{kpi['on_time_pct']:.2f}%", f"{kpi['on_time_pct'] - base['on_time_pct']:+.2f}% vs base")

    if int(kpi["orders"]) == 0:
        st.warning("No delivered orders match the selected filters.")
    else:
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
            SELECT d.hour_band, COUNT(*) AS orders, ROUND(SUM(d.net_gmv), 2) AS net_gmv
            FROM delivered_orders d
            LEFT JOIN experiment_assignment e ON d.customer_id = e.customer_id
            WHERE {where_sql}
            GROUP BY d.hour_band
            """
        ).df()

        col1, col2 = st.columns(2)
        with col1:
            fig = px.bar(city_df, x="city", y="net_gmv", color="var_cm_per_order",
                         color_continuous_scale="Teal", title="Net GMV & Variable Margin/Order by City")
            fig.update_layout(**PLOT_LAYOUT)
            st.plotly_chart(fig, use_container_width=True)
        with col2:
            fig2 = px.bar(band_df, x="hour_band", y="orders", color="hour_band",
                          color_discrete_map=COLOR_MAP, title="Night vs. Day Order Volume")
            fig2.update_layout(**PLOT_LAYOUT)
            st.plotly_chart(fig2, use_container_width=True)

        # City Drill-Down Panel
        st.subheader("🔍 City Drill-Down Panel")
        drill_city = st.selectbox("Select a city to inspect weekly trend, store-level P&L, and hourly margin:", city_df["city"].tolist())
        d_clauses = build_filter_clauses(
            city=[drill_city], hour_band=band_param, experiment_group=exp_param,
            since_launch_only=since_launch_only, week_range=week_range,
        )["combined_where"]
        dc1, dc2 = st.columns(2)
        with dc1:
            wk_city = con.execute(
                f"SELECT d.week_num, d.hour_band, COUNT(*) AS orders FROM delivered_orders d LEFT JOIN experiment_assignment e ON d.customer_id = e.customer_id WHERE {d_clauses} GROUP BY 1, 2 ORDER BY 1"
            ).df()
            fig_w = px.line(wk_city, x="week_num", y="orders", color="hour_band", color_discrete_map=COLOR_MAP, markers=True, title=f"{drill_city}: Weekly Order Trend")
            fig_w.update_layout(**PLOT_LAYOUT)
            st.plotly_chart(fig_w, use_container_width=True)
        with dc2:
            hr_city = get_hourly_economics(con, d_clauses)
            fig_hc = px.line(hr_city, x="order_hour", y="var_cm_per_order", markers=True, title=f"{drill_city}: Hourly Variable Margin/Order (₹)")
            fig_hc.update_traces(line_color="#38BDF8")
            fig_hc.update_layout(**PLOT_LAYOUT)
            st.plotly_chart(fig_hc, use_container_width=True)

        st.dataframe(
            get_store_economics(con, where_sql=d_clauses, city=[drill_city], week_range=week_range, since_launch_only=since_launch_only, hour_band=band_param),
            use_container_width=True, hide_index=True,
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
# PAGE 2: UNIT ECONOMICS
# ==============================================================================
elif page == "2. Unit Economics":
    st.title("Variable margin is +₹45.87/order at night, but ₹2,300/store/night fixed overhead sinks net contribution")
    st.caption("Full GMV → Net GMV → Net Revenue → Variable Margin → Fixed Store Cost → Contribution Margin build-up")
    render_filter_chips()

    ue_df = get_unit_economics_by_band(
        con, where_sql=where_sql, city=city_param, week_range=week_range,
        since_launch_only=since_launch_only, hour_band=band_param,
    )
    if ue_df.empty:
        st.warning("No delivered orders match the selected filters.")
    else:
        night_df = ue_df[ue_df["hour_band"] == "Night"]
        day_df = ue_df[ue_df["hour_band"] == "Day"]

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Day CM / Order", f"+₹{day_df.iloc[0]['cm_per_order']:.2f}" if not day_df.empty else "N/A")
        c2.metric("Night Var. Margin / Order", f"+₹{night_df.iloc[0]['var_cm_per_order']:.2f}" if not night_df.empty else "N/A")
        c3.metric("Night Fixed Cost / Order", f"-₹{night_df.iloc[0]['night_store_cost_per_order']:.2f}" if not night_df.empty else "N/A")
        c4.metric("Night Net CM / Order", f"₹{night_df.iloc[0]['cm_per_order']:.2f}" if not night_df.empty else "N/A")

        st.subheader("Step-by-Step Unit Economics Waterfall")
        st.dataframe(ue_df, use_container_width=True, hide_index=True)

        city_ue = get_city_night_economics(
            con, where_sql=where_sql, city=city_param, week_range=week_range,
            since_launch_only=since_launch_only, hour_band=band_param,
        )
        col1, col2 = st.columns(2)
        with col1:
            if not city_ue.empty:
                fig_c = px.bar(city_ue, x="city", y="cm_per_night_order", color="cm_per_night_order",
                               color_continuous_scale="RdYlGn", title="Night Contribution Margin / Order by City (₹)")
                fig_c.update_layout(**PLOT_LAYOUT)
                st.plotly_chart(fig_c, use_container_width=True)
        with col2:
            hr_ue = get_hourly_economics(con, where_sql)
            if not hr_ue.empty:
                fig_h = px.line(hr_ue, x="order_hour", y="var_cm_per_order", markers=True,
                                title="Variable Margin / Order by Hour of Day (IST)")
                fig_h.update_traces(line_color="#38BDF8")
                fig_h.update_layout(**PLOT_LAYOUT)
                st.plotly_chart(fig_h, use_container_width=True)

        if not city_ue.empty:
            st.subheader("City Break-Even Levers (Fee, Cart Threshold, or Orders/Store-Night)")
            st.dataframe(
                city_ue[[
                    "city", "night_orders", "var_cm_per_order", "night_store_cost_per_order",
                    "cm_per_night_order", "actual_orders_per_store_night",
                    "breakeven_orders_per_store_night", "breakeven_extra_fee_per_order", "breakeven_cart_gmv",
                ]],
                use_container_width=True, hide_index=True,
            )

# ==============================================================================
# PAGE 3: EXPERIMENT
# ==============================================================================
elif page == "3. Experiment":
    st.title("Free delivery lifted orders +14.85% initially, then decayed to -0.03% by Week 16 while destroying -₹12.73/user")
    st.caption("Customer-Level Inference (Welch's t-test) · Pre-Period Placebo Check · Weekly Novelty Decay")
    render_filter_chips()

    exp = run_experiment_analysis(
        con, city=city_param, week_range=week_range,
        since_launch_only=since_launch_only, experiment_group=exp_param, hour_band=band_param,
    )
    srm = exp["srm"]
    placebo = exp["placebo"]
    decay = exp["decay_test"]
    rec = get_dynamic_experiment_recommendation(exp)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Assigned Users (FD / Ctrl)", f"{srm['fd_n']:,} / {srm['ctrl_n']:,}")
    c2.metric("SRM Check (p-value)", f"{srm['p_value']:.4f}", delta="Balanced" if srm["p_value"] > 0.05 else "Imbalanced")
    c3.metric("Placebo W1–W8 (p-value)", f"{placebo['p-value']:.4f}", delta=f"{placebo['Rel Lift (%)']:+.2f}% diff")
    c4.metric("Recommendation", rec["decision"])

    st.subheader("Customer-Level Inferential Metrics (Includes Zero-Order Users)")
    st.dataframe(exp["summary"], use_container_width=True, hide_index=True)

    col1, col2 = st.columns(2)
    with col1:
        nov = exp["weekly_novelty"]
        if not nov.empty:
            fig_nov = go.Figure()
            fig_nov.add_trace(go.Bar(
                x=nov["week_num"], y=nov["lift_pct"],
                error_y=dict(
                    type="data",
                    symmetric=False,
                    array=nov["ci_high_pct"] - nov["lift_pct"],
                    arrayminus=nov["lift_pct"] - nov["ci_low_pct"],
                ),
                marker_color="#38BDF8",
                name="Weekly Lift (%)",
            ))
            fig_nov.update_layout(**PLOT_LAYOUT, title=f"Weekly Lift (%) ± 95% CI (Slope: {decay['slope_pct_per_week']:+.2f}%/wk, p={decay['p_value']:.4f})")
            st.plotly_chart(fig_nov, use_container_width=True)
    with col2:
        city_exp = exp["city_breakdown"]
        if not city_exp.empty:
            fig_ce = px.bar(city_exp, x="City", y=["Orders Lift (%)", "Var Margin/User Lift (%)"],
                            barmode="group", title="City-Wise Experiment Impact (%)")
            fig_ce.update_layout(**PLOT_LAYOUT)
            st.plotly_chart(fig_ce, use_container_width=True)

    st.markdown(f"<div class='insight-card'><b>Dynamic Decision Rationale:</b> {rec['rationale']}</div>", unsafe_allow_html=True)

# ==============================================================================
# PAGE 4: CUSTOMERS
# ==============================================================================
elif page == "4. Customers":
    st.title("Do night users order more during the day? (Selection-bias check)")
    st.caption("Comparing daytime order frequency between Night-Active and Day-Only customers")
    render_filter_chips()

    ci = get_customer_intelligence(con, where_sql)
    seg_df = ci["segments"]
    freq_df = ci["frequency"]
    t_res = ci["day_orders_test"]

    if seg_df.empty:
        st.warning("No customer records match the selected filters.")
    else:
        c1, c2, c3 = st.columns(3)
        c1.metric("Night-Active Avg Day Orders", f"{t_res['Free Delivery']:.2f}")
        c2.metric("Day-Only Avg Day Orders", f"{t_res['Control']:.2f}")
        c3.metric("Difference (p-value)", f"{t_res['Abs Lift']:+.2f} orders", delta=f"p={t_res['p-value']:.2e}")

        col1, col2 = st.columns(2)
        with col1:
            fig_s = px.bar(seg_df, x="segment", y="avg_day_orders", color="segment",
                           color_discrete_map={"Night-Active": "#38BDF8", "Day-Only": "#2DD4BF"},
                           text="avg_day_orders", title="Avg Day Orders per Customer")
            fig_s.update_layout(**PLOT_LAYOUT)
            st.plotly_chart(fig_s, use_container_width=True)
        with col2:
            fig_f = px.bar(freq_df, x="frequency_bucket", y="customers", color="customers",
                           color_continuous_scale="Blues", title="Order Frequency Distribution")
            fig_f.update_layout(**PLOT_LAYOUT)
            st.plotly_chart(fig_f, use_container_width=True)

        st.markdown(
            f"<div class='insight-card'><b>Selection Bias Note:</b> Night-active users placed <b>{t_res['Free Delivery']:.2f}</b> day orders vs. <b>{t_res['Control']:.2f}</b> for day-only users (95% CI [{t_res['95% CI Low']:+.2f}, {t_res['95% CI High']:+.2f}], p={t_res['p-value']:.2e}). Because night users self-select and may differ on tenure, geography, or income, this is an observational association—not proof of a causal halo effect.</div>",
            unsafe_allow_html=True,
        )

# ==============================================================================
# PAGE 5: OPERATIONS
# ==============================================================================
elif page == "5. Operations":
    st.title("Night deliveries hit 80.31% on-time vs 66.58% during the day, despite higher rider costs")
    st.caption("Hourly order load, rider cost per order, and on-time SLA performance")
    render_filter_chips()

    hr_df = get_hourly_economics(con, where_sql)
    if hr_df.empty:
        st.warning("No operational records match the selected filters.")
    else:
        col1, col2 = st.columns(2)
        with col1:
            fig_o = px.bar(hr_df, x="order_hour", y="orders", color="hour_band",
                           color_discrete_map=COLOR_MAP, title="Delivered Orders by Hour (IST)")
            fig_o.update_layout(**PLOT_LAYOUT)
            st.plotly_chart(fig_o, use_container_width=True)
        with col2:
            fig_otp = px.line(hr_df, x="order_hour", y="on_time_pct", markers=True,
                              title="On-Time Delivery % by Hour (IST)")
            fig_otp.update_traces(line_color="#2DD4BF")
            fig_otp.update_layout(**PLOT_LAYOUT)
            st.plotly_chart(fig_otp, use_container_width=True)

        fig_rc = px.bar(hr_df, x="order_hour", y="avg_rider_cost", color="hour_band",
                        color_discrete_map=COLOR_MAP, title="Rider Cost per Order by Hour (₹)")
        fig_rc.update_layout(**PLOT_LAYOUT)
        st.plotly_chart(fig_rc, use_container_width=True)

# ==============================================================================
# PAGE 6: NIGHT DEMAND FORECAST
# ==============================================================================
elif page == "6. Night Demand Forecast":
    st.title("4-week post-launch night demand forecast (Weeks 17–20) with 95% prediction intervals")
    st.caption("Linear trend model fit on post-launch weekly night orders (Weeks 9–16)")
    render_filter_chips()

    fc_df = get_night_demand_forecast(con, city=city_param, experiment_group=exp_param)
    if fc_df.empty or len(fc_df) < 3:
        st.warning("Not enough weekly night observations to generate a forecast for this selection.")
    else:
        fig_fc = go.Figure()
        act = fc_df[fc_df["type"] == "Actual"]
        fut = fc_df[fc_df["type"] == "Forecast"]
        fig_fc.add_trace(go.Scatter(x=act["week_num"], y=act["orders"], mode="lines+markers", name="Actual", line=dict(color="#38BDF8", width=3)))
        fig_fc.add_trace(go.Scatter(x=fut["week_num"], y=fut["orders"], mode="lines+markers", name="Forecast", line=dict(color="#F59E0B", width=3, dash="dash")))
        fig_fc.add_trace(go.Scatter(
            x=pd.concat([fut["week_num"], fut["week_num"][::-1]]),
            y=pd.concat([fut["pi_high"], fut["pi_low"][::-1]]),
            fill="toself", fillcolor="rgba(245,158,11,0.18)", line=dict(color="rgba(255,255,255,0)"),
            name="95% Prediction Interval",
        ))
        fig_fc.update_layout(**PLOT_LAYOUT, title="Weekly Night Orders: Actual (W9–W16) & Forecast (W17–W20)")
        st.plotly_chart(fig_fc, use_container_width=True)
        st.dataframe(fc_df, use_container_width=True, hide_index=True)
        st.markdown(
            "<div class='insight-card'><b>Method & Limitations:</b> Uses OLS linear trend with Student-t 95% prediction intervals over the 8 post-launch weeks. Assumes no seasonal holidays beyond weekly cadence and does not isolate the decaying free-delivery experiment shock.</div>",
            unsafe_allow_html=True,
        )

# ==============================================================================
# PAGE 7: ASK THE DATA
# ==============================================================================
elif page == "7. Ask the Data":
    st.title("Ask natural-language questions backed by AST-validated read-only SQL")
    st.caption("GenAI Business Analyst · Approved DuckDB Tables Only · Clearly Labelled Live vs. Fallback Mode")
    render_filter_chips()

    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    sample_qs = [
        "Which city is losing the most money during night hours?",
        "Is free delivery actually profitable?",
        "Which hour has the highest contribution margin?",
        "What happens if rider costs increase by 10%?",
        "Why is Hyderabad performing differently from Patna?",
    ]
    cols = st.columns(len(sample_qs))
    selected_q = None
    for idx, q in enumerate(sample_qs):
        if cols[idx].button(q, key=f"sq_{idx}", use_container_width=True):
            selected_q = q

    user_q = st.chat_input("Ask a business question about Zippto Night Owl...")
    query_to_run = selected_q or user_q

    if query_to_run:
        res = ask_business_analyst(
            con, query_to_run, history=st.session_state.chat_history, filter_context=filter_context,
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
            st.divider()
