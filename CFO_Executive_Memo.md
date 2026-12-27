# Ziptto Night Owl — Executive CFO Decision Memo

## 1. Executive Decision
**Night demand covers direct variable costs (+₹45.87/order), but blanket free delivery and low-density cities drive a -₹714,893 net loss; halt free delivery and pause Hyderabad and Gurugram.**

- **To:** Chief Financial Officer, Ziptto  
- **From:** Data Analytics Team  
- **Subject:** Late-Night Delivery Economics and Strategic Recommendation  
- **Reporting Period:** Post-Launch Window, Weeks 9–16 (28 Sep – 22 Nov 2026; 56 operating nights across 16 night-enabled stores; full cleaned dataset: 316,981 delivered orders)

**Executive Recommendation:** Immediately terminate blanket free delivery (`-₹12.73` contribution margin per assigned user, $p = 7.31 \times 10^{-54}$). Retain Night Owl (`00:00–03:59 IST`) **only in Bengaluru and Mumbai** under a controlled `₹499+` / `₹529+` free-delivery cart threshold (or `+₹15` night fee) test, and **pause night operations in Hyderabad and Gurugram** unless stores consolidate to 1–2 hubs per city.

---

## 2. Financial Performance at a Glance (Post-Launch: Weeks 9–16)

| Metric | Value | Denominator & Comparison |
| :--- | :--- | :--- |
| **Night Fully Loaded CM / Order** | **-₹24.36** | Per delivered night order (`29,343` orders); Variable Margin `+₹45.87/order` minus `₹70.23/order` fixed store cost |
| **Day Fully Loaded CM / Order** | **+₹94.88** | Per delivered day order (`144,383` orders); `₹0` night-store fixed overhead |
| **Night vs. Day Order Share** | **16.89% / 83.11%** | `29,343` night orders (`00:00–03:59 IST`) vs. `144,383` day orders (`04:00–23:59 IST`) |
| **Night AOV (Gross GMV)** | **₹475.08** | Per delivered night order (vs. Day AOV `₹575.30`, `-₹100.22` smaller basket) |
| **Night Service vs. Refunds** | **80.31% / 2.72%** | On-time SLA (`80.31%` vs. Day `66.58%`); Refund rate (`2.72%` of GMV vs. Day `1.81%`) |

*Note: Per-order margin (`-₹24.36`) uses `29,343` delivered night orders; experiment per-user margin (`-₹23.36` vs. `-₹10.62`) uses `42,000` assigned users.*

---

## 3. What the Data Reveals

1. **Night Economics — Fixed store overhead turns positive variable margin into a net loss:**  
   *Evidence:* Night orders generate `₹110.87/order` net revenue and `+₹45.87/order` variable margin after `₹58.00` rider and `₹7.00` packaging costs, but `₹2,060,800` in fixed night-store costs (`16 stores × 56 nights × ₹2,300`) adds `₹70.23/order`.  
   *Financial Implication:* Every night order loses `-₹24.36` fully loaded (`-₹714,893` total).  
   *Business Consequence:* Volume growth without higher unit contribution or fewer open stores scales losses.

2. **City-Level Differences — Store density separates viable hubs from structural drains:**  
   *Evidence:* Bengaluru (`-₹4.69/order`, `44.96` vs. `49.49` break-even orders/store-night) and Mumbai (`-₹12.34/order`, `40.06` vs. `51.02`) are within `+₹4.69–₹12.34` fee (or `₹499–₹529` cart) of break-even. Hyderabad (`-₹54.67/order`, `22.59` vs. `48.81`) and Gurugram (`-₹53.49/order`, `23.39` vs. `51.28`) drive `78%` of total night losses (`-₹556,922`).  
   *Financial Implication:* Pausing Hyderabad and Gurugram avoids `~₹5.57 lakh` in 8-week losses.  
   *Business Consequence:* Night Owl requires city-by-city governance, not a uniform national footprint.

