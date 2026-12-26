"""Unit economics and contribution margin calculations for Zippto Night Owl."""

from datetime import timedelta
import duckdb
import pandas as pd

NIGHT_STORE_COST_PER_NIGHT = 2300.0
GROSS_MARGIN_RATE = 0.22
WEEK_1_START = "2026-08-03"
LAUNCH_DATE = "2026-09-28"
OBSERVATION_END_DATE = "2026-11-22"

CANONICAL_CITIES = {"Bengaluru", "Mumbai", "Gurugram", "Hyderabad"}


def _validate_city(city: str | list[str] | None) -> list[str]:
    if not city or city == "All":
        return []
    items = [city] if isinstance(city, str) else list(city)
    cleaned = [c for c in items if c and c != "All"]
    for c in cleaned:
        if c not in CANONICAL_CITIES:
            raise ValueError(f"Invalid city '{c}'. Must be one of {sorted(CANONICAL_CITIES)}.")
    return cleaned


def get_night_window_metadata(
    con: duckdb.DuckDBPyConnection,
    city: str = "All",
    start_date: str | None = None,
    end_date: str | None = None,
    week_range: tuple[int, int] = (9, 16),
    since_launch_only: bool = True,
    hour_band: str = "All",
) -> dict:
    """Compute exact operating-night calendar from the intersection of launch, date, and week filters."""
    w1_start = pd.to_datetime(WEEK_1_START).date()
    wk_start_date = w1_start + timedelta(days=(int(week_range[0]) - 1) * 7)
    wk_end_date = w1_start + timedelta(days=int(week_range[1]) * 7 - 1)

    launch_d = pd.to_datetime(LAUNCH_DATE).date()
    obs_end_d = pd.to_datetime(OBSERVATION_END_DATE).date()

    eff_start = max(launch_d, wk_start_date)
    eff_end = min(obs_end_d, wk_end_date)

    if start_date:
        eff_start = max(eff_start, pd.to_datetime(start_date).date())
    if end_date:
        eff_end = min(eff_end, pd.to_datetime(end_date).date())

    if hour_band == "Day" or eff_end < eff_start:
        num_nights = 0
    else:
        num_nights = (eff_end - eff_start).days + 1

    cities = _validate_city(city)
    if cities:
        in_list = ", ".join(f"'{c}'" for c in cities)
        num_night_stores = con.execute(
            f"SELECT COUNT(*) FROM stores WHERE night_enabled = TRUE AND city IN ({in_list})"
        ).fetchone()[0]
    else:
        num_night_stores = con.execute(
            "SELECT COUNT(*) FROM stores WHERE night_enabled = TRUE"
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
    week_range: tuple[int, int] = (9, 16),
    since_launch_only: bool = True,
    hour_band: str = "All",
) -> pd.DataFrame:
    """Compute step-by-step unit economics build-up by hour band."""
    meta = get_night_window_metadata(
        con,
        city=city,
        start_date=start_date,
        end_date=end_date,
        week_range=week_range,
        since_launch_only=since_launch_only,
        hour_band=hour_band,
    )
    fixed_night_cost = meta["total_night_store_cost"]

    return con.execute(
        f"""
        SELECT
            d.hour_band,
            COUNT(*) AS orders,
            ROUND(SUM(d.gmv), 2) AS gross_gmv,
            ROUND(SUM(d.refunded_gmv), 2) AS refunded_gmv,
            ROUND(SUM(d.net_gmv), 2) AS net_gmv,
            ROUND(SUM(d.discount), 2) AS total_discount,
            ROUND(SUM(d.delivery_fee), 2) AS total_delivery_fee,
            ROUND(SUM(d.net_revenue), 2) AS net_revenue,
            ROUND(SUM(d.rider_cost), 2) AS rider_cost,
            ROUND(SUM(d.packaging_cost), 2) AS packaging_cost,
            ROUND(SUM(d.net_revenue - d.rider_cost - d.packaging_cost), 2) AS variable_margin,
            CASE WHEN d.hour_band = 'Night' THEN {fixed_night_cost} ELSE 0.0 END AS night_store_cost,
            ROUND(
                SUM(d.net_revenue - d.rider_cost - d.packaging_cost)
                - CASE WHEN d.hour_band = 'Night' THEN {fixed_night_cost} ELSE 0.0 END,
                2
            ) AS contribution_margin,
            ROUND(AVG(d.net_revenue), 2) AS net_rev_per_order,
            ROUND(AVG(d.net_revenue - d.rider_cost - d.packaging_cost), 2) AS var_cm_per_order,
            ROUND(
                CASE WHEN d.hour_band = 'Night' THEN {fixed_night_cost} / NULLIF(COUNT(*), 0) ELSE 0.0 END,
                2
            ) AS night_store_cost_per_order,
            ROUND(
                (SUM(d.net_revenue - d.rider_cost - d.packaging_cost)
                 - CASE WHEN d.hour_band = 'Night' THEN {fixed_night_cost} ELSE 0.0 END) / NULLIF(COUNT(*), 0),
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
    city: str = "All",
    start_date: str | None = None,
    end_date: str | None = None,
    week_range: tuple[int, int] = (9, 16),
    since_launch_only: bool = True,
    hour_band: str = "All",
) -> pd.DataFrame:
    """Compute step-by-step night unit economics and break-even levers by city."""
    meta = get_night_window_metadata(
        con,
        city=city,
        start_date=start_date,
        end_date=end_date,
        week_range=week_range,
        since_launch_only=since_launch_only,
        hour_band=hour_band,
    )
    if meta["num_nights"] == 0:
        return pd.DataFrame(
            columns=[
                "city", "night_stores", "night_orders", "gross_gmv", "refunded_gmv", "net_gmv",
                "total_discount", "total_delivery_fee", "net_revenue", "rider_cost", "packaging_cost",
                "variable_margin", "var_cm_per_order", "night_store_cost", "night_store_cost_per_order",
                "contribution_margin", "cm_per_night_order", "actual_orders_per_store_night",
                "breakeven_orders", "breakeven_orders_per_store_night",
                "breakeven_extra_fee_per_order", "breakeven_cart_gmv",
            ]
        )

    cities = _validate_city(city)
    city_filter = f"AND s.city IN ({', '.join(repr(c) for c in cities)})" if cities else ""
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
            WHERE s.night_enabled = TRUE {city_filter}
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
                ROUND(SUM(d.gmv), 2) AS gross_gmv,
                ROUND(SUM(d.refunded_gmv), 2) AS refunded_gmv,
                ROUND(SUM(d.net_gmv), 2) AS net_gmv,
                ROUND(SUM(d.discount), 2) AS total_discount,
                ROUND(SUM(d.delivery_fee), 2) AS total_delivery_fee,
                ROUND(SUM(d.net_revenue), 2) AS net_revenue,
                ROUND(SUM(d.rider_cost), 2) AS rider_cost,
                ROUND(SUM(d.packaging_cost), 2) AS packaging_cost,
                ROUND(SUM(d.net_revenue - d.rider_cost - d.packaging_cost), 2) AS variable_margin,
                ROUND(AVG(d.net_revenue - d.rider_cost - d.packaging_cost), 2) AS var_cm_per_order,
                AVG(d.gmv) AS avg_gmv
            FROM delivered_orders d
            LEFT JOIN experiment_assignment e ON d.customer_id = e.customer_id
            WHERE {where_sql} AND d.hour_band = 'Night'
            GROUP BY d.city
        )
        SELECT
            cf.city,
            cf.night_stores,
            COALESCE(co.night_orders, 0) AS night_orders,
            COALESCE(co.gross_gmv, 0.0) AS gross_gmv,
            COALESCE(co.refunded_gmv, 0.0) AS refunded_gmv,
            COALESCE(co.net_gmv, 0.0) AS net_gmv,
            COALESCE(co.total_discount, 0.0) AS total_discount,
            COALESCE(co.total_delivery_fee, 0.0) AS total_delivery_fee,
            COALESCE(co.net_revenue, 0.0) AS net_revenue,
            COALESCE(co.rider_cost, 0.0) AS rider_cost,
            COALESCE(co.packaging_cost, 0.0) AS packaging_cost,
            COALESCE(co.variable_margin, 0.0) AS variable_margin,
            COALESCE(co.var_cm_per_order, 0.0) AS var_cm_per_order,
            ROUND(cf.night_store_cost, 2) AS night_store_cost,
            ROUND(cf.night_store_cost / NULLIF(co.night_orders, 0), 2) AS night_store_cost_per_order,
            ROUND(COALESCE(co.variable_margin, 0.0) - cf.night_store_cost, 2) AS contribution_margin,
            ROUND((COALESCE(co.variable_margin, 0.0) - cf.night_store_cost) / NULLIF(co.night_orders, 0), 2) AS cm_per_night_order,
            ROUND(COALESCE(co.night_orders, 0) * 1.0 / NULLIF(cf.night_stores * {num_nights}, 0), 2) AS actual_orders_per_store_night,
            ROUND(cf.night_store_cost / NULLIF(co.var_cm_per_order, 0), 0) AS breakeven_orders,
            ROUND((cf.night_store_cost / NULLIF(co.var_cm_per_order, 0)) / NULLIF(cf.night_stores * {num_nights}, 0), 2) AS breakeven_orders_per_store_night,
            ROUND(GREATEST(0.0, -(COALESCE(co.variable_margin, 0.0) - cf.night_store_cost) / NULLIF(co.night_orders, 0)), 2) AS breakeven_extra_fee_per_order,
            ROUND(
                co.avg_gmv + GREATEST(0.0, -(COALESCE(co.variable_margin, 0.0) - cf.night_store_cost) / NULLIF(co.night_orders, 0)) / {GROSS_MARGIN_RATE},
                2
            ) AS breakeven_cart_gmv
        FROM city_fixed cf
        LEFT JOIN city_orders co ON cf.city = co.city
        ORDER BY cm_per_night_order ASC NULLS LAST;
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
    week_range: tuple[int, int] = (9, 16),
    since_launch_only: bool = True,
    hour_band: str = "All",
) -> pd.DataFrame:
    """Compute store-level night economics including zero-order store-nights."""
    meta = get_night_window_metadata(
        con,
        city=city,
        start_date=start_date,
        end_date=end_date,
        week_range=week_range,
        since_launch_only=since_launch_only,
        hour_band=hour_band,
    )
    fixed_per_store = meta["num_nights"] * NIGHT_STORE_COST_PER_NIGHT
    cities = _validate_city(city)
    city_filter = f"AND s.city IN ({', '.join(repr(c) for c in cities)})" if cities else ""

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


def get_weekday_economics(con: duckdb.DuckDBPyConnection, where_sql: str = "d.since_launch = TRUE") -> pd.DataFrame:
    """Compute order volume and variable contribution margin by weekday and hour band."""
    return con.execute(
        f"""
        SELECT
            STRFTIME(d.created_at_ist, '%A') AS weekday,
            EXTRACT(ISODOW FROM d.created_at_ist) AS iso_dow,
            d.hour_band,
            COUNT(*) AS orders,
            ROUND(SUM(d.net_gmv), 2) AS net_gmv,
            ROUND(SUM(d.net_revenue), 2) AS net_revenue,
            ROUND(AVG(d.net_revenue - d.rider_cost - d.packaging_cost), 2) AS var_cm_per_order,
            ROUND(100.0 * AVG(d.is_on_time), 2) AS on_time_pct
        FROM delivered_orders d
        LEFT JOIN experiment_assignment e ON d.customer_id = e.customer_id
        WHERE {where_sql}
        GROUP BY 1, 2, 3
        ORDER BY iso_dow, hour_band;
        """
    ).df()


def get_city_hour_heatmap(con: duckdb.DuckDBPyConnection, where_sql: str = "d.since_launch = TRUE") -> pd.DataFrame:
    """Compute City x Hour matrix of Variable Margin / Order and Order Volume."""
    return con.execute(
        f"""
        SELECT
            d.city,
            d.order_hour,
            COUNT(*) AS orders,
            ROUND(AVG(d.net_revenue - d.rider_cost - d.packaging_cost), 2) AS var_cm_per_order
        FROM delivered_orders d
        LEFT JOIN experiment_assignment e ON d.customer_id = e.customer_id
        WHERE {where_sql}
        GROUP BY d.city, d.order_hour
        ORDER BY d.city, d.order_hour;
        """
    ).df()


def get_rider_cost_sensitivity(
    con: duckdb.DuckDBPyConnection,
    where_sql: str = "d.since_launch = TRUE",
    city: str | list[str] = "All",
    week_range: tuple[int, int] = (9, 16),
    since_launch_only: bool = True,
    hour_band: str = "All",
    pct_deltas: tuple[int, ...] = (-20, -15, -10, 0, 10, 15, 20),
) -> pd.DataFrame:
    """Compute Night profitability sensitivity across rider cost percentage changes."""
    meta = get_night_window_metadata(
        con, city=city, week_range=week_range, since_launch_only=since_launch_only, hour_band=hour_band
    )
    fixed_cost = meta["total_night_store_cost"]
    base = con.execute(
        f"""
        SELECT COUNT(*) AS orders,
               COALESCE(SUM(d.net_revenue), 0.0) AS net_rev,
               COALESCE(SUM(d.rider_cost), 0.0) AS rider_cost,
               COALESCE(SUM(d.packaging_cost), 0.0) AS pkg_cost
        FROM delivered_orders d
        LEFT JOIN experiment_assignment e ON d.customer_id = e.customer_id
        WHERE {where_sql} AND d.hour_band = 'Night'
        """
    ).fetchone()
    orders, net_rev, rider_cost, pkg_cost = int(base[0]), float(base[1]), float(base[2]), float(base[3])
    rows = []
    for delta in pct_deltas:
        adj_rider = rider_cost * (1.0 + delta / 100.0)
        var_cm = net_rev - adj_rider - pkg_cost
        net_cm = var_cm - fixed_cost
        rows.append({
            "Rider Cost Change (%)": f"{delta:+d}%",
            "Night Orders": orders,
            "Rider Cost (₹)": round(adj_rider, 2),
            "Var. Margin / Order (₹)": round(var_cm / orders, 2) if orders > 0 else 0.0,
            "Net CM / Order (₹)": round(net_cm / orders, 2) if orders > 0 else 0.0,
            "Total Night CM (₹)": round(net_cm, 2),
        })
    return pd.DataFrame(rows)


def get_store_cost_sensitivity(
    con: duckdb.DuckDBPyConnection,
    where_sql: str = "d.since_launch = TRUE",
    city: str | list[str] = "All",
    week_range: tuple[int, int] = (9, 16),
    since_launch_only: bool = True,
    hour_band: str = "All",
    nightly_costs: tuple[float, ...] = (1000.0, 1500.0, 1800.0, 2300.0, 2800.0),
) -> pd.DataFrame:
    """Compute Night profitability sensitivity across night-store fixed cost levels."""
    meta = get_night_window_metadata(
        con, city=city, week_range=week_range, since_launch_only=since_launch_only, hour_band=hour_band
    )
    store_nights = meta["num_nights"] * meta["num_night_stores"]
    base = con.execute(
        f"""
        SELECT COUNT(*) AS orders,
               COALESCE(SUM(d.net_revenue - d.rider_cost - d.packaging_cost), 0.0) AS var_cm
        FROM delivered_orders d
        LEFT JOIN experiment_assignment e ON d.customer_id = e.customer_id
        WHERE {where_sql} AND d.hour_band = 'Night'
        """
    ).fetchone()
    orders, var_cm = int(base[0]), float(base[1])
    rows = []
    for c_night in nightly_costs:
        fixed = store_nights * c_night
        net_cm = var_cm - fixed
        rows.append({
            "Store Cost / Night (₹)": c_night,
            "Store-Nights": store_nights,
            "Total Fixed Cost (₹)": round(fixed, 2),
            "Total Night CM (₹)": round(net_cm, 2),
            "Net CM / Order (₹)": round(net_cm / orders, 2) if orders > 0 else 0.0,
        })
    return pd.DataFrame(rows)


def simulate_breakeven_scenario(
    con: duckdb.DuckDBPyConnection,
    where_sql: str = "d.since_launch = TRUE",
    city: str | list[str] = "All",
    week_range: tuple[int, int] = (9, 16),
    since_launch_only: bool = True,
    hour_band: str = "All",
    rider_cost_pct: float = 0.0,
    store_cost_per_night: float = NIGHT_STORE_COST_PER_NIGHT,
    extra_fee_per_order: float = 0.0,
    volume_change_pct: float = 0.0,
) -> dict:
    """Interactive CFO break-even simulator over the filtered Night orders."""
    meta = get_night_window_metadata(
        con, city=city, week_range=week_range, since_launch_only=since_launch_only, hour_band=hour_band
    )
    base = con.execute(
        f"""
        SELECT COUNT(*) AS orders,
               COALESCE(SUM(d.net_revenue), 0.0) AS net_rev,
               COALESCE(SUM(d.rider_cost), 0.0) AS rider_cost,
               COALESCE(SUM(d.packaging_cost), 0.0) AS pkg_cost
        FROM delivered_orders d
        LEFT JOIN experiment_assignment e ON d.customer_id = e.customer_id
        WHERE {where_sql} AND d.hour_band = 'Night'
        """
    ).fetchone()
    base_orders = int(base[0])
    vol_factor = 1.0 + (volume_change_pct / 100.0)
    sim_orders = max(0, int(round(base_orders * vol_factor)))
    sim_net_rev = float(base[1]) * vol_factor + (sim_orders * extra_fee_per_order)
    sim_rider = float(base[2]) * vol_factor * (1.0 + rider_cost_pct / 100.0)
    sim_pkg = float(base[3]) * vol_factor
    sim_var_cm = sim_net_rev - sim_rider - sim_pkg
    sim_fixed = meta["num_nights"] * meta["num_night_stores"] * float(store_cost_per_night)
    sim_net_cm = sim_var_cm - sim_fixed
    return {
        "sim_orders": sim_orders,
        "sim_net_rev": round(sim_net_rev, 2),
        "sim_var_cm": round(sim_var_cm, 2),
        "sim_fixed_cost": round(sim_fixed, 2),
        "sim_net_cm": round(sim_net_cm, 2),
        "sim_cm_per_order": round(sim_net_cm / sim_orders, 2) if sim_orders > 0 else 0.0,
    }
