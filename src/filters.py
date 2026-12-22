"""Separated SQL filter builder for order, customer, and experiment scopes."""


def build_filter_clauses(
    city: str = "All",
    hour_band: str = "All",
    experiment_group: str = "All",
    since_launch_only: bool = True,
    start_date: str | None = None,
    end_date: str | None = None,
    week_range: tuple[int, int] = (9, 16),
) -> dict:
    """Return separated SQL WHERE clauses for order (`d`), customer (`c`), and experiment (`e`) aliases."""
    order_clauses = [f"d.week_num BETWEEN {int(week_range[0])} AND {int(week_range[1])}"]
    if start_date and end_date:
        order_clauses.append(f"d.order_date BETWEEN DATE '{start_date}' AND DATE '{end_date}'")
    if city and city != "All":
        order_clauses.append(f"d.city = '{city}'")
    if hour_band and hour_band != "All":
        order_clauses.append(f"d.hour_band = '{hour_band}'")
    if since_launch_only:
        order_clauses.append("d.since_launch = TRUE")

    exp_clauses = []
    if experiment_group and experiment_group != "All":
        exp_clauses.append(f"e.experiment_group = '{experiment_group}'")

    cust_clauses = []
    if city and city != "All":
        cust_clauses.append(f"c.city = '{city}'")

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
