import duckdb
import numpy as np
import pandas as pd
from scipy import stats

out_dir = r"C:\Users\vanku\.gemini\antigravity\scratch\zippto-night-owl"
con = duckdb.connect(f"{out_dir}/zippto.duckdb")

# 1. User-level experiment metrics (since launch, night orders)
df_users = con.execute("""
SELECT
    e.customer_id,
    e.experiment_group,
    COUNT(d.order_id) AS night_orders,
    CASE WHEN COUNT(d.order_id) > 0 THEN 1 ELSE 0 END AS converted,
    COALESCE(SUM(d.gmv), 0.0) AS total_gmv,
    COALESCE(SUM(d.net_revenue - d.rider_cost - d.packaging_cost), 0.0) AS var_margin
FROM experiment_assignment e
LEFT JOIN delivered_orders d
    ON e.customer_id = d.customer_id
    AND d.since_launch = TRUE
    AND d.hour_band = 'Night'
GROUP BY e.customer_id, e.experiment_group
""").df()

fd = df_users[df_users['experiment_group'] == 'free_delivery']
ctrl = df_users[df_users['experiment_group'] == 'control']

# SRM Check (50/50 expected)
chi2_srm, p_srm = stats.chisquare([len(fd), len(ctrl)], f_exp=[len(df_users)/2, len(df_users)/2])
print(f"=== SRM CHECK ===")
print(f"free_delivery: {len(fd)}, control: {len(ctrl)}, chi2={chi2_srm:.4f}, p={p_srm:.4f}")

def compare_metric(name, a, b):
    mean_a, mean_b = np.mean(a), np.mean(b)
    diff = mean_a - mean_b
    lift = 100.0 * diff / mean_b if mean_b != 0 else 0
    se = np.sqrt(np.var(a, ddof=1)/len(a) + np.var(b, ddof=1)/len(b))
    ci_low, ci_high = diff - 1.96 * se, diff + 1.96 * se
    t_stat, p_val = stats.ttest_ind(a, b, equal_var=False)
    print(f"{name:28s} | FD: {mean_a:.4f} | Ctrl: {mean_b:.4f} | Diff: {diff:+.4f} (95% CI [{ci_low:+.4f}, {ci_high:+.4f}]) | Lift: {lift:+.2f}% | p={p_val:.4e}")

print("\n=== EXPERIMENT READOUT (USER-LEVEL) ===")
compare_metric("Night Conversion Rate", fd['converted'], ctrl['converted'])
compare_metric("Night Orders / User", fd['night_orders'], ctrl['night_orders'])
compare_metric("Night GMV / User (INR)", fd['total_gmv'], ctrl['total_gmv'])
compare_metric("Night Var Margin / User", fd['var_margin'], ctrl['var_margin'])

# Order-level AOV & Var Margin
df_orders = con.execute("""
SELECT
    e.experiment_group,
    d.gmv,
    (d.net_revenue - d.rider_cost - d.packaging_cost) AS var_margin
FROM delivered_orders d
JOIN experiment_assignment e ON d.customer_id = e.customer_id
WHERE d.since_launch = TRUE AND d.hour_band = 'Night'
""").df()
fd_o = df_orders[df_orders['experiment_group'] == 'free_delivery']
ctrl_o = df_orders[df_orders['experiment_group'] == 'control']
print("\n=== EXPERIMENT READOUT (ORDER-LEVEL) ===")
compare_metric("Night AOV (GMV)", fd_o['gmv'], ctrl_o['gmv'])
compare_metric("Night Var Margin / Order", fd_o['var_margin'], ctrl_o['var_margin'])

# Novelty effect: weekly lift
df_weekly = con.execute("""
SELECT
    d.week_num,
    e.experiment_group,
    COUNT(d.order_id) AS orders
FROM delivered_orders d
JOIN experiment_assignment e ON d.customer_id = e.customer_id
WHERE d.since_launch = TRUE AND d.hour_band = 'Night'
GROUP BY d.week_num, e.experiment_group
ORDER BY d.week_num, e.experiment_group
""").df()
piv = df_weekly.pivot(index='week_num', columns='experiment_group', values='orders')
piv['fd_per_user'] = piv['free_delivery'] / len(fd)
piv['ctrl_per_user'] = piv['control'] / len(ctrl)
piv['lift_pct'] = 100.0 * (piv['fd_per_user'] - piv['ctrl_per_user']) / piv['ctrl_per_user']
print("\n=== WEEKLY NOVELTY CHECK (WEEKS 9-16) ===")
print(piv[['free_delivery', 'control', 'lift_pct']].round(2).to_string())

# Bonus 1: Do night users order more during the day too?
df_halo = con.execute("""
WITH user_type AS (
    SELECT
        customer_id,
        MAX(CASE WHEN hour_band = 'Night' THEN 1 ELSE 0 END) AS is_night_user,
        SUM(CASE WHEN hour_band = 'Day' THEN 1 ELSE 0 END) AS day_orders_since_launch
    FROM delivered_orders
    WHERE since_launch = TRUE
    GROUP BY customer_id
)
SELECT
    is_night_user,
    COUNT(*) AS users,
    ROUND(AVG(day_orders_since_launch), 2) AS avg_day_orders
FROM user_type
GROUP BY is_night_user
""").df()
print("\n=== BONUS: DO NIGHT USERS ORDER MORE DURING THE DAY? ===")
print(df_halo.to_string(index=False))
