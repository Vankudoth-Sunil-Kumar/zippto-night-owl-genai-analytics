"""Approved AST-validated read-only SQL validator and analytical tools for the GenAI Business Analyst."""

import json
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

ALLOWED_QUERY_NODE_TYPES = {"SELECT_NODE", "SET_OPERATION_NODE", "CTE_NODE"}


def _walk_ast(node, cte_names: set[str]) -> tuple[bool, str]:
    """Recursively validate DuckDB AST nodes against approved tables and block table functions."""
    if isinstance(node, list):
        for item in node:
            ok, msg = _walk_ast(item, cte_names)
            if not ok:
                return False, msg
        return True, ""

    if not isinstance(node, dict):
        return True, ""

    # Collect CTE names defined at this level
    local_ctes = set(cte_names)
    if "cte_map" in node and isinstance(node["cte_map"], dict):
        for entry in node["cte_map"].get("map", []):
            if isinstance(entry, dict) and entry.get("key"):
                local_ctes.add(str(entry["key"]).lower())

    node_type = node.get("type")

    if node_type == "TABLE_FUNCTION":
        return False, "Table functions (e.g., read_csv, read_parquet, glob, system functions) are not allowed."

    if node_type == "BASE_TABLE":
        catalog = str(node.get("catalog_name", "")).strip().lower()
        schema = str(node.get("schema_name", "")).strip().lower()
        table = str(node.get("table_name", "")).strip().lower()
        if catalog:
            return False, f"External catalog reference '{catalog}' is not allowed."
        if schema and schema not in {"main"}:
            return False, f"Schema reference '{schema}' is not allowed."
        if table not in APPROVED_TABLES and table not in local_ctes:
            return False, f"Table '{table}' is not in the approved analytical allowlist."

    for val in node.values():
        ok, msg = _walk_ast(val, local_ctes)
        if not ok:
            return False, msg

    return True, ""


def validate_readonly_sql(sql: str, con: duckdb.DuckDBPyConnection | None = None) -> tuple[bool, str]:
    """Validate SQL using DuckDB's native AST parser (json_serialize_sql) + allowlist."""
    if not sql or not sql.strip():
        return False, "Empty SQL query."
    cleaned = sql.strip().rstrip(";").strip()
    if ";" in cleaned:
        return False, "Multiple SQL statements are not allowed."

    if re.search(r"['\"][^'\"]*\.(csv|parquet|json|duckdb|db|txt)['\"]", cleaned, re.IGNORECASE):
        return False, "Direct file path access is not allowed."

    own_con = con is None
    parser_con = duckdb.connect(":memory:") if own_con else con
    try:
        raw_ast = parser_con.execute("SELECT json_serialize_sql(?)", [cleaned]).fetchone()[0]
    except Exception as exc:
        return False, f"SQL parse error: {exc}"
    finally:
        if own_con:
            parser_con.close()

    ast = json.loads(raw_ast)
    if ast.get("error"):
        return False, f"SQL syntax error: {ast.get('error_message', 'invalid query')}"

    stmts = ast.get("statements", [])
    if len(stmts) != 1:
        return False, "Exactly one SQL statement is required."

    root_node = stmts[0].get("node", {})
    if root_node.get("type") not in ALLOWED_QUERY_NODE_TYPES:
        return False, "Only SELECT / WITH / set-operation queries are permitted."

    ok, msg = _walk_ast(root_node, set())
    if not ok:
        return False, msg

    return True, cleaned


def run_safe_sql(con: duckdb.DuckDBPyConnection, sql: str, limit: int = 100) -> pd.DataFrame:
    """Execute an AST-validated read-only SQL query with a strict row limit."""
    ok, msg = validate_readonly_sql(sql, con=con)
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
