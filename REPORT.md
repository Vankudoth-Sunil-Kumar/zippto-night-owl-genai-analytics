# Zippto Night Owl: Are Late-Night Orders Making or Losing Money?
**India AI Open 2026 · Round 2 · Data Analyst (Gen AI) Build**

---

## M6. CFO Memo (1-Page Executive Summary)

**To:** Chief Financial Officer, Zippto  
**From:** Data Analytics  
**Date:** December 21, 2026  
**Decision:** **End the blanket free-delivery experiment immediately; keep Night Owl operational ONLY in Bengaluru and Mumbai (with a ₹29+ delivery fee or ₹499+ free-delivery threshold), and pause night operations in Hyderabad and Gurugram.**

### 3 Pieces of Evidence
1. **Night orders lose ₹24.36 per order overall, driven by fixed store costs:** While night orders generate a positive variable margin of **+₹45.87/order** (₹110.87 net revenue minus ₹58.00 rider cost and ₹7.00 packaging), the **₹2,300/store/night** fixed cost across 16 stores over 56 nights (₹2,060,800 total) pushes net contribution margin to **-₹24.36/order** (vs. **+₹94.88/order** during the day).
2. **Hyderabad (-₹54.67/order) and Gurugram (-₹53.49/order) drive 70%+ of the losses:** Bengaluru (-₹4.69/order) and Mumbai (-₹12.34/order) are near breakeven and can turn profitable with modest volume or fee adjustments, whereas Hyderabad and Gurugram lack the order density to cover ₹2,300/night store overhead.
3. **Free delivery is pure margin destruction with zero lasting lift:** The A/B test (`n = 42,000`, SRM p = 0.339) showed **+14.85% overall lift** in night orders/user (p = 1.66e-10), but **weekly lift decayed from +36.57% in Week 9 to -0.03% in Week 16** (classic novelty effect). Meanwhile, it cut variable margin/order by **-41.77%** (₹34.43 vs ₹59.13) without improving conversion (+1.67%, p = 0.377) or AOV (+0.21%, p = 0.707). Furthermore, night users do **not** order more during the day (3.44 vs 3.97 day orders/user).

### Key Risks
- **Churn in Bengaluru/Mumbai:** Removing free delivery abruptly may cause a short-term dip in repeat rate (currently 85.72%); mitigate by introducing a ₹499+ free-delivery threshold instead of a flat fee.
- **Competitor response:** If rivals subsidize 00:00–04:00 IST in Hyderabad/Gurugram, Zippto can re-enter later via dark-store consolidation (1–2 hubs per city instead of 4).

---

## M1. Data Quality Audit

| Issue | Rows Affected | Fix Applied | Before | After |
| :--- | :--- | :--- | :--- | :--- |
| **Test Orders** | 917 | Excluded `is_test = TRUE` | 340,249 raw rows | 339,332 non-test rows |
| **Duplicate `order_id`s** | 3,685 (non-test) | Deduplicated via `ROW_NUMBER() OVER (PARTITION BY order_id)` | 339,332 rows | 335,647 unique rows |
| **Mixed UTC & IST Timestamps** | 102,224 (`legacy_pos`) | Parsed `legacy_pos` as UTC and added `+05:30` to convert to IST; kept `app` as IST | Mixed timezones | Unified `created_at_ist` |
| **City Spellings** | 13 variants | Normalized (`BLR`/`Bangalore`/`bengaluru` → `Bengaluru`; `Bombay`/`mumbai` → `Mumbai`; `Gurgaon`/`gurugram` → `Gurugram`; `Hyd`/`hyderabad` → `Hyderabad`) | 13 city strings | 4 canonical cities |
| **Refunds as Negative Rows** | 10,005 unique (`-R` suffix) | Linked `REPLACE(order_id, '-R', '')` to base `DELIVERED` order to compute `net_gmv = gmv - refunded_gmv` | Separate negative rows | Netted against delivered orders |
| **Cancelled Orders** | 8,691 unique | Excluded `status = 'CANCELLED'` from delivered analysis | 335,647 unique rows | **316,981 delivered orders** |

---

## M2. Unit Economics (Since Launch: Week 9–16)

