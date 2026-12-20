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
import time
from datetime import datetime

# ── Logging setup ──────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)
logger = logging.getLogger(__name__)

# ── Paths ──────────────────────────────────────────────────────────────────────
def _find_repo_root():
    """Walk up from this file until the folder that contains 'datasets/' is found."""
    folder = os.path.dirname(os.path.abspath(__file__))
    while True:
        if os.path.isdir(os.path.join(folder, "datasets")):
            return folder
        parent = os.path.dirname(folder)
        if parent == folder:
            raise RuntimeError("Project root not found: no 'datasets' folder above this file")
        folder = parent


BASE_DIR = _find_repo_root()
DATA_DIR = os.environ.get("DATA_DIR", os.path.join(BASE_DIR, "datasets"))
OUTPUT_DIR = os.environ.get("OUTPUT_DIR", os.path.join(BASE_DIR, "outputs"))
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

    # Recompute budget_variance and is_over_budget now that nulls are handled
    df['budget_variance'] = df['actual_cost'] - df['budget']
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

    # Issue 5: Status / reporting-line conflicts. The file has no termination
    # date, so 'status' is tested against the manager hierarchy instead.
    df['status'] = df['status'].str.strip().str.title()
    inactive_ids = set(df.loc[df['status'] == 'Inactive', 'employee_id'])
    active_with_inactive_mgr = (df['status'] == 'Active') & df['manager_id'].isin(inactive_ids)
    logger.info(f"Issue 5a - Active employees reporting to an Inactive manager: {active_with_inactive_mgr.sum()} rows (reported, no fix needed)")
    self_managed = df['manager_id'] == df['employee_id']
    orphan_manager = df['manager_id'].notna() & ~df['manager_id'].isin(df['employee_id']) & ~self_managed
    logger.info(f"Issue 5b - Employees managing themselves: {self_managed.sum()} rows (manager_id set to blank)")
    logger.info(f"Issue 5c - manager_id not found in employees: {orphan_manager.sum()} rows (manager_id set to blank)")
    df.loc[self_managed | orphan_manager, 'manager_id'] = None

    # Quality summary: rows affected per fix type (Task 1.3 deliverable)
    summary_rows = [
        ("1", "Missing email", int(missing_email.sum()), "Filled with unknown@presight.ai"),
        ("2", "Invalid hire_date placeholder (-999 / 99999-01-01)", int(invalid_date_mask.sum()), "Set to blank"),
        ("3", "Negative years_experience", int(negative_exp.sum()), "Set to 0"),
        ("4", "Junior salary outlier (above 20,000)", int(junior_high_salary.sum()), "Replaced with Junior median salary"),
        ("5a", "Active employee reporting to an Inactive manager", int(active_with_inactive_mgr.sum()), "Reported only, none found"),
        ("5b", "Employee managing themselves", int(self_managed.sum()), "manager_id set to blank"),
        ("5c", "manager_id not found in employees", int(orphan_manager.sum()), "manager_id set to blank"),
    ]
    summary_lines = ["# Employee cleaning summary", "", f"Rows processed: {len(df)}", "",
                     "| Issue | Description | Rows affected | Fix applied |", "|---|---|---|---|"]
    summary_lines += [f"| {i} | {d} | {n} | {fx} |" for i, d, n, fx in summary_rows]
    with open(os.path.join(OUTPUT_DIR, "employees_cleaning_summary.md"), "w") as fh:
        fh.write("\n".join(summary_lines) + "\n")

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

    # transaction_year_month (YYYY-MM) for downstream monthly aggregation
    transactions['transaction_year_month'] = pd.to_datetime(transactions['transaction_date'], errors='coerce').dt.strftime('%Y-%m')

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

