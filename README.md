# 🦉 Zippto Night Owl – GenAI Analytics Platform

**India AI Open 2026 · Round 2 · Data Analyst (Gen AI) Build**

An end-to-end analytical platform and GenAI Business Analyst built on **DuckDB**, **Python**, **SciPy**, **Plotly**, and **Streamlit** to evaluate whether Zippto's midnight-to-4 AM delivery service and free-delivery A/B experiment are making or losing money.

- **GitHub Repository:** https://github.com/Vankudoth-Sunil-Kumar/zippto-night-owl-genai-analytics
- **Live Dashboard:** Deployable directly on Streamlit Community Cloud (`app.py`) with zero external dependencies.

---

## Architecture

```
Raw CSV/JSON (data/orders.csv, customers.csv, stores.csv, riders.csv, experiment_assignment.csv, cost_sheet.json)
   │
   ▼
Python Data Cleaning (src/cleaning.py & scripts/rebuild_db.py)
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
   ├── Customer-Level Welch's t-test & Novelty Decay (src/experiment.py)
   └── AST-Validated Read-Only SQL & GenAI Assistant (genai/assistant.py, genai/query_tools.py)
   │
   ▼
6-Page Dark-Navy SaaS Dashboard (app.py)
```

---

## Key Findings

1. **Night Orders Lose ₹24.36/Order Overall (vs. +₹94.88/Order During the Day):**
   - Night variable margin is positive (**+₹45.87/order**), but the **₹2,300/store/night** fixed cost across 16 night-enabled stores × 56 operating nights (**₹2,060,800**) drags net contribution margin to **-₹24.36/order**.
2. **Hyderabad (-₹54.67/order) & Gurugram (-₹53.49/order) Drive Losses:**
   - **Bengaluru (-₹4.69/order)** and **Mumbai (-₹12.34/order)** are near breakeven.
3. **Free-Delivery Experiment Destroys Customer-Level Margin & Decays to Zero:**
   - Across `n = 42,000` assigned users (SRM $p = 0.3389$), night orders/user rose **+14.85%** ($p = 1.66 \times 10^{-10}$), but weekly lift decayed from **+36.57% (Week 9)** to **-0.03% (Week 16)**.
   - **Night Contribution Margin / Assigned User** worsened by **-₹12.73/user** (-₹23.36 vs. -₹10.62, $p = 7.31 \times 10^{-54}$).
4. **No Daytime Halo Effect:**
   - Night-active users placed **3.44** day orders/user vs. **3.97** for day-only users.

---

## Dashboard Pages & Demonstration Workflow

1. **Page 1 — Executive Overview:** Inspect global KPIs, city Net GMV, Night vs. Day split, the 12 Challenge Questions, and the Data Quality Audit table.
2. **Page 2 — Profitability & Unit Economics:** Filter by city, week range, or date range to see fixed night-store costs (`₹2,300/store/night`), city break-even orders, hourly margin curve, and store-level P&L.
3. **Page 3 — Customer Intelligence:** Compare Night-Active vs. Day-Only segments and order frequency buckets.
4. **Page 4 — A/B Experiment Analysis:** Review customer-level Welch's t-tests (including zero-order users and Contribution Margin / Assigned User), 95% CIs, weekly novelty decay, and city-level impact.
5. **Page 5 — Operations Analytics:** Analyze hourly load, on-time delivery %, and the 4-week night demand forecast.
6. **Page 6 — GenAI Business Analyst:** Ask natural-language questions (e.g., *"Is free delivery actually profitable?"*, *"What happens if rider costs increase by 10%?"*) backed by AST-validated read-only DuckDB SQL.

---

## Reproducibility & Database Rebuild

The raw dataset (`data/`) and `zippto.duckdb` are both included in this repository. To rebuild `zippto.duckdb` from scratch:

```bash
pip install -r requirements.txt
python scripts/rebuild_db.py
pytest -v
streamlit run app.py
```

- **Live GenAI Mode vs. Fallback Mode:** Set `OPENAI_API_KEY` in `.env` (or Streamlit Secrets). When unset, Page 6 runs in a clearly labelled **Deterministic Fallback Mode** using live DuckDB queries.
- **Additional Docs:** See [REPORT.md](REPORT.md) for the CFO Memo & 12 Questions, [docs/WALKTHROUGH_PREP.md](docs/WALKTHROUGH_PREP.md) for walkthrough notes, and [docs/DEPLOYMENT_CHECKLIST.md](docs/DEPLOYMENT_CHECKLIST.md) for deployment steps.

---

## Project Limitations
- Demand forecasting on Page 5 uses a simple linear trend over Weeks 9–16 and does not model seasonality or promo shocks.
- Customer-level experiment inference treats all 42,000 assigned users equally; fixed night-store costs are allocated uniformly across assigned users in scope for per-user contribution margin.
