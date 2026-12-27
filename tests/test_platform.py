"""Comprehensive pytest suite for Zippto Night Owl analytical platform."""

import sys
from pathlib import Path
import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.database import get_connection, DATA_DIR
from src.cleaning import build_clean_database, get_data_quality_report
from src.filters import build_filter_clauses
from src.metrics import (
    get_unit_economics_by_band,
    get_city_night_economics,
    get_night_window_metadata,
    get_store_economics,
    get_hourly_economics,
    get_weekday_economics,
    get_rider_cost_sensitivity,
    get_store_cost_sensitivity,
    simulate_breakeven_scenario,
)
from src.analytics import (
    get_twelve_questions,
    get_customer_intelligence,
    get_night_demand_forecast,
    get_forecast_evaluation,
    get_forecast_operational_impact,
    get_daily_night_forecast,
    get_city_night_forecasts,
)
from src.experiment import run_experiment_analysis, get_dynamic_experiment_recommendation, _welch_df, _welch_row
from src.pdf_export import generate_cfo_memo_pdf
from genai.query_tools import validate_readonly_sql, run_safe_sql, simulate_rider_cost_impact
from genai.assistant import ask_business_analyst, get_openai_config


@pytest.fixture(scope="module")
def db_con():
    con = get_connection(read_only=True)
    yield con
    con.close()


def test_fresh_duckdb_build(tmp_path):
    """Test 9: Fresh DuckDB build from raw CSV/JSON files."""
    if not (DATA_DIR / "orders.csv").exists():
        pytest.skip("Raw CSVs not present")
    tmp_db = tmp_path / "fresh_test.duckdb"
    summary = build_clean_database(data_dir=DATA_DIR, db_path=tmp_db)
    assert summary["valid_delivered_orders"] == 316981
    assert summary["test_orders_removed"] == 917
    assert summary["duplicate_non_test_removed"] == 3685


def test_delivered_orders_and_12_questions(db_con):
    assert db_con.execute("SELECT COUNT(*) FROM delivered_orders").fetchone()[0] == 316981
    qs = get_twelve_questions(db_con)
    assert len(qs) == 12
    assert qs[0]["Answer"] == "316,981"
    for row in qs:
        assert row["Query used"]
        res = db_con.execute(row["Query used"]).fetchall()
        assert len(res) > 0 and res[0][0] is not None
    dq = get_data_quality_report(db_con)
    assert len(dq) == 8
    assert list(dq.columns) == ["Issue", "Rows affected", "Fix", "Before", "After"]


def test_unit_economics_and_week_date_cost_sync(db_con):
    ue = get_unit_economics_by_band(db_con).set_index("hour_band")
    assert round(ue.loc["Day", "cm_per_order"], 2) == 94.88
    assert round(ue.loc["Night", "cm_per_order"], 2) == -24.36

    # Weeks 9-12 -> 28 nights; Weeks 13-16 -> 28 nights
    m_9_12 = get_night_window_metadata(db_con, week_range=(9, 12))
    m_13_16 = get_night_window_metadata(db_con, week_range=(13, 16))
    assert m_9_12["num_nights"] == 28
    assert m_13_16["num_nights"] == 28
    assert m_9_12["total_night_store_cost"] == 28 * 16 * 2300.0


