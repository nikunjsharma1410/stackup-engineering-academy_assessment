"""
=============================================================
StackUp Engineering Academy — Data Engineering Assessment
Starter File: etl_starter.py
Pillars: Foundations (Tasks 1.1, 1.3) | SQL & Viz (Task 2.2) | Infrastructure (Task 4.3)
=============================================================

SCENARIO
--------
You are a Data Engineer at Presight. The project management team has provided
three raw data extracts from their operational systems:
  - datasets/projects.csv        → project records
  - datasets/employees.csv       → employee/HR records
  - datasets/transactions.json   → financial transactions per project

Your job is to clean, transform, and load this data into a structured format
ready for analytics and reporting.

TASKS COVERED BY THIS FILE
---------------------------
  Task 1.1  → Clean and transform projects.csv and employees.csv using Pandas
  Task 1.3  → Identify and fix data quality issues in employees.csv
  Task 2.2  → Build a full ETL pipeline ingesting all three sources
  Task 4.3  → Implement a data quality check framework (min. 3 checks)

HOW TO RUN
----------
  python starter_files/etl_starter.py

OUTPUT
------
  Cleaned CSVs and a summary report written to: outputs/
"""

import pandas as pd
import json
import os
import logging
from datetime import datetime

# ── Logging setup ──────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)
logger = logging.getLogger(__name__)

# ── Paths ──────────────────────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "datasets")
OUTPUT_DIR = os.path.join(BASE_DIR, "outputs")
os.makedirs(OUTPUT_DIR, exist_ok=True)


# ==============================================================================
# TASK 1.1 — Load and transform projects.csv
# ==============================================================================

def load_projects(filepath: str) -> pd.DataFrame:
    """
    Load projects.csv into a DataFrame.

    TODO:
      - Load the CSV
      - Parse date columns correctly (start_date, end_date)
      - Add a derived column: budget_variance = actual_cost - budget
      - Add a derived column: is_over_budget (True/False)
      - Add a derived column: duration_days (end_date - start_date, where available)
      - Return the cleaned DataFrame
    """
    logger.info("Loading projects data...")

    df = pd.read_csv(filepath)
    df['start_date'] = pd.to_datetime(df['start_date'], errors='coerce')
    df['end_date'] = pd.to_datetime(df['end_date'], errors='coerce')

    df['budget_variance'] = df['actual_cost'] - df['budget']
    df['is_over_budget'] = df['actual_cost'] > df['budget']
    df['duration_days'] = (df['end_date'] - df['start_date']).dt.days

    logger.info(f"Loaded {len(df)} project rows")

    return df


def transform_projects(df: pd.DataFrame) -> pd.DataFrame:
    """
    Apply business logic transformations to the projects DataFrame.

    TODO:
      - Standardise the 'status' column values (strip whitespace, title case)
      - Replace any missing budget or actual_cost values with 0
      - Add a 'status_category' column: group statuses into
        ['Active', 'Closed', 'Pending'] using the mapping below:
          Active  → In Progress
          Closed  → Completed
          Pending → Not Started, On Hold
      - Return the transformed DataFrame
    """
    logger.info("Transforming projects data...")

    # Status mapping
    status_map = {
        "In Progress": "Active",
        "Completed": "Closed",
        "Not Started": "Pending",
        "On Hold": "Pending"
    }

    # Standardise status: strip whitespace, consistent title case
    df['status'] = df['status'].str.strip().str.title()

    # Replace missing budget/actual_cost with 0
    df['budget'] = df['budget'].fillna(0)
    df['actual_cost'] = df['actual_cost'].fillna(0)

    # Recompute is_over_budget now that nulls are handled
    df['is_over_budget'] = df['actual_cost'] > df['budget']

    # Map status to status_category using the dictionary above
    df['status_category'] = df['status'].map(status_map)

    # Budget utilisation % — handle divide-by-zero using .where()
    df['budget_utilisation_pct'] = (df['actual_cost'] / df['budget'].replace(0, pd.NA)) * 100
    df['budget_utilisation_pct'] = df['budget_utilisation_pct'].fillna(0)

    # Risk level based on combined logic
    def get_risk(row):
        if row['priority'] == 'Critical' or row['is_over_budget']:
            return 'High'
        elif row['priority'] == 'High' or row['budget_utilisation_pct'] > 90:
            return 'Medium'
        else:
            return 'Low'

    df['risk_level'] = df.apply(get_risk, axis=1)

    logger.info(f"Transformed {len(df)} project rows")

    return df


