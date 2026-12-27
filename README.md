<div align="center">

# Zippto Night Owl

**Are Late-Night Quick-Commerce Orders Making or Losing Money? Powered by DuckDB & GenAI.**

<p>
  <img src="https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.11+" />
  <img src="https://img.shields.io/badge/DuckDB-1.0+-FFF000?style=for-the-badge&logo=duckdb&logoColor=black" alt="DuckDB 1.0+" />
  <img src="https://img.shields.io/badge/Streamlit-1.35+-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white" alt="Streamlit 1.35+" />
  <img src="https://img.shields.io/badge/Plotly-5.20+-3F4F75?style=for-the-badge&logo=plotly&logoColor=white" alt="Plotly 5.20+" />
</p>
<p>
  <img src="https://img.shields.io/badge/GenAI-OpenAI_%2B_Fallback-6366F1?style=for-the-badge&logo=openai&logoColor=white" alt="GenAI OpenAI + Fallback" />
  <img src="https://img.shields.io/badge/SQL_Security-AST_Guarded-0F766E?style=for-the-badge" alt="SQL Security AST Guarded" />
  <img src="https://img.shields.io/badge/Pytest-20_Tests-0EA5E9?style=for-the-badge&logo=pytest&logoColor=white" alt="Pytest 20 Tests" />
  <img src="https://img.shields.io/badge/License-MIT-65A30D?style=for-the-badge" alt="License MIT" />
</p>

<p>
  <a href="https://zippto-night-owl-avvd8tk3ybcnc88anrenh7.streamlit.app/">Live Dashboard</a> &nbsp;·&nbsp;
  <a href="Zippto_Night_Owl_Report.pdf">Full Report (PDF)</a> &nbsp;·&nbsp;
  <a href="CFO_Executive_Memo.pdf">CFO Memo (PDF)</a> &nbsp;·&nbsp;
  <a href="docs/DATA_DICTIONARY.md">Data Dictionary</a> &nbsp;·&nbsp;
  <a href="#8-repository-architecture">Architecture</a>
</p>

</div>

---

> [!IMPORTANT]
> **Executive Verdict — Halt Blanket Free Delivery Immediately.**
> Night orders (`00:00–03:59 IST`) generate **`+₹45.87/order`** in variable margin, but **`₹2,300/store/night`** in fixed dark-store overhead (`₹70.23/order`) turns them into a **`-₹24.36/order`** net loss (`-₹714,893` across `29,343` post-launch night orders). The Free Delivery experiment lifted orders **`+14.85%`** (`p = 1.66e-10`), then decayed **`-4.26%/week`** to **`-0.03%`** by Week 16 (`p = 0.994`), while destroying **`-₹12.73`** in net contribution margin per assigned user (`p = 7.31e-54`).

