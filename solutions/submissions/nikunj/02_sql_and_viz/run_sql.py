"""Build the DuckDB warehouse: runs Sections 1 and 2 of data_model_starter.sql
(schema, data load and SCD Type 2 validation) and prints row counts.

Run from anywhere:
    python solutions/submissions/nikunj/02_sql_and_viz/run_sql.py
"""
import os
import duckdb

HERE = os.path.dirname(os.path.abspath(__file__))


def find_repo_root(start):
    """Walk up from this file until the folder that contains 'datasets/' is found."""
    folder = start
    while True:
        if os.path.isdir(os.path.join(folder, "datasets")):
            return folder
        parent = os.path.dirname(folder)
        if parent == folder:
            raise RuntimeError("Project root not found: no 'datasets' folder above this file")
        folder = parent


# The SQL file reads datasets/ and outputs/ using paths relative to the project root
os.chdir(find_repo_root(HERE))

db_path = os.path.join(HERE, "warehouse.db")
if os.path.exists(db_path):
    os.remove(db_path)  # always rebuild from scratch

con = duckdb.connect(db_path)

with open(os.path.join(HERE, "data_model_starter.sql")) as f:
    full_script = f.read()

# Sections 1 and 2 only: schema, data load and validation queries
con.execute(full_script.split("-- SECTION 3")[0])
print("Warehouse built:", db_path)

for table in ["dim_date", "dim_project", "dim_employee", "dim_vendor",
              "bridge_employee_project", "fact_transactions"]:
    count = con.sql(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    print(f"  {table}: {count}")

con.close()
