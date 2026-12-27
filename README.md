# Zippto Night Owl — GenAI Analytics Platform

**Are Late-Night Quick-Commerce Orders Making or Losing Money?**

Zippto Night Owl is an end-to-end financial analytics, experimentation, demand forecasting, and GenAI business intelligence platform built on DuckDB and Streamlit. It evaluates the unit economics of Zippto's late-night delivery window (**00:00–03:59 IST**) across four Indian cities (Bengaluru, Mumbai, Gurugram, and Hyderabad), audits a 16-week customer-level Free Delivery A/B experiment (`n = 42,000` assigned users), forecasts 28-day night demand, and provides an AST-validated natural-language SQL analyst.

**Quick Links:**
[Live Streamlit Dashboard](https://zippto-night-owl-avvd8tk3ybcnc88anrenh7.streamlit.app/) | [Full Analytical Report (PDF)](Zippto_Night_Owl_Report.pdf) | [CFO Decision Memo (PDF)](CFO_Executive_Memo.pdf) | [Data Dictionary](docs/DATA_DICTIONARY.md) | [Authoritative SQL Queries](sql/business_queries.sql)

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Executive Summary](#2-executive-summary)
3. [Business Problem](#3-business-problem)
4. [Project Objectives](#4-project-objectives)
5. [Dataset Overview](#5-dataset-overview)
6. [Data Quality and Cleaning Methodology](#6-data-quality-and-cleaning-methodology)
7. [Technology Stack](#7-technology-stack)
8. [Repository Architecture and Folder Structure](#8-repository-architecture-and-folder-structure)
9. [Analytical Methodology](#9-analytical-methodology)
10. [Unit Economics and Contribution Margin](#10-unit-economics-and-contribution-margin)
11. [The 12 Business Questions and Analytical Approach](#11-the-12-business-questions-and-analytical-approach)
12. [Experiment Analysis](#12-experiment-analysis)
13. [Dashboard Features](#13-dashboard-features)
14. [Forecasting Methodology](#14-forecasting-methodology)
15. [GenAI — Ask the Data](#15-genai--ask-the-data)
16. [AI Safety, Validation, and Limitations](#16-ai-safety-validation-and-limitations)
17. [Key Business Findings](#17-key-business-findings)
18. [CFO Recommendations](#18-cfo-recommendations)
19. [How to Run the Project Locally](#19-how-to-run-the-project-locally)
20. [Installation and Dependencies](#20-installation-and-dependencies)
21. [Testing and Validation](#21-testing-and-validation)
22. [Deployment Instructions](#22-deployment-instructions)
23. [Important Assumptions and Limitations](#23-important-assumptions-and-limitations)
24. [Future Improvements](#24-future-improvements)
25. [Author and Project Links](#25-author-and-project-links)

---

## 1. Project Overview

Zippto operates quick-commerce dark stores across four cities. Following the launch of late-night delivery operations (00:00–03:59 IST) in **Week 9** (`2026-09-28` to `2026-11-22`), leadership needed an authoritative financial and statistical evaluation to determine whether night orders generate positive contribution margin after accounting for dedicated night-store fixed operating costs (`₹2,300` per store per night) and whether a blanket Free Delivery promotion should be rolled out.

All metrics across the Streamlit dashboard, Markdown/PDF reports, and GenAI analyst are computed from a single analytical DuckDB warehouse (`zippto.duckdb`) built reproducibly from raw CSV and JSON inputs.

---

## 2. Executive Summary

Across the 8-week post-launch period (**Weeks 9–16**, `173,726` delivered orders):

| Metric | Night (00:00–03:59 IST) | Day (06:00–23:59 IST) | Combined Total |
| :--- | :---: | :---: | :---: |
| **Delivered Orders** | 29,343 (16.89%) | 144,383 (83.11%) | 173,726 |
| **Net Revenue / Order** | ₹110.87 | ₹136.69 | ₹132.33 |
| **Variable CM / Order** | +₹45.87 | +₹94.88 | +₹86.60 |
| **Fixed Night Store Cost / Order** | -₹70.23 (`₹2,060,800` total) | ₹0.00 | -₹11.86 |
| **Fully Loaded CM / Order** | **-₹24.36** | **+₹94.88** | **+₹74.74** |
| **Total Contribution Margin** | **-₹714,893** | **+₹13,699,482** | **+₹12,984,589** |
| **On-Time Delivery SLA** | 80.31% | 66.58% | 68.90% |
| **Refund Rate (% of Gross GMV)** | 2.72% | 1.81% | 1.94% |

**Bottom-Line Decision:** **Halt blanket Free Delivery immediately.** Night orders earn a positive variable margin (`+₹45.87/order`), but the `₹2,300/store/night` fixed night-store operating cost turns every night order into a `-₹24.36` net loss. Free delivery lifted orders by `+14.85%` (`p = 1.66e-10`), but that lift decayed by `-4.26%/week` to `-0.03%` by Week 16 (`p = 0.994`), while destroying `-₹12.73` in contribution margin per assigned user (`-₹23.36` vs `-₹10.62`, `p = 7.31e-54`).

---

## 3. Business Problem

Quick-commerce platforms face structurally different economics between daytime and late-night hours:
1. **Smaller night baskets & higher refunds:** Night orders have lower average order values (`₹475.08` vs `₹575.30` gross AOV) and higher refund rates (`2.72%` vs `1.81%`).
2. **Higher variable fulfillment costs:** Night rider payouts (`₹58.00/order` from `cost_rider_by_hour`) exceed daytime payouts, compressing variable margin.
3. **Dedicated fixed store overhead:** Keeping 16 night-enabled dark stores open from 00:00–03:59 IST incurs `₹2,300` per store per night (`16 stores × 56 nights × ₹2,300 = ₹2,060,800`), regardless of whether a store receives orders on a given night.
4. **Unclear promotional ROI:** Management tested blanket Free Delivery for 50% of eligible users during Weeks 9–16, raising the question of whether incremental volume offsets waived delivery fees and fixed costs.

---

## 4. Project Objectives

- **Data Integrity:** Build a reproducible cleaning pipeline that resolves test orders, duplicates, mixed UTC/IST timestamps, city spelling variants, cancellations, and refund rows without silent data loss.
- **Financial Precision:** Separate variable contribution margin from fully loaded contribution margin (incorporating zero-order store-nights) and compute city-level break-even thresholds.
- **Causal Inference:** Evaluate the Free Delivery A/B test at the customer randomization unit (`n = 42,000`, including zero-order users) with SRM, pre-period placebo, and weekly novelty-decay diagnostics.
- **Demand Forecasting:** Benchmark 5 time-series models using chronological holdout validation (no random splitting) to forecast 28-day night demand with 80% and 95% prediction intervals.
- **Safe GenAI Analytics:** Provide a natural-language DuckDB analyst protected by native SQL AST validation, table allowlisting, and a deterministic fallback mode when no LLM API key is configured.

---

## 5. Dataset Overview

Raw data resides in `data/` (with cost parameters in `data/cost_sheet.json` and business questions in `data/questions.md`) and is ingested into `zippto.duckdb`:

| Table / Source | Description | Key Identifiers / Scope |
| :--- | :--- | :--- |
| `raw_orders` | Uncleaned order event log (`340,249` rows) | `order_id`, `customer_id`, `store_id`, `created_at`, `order_status` |
| `delivered_orders` | Cleaned analytical table (`316,981` delivered orders across Weeks 1–16; `173,726` in Weeks 9–16) | `order_id`, `order_ts_ist`, `order_date`, `week_num`, `hour_band` |
| `stores` | Store master with canonical city and night-enablement flag | `store_id`, `city`, `night_enabled` (`16` night-enabled stores) |
| `customers` | Customer master table | `customer_id`, `city`, `signup_date` |
| `riders` | Rider master table | `rider_id`, `city` |
| `experiment_assignment` | Free Delivery vs. Control assignment (`42,000` eligible users) | `customer_id`, `experiment_group` |
| `cost_rider_by_hour` | Hourly rider payout schedule from `data/cost_sheet.json` | `order_hour`, `rider_cost` (`₹58.00` during Night 00:00–03:59) |

Full column-level schemas are documented in [docs/DATA_DICTIONARY.md](docs/DATA_DICTIONARY.md).

---

## 6. Data Quality and Cleaning Methodology

All cleaning rules are implemented in `src/cleaning.py` and `src/ingestion.py` and audited dynamically via `get_data_quality_report(con)`.

| Issue | Rows Affected | Cleaning Approach | Before | After |
| :--- | :---: | :--- | :---: | :---: |
| **Test Orders** (`is_test = TRUE`) | 917 | Excluded internal QA/test rows before deduplication | 340,249 | 339,332 |
| **Duplicate `order_id`** (non-test) | 3,685 | Deduplicated using `ROW_NUMBER()` ordered by parsed IST timestamp | 339,332 | 335,647 |
| **Mixed UTC/IST Timestamps** (`legacy_pos`) | 102,224 | Converted UTC timestamps from `legacy_pos` to IST (`+05:30`) | 102,224 UTC | 102,224 IST |
| **UTC-to-IST Night-Window Misclassification** | 6,715 | Rows appearing as `00:00–03:59` in UTC shifted to `05:30–09:29 IST` (Day) | 6,715 false-night | 0 misclassified orders |
| **Inconsistent City Spellings** | 13 variants | Normalized casing, whitespace, and aliases into 4 canonical cities (`Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad`) | 13 variants | 4 canonical cities |
| **Refund Rows** (`-R` suffix) | 10,005 | Linked `-R` refund records to base `order_id` to compute `refund_amount` and `net_gmv` | 10,005 refund rows | Netted into 316,981 orders |
| **Cancelled / Non-Delivered Orders** | 8,661 | Excluded cancelled orders (`8,661` of `335,647`) from delivered P&L | 335,647 | 316,981 delivered |
| **Missing / Negative `delivered_minutes`** | 0 | Validated delivery duration bounds for SLA calculation | 0 invalid | 316,981 valid |

---

## 7. Technology Stack

- **Analytical Database:** DuckDB (`duckdb>=1.0.0`)
- **Data Processing & Statistics:** Pandas (`pandas>=2.0.0`), NumPy (`numpy>=1.26.0`), SciPy (`scipy>=1.11.0`)
- **Dashboard & Visualization:** Streamlit (`streamlit>=1.35.0`), Plotly (`plotly>=5.20.0`)
- **GenAI Integration:** OpenAI Chat Completions REST API via `requests` (`requests>=2.31.0`) + DuckDB native `json_serialize_sql` AST validator
- **Reporting & Testing:** `fpdf2>=2.7.0`, `tabulate>=0.9.0`, `pytest>=8.0.0`

---

## 8. Repository Architecture and Folder Structure

```mermaid
flowchart LR
    RAW["data/ (CSV & JSON)"] --> ING["src/ingestion.py & src/cleaning.py"]
    ING --> DB["zippto.duckdb (DuckDB Warehouse)"]
    DB --> SQL["sql/business_queries.sql"]
    DB --> MODS["src/metrics.py, experiment.py, analytics.py, filters.py"]
    MODS --> UI["app.py (9-Section Streamlit Dashboard)"]
    DB --> AST["genai/query_tools.py (AST SQL Validator)"]
    AST --> GENAI["genai/assistant.py (Live LLM + Deterministic Fallback)"]
    GENAI --> UI
```

```text
zippto-night-owl/
├── .streamlit/config.toml        # Dark navy Streamlit theme configuration
├── data/
│   ├── orders.csv                # Raw order event log (340,249 rows)
│   ├── customers.csv             # Customer master
│   ├── riders.csv                # Rider master
│   ├── stores.csv                # Store master
│   ├── experiment_assignment.csv # Free Delivery vs. Control assignment
│   ├── cost_rider_by_hour.csv    # Hourly rider payout schedule
│   ├── cost_sheet.json           # Rider hourly costs, packaging cost, night store fixed cost
│   ├── questions.md              # Official 12 business questions
│   └── README.md                 # Dataset notes
├── docs/
│   └── DATA_DICTIONARY.md        # Table and column definitions
├── genai/
│   ├── assistant.py              # OpenAI + deterministic fallback analyst
│   ├── prompts.py                # System prompt with approved schema & rules
│   └── query_tools.py            # DuckDB AST validator (json_serialize_sql) & read-only runner
├── scripts/
│   └── rebuild_db.py             # Reproducible CLI script to rebuild zippto.duckdb
├── sql/
│   └── business_queries.sql      # Authoritative SQL queries for all 12 business questions
├── src/
│   ├── analytics.py              # Demand forecasting (5 models), customer & operational analytics
│   ├── cleaning.py               # Data quality rules and dynamic 8-check audit table
│   ├── database.py               # Relative path resolution and DuckDB connection helper
│   ├── experiment.py             # Customer-level A/B inference, SRM, placebo, novelty decay
│   ├── filters.py                # Whitelisted filter clause builder (order, customer, exp scopes)
│   ├── ingestion.py              # CSV/JSON ingestion into zippto.duckdb
│   ├── metrics.py                # Unit economics, break-even, sensitivity, and 12-question runner
│   └── pdf_export.py             # Programmatic PDF generation helper
├── tests/
│   └── test_platform.py          # 20 automated pytest checks (DQ, P&L, filters, SQL AST, 12 Qs)
├── app.py                        # 9-page Streamlit dashboard
├── CFO_Executive_Memo.md / .pdf  # One-page executive decision memo
├── REPORT.md / Zippto_Night_Owl_Report.pdf # Comprehensive analytical report
├── requirements.txt
└── .env.example
```

---

## 9. Analytical Methodology

1. **Single Source of Truth:** Every metric in `app.py`, `REPORT.md`, `CFO_Executive_Memo.md`, and `genai/assistant.py` queries `zippto.duckdb` using the same definitions in `src/metrics.py` and `sql/business_queries.sql`.
2. **Launch-Aware Scoping:** Because night operations launched in Week 9 (`2026-09-28`), unit economics and experiment inference default to **Weeks 9–16** (`Since Launch Only`), while Weeks 1–8 (`2026-08-03` to `2026-09-27`) serve as the pre-launch placebo baseline.
3. **Separated Filter Scopes:** `src/filters.py` separates `order_where`, `customer_where`, `exp_where`, and `combined_where` using whitelisted canonical cities and experiment groups so selecting an experiment group never corrupts eligible customer counts or fixed night-store calendar denominators.

---

## 10. Unit Economics and Contribution Margin

Implemented in `src/metrics.py` (`get_unit_economics_by_band`, `get_city_night_economics`, `simulate_breakeven_scenario`):

- **Net GMV** = `gmv - refunded_gmv`
- **Net Revenue** = `0.22 * (net_gmv - discount) + delivery_fee`
- **Variable Contribution Margin** = `net_revenue - rider_cost - packaging_cost` (`packaging_cost = ₹7.00/order`)
- **Night Store Operating Cost** = `₹2,300 * active_night_stores * active_nights`
- **Fully Loaded Contribution Margin** = `Variable Contribution Margin - Night Store Operating Cost`

**Why Zero-Order Store-Nights Must Be Included:**
A dark store kept open during `00:00–03:59 IST` incurs the `₹2,300/night` fixed operating cost regardless of order volume. Computing fixed costs only over store-nights with `>= 1` order understates true overhead. The warehouse derives the exact calendar of active nights from the filtered date/week range multiplied by the 16 night-enabled stores (`16 stores × 56 nights = 896 store-nights = ₹2,060,800` post-launch).

**City-Level Night Break-Even Levers (`src/metrics.py`):**

| City | Night Orders | Variable CM / Order | Fixed Store Cost / Order | Fully Loaded CM / Order | Actual Orders / Store-Night | Break-Even Orders / Store-Night | Break-Even Extra Fee / Order |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Bengaluru** | 10,070 | +₹46.47 | ₹51.16 | **-₹4.69** | 44.96 | 49.49 | +₹4.69 |
| **Mumbai** | 8,973 | +₹45.08 | ₹57.42 | **-₹12.34** | 40.06 | 51.02 | +₹12.34 |
| **Gurugram** | 5,239 | +₹44.85 | ₹98.34 | **-₹53.49** | 23.39 | 51.28 | +₹53.49 |
| **Hyderabad** | 5,061 | +₹47.12 | ₹101.80 | **-₹54.67** | 22.59 | 48.81 | +₹54.67 |

---

## 11. The 12 Business Questions and Analytical Approach

All 12 questions in `data/questions.md` are implemented in `sql/business_queries.sql` and executed dynamically by `get_twelve_questions(con)` (`src/analytics.py`) on Page 1 of the dashboard:

| # | Business Question | Analytical Approach | Verified Output |
| :---: | :--- | :--- | :--- |
| **Q1** | Total validated delivered orders | Count rows in `delivered_orders` after cleaning | `316,981` orders |
| **Q2** | Net GMV by city | `SUM(net_gmv)` grouped by canonical `city` | Bengaluru `₹32.12M`, Mumbai `₹29.16M`, Gurugram `₹17.02M`, Hyderabad `₹16.82M` |
| **Q3** | Night share of post-launch orders | Share of Weeks 9–16 orders in `00:00–03:59 IST` | `16.89%` (`29,343` of `173,726`) |
| **Q4** | Gross AOV: Night vs. Day | `AVG(gross_gmv)` by `hour_band` (Weeks 9–16) | Night `₹475.08` vs Day `₹575.30` |
| **Q5** | On-time delivery %: Night vs. Day | `AVG(is_on_time) * 100` by `hour_band` (Weeks 9–16) | Night `80.31%` vs Day `66.58%` |
| **Q6** | Fully loaded CM/order: Night vs. Day | `(SUM(var_cm) - fixed_store_cost) / orders` | Night `-₹24.36` vs Day `+₹94.88` |
| **Q7** | Most negative city per night order | Minimum `cm_per_night_order` across cities | Hyderabad (`-₹54.67/order`) |
| **Q8** | Night repeat rate (2+ night orders) | Share of night customers with `COUNT(*) >= 2` | `85.72%` (`7,687` of `8,968`) |
| **Q9** | Refund rate (% of Gross GMV) | `SUM(refund_amount) / SUM(gross_gmv) * 100` | Night `2.72%` vs Day `1.81%` |
| **Q10** | Duplicate `order_id` rows removed | Count of non-test duplicate rows removed | `3,685` rows |
| **Q11** | Raw rows with UTC timestamps | Count of `legacy_pos` UTC rows converted to IST | `102,224` rows |
| **Q12** | Experiment lift per assigned user | Customer-level night orders/user (Free vs Control) | `0.7467` vs `0.6501` (`+14.86%` rounded SQL; `+14.85%` in `src/experiment.py`, `p = 1.66e-10`) |

---

## 12. Experiment Analysis

Implemented in `src/experiment.py` (`run_experiment_analysis`, `get_dynamic_experiment_recommendation`):

- **Randomization Unit & Denominator:** Analysis is aggregated strictly to the **customer level** (`n = 42,000`: `21,098` Free Delivery vs `20,902` Control), including zero-order assigned users. Treating multiple orders from the same customer as independent observations would artificially deflate standard errors.
- **Randomization & Placebo Validation:**
  - **Sample Ratio Mismatch (SRM):** Chi-square test yields `p = 0.3389` (balanced 50/50 split).
  - **Pre-Launch Placebo Check (Weeks 1–8):** Orders per user differ by `+0.33%` (`p = 0.8257`), confirming pre-treatment balance.
- **Primary Customer-Level Outcomes (Welch's t-test with Welch-Satterthwaite df & 95% CIs):**
  - **Night Conversion Rate:** `21.53%` vs `21.18%` (`+0.35 pp` / `+1.67%`, `p = 0.3773`, not statistically significant).
  - **Night Orders / Assigned User:** `0.7467` vs `0.6501` (`+14.85%`, `p = 1.66e-10`).
  - **Customer Avg Basket (Buyers, ₹):** `₹473.89` vs `₹474.34` (`-₹0.45` / `-0.09%`, `p = 0.8845`, not statistically significant).
  - **Variable Margin / Assigned User:** `₹25.71` vs `₹38.44` (`-₹12.73/user`, `-33.13%`, `p = 7.31e-54`).
  - **Net CM / Assigned User (incl. fixed store cost):** `-₹23.36` vs `-₹10.62` (`-₹12.73/user`, 95% CI `[-₹14.35, -₹11.12]`).
- **Novelty Decay:** OLS regression of weekly order lift on week number shows a `-4.26%/week` decay (`R² = 0.8145`, `p = 0.00215`), dropping from `+36.57%` in Week 9 to `-0.03%` in Week 16 (`p = 0.994`).

---

## 13. Dashboard Features

`app.py` implements a **9-section** dark-navy Streamlit workspace with persistent sidebar global filters (`City` multiselect, `Hour Band`, `Experiment Group`, `Week Range` slider 1–16, `Since Launch Only`, `Date Range`, and `Reset Filters`), active filter chips on every page, and `@st.cache_data(ttl=600)` caching:

| Page | Purpose | Key KPIs & Visuals | Business Decision Supported |
| :--- | :--- | :--- | :--- |
| **1. Executive Overview** | Central P&L summary & 12-question hub | 9 KPI cards with baseline deltas, Weekly Revenue vs. Variable Margin line chart, Night vs. Day bar chart, 12-Question DuckDB table | Immediate go/no-go visibility on night profitability |
| **2. Data Quality Center** | Pipeline audit & validation | Raw vs. Validated counts (`340,249` → `316,981`), 8-row `PASS` audit table | Verifies data hygiene and UTC/IST night-window fix |
| **3. Unit Economics** | Cost structure & break-even simulation | Band-level P&L table, Night CM Waterfall, Weekday margin bar chart, Rider & Store cost sensitivity tables, 4-slider CFO Break-Even Simulator | Tests fee, volume, rider, and store-cost levers |
| **4. City Profitability** | City ranking & store drill-down | City Night CM bar chart, City × Hour Variable Margin heatmap, Break-Even Levers table, interactive Store-Level P&L selector | Identifies which cities to pause vs. re-price |
| **5. Night vs Day Analysis** | Operational vs. financial trade-off | Hourly Delivered Orders bar chart, On-Time Delivery % curve, Variable CM/Order curve | Contrasts higher night SLA (`80.31%`) with negative margin |
| **6. Experiment Lab** | Causal A/B inference & novelty tracking | Assigned users, SRM `p`, Placebo `p`, dynamic decision card, customer-level Welch table, Weekly Lift ± 95% CI bar chart, City Impact chart | Evaluates whether Free Delivery should be rolled out |
| **7. Customer Behaviour** | Cohort retention & daytime association | Night-Active vs. Day-Only avg day orders (`3.44` vs `3.97`), Weekly Cohort Retention heatmap, selection-bias callout | Prevents mistaking observational data for a causal halo |
| **8. Demand Forecast** | 28-day night demand outlook | 5-model chronological benchmark table, Weekly & Daily Forecast charts with 80%/95% PIs, City-level Weeks 17–20 forecast, Operational Impact KPIs | Aligns rider & store capacity with flat/declining demand |
| **9. Ask-the-Data AI** | Natural-language SQL analyst | 5 quick-question buttons, chat input, Live vs. Deterministic Fallback badge, active filter scope, expandable SQL viewer, result dataframe | Enables self-serve executive querying with AST guardrails |

---

## 14. Forecasting Methodology

Implemented in `src/analytics.py` (`get_forecast_evaluation`, `get_night_demand_forecast`, `get_daily_night_forecast`, `get_city_night_forecasts`, `get_forecast_operational_impact`):

- **Data Preparation:** Uses cleaned post-launch night orders (`00:00–03:59 IST`), preserving any zero-order dates in the daily time series.
- **Chronological Validation (No Random Splitting):** Models are trained on **Days 1–42** and evaluated out-of-sample on **Days 43–56** using **MAE**, **RMSE**, **WAPE (%)**, and **sMAPE (%)**.
- **5 Benchmarked Models:** `Naive (Last-Day)`, `Exponential Smoothing (SES)`, `7-Day Rolling Average`, `Seasonal Naive (7-Day)`, and `OLS Linear Trend`.
- **Selected Model & Outlook:** `Naive (Last-Day)` achieved the lowest holdout error (`MAE 14.93`, `RMSE 22.52`, `WAPE 2.94%`, `sMAPE 2.96%`), outperforming `OLS Linear Trend` (`MAE 22.35`, `WAPE 4.40%`). The 28-day forecast projects **13,450** night orders (`95% PI [11,908, 14,987]`), or `480.4 orders/day` (`-5.34%` vs. the recent 14-day average of `507.5/day`), with weekday-adjusted daily curves and 80%/95% prediction intervals.

---

## 15. GenAI — Ask the Data

Implemented across `genai/assistant.py`, `genai/prompts.py`, and `genai/query_tools.py`:

1. **Dual Execution Mode:** If `OPENAI_API_KEY` is set in environment variables or `st.secrets`, `ask_business_analyst()` calls OpenAI (`gpt-4o-mini` by default) with conversation history and active dashboard filter scope to generate structured JSON (`sql` + `explanation_focus`), executes the query against DuckDB, and generates a CFO-ready explanation.
2. **Deterministic Fallback Mode:** When no API key is configured, the assistant routes common analytical intents (city losses, Free Delivery ROI, rider cost sensitivity, 4-week demand forecast, unsupported cities like Patna, or general P&L) to live DuckDB analytical functions and clearly labels the response as `Deterministic Fallback Mode (No LLM API Key)`.
3. **Transparent Evidence:** Every answer displays the active filter scope, the executed SQL or methodology inside an expandable code block, and the underlying result table.

---

## 16. AI Safety, Validation, and Limitations

`genai/query_tools.py` enforces strict read-only SQL execution before any query touches `zippto.duckdb`:
- **Native DuckDB AST Parsing:** `validate_readonly_sql()` serializes every query using `json_serialize_sql(?)`, rejecting multiple statements, non-`SELECT`/`WITH`/set-operation root nodes, and syntax errors.
- **Table & Function Allowlisting:** `_walk_ast()` recursively traverses the AST, blocking all `TABLE_FUNCTION` nodes (preventing `read_csv`, `read_parquet`, `glob`, or system function calls), blocking external catalogs and non-`main` schemas, and restricting `BASE_TABLE` references strictly to `APPROVED_TABLES`: `delivered_orders`, `stores`, `experiment_assignment`, `cost_rider_by_hour`, `customers`, `riders`.
- **Execution Guardrails:** `run_safe_sql()` enforces a `LIMIT 100` cap (`genai/query_tools.py` and `genai/assistant.py`) and blocks direct file-extension paths.
- **Known Limitations:** Live LLM SQL generation can still produce semantic misunderstandings on edge-case phrasing (which is why the SQL is always shown alongside results), and the deterministic fallback covers predefined analytical intents rather than arbitrary ad-hoc schemas.

---

## 17. Key Business Findings

1. **Night delivery loses money strictly due to fixed store overhead:** Variable margin is positive (`+₹45.87/order`), but `₹2,060,800` in night-store fixed costs (`₹70.23/order`) produces a `-₹24.36/order` fully loaded loss (`-₹714,893` total).
2. **Losses are concentrated in Hyderabad and Gurugram:** Hyderabad (`-₹54.67/order`) and Gurugram (`-₹53.49/order`) operate at `~23` orders/store-night (`22.59` and `23.39`)—less than half their `~49–51` break-even volume—whereas Bengaluru (`-₹4.69/order`) and Mumbai (`-₹12.34/order`) are close to break-even.
3. **Blanket Free Delivery is value-destructive:** Although it lifted orders `+14.85%`, the lift decayed `-4.26%/week` to `-0.03%` by Week 16, conversion (`p = 0.3773`) and buyer basket (`p = 0.8845`) showed no statistically significant lift, and Net CM per assigned user dropped by `-₹12.73` (`p = 7.31e-54`).
4. **No causal daytime halo exists:** Night-active users place *fewer* daytime orders than day-only users (`3.44` vs `3.97`), an observational association subject to customer self-selection bias.

---

## 18. CFO Recommendations

Full details are documented in [CFO_Executive_Memo.pdf](CFO_Executive_Memo.pdf) and [CFO_Executive_Memo.md](CFO_Executive_Memo.md):

1. **Stop blanket Free Delivery immediately** across all four cities.
2. **Consolidate or pause night operations in Hyderabad and Gurugram**, where `~23` orders/store-night cannot cover `₹2,300/night` fixed costs without unrealistic fee hikes (`+₹53–55/order`).
3. **Introduce a minimum basket threshold (`₹499+` in Bengaluru, `₹529+` in Mumbai)** or modest delivery fee adjustment (`+₹5` to `+₹15/order`) to close the remaining `-₹4.69` and `-₹12.34` per-order gaps.
4. **Re-evaluate after a 30-day pilot** tracking fully loaded contribution margin per order and 4-week retention.

---

## 19. How to Run the Project Locally

```bash
# 1. Clone the repository
git clone https://github.com/Vankudoth-Sunil-Kumar/zippto-night-owl-genai-analytics.git
cd zippto-night-owl-genai-analytics

# 2. Create and activate a virtual environment
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
# source .venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. (Optional) Configure OpenAI API key for live GenAI mode
cp .env.example .env
# Edit .env and set OPENAI_API_KEY=...

# 5. Rebuild DuckDB warehouse from raw files (optional, zippto.duckdb is included)
python scripts/rebuild_db.py

# 6. Run automated tests
pytest -v

# 7. Launch Streamlit dashboard
streamlit run app.py
```

---

## 20. Installation and Dependencies

Dependencies are specified in [requirements.txt](requirements.txt):
- `duckdb>=1.0.0`, `pandas>=2.0.0`, `numpy>=1.26.0`, `scipy>=1.11.0`
- `streamlit>=1.35.0`, `plotly>=5.20.0`
- `requests>=2.31.0`, `tabulate>=0.9.0`, `fpdf2>=2.7.0`, `pytest>=8.0.0`

Environment variables (`.env.example`):
- `OPENAI_API_KEY`: Optional. Enables live LLM SQL generation and narrative synthesis in Page 9 (`Ask-the-Data AI`).
- `OPENAI_MODEL`: Optional. Defaults to `gpt-4o-mini`.

---

## 21. Testing and Validation

Automated verification is implemented in [tests/test_platform.py](tests/test_platform.py) (`pytest -v`, 20 tests passing):
- **Data Quality:** Verifies `raw_orders` (`340,249`) vs `delivered_orders` (`316,981`), 8-check audit table, canonical cities, and UTC-to-IST reclassification.
- **Financial & Filter Consistency:** Validates Night vs. Day P&L, zero-order store-night fixed cost allocation, city break-even math, and 10+ global filter combinations (single city, Night-only, Day-only, W9–12, W13–16, FD/Control, 1-day range, empty set).
- **12 Business Questions:** Executes all 12 queries in `sql/business_queries.sql` against `zippto.duckdb` and asserts non-null results.
- **Experiment & Forecasting:** Validates SRM, W1–W8 placebo, customer-level Welch CIs, edge cases (empty/zero-variance), and chronological forecast validation metrics.
- **SQL Security:** Confirms `validate_readonly_sql` blocks `DROP`, `INSERT`, `read_csv`, `read_parquet`, unapproved tables, and multiple statements while permitting approved CTE/SELECT queries.
- **Verification Scope:** Automated tests verify the deterministic fallback mode and AST SQL validator; live OpenAI API calls (`OPENAI_API_KEY`) require a valid user-supplied key and are not exercised in offline test runs.

---

## 22. Deployment Instructions

A public instance is hosted on **Streamlit Community Cloud** at [https://zippto-night-owl-avvd8tk3ybcnc88anrenh7.streamlit.app/](https://zippto-night-owl-avvd8tk3ybcnc88anrenh7.streamlit.app/) (live browser rendering should be verified directly in your browser after any new push).

To deploy your own instance:
1. Push the repository (including `data/`, `src/`, `genai/`, `sql/`, `app.py`, `.streamlit/config.toml`, and `requirements.txt`) to GitHub.
2. Connect the repository in Streamlit Community Cloud with main file path `app.py`.
3. Optionally add `OPENAI_API_KEY` and `OPENAI_MODEL` under **App Settings → Secrets** (`st.secrets`). If omitted, Page 9 operates in deterministic fallback mode.
4. On startup, `src/database.py` resolves relative paths automatically and ensures `zippto.duckdb` is available.

---

## 23. Important Assumptions and Limitations

- **Fixed Store Cost Allocation:** `₹2,300/store/night` is allocated across all active night-enabled store-nights (`16 stores × 56 post-launch nights`). Store-level fixed cost schedules or partial-hour staffing flexibilities are not present in the dataset.
- **Experiment Horizon:** The A/B test spans 8 post-launch weeks (Weeks 9–16) across 4 cities; long-term retention beyond 16 weeks and elasticity in unlaunched cities are not observed.
- **Forecasting Scope:** Post-launch history spans 56 days (8 weeks), which limits detection of monthly or annual seasonality and reflects demand during the Free Delivery experiment.
- **Observational Customer Analysis:** Daytime ordering comparisons between night-active and day-only users are associative and subject to self-selection bias.

---

## 24. Future Improvements

- **Minimum Basket Pilot:** Run a controlled A/B test on `₹499+` (Bengaluru) and `₹529+` (Mumbai) free-delivery thresholds to measure basket-size elasticity vs. conversion drop-off.
- **Dynamic Store Hours:** Evaluate closing `02:00–03:59 IST` in lower-volume hubs if fixed store costs scale with operating hours.
- **Automated Forecast Retraining:** Extend chronological backtesting to SARIMA/Prophet once 16+ weeks of post-launch history accumulate.

---

## 25. Author and Project Links

- **Author:** Vankudoth Sunil Kumar
- **Live Application:** [https://zippto-night-owl-avvd8tk3ybcnc88anrenh7.streamlit.app/](https://zippto-night-owl-avvd8tk3ybcnc88anrenh7.streamlit.app/)
- **GitHub Repository:** [https://github.com/Vankudoth-Sunil-Kumar/zippto-night-owl-genai-analytics](https://github.com/Vankudoth-Sunil-Kumar/zippto-night-owl-genai-analytics)
- **Reports & Documentation:** [Full Report (PDF)](Zippto_Night_Owl_Report.pdf) | [Full Report (MD)](REPORT.md) | [CFO Memo (PDF)](CFO_Executive_Memo.pdf) | [CFO Memo (MD)](CFO_Executive_Memo.md) | [Data Dictionary](docs/DATA_DICTIONARY.md)
- **License:** [MIT License](LICENSE)
