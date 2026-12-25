# Changelog

## v1.2 — Shortlist-Readiness & Final Review
- Enforced strictly customer-level inferential testing (`n = 42,000` assigned users) with Welch-Satterthwaite degrees of freedom and zero-order user inclusion.
- Replaced regex-only SQL validation with DuckDB native AST validation (`json_serialize_sql`) and an approved-table allowlist.
- Synchronized fixed night-store cost calculations across date, week, city, and hour-band filters.
- Separated global SQL filter scopes (`src/filters.py`), added Executive Overview Contribution Margin KPI, dynamic experiment recommendations, and filter-aware demand forecasting.
- Added reproducible `scripts/rebuild_db.py`, raw `data/` files, `17` automated `pytest` checks, and documentation guides.

## v1.1 — Modular SaaS Upgrade
- Refactored flat scripts into `src/`, `genai/`, `sql/`, and `tests/`.
- Upgraded Streamlit dashboard to a 6-page dark-navy SaaS interface.

## v1.0 — Initial Submission
- Built DuckDB cleaning pipeline, 12 business questions, A/B experiment readout, CFO memo, and initial Streamlit dashboard.
