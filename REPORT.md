# Zippto Night Owl: Are Late-Night Orders Making or Losing Money?
**India AI Open 2026 · Round 2 · Data Analyst (Gen AI) Build**

---

## M6. CFO Memo (1-Page Executive Summary)

**Decision:** **End the blanket free-delivery experiment immediately; keep Night Owl open ONLY in Bengaluru and Mumbai with a +₹15 delivery fee (or ₹499+/₹529+ free-delivery cart threshold), and pause night operations in Hyderabad and Gurugram until order density doubles or stores consolidate.**

### 3 Evidence Points
1. **Night orders are variable-margin positive (+₹45.87/order) but net-contribution negative (-₹24.36/order) due to fixed store overhead:** Across 29,343 post-launch night orders, Net Revenue (`₹110.87/order`) minus Rider (`₹58.00`) and Packaging (`₹7.00`) yields `+₹45.87/order`, but `₹2,060,800` in fixed night-store costs (`16 stores × 56 nights × ₹2,300`) adds `₹70.23/order`, resulting in `-₹714,893.05` total net contribution (`src/metrics.py: get_unit_economics_by_band`).
2. **Bengaluru (-₹4.69/order) and Mumbai (-₹12.34/order) are within reach of break-even, whereas Hyderabad (-₹54.67/order) and Gurugram (-₹53.49/order) are structurally unviable at 4 stores/city:** Bengaluru needs `+₹4.69/order` fee (or `₹498.65` cart GMV, or `49.49` vs `44.96` actual orders/store-night) and Mumbai needs `+₹12.34/order` (or `₹529.03` cart GMV, or `51.02` vs `40.06` orders/store-night). Hyderabad (`22.59` vs `48.81` break-even) and Gurugram (`23.39` vs `51.28` break-even) would require >2× volume or `+₹54/order` fees (`src/metrics.py: get_city_night_economics`).
3. **Free delivery destroys customer-level contribution margin (-₹12.73/user) with zero lasting lift:** Across `42,000` randomized users (SRM $p = 0.3389$), free delivery lifted orders/user by `+14.85%` ($p = 1.66 \times 10^{-10}$), but weekly lift decayed from `+36.57%` (W9) to `-0.03%` (W16) while Night Contribution Margin/Assigned User dropped from `-₹10.62` to `-₹23.36` ($p = 7.31 \times 10^{-54}$, `src/experiment.py: run_experiment_analysis`).

### Key Risks & Assumptions
- **Assumption:** Break-even fee/threshold estimates assume fee changes do not reduce volume beyond the demand elasticity observed in the control vs. free-delivery experiment.
- **Churn after removing free delivery:** Abruptly removing free delivery may trigger short-term churn among repeat night users (`85.72%` repeat rate); mitigate with a `₹499+` (Bengaluru) / `₹529+` (Mumbai) free-delivery threshold.
- **Competitor response:** If rivals subsidize 00:00–04:00 IST in Hyderabad/Gurugram, Zippto can re-enter via 1–2 consolidated dark-store hubs per city instead of 4.
- **Fee elasticity uncertainty & novelty-affected experiment:** The 8-week experiment captured initial novelty rather than steady-state price elasticity.
- **Fixed-cost allocation assumption:** `₹2,300/store/night` is charged for every night-enabled store across all 56 post-launch nights regardless of order volume.

---

## M1. Data Quality Audit

| Issue | Rows Affected | Fix Applied | Before | After |
| :--- | :--- | :--- | :--- | :--- |
| **Test Orders** | 917 | Excluded `is_test = TRUE` | 340,249 raw rows | 339,332 non-test rows |
| **Duplicate `order_id`s** | 3,685 (non-test) | Deduplicated via `ROW_NUMBER() OVER (PARTITION BY order_id)` | 339,332 rows | 335,647 unique rows |
| **Mixed UTC & IST Timestamps** | 102,224 (`legacy_pos`) | Parsed `legacy_pos` as UTC and added `+05:30` to convert to IST; kept `app` as IST | Mixed timezones | Unified `created_at_ist` |
| **City Spellings** | 13 variants | Normalized (`BLR`/`Bangalore`/`bengaluru` → `Bengaluru`; `Bombay`/`mumbai` → `Mumbai`; `Gurgaon`/`gurugram` → `Gurugram`; `Hyd`/`hyderabad` → `Hyderabad`) | 13 city strings | 4 canonical cities |
| **Refunds as Negative Rows** | 10,005 unique (`-R` suffix) | Linked `REPLACE(order_id, '-R', '')` to base `DELIVERED` order to compute `net_gmv = gmv - refunded_gmv` | Separate negative rows | Netted against delivered orders |
| **Cancelled Orders** | 8,661 unique | Excluded `status = 'CANCELLED'` from delivered analysis | 335,647 unique rows | **316,981 delivered orders** |

---

## M2. Unit Economics & City Break-Even (Since Launch: Week 9–16, 56 Operating Nights)

