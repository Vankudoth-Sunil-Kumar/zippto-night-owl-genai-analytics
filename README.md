<div align="center">

# Zippto Night Owl

**Are Late-Night Quick-Commerce Orders Making or Losing Money? Powered by DuckDB & GenAI.**

<p>
  <img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.11+" />
  <img src="https://img.shields.io/badge/DuckDB-1.0%2B-FFF000?style=for-the-badge" alt="DuckDB 1.0+" />
  <img src="https://img.shields.io/badge/Streamlit-1.35%2B-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white" alt="Streamlit 1.35+" />
  <img src="https://img.shields.io/badge/Plotly-5.20%2B-3F4F75?style=for-the-badge" alt="Plotly 5.20+" />
</p>
<p>
  <img src="https://img.shields.io/badge/GenAI-OpenAI%20%26%20Fallback-6366F1?style=for-the-badge" alt="GenAI OpenAI and Fallback" />
  <img src="https://img.shields.io/badge/SQL%20Security-AST%20Guarded-0F766E?style=for-the-badge" alt="SQL Security AST Guarded" />
  <img src="https://img.shields.io/badge/Pytest-20%20Tests-0EA5E9?style=for-the-badge" alt="Pytest 20 Tests" />
  <img src="https://img.shields.io/badge/License-MIT-65A30D?style=for-the-badge" alt="License MIT" />
</p>

<p>
  <a href="https://zippto-night-owl-avvd8tk3ybcnc88anrenh7.streamlit.app/">Live Dashboard</a> &nbsp;·&nbsp;
  <a href="Zippto_Night_Owl_Report.pdf">Full Report (PDF)</a> &nbsp;·&nbsp;
  <a href="CFO_Executive_Memo.pdf">CFO Memo (PDF)</a> &nbsp;·&nbsp;
  <a href="docs/DATA_DICTIONARY.md">Data Dictionary</a> &nbsp;·&nbsp;
  <a href="#architecture">Architecture</a>
</p>

</div>

---

## Executive Summary

**Decision: Halt blanket Free Delivery immediately.**

Night orders (`00:00–03:59 IST`) across Weeks 9–16 (`29,343` of `173,726` delivered orders) earn **`+₹45.87/order`** in variable margin, but **`₹2,300/store/night`** in fixed night-store overhead (`16` stores × `56` nights = `₹2,060,800`, or `₹70.23/order`) turns night delivery into a **`-₹24.36/order`** net loss (`-₹714,893` total). Meanwhile, the Free Delivery experiment lifted orders **`+14.85%`** (`p = 1.66e-10`), then decayed **`-4.26%/week`** to **`-0.03%`** by Week 16 (`p = 0.994`), while losing **`-₹12.73`** in net contribution margin per assigned user (`p = 7.31e-54`).

| Metric (Weeks 9–16) | Night (`00:00–03:59 IST`) | Day (`06:00–23:59 IST`) | Combined Total |
| :--- | :---: | :---: | :---: |
| **Delivered Orders** | `29,343` (`16.89%`) | `144,383` (`83.11%`) | `173,726` |
| **Net Revenue / Order** | `₹110.87` | `₹136.69` | `₹132.33` |
| **Variable CM / Order** | **`+₹45.87`** | **`+₹94.88`** | **`+₹86.60`** |
| **Fixed Store Cost / Order** | `-₹70.23` (`₹2,060,800`) | `₹0.00` | `-₹11.86` |
| **Fully Loaded CM / Order** | **`-₹24.36`** | **`+₹94.88`** | **`+₹74.74`** |
| **Total Contribution Margin** | **`-₹714,893`** | **`+₹13,699,482`** | **`+₹12,984,589`** |
| **On-Time Delivery SLA** | `80.31%` | `66.58%` | `68.90%` |
| **Refund Rate (% of Gross GMV)** | `2.72%` | `1.81%` | `1.94%` |

---

## Architecture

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
<summary>Repository Structure</summary>

