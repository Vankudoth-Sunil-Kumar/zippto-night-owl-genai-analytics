# Submission Quick-Reference Summary

## 3-Line Project Summary (For Submission Form)
Built an end-to-end DuckDB + Streamlit analytics platform and AST-validated GenAI Business Analyst for Zippto Night Owl (`316,981` cleaned delivered orders). Found night orders lose `₹24.36/order` due to `₹2,300/store/night` fixed costs (led by Hyderabad `-₹54.67` and Gurugram `-₹53.49`), and the free-delivery experiment decays from `+36.6%` to `-0.03%` by Week 16 while destroying `-₹12.73` contribution margin/user (`p = 7.31e-54`). Next: end blanket free delivery, pause Hyderabad/Gurugram nights, and test a `₹499+` threshold in Bengaluru/Mumbai.

## Core Numbers at a Glance
- **Delivered Orders (16 Weeks):** `316,981` (`917` test orders removed, `3,685` non-test duplicates removed, `102,224` UTC rows converted to IST, `8,661` cancelled orders excluded, `10,005` `-R` refund rows linked)
- **Day vs. Night Unit Economics (Since Launch):** Day `+₹94.88/order` | Night Variable Margin `+₹45.87/order` | Night Net CM `-₹24.36/order` (`₹2,060,800` fixed store cost across `16` stores × `56` nights)
- **Experiment (Customer-Level, `n = 42,000`):** SRM `p = 0.3389` | Orders/User `+14.85%` (`p = 1.66e-10`) | Contribution Margin/User `-₹12.73` (`p = 7.31e-54`) | Weekly Lift: `+36.57%` (W9) → `-0.03%` (W16)
