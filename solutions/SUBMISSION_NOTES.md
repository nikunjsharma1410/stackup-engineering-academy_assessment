# Submission notes

**Candidate:** Nikunj Sharma
**Repository:** https://github.com/nikunjsharma1410/stackup-engineering-academy_assessment
**Date:** 14 December 2026

## 1. Status

All 13 tasks are complete.

Code paths below are relative to `solutions/submissions/nikunj/`.

| Task | Status | Code | Output |
|---|---|---|---|
| 1.1 Clean and transform projects | Done | `01_foundations/etl_starter.py` | `outputs/projects_clean.csv` |
| 1.2 Star schema with SCD Type 2 | Done | `01_foundations/data_model_starter.sql` | warehouse built by `02_sql_and_viz/run_sql.py` |
| 1.3 Employee data quality | Done | `01_foundations/etl_starter.py` | `outputs/employees_clean.csv` |
| 2.1 Business questions | Done | `02_sql_and_viz/data_model_starter.sql` (Section 3) | queries with approach comments |
| 2.2 Transactions ETL | Done | `02_sql_and_viz/etl_starter.py` | `outputs/transactions_clean.csv` |
| 2.3 Query optimisation | Done | `02_sql_and_viz/data_model_starter.sql` (Section 4) | 3.0 ms before, 1.5 ms after (2.06x on the assessment data) |
| 2.4 Dashboard | Done | Power BI Service | `outputs/results/nikunj/02_sql_and_viz/` (PDF and .pbix) |
| 3.1 Spark | Done | `03_big_data/spark_starter.py` | `outputs/spark/` (5 Parquet tables) |
| 3.2 Kafka | Done | `03_big_data/kafka_starter.py` | `outputs/kafka/summary.json` |
| 3.3 Airflow | Done | `03_big_data/airflow_dags/presight_etl_pipeline.py` and `docker-compose.override.yml` (repo root) | `outputs/pipeline_report_*.txt`; gate test evidence in `outputs/results/nikunj/03_big_data/airflow/` |
| 4.1 Docker | Done | `Dockerfile`, `.dockerignore`, `requirements-etl.txt` (repo root) | container writes to the mounted `outputs/` |
| 4.2 Governance document | Done | none | `outputs/data_governance_document.md` |
| 4.3 DQ framework | Done | `04_infrastructure/etl_starter.py` | `outputs/dq_report_*.md` |

## 2. How to run (in this order, from the repository root)

Needs Python 3.9+, Java 17 (Spark) and Docker Desktop (Kafka, container).

    python3 -m venv venv && source venv/bin/activate
    pip install -r requirements.txt

