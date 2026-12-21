"""Unit economics and contribution margin calculations for Zippto Night Owl."""

import duckdb
import pandas as pd

NIGHT_STORE_COST_PER_NIGHT = 2300.0
LAUNCH_DATE = "2026-09-28"


def get_night_window_metadata(con: duckdb.DuckDBPyConnection) -> dict:
    """Return number of nights since launch and count of night-enabled stores."""
    max_date = con.execute("SELECT MAX(order_date) FROM delivered_orders").fetchone()[0]
    min_launch = pd.to_datetime(LAUNCH_DATE).date()
    num_nights = (max_date - min_launch).days + 1
    num_night_stores = con.execute(
        "SELECT COUNT(*) FROM stores WHERE night_enabled = TRUE"
    ).fetchone()[0]
    total_night_store_cost = num_nights * num_night_stores * NIGHT_STORE_COST_PER_NIGHT
    return {
        "num_nights": num_nights,
        "num_night_stores": num_night_stores,
        "night_store_cost_per_night": NIGHT_STORE_COST_PER_NIGHT,
        "total_night_store_cost": total_night_store_cost,
    }


def get_unit_economics_by_band(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Compute full unit economics (GMV -> Net Revenue -> Variable Margin -> Contribution Margin) by hour band since launch."""
    meta = get_night_window_metadata(con)
    fixed_night_cost = meta["total_night_store_cost"]

    return con.execute(
        f"""
        SELECT
            hour_band,
            COUNT(*) AS orders,
            ROUND(SUM(gmv), 2) AS gross_gmv,
            ROUND(SUM(net_gmv), 2) AS net_gmv,
            ROUND(SUM(discount), 2) AS total_discount,
            ROUND(SUM(delivery_fee), 2) AS total_delivery_fee,
            ROUND(SUM(net_revenue), 2) AS net_revenue,
            ROUND(SUM(rider_cost), 2) AS rider_cost,
            ROUND(SUM(packaging_cost), 2) AS packaging_cost,
            CASE WHEN hour_band = 'Night' THEN {fixed_night_cost} ELSE 0.0 END AS night_store_cost,
            ROUND(SUM(net_revenue - rider_cost - packaging_cost), 2) AS variable_margin,
            ROUND(
                SUM(net_revenue - rider_cost - packaging_cost)
                - CASE WHEN hour_band = 'Night' THEN {fixed_night_cost} ELSE 0.0 END,
                2
            ) AS contribution_margin,
            ROUND(AVG(net_revenue), 2) AS net_rev_per_order,
            ROUND(AVG(net_revenue - rider_cost - packaging_cost), 2) AS var_cm_per_order,
            ROUND(
                (SUM(net_revenue - rider_cost - packaging_cost)
                 - CASE WHEN hour_band = 'Night' THEN {fixed_night_cost} ELSE 0.0 END) / COUNT(*),
                2
            ) AS cm_per_order
        FROM delivered_orders
        WHERE since_launch = TRUE
        GROUP BY hour_band
        ORDER BY hour_band;
        """
    ).df()


def get_city_night_economics(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Compute night unit economics and break-even orders by city since launch."""
    meta = get_night_window_metadata(con)
    num_nights = meta["num_nights"]

    return con.execute(
        f"""
        WITH city_stores AS (
            SELECT city, COUNT(*) AS night_stores
            FROM stores
            WHERE night_enabled = TRUE
            GROUP BY city
        )
        SELECT
            d.city,
            cs.night_stores,
            COUNT(*) AS night_orders,
            ROUND(SUM(d.net_gmv), 2) AS net_gmv,
            ROUND(SUM(d.net_revenue), 2) AS net_revenue,
            ROUND(SUM(d.rider_cost + d.packaging_cost), 2) AS variable_cost,
            ROUND(SUM(d.net_revenue - d.rider_cost - d.packaging_cost), 2) AS variable_margin,
            ROUND(AVG(d.net_revenue - d.rider_cost - d.packaging_cost), 2) AS var_cm_per_order,
            ROUND(cs.night_stores * {num_nights} * {NIGHT_STORE_COST_PER_NIGHT}, 2) AS night_store_cost,
            ROUND(
                SUM(d.net_revenue - d.rider_cost - d.packaging_cost)
                - (cs.night_stores * {num_nights} * {NIGHT_STORE_COST_PER_NIGHT}),
                2
            ) AS contribution_margin,
            ROUND(
                (SUM(d.net_revenue - d.rider_cost - d.packaging_cost)
                 - (cs.night_stores * {num_nights} * {NIGHT_STORE_COST_PER_NIGHT})) / COUNT(*),
                2
            ) AS cm_per_night_order,
            ROUND(
                (cs.night_stores * {num_nights} * {NIGHT_STORE_COST_PER_NIGHT})
                / NULLIF(AVG(d.net_revenue - d.rider_cost - d.packaging_cost), 0),
                0
            ) AS breakeven_orders
        FROM delivered_orders d
        JOIN city_stores cs ON d.city = cs.city
        WHERE d.since_launch = TRUE AND d.hour_band = 'Night'
        GROUP BY d.city, cs.night_stores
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


def get_store_economics(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Compute store-level night economics since launch."""
    meta = get_night_window_metadata(con)
    num_nights = meta["num_nights"]
    fixed_per_store = num_nights * NIGHT_STORE_COST_PER_NIGHT

    return con.execute(
        f"""
        SELECT
            s.store_id,
            s.city,
            s.night_enabled,
            COUNT(d.order_id) AS night_orders,
            ROUND(COALESCE(SUM(d.net_revenue - d.rider_cost - d.packaging_cost), 0), 2) AS variable_margin,
            ROUND(CASE WHEN s.night_enabled THEN {fixed_per_store} ELSE 0 END, 2) AS night_store_cost,
            ROUND(
                COALESCE(SUM(d.net_revenue - d.rider_cost - d.packaging_cost), 0)
                - CASE WHEN s.night_enabled THEN {fixed_per_store} ELSE 0 END,
                2
            ) AS contribution_margin
        FROM stores s
        LEFT JOIN delivered_orders d
            ON s.store_id = d.store_id
            AND d.since_launch = TRUE
            AND d.hour_band = 'Night'
        WHERE s.night_enabled = TRUE
        GROUP BY s.store_id, s.city, s.night_enabled
        ORDER BY contribution_margin ASC;
        """
    ).df()
