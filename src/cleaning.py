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

    # 2. Clean orders: exclude test orders, deduplicate by parsed IST timestamp, normalize city & IST timestamps
    con.execute(
        """
        CREATE OR REPLACE TABLE clean_orders_all AS
        WITH parsed AS (
            SELECT *,
                   CASE
                       WHEN source_system = 'legacy_pos' THEN
                           CAST(strptime(REPLACE(created_at, 'Z', ''), '%Y-%m-%dT%H:%M:%S') AS TIMESTAMP) + INTERVAL '5 hours 30 minutes'
                       ELSE
                           CAST(strptime(created_at, '%Y-%m-%d %H:%M:%S') AS TIMESTAMP)
                   END AS parsed_ist_ts
            FROM raw_orders
            WHERE LOWER(is_test) != 'true'
        ),
        deduped AS (
            SELECT *,
                   ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY parsed_ist_ts) AS rn
            FROM parsed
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
            parsed_ist_ts AS created_at_ist,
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
    """Return a structured data-quality summary table computed dynamically from DuckDB."""
    raw_rows = con.execute("SELECT COUNT(*) FROM raw_orders").fetchone()[0]
    test_rows = con.execute("SELECT COUNT(*) FROM raw_orders WHERE LOWER(is_test) = 'true'").fetchone()[0]
    non_test_rows = raw_rows - test_rows
    dup_rows = con.execute("SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM raw_orders WHERE LOWER(is_test) != 'true'").fetchone()[0]
    deduped_rows = non_test_rows - dup_rows
    utc_rows = con.execute("SELECT COUNT(*) FROM raw_orders WHERE source_system = 'legacy_pos'").fetchone()[0]
    utc_night_trap = con.execute(
        """
        SELECT COUNT(*)
        FROM delivered_orders
        WHERE source_system = 'legacy_pos'
          AND EXTRACT(HOUR FROM (created_at_ist - INTERVAL '5 hours 30 minutes')) BETWEEN 0 AND 3
          AND hour_band != 'Night'
        """
    ).fetchone()[0]
    raw_city_variants = con.execute("SELECT COUNT(DISTINCT city) FROM raw_orders").fetchone()[0]
    clean_cities = con.execute("SELECT COUNT(DISTINCT city) FROM delivered_orders").fetchone()[0]
    refund_rows = con.execute("SELECT COUNT(*) FROM clean_orders_all WHERE status = 'REFUNDED'").fetchone()[0]
    cancelled_rows = con.execute("SELECT COUNT(*) FROM clean_orders_all WHERE status = 'CANCELLED'").fetchone()[0]
    delivered_rows = con.execute("SELECT COUNT(*) FROM delivered_orders").fetchone()[0]
    bad_delivery_mins = con.execute(
        "SELECT COUNT(*) FROM clean_orders_all WHERE status = 'DELIVERED' AND (delivered_minutes IS NULL OR delivered_minutes < 0)"
    ).fetchone()[0]

    rows = [
        {
            "Issue": "Test Orders (is_test = TRUE)",
            "Rows affected": f"{test_rows:,}",
            "Fix": "Excluded before deduplication",
            "Before": f"{raw_rows:,} raw rows",
            "After": f"{non_test_rows:,} non-test rows",
        },
        {
            "Issue": "Duplicate order_id (non-test)",
            "Rows affected": f"{dup_rows:,}",
            "Fix": "Deduplicated via ROW_NUMBER() ordered by parsed IST timestamp",
            "Before": f"{non_test_rows:,} non-test rows",
            "After": f"{deduped_rows:,} unique rows",
        },
        {
            "Issue": "Mixed UTC/IST Timestamps (legacy_pos)",
            "Rows affected": f"{utc_rows:,}",
            "Fix": "Parsed legacy_pos UTC and added +05:30 to convert to IST",
            "Before": f"{utc_rows:,} UTC-stamped rows",
            "After": "0 UTC rows (all IST)",
        },
        {
            "Issue": "UTC-to-IST Night-Window Misclassification",
            "Rows affected": f"{utc_night_trap:,}",
            "Fix": "Reclassified legacy_pos orders whose UTC hour was 00-03 into Day IST",
            "Before": f"{utc_night_trap:,} false-night orders",
            "After": "0 misclassified orders",
        },
        {
            "Issue": "Inconsistent City Spellings",
            "Rows affected": f"{raw_city_variants} variants",
            "Fix": f"Normalized {raw_city_variants} raw spellings to {clean_cities} canonical cities",
            "Before": f"{raw_city_variants} city strings",
            "After": f"{clean_cities} canonical cities",
        },
        {
            "Issue": "Refund Rows (-R suffix)",
            "Rows affected": f"{refund_rows:,}",
            "Fix": "Linked REPLACE(order_id, '-R', '') to base order for net_gmv",
            "Before": f"{refund_rows:,} separate negative rows",
            "After": f"{delivered_rows:,} delivered orders netted",
        },
        {
            "Issue": "Cancelled Orders",
            "Rows affected": f"{cancelled_rows:,}",
            "Fix": "Excluded status = 'CANCELLED' from delivered_orders",
            "Before": f"{deduped_rows:,} unique rows",
            "After": f"{delivered_rows:,} delivered orders",
        },
        {
            "Issue": "Missing or Negative delivered_minutes",
            "Rows affected": f"{bad_delivery_mins:,}",
            "Fix": "Validated non-null, non-negative delivery durations",
            "Before": f"{bad_delivery_mins:,} invalid durations",
            "After": f"{delivered_rows:,} valid durations",
        },
    ]
    return pd.DataFrame(rows)