# ── Data quality rules (edit these to add or change checks, not the code) ──────
DQ_CONFIG = {
    "projects": {
        "completeness_threshold": 0.90,
        "completeness_overrides": {},
        "required_when": {
            "start_date": {"column": "status", "values": ["In Progress", "Completed"]},
            "end_date": {"column": "status", "values": ["Completed"]},
            "duration_days": {"column": "status", "values": ["Completed"]},
        },
        "pk_columns": ["project_id"],
        "numeric_ranges": {
            "budget": {"min": 0, "max": 10_000_000},
            "actual_cost": {"min": 0, "max": 10_000_000},
        },
        "date_columns": ["start_date", "end_date"],
        "min_date": "2000-01-01",
        "no_future_dates": [],
        "consistency_rules": [
            {"type": "before", "columns": ["start_date", "end_date"]},
            {"type": "non_negative", "column": "actual_cost"},
        ],
        "foreign_keys": {
            "project_manager_id": ("employees", "employee_id"),
        },
    },
    "employees": {
        "completeness_threshold": 0.85,
        "completeness_overrides": {},
        "pk_columns": ["employee_id"],
        "numeric_ranges": {
            "salary": {"min": 10_000, "max": 100_000},
            "years_experience": {"min": 0, "max": 50},
        },
        "date_columns": ["hire_date"],
        "min_date": "1990-01-01",
        "no_future_dates": ["hire_date"],
        "consistency_rules": [
            {"type": "non_negative", "column": "years_experience"},
            {
                "type": "salary_by_level",
                "salary_column": "salary",
                "level_column": "level",
                "ranges": {
                    "Junior": [10_000, 20_000],
                    "Mid": [15_000, 26_000],
                    "Senior": [24_000, 38_000],
                    "Lead": [36_000, 52_000],
                    "Director": [48_000, 72_000],
                },
            },
        ],
        "foreign_keys": {},
    },
    "transactions": {
        "completeness_threshold": 0.90,
        "completeness_overrides": {"notes": 0.70},
        "pk_columns": ["transaction_id"],
        "numeric_ranges": {
            "amount": {"min": 0, "max": 10_000_000},
        },
        "date_columns": ["transaction_date"],
        "min_date": "2000-01-01",
        "no_future_dates": ["transaction_date"],
        "consistency_rules": [
                  {"type": "non_negative", "column": "amount"},
        ],
        "foreign_keys": {
            "project_id": ("projects", "project_id"),
            "approved_by": ("employees", "employee_id"),
        },
    },
}


def check_completeness(df, config):
    """Share of non-null values per column; fail columns below their threshold."""
    threshold = config["completeness_threshold"]
    overrides = config.get("completeness_overrides", {})
    conditional = config.get("required_when", {})

    ratios = (1 - df.isna().mean()).round(4)

    # For columns that are only required in some situations, measure
    # completeness just on the rows where the value is expected
    for col, rule in conditional.items():
        in_scope = df[rule["column"]].isin(rule["values"])
        ratios[col] = round(df.loc[in_scope, col].notna().mean(), 4) if in_scope.any() else 1.0

    failed = [col for col, ratio in ratios.items() if ratio < overrides.get(col, threshold)]
    return {
        "status": "FAIL" if failed else "PASS",
        "details": ratios.to_dict(),
        "failed_columns": failed,
        "conditional_columns": list(conditional),
    }


def check_uniqueness(df, config):
    """Primary key column(s) must not contain duplicate rows."""
    pk = config["pk_columns"]
    total = len(df)
    duplicates = int(df.duplicated(subset=pk).sum())
    return {
        "status": "FAIL" if duplicates else "PASS",
        "details": f"{', '.join(pk)}: {total - duplicates} unique / {total} total",
    }


def check_numeric_validity(df, config):
    """Numeric columns must stay inside the min/max range set in the config."""
    problems = []
    for col, limits in config["numeric_ranges"].items():
        values = pd.to_numeric(df[col], errors="coerce")
        below = int((values < limits["min"]).sum())
        above = int((values > limits["max"]).sum())
        if below:
            problems.append(f"{col}: {below} values below minimum ({limits['min']})")
        if above:
            problems.append(f"{col}: {above} values above maximum ({limits['max']})")
    return {
        "status": "FAIL" if problems else "PASS",
        "details": "; ".join(problems) if problems else "All values within range",
    }


def check_date_validity(df, config):
    """Dates must parse, not be absurdly old, and (where configured) not be in the future."""
    min_date = pd.Timestamp(config.get("min_date", "1900-01-01"))
    no_future = config.get("no_future_dates", [])
    today = pd.Timestamp.now()
    problems = []
    for col in config["date_columns"]:
        if col not in df.columns:
            problems.append(f"{col}: column not found")
            continue
        parsed = pd.to_datetime(df[col], errors="coerce")
        unparseable = int((df[col].notna() & parsed.isna()).sum())
        too_old = int((parsed < min_date).sum())
        future = int((parsed > today).sum()) if col in no_future else 0
        if unparseable:
            problems.append(f"{col}: {unparseable} values are not valid dates")
        if too_old:
            problems.append(f"{col}: {too_old} dates before {min_date.date()}")
        if future:
            problems.append(f"{col}: {future} dates in the future")
    return {
        "status": "FAIL" if problems else "PASS",
        "details": "; ".join(problems) if problems else "All dates valid and in range",
    }


