"""Task 3.3: Airflow DAG for the Presight ETL pipeline.

Runs the ETL from etl_starter.py as seven steps: three extracts in parallel, a
data quality gate, transform, load and a report. Row counts travel between steps
through XCom. Each step reloads its own data from the files, except the cleaned
tables, which pass from transform to load as temporary files.
"""
import json
import logging
import os
import shutil
import sys
import tempfile
from datetime import datetime, timedelta

import pandas as pd
import pendulum
from airflow import DAG
from airflow.operators.empty import EmptyOperator
from airflow.operators.python import PythonOperator

# The finished ETL code is shared into the container at /opt/airflow/etl
# (see docker-compose.override.yml)
ETL_DIR = os.environ.get("ETL_DIR", "/opt/airflow/etl")
sys.path.insert(0, ETL_DIR)

from etl_starter import (  # noqa: E402
    DATA_DIR, OUTPUT_DIR, DQ_CONFIG,
    load_projects, load_employees, load_transactions,
    transform_projects, clean_employees, enrich_transactions,
    run_data_quality_checks, write_outputs,
)

logger = logging.getLogger(__name__)

PROJECTS_FILE = os.path.join(DATA_DIR, "projects.csv")
EMPLOYEES_FILE = os.path.join(DATA_DIR, "employees.csv")
TRANSACTIONS_FILE = os.path.join(DATA_DIR, "transactions.json")
DATASETS = ("projects", "employees", "transactions")

# Cleaned tables pass from transform to load as temporary files
STAGING_DIR = os.path.join(tempfile.gettempdir(), "presight_staging")

# DQ gate: a key column (primary or foreign key) less complete than this is critical
MIN_KEY_COMPLETENESS = 0.80


def notify_failure(context):
    """Failure alert: write a clear error line to the log (email can be added later)."""
    ti = context["task_instance"]
    logger.error(
        "ALERT: task %s in DAG %s failed (run %s, attempt %s). Log: %s",
        ti.task_id, ti.dag_id, context["run_id"], ti.try_number - 1, ti.log_url,
    )


default_args = {
    "owner": "nikunj",
    "start_date": pendulum.datetime(2025, 1, 1, tz="Asia/Dubai"),
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
    "email_on_failure": False,
    "depends_on_past": False,
    "on_failure_callback": notify_failure,
}


# ---------------------------------------------------------------- extract steps
def task_extract_projects(**context):
    df = load_projects(PROJECTS_FILE)
    context["ti"].xcom_push(key="projects_raw_count", value=len(df))
    return "Extracted {} project rows".format(len(df))


def task_extract_employees(**context):
    df = load_employees(EMPLOYEES_FILE)
    context["ti"].xcom_push(key="employees_raw_count", value=len(df))
    return "Extracted {} employee rows".format(len(df))


def task_extract_transactions(**context):
    df = load_transactions(TRANSACTIONS_FILE)
    context["ti"].xcom_push(key="transactions_raw_count", value=len(df))
    return "Extracted {} transaction rows".format(len(df))


# -------------------------------------------------------------- data quality gate
def _json_safe(obj):
    """Convert nested results to plain JSON types so XCom can store them."""
    return json.loads(json.dumps(obj, default=str))


def task_validate_data_quality(**context):
    ti = context["ti"]
    # The threshold can be overridden per run: airflow dags trigger ... --conf '{"min_key_completeness": 1.01}'
    conf = context["dag_run"].conf or {}
    min_completeness = float(conf.get("min_key_completeness", MIN_KEY_COMPLETENESS))

    tables = {
        "projects": load_projects(PROJECTS_FILE),
        "employees": load_employees(EMPLOYEES_FILE),
        "transactions": load_transactions(TRANSACTIONS_FILE),
    }

    results = {}
    critical = []
    for name, df in tables.items():
        result = run_data_quality_checks(df, name, tables)
        results[name] = result
        checks = result["results"]
        config = DQ_CONFIG[name]

        # Critical 1: a primary or foreign key column that is too empty
        ratios = checks["completeness"]["details"]
        for col in list(config["pk_columns"]) + list(config["foreign_keys"]):
            if col in ratios and ratios[col] < min_completeness:
                critical.append("{}.{} is only {:.1%} complete (minimum {:.0%})".format(
                    name, col, ratios[col], min_completeness))

        # Critical 2: duplicate primary keys. Critical 3: foreign keys with no match.
        if checks["uniqueness"]["status"] == "FAIL":
            critical.append("{}: duplicate primary keys ({})".format(
                name, checks["uniqueness"]["details"]))
        if checks["referential_integrity"]["status"] == "FAIL":
            critical.append("{}: {}".format(name, checks["referential_integrity"]["details"]))

        logger.info("DQ %s: %d of %d checks passed",
                    name, result["checks_passed"], result["checks_run"])

    ti.xcom_push(key="dq_results", value=_json_safe(results))

    if critical:
        raise ValueError("Data quality gate failed: " + "; ".join(critical))
    logger.info("Data quality gate passed: no critical failures")


