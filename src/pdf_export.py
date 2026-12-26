"""One-page CFO Decision Memo PDF generator using live DuckDB calculations."""

import duckdb
from fpdf import FPDF

from src.experiment import run_experiment_analysis
from src.metrics import get_city_night_economics, get_unit_economics_by_band


def generate_cfo_memo_pdf(con: duckdb.DuckDBPyConnection) -> bytes:
    """Generate a 1-page CFO Decision Memo PDF from live DuckDB data."""
    ue = get_unit_economics_by_band(con).set_index("hour_band")
    city_ue = get_city_night_economics(con).set_index("city")
    exp = run_experiment_analysis(con)
    s = exp["summary"].set_index("Metric")
    nov = exp["weekly_novelty"]

    night_var = float(ue.loc["Night", "var_cm_per_order"])
    night_cm = float(ue.loc["Night", "cm_per_order"])
    day_cm = float(ue.loc["Day", "cm_per_order"])
    night_fixed = float(ue.loc["Night", "night_store_cost"])
    night_orders = int(ue.loc["Night", "orders"])

    blr = city_ue.loc["Bengaluru"]
    mum = city_ue.loc["Mumbai"]
    gur = city_ue.loc["Gurugram"]
    hyd = city_ue.loc["Hyderabad"]

    ord_lift = float(s.loc["Night Orders / Assigned User", "Rel Lift (%)"])
    cm_fd = float(s.loc["Night Contribution Margin / Assigned User (₹)", "Free Delivery"])
    cm_ctrl = float(s.loc["Night Contribution Margin / Assigned User (₹)", "Control"])
    cm_p = float(s.loc["Night Contribution Margin / Assigned User (₹)", "p-value"])
    w9_lift = float(nov.iloc[0]["lift_pct"])
    w16_lift = float(nov.iloc[-1]["lift_pct"])

    pdf = FPDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=12)

    pdf.set_font("Helvetica", "B", 15)
    pdf.cell(0, 8, "ZIPPTO NIGHT OWL - CFO DECISION MEMO", ln=True)
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(90, 90, 90)
    pdf.cell(0, 5, "To: Chief Financial Officer, Zippto | From: Data Analytics | Scope: Weeks 9-16 (56 Operating Nights)", ln=True)
    pdf.ln(3)

    pdf.set_text_color(0, 0, 0)
    pdf.set_font("Helvetica", "B", 11)
    pdf.multi_cell(
        0, 5.5,
        f"DECISION: End the blanket free-delivery experiment immediately. Keep Night Owl open ONLY in "
        f"Bengaluru (Rs.{blr['breakeven_extra_fee_per_order']:.2f}+ fee or Rs.{blr['breakeven_cart_gmv']:.0f}+ cart) and "
        f"Mumbai (Rs.{mum['breakeven_extra_fee_per_order']:.2f}+ fee or Rs.{mum['breakeven_cart_gmv']:.0f}+ cart), "
        f"and pause Hyderabad and Gurugram until order density doubles or stores consolidate."
    )
    pdf.ln(3)

    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(0, 6, "THREE PIECES OF EVIDENCE", ln=True)
    pdf.set_font("Helvetica", "", 9.5)
    bullets = [
        (
            f"1. Night orders are variable-margin positive (+Rs.{night_var:.2f}/order) but net-contribution negative "
            f"(Rs.{night_cm:.2f}/order vs Day +Rs.{day_cm:.2f}/order): Across {night_orders:,} night orders, "
            f"Rs.{night_fixed:,.0f} in fixed night-store costs (16 stores x 56 nights x Rs.2,300) creates a net loss."
        ),
        (
            f"2. City divergence & break-even: Bengaluru (Rs.{blr['cm_per_night_order']:.2f}/order; "
            f"{blr['actual_orders_per_store_night']:.1f} vs {blr['breakeven_orders_per_store_night']:.1f} break-even) and "
            f"Mumbai (Rs.{mum['cm_per_night_order']:.2f}/order) are near break-even, while Hyderabad "
            f"(Rs.{hyd['cm_per_night_order']:.2f}/order) and Gurugram (Rs.{gur['cm_per_night_order']:.2f}/order) require >2x volume."
        ),
        (
            f"3. Free delivery destroys contribution margin (p={cm_p:.2e}): Orders/user rose +{ord_lift:.2f}% overall, "
            f"but weekly lift decayed from +{w9_lift:.2f}% (W9) to {w16_lift:+.2f}% (W16), while Contribution Margin/User "
            f"worsened from Rs.{cm_ctrl:.2f} to Rs.{cm_fd:.2f}."
        ),
    ]
    for b in bullets:
        pdf.multi_cell(0, 5, b)
        pdf.ln(1.5)

    pdf.ln(1)
    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(0, 6, "KEY RISKS, ASSUMPTIONS & NEXT EXPERIMENTS", ln=True)
    pdf.set_font("Helvetica", "", 9.5)
    pdf.multi_cell(
        0, 5,
        "- Risks: Short-term repeat churn after removing free delivery; competitor subsidies in Hyderabad/Gurugram; "
        "demand elasticity uncertainty; experiment novelty bias; fixed-cost allocation across all 56 operating nights.\n"
        "- Next Experiment: Run a 4-week threshold test in Bengaluru/Mumbai (Rs.499+ / Rs.529+ free-delivery cart minimum) "
        "measuring customer-level net contribution margin."
    )

    return bytes(pdf.output())