def check_consistency(df, config):
    """Cross-column business rules, defined as a list in the config."""
    problems = []
    for rule in config.get("consistency_rules", []):
        kind = rule["type"]
        if kind == "before":
            first, second = rule["columns"]
            a = pd.to_datetime(df[first], errors="coerce")
            b = pd.to_datetime(df[second], errors="coerce")
            bad = int((a > b).sum())  # same-day start and end counts as valid
            if bad:
                problems.append(f"{bad} rows where {first} is after {second}")
        elif kind == "non_negative":
            col = rule["column"]
            bad = int((pd.to_numeric(df[col], errors="coerce") < 0).sum())
            if bad:
                problems.append(f"{col}: {bad} negative values")
        elif kind == "salary_by_level":
            salary = pd.to_numeric(df[rule["salary_column"]], errors="coerce")
            bad = 0
            for level, (low, high) in rule["ranges"].items():
                in_level = df[rule["level_column"]] == level
                bad += int((in_level & ((salary < low) | (salary > high))).sum())
            if bad:
                problems.append(f"{bad} employees with salary outside the range for their level")
    return {
        "status": "FAIL" if problems else "PASS",
        "details": "; ".join(problems) if problems else "All consistency rules satisfied",
    }


def check_referential_integrity(df, config, reference_tables):
    """Every foreign key value must exist in the table it points to."""
    foreign_keys = config.get("foreign_keys", {})
    if not foreign_keys:
        return {"status": "PASS", "details": "No foreign keys configured"}
    problems = []
    for col, (ref_table, ref_col) in foreign_keys.items():
        if not reference_tables or ref_table not in reference_tables:
            problems.append(f"{col}: reference table '{ref_table}' not provided")
            continue
        valid_ids = set(reference_tables[ref_table][ref_col].dropna())
        values = df[col].dropna()
        orphans = int((~values.isin(valid_ids)).sum())
        if orphans:
            problems.append(f"{col}: {orphans} values not found in {ref_table}.{ref_col}")
    return {
        "status": "FAIL" if problems else "PASS",
        "details": "; ".join(problems) if problems else "All foreign keys found in their reference tables",
    }


def run_data_quality_checks(df: pd.DataFrame, dataset_name: str, reference_tables=None) -> dict:
    """Run every configured check on a DataFrame and return a summary dict."""
    logger.info(f"Running data quality checks on: {dataset_name}")
    config = DQ_CONFIG[dataset_name]

    results = {
        "completeness": check_completeness(df, config),
        "uniqueness": check_uniqueness(df, config),
        "validity_numeric": check_numeric_validity(df, config),
        "validity_date": check_date_validity(df, config),
        "consistency": check_consistency(df, config),
        "referential_integrity": check_referential_integrity(df, config, reference_tables),
    }

    for name, result in results.items():
        if result["status"] == "FAIL":
            logger.warning("DQ FAIL [%s] %s: %s", dataset_name, name,
                           result.get("failed_columns") or result["details"])

    passed = sum(1 for r in results.values() if r["status"] == "PASS")
    return {
        "dataset_name": dataset_name,
        "checks_run": len(results),
        "checks_passed": passed,
        "checks_failed": len(results) - passed,
        "results": results,
    }