3. **Customer & Experiment Behaviour — Free delivery produces temporary lift and permanent margin loss:**  
   *Evidence:* Across `42,000` randomized users (SRM $p = 0.3389$; W1–W8 placebo $p = 0.8257$), free delivery raised night orders/user by `+14.85%` ($p = 1.66 \times 10^{-10}$), but weekly lift decayed `-4.26%/week` ($p = 0.00215$) from `+36.57%` (W9) to `-0.03%` (W16, $p = 0.994$). Net CM per assigned user fell `-₹12.73/user` (`-₹23.36` vs. `-₹10.62`, 95% CI `[-14.35, -11.12]`, $p = 7.31 \times 10^{-54}$).  
   *Financial Implication:* Subsidized demand is novelty-driven and margin-destructive.  
   *Business Consequence:* Demand lift alone cannot justify rollout; blanket free delivery must stop.

---

## 4. Strategic Recommendation
- **Stop blanket free delivery immediately** (observed evidence: `-₹12.73/user` CM loss, zero W16 lift).
- **Retain & re-price Bengaluru and Mumbai** via a **proposed 4-week A/B pilot** testing a `₹499+` (Bengaluru) / `₹529+` (Mumbai) free-delivery threshold (or `+₹15` night fee) against control.
- **Pause Hyderabad and Gurugram night operations** until demand density doubles or stores consolidate to 1–2 dark-store hubs per city (reducing fixed store overhead by `50–75%`).

---

## 5. Four-Week Demand Outlook (28-Day Forecast: Weeks 17–20)
- **Predicted 28-Day Night Demand:** `13,450` orders (`95% PI: [11,908, 14,987]`), averaging `480.4/day` (`-5.34%` vs. recent 14-day average of `507.5/day`). Highest-demand city: **Bengaluru**.
- **Model Selection & Validation:** In chronological holdout (`Days 1–42` train, `Days 43–56` test), **Naive (Last-Day)** achieved the lowest error (`MAE 14.93`, `WAPE 2.94%`), outperforming **OLS Linear Trend** (`MAE 22.35`, `WAPE 4.40%`).
- **Operational Implication:** Flat-to-soft demand cannot close the break-even gap organically (`-₹413,474` projected 28-day Net CM at current pricing, `₹780,100` rider cost, `₹1,030,400` fixed store cost).

---

## 6. 30-Day Action Plan

| Timeline | Management Action | Success Metric |
| :--- | :--- | :--- |
| **Immediate** | Terminate blanket free delivery; pause Hyderabad & Gurugram night shifts | Night CM / order (`>= -₹10`) |
| **Week 1–2** | Consolidate rider shift allocation in Bengaluru & Mumbai to match `480/day` outlook | Rider cost / order (`<= ₹58`) |
| **Week 2–3** | Launch `₹499+` (BLR) / `₹529+` (MUM) cart-threshold pilot vs. flat `+₹15` fee | Incremental CM / assigned user |
| **Week 4** | Review pilot contribution & churn (`85.72%` repeat base) for permanent rollout | Fully loaded Night CM (`>= ₹0`) |

---

## 7. Risks & Caveats
- **Fixed Store-Cost Allocation:** `₹2,300/store/night` is applied uniformly across all 56 operating nights; if hourly store staffing is variable, avoidable costs may be lower.
- **Experiment Novelty & Elasticity:** The 8-week test captured initial launch novelty; fee elasticity during steady state requires validation in the Week 2–3 pilot.
- **Forecast & Observational Limits:** Only 8 post-launch weeks are observed (no annual seasonality), and daytime ordering differences (`3.44` vs. `3.97` day orders/user) are observational, not causal.

---

## 8. Final CFO Decision
**End blanket night free delivery immediately, pause Hyderabad and Gurugram night operations to save ~₹5.57 lakh per 8 weeks, and pilot a ₹499+/₹529+ minimum cart threshold in Bengaluru and Mumbai to achieve break-even.**

---

### Validation Note (Source Traceability)
All figures are computed directly from `zippto.duckdb` (`316,981` cleaned delivered orders) via `src/metrics.py` (`get_unit_economics_by_band`, `get_city_night_economics`), `src/experiment.py` (`run_experiment_analysis` — customer-level Welch's $t$-tests on `42,000` assigned users), `src/analytics.py` (`get_forecast_evaluation`, `get_forecast_operational_impact`), and `sql/business_queries.sql` (`Q1–Q12`).
