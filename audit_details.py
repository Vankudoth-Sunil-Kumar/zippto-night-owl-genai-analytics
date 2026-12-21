import duckdb

con = duckdb.connect()
d = r"C:\Users\vanku\.gemini\antigravity\scratch\zippto-night-owl\data"

print("--- is_test ---")
print(con.execute(f"SELECT is_test, COUNT(*) as cnt FROM read_csv_auto('{d}/orders.csv') GROUP BY 1").df())

print("\n--- test string vs is_test ---")
print(con.execute(f"""
    SELECT is_test,
           (LOWER(CAST(customer_id AS VARCHAR)) LIKE '%test%' OR LOWER(CAST(order_id AS VARCHAR)) LIKE '%test%') as has_test_str,
           COUNT(*) as cnt
    FROM read_csv_auto('{d}/orders.csv')
    GROUP BY 1, 2
""").df())

print("\n--- created_at samples by source_system ---")
print(con.execute(f"SELECT source_system, created_at FROM read_csv_auto('{d}/orders.csv', all_varchar=True) WHERE source_system='app' LIMIT 3").df())
print(con.execute(f"SELECT source_system, created_at FROM read_csv_auto('{d}/orders.csv', all_varchar=True) WHERE source_system='legacy_pos' LIMIT 3").df())

print("\n--- REFUNDED sample ---")
print(con.execute(f"SELECT order_id, status, gmv, discount, delivery_fee FROM read_csv_auto('{d}/orders.csv') WHERE status='REFUNDED' LIMIT 5").df())
