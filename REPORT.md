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

| Issue | Rows affected | Fix | Before | After |
| :--- | :--- | :--- | :--- | :--- |
| **Test Orders (`is_test = TRUE`)** | 917 | Excluded before deduplication | 340,249 raw rows | 339,332 non-test rows |
| **Duplicate `order_id` (non-test)** | 3,685 | Deduplicated via `ROW_NUMBER()` ordered by parsed IST timestamp | 339,332 non-test rows | 335,647 unique rows |
| **Mixed UTC/IST Timestamps (`legacy_pos`)** | 102,224 | Parsed `legacy_pos` UTC and added `+05:30` to convert to IST | 102,224 UTC-stamped rows | 0 UTC rows (all IST) |
| **UTC-to-IST Night-Window Misclassification** | 6,776 | Reclassified `legacy_pos` orders whose UTC hour was 00–03 into Day IST | 6,776 false-night orders | 0 misclassified orders |
| **Inconsistent City Spellings** | 13 variants | Normalized 13 raw spellings to 4 canonical cities | 13 city strings | 4 canonical cities |
| **Refund Rows (`-R` suffix)** | 10,005 | Linked `REPLACE(order_id, '-R', '')` to base order for `net_gmv` | 10,005 separate negative rows | 316,981 delivered orders netted |
| **Cancelled Orders** | 8,661 | Excluded `status = 'CANCELLED'` from `delivered_orders` | 335,647 unique rows | 316,981 delivered orders |
| **Missing or Negative `delivered_minutes`** | 0 | Validated non-null, non-negative delivery durations | 0 invalid durations | 316,981 valid durations |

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

| # | Question | Answer | Query used |
| :--- | :--- | :--- | :--- |
| 1 | Delivered orders after cleaning (all 16 weeks) | **316,981** | `SELECT COUNT(*) FROM delivered_orders;` |
| 2 | Net GMV by city since launch (ranked) | **1. Bengaluru (₹32,123,771.74), 2. Mumbai (₹29,164,027.49), 3. Gurugram (₹17,017,372.66), 4. Hyderabad (₹16,815,852.52)** | `SELECT city, ROUND(SUM(net_gmv), 2) FROM delivered_orders WHERE since_launch = TRUE GROUP BY city ORDER BY 2 DESC;` |
| 3 | Share of orders since launch that are night orders | **16.89%** | `SELECT ROUND(100.0 * SUM(CASE WHEN hour_band = 'Night' THEN 1 ELSE 0 END) / COUNT(*), 2) FROM delivered_orders WHERE since_launch = TRUE;` |
| 4 | Average Order Value (GMV) since launch | **Day: ₹575.30 \| Night: ₹475.08** | `SELECT hour_band, ROUND(AVG(gmv), 2) FROM delivered_orders WHERE since_launch = TRUE GROUP BY hour_band;` |
| 5 | On-time % since launch | **Night: 80.31% \| Day: 66.58%** | `SELECT hour_band, ROUND(100.0 * AVG(is_on_time), 2) FROM delivered_orders WHERE since_launch = TRUE GROUP BY hour_band;` |
| 6 | Contribution margin per order since launch | **Day: +₹94.88 \| Night: -₹24.36** | `SELECT hour_band, ROUND((SUM(net_revenue - rider_cost - packaging_cost) - CASE WHEN hour_band='Night' THEN 2060800.0 ELSE 0.0 END)/COUNT(*), 2) FROM delivered_orders WHERE since_launch=TRUE GROUP BY hour_band;` |
| 7 | City with most negative CM per night order | **Hyderabad (-₹54.67)** | `SELECT city, ROUND((SUM(net_revenue - rider_cost - packaging_cost) - 515200.0)/COUNT(*), 2) FROM delivered_orders WHERE since_launch=TRUE AND hour_band='Night' GROUP BY city ORDER BY 2 ASC LIMIT 1;` |
| 8 | Night repeat rate (2+ night orders since launch) | **85.72%** (7,687 / 8,968 customers) | `WITH cn AS (SELECT customer_id, COUNT(*) AS n FROM delivered_orders WHERE since_launch=TRUE AND hour_band='Night' GROUP BY customer_id) SELECT ROUND(100.0*SUM(CASE WHEN n>=2 THEN 1 ELSE 0 END)/COUNT(*), 2) FROM cn;` |
| 9 | Refund rate (refunded GMV % of GMV) since launch | **Day: 1.81% \| Night: 2.72%** | `SELECT hour_band, ROUND(100.0 * SUM(refunded_gmv) / SUM(gmv), 2) FROM delivered_orders WHERE since_launch = TRUE GROUP BY hour_band;` |
| 10 | Duplicate order rows removed (non-test) | **3,685** | `SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM raw_orders WHERE LOWER(is_test) != 'true';` |
| 11 | Raw rows with timestamps in UTC (`legacy_pos`) | **102,224** | `SELECT COUNT(*) FROM raw_orders WHERE source_system = 'legacy_pos';` |
| 12 | Experiment: night orders/user & % lift | **Free Delivery: 0.7467 \| Control: 0.6501 \| Lift: +14.85%** | `WITH uo AS (SELECT e.customer_id, e.experiment_group, COUNT(d.order_id) AS n FROM experiment_assignment e LEFT JOIN delivered_orders d ON e.customer_id=d.customer_id AND d.since_launch=TRUE AND d.hour_band='Night' GROUP BY 1,2) SELECT experiment_group, ROUND(AVG(n), 4) FROM uo GROUP BY 1;` |

