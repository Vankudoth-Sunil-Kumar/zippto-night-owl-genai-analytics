"""Data quality audit and cleaning pipeline for Zippto Night Owl."""

import json
from pathlib import Path
import duckdb
import pandas as pd

from src.database import DATA_DIR, DB_PATH

LAUNCH_TIMESTAMP_IST = "2026-09-28 00:00:00"
WEEK_1_START_IST = "2026-08-03 00:00:00"


def load_cost_sheet(data_dir: Path = DATA_DIR) -> dict:
    """Load cost parameters from cost_sheet.json."""
    with open(data_dir / "cost_sheet.json", "r", encoding="utf-8") as f:
        return json.load(f)


def build_clean_database(data_dir: Path = DATA_DIR, db_path: Path = DB_PATH) -> dict:
    """Ingest raw CSV/JSON files, clean orders, and persist analytical tables to DuckDB.

    Returns a dictionary summarizing data quality metrics before and after cleaning.
    """
    cost_sheet = load_cost_sheet(data_dir)
    con = duckdb.connect(str(db_path))

    # 1. Ingest raw tables
    con.execute(
        f"CREATE OR REPLACE TABLE raw_orders AS SELECT * FROM read_csv_auto('{data_dir.as_posix()}/orders.csv', all_varchar=True);"
    )
    con.execute(
        f"CREATE OR REPLACE TABLE customers AS SELECT * FROM read_csv_auto('{data_dir.as_posix()}/customers.csv');"
    )
    con.execute(
        f"CREATE OR REPLACE TABLE stores AS SELECT * FROM read_csv_auto('{data_dir.as_posix()}/stores.csv');"
    )
    con.execute(
        f"CREATE OR REPLACE TABLE riders AS SELECT * FROM read_csv_auto('{data_dir.as_posix()}/riders.csv');"
    )
    con.execute(
        f"CREATE OR REPLACE TABLE experiment_assignment AS SELECT * FROM read_csv_auto('{data_dir.as_posix()}/experiment_assignment.csv');"
    )
    con.execute(
        f"CREATE OR REPLACE TABLE cost_rider_by_hour AS SELECT * FROM read_csv_auto('{data_dir.as_posix()}/cost_rider_by_hour.csv');"
    )

    raw_count = con.execute("SELECT COUNT(*) FROM raw_orders").fetchone()[0]
    test_count = con.execute(
        "SELECT COUNT(*) FROM raw_orders WHERE LOWER(is_test) = 'true'"
    ).fetchone()[0]
    utc_count = con.execute(
        "SELECT COUNT(*) FROM raw_orders WHERE source_system = 'legacy_pos'"
    ).fetchone()[0]
    dup_non_test = con.execute(
        "SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM raw_orders WHERE LOWER(is_test) != 'true'"
    ).fetchone()[0]

    # 2. Clean orders: exclude test orders, deduplicate by order_id, normalize city & IST timestamps
    con.execute(
        """
        CREATE OR REPLACE TABLE clean_orders_all AS
        WITH deduped AS (
            SELECT *,
                   ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY created_at) AS rn
            FROM raw_orders
            WHERE LOWER(is_test) != 'true'
        )
        SELECT
            order_id,
            customer_id,
            store_id,
            rider_id,
            CASE
                WHEN LOWER(TRIM(city)) IN ('bengaluru', 'bangalore', 'blr') THEN 'Bengaluru'
                WHEN LOWER(TRIM(city)) IN ('mumbai', 'bombay') THEN 'Mumbai'
                WHEN LOWER(TRIM(city)) IN ('gurugram', 'gurgaon') THEN 'Gurugram'
                WHEN LOWER(TRIM(city)) IN ('hyderabad', 'hyd') THEN 'Hyderabad'
                ELSE TRIM(city)
            END AS city,
            CASE
                WHEN source_system = 'legacy_pos' THEN
                    CAST(strptime(REPLACE(created_at, 'Z', ''), '%Y-%m-%dT%H:%M:%S') AS TIMESTAMP) + INTERVAL '5 hours 30 minutes'
                ELSE
                    CAST(strptime(created_at, '%Y-%m-%d %H:%M:%S') AS TIMESTAMP)
            END AS created_at_ist,
            source_system,
            status,
            CAST(gmv AS DOUBLE) AS gmv,
            CAST(discount AS DOUBLE) AS discount,
            CAST(delivery_fee AS DOUBLE) AS delivery_fee,
            promo_code,
            CAST(promised_minutes AS INTEGER) AS promised_minutes,
            CAST(delivered_minutes AS DOUBLE) AS delivered_minutes
        FROM deduped
        WHERE rn = 1;
        """
    )

    # 3. Refunds lookup (-R suffix linked to base order_id)
    con.execute(
        """
        CREATE OR REPLACE TABLE refunds_by_order AS
        SELECT
            REPLACE(order_id, '-R', '') AS base_order_id,
            SUM(ABS(gmv)) AS refunded_gmv
        FROM clean_orders_all
        WHERE status = 'REFUNDED'
        GROUP BY 1;
        """
    )

    # 4. Enriched delivered_orders table
    gm_rate = float(cost_sheet["gross_margin_on_goods"])
    pkg_cost = float(cost_sheet["packaging_cost_per_order"])
    con.execute(
        f"""
        CREATE OR REPLACE TABLE delivered_orders AS
        SELECT
            o.*,
            COALESCE(r.refunded_gmv, 0.0) AS refunded_gmv,
            (o.gmv - COALESCE(r.refunded_gmv, 0.0)) AS net_gmv,
            EXTRACT(HOUR FROM o.created_at_ist) AS order_hour,
            CAST(o.created_at_ist AS DATE) AS order_date,
            CASE WHEN EXTRACT(HOUR FROM o.created_at_ist) BETWEEN 0 AND 3 THEN 'Night' ELSE 'Day' END AS hour_band,
            CASE WHEN o.created_at_ist >= TIMESTAMP '{LAUNCH_TIMESTAMP_IST}' THEN TRUE ELSE FALSE END AS since_launch,
            DATE_DIFF('week', TIMESTAMP '{WEEK_1_START_IST}', o.created_at_ist) + 1 AS week_num,
            CASE WHEN o.delivered_minutes <= o.promised_minutes THEN 1 ELSE 0 END AS is_on_time,
            {gm_rate} * ((o.gmv - COALESCE(r.refunded_gmv, 0.0)) - o.discount) + o.delivery_fee AS net_revenue,
            cr.rider_cost_per_order AS rider_cost,
            {pkg_cost} AS packaging_cost
        FROM clean_orders_all o
        LEFT JOIN refunds_by_order r ON o.order_id = r.base_order_id
        LEFT JOIN cost_rider_by_hour cr ON EXTRACT(HOUR FROM o.created_at_ist) = cr.hour
        WHERE o.status = 'DELIVERED';
        """
    )

    delivered_count = con.execute("SELECT COUNT(*) FROM delivered_orders").fetchone()[0]
    cancelled_count = con.execute(
        "SELECT COUNT(*) FROM clean_orders_all WHERE status = 'CANCELLED'"
    ).fetchone()[0]
    refunded_count = con.execute(
        "SELECT COUNT(*) FROM clean_orders_all WHERE status = 'REFUNDED'"
    ).fetchone()[0]

    summary = {
        "raw_rows": raw_count,
        "test_orders_removed": test_count,
        "duplicate_non_test_removed": dup_non_test,
        "utc_timestamps_converted": utc_count,
        "cancelled_orders_excluded": cancelled_count,
        "refund_rows_linked": refunded_count,
        "valid_delivered_orders": delivered_count,
    }
    con.close()
    return summary


