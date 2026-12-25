# Judge Q&A & Methodology Notes

## Why exclude `is_test = TRUE` before deduplicating?
Removing the `917` test orders first prevents test duplicates from inflating the non-test duplicate count (`3,685` non-test duplicates removed).

## Why convert `legacy_pos` timestamps to IST?
`legacy_pos` rows (`102,224` raw rows) are stamped in UTC (`...Z`), while `app` rows are in IST. Without adding `+05:30`, evening orders (`18:30–22:29 UTC`) would be misclassified into the `00:00–04:00 IST` Night window.

## Why use customer-level inference instead of order-level t-tests?
Randomization was performed at the `customer_id` level (`42,000` users). Multiple orders from the same customer are correlated, so order-level t-tests overstate effective sample size and underestimate standard errors. All primary p-values and 95% CIs are computed at the assigned-user level (including zero-order users).

## Why is fixed night-store cost computed via a calendar spine?
Fixed store costs (`₹2,300/store/night`) apply to every night-enabled store for every operating night in the filtered window, even if a store had zero orders on a given night.
