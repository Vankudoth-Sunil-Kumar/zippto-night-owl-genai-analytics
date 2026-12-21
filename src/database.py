"""DuckDB connection and path management using deployment-safe relative paths."""

from pathlib import Path
import duckdb

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DB_PATH = PROJECT_ROOT / "zippto.duckdb"


def get_connection(read_only: bool = True) -> duckdb.DuckDBPyConnection:
    """Return a DuckDB connection to zippto.duckdb.

    If the database does not exist and raw CSVs are present in data/,
    it automatically builds the cleaned database first.
    """
    if not DB_PATH.exists():
        if (DATA_DIR / "orders.csv").exists():
            from src.cleaning import build_clean_database
            build_clean_database()
        else:
            raise FileNotFoundError(
                f"Database not found at {DB_PATH} and raw data not found in {DATA_DIR}."
            )
    return duckdb.connect(str(DB_PATH), read_only=read_only)
