import duckdb

con = duckdb.connect('solutions/submissions/nikunj/warehouse.db')

with open('starter_files/data_model_starter.sql', 'r') as f:
    full_script = f.read()

sql_script = full_script.split('-- SECTION 3')[0]
con.execute(sql_script)

print("Full schema + data load completed successfully!")

result2 = con.sql("""
EXPLAIN ANALYZE
WITH avg_pending AS (
    SELECT AVG(amount) AS avg_amount
    FROM read_csv_auto('outputs/transactions_clean.csv')
    WHERE payment_status = 'Pending'
)
SELECT
    e.full_name, e.department, e.role,
    p.project_name, p.status, p.budget, p.actual_cost,
    t.amount, t.category, t.payment_status, t.transaction_date
FROM read_csv_auto('outputs/transactions_clean.csv') t
JOIN read_csv_auto('outputs/projects_clean.csv') p
    ON p.project_id = t.project_id
JOIN read_csv_auto('outputs/employees_clean.csv') e
    ON e.employee_id = p.project_manager_id
CROSS JOIN avg_pending
WHERE p.status NOT IN ('Completed', 'On Hold')
  AND t.payment_status = 'Pending'
  AND t.amount > avg_pending.avg_amount
ORDER BY e.department, t.amount DESC
""").fetchall()

for row in result2:
    print(row)

con.close()