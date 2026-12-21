"""Unit economics and contribution margin calculations for Zippto Night Owl."""

import duckdb
import pandas as pd

NIGHT_STORE_COST_PER_NIGHT = 2300.0
LAUNCH_DATE = "2026-09-28"
OBSERVATION_END_DATE = "2026-11-22"


def get_night_window_metadata(
    con: duckdb.DuckDBPyConnection,
    city: str = "All",
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict:
    """Return operating nights in observation window and night-enabled store count (including zero-order nights)."""
    eff_start = max(pd.to_datetime(LAUNCH_DATE).date(), pd.to_datetime(start_date).date()) if start_date else pd.to_datetime(LAUNCH_DATE).date()
    eff_end = pd.to_datetime(end_date).date() if end_date else pd.to_datetime(OBSERVATION_END_DATE).date()
    num_nights = max(0, (eff_end - eff_start).days + 1)

    city_filter = f"AND city = '{city}'" if city and city != "All" else ""
    num_night_stores = con.execute(
        f"SELECT COUNT(*) FROM stores WHERE night_enabled = TRUE {city_filter}"
    ).fetchone()[0]
    total_night_store_cost = num_nights * num_night_stores * NIGHT_STORE_COST_PER_NIGHT
    return {
        "num_nights": num_nights,
        "num_night_stores": num_night_stores,
        "night_store_cost_per_night": NIGHT_STORE_COST_PER_NIGHT,
        "total_night_store_cost": total_night_store_cost,
        "eff_start": str(eff_start),
        "eff_end": str(eff_end),
    }


def get_unit_economics_by_band(
    con: duckdb.DuckDBPyConnection,
    where_sql: str = "d.since_launch = TRUE",
    city: str = "All",
    start_date: str | None = None,
    end_date: str | None = None,
) -> pd.DataFrame:
    """Compute unit economics by hour band using an explicit store-night calendar spine for fixed costs."""
    meta = get_night_window_metadata(con, city=city, start_date=start_date, end_date=end_date)
    fixed_night_cost = meta["total_night_store_cost"]

    return con.execute(
        f"""
        SELECT
            d.hour_band,
            COUNT(*) AS orders,
            ROUND(SUM(d.gmv), 2) AS gross_gmv,
            ROUND(SUM(d.net_gmv), 2) AS net_gmv,
            ROUND(SUM(d.discount), 2) AS total_discount,
            ROUND(SUM(d.delivery_fee), 2) AS total_delivery_fee,
            ROUND(SUM(d.net_revenue), 2) AS net_revenue,
            ROUND(SUM(d.rider_cost), 2) AS rider_cost,
            ROUND(SUM(d.packaging_cost), 2) AS packaging_cost,
            CASE WHEN d.hour_band = 'Night' THEN {fixed_night_cost} ELSE 0.0 END AS night_store_cost,
            ROUND(SUM(d.net_revenue - d.rider_cost - d.packaging_cost), 2) AS variable_margin,
            ROUND(
                SUM(d.net_revenue - d.rider_cost - d.packaging_cost)
                - CASE WHEN d.hour_band = 'Night' THEN {fixed_night_cost} ELSE 0.0 END,
                2
            ) AS contribution_margin,
            ROUND(AVG(d.net_revenue), 2) AS net_rev_per_order,
            ROUND(AVG(d.net_revenue - d.rider_cost - d.packaging_cost), 2) AS var_cm_per_order,
            ROUND(
                (SUM(d.net_revenue - d.rider_cost - d.packaging_cost)
                 - CASE WHEN d.hour_band = 'Night' THEN {fixed_night_cost} ELSE 0.0 END) / COUNT(*),
                2
            ) AS cm_per_order
        FROM delivered_orders d
        LEFT JOIN experiment_assignment e ON d.customer_id = e.customer_id
        WHERE {where_sql}
        GROUP BY d.hour_band
        ORDER BY d.hour_band;
        """
    ).df()


def get_city_night_economics(
    con: duckdb.DuckDBPyConnection,
    where_sql: str = "d.since_launch = TRUE",
    start_date: str | None = None,
    end_date: str | None = None,
) -> pd.DataFrame:
    """Compute night unit economics by city, explicitly crossing all operating nights with night-enabled stores."""
    meta = get_night_window_metadata(con, start_date=start_date, end_date=end_date)
    num_nights = meta["num_nights"]

    return con.execute(
        f"""
        WITH operating_nights AS (
            SELECT CAST(range AS DATE) AS night_date
            FROM range(DATE '{meta["eff_start"]}', DATE '{meta["eff_end"]}' + INTERVAL '1 day', INTERVAL '1 day')
        ),
        store_nights AS (
            SELECT s.store_id, s.city, n.night_date
            FROM stores s
            CROSS JOIN operating_nights n
            WHERE s.night_enabled = TRUE
        ),
        city_fixed AS (
            SELECT city, COUNT(DISTINCT store_id) AS night_stores,
                   COUNT(*) * {NIGHT_STORE_COST_PER_NIGHT} AS night_store_cost
            FROM store_nights
            GROUP BY city
        ),
        city_orders AS (
            SELECT
                d.city,
                COUNT(*) AS night_orders,
                ROUND(SUM(d.net_gmv), 2) AS net_gmv,
                ROUND(SUM(d.net_revenue), 2) AS net_revenue,
                ROUND(SUM(d.rider_cost + d.packaging_cost), 2) AS variable_cost,
                ROUND(SUM(d.net_revenue - d.rider_cost - d.packaging_cost), 2) AS variable_margin,
                ROUND(AVG(d.net_revenue - d.rider_cost - d.packaging_cost), 2) AS var_cm_per_order
            FROM delivered_orders d
            LEFT JOIN experiment_assignment e ON d.customer_id = e.customer_id
            WHERE {where_sql} AND d.hour_band = 'Night'
            GROUP BY d.city
        )
        SELECT
            cf.city,
            cf.night_stores,
            COALESCE(co.night_orders, 0) AS night_orders,
            COALESCE(co.net_gmv, 0.0) AS net_gmv,
            COALESCE(co.net_revenue, 0.0) AS net_revenue,
            COALESCE(co.variable_cost, 0.0) AS variable_cost,
            COALESCE(co.variable_margin, 0.0) AS variable_margin,
            COALESCE(co.var_cm_per_order, 0.0) AS var_cm_per_order,
            ROUND(cf.night_store_cost, 2) AS night_store_cost,
            ROUND(COALESCE(co.variable_margin, 0.0) - cf.night_store_cost, 2) AS contribution_margin,
            ROUND((COALESCE(co.variable_margin, 0.0) - cf.night_store_cost) / NULLIF(co.night_orders, 0), 2) AS cm_per_night_order,
            ROUND(cf.night_store_cost / NULLIF(co.var_cm_per_order, 0), 0) AS breakeven_orders
        FROM city_fixed cf
        JOIN city_orders co ON cf.city = co.city
        ORDER BY cm_per_night_order ASC;
        """
    ).df()


def get_hourly_economics(con: duckdb.DuckDBPyConnection, where_sql: str = "d.since_launch = TRUE") -> pd.DataFrame:
    """Compute hourly order volume, net revenue, and variable margin per order."""
    return con.execute(
        f"""
        SELECT
            d.order_hour,
            d.hour_band,
            COUNT(*) AS orders,
            ROUND(SUM(d.net_gmv), 2) AS net_gmv,
            ROUND(AVG(d.net_revenue), 2) AS net_rev_per_order,
            ROUND(AVG(d.rider_cost), 2) AS avg_rider_cost,
            ROUND(AVG(d.net_revenue - d.rider_cost - d.packaging_cost), 2) AS var_cm_per_order,
            ROUND(100.0 * AVG(d.is_on_time), 2) AS on_time_pct
        FROM delivered_orders d
        LEFT JOIN experiment_assignment e ON d.customer_id = e.customer_id
        WHERE {where_sql}
        GROUP BY d.order_hour, d.hour_band
        ORDER BY d.order_hour;
        """
    ).df()


def get_store_economics(
    con: duckdb.DuckDBPyConnection,
    where_sql: str = "d.since_launch = TRUE",
    city: str = "All",
    start_date: str | None = None,
    end_date: str | None = None,
) -> pd.DataFrame:
    """Compute store-level night economics including zero-order store-nights."""
    meta = get_night_window_metadata(con, city=city, start_date=start_date, end_date=end_date)
    fixed_per_store = meta["num_nights"] * NIGHT_STORE_COST_PER_NIGHT
    city_filter = f"AND s.city = '{city}'" if city and city != "All" else ""

    return con.execute(
        f"""
        SELECT
            s.store_id,
            s.city,
            s.night_enabled,
            COUNT(d.order_id) AS night_orders,
            ROUND(COALESCE(SUM(d.net_revenue - d.rider_cost - d.packaging_cost), 0), 2) AS variable_margin,
            ROUND({fixed_per_store}, 2) AS night_store_cost,
            ROUND(
                COALESCE(SUM(d.net_revenue - d.rider_cost - d.packaging_cost), 0) - {fixed_per_store},
                2
            ) AS contribution_margin
        FROM stores s
        LEFT JOIN (
            SELECT d.*
            FROM delivered_orders d
            LEFT JOIN experiment_assignment e ON d.customer_id = e.customer_id
            WHERE {where_sql} AND d.hour_band = 'Night'
        ) d ON s.store_id = d.store_id
        WHERE s.night_enabled = TRUE {city_filter}
        GROUP BY s.store_id, s.city, s.night_enabled
        ORDER BY contribution_margin ASC;
        """
    ).df()