# ------------------------------------------------------------ transform and load
def task_transform_and_enrich(**context):
    ti = context["ti"]
    projects = transform_projects(load_projects(PROJECTS_FILE))
    employees = clean_employees(load_employees(EMPLOYEES_FILE))
    transactions = enrich_transactions(load_transactions(TRANSACTIONS_FILE), projects, employees)

    os.makedirs(STAGING_DIR, exist_ok=True)
    projects.to_pickle(os.path.join(STAGING_DIR, "projects.pkl"))
    employees.to_pickle(os.path.join(STAGING_DIR, "employees.pkl"))
    transactions.to_pickle(os.path.join(STAGING_DIR, "transactions.pkl"))

    ti.xcom_push(key="projects_clean_count", value=len(projects))
    ti.xcom_push(key="employees_clean_count", value=len(employees))
    ti.xcom_push(key="transactions_clean_count", value=len(transactions))


def task_load_to_output(**context):
    projects = pd.read_pickle(os.path.join(STAGING_DIR, "projects.pkl"))
    employees = pd.read_pickle(os.path.join(STAGING_DIR, "employees.pkl"))
    transactions = pd.read_pickle(os.path.join(STAGING_DIR, "transactions.pkl"))

    write_outputs(projects, employees, transactions)

    written = []
    for name in ("projects_clean.csv", "employees_clean.csv", "transactions_clean.csv"):
        path = os.path.join(OUTPUT_DIR, name)
        if os.path.exists(path):
            written.append(path)
            logger.info("Wrote %s", path)
    context["ti"].xcom_push(key="files_written", value=written)
    shutil.rmtree(STAGING_DIR, ignore_errors=True)


# ------------------------------------------------------------------- the report
def task_generate_pipeline_report(**context):
    ti = context["ti"]
    logical_date = context["logical_date"]

    raw = {n: ti.xcom_pull(task_ids="extract_" + n, key=n + "_raw_count") for n in DATASETS}
    clean = {n: ti.xcom_pull(task_ids="transform_and_enrich", key=n + "_clean_count")
             for n in DATASETS}
    dq = ti.xcom_pull(task_ids="validate_data_quality", key="dq_results") or {}
    files = ti.xcom_pull(task_ids="load_to_output", key="files_written") or []

    lines = [
        "PRESIGHT ETL PIPELINE REPORT",
        "=" * 60,
        "DAG run:        {}".format(context["run_id"]),
        "Logical date:   {}".format(logical_date.isoformat()),
        "Report written: {} UTC".format(datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")),
        "DQ gate:        passed (no critical failures)",
        "",
        "ROW COUNTS (raw -> clean)",
    ]
    for n in DATASETS:
        lines.append("  {:<14}{!s:>8} -> {!s:>8}".format(n, raw[n], clean[n]))

    lines += ["", "DATA QUALITY (checks run on the raw files)"]
    for n in DATASETS:
        result = dq.get(n)
        if not result:
            continue
        lines.append("  {}: {} of {} checks passed".format(
            n, result["checks_passed"], result["checks_run"]))
        for check, outcome in result["results"].items():
            if outcome["status"] == "FAIL":
                detail = outcome.get("failed_columns") or outcome["details"]
                lines.append("      FAIL {}: {}".format(check, detail))

    lines += ["", "FILES WRITTEN"] + ["  " + f for f in files]

    report_path = os.path.join(OUTPUT_DIR, "pipeline_report_{}.txt".format(logical_date.date()))
    with open(report_path, "w") as f:
        f.write("\n".join(lines) + "\n")
    logger.info("Report written to %s", report_path)
    return report_path


# ------------------------------------------------------------------ the DAG
with DAG(
    dag_id="presight_etl_pipeline",
    default_args=default_args,
    description="Daily ETL pipeline for Presight project management data",
    schedule="0 6 * * *",  # 06:00 every day, in the DAG's timezone (Asia/Dubai)
    catchup=False,
    tags=["presight", "etl", "assessment"],
    max_active_runs=1,
) as dag:

    start = EmptyOperator(task_id="start")
    end = EmptyOperator(task_id="end")

    extract_projects = PythonOperator(
        task_id="extract_projects", python_callable=task_extract_projects)
    extract_employees = PythonOperator(
        task_id="extract_employees", python_callable=task_extract_employees)
    extract_transactions = PythonOperator(
        task_id="extract_transactions", python_callable=task_extract_transactions)

    # The gate fails fast: bad data does not fix itself in five minutes, so no retries
    validate_data_quality = PythonOperator(
        task_id="validate_data_quality", python_callable=task_validate_data_quality, retries=0)

    transform_and_enrich = PythonOperator(
        task_id="transform_and_enrich", python_callable=task_transform_and_enrich)
    load_to_output = PythonOperator(
        task_id="load_to_output", python_callable=task_load_to_output)
    generate_pipeline_report = PythonOperator(
        task_id="generate_pipeline_report", python_callable=task_generate_pipeline_report)

    extracts = [extract_projects, extract_employees, extract_transactions]
    start >> extracts
    extracts >> validate_data_quality
    validate_data_quality >> transform_and_enrich >> load_to_output >> generate_pipeline_report >> end