def get_data_quality_report(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Return a structured data-quality summary table from DuckDB."""
    raw_rows = con.execute("SELECT COUNT(*) FROM raw_orders").fetchone()[0]
    test_rows = con.execute("SELECT COUNT(*) FROM raw_orders WHERE LOWER(is_test) = 'true'").fetchone()[0]
    dup_rows = con.execute("SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM raw_orders WHERE LOWER(is_test) != 'true'").fetchone()[0]
    utc_rows = con.execute("SELECT COUNT(*) FROM raw_orders WHERE source_system = 'legacy_pos'").fetchone()[0]
    city_variants = con.execute("SELECT COUNT(DISTINCT city) FROM raw_orders").fetchone()[0]
    refund_rows = con.execute("SELECT COUNT(*) FROM clean_orders_all WHERE status = 'REFUNDED'").fetchone()[0]
    cancelled_rows = con.execute("SELECT COUNT(*) FROM clean_orders_all WHERE status = 'CANCELLED'").fetchone()[0]
    delivered_rows = con.execute("SELECT COUNT(*) FROM delivered_orders").fetchone()[0]

    rows = [
        {"Issue": "Test Orders (is_test = TRUE)", "Rows Affected": test_rows, "Fix Applied": "Excluded from analysis", "Remaining": raw_rows - test_rows},
        {"Issue": "Duplicate order_id (non-test)", "Rows Affected": dup_rows, "Fix Applied": "Deduplicated via ROW_NUMBER()", "Remaining": raw_rows - test_rows - dup_rows},
        {"Issue": "Mixed UTC/IST Timestamps", "Rows Affected": utc_rows, "Fix Applied": "Converted legacy_pos UTC -> IST (+05:30)", "Remaining": raw_rows - test_rows - dup_rows},
        {"Issue": "Inconsistent City Spellings", "Rows Affected": city_variants, "Fix Applied": "Normalized 13 variants to 4 canonical cities", "Remaining": 4},
        {"Issue": "Refund Rows (-R suffix)", "Rows Affected": refund_rows, "Fix Applied": "Linked to base order_id for net_gmv", "Remaining": delivered_rows},
        {"Issue": "Cancelled Orders", "Rows Affected": cancelled_rows, "Fix Applied": "Excluded from delivered_orders", "Remaining": delivered_rows},
    ]
    return pd.DataFrame(rows)