```text
zippto-night-owl/
├── .streamlit/config.toml        # Dark navy theme configuration
├── data/                         # Raw CSVs, cost_sheet.json, questions.md, README.md
├── docs/DATA_DICTIONARY.md       # Column-level schema reference
├── genai/                        # assistant.py, prompts.py, query_tools.py (AST validator)
├── scripts/rebuild_db.py         # Reproducible DuckDB warehouse builder
├── sql/business_queries.sql      # Authoritative SQL for all 12 business questions
├── src/                          # cleaning.py, database.py, metrics.py, experiment.py, analytics.py, filters.py, ingestion.py, pdf_export.py
├── tests/test_platform.py        # 20 automated pytest checks
├── app.py                        # 9-page Streamlit dashboard
├── CFO_Executive_Memo.md / .pdf  # One-page CFO decision memo
├── REPORT.md / Zippto_Night_Owl_Report.pdf
├── requirements.txt
└── .env.example
```

</details>

---

## Data Quality & Cleaning

Implemented in `src/cleaning.py` (`get_data_quality_report(con)` — 8/8 checks passing):

| Issue | Rows Affected | Cleaning Approach | Before | After |
| :--- | :---: | :--- | :---: | :---: |
| **Test Orders** (`is_test = TRUE`) | `917` | Excluded before deduplication | `340,249` | `339,332` |
| **Duplicate `order_id`** (non-test) | `3,685` | `ROW_NUMBER()` by parsed IST timestamp | `339,332` | `335,647` |
| **Mixed UTC/IST Timestamps** (`legacy_pos`) | `102,224` | Converted UTC to IST (`+05:30`) | `102,224 UTC` | `0 UTC (all IST)` |
| **UTC-to-IST Night-Window Trap** | `6,715` | Reclassified UTC `00–03` to `05:30–09:29 IST` (Day) | `6,715 false-night` | `0 misclassified` |
| **Inconsistent City Spellings** | `13 variants` | Mapped to `Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad` | `13 strings` | `4 canonical cities` |
| **Refund Rows** (`-R` suffix) | `10,005` | Linked `REPLACE(order_id, '-R', '')` to base order | `10,005 rows` | Netted into `316,981` |
| **Cancelled Orders** | `8,661` | Excluded `status = 'CANCELLED'` | `335,647` | `316,981 delivered` |
| **Missing / Negative `delivered_minutes`** | `0` | Validated non-null, non-negative durations | `0 invalid` | `316,981 valid` |

---

## Unit Economics & City Break-Even

Implemented in `src/metrics.py` (fixed night-store costs include all zero-order store-nights across the active calendar):

```text
Net GMV                     = gmv - refunded_gmv
Net Revenue                 = 0.22 * (net_gmv - discount) + delivery_fee
Variable CM                 = net_revenue - rider_cost - packaging_cost      (packaging_cost = ₹7.00/order)
Night Store Operating Cost  = ₹2,300 * active_night_stores * active_nights
Fully Loaded CM             = Variable CM - Night Store Operating Cost
```

| City | Night Orders | Var. CM / Order | Fixed Cost / Order | Fully Loaded CM / Order | Orders / Store-Night | Break-Even Orders / Store-Night | Break-Even Extra Fee / Order |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Bengaluru** | `10,070` | `+₹46.47` | `₹51.16` | **`-₹4.69`** | `44.96` | `49.49` | `+₹4.69` |
| **Mumbai** | `8,973` | `+₹45.08` | `₹57.42` | **`-₹12.34`** | `40.06` | `51.02` | `+₹12.34` |
| **Gurugram** | `5,239` | `+₹44.85` | `₹98.34` | **`-₹53.49`** | `23.39` | `51.28` | `+₹53.49` |
| **Hyderabad** | `5,061` | `+₹47.12` | `₹101.80` | **`-₹54.67`** | `22.59` | `48.81` | `+₹54.67` |

---

## 12 Business Questions

Implemented in [sql/business_queries.sql](sql/business_queries.sql) and `get_twelve_questions(con)` (`src/analytics.py`):