@pytest.mark.parametrize(
    "label,where_sql,city,start_d,end_d,wk,launch,band,exp_grp",
    [
        ("all_cities_all_weeks", "d.week_num BETWEEN 1 AND 16", "All", "2026-08-03", "2026-11-22", (1, 16), False, "All", "All"),
        ("one_city_only", "d.since_launch = TRUE AND d.city = 'Bengaluru'", "Bengaluru", "2026-09-28", "2026-11-22", (9, 16), True, "All", "All"),
        ("night_only", "d.since_launch = TRUE AND d.hour_band = 'Night'", "All", "2026-09-28", "2026-11-22", (9, 16), True, "Night", "All"),
        ("day_only", "d.since_launch = TRUE AND d.hour_band = 'Day'", "All", "2026-09-28", "2026-11-22", (9, 16), True, "Day", "All"),
        ("weeks_9_12", "d.since_launch = TRUE AND d.week_num BETWEEN 9 AND 12", "All", "2026-09-28", "2026-11-22", (9, 12), True, "All", "All"),
        ("weeks_13_16", "d.since_launch = TRUE AND d.week_num BETWEEN 13 AND 16", "All", "2026-09-28", "2026-11-22", (13, 16), True, "All", "All"),
        ("free_delivery_only", "d.since_launch = TRUE AND e.experiment_group = 'free_delivery'", "All", "2026-09-28", "2026-11-22", (9, 16), True, "All", "free_delivery"),
        ("control_only", "d.since_launch = TRUE AND e.experiment_group = 'control'", "All", "2026-09-28", "2026-11-22", (9, 16), True, "All", "control"),
        ("one_day_range", "d.since_launch = TRUE AND d.order_date BETWEEN DATE '2026-10-01' AND DATE '2026-10-01'", "All", "2026-10-01", "2026-10-01", (9, 16), True, "All", "All"),
        ("empty_result_set", "d.order_date BETWEEN DATE '2025-01-01' AND DATE '2025-01-02'", "All", "2025-01-01", "2025-01-02", (1, 1), False, "All", "All"),
    ],
)
def test_all_10_filter_scenarios(db_con, label, where_sql, city, start_d, end_d, wk, launch, band, exp_grp):
    """Test 8: Verify metrics, city/store economics, hourly, customer, and experiment under all 10 filter scenarios."""
    ue = get_unit_economics_by_band(db_con, where_sql=where_sql, city=city, start_date=start_d, end_date=end_d, week_range=wk, since_launch_only=launch, hour_band=band)
    city_ue = get_city_night_economics(db_con, where_sql=where_sql, city=city, start_date=start_d, end_date=end_d, week_range=wk, since_launch_only=launch, hour_band=band)
    store_ue = get_store_economics(db_con, where_sql=where_sql, city=city, start_date=start_d, end_date=end_d, week_range=wk, since_launch_only=launch, hour_band=band)
    hr_ue = get_hourly_economics(db_con, where_sql=where_sql)
    ci = get_customer_intelligence(db_con, where_sql=where_sql)
    exp = run_experiment_analysis(db_con, city=city, start_date=start_d, end_date=end_d, week_range=wk, since_launch_only=launch, experiment_group=exp_grp, hour_band=band)

    assert ue is not None and city_ue is not None and store_ue is not None
    assert hr_ue is not None and ci["segments"] is not None
    assert exp["summary"] is not None and len(exp["summary"]) == 7

    if label == "one_city_only":
        assert list(city_ue["city"]) == ["Bengaluru"]
        assert len(store_ue) == 4
    elif label == "one_day_range":
        assert city_ue["night_store_cost"].sum() == 16 * 2300.0
    elif label == "empty_result_set":
        assert len(ue) == 0


def test_welch_edge_cases():
    """Test 4: Empty, small sample, zero variance, and zero control mean."""
    r_empty = _welch_row("empty", np.array([]), np.array([]))
    assert r_empty["p-value"] == 1.0 and r_empty["Significant (p<0.05)"] is False
    r_small = _welch_row("small", np.array([10.0]), np.array([5.0]))
    assert r_small["p-value"] == 1.0
    r_zero_var = _welch_row("zero_var", np.array([0.0, 0.0, 0.0]), np.array([0.0, 0.0, 0.0]))
    assert r_zero_var["p-value"] == 1.0 and r_zero_var["Rel Lift (%)"] == 0.0


def test_ast_sql_security_cannot_be_bypassed(db_con):
    """Test 1: Quoted identifiers, schema refs, comma-joins, nested queries, and table functions are blocked."""
    assert validate_readonly_sql("SELECT COUNT(*) FROM delivered_orders", con=db_con)[0] is True
    assert validate_readonly_sql("WITH x AS (SELECT * FROM stores) SELECT * FROM x", con=db_con)[0] is True

    bypass_attempts = [
        'SELECT * FROM "raw_orders"',
        'SELECT * FROM main.raw_orders',
        'SELECT * FROM delivered_orders, raw_orders',
        'SELECT * FROM (SELECT * FROM raw_orders) t',
        "SELECT * FROM read_csv_auto('data/orders.csv')",
        "SELECT * FROM glob('*')",
        "SELECT * FROM duckdb_secrets()",
        "SELECT * FROM information_schema.tables",
        "DROP TABLE delivered_orders",
        "SELECT 1; DROP TABLE stores",
    ]
    for q in bypass_attempts:
        assert validate_readonly_sql(q, con=db_con)[0] is False, f"Bypass succeeded for: {q}"
        with pytest.raises(ValueError):
            run_safe_sql(db_con, q)