- **Day Orders (144,383):** Gross GMV ₹83,063,651.18 → Net GMV ₹81,559,868.43 → Net Revenue ₹19,736,432.55 (₹136.69/order) − Rider ₹5,026,270.00 − Packaging ₹1,010,681.00 = **+₹94.88/order**.
- **Night Orders (29,343; 0 pre-launch night orders):** Gross GMV ₹13,940,154.26 → Net GMV ₹13,561,155.98 → Net Revenue ₹3,253,201.95 (₹110.87/order) − Rider ₹1,701,894.00 − Packaging ₹205,401.00 = **+₹45.87/order variable margin** − Fixed Store Cost ₹2,060,800.00 (₹70.23/order) = **-₹24.36/order**.

| City | Night Orders | Var. Margin / Order | Fixed Cost / Order | Night CM / Order | Actual Orders / Store-Night | Break-Even Orders / Store-Night | Break-Even Extra Fee / Order | Break-Even Cart GMV |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Hyderabad | 5,061 | +₹47.12 | ₹101.80 | **-₹54.67** | 22.59 | 48.81 | +₹54.67 | ₹726.73 |
| Gurugram | 5,239 | +₹44.85 | ₹98.34 | **-₹53.49** | 23.39 | 51.28 | +₹53.49 | ₹714.52 |
| Mumbai | 8,973 | +₹45.08 | ₹57.42 | **-₹12.34** | 40.06 | 51.02 | +₹12.34 | ₹529.03 |
| Bengaluru | 10,070 | +₹46.47 | ₹51.16 | **-₹4.69** | 44.96 | 49.49 | +₹4.69 | ₹498.65 |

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
| 12 | Experiment: night orders/user & % lift | **Free Delivery: 0.7467 \| Control: 0.6501 \| Lift: +14.85%** |

*(All reproducible DuckDB SQL queries are in `sql/business_queries.sql`, `src/analytics.py`, and `src/metrics.py`.)*

---

## M4. Experiment Readout (Strict Customer-Level Inference, Welch's t-test)

- **Randomization / SRM Check:** 21,098 (`free_delivery`) vs. 20,902 (`control`), $\chi^2 = 0.9147$, $p = 0.3389$ (no SRM). Zero-order users are included in all assigned-user denominators.
- **Night Conversion Rate:** 21.53% vs. 21.18% (+1.67%, 95% CI `[-0.0043, +0.0114]`, $p = 0.377$, not significant).
- **Night Orders / Assigned User:** 0.7467 vs. 0.6501 (+14.85%, 95% CI `[+0.0670, +0.1262]`, $p = 1.66 \times 10^{-10}$).
- **Night Net Revenue / Assigned User:** ₹74.24 vs. ₹80.70 (-8.00%, 95% CI `[-9.85, -3.07]`, $p = 1.90 \times 10^{-4}$).
- **Night Var. Margin / Assigned User:** ₹25.71 vs. ₹38.44 (-33.13%, 95% CI `[-14.35, -11.12]`, $p = 7.31 \times 10^{-54}$).
- **Night Contribution Margin / Assigned User (incl. ₹49.07/user fixed night-store cost):** -₹23.36 vs. -₹10.62 (Abs Lift: `-₹12.73/user`, $p = 7.31 \times 10^{-54}$).
- **Customer Avg Basket (Buyers, 1 unit/customer):** ₹473.89 vs. ₹474.34 (-0.09%, 95% CI `[-6.45, +5.56]`, $p = 0.884$, not significant).
- **Descriptive Order-Level Averages (not independent tests due to within-user clustering):** Free Delivery AOV ₹475.54, Var Margin/Order ₹34.43 vs. Control AOV ₹474.54, Var Margin/Order ₹59.13.
- **Novelty Effect:** Weekly lift decayed monotonically from **+36.57% (Week 9)** → **+27.19% (W10)** → **+12.05% (W11)** → **+14.42% (W12)** → **+10.19% (W13)** → **+12.51% (W14)** → **+7.47% (W15)** → **-0.03% (W16)**.

---

## M7. AI Judgment

- **Where AI helped:** Rapidly scaffolding the DuckDB cleaning pipeline, automating the 13-city normalization and UTC-to-IST timezone conversion, implementing DuckDB AST-based SQL security (`json_serialize_sql`), and building the 6-page Streamlit dashboard.
- **How I checked it:** Verified every row count before/after cleaning (`340,249` → `339,332` → `335,647` → `316,981` delivered), cross-checked `REFUNDED` `-R` order IDs against base orders, and validated Welch-Satterthwaite degrees of freedom and SRM ($\chi^2$) with `scipy.stats`.
- **Where it was caught and corrected:**
  1. Early experiment readout ran an independent-samples t-test on order-level rows (`n = 29,343`), which violated customer-level independence; corrected to strictly customer-level inference (`n = 42,000` assigned users, plus customer-level buyer AOV).
  2. Early regex-based SQL validation could be bypassed via quoted identifiers or nested queries; replaced with DuckDB's native AST parser (`json_serialize_sql`).