**Jump to:** [Executive Summary](#2-executive-summary) · [Data Quality](#6-data-quality-and-cleaning-methodology) · [Unit Economics](#10-unit-economics-and-contribution-margin) · [12 Questions](#11-the-12-business-questions-and-analytical-approach) · [Experiment](#12-experiment-analysis) · [Dashboard](#13-dashboard-features) · [Forecast](#14-forecasting-methodology) · [GenAI & Safety](#15-genai--ask-the-data) · [CFO Memo](#18-cfo-recommendations) · [Run Locally](#19-how-to-run-the-project-locally) · [Tests](#21-testing-and-validation)

<details>
<summary>Full Table of Contents (25 Sections)</summary>

1. [Project Overview](#1-project-overview) · 2. [Executive Summary](#2-executive-summary) · 3. [Business Problem](#3-business-problem) · 4. [Project Objectives](#4-project-objectives) · 5. [Dataset Overview](#5-dataset-overview) · 6. [Data Quality and Cleaning Methodology](#6-data-quality-and-cleaning-methodology) · 7. [Technology Stack](#7-technology-stack) · 8. [Repository Architecture](#8-repository-architecture) · 9. [Analytical Methodology](#9-analytical-methodology) · 10. [Unit Economics and Contribution Margin](#10-unit-economics-and-contribution-margin) · 11. [The 12 Business Questions](#11-the-12-business-questions-and-analytical-approach) · 12. [Experiment Analysis](#12-experiment-analysis) · 13. [Dashboard Features](#13-dashboard-features) · 14. [Forecasting Methodology](#14-forecasting-methodology) · 15. [GenAI — Ask the Data](#15-genai--ask-the-data) · 16. [AI Safety, Validation, and Limitations](#16-ai-safety-validation-and-limitations) · 17. [Key Business Findings](#17-key-business-findings) · 18. [CFO Recommendations](#18-cfo-recommendations) · 19. [How to Run Locally](#19-how-to-run-the-project-locally) · 20. [Installation and Dependencies](#20-installation-and-dependencies) · 21. [Testing and Validation](#21-testing-and-validation) · 22. [Deployment Instructions](#22-deployment-instructions) · 23. [Important Assumptions and Limitations](#23-important-assumptions-and-limitations) · 24. [Future Improvements](#24-future-improvements) · 25. [Author and Project Links](#25-author-and-project-links)

</details>

---

## 1. Project Overview

Zippto operates quick-commerce dark stores across four Indian cities: **Bengaluru, Mumbai, Gurugram, and Hyderabad**. Following the launch of late-night delivery (`00:00–03:59 IST`) in **Week 9** (`2026-09-28` to `2026-11-22`), leadership needed an authoritative evaluation of whether night operations generate positive contribution margin after dedicated night-store fixed costs (`₹2,300` per store per night) and whether a blanket Free Delivery promotion should be rolled out.

Every KPI across the **9-page Streamlit dashboard**, **Markdown/PDF reports**, and **Ask-the-Data GenAI assistant** queries a single reproducible DuckDB warehouse (`zippto.duckdb`).

---

## 2. Executive Summary

Post-launch performance across **Weeks 9–16** (`173,726` validated delivered orders; `16` night-enabled stores × `56` nights):

| Financial & Operational Metric | Night (`00:00–03:59 IST`) | Day (`06:00–23:59 IST`) | Combined Total |
| :--- | :---: | :---: | :---: |
| **Delivered Orders** | `29,343` (`16.89%`) | `144,383` (`83.11%`) | `173,726` |
| **Net Revenue / Order** | `₹110.87` | `₹136.69` | `₹132.33` |
| **Variable CM / Order** | **`+₹45.87`** | **`+₹94.88`** | **`+₹86.60`** |
| **Fixed Night Store Cost / Order** | `-₹70.23` (`₹2,060,800` total) | `₹0.00` | `-₹11.86` |
| **Fully Loaded CM / Order** | **`-₹24.36`** | **`+₹94.88`** | **`+₹74.74`** |
| **Total Contribution Margin** | **`-₹714,893`** | **`+₹13,699,482`** | **`+₹12,984,589`** |
| **On-Time Delivery SLA** | `80.31%` | `66.58%` | `68.90%` |
| **Refund Rate (% of Gross GMV)** | `2.72%` | `1.81%` | `1.94%` |

---

## 3. Business Problem

1. **Smaller Baskets & Higher Refunds:** Night orders carry smaller gross baskets (`₹475.08` vs `₹575.30` gross AOV) and higher refund rates (`2.72%` vs `1.81%`).
2. **Elevated Rider Payouts:** Night rider cost (`₹58.00/order` in `cost_rider_by_hour`) compresses variable margin relative to daytime hours.
3. **Unabsorbed Fixed Store Overhead:** Keeping 16 night-enabled dark stores open incurs `₹2,300` per store per night (`16 × 56 × ₹2,300 = ₹2,060,800`), regardless of order volume.
4. **Promotional ROI Uncertainty:** A 50/50 Free Delivery experiment (`n = 42,000` users) required causal evaluation on profitability—not just order volume.

---

## 4. Project Objectives

- **Reproducible Data Pipeline:** Clean raw CSV/JSON inputs with full before/after auditing and zero silent drops.
- **Exact Unit Economics:** Separate variable margin from fully loaded margin (including zero-order store-nights) and compute city-level break-even levers.
- **Customer-Level Causal Inference:** Evaluate Free Delivery at the randomization unit (`n = 42,000` assigned users) with SRM, pre-period placebo, and novelty-decay tests.
- **Chronological Demand Forecasting:** Benchmark 5 time-series models without random splitting to project 28-day night demand with 80%/95% prediction intervals.
- **AST-Validated GenAI Analyst:** Enable natural-language DuckDB querying guarded by native SQL AST parsing, table allowlisting, and a deterministic fallback mode.

---

## 5. Dataset Overview

Raw CSV and JSON files reside in `data/` and are ingested into `zippto.duckdb` via `src/ingestion.py` and `src/cleaning.py`:

| Table | Role | Scope / Key Columns |
| :--- | :--- | :--- |
| `raw_orders` | Uncleaned order event log (`340,249` rows) | `order_id`, `customer_id`, `store_id`, `created_at`, `order_status` |
| `delivered_orders` | Validated analytical table (`316,981` W1–W16; `173,726` W9–W16) | `order_id`, `order_ts_ist`, `order_date`, `week_num`, `hour_band` |
| `stores` | Store master (`16` night-enabled stores across 4 cities) | `store_id`, `city`, `night_enabled` |
| `customers` | Customer master table | `customer_id`, `city`, `signup_date` |
| `riders` | Rider master table | `rider_id`, `city` |
| `experiment_assignment` | Free Delivery vs. Control assignment (`42,000` users) | `customer_id`, `experiment_group` |
| `cost_rider_by_hour` | Hourly rider payout schedule from `data/cost_sheet.json` | `order_hour`, `rider_cost` (`₹58.00` during `00:00–03:59 IST`) |

Full column-level documentation is available in [docs/DATA_DICTIONARY.md](docs/DATA_DICTIONARY.md).

---

## 6. Data Quality and Cleaning Methodology

All cleaning rules are implemented in `src/cleaning.py` and audited dynamically via `get_data_quality_report(con)` (8/8 checks passing):

| Issue | Rows Affected | Cleaning Approach | Before | After |
| :--- | :---: | :--- | :---: | :---: |
| **Test Orders** (`is_test = TRUE`) | `917` | Excluded before deduplication | `340,249` | `339,332` |
| **Duplicate `order_id`** (non-test) | `3,685` | `ROW_NUMBER()` ordered by parsed IST timestamp | `339,332` | `335,647` |
| **Mixed UTC/IST Timestamps** (`legacy_pos`) | `102,224` | Converted UTC timestamps to IST (`+05:30`) | `102,224 UTC` | `0 UTC (all IST)` |
| **UTC-to-IST Night-Window Trap** | `6,715` | Reclassified UTC `00–03` rows to `05:30–09:29 IST` (Day) | `6,715 false-night` | `0 misclassified` |
| **Inconsistent City Spellings** | `13 variants` | Normalized to `Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad` | `13 strings` | `4 canonical cities` |
| **Refund Rows** (`-R` suffix) | `10,005` | Linked `REPLACE(order_id, '-R', '')` to base order | `10,005 rows` | Netted into `316,981` |
| **Cancelled Orders** | `8,661` | Excluded `status = 'CANCELLED'` from delivered P&L | `335,647` | `316,981 delivered` |
| **Missing / Negative `delivered_minutes`** | `0` | Validated non-null, non-negative durations | `0 invalid` | `316,981 valid` |

---

## 7. Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Warehouse & SQL** | DuckDB (`duckdb>=1.0.0`), native `json_serialize_sql` AST parser |
| **Analytics & Inference** | Pandas (`pandas>=2.0.0`), NumPy (`numpy>=1.26.0`), SciPy (`scipy>=1.11.0`) |
| **Dashboard & Visuals** | Streamlit (`streamlit>=1.35.0`), Plotly (`plotly>=5.20.0`) |
| **GenAI & Reporting** | OpenAI REST API (`requests>=2.31.0`), `fpdf2>=2.7.0`, `tabulate>=0.9.0`, `pytest>=8.0.0` |

---

## 8. Repository Architecture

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

<details>
<summary><b>Expand Full Repository Directory Structure</b></summary>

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
│   ├── metrics.py              # Unit economics, break-even, sensitivity, and 12-question runner
│   └── pdf_export.py             # Programmatic PDF generation helper
├── tests/
│   └── test_platform.py          # 20 automated pytest checks (DQ, P&L, filters, SQL AST, 12 Qs)
├── app.py                        # 9-page Streamlit dashboard
├── CFO_Executive_Memo.md / .pdf  # One-page executive decision memo
├── REPORT.md / Zippto_Night_Owl_Report.pdf # Comprehensive analytical report
├── requirements.txt
└── .env.example
```

</details>

---

## 9. Analytical Methodology

- **Single Source of Truth:** Every metric in `app.py`, `REPORT.md`, `CFO_Executive_Memo.md`, and `genai/assistant.py` queries `zippto.duckdb` using the shared definitions in `src/metrics.py` and `sql/business_queries.sql`.
- **Launch-Aware Scoping:** Night operations launched in Week 9 (`2026-09-28`), so unit economics and experiment inference default to **Weeks 9–16** (`Since Launch Only`), while **Weeks 1–8** (`2026-08-03` to `2026-09-27`) serve as the pre-launch placebo baseline.
- **Separated Filter Scopes:** `src/filters.py` isolates `order_where`, `customer_where`, `exp_where`, and `combined_where` using whitelisted cities and experiment groups so filtering by experiment arm never distorts eligible customer denominators or fixed store-night calendars.

---

## 10. Unit Economics and Contribution Margin

Implemented in `src/metrics.py` (`get_unit_economics_by_band`, `get_city_night_economics`, `simulate_breakeven_scenario`):

```text
Net GMV                     = gmv - refunded_gmv
Net Revenue                 = 0.22 * (net_gmv - discount) + delivery_fee
Variable CM                 = net_revenue - rider_cost - packaging_cost      [packaging_cost = ₹7.00/order]
Night Store Operating Cost  = ₹2,300 * active_night_stores * active_nights
Fully Loaded CM             = Variable CM - Night Store Operating Cost
```

> [!NOTE]
> **Why Zero-Order Store-Nights Must Be Included:** A dark store kept open during `00:00–03:59 IST` incurs `₹2,300/night` regardless of order volume. The warehouse computes fixed costs from the exact active calendar multiplied by the 16 night-enabled stores (`16 × 56 = 896` store-nights = `₹2,060,800` post-launch).

**City-Level Night Break-Even Levers (`src/metrics.py`):**

| City | Night Orders | Var. CM / Order | Fixed Cost / Order | Fully Loaded CM / Order | Orders / Store-Night | Break-Even Orders / Store-Night | Break-Even Extra Fee / Order |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Bengaluru** | `10,070` | `+₹46.47` | `₹51.16` | **`-₹4.69`** | `44.96` | `49.49` | `+₹4.69` |
| **Mumbai** | `8,973` | `+₹45.08` | `₹57.42` | **`-₹12.34`** | `40.06` | `51.02` | `+₹12.34` |
| **Gurugram** | `5,239` | `+₹44.85` | `₹98.34` | **`-₹53.49`** | `23.39` | `51.28` | `+₹53.49` |
| **Hyderabad** | `5,061` | `+₹47.12` | `₹101.80` | **`-₹54.67`** | `22.59` | `48.81` | `+₹54.67` |

---

## 11. The 12 Business Questions and Analytical Approach

All 12 questions in `data/questions.md` are implemented in [sql/business_queries.sql](sql/business_queries.sql) and executed dynamically by `get_twelve_questions(con)` (`src/analytics.py`) on Page 1:

<details>
<summary><b>View All 12 Questions, Analytical Approaches & Verified Outputs</b></summary>

| # | Business Question | Analytical Approach | Verified Output |
| :---: | :--- | :--- | :--- |
| **Q1** | Total validated delivered orders | `COUNT(*)` in `delivered_orders` after cleaning | `316,981` orders |
| **Q2** | Net GMV by city | `SUM(net_gmv)` grouped by canonical `city` | Bengaluru `₹32.12M`, Mumbai `₹29.16M`, Gurugram `₹17.02M`, Hyderabad `₹16.82M` |
| **Q3** | Night share of post-launch orders | Share of Weeks 9–16 orders in `00:00–03:59 IST` | `16.89%` (`29,343` of `173,726`) |
| **Q4** | Gross AOV: Night vs. Day | `AVG(gmv)` by `hour_band` (Weeks 9–16) | Night `₹475.08` vs Day `₹575.30` |
| **Q5** | On-time delivery %: Night vs. Day | `AVG(is_on_time) * 100` by `hour_band` (Weeks 9–16) | Night `80.31%` vs Day `66.58%` |
| **Q6** | Fully loaded CM/order: Night vs. Day | `(SUM(var_cm) - fixed_store_cost) / orders` | Night `-₹24.36` vs Day `+₹94.88` |
| **Q7** | Most negative city per night order | Minimum `cm_per_night_order` across cities | Hyderabad (`-₹54.67/order`) |
| **Q8** | Night repeat rate (2+ night orders) | Share of night customers with `COUNT(*) >= 2` | `85.72%` (`7,687` of `8,968`) |
| **Q9** | Refund rate (% of Gross GMV) | `SUM(refunded_gmv) / SUM(gmv) * 100` | Night `2.72%` vs Day `1.81%` |
| **Q10** | Duplicate `order_id` rows removed | Non-test duplicate rows removed | `3,685` rows |
| **Q11** | Raw rows with UTC timestamps | `legacy_pos` UTC rows converted to IST | `102,224` rows |
| **Q12** | Experiment lift per assigned user | Customer-level night orders/user (Free vs Control) | `0.7467` vs `0.6501` (`+14.86%` rounded SQL; `+14.85%` in `src/experiment.py`, `p = 1.66e-10`) |

</details>

---

## 12. Experiment Analysis

Implemented in `src/experiment.py` (`run_experiment_analysis`, `get_dynamic_experiment_recommendation`):

- **Customer-Level Randomization Unit (`n = 42,000`):** `21,098` Free Delivery vs `20,902` Control, including zero-order assigned users to avoid order-level pseudo-replication.
- **Randomization & Placebo Diagnostics:**
  - **Sample Ratio Mismatch (SRM):** Chi-square `p = 0.3389` (balanced 50/50 split).
  - **Pre-Launch Placebo (Weeks 1–8):** Orders/user differ by `-0.19%` (`3.4076` vs `3.4141`, `p = 0.8257`).
- **Primary Outcomes (Welch's t-tests with Welch-Satterthwaite df & 95% CIs):**
  - **Night Conversion Rate:** `21.53%` vs `21.18%` (`+0.35 pp` / `+1.67%`, `p = 0.3773`, not statistically significant).
  - **Night Orders / Assigned User:** `0.7467` vs `0.6501` (`+14.85%`, `p = 1.66e-10`).
  - **Customer Avg Basket (Buyers, ₹):** `₹473.89` vs `₹474.34` (`-₹0.45` / `-0.09%`, `p = 0.8845`, not statistically significant).
  - **Variable Margin / Assigned User:** `₹25.71` vs `₹38.44` (`-₹12.73/user`, `-33.13%`, `p = 7.31e-54`).
  - **Net CM / Assigned User (incl. fixed store cost):** `-₹23.36` vs `-₹10.62` (`-₹12.73/user`, 95% CI `[-₹14.35, -₹11.12]`).
- **Novelty Decay:** OLS regression of weekly order lift on week number shows `-4.26%/week` decay (`R² = 0.8145`, `p = 0.00215`), dropping from `+36.57%` in Week 9 to `-0.03%` in Week 16 (`p = 0.994`).

---

## 13. Dashboard Features

`app.py` renders a **9-section** dark-navy Streamlit workspace with persistent sidebar global filters (`City` multiselect, `Hour Band`, `Experiment Group`, `Week Range` slider 1–16, `Since Launch Only`, `Date Range`, `Reset Filters`), active filter chips, and `@st.cache_data(ttl=600)` caching:

| Page | Purpose | Key KPIs & Visuals | Business Decision Supported |
| :--- | :--- | :--- | :--- |
| **1. Executive Overview** | Central P&L & 12-question hub | 9 KPI cards with baseline deltas, Weekly Revenue vs. Variable Margin, Night vs. Day bar chart, 12-Question table | Go/no-go visibility on night profitability |
| **2. Data Quality Center** | Pipeline audit & validation | Raw vs. Validated counts (`340,249` → `316,981`), 8-row `PASS` audit table | Verifies data hygiene & UTC/IST fix |
| **3. Unit Economics** | Cost structure & simulation | Band P&L table, Night CM Waterfall, Weekday margin, Rider & Store sensitivity, 4-slider CFO Break-Even Simulator | Tests fee, volume, rider & store-cost levers |
| **4. City Profitability** | City ranking & store drill-down | City Night CM bar chart, City × Hour Variable Margin heatmap, Break-Even table, Store-Level P&L selector | Identifies hubs to pause vs. re-price |
| **5. Night vs Day Analysis** | SLA vs. margin trade-off | Hourly Delivered Orders, On-Time Delivery % curve, Variable CM/Order curve | Contrasts higher night SLA (`80.31%`) with negative margin |
| **6. Experiment Lab** | Causal A/B & novelty tracking | Assigned users, SRM `p`, Placebo `p`, dynamic decision card, Welch table, Weekly Lift ± 95% CI, City Impact | Evaluates Free Delivery rollout ROI |
| **7. Customer Behaviour** | Retention & daytime association | Night-Active vs. Day-Only avg day orders (`3.44` vs `3.97`), Weekly Cohort Retention heatmap, selection-bias callout | Prevents mistaking association for causal halo |
| **8. Demand Forecast** | 28-day night demand outlook | 5-model benchmark table, Weekly & Daily Forecast with 80%/95% PIs, City Weeks 17–20 forecast, Operational Impact KPIs | Aligns rider & store capacity with demand |
| **9. Ask-the-Data AI** | Natural-language SQL analyst | 5 sample buttons, chat input, Live vs. Fallback badge, active filter scope, expandable SQL viewer, result table | Self-serve querying with AST guardrails |

---

## 14. Forecasting Methodology

Implemented in `src/analytics.py`:

- **Chronological Validation (No Random Splitting):** Models train on **Days 1–42** and evaluate out-of-sample on **Days 43–56** using **MAE**, **RMSE**, **WAPE (%)**, and **sMAPE (%)**, preserving any zero-order dates.
- **5 Benchmarked Models:** `Naive (Last-Day)`, `Exponential Smoothing (SES)`, `7-Day Rolling Average`, `Seasonal Naive (7-Day)`, and `OLS Linear Trend`.
- **Selected Model & 28-Day Outlook:** `Naive (Last-Day)` achieved the lowest holdout error (`MAE 14.93`, `RMSE 22.52`, `WAPE 2.94%`, `sMAPE 2.96%`) vs. `OLS Linear Trend` (`MAE 22.35`, `WAPE 4.40%`), projecting **`13,450`** night orders (`95% PI [11,908, 14,987]`), or **`480.4 orders/day`** (`-5.34%` vs. 14-day average `507.5/day`).

---

## 15. GenAI — Ask the Data

Implemented across `genai/assistant.py`, `genai/prompts.py`, and `genai/query_tools.py`:

1. **Live LLM Mode:** When `OPENAI_API_KEY` is configured via environment variables or `st.secrets`, `ask_business_analyst()` uses OpenAI (`gpt-4o-mini` by default) with conversation history and active dashboard filters to generate structured JSON (`sql` + `explanation_focus`), execute read-only SQL on DuckDB, and synthesize a CFO-oriented narrative.
2. **Deterministic Fallback Mode:** Without an API key, common business intents route to live DuckDB queries and are explicitly labelled `Deterministic Fallback Mode (No LLM API Key)`.
3. **Full Transparency:** Every response displays the active filter scope, the executed SQL/methodology in an expandable block, and the underlying dataframe.

---

## 16. AI Safety, Validation, and Limitations

- **Native DuckDB AST Parsing:** `validate_readonly_sql()` parses queries via `json_serialize_sql(?)`, rejecting multiple statements, syntax errors, and non-`SELECT`/`WITH`/set-operation root nodes.
- **Table & Function Allowlisting:** `_walk_ast()` blocks all `TABLE_FUNCTION` nodes (`read_csv`, `read_parquet`, `glob`, system functions), external catalogs, and non-`main` schemas, restricting `BASE_TABLE` access to `APPROVED_TABLES`: `delivered_orders`, `stores`, `experiment_assignment`, `cost_rider_by_hour`, `customers`, `riders`.
- **Execution Guardrails:** `run_safe_sql()` enforces a **`LIMIT 100`** cap (`genai/query_tools.py` and `genai/assistant.py`) and blocks direct file-extension paths.
- **Limitations:** Live LLM SQL generation can still misinterpret ambiguous business phrasing (mitigated by always displaying the SQL), and deterministic fallback covers predefined analytical intents.

---

## 17. Key Business Findings

1. **Fixed Overhead Drives Night Losses:** Variable margin is positive (`+₹45.87/order`), but `₹2,060,800` in night-store fixed costs (`₹70.23/order`) yields `-₹24.36/order` (`-₹714,893` total).
2. **Losses Concentrate in Hyderabad & Gurugram:** Operating at `~23` orders/store-night (`22.59` and `23.39`)—less than half their `~49–51` break-even volume—produces `-₹54.67` and `-₹53.49` per order, whereas Bengaluru (`-₹4.69`) and Mumbai (`-₹12.34`) are near break-even.
3. **Blanket Free Delivery Destroys Margin:** Order lift (`+14.85%`) decayed `-4.26%/week` to `-0.03%` by Week 16, conversion (`p = 0.3773`) and buyer basket (`p = 0.8845`) showed no significant lift, and Net CM/user fell `-₹12.73` (`p = 7.31e-54`).
4. **No Causal Daytime Halo:** Night-active users place *fewer* daytime orders than day-only users (`3.44` vs `3.97`), an observational association subject to self-selection bias.

---

## 18. CFO Recommendations

Full financial memo: [CFO_Executive_Memo.pdf](CFO_Executive_Memo.pdf) | [CFO_Executive_Memo.md](CFO_Executive_Memo.md)

1. **Halt blanket Free Delivery immediately** across all four cities.
2. **Pause or consolidate night operations in Hyderabad and Gurugram**, where `~23` orders/store-night cannot absorb `₹2,300/night` fixed costs without prohibitive fee increases (`+₹53–55/order`).
3. **Pilot minimum basket thresholds (`₹499+` in Bengaluru, `₹529+` in Mumbai)** or modest delivery fee adjustments (`+₹5` to `+₹15/order`) to close the `-₹4.69` and `-₹12.34` per-order gaps.
4. **Run a 30-day post-change review** tracking fully loaded CM/order and 4-week retention.

---

## 19. How to Run the Project Locally

<details open>
<summary><b>Step-by-Step Local Setup & Execution</b></summary>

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

</details>

---

## 20. Installation and Dependencies

Dependencies in [requirements.txt](requirements.txt):
- `duckdb>=1.0.0`, `pandas>=2.0.0`, `numpy>=1.26.0`, `scipy>=1.11.0`
- `streamlit>=1.35.0`, `plotly>=5.20.0`
- `requests>=2.31.0`, `tabulate>=0.9.0`, `fpdf2>=2.7.0`, `pytest>=8.0.0`

Environment variables (`.env.example`):
- `OPENAI_API_KEY`: Optional. Enables live LLM SQL generation and narrative synthesis in Page 9.
- `OPENAI_MODEL`: Optional. Defaults to `gpt-4o-mini`.

---

## 21. Testing and Validation

Automated verification in [tests/test_platform.py](tests/test_platform.py) (`pytest -v`, 20 tests passing):
- **Data Quality:** Verifies `raw_orders` (`340,249`) vs `delivered_orders` (`316,981`), 8-check audit table, canonical cities, and UTC-to-IST reclassification.
- **Financial & Filter Consistency:** Validates Night vs. Day P&L, zero-order store-night fixed cost allocation, city break-even math, and 10+ global filter combinations.
- **12 Business Questions:** Executes all 12 queries in `sql/business_queries.sql` against `zippto.duckdb` and asserts non-null outputs.
- **Experiment & Forecasting:** Validates SRM, W1–W8 placebo, customer-level Welch CIs, edge cases, and chronological forecast metrics.
- **SQL Security:** Confirms `validate_readonly_sql` blocks `DROP`, `INSERT`, `read_csv`, `read_parquet`, unapproved tables, and multiple statements while permitting approved CTE/SELECT queries.
- **Verification Scope:** Automated tests verify the deterministic fallback mode and AST SQL validator; live OpenAI API calls (`OPENAI_API_KEY`) require a valid user-supplied key and are not exercised in offline test runs.

---

## 22. Deployment Instructions

A public instance is hosted on **Streamlit Community Cloud** at [https://zippto-night-owl-avvd8tk3ybcnc88anrenh7.streamlit.app/](https://zippto-night-owl-avvd8tk3ybcnc88anrenh7.streamlit.app/) (live browser rendering should be verified directly in your browser after any new push).

1. Push the repository (`data/`, `src/`, `genai/`, `sql/`, `app.py`, `.streamlit/config.toml`, `requirements.txt`) to GitHub.
2. Connect the repository in Streamlit Community Cloud with main file `app.py`.
3. Optionally add `OPENAI_API_KEY` and `OPENAI_MODEL` under **App Settings → Secrets** (`st.secrets`).
4. On startup, `src/database.py` resolves relative paths automatically and ensures `zippto.duckdb` is available.

---

## 23. Important Assumptions and Limitations

- **Fixed Store Cost Allocation:** `₹2,300/store/night` is allocated across all `16 × 56` active night-enabled store-nights; store-specific fixed schedules or partial-hour staffing flexibilities are not in the dataset.
- **Experiment Horizon:** The A/B test spans 8 post-launch weeks (Weeks 9–16) across 4 cities; long-term retention beyond 16 weeks and elasticity in new cities are unobserved.
- **Forecasting Scope:** Post-launch history spans 56 days (8 weeks), limiting detection of monthly/annual seasonality and reflecting demand during the Free Delivery experiment.
- **Observational Customer Analysis:** Daytime ordering comparisons between night-active and day-only users are associative and subject to self-selection bias.

---

## 24. Future Improvements

- **Minimum Basket Pilot:** Test `₹499+` (Bengaluru) and `₹529+` (Mumbai) thresholds in a controlled experiment to measure basket elasticity vs. conversion impact.
- **Dynamic Store Hours:** Evaluate closing `02:00–03:59 IST` in lower-volume hubs if fixed store costs scale with operating hours.
- **Automated Forecast Retraining:** Extend chronological backtesting to SARIMA/Prophet once 16+ weeks of post-launch history accumulate.

---

## 25. Author and Project Links

- **Author:** Vankudoth Sunil Kumar
- **Live Application:** [https://zippto-night-owl-avvd8tk3ybcnc88anrenh7.streamlit.app/](https://zippto-night-owl-avvd8tk3ybcnc88anrenh7.streamlit.app/)
- **GitHub Repository:** [https://github.com/Vankudoth-Sunil-Kumar/zippto-night-owl-genai-analytics](https://github.com/Vankudoth-Sunil-Kumar/zippto-night-owl-genai-analytics)
- **Reports & Documentation:** [Full Report (PDF)](Zippto_Night_Owl_Report.pdf) | [Full Report (MD)](REPORT.md) | [CFO Memo (PDF)](CFO_Executive_Memo.pdf) | [CFO Memo (MD)](CFO_Executive_Memo.md) | [Data Dictionary](docs/DATA_DICTIONARY.md)
- **License:** [MIT License](LICENSE)