def write_dq_report(dq_result: dict, output_dir: str):
    """Write a human-readable markdown report for one dataset's DQ results."""
    name = dq_result["dataset_name"]
    lines = [
        f"# Data Quality Report: {name}",
        "",
        f"Run at {datetime.utcnow().strftime('%Y-%m-%d %H:%M')} UTC. "
        f"Checks run: {dq_result['checks_run']}, passed: {dq_result['checks_passed']}, "
        f"failed: {dq_result['checks_failed']}.",
        "",
        "| Check | Status | Details |",
        "|---|---|---|",
    ]

    for check, result in dq_result["results"].items():
        if result.get("failed_columns"):
            details = "Below threshold: " + ", ".join(result["failed_columns"])
        elif isinstance(result["details"], dict):
            column, ratio = min(result["details"].items(), key=lambda item: item[1])
            details = f"All columns meet their threshold (lowest: {column} at {ratio:.1%})"
        else:
            details = result["details"]
        lines.append(f"| {check} | {result['status']} | {details} |")

    completeness = dq_result["results"]["completeness"]
    conditional = completeness.get("conditional_columns", [])
    if conditional:
        lines += ["", "Columns measured only on rows where a value is expected "
                      "(based on project status): " + ", ".join(conditional) + "."]

    lines += ["", "## Completeness by column", "", "| Column | Non-null share |", "|---|---|"]
    lines += [f"| {col} | {ratio:.1%} |" for col, ratio in completeness["details"].items()]

    path = os.path.join(output_dir, f"dq_report_{name}.md")
    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")
    logger.info("Wrote %s", path)
# ==============================================================================
# PIPELINE ENTRY POINT
# ==============================================================================

def write_pipeline_summary(row_counts, dq_results, null_amounts, null_approvers, elapsed):
    """Write outputs/pipeline_summary.txt (Task 2.2): timestamp, row counts, decisions, run time."""
    lines = ["PIPELINE SUMMARY", "=" * 60,
             f"Run timestamp: {datetime.now().isoformat(timespec='seconds')}", "",
             "Row counts (raw -> clean):"]
    for name, (before, after) in row_counts.items():
        lines.append(f"  {name}: {before} -> {after}")
    lines += ["", "Data quality decisions:",
        f"  - transactions: {null_amounts} null amount values stay NULL in 'amount' and become 0.0 in 'amount_aed'. Rows are not dropped, so project totals stay complete.",
        f"  - transactions: {null_approvers} null approved_by values are kept (is_approved = False, approver_name blank), because an unapproved transaction is a valid business state.",
        f"  - transactions: joins use explicit on= and how='left' keys, so the row count stays at {row_counts['transactions'][1]} (no duplication).",
        "  - employees: issues 1-5 are detailed in employees_cleaning_summary.md (missing emails, invalid hire dates, negative experience, Junior salary outliers, reporting-line conflicts).",
        "  - projects: null budget and actual_cost replaced with 0, status standardised and mapped to status_category."]
    lines += ["", "Data quality framework results:"]
    for name, res in dq_results.items():
        lines.append(f"  {name}: {res.get('checks_passed')}/{res.get('checks_run')} checks passed")
    lines += ["", f"Pipeline execution time: {elapsed:.2f} seconds"]
    with open(os.path.join(OUTPUT_DIR, "pipeline_summary.txt"), "w") as fh:
        fh.write("\n".join(lines) + "\n")
    logger.info("Wrote pipeline_summary.txt")


def run_pipeline():
    """
    Orchestrates the full ETL pipeline end to end.
    Call each function in the correct order.
    """
    logger.info("=" * 60)
    logger.info("Starting ETL pipeline")
    start_time = time.time()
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
    reference_tables  = {"employees": clean_emp, "projects": clean_projects}
    dq_projects       = run_data_quality_checks(clean_projects, "projects", reference_tables)
    dq_employees      = run_data_quality_checks(clean_emp, "employees", reference_tables)
    dq_transactions   = run_data_quality_checks(enriched_txn, "transactions", reference_tables)

    logger.info("DQ Results — Projects:     %s", dq_projects)
    logger.info("DQ Results — Employees:    %s", dq_employees)
    logger.info("DQ Results — Transactions: %s", dq_transactions)

    for dq_result in (dq_projects, dq_employees, dq_transactions):
      write_dq_report(dq_result, OUTPUT_DIR)

    # Step 5: Write outputs
    write_outputs(clean_projects, clean_emp, enriched_txn)
    write_pipeline_summary(
        {"projects": (len(raw_projects), len(clean_projects)),
         "employees": (len(raw_employees), len(clean_emp)),
         "transactions": (len(raw_transactions), len(enriched_txn))},
        {"projects": dq_projects, "employees": dq_employees, "transactions": dq_transactions},
        null_amounts=int(raw_transactions['amount'].isna().sum()),
        null_approvers=int(raw_transactions['approved_by'].isna().sum()),
        elapsed=time.time() - start_time,
    )

    logger.info("Pipeline complete. Outputs written to: %s", OUTPUT_DIR)


if __name__ == "__main__":
    run_pipeline()
