"""Approved read-only SQL validator and analytical tools for the GenAI Business Analyst."""

import re
import duckdb
import pandas as pd

FORBIDDEN_KEYWORDS = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|REPLACE|TRUNCATE|ATTACH|DETACH|COPY|EXPORT|IMPORT|PRAGMA|CALL|EXEC|EXECUTE)\b",
    re.IGNORECASE,
)


def validate_readonly_sql(sql: str) -> tuple[bool, str]:
    """Validate that a SQL query is strictly read-only (single SELECT or WITH statement)."""
    if not sql or not sql.strip():
        return False, "Empty SQL query."
    cleaned = sql.strip().rstrip(";").strip()
    if ";" in cleaned:
        return False, "Multiple SQL statements are not allowed."
    if FORBIDDEN_KEYWORDS.search(cleaned):
        return False, "Forbidden write/DDL keyword detected in SQL."
    if not re.match(r"^(SELECT|WITH)\b", cleaned, re.IGNORECASE):
        return False, "Only SELECT or WITH queries are permitted."
    return True, cleaned


def run_safe_sql(con: duckdb.DuckDBPyConnection, sql: str, limit: int = 100) -> pd.DataFrame:
    """Execute a validated read-only SQL query with a row limit."""
    ok, msg = validate_readonly_sql(sql)
    if not ok:
        raise ValueError(f"SQL Security Check Failed: {msg}")
    wrapped = f"SELECT * FROM ({msg}) AS _sub LIMIT {int(limit)}"
    return con.execute(wrapped).df()


def simulate_rider_cost_impact(con: duckdb.DuckDBPyConnection, pct_increase: float = 10.0) -> pd.DataFrame:
    """Simulate the impact of a rider cost percentage increase on unit economics since launch."""
    factor = 1.0 + (pct_increase / 100.0)
    return con.execute(
        f"""
        SELECT
            hour_band,
            COUNT(*) AS orders,
            ROUND(AVG(net_revenue - rider_cost - packaging_cost), 2) AS current_var_cm_per_order,
            ROUND(AVG(net_revenue - (rider_cost * {factor}) - packaging_cost), 2) AS simulated_var_cm_per_order,
            ROUND(AVG(rider_cost * ({factor} - 1.0)), 2) AS extra_rider_cost_per_order
        FROM delivered_orders
        WHERE since_launch = TRUE
        GROUP BY hour_band;
        """
    ).df()
