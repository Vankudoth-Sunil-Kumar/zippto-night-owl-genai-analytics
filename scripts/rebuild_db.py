"""Reproducible CLI script to rebuild zippto.duckdb from raw data/ files."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.cleaning import build_clean_database


def main() -> None:
    summary = build_clean_database()
    print("Rebuilt zippto.duckdb successfully:")
    for k, v in summary.items():
        print(f"  {k}: {v:,}")


if __name__ == "__main__":
    main()
