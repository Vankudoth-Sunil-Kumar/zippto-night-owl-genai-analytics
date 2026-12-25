# Data Dictionary & Schema Reference

## Source Files (`data/`)
- `orders.csv`: ~340,249 raw rows across 16 weeks (`2026-08-03` to `2026-11-22`), with `order_id`, `customer_id`, `store_id`, `rider_id`, `city`, `created_at`, `source_system` (`app` in IST, `legacy_pos` in UTC), `status` (`DELIVERED`, `REFUNDED`, `CANCELLED`), `gmv`, `discount`, `delivery_fee`, `promo_code`, `promised_minutes`, `delivered_minutes`, and `is_test`.
- `customers.csv`: 42,000 customer records with `customer_id` and canonical `city`.
- `stores.csv`: 28 store records (`store_id`, `city`, `night_enabled` — 16 night-enabled stores, 4 per city).
- `riders.csv`: 240 rider records.
- `experiment_assignment.csv`: 42,000 customer-level A/B assignments (`free_delivery` vs. `control`).
- `cost_sheet.json`: `gross_margin_on_goods` (`0.22`), `packaging_cost_per_order` (`7.0`), `night_store_cost_per_store_per_night_inr` (`2300.0`).
- `cost_rider_by_hour.csv`: Hourly rider cost per order (`₹58` for `00:00–03:59`, `₹42` for `04:00–05:59` & `22:00–23:59`, `₹34` for `06:00–21:59`).

## Analytical DuckDB Tables (`zippto.duckdb`)
- `clean_orders_all`: Non-test, deduplicated orders with canonical `city` and unified `created_at_ist`.
- `refunds_by_order`: Aggregated `REFUNDED` (`-R`) rows mapped to `base_order_id`.
- `delivered_orders`: 316,981 valid delivered orders enriched with `net_gmv`, `hour_band`, `since_launch`, `week_num`, `is_on_time`, `net_revenue`, `rider_cost`, and `packaging_cost`.