If pip reports a dependency conflict between Airflow and SQLAlchemy, add `--use-deprecated=legacy-resolver` (needed on the author's machine).

    python solutions/submissions/nikunj/01_foundations/etl_starter.py
    python solutions/submissions/nikunj/02_sql_and_viz/run_sql.py
    python solutions/submissions/nikunj/03_big_data/spark_starter.py
    docker compose up -d
    python solutions/submissions/nikunj/03_big_data/kafka_starter.py --mode producer
    python solutions/submissions/nikunj/03_big_data/kafka_starter.py --mode consumer
    docker build -t presight-etl .
    docker run --rm -v "$(pwd)/outputs:/app/outputs" presight-etl
    docker exec presight-airflow-scheduler airflow dags unpause presight_etl_pipeline
    docker exec presight-airflow-scheduler airflow dags trigger presight_etl_pipeline

Airflow page: http://localhost:8081 (login admin / admin). `docker-compose.override.yml` points Airflow at the DAG folder in `solutions/`, so `starter_files/` is never touched.

- The first script writes the cleaned CSVs that `run_sql.py` and the dashboard read, so it must run first.
- Run the Kafka producer once only. A second run adds the same 8,333 messages again, and the consumer's offsets would need resetting.
- `etl_starter.py` and `data_model_starter.sql` hold tasks from several pillars, so identical copies sit in each pillar folder they belong to. `starter_files/` is unchanged from the template.
- `outputs/` holds what the pipelines write by default, which is the path the task text gives. `outputs/results/nikunj/<pillar>/` holds copies in the layout the README asks for.

## 3. Decisions and assumptions

### Pillar 1
- **1.1:** Missing budget or cost becomes 0, as the task says. About 60 of 500 projects (12%) had one missing, so their variance and utilisation reflect that 0. Utilisation is 0 when the budget is 0, which avoids dividing by zero. `risk_level` uses `.apply` across 500 rows. At larger scale `np.select` would be used.
- **1.3:** Five issues were found and fixed (the fifth, status and reporting-line conflicts, is described under "Pillar 1 data decisions" below), each logged with its row count: 10 missing emails (placeholder `unknown@presight.ai`), 8 invalid hire dates (5 values of `-999` and 3 of `99999-01-01`, set to missing), 5 negative `years_experience` values (set to 0), and 3 Junior salaries between 66,797 and 76,507 (replaced with the median of the other Juniors, 14,191.5). The "status conflicts" category in the task was not investigated beyond checking that status contains only Active and Inactive.
- **1.2:** Surrogate keys on all dimensions, with source IDs kept as natural keys. `dim_employee` is SCD Type 2: 1,826 history rows covering 594 employees become 1,825 versions (one same-day change is merged) using `LEAD()`, and the other 406 employees get one current row, giving 2,231 rows for 1,000 employees. The validation queries show no employee with two current rows and no overlapping periods. The 8 employees with corrupted hire dates get `valid_from = 2000-01-01`, because the column cannot be null, and the reason is recorded in `change_reason`. `bridge_employee_project` holds only manager links (500 rows), because the data has no team-member assignments.

### Pillar 2
- **2.1:** Section 3 holds the six questions in the assignment's wording and column format (the starter file's own question list was different, so Section 3 was rewritten to match the assignment). Q1 and Q2 read budgets and costs from `projects_clean.csv` because `dim_project` does not store them. Q2 treats active as status In Progress and uses each manager's current `dim_employee` row (`is_current = TRUE`). It returns zero rows because the busiest manager has exactly three in-progress projects. Q3 lists every vendor with a HIGH, MEDIUM or NORMAL flag; the largest share is 4.36%, so all are NORMAL. Q4 sums Pending and Disputed transactions per project and keeps those above 50,000 AED (all amounts are AED). Q5 returns every month per category with a running total and the month-over-month change, built from `date_key`. Q6 self-joins `dim_employee` (the next version starts the day after the previous one ends) and returns the 20 largest raises.
- **2.2:** 740 missing amounts become 0.0 in `amount_aed`. `is_approved` is False for the 2,444 transactions with no approver.
- **2.3:** Measured on in-memory tables, not CSV reads. Original query: 3.0 ms. Rewrite (explicit joins, a window function in place of the AVG subquery, early filters, only the needed columns): 2.2 ms, and 1.5 ms on a table sorted by payment_status, which is 2.06x faster. The 10x mentioned in the brief is not reachable here, because DuckDB already runs the original with hash joins and computes the AVG once. A 2.5-million-row test showed the window version slower (0.49x), so at scale the subquery form on sorted storage is better (1.29x). DuckDB indexes gave no gain (0.96x to 0.97x); the production indexes in Section 4 are written for PostgreSQL and were not tested there. Full EXPLAIN ANALYZE plans are in the SQL file and in `outputs/results/nikunj/02_sql_and_viz/`.
- **2.4:** Built in Power BI Service (browser), because Power BI Desktop is Windows-only.

### Pillar 3
- **3.1:** The Spark session is pinned to UTC, so dates and hours do not depend on the machine's timezone. The instructions ask for 5 tables and the starter file lists 4, so the instructions were followed. `escalation_log` matches each raised escalation to the first resolution on the same project before that project's next raise, which avoids the duplicates of a plain join on `project_id`. 867 of 1,969 escalations match. 1,933 resolved events exist, so about 1,066 match no raise under this rule, and the data appears to have been generated with resolutions independent of raises. Total run time was 27.77s, of which about 6s is Spark start-up, giving about 3,600 events per second. Fixed overhead dominates at this data size, so the figure is not a scale benchmark. Per-table timings are taken at the write step, because Spark evaluates lazily.
- **3.2:** 8,333 events produced and 8,333 consumed. 14 critical escalations were forwarded, matching the count in the source file. The consumer read at about 23,300 messages per second because it was reading stored messages, not a live stream. The consumer was run twice: the first run lacked some summary fields, so the offsets and the escalations topic were reset, and `summary.json` comes from the second run.
- **3.3:** The DAG runs seven steps in the order the task describes (three extracts in parallel, the quality gate, transform, load, report) at 06:00 Asia/Dubai every day, with `catchup=False`, one active run and two retries five minutes apart. The README's steps could not be followed as written: Airflow's DAG folder is `starter_files/`, so deleting and writing files there would change the read-only folder. A `docker-compose.override.yml` points Airflow at `03_big_data/airflow_dags/` instead and shares `04_infrastructure/` as `/opt/airflow/etl`, which is where the DAG imports the ETL from. The container runs Python 3.8 and pandas 2.0.3 and produced the same cleaned files as the local pipeline. Steps pass row counts and the quality results through XCom and reload their own data; the cleaned tables pass from transform to load as temporary files. The quality gate fails the run when a primary or foreign key column is under 80% complete, when primary keys are duplicated, or when a foreign key has no match. It does not retry, because bad data does not fix itself. Other failures, such as the invalid hire dates, are listed in the report and handled by the cleaning step. Tested: a normal run succeeded with 500, 1,000 and 50,000 rows and wrote the report. A run with the threshold raised to 101% (`--conf '{"min_key_completeness": 1.01}'`) failed at the gate, the four later steps were marked `upstream_failed`, no report was written, and the alert line appeared in the log. The evidence is in `outputs/results/nikunj/03_big_data/airflow/`.

