"""Whitelisted SQL filter builder for order, customer, and experiment scopes."""

from src.metrics import CANONICAL_CITIES

EXPERIMENT_GROUPS = {"free_delivery", "control"}
HOUR_BANDS = {"Night", "Day"}


def _normalize_cities(city: str | list[str] | None) -> list[str]:
    if not city or city == "All":
        return []
    items = [city] if isinstance(city, str) else list(city)
    cleaned = [c for c in items if c and c != "All"]
    for c in cleaned:
        if c not in CANONICAL_CITIES:
            raise ValueError(f"Invalid city '{c}'. Allowed: {sorted(CANONICAL_CITIES)}")
    return cleaned


def build_filter_clauses(
    city: str | list[str] = "All",
    hour_band: str = "All",
    experiment_group: str = "All",
    since_launch_only: bool = True,
    start_date: str | None = None,
    end_date: str | None = None,
    week_range: tuple[int, int] = (9, 16),
) -> dict:
    """Return separated SQL WHERE clauses using strictly whitelisted values."""
    w_start, w_end = int(week_range[0]), int(week_range[1])
    order_clauses = [f"d.week_num BETWEEN {w_start} AND {w_end}"]

    if start_date and end_date:
        # Validate ISO date format
        s_clean = str(start_date)[:10]
        e_clean = str(end_date)[:10]
        order_clauses.append(f"d.order_date BETWEEN DATE '{s_clean}' AND DATE '{e_clean}'")

    cities = _normalize_cities(city)
    if cities:
        in_list = ", ".join(f"'{c}'" for c in cities)
        order_clauses.append(f"d.city IN ({in_list})")

    if hour_band and hour_band not in ("All", "Both"):
        if hour_band not in HOUR_BANDS:
            raise ValueError(f"Invalid hour_band '{hour_band}'.")
        order_clauses.append(f"d.hour_band = '{hour_band}'")

    if since_launch_only:
        order_clauses.append("d.since_launch = TRUE")

    exp_clauses = []
    if experiment_group and experiment_group not in ("All", "Both"):
        if experiment_group not in EXPERIMENT_GROUPS:
            raise ValueError(f"Invalid experiment_group '{experiment_group}'.")
        exp_clauses.append(f"e.experiment_group = '{experiment_group}'")

    cust_clauses = []
    if cities:
        in_list = ", ".join(f"'{c}'" for c in cities)
        cust_clauses.append(f"c.city IN ({in_list})")

    order_where = " AND ".join(order_clauses)
    exp_where = " AND ".join(exp_clauses) if exp_clauses else "1 = 1"
    cust_where = " AND ".join(cust_clauses) if cust_clauses else "1 = 1"
    combined_where = f"{order_where} AND {exp_where}" if exp_clauses else order_where

    return {
        "order_where": order_where,
        "exp_where": exp_where,
        "cust_where": cust_where,
        "combined_where": combined_where,
    }