<details>
<summary>View All 12 Questions & Verified DuckDB Outputs</summary>

| # | Question | Verified Output |
| :---: | :--- | :--- |
| **Q1** | Total validated delivered orders | `316,981` orders |
| **Q2** | Net GMV by city | Bengaluru `₹32.12M`, Mumbai `₹29.16M`, Gurugram `₹17.02M`, Hyderabad `₹16.82M` |
| **Q3** | Night share of post-launch orders | `16.89%` (`29,343` of `173,726`) |
| **Q4** | Gross AOV: Night vs. Day | Night `₹475.08` vs Day `₹575.30` |
| **Q5** | On-time delivery %: Night vs. Day | Night `80.31%` vs Day `66.58%` |
| **Q6** | Fully loaded CM/order: Night vs. Day | Night `-₹24.36` vs Day `+₹94.88` |
| **Q7** | Most negative city per night order | Hyderabad (`-₹54.67/order`) |
| **Q8** | Night repeat rate (2+ night orders) | `85.72%` (`7,687` of `8,968`) |
| **Q9** | Refund rate (% of Gross GMV) | Night `2.72%` vs Day `1.81%` |
| **Q10** | Duplicate `order_id` rows removed | `3,685` rows |
| **Q11** | Raw rows with UTC timestamps | `102,224` rows |
| **Q12** | Experiment lift per assigned user | `0.7467` vs `0.6501` (`+14.86%` rounded SQL; `+14.85%` in `src/experiment.py`, `p = 1.66e-10`) |

</details>

---

## Experiment & Demand Forecast

**Free Delivery A/B Test (`src/experiment.py`, `n = 42,000` customer-level units incl. zero-order users):**
- **Randomization & Placebo:** `21,098` Free Delivery vs `20,902` Control (SRM `p = 0.3389`); Weeks 1–8 placebo `-0.19%` (`p = 0.8257`).
- **Welch's t-tests:** Conversion `21.53%` vs `21.18%` (`p = 0.3773`); Orders/user `0.7467` vs `0.6501` (`+14.85%`, `p = 1.66e-10`); Buyer Avg Basket `₹473.89` vs `₹474.34` (`-0.09%`, `p = 0.8845`); Net CM/user **`-₹23.36` vs `-₹10.62`** (`-₹12.73/user`, 95% CI `[-₹14.35, -₹11.12]`, `p = 7.31e-54`).
- **Novelty Decay:** `-4.26%/week` (`R² = 0.8145`, `p = 0.00215`), decaying from `+36.57%` (W9) to `-0.03%` (W16, `p = 0.994`).

**28-Day Night Demand Forecast (`src/analytics.py`, chronological holdout Train Days 1–42 / Val Days 43–56):**
- Benchmarked 5 models (`Naive (Last-Day)`, `SES`, `7-Day Rolling Avg`, `Seasonal Naive (7-Day)`, `OLS Linear Trend`) on **MAE**, **RMSE**, **WAPE (%)**, and **sMAPE (%)**.
- `Naive (Last-Day)` won (`MAE 14.93`, `RMSE 22.52`, `WAPE 2.94%`, `sMAPE 2.96%`), projecting **`13,450`** night orders (`95% PI [11,908, 14,987]`), or **`480.4/day`** (`-5.34%` vs. 14-day average `507.5/day`).

---

## 9-Page Dashboard & GenAI Safety

`app.py` provides a **9-section** dark-navy Streamlit workspace with persistent sidebar filters (`City`, `Hour Band`, `Experiment Group`, `Week Range` 1–16, `Since Launch Only`, `Date Range`, `Reset Filters`) and `@st.cache_data(ttl=600)` caching:

