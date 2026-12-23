# 20-Minute AI Walkthrough Preparation Guide

This guide summarizes the key technical and business decisions in **Zippto Night Owl** for the Round 2 AI walkthrough.

## 1. Data Cleaning Decisions (`src/cleaning.py`)
- **Test Orders (`917` rows):** Filtered out `is_test = TRUE` before deduplication.
- **Duplicate `order_id`s (`3,685` non-test rows):** Deduplicated using `ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY created_at)`.
- **Mixed Timezones (`102,224` `legacy_pos` rows):** Converted UTC timestamps (`...Z`) to IST (`+05:30`) so the `00:00–04:00 IST` night window is exact.
- **City Normalization:** Mapped 13 spelling variants (`BLR`, `Bangalore`, `Bombay`, `Gurgaon`, `Hyd`, etc.) to 4 canonical cities (`Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad`).
- **Refunds (`10,005` `-R` rows):** Linked to base `DELIVERED` orders via `REPLACE(order_id, '-R', '')` to compute `net_gmv = gmv - refunded_gmv`.
- **Cancelled Orders (`8,661` rows):** Excluded from `delivered_orders`, leaving **316,981** valid delivered orders.

## 2. Unit Economics & Fixed Cost Allocation (`src/metrics.py`)
- **Net Revenue:** `0.22 * (net_gmv - discount) + delivery_fee`
- **Variable Margin:** `net_revenue - rider_cost - packaging_cost` (Night: `+₹45.87/order`; Day: `+₹94.88/order`).
- **Fixed Night-Store Cost:** `₹2,300/store/night` across **16 night-enabled stores** × **56 operating nights** (`2026-09-28` to `2026-11-22`) = `₹2,060,800`, built on an explicit calendar spine so zero-order store-nights are never dropped.
- **Net Night Contribution Margin:** `-₹24.36/order` overall, with **Hyderabad (`-₹54.67/order`)** and **Gurugram (`-₹53.49/order`)** driving the losses.

## 3. Experiment Methodology & Why It Could Be Wrong (`src/experiment.py`)
- **Customer-Level Inference:** All primary Welch's t-tests use the **42,000 randomized customers** (`21,098` treatment vs. `20,902` control; SRM $p = 0.3389$), including zero-order users, with Welch-Satterthwaite degrees of freedom.
- **Why Naive Order-Level Testing Is Wrong:** Multiple orders from the same customer are correlated; testing at the order level inflates sample size and underestimates standard errors.
- **Novelty Decay:** Weekly lift started at `+36.57%` in Week 9 and decayed to `-0.03%` by Week 16, while `Night Contribution Margin / Assigned User` dropped by `-₹12.73/user` ($p = 7.31 \times 10^{-54}$).

## 4. GenAI Security (`genai/query_tools.py`)
- Uses DuckDB's native AST parser (`json_serialize_sql`) to block table functions (`read_csv_auto`, `glob`, `duckdb_secrets`), external catalogs/schemas, and any unapproved tables.