# ==============================================================================
# TASK 1.3 — Data quality issues in employees.csv
# ==============================================================================

def load_employees(filepath: str) -> pd.DataFrame:
    """
    Load employees.csv and identify data quality issues.

    TODO:
      - Load the CSV
      - Log a summary: total rows, null counts per column
      - Return the raw DataFrame (do not fix issues here — fix in clean_employees)
    """
    logger.info("Loading employees data...")

    df = pd.read_csv(filepath)

    logger.info(f"Loaded {len(df)} employee rows")
    logger.info(f"Columns: {list(df.columns)}")
    logger.info(f"Null counts per column:\n{df.isna().sum()}")
    

    return df


def clean_employees(df: pd.DataFrame) -> pd.DataFrame:
    """
    Fix at least THREE data quality issues found in employees.csv.

    Known issues to find and fix (there may be more — find them all):
      1. Missing values in key columns
      2. Invalid date values
      3. Implausible numeric values (salary, years_experience)
      4. Records that should not be active

    TODO:
      - Document each issue you find in a comment before fixing it
      - Apply your fixes
      - Log a summary of changes made (rows affected per issue)
      - Return the cleaned DataFrame

    HINT: Look carefully at every column. Some issues are subtle.
    """
    logger.info("Cleaning employees data...")

    # Issue 1: Missing email addresses (10 rows) 
    missing_email = df['email'].isna() | (df['email'] == '')
    logger.info(f"Issue 1 - Missing emails: {missing_email.sum()} rows")
    df.loc[missing_email, 'email'] = 'unknown@presight.ai'

    # Issue 2: Invalid hire_date sentinel values (-999 and 99999-01-01)
    invalid_date_mask = df['hire_date'].isin(['-999', '99999-01-01'])
    logger.info(f"Issue 2 - Invalid hire_date placeholders: {invalid_date_mask.sum()} rows")
    df.loc[invalid_date_mask, 'hire_date'] = pd.NaT
    df['hire_date'] = pd.to_datetime(df['hire_date'], errors='coerce')

    # Issue 3: Negative years_experience (impossible value)
    negative_exp = df['years_experience'] < 0
    logger.info(f"Issue 3 - Negative years_experience: {negative_exp.sum()} rows")
    df.loc[negative_exp, 'years_experience'] = 0

    # Issue 4: Junior-level salary far exceeds normal range (data entry error)
    junior_high_salary = (df['level'] == 'Junior') & (df['salary'] > 20000)
    logger.info(f"Issue 4 - Junior salary outliers: {junior_high_salary.sum()} rows")
    junior_median_salary = df[(df['level'] == 'Junior') & (~junior_high_salary)]['salary'].median()
    df.loc[junior_high_salary, 'salary'] = junior_median_salary

    logger.info(f"Cleaning complete. Final row count: {len(df)}")

    return df


# ==============================================================================
# TASK 2.2 — Full ETL pipeline
# ==============================================================================

def load_transactions(filepath: str) -> pd.DataFrame:
    """
    Load transactions.json into a DataFrame.

    TODO:
      - Load the JSON file
      - Flatten into a tabular structure
      - Parse transaction_date as a date type
      - Handle null values appropriately (document your decisions)
      - Return the DataFrame
    """
    logger.info("Loading transactions data...")

    df = pd.read_json(filepath)
    df['transaction_date'] = pd.to_datetime(df['transaction_date'], errors='coerce')

    logger.info(f"Loaded {len(df)} transaction rows")
    logger.info(f"Null counts:\n{df.isna().sum()}")

    return df


def enrich_transactions(
    transactions: pd.DataFrame,
    projects: pd.DataFrame,
    employees: pd.DataFrame
) -> pd.DataFrame:
    """
    Enrich transactions with project and employee context.

    TODO:
      - Join project_name and department from projects onto transactions via project_id
      - Join approver full_name from employees onto transactions via approved_by = employee_id
      - Add a column: is_approved (True if approved_by is not null, else False)
      - Add a column: amount_aed — same as amount but cast to float, nulls → 0.0
      - Return the enriched DataFrame
    """
    logger.info("Enriching transactions...")

    # Join project_name and department from projects via project_id
    transactions = transactions.merge(
        projects[['project_id', 'project_name', 'department']],
        on='project_id',
        how='left'
    )

    # Join approver full_name from employees via approved_by = employee_id
    transactions = transactions.merge(
        employees[['employee_id', 'full_name']].rename(columns={'full_name': 'approver_name'}),
        left_on='approved_by',
        right_on='employee_id',
        how='left'
    )
    transactions = transactions.drop(columns=['employee_id'])

    # is_approved: True if approved_by is not null
    transactions['is_approved'] = transactions['approved_by'].notna()

    # amount_aed: amount cast to float, nulls -> 0.0
    transactions['amount_aed'] = transactions['amount'].astype(float).fillna(0.0)

    logger.info(f"Enriched {len(transactions)} transaction rows")

    return transactions


