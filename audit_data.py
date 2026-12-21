import duckdb

con = duckdb.connect()
data_dir = r"C:\Users\vanku\.gemini\antigravity\scratch\zippto-night-owl\data"

print("=== ORDERS SCHEMA & COUNT ===")
print(con.execute(f"DESCRIBE SELECT * FROM read_csv_auto('{data_dir}/orders.csv')").df())
print("Total raw rows:", con.execute(f"SELECT COUNT(*) FROM read_csv_auto('{data_dir}/orders.csv')").fetchone()[0])

print("\n=== DISTINCT STATUS ===")
print(con.execute(f"SELECT status, COUNT(*) as cnt FROM read_csv_auto('{data_dir}/orders.csv') GROUP BY 1 ORDER BY 2 DESC").df())

print("\n=== DISTINCT CITY ===")
print(con.execute(f"SELECT city, COUNT(*) as cnt FROM read_csv_auto('{data_dir}/orders.csv') GROUP BY 1 ORDER BY 2 DESC").df())

print("\n=== DISTINCT SOURCE_SYSTEM ===")
print(con.execute(f"SELECT source_system, COUNT(*) as cnt FROM read_csv_auto('{data_dir}/orders.csv') GROUP BY 1 ORDER BY 2 DESC").df())

print("\n=== DUPLICATE ORDER_IDs (by status) ===")
print(con.execute(f"""
    SELECT status, COUNT(*) - COUNT(DISTINCT order_id) as dup_rows
    FROM read_csv_auto('{data_dir}/orders.csv')
    GROUP BY 1
""").df())

print("\n=== EXACT DUPLICATE ROWS ===")
print("Exact duplicate rows:", con.execute(f"""
    SELECT COUNT(*) - COUNT(*) FROM (SELECT DISTINCT * FROM read_csv_auto('{data_dir}/orders.csv'))
""").fetchone()[0])
print("Distinct full rows:", con.execute(f"SELECT COUNT(*) FROM (SELECT DISTINCT * FROM read_csv_auto('{data_dir}/orders.csv'))").fetchone()[0])

print("\n=== CHECK TEST ORDERS ===")
print(con.execute(f"""
    SELECT COUNT(*) as test_cust_cnt
    FROM read_csv_auto('{data_dir}/orders.csv')
    WHERE LOWER(CAST(customer_id AS VARCHAR)) LIKE '%test%'
       OR LOWER(CAST(order_id AS VARCHAR)) LIKE '%test%'
       OR LOWER(CAST(promo_code AS VARCHAR)) LIKE '%test%'
""").df())

print("\n=== CUSTOMERS, EXPERIMENT, RIDERS COUNTS ===")
for tbl in ['customers.csv', 'experiment_assignment.csv', 'riders.csv']:
    cnt = con.execute(f"SELECT COUNT(*) FROM read_csv_auto('{data_dir}/{tbl}')").fetchone()[0]
    print(f"{tbl}: {cnt} rows")