| Page | Focus | Key Visuals & Outputs |
| :--- | :--- | :--- |
| **1. Executive Overview** | P&L & 12-question hub | 9 KPI cards, Weekly Revenue vs. Variable Margin, Night vs. Day chart, 12-Question table |
| **2. Data Quality Center** | Pipeline audit | `340,249` → `316,981` metrics, 8-row `PASS` audit table |
| **3. Unit Economics** | Cost structure & simulator | Band P&L, Night CM Waterfall, Weekday margin, Sensitivity tables, 4-slider Break-Even Simulator |
| **4. City Profitability** | City & store drill-down | City CM bar chart, City × Hour heatmap, Break-Even table, Store-Level P&L selector |
| **5. Night vs Day Analysis** | SLA vs. margin | Hourly Orders, On-Time Delivery % (`80.31%` vs `66.58%`), Variable CM/Order curve |
| **6. Experiment Lab** | Causal A/B inference | SRM, Placebo, Welch table, Weekly Lift ± 95% CI, City Impact, Dynamic Decision card |
| **7. Customer Behaviour** | Retention & association | Night-Active vs. Day-Only day orders (`3.44` vs `3.97`), Cohort Retention heatmap, bias warning |
| **8. Demand Forecast** | 28-day outlook | 5-model benchmark, Weekly & Daily Forecast (80%/95% PIs), City Weeks 17–20, Ops Impact |
| **9. Ask-the-Data AI** | Natural-language SQL | 5 sample buttons, chat input, Live vs. Fallback badge, filter scope, expandable SQL & table |

**GenAI Security (`genai/query_tools.py` & `genai/assistant.py`):**
- Uses OpenAI (`gpt-4o-mini` via `OPENAI_API_KEY` / `st.secrets`) when configured, or clearly labelled **Deterministic Fallback Mode** when offline.
- `validate_readonly_sql()` parses queries with DuckDB's `json_serialize_sql(?)`, blocks `TABLE_FUNCTION` nodes (`read_csv`, `read_parquet`, `glob`), restricts `BASE_TABLE` access to `APPROVED_TABLES` (`delivered_orders`, `stores`, `experiment_assignment`, `cost_rider_by_hour`, `customers`, `riders`), and enforces `LIMIT 100` in `run_safe_sql()`.

---

## CFO Recommendations

1. **Halt blanket Free Delivery immediately** across all four cities.
2. **Pause or consolidate night hubs in Hyderabad and Gurugram** (`~23` orders/store-night vs `~49–51` break-even).
3. **Test minimum basket thresholds (`₹499+` Bengaluru, `₹529+` Mumbai)** or `+₹5–₹15` fee adjustments, followed by a 30-day review.

---

## Local Setup, Testing & Deployment

```bash
git clone https://github.com/Vankudoth-Sunil-Kumar/zippto-night-owl-genai-analytics.git
cd zippto-night-owl-genai-analytics
python -m venv .venv
.venv\Scripts\activate          # Windows (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
cp .env.example .env            # Optional: set OPENAI_API_KEY for live GenAI mode
python scripts/rebuild_db.py    # Optional: rebuild zippto.duckdb from data/
pytest -v                       # Runs 20 automated tests in tests/test_platform.py
streamlit run app.py
```

**Verification & Limitations:**
- **Tests:** `pytest -v` verifies data cleaning, P&L, filter consistency, all 12 SQL queries, Welch edge cases, forecasting, deterministic fallback, and AST SQL security (**20 passed**; live `OPENAI_API_KEY` calls require a user-supplied key and are not exercised in offline tests).
- **Deployment:** Hosted on Streamlit Community Cloud ([Live Dashboard](https://zippto-night-owl-avvd8tk3ybcnc88anrenh7.streamlit.app/); verify live browser rendering after pushing updates).
- **Assumptions:** Fixed store cost (`₹2,300/store/night`) applies uniformly across `16 × 56` night-enabled store-nights; 8-week post-launch history limits seasonal depth; customer daytime comparisons are observational (self-selection bias).

---

<div align="center">

**Author:** Vankudoth Sunil Kumar &nbsp;·&nbsp; **License:** [MIT](LICENSE) &nbsp;·&nbsp; **Docs:** [REPORT.md](REPORT.md) · [CFO_Executive_Memo.md](CFO_Executive_Memo.md)

</div>
