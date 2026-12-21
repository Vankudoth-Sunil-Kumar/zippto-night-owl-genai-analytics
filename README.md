# 🦉 Zippto Night Owl – GenAI Analytics Platform

**India AI Open 2026 · Round 2 · Data Analyst (Gen AI) Build**

An end-to-end analytical platform and GenAI Business Analyst built on **DuckDB**, **Python**, **SciPy**, **Plotly**, and **Streamlit** to evaluate whether Zippto's midnight-to-4 AM delivery service and free-delivery A/B experiment are making or losing money.

---

## Architecture

```
Raw CSV/JSON (orders, customers, stores, riders, experiment, cost_sheet)
   │
   ▼
Python Data Cleaning (src/cleaning.py)
   ├── Exclude 917 test orders
   ├── Deduplicate 3,685 non-test order_ids
   ├── Convert 102,224 legacy_pos UTC timestamps → IST (+05:30)
   ├── Normalize 13 city variants → 4 canonical cities
   └── Link 10,005 -R refund rows → 316,981 clean delivered orders
   │
   ▼
DuckDB Analytical Warehouse (zippto.duckdb)
   ├── Unit Economics & Break-Even (src/metrics.py)
   ├── 12 Business Questions & Customer Intelligence (src/analytics.py)
   ├── Welch's t-test & Novelty Decay A/B Readout (src/experiment.py)
   └── Read-Only SQL Guardrails & GenAI Assistant (genai/assistant.py)
   │
   ▼
6-Page Dark-Navy SaaS Dashboard (app.py)
```

---

## Key Findings

1. **Night Orders Lose ₹24.36/Order Overall (vs. +₹94.88/Order During the Day):**
   - Night variable margin is positive (**+₹45.87/order**), but the **₹2,300/store/night** fixed cost across 16 night-enabled stores × 56 nights (**₹2,060,800**) drags net contribution margin to **-₹24.36/order**.
2. **Hyderabad (-₹54.67/order) & Gurugram (-₹53.49/order) Drive Losses:**
   - **Bengaluru (-₹4.69/order)** and **Mumbai (-₹12.34/order)** are near breakeven.
3. **Free-Delivery Experiment Destroys Margin & Decays to Zero:**
   - Overall **+14.85% lift** in night orders/user ($p = 1.66 \times 10^{-10}$, SRM $p = 0.3389$), but weekly lift decayed from **+36.57% (Week 9)** to **-0.03% (Week 16)** while variable margin/order dropped **-41.77%**.
4. **No Daytime Halo Effect:**
   - Night-active users placed **3.44** day orders/user vs. **3.97** for day-only users.

---

## Project Structure

```
zippto-night-owl/
├── app.py                   # 6-page Streamlit SaaS dashboard
├── src/
│   ├── database.py          # Relative-path DuckDB connection manager
│   ├── cleaning.py          # Data quality audit & DuckDB ETL
│   ├── metrics.py           # Unit economics, hourly, city & store P&L
│   ├── analytics.py         # 12 questions, customer intelligence, forecast
│   └── experiment.py        # SRM, Welch's t-test, city breakdown, novelty
├── genai/
│   ├── assistant.py         # OpenAI GenAI analyst + labelled fallback mode
│   ├── prompts.py           # Schema-aware system prompts
│   └── query_tools.py       # Read-only SQL validator & rider simulation
├── sql/
│   └── business_queries.sql # Reproducible DuckDB SQL queries
├── tests/
│   └── test_platform.py     # Pytest suite (cleaning, economics, SQL security)
├── REPORT.md                # Full CFO Report, 12 Questions & AI Judgment
├── requirements.txt
└── .env.example
```

---

## Local Setup & Testing

```bash
pip install -r requirements.txt
pytest -v
streamlit run app.py
```

### Optional: Live GenAI Mode
Copy `.env.example` to `.env` and set `OPENAI_API_KEY`. When unset, Page 6 runs in a clearly labelled **Fallback Mode** using validated DuckDB queries.

---

## Streamlit Cloud Deployment

1. Push repository to GitHub (includes `zippto.duckdb` so the app boots with zero external data dependencies).
2. Deploy on [share.streamlit.io](https://share.streamlit.io) with main file `app.py`.
3. Optionally add `OPENAI_API_KEY` in Streamlit Secrets.