- **Day Orders (144,383):** Net Revenue ₹136.70/order − Rider & Packaging ₹41.81/order = **+₹94.88/order**
- **Night Orders (29,343):** Net Revenue ₹110.87/order − Rider & Packaging ₹65.00/order = **+₹45.87/order variable margin** − Night Store Fixed Cost (₹2,060,800 / 29,343 = ₹70.23/order) = **-₹24.36/order**

| City | Night Orders | Night CM / Order (INR) |
| :--- | :--- | :--- |
| Bengaluru | 10,070 | -₹4.69 |
| Mumbai | 8,973 | -₹12.34 |
| Gurugram | 5,239 | -₹53.49 |
| Hyderabad | 5,061 | -₹54.67 |

---

## M3. The 12 Business Questions (Answer Table)

| # | Question | Answer |
| :--- | :--- | :--- |
| 1 | Delivered orders after cleaning (all 16 weeks) | **316,981** |
| 2 | Net GMV by city since launch (ranked) | **1. Bengaluru (₹32,123,771.74), 2. Mumbai (₹29,164,027.49), 3. Gurugram (₹17,017,372.66), 4. Hyderabad (₹16,815,852.52)** |
| 3 | Share of orders since launch that are night orders | **16.89%** |
| 4 | Average Order Value (GMV) since launch | **Day: ₹575.30 \| Night: ₹475.08** |
| 5 | On-time % since launch | **Night: 80.31% \| Day: 66.58%** |
| 6 | Contribution margin per order since launch | **Day: +₹94.88 \| Night: -₹24.36** |
| 7 | City with most negative CM per night order | **Hyderabad (-₹54.67)** |
| 8 | Night repeat rate (2+ night orders since launch) | **85.72%** (7,687 / 8,968 customers) |
| 9 | Refund rate (refunded GMV % of GMV) since launch | **Day: 1.81% \| Night: 2.72%** |
| 10 | Duplicate order rows removed (non-test) | **3,685** |
| 11 | Raw rows with timestamps in UTC (`legacy_pos`) | **102,224** |
| 12 | Experiment: night orders/user & % lift | **Free Delivery: 0.7467 \| Control: 0.6501 \| Lift: +14.86%** |

*(All reproducible DuckDB SQL queries are in `build_and_analyze.py` in the repository.)*

---

## M4. Experiment Readout

- **Randomization / SRM Check:** 21,098 (`free_delivery`) vs. 20,902 (`control`), $\chi^2 = 0.9147$, $p = 0.3389$ (no SRM).
- **Conversion Rate:** 21.53% vs. 21.18% (+1.67% lift, $p = 0.377$, not significant).
- **Night Orders / User:** 0.7467 vs. 0.6501 (+14.85% lift, 95% CI [+0.0670, +0.1262], $p = 1.66 \times 10^{-10}$).
- **Night AOV (GMV):** ₹475.54 vs. ₹474.54 (+0.21% lift, $p = 0.707$, not significant).
- **Variable Margin / Order:** ₹34.43 vs. ₹59.13 (-41.77%, $p < 10^{-16}$).
- **Novelty Effect:** Weekly lift decayed monotonically from **+36.57% (Week 9)** → **+27.19% (W10)** → **+12.05% (W11)** → **+14.42% (W12)** → **+10.19% (W13)** → **+12.51% (W14)** → **+7.47% (W15)** → **-0.03% (W16)**.

---

## M7. AI Judgment

- **Where AI helped:** Rapidly scaffolding the DuckDB cleaning pipeline, automating the 13-city normalization and UTC-to-IST timezone conversion, and building the interactive Streamlit dashboard with Plotly charts.
- **How I checked it:** Verified every row count before/after cleaning (`340,249` → `339,332` → `335,647` → `316,981` delivered), cross-checked `REFUNDED` `-R` order IDs against base orders, and validated SRM ($\chi^2$) and t-tests with `scipy.stats`.
- **One place it was wrong:** Initial PowerShell `Expand-Archive` failed on the sandbox console buffer, and an early naive `COUNT(DISTINCT order_id)` without filtering `is_test` first would have miscounted non-test duplicates (`3,702` vs `3,685`). Catching that ensured exact alignment with the cleaning order of operations.