### Pillar 4
- **4.1:** Multi-stage build on `python:3.11-slim`, with the folders set by `DATA_DIR` and `OUTPUT_DIR`. It installs from `requirements-etl.txt`, a trimmed file pinned to pandas 2.3.3 and numpy 2.0.2, instead of the full `requirements.txt`, which also pulls in Airflow and other tools the ETL does not import. The container produces the same cleaned CSVs as the local run. The run takes about 1.0s, and the image is 431 MB on disk (88.7 MB of content). The optional `docker-compose.override.yml` was not done.
- **4.2:** Source systems, update frequencies and owner roles are not in the data, so they are assumptions marked **[A]**. Retention periods follow published UAE guidance (Corporate Tax records 7 years, VAT 5 years, employee records at least 2 years after termination). Salary history is set at employment plus 7 years, based on the reasoning that pay records support tax returns. Legal should confirm this.
- **4.3:** Six configurable checks, with rules in `DQ_CONFIG`. On the cleaned data all 18 checks pass. On the raw employees file the framework fails on exactly the known problems (5 negative experience values, 8 invalid dates, 3 salary-by-level outliers). Project `start_date`, `end_date` and `duration_days` are required only where the status implies a date, because blanks follow the status: every blank start date is Not Started or On Hold, and no Completed project lacks an end date. Salary history has no entry in `DQ_CONFIG`.

## 4. Known gaps
- Airflow: failure alerts are written to the log only (email is not configured). The DAG is left paused. The log link inside the alert uses Airflow's default port 8080, which on this setup is Kafka UI, so use port 8081 instead.
- Bonus items not done: the three extra DQ checks (distribution, freshness, outlier). The Docker Compose bonus is done: `docker compose run --rm etl` runs the containerised ETL.
- The pipeline's DQ checks run on cleaned data, so they act as a safety net for new data and do not re-detect problems already fixed.
- Sections 1, 3 and 5 of the governance document contain assumptions, and the retention periods need Legal's confirmation.

## 5. Environment and tools
- MacBook Pro (Apple M3 Pro) managed by IT, with no sudo access. Python 3.9 virtual environment, pandas 2.3.3, numpy 2.0.2, PySpark 3.5.0 on Java 17.0.12, DuckDB, kafka-python, Docker Desktop, Power BI Service.
- I ran every script and container myself on my own machine, checked the outputs against the datasets, and reviewed the code so I can explain it in the panel interview. The task design, the decisions recorded in these notes, and the submission are my own responsibility.

## Pillar 1 data decisions (added after review)
- projects_clean.csv has 17 columns: 11 source columns plus 6 derived (budget_variance, is_over_budget, duration_days, budget_utilisation_pct, status_category, risk_level). The brief quotes 7, 4 and 15 in different places; the written steps define these 6.
- dim_employee uses each history row as one version (the history file already contains the Hire record), so the last history row is the current version: 2,231 rows in total.
- Same-day changes (EMP0084: raise and promotion on 2025-03-02): only the last change of that day is kept, because the earlier one was never in force for a full day and would create an inverted period.
- Eight employees with a corrupted hire_date and no history get a flagged placeholder valid_from of 2000-01-01.
- Salary: three Junior employees (EMP0356, EMP0867, EMP0900) had salary outliers (66k-77k against a Junior norm below 20k), replaced with the Junior median in employees_clean (DQ Issue 4). For EMP0356 and EMP0900 the history file carried the same bad value, so the current dimension row is reset to the cleaned salary and marked in change_reason; earlier versions are untouched.
- Status conflicts (DQ Issue 5): no active employee reports to an inactive manager and no inactive employee manages a project. One employee managing themselves and five manager_id values that do not exist were set to blank. Six inactive employees have a 2025+ salary change; the file has no termination date, so this is reported, not changed.
- Task 1.3 quality summary (rows affected per fix type): outputs/employees_cleaning_summary.md; the DQ framework results are in outputs/dq_report_employees.md.

- Task 4.1: the Dockerfile installs from requirements-etl.txt (pandas and numpy only) instead of the full requirements.txt, which also pulls in Airflow, Spark and Kafka that the ETL does not use. The pipeline runs with `docker build -t presight-etl .` and `docker run -v $(pwd)/outputs:/app/outputs presight-etl`, or with the bonus `docker compose run --rm etl`.
- **2.2 (added):** the enriched transactions now include `transaction_year_month`, and `outputs/pipeline_summary.txt` records the run timestamp, row counts before and after, the null-handling decisions (740 null amounts, 2,444 null approvers) and the run time (about 0.6 seconds).
- **2.4 (updated):** `outputs/presight_dashboard.pbix` is one page with KPI cards (total budget, total actual spend, % over-budget projects at 29%, total transactions), actual spend vs budget by department, monthly spend by category, the top 10 projects by budget variance, a vendor donut (top 5 plus Other) and slicers for region, project status and year, plus a title with name and date. The PDF export is next to it in the results folder.
- **3.3 (clarification):** the pipeline report lists failures of the raw-data quality checks (the known employee problems that the cleaning step repairs). Only the critical conditions described above (key columns under 80% complete, duplicate primary keys, unmatched foreign keys) stop the run, so a run can pass the gate while the raw-data section shows failures.
