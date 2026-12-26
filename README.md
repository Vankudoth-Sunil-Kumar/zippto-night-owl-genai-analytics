# 🦉 Zippto Night Owl – GenAI Analytics Platform

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

**India AI Open 2026 · Round 2 · Data Analyst (Gen AI) Build**

An end-to-end analytical platform and GenAI Business Analyst built on **DuckDB**, **Python**, **SciPy**, **Plotly**, and **Streamlit** to evaluate whether Zippto's midnight-to-4 AM delivery service and free-delivery A/B experiment are making or losing money.

- **GitHub Repository:** https://github.com/Vankudoth-Sunil-Kumar/zippto-night-owl-genai-analytics
- **Live Dashboard:** https://zippto-night-owl-avvd8tk3ybcnc88anrenh7.streamlit.app/
- **Full Report & CFO Memo:** https://github.com/Vankudoth-Sunil-Kumar/zippto-night-owl-genai-analytics/blob/main/REPORT.md

---

## Architecture

```
Raw CSV/JSON (data/orders.csv, customers.csv, stores.csv, riders.csv, experiment_assignment.csv, cost_sheet.json)
   │
   ▼
Python Data Cleaning (src/cleaning.py & scripts/rebuild_db.py)
   ├── Exclude 917 test orders
   ├── Deduplicate 3,685 non-test order_ids (ordered by parsed IST timestamp)
   ├── Convert 102,224 legacy_pos UTC timestamps → IST (+05:30), catching 6,776 false-night orders
   ├── Normalize 13 city variants → 4 canonical cities
   └── Link 10,005 -R refund rows → 316,981 clean delivered orders
   │
   ▼
DuckDB Analytical Warehouse (zippto.duckdb)
   ├── Unit Economics, Sensitivity & Break-Even Simulator (src/metrics.py)
   ├── 12 Business Questions, Cohorts & Forecast CV (src/analytics.py)
   ├── Customer-Level Welch's t-test, Placebo & Novelty Decay (src/experiment.py)
   ├── CFO Memo PDF Exporter (src/pdf_export.py)
   └── AST-Validated Read-Only SQL & GenAI Assistant (genai/assistant.py, genai/query_tools.py)
   │
   ▼
10-Section Responsive SaaS Dashboard (app.py)
```

---

## Key Findings

1. **Night Orders Lose ₹24.36/Order Overall (vs. +₹94.88/Order During the Day):**
   - Night variable margin is positive (**+₹45.87/order**), but the **₹2,300/store/night** fixed cost across 16 night-enabled stores × 56 operating nights (**₹2,060,800**) drags net contribution margin to **-₹24.36/order**.
2. **Hyderabad (-₹54.67/order) & Gurugram (-₹53.49/order) Drive Losses:**
   - **Bengaluru (-₹4.69/order)** and **Mumbai (-₹12.34/order)** are near break-even (+₹4.69 / +₹12.34 extra fee or ₹499 / ₹529 cart threshold).
3. **Free-Delivery Experiment Destroys Customer-Level Margin & Decays to Zero:**
   - Across `n = 42,000` assigned users (SRM $p = 0.3389$; W1–W8 placebo $p = 0.8257$), night orders/user rose **+14.85%** ($p = 1.66 \times 10^{-10}$), but weekly lift decayed at **-4.26%/week** ($p = 0.00215$) from **+36.57% (W9)** to **-0.03% (W16)**.
   - **Night Contribution Margin / Assigned User** worsened by **-₹12.73/user** (-₹23.36 vs. -₹10.62, $p = 7.31 \times 10^{-54}$).
4. **No Daytime Halo Effect:**
   - Night-active users placed **3.44** day orders/user vs. **3.97** for day-only users (observational association; selection bias applies).

---

## Dashboard Pages (10-Section Enterprise SaaS UI)

1. **Executive Overview:** Headline KPIs with baseline deltas, Revenue vs. Variable Margin trend, and all 12 Business Questions.
2. **Data Quality Center:** Raw vs. cleaned counts (`340,249` → `316,981`) and 8-row Data Quality Audit with PASS indicators.
3. **Unit Economics:** Contribution-margin waterfall, weekday margin, rider/store cost sensitivity, and Interactive CFO Break-Even Simulator.
4. **City Profitability:** City ranking, break-even levers, City × Hour profitability heatmap, and store-level P&L drill-down.
5. **Night vs Day Analysis:** Hourly order load, on-time SLA curve, and hourly variable margin.
6. **Experiment Lab:** Customer-level Welch's t-tests (`n=42,000`), SRM & W1–W8 placebo checks, weekly novelty 95% CIs, and dynamic recommendation.
7. **Customer Behaviour (Bonus A):** Daytime order comparison (`Night-Active` vs `Day-Only`) with Welch's t-test, selection-bias note, and weekly cohort retention.
8. **Demand Forecast (Bonus B):** Time-based model validation (`MAE`, `RMSE`, `MAPE`), weekly & daily 4-week forecasts with 95% PIs, and city forecasts.
9. **Ask-the-Data AI (Bonus C):** Natural-language interface with AST-validated read-only SQL, dynamic % simulation, and labelled Live vs. Fallback modes.
10. **CFO Decision Center:** 1-page CFO Decision Memo, AI Judgment (M7), and 1-click **Export to PDF**.

---

## Reproducibility, Security & Testing

```bash
pip install -r requirements.txt
python scripts/rebuild_db.py
pytest -v
streamlit run app.py
```

- **Security:** `genai/query_tools.py` validates every LLM-generated SQL query using DuckDB's native AST parser (`json_serialize_sql`) + an `APPROVED_TABLES` allowlist. `.env` and `.streamlit/secrets.toml` are gitignored.
- **Additional Docs:** [REPORT.md](REPORT.md), [docs/WALKTHROUGH_PREP.md](docs/WALKTHROUGH_PREP.md), [docs/JUDGE_QA.md](docs/JUDGE_QA.md).

---

## Project Limitations & License
- Demand forecasting uses OLS linear trend and Seasonal Naive over 8 post-launch weeks and does not isolate seasonal holidays or the decaying free-delivery shock.
- Daytime order differences between night-active and day-only users are observational and subject to selection bias.
- **License:** Released under the [MIT License](LICENSE) (`Copyright (c) 2026 Vankudoth Sunil Kumar`). Third-party datasets and Python packages preserve their respective licenses.
