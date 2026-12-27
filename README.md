<div align="center">

# 🦉 Zippto Night Owl — GenAI Analytics Platform

**India AI Open 2026 · Round 2 · Data Analyst (Gen AI) Build**

*Settling the midnight-to-4 AM profitability debate with DuckDB, customer-level causal inference, time-series forecasting, and AST-validated GenAI.*

[![Live App](https://img.shields.io/badge/Live_Dashboard-Streamlit_Cloud-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](https://zippto-night-owl-avvd8tk3ybcnc88anrenh7.streamlit.app/)
[![GitHub Repo](https://img.shields.io/badge/GitHub-Repository-181717?style=for-the-badge&logo=github&logoColor=white)](https://github.com/Vankudoth-Sunil-Kumar/zippto-night-owl-genai-analytics)
[![License: MIT](https://img.shields.io/badge/License-MIT-3B82F6?style=for-the-badge)](LICENSE)
[![Tests](https://img.shields.io/badge/Pytest-20%2F20_Passed-10B981?style=for-the-badge&logo=pytest&logoColor=white)](#reproducibility-security--testing)

[🚀 Live Dashboard](https://zippto-night-owl-avvd8tk3ybcnc88anrenh7.streamlit.app/) · [📄 Full Report (PDF)](Zippto_Night_Owl_Report.pdf) · [📑 CFO Decision Memo (PDF)](CFO_Executive_Memo.pdf) · [📘 Data Dictionary](docs/DATA_DICTIONARY.md)

</div>

---
## 🏗️ System Architecture

```mermaid
flowchart LR
    A["Raw CSV & JSON<br/>(340,249 rows)"] --> B["Python Cleaning ETL<br/>src/cleaning.py"]
    B --> C[("DuckDB Warehouse<br/>zippto.duckdb<br/>316,981 Delivered Orders")]
    C --> D["Unit Economics & Break-Even<br/>src/metrics.py"]
    C --> E["12 Questions, Cohorts & Forecast<br/>src/analytics.py"]
    C --> F["Customer-Level A/B Engine<br/>src/experiment.py"]
    C --> G["AST-Validated GenAI SQL<br/>genai/query_tools.py"]
    D & E & F & G --> H["10-Section Responsive SaaS UI<br/>app.py + PDF Export"]
```

---

## 📌 Executive Summary

Zippto launched **Night Owl** (`00:00–03:59 IST` delivery) across 4 cities (16 night-enabled stores) and ran an 8-week free-delivery A/B test on `42,000` customers. Using `340,249` raw order rows cleaned into `316,981` validated delivered orders, this platform answers the CFO's core question:

> **Decision:** **End the blanket free-delivery experiment immediately.** Keep Night Owl open **only in Bengaluru and Mumbai** with a `+₹15` delivery fee (or `₹499+` / `₹529+` free-delivery cart threshold), and **pause Hyderabad and Gurugram** until order density doubles or stores consolidate.

| Metric / Segment | Day (`04:00–23:59 IST`) | Night (`00:00–03:59 IST`) | Key Insight |
| :--- | :---: | :---: | :--- |
| **Post-Launch Orders (W9–W16)** | `144,383` (`83.11%`) | `29,343` (`16.89%`) | `0` pre-launch night orders |
| **Average Order Value (GMV)** | `₹575.30` | `₹475.08` | Smaller late-night baskets |
| **On-Time Delivery %** | `66.58%` | `80.31%` | Faster night roads, higher rider cost (`₹58` vs `₹34–42`) |
| **Variable Margin / Order** | `+₹94.88` | `+₹45.87` | Night orders are variable-margin positive |
| **Fixed Night-Store Cost** | `₹0.00` | `₹2,060,800` (`₹70.23/order`) | `16 stores × 56 nights × ₹2,300/night` |
| **Net Contribution Margin / Order** | **`+₹94.88`** | **`-₹24.36`** | **Fixed overhead drives net night losses** |

---

## 🏙️ City-Level Night Profitability & Break-Even Levers

| City | Night Orders | Var. Margin / Order | Fixed Cost / Order | Net CM / Order | Actual Orders / Store-Night | Break-Even Orders / Store-Night | Break-Even Extra Fee / Order | Break-Even Cart GMV |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Hyderabad** | `5,061` | `+₹47.12` | `₹101.80` | **`-₹54.67`** | `22.59` | `48.81` | `+₹54.67` | `₹726.73` |
| **Gurugram** | `5,239` | `+₹44.85` | `₹98.34` | **`-₹53.49`** | `23.39` | `51.28` | `+₹53.49` | `₹714.52` |
| **Mumbai** | `8,973` | `+₹45.08` | `₹57.42` | **`-₹12.34`** | `40.06` | `51.02` | `+₹12.34` | `₹529.03` |
| **Bengaluru** | `10,070` | `+₹46.47` | `₹51.16` | **`-₹4.69`** | `44.96` | `49.49` | `+₹4.69` | `₹498.65` |

---

## 🧪 A/B Experiment Readout (`n = 42,000` Assigned Customers)

- **Randomization & Placebo Validated:** `21,098` (`free_delivery`) vs `20,902` (`control`) — SRM $p = 0.3389$; Pre-period W1–W8 placebo orders/user: `3.4076` vs `3.4141` (`-0.19%`, $p = 0.8257$).
- **Novelty Decay:** Overall night orders/user rose **+14.85%** ($p = 1.66 \times 10^{-10}$), but weekly lift decayed at **-4.26%/week** ($R^2 = 0.8145$, $p = 0.00215$), dropping from **+36.57% (W9)** to **-0.03% (W16, $p = 0.994$)**.
- **Margin Destruction:** **Night Contribution Margin / Assigned User** worsened by **-₹12.73/user** (`-₹23.36` vs `-₹10.62`, 95% CI `[-14.35, -11.12]`, $p = 7.31 \times 10^{-54}$).

---

## 🖥️ 10-Section Enterprise Dashboard

| Section | Purpose & Key Capabilities |
| :--- | :--- |
| **1. Executive Overview** | Headline KPIs with baseline deltas, Revenue vs. Variable Margin trend, and all **12 Business Questions** |
| **2. Data Quality Center** | Raw vs. cleaned funnel (`340,249 → 316,981`), `6,776` UTC-to-IST night-trap audit, and `PASS` indicators |
| **3. Unit Economics** | Contribution-margin waterfall, weekday margin, rider/store cost sensitivity, and **Interactive Break-Even Simulator** |
| **4. City Profitability** | City ranking, break-even levers, **City × Hour profitability heatmap**, and store-level P&L drill-down |
| **5. Night vs Day Analysis** | Hourly order volume, on-time SLA curve (`80.31%` vs `66.58%`), and hourly variable margin |
| **6. Experiment Lab** | Customer-level Welch's t-tests (`n=42,000`), SRM & W1–W8 placebo checks, weekly 95% CIs, and dynamic recommendation |
| **7. Customer Behaviour *(Bonus A)*** | Daytime order comparison (`3.44` vs `3.97`) with Welch's t-test, selection-bias note, and **cohort retention heatmap** |
| **8. Demand Forecast *(Bonus B)*** | Time-based holdout validation (`MAE`, `RMSE`, `MAPE`), weekly & daily 4-week forecasts with 95% PIs, and city forecasts |
| **9. Ask-the-Data AI *(Bonus C)*** | Natural-language Q&A with DuckDB AST-validated read-only SQL, dynamic `%` simulation, and labelled Live vs. Fallback modes |
| **10. CFO Decision Center** | 1-page CFO Decision Memo, first-person AI Judgment (M7), and **1-click Export to PDF** |

---

## ⚙️ Reproducibility, Security & Testing

<details>
<summary><b>Click to expand local setup, database rebuild, and pytest commands</b></summary>

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Rebuild DuckDB warehouse from raw data/ files
python scripts/rebuild_db.py

# 3. Run all 20 automated tests (cleaning, economics, 10 filter scenarios, SQL security, PDF)
pytest -v

# 4. Launch the 10-section dashboard locally
streamlit run app.py
```

- **Environment Variables:** Copy `.env.example` to `.env` and set `OPENAI_API_KEY` for Live LLM mode on Page 9. When unset, Page 9 runs in a clearly labelled **Deterministic Fallback Mode**.
- **SQL Security:** `genai/query_tools.py` parses every generated query via DuckDB's native `json_serialize_sql` AST, enforces an `APPROVED_TABLES` allowlist, and blocks all table functions (`read_csv_auto`, `glob`, `duckdb_secrets`) and write/DDL statements.

</details>

---
## 📑 License 
- **License:** Released under the [MIT License](LICENSE) (`Copyright (c) 2026 Vankudoth Sunil Kumar`). Third-party datasets and Python packages preserve their respective licenses.

## ⚠️ Limitations 

- **Forecasting:** Uses OLS linear trend and Seasonal Naive over 8 post-launch weeks; does not isolate seasonal holidays or the decaying free-delivery experiment shock.
- **Observational Halo:** Daytime order differences between night-active and day-only users are observational associations subject to selection bias, not causal proof.