def write_outputs(projects: pd.DataFrame, employees: pd.DataFrame, transactions: pd.DataFrame):
    """
    Write cleaned and enriched DataFrames to the outputs/ directory.

    TODO:
      - Write each DataFrame to a CSV in outputs/
      - Write a pipeline_summary.txt with:
          - Run timestamp
          - Row counts before and after cleaning per dataset
          - List of data quality issues found and fixed
    """
    logger.info("Writing outputs...")

    projects.to_csv(os.path.join(OUTPUT_DIR, "projects_clean.csv"), index=False)
    logger.info(f"Wrote projects_clean.csv ({len(projects)} rows)")

    employees.to_csv(os.path.join(OUTPUT_DIR, "employees_clean.csv"), index=False)
    logger.info(f"Wrote employees_clean.csv ({len(employees)} rows)")

    transactions.to_csv(os.path.join(OUTPUT_DIR, "transactions_clean.csv"), index=False)
    logger.info(f"Wrote transactions_clean.csv ({len(transactions)} rows)")

    pass


# ==============================================================================
# TASK 4.3 — Data quality check framework
# ==============================================================================

def run_data_quality_checks(df: pd.DataFrame, dataset_name: str) -> dict:
    """
    Run a suite of data quality checks on a DataFrame.

    Implement AT LEAST the following checks:
      1. Completeness   — what % of values are non-null per column?
      2. Uniqueness     — are primary key columns unique?
      3. Validity       — do numeric columns fall within expected ranges?
      4. Consistency    — do date columns follow logical ordering (start < end)?
      5. Referential integrity — do foreign keys exist in the referenced table?
                                 (implement this in the pipeline function below)

    TODO:
      - Run each check
      - Return a dict with check name → result (pass/fail + details)
      - Log a warning for any failed check
    """
    logger.info(f"Running data quality checks on: {dataset_name}")

    results = {}

    # Check 1: Completeness
    # YOUR CODE HERE

    # Check 2: Uniqueness
    # YOUR CODE HERE

    # Check 3: Validity
    # YOUR CODE HERE

    # Check 4: Consistency
    # YOUR CODE HERE

    return results


# ==============================================================================
# PIPELINE ENTRY POINT
# ==============================================================================

def run_pipeline():
    """
    Orchestrates the full ETL pipeline end to end.
    Call each function in the correct order.
    """
    logger.info("=" * 60)
    logger.info("Starting ETL pipeline")
    logger.info("=" * 60)

    # Step 1: Load raw data
    raw_projects      = load_projects(os.path.join(DATA_DIR, "projects.csv"))
    raw_employees     = load_employees(os.path.join(DATA_DIR, "employees.csv"))
    raw_transactions  = load_transactions(os.path.join(DATA_DIR, "transactions.json"))

    # Step 2: Clean
    clean_projects    = transform_projects(raw_projects)
    clean_emp         = clean_employees(raw_employees)

    # Step 3: Enrich
    enriched_txn      = enrich_transactions(raw_transactions, clean_projects, clean_emp)

    # Step 4: Data quality checks
    dq_projects       = run_data_quality_checks(clean_projects, "projects")
    dq_employees      = run_data_quality_checks(clean_emp, "employees")
    dq_transactions   = run_data_quality_checks(enriched_txn, "transactions")

    logger.info("DQ Results — Projects:     %s", dq_projects)
    logger.info("DQ Results — Employees:    %s", dq_employees)
    logger.info("DQ Results — Transactions: %s", dq_transactions)

    # Step 5: Write outputs
    write_outputs(clean_projects, clean_emp, enriched_txn)

    logger.info("Pipeline complete. Outputs written to: %s", OUTPUT_DIR)


if __name__ == "__main__":
    run_pipeline()
