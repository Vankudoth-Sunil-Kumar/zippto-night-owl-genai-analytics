"""Pytest suite for Zippto Night Owl analytical platform."""

import sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.database import get_connection
from src.cleaning import get_data_quality_report
from src.metrics import (
    get_unit_economics_by_band,
    get_city_night_economics,
    get_night_window_metadata,
    get_store_economics,
)
from src.analytics import get_twelve_questions, get_customer_intelligence
from src.experiment import run_experiment_analysis, _welch_df
from genai.query_tools import validate_readonly_sql, run_safe_sql, simulate_rider_cost_impact
from genai.assistant import ask_business_analyst, get_openai_config


@pytest.fixture(scope="module")
def db_con():
    con = get_connection(read_only=True)
    yield con
    con.close()


def test_delivered_orders_count(db_con):
    count = db_con.execute("SELECT COUNT(*) FROM delivered_orders").fetchone()[0]
    assert count == 316981


def test_data_quality_canonical_cities(db_con):
    cities = {r[0] for r in db_con.execute("SELECT DISTINCT city FROM delivered_orders").fetchall()}
    assert cities == {"Bengaluru", "Mumbai", "Gurugram", "Hyderabad"}
    dq = get_data_quality_report(db_con)
    assert len(dq) == 6


def test_fixed_night_store_cost_and_zero_order_nights(db_con):
    meta = get_night_window_metadata(db_con)
    assert meta["num_nights"] == 56
    assert meta["num_night_stores"] == 16
    assert meta["total_night_store_cost"] == 2060800.0
    # Even if filtered to 1 day with fewer orders, all 16 stores are charged for that night
    meta_1d = get_night_window_metadata(db_con, start_date="2026-09-28", end_date="2026-09-28")
    assert meta_1d["total_night_store_cost"] == 16 * 2300.0
    stores_df = get_store_economics(db_con, city="Bengaluru")
    assert len(stores_df) == 4


def test_unit_economics_formulas(db_con):
    ue = get_unit_economics_by_band(db_con).set_index("hour_band")
    assert round(ue.loc["Day", "cm_per_order"], 2) == 94.88
    assert round(ue.loc["Night", "cm_per_order"], 2) == -24.36
    city_ue = get_city_night_economics(db_con)
    assert city_ue.iloc[0]["city"] == "Hyderabad"


def test_twelve_questions(db_con):
    qs = get_twelve_questions(db_con)
    assert len(qs) == 12
    assert qs[0]["Answer"] == "316,981"


def test_experiment_welch_df_and_city_filter(db_con):
    df_w = _welch_df(4.0, 100, 9.0, 100)
    assert 170 < df_w < 198
    exp = run_experiment_analysis(db_con)
    assert exp["srm"]["p_value"] > 0.05
    summary = exp["summary"].set_index("Metric")
    assert "Welch df" in summary.columns
    assert summary.loc["Night Orders / User", "Rel Lift (%)"] == 14.85
    assert len(exp["city_breakdown"]) == 4
    exp_blr = run_experiment_analysis(db_con, city="Bengaluru", where_sql="d.since_launch = TRUE AND d.city = 'Bengaluru'")
    assert exp_blr["srm"]["fd_n"] + exp_blr["srm"]["ctrl_n"] < exp["srm"]["fd_n"] + exp["srm"]["ctrl_n"]


def test_customer_intelligence(db_con):
    ci = get_customer_intelligence(db_con)
    assert len(ci["segments"]) == 2
    assert len(ci["frequency"]) == 4


def test_strict_readonly_sql_security(db_con):
    assert validate_readonly_sql("SELECT COUNT(*) FROM delivered_orders")[0] is True
    assert validate_readonly_sql("WITH x AS (SELECT * FROM stores) SELECT * FROM x")[0] is True
    assert validate_readonly_sql("DROP TABLE delivered_orders")[0] is False
    assert validate_readonly_sql("SELECT 1; DROP TABLE stores")[0] is False
    assert validate_readonly_sql("SELECT * FROM read_csv_auto('data/orders.csv')")[0] is False
    assert validate_readonly_sql("SELECT * FROM raw_orders")[0] is False
    assert validate_readonly_sql("SELECT * FROM duckdb_secrets()")[0] is False
    assert validate_readonly_sql("SELECT * FROM /* DROP */ delivered_orders")[0] is True
    with pytest.raises(ValueError):
        run_safe_sql(db_con, "SELECT * FROM read_parquet('secret.parquet')")


def test_genai_dynamic_fallback_and_config(db_con):
    api_key, model = get_openai_config()
    assert isinstance(api_key, str) and isinstance(model, str)
    sim = simulate_rider_cost_impact(db_con, 10.0)
    assert len(sim) == 2
    res = ask_business_analyst(db_con, "Which city is losing the most money during night hours?")
    assert "Hyderabad" in res["answer"]
    oob = ask_business_analyst(db_con, "Why is Hyderabad performing differently from Patna?")
    assert "Bengaluru, Gurugram, Hyderabad, Mumbai" in oob["answer"]


def test_gitignore_contains_env():
    gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert ".env" in gitignore
    assert ".streamlit/secrets.toml" in gitignore