def test_genai_dynamic_fallback_and_gitignore(db_con):
    api_key, model = get_openai_config()
    assert isinstance(api_key, str) and isinstance(model, str)
    fc = {"city": "Bengaluru", "hour_band": "Night", "experiment_group": "All", "week_range": (9, 16), "since_launch_only": True}
    res = ask_business_analyst(db_con, "Which city is losing the most money during night hours?", filter_context=fc)
    assert "Bengaluru" in res["answer"]
    assert "Bengaluru" in res["scope"]
    gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert ".env" in gitignore and ".streamlit/secrets.toml" in gitignore


def test_filter_separation_dynamic_rec_and_forecast(db_con):
    parts = build_filter_clauses(city="Bengaluru", hour_band="Night", experiment_group="free_delivery")
    assert "e.experiment_group" not in parts["order_where"]
    assert "e.experiment_group" in parts["exp_where"]
    assert "c.city" in parts["cust_where"]

    exp = run_experiment_analysis(db_con)
    rec = get_dynamic_experiment_recommendation(exp)
    assert rec["decision"] == "REJECT Rollout"
    assert "95% CI" in rec["rationale"]

    fc_blr = get_night_demand_forecast(db_con, city="Bengaluru", experiment_group="free_delivery")
    assert len(fc_blr) == 12  # 8 actual weeks + 4 forecast weeks

    # Verify Executive Overview CM matches sum of Day CM + Night CM
    ue = get_unit_economics_by_band(db_con).set_index("hour_band")
    assert round(ue["contribution_margin"].sum(), 2) == 12984588.50


def test_advanced_economics_and_breakeven_simulator(db_con):
    wk = get_weekday_economics(db_con)
    assert len(wk) == 14  # 7 days x 2 bands
    r_sens = get_rider_cost_sensitivity(db_con)
    assert len(r_sens) == 7
    s_sens = get_store_cost_sensitivity(db_con)
    assert len(s_sens) == 5
    sim = simulate_breakeven_scenario(db_con, extra_fee_per_order=25.0)
    assert sim["sim_cm_per_order"] > 0


def test_experiment_fixed_cost_invariant_to_group_filter(db_con):
    exp_all = run_experiment_analysis(db_con, experiment_group="All")
    exp_fd = run_experiment_analysis(db_con, experiment_group="free_delivery")
    cm_all = exp_all["summary"].set_index("Metric").loc["Night Contribution Margin / Assigned User (₹)", "Free Delivery"]
    cm_fd = exp_fd["summary"].set_index("Metric").loc["Night Contribution Margin / Assigned User (₹)", "Free Delivery"]
    assert cm_all == cm_fd


def test_bonus_forecast_cohorts_genai_and_pdf(db_con):
    ev = get_forecast_evaluation(db_con)
    assert len(ev) == 5 and {"MAE", "RMSE", "WAPE (%)", "sMAPE (%)"}.issubset(ev.columns)
    daily = get_daily_night_forecast(db_con)
    assert len(daily[daily["type"] == "Forecast"]) == 28
    assert {"pi_80_low", "pi_80_high", "pi_low", "pi_high"}.issubset(daily.columns)
    ops = get_forecast_operational_impact(db_con)
    assert ops["pred_total_28d"] > 0 and ops["expected_fixed_store_cost"] == 28 * 16 * 2300.0
    city_fc = get_city_night_forecasts(db_con)
    assert set(city_fc["city"].unique()) == {"Bengaluru", "Mumbai", "Gurugram", "Hyderabad"}

    ci = get_customer_intelligence(db_con)
    assert not ci["cohorts"].empty and "day_orders_test" in ci

    r_dec = ask_business_analyst(db_con, "What happens if rider costs decrease by 15%?")
    assert "-15.0%" in r_dec["answer"]
    r_fc = ask_business_analyst(db_con, "What is the predicted night demand over the next four weeks?")
    assert "Week" in r_fc["answer"] and "WAPE" in r_fc["answer"]

    pdf_bytes = generate_cfo_memo_pdf(db_con)
    assert pdf_bytes[:4] == b"%PDF"
    assert (ROOT / "LICENSE").exists()