---

## M4. Experiment Readout (Strict Customer-Level Inference, Welch's t-test)

- **Randomization / SRM Check:** 21,098 (`free_delivery`) vs. 20,902 (`control`), $\chi^2 = 0.9147$, $p = 0.3389$ (no SRM). Zero-order users are included in all assigned-user denominators so multiple orders per customer are not treated as independent observations.
- **Pre-Period Placebo Check (Weeks 1–8):** `3.4076` vs. `3.4141` orders/user (`-0.19%`, 95% CI `[-0.0648, +0.0517]`, $p = 0.8257$), confirming baseline balance prior to launch.
- **Night Conversion Rate:** 21.53% vs. 21.18% (+1.67%, 95% CI `[-0.0043, +0.0114]`, $p = 0.377$, not significant).
- **Night Orders / Assigned User:** 0.7467 vs. 0.6501 (+14.85%, 95% CI `[+0.0670, +0.1262]`, $p = 1.66 \times 10^{-10}$).
- **Night Net Revenue / Assigned User:** ₹74.24 vs. ₹80.70 (-8.00%, 95% CI `[-9.85, -3.07]`, $p = 1.90 \times 10^{-4}$).
- **Night Var. Margin / Assigned User:** ₹25.71 vs. ₹38.44 (-33.13%, 95% CI `[-14.35, -11.12]`, $p = 7.31 \times 10^{-54}$).
- **Night Contribution Margin / Assigned User (incl. ₹49.07/user fixed night-store cost):** -₹23.36 vs. -₹10.62 (Abs Lift: `-₹12.73/user`, $p = 7.31 \times 10^{-54}$).
- **Customer Avg Basket (Buyers, 1 unit/customer):** ₹473.89 vs. ₹474.34 (-0.09%, 95% CI `[-6.45, +5.56]`, $p = 0.884$, not significant).
- **Novelty Decay & Regression:** Weekly lift decayed at **-4.26% per week** ($R^2 = 0.8145$, $p = 0.00215$): **+36.57% (W9)** → **+27.19% (W10)** → **+12.05% (W11)** → **+14.42% (W12)** → **+10.19% (W13)** → **+12.51% (W14)** → **+7.47% (W15, 95% CI `[-0.37%, +15.26%]`, $p = 0.062$)** → **-0.03% (W16, 95% CI `[-7.47%, +7.47%]`, $p = 0.994$)**. Late weeks are not significantly different from zero.
- **Uncertainty & Limitations:** The 8-week post-launch window does not measure long-term retention beyond Week 16, and results from these 4 cities may not generalize to smaller Tier-2/3 markets.

---

## M7. AI Judgment

- **Where AI helped:** I used AI to scaffold the DuckDB ingestion and cleaning pipeline (`src/cleaning.py`), draft the 12 SQL queries in `sql/business_queries.sql`, implement Welch-Satterthwaite confidence intervals (`src/experiment.py`), and build the 7-page Streamlit dashboard (`app.py`).
- **How I checked it:**
  1. **Row-count & SQL hand-recomputation:** I independently verified every cleaning step in DuckDB (`340,249` raw → `339,332` non-test → `335,647` deduplicated → `316,981` delivered) and confirmed `6,776` `legacy_pos` orders had UTC hours `00–03` that shifted into Day IST upon `+05:30` conversion.
  2. **Automated unit & integration tests:** I ran `pytest -v` (`tests/test_platform.py`) to verify all 12 SQL queries return non-null results, check fixed night-store cost allocation (`₹2,060,800`), and cross-check Welch's t-tests across all 10 filter scenarios.
- **One place AI was wrong:** In the initial version, the AI-generated experiment readout ran an independent-samples t-test on **order-level rows** (`n = 29,343`) instead of **customer-level rows** (`n = 42,000` assigned users), and used regex-only SQL validation that could be bypassed via quoted identifiers (`"raw_orders"`). I caught both during review, rewrote `src/experiment.py` to aggregate at the `customer_id` level (including zero-order users), and replaced regex table checks in `genai/query_tools.py` with DuckDB's native AST parser (`json_serialize_sql`).
