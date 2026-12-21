"""Approved read-only SQL validator and analytical tools for the GenAI Business Analyst."""

import re
import duckdb
import pandas as pd

APPROVED_TABLES = {
    "delivered_orders",
    "stores",
    "experiment_assignment",
    "cost_rider_by_hour",
    "customers",
    "riders",
}

FORBIDDEN_KEYWORDS = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|REPLACE|TRUNCATE|ATTACH|DETACH|COPY|EXPORT|IMPORT|PRAGMA|CALL|EXEC|EXECUTE|INSTALL|LOAD|SET|RESET|VACUUM|CHECKPOINT)\b",
    re.IGNORECASE,
)

FORBIDDEN_FUNCTIONS = re.compile(
    r"\b(read_csv|read_csv_auto|read_parquet|read_json|read_json_auto|read_text|read_blob|glob|parquet_scan|csv_scan|json_scan|http_get|http_post|duckdb_secrets|duckdb_settings|current_setting|getenv|system|shell|sqlite_master|information_schema|pg_catalog)\b",
    re.IGNORECASE,
)


def _strip_comments(sql: str) -> str:
    """Remove -- single-line and /* ... */ multi-line SQL comments."""
    no_block = re.sub(r"/\*.*?\*/", " ", sql, flags=re.DOTALL)
    return re.sub(r"--[^\r\n]*", " ", no_block)


def _extract_cte_names(sql: str) -> set[str]:
    """Extract CTE names defined in a WITH clause."""
    return {m.lower() for m in re.findall(r"(?:WITH|,)\s*([a-zA-Z_][a-zA-Z0-9_]*)\s+AS\s*\(", sql, flags=re.IGNORECASE)}


def validate_readonly_sql(sql: str) -> tuple[bool, str]:
    """Validate that a SQL query is strictly read-only against approved tables only."""
    if not sql or not sql.strip():
        return False, "Empty SQL query."
    cleaned = _strip_comments(sql).strip().rstrip(";").strip()
    if ";" in cleaned:
        return False, "Multiple SQL statements are not allowed."
    if FORBIDDEN_KEYWORDS.search(cleaned):
        return False, "Forbidden write/DDL/system keyword detected in SQL."
    if FORBIDDEN_FUNCTIONS.search(cleaned):
        return False, "External file, system, or metadata function is not allowed."
    if re.search(r"['\"][^'\"]*\.(csv|parquet|json|duckdb|db|txt)['\"]", cleaned, re.IGNORECASE):
        return False, "Direct file path access is not allowed."
    if not re.match(r"^(SELECT|WITH)\b", cleaned, re.IGNORECASE):
        return False, "Only SELECT or WITH queries are permitted."

    ctes = _extract_cte_names(cleaned)
    refs = re.findall(r"\b(?:FROM|JOIN)\s+([a-zA-Z_][a-zA-Z0-9_\.]*)", cleaned, flags=re.IGNORECASE)
    for ref in refs:
        tbl = ref.split(".")[-1].lower()
        if tbl not in APPROVED_TABLES and tbl not in ctes:
            return False, f"Table '{ref}' is not in the approved read-only allowlist."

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
        GROUP BY hour_band
        ORDER BY hour_band;
        """
    ).df()
