# Submission notes

**Candidate:** Nikunj Sharma
**Repository:** https://github.com/nikunjsharma1410/stackup-engineering-academy_assessment
**Date:** 13 December 2026

## 1. Status

12 of 13 tasks are complete. Task 3.3 (Airflow) is not complete at the time of writing.

Code paths below are relative to `solutions/submissions/nikunj/`.

| Task | Status | Code | Output |
|---|---|---|---|
| 1.1 Clean and transform projects | Done | `01_foundations/etl_starter.py` | `outputs/projects_clean.csv` |
| 1.2 Star schema with SCD Type 2 | Done | `01_foundations/data_model_starter.sql` | warehouse built by `02_sql_and_viz/run_sql.py` |
| 1.3 Employee data quality | Done | `01_foundations/etl_starter.py` | `outputs/employees_clean.csv` |
| 2.1 Business questions | Done | `02_sql_and_viz/data_model_starter.sql` (Section 3) | queries with approach comments |
| 2.2 Transactions ETL | Done | `02_sql_and_viz/etl_starter.py` | `outputs/transactions_clean.csv` |
| 2.3 Query optimisation | Done | `02_sql_and_viz/data_model_starter.sql` (Section 4) | 0.473s before, 0.355s after |
| 2.4 Dashboard | Done | Power BI Service | `outputs/results/nikunj/02_sql_and_viz/` (PDF and .pbix) |
| 3.1 Spark | Done | `03_big_data/spark_starter.py` | `outputs/spark/` (5 Parquet tables) |
| 3.2 Kafka | Done | `03_big_data/kafka_starter.py` | `outputs/kafka/summary.json` |
| 3.3 Airflow | Not complete | none | none |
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

- The first script writes the cleaned CSVs that `run_sql.py` and the dashboard read, so it must run first.
- Run the Kafka producer once only. A second run adds the same 8,333 messages again, and the consumer's offsets would need resetting.
- `etl_starter.py` and `data_model_starter.sql` hold tasks from several pillars, so identical copies sit in each pillar folder they belong to. `starter_files/` is unchanged from the template.
- `outputs/` holds what the pipelines write by default, which is the path the task text gives. `outputs/results/nikunj/<pillar>/` holds copies in the layout the README asks for.

## 3. Decisions and assumptions

### Pillar 1
- **1.1:** Missing budget or cost becomes 0, as the task says. About 60 of 500 projects (12%) had one missing, so their variance and utilisation reflect that 0. Utilisation is 0 when the budget is 0, which avoids dividing by zero. `risk_level` uses `.apply` across 500 rows. At larger scale `np.select` would be used.
- **1.3:** Four issues were found and fixed, each logged with its row count: 10 missing emails (placeholder `unknown@presight.ai`), 8 invalid hire dates (5 values of `-999` and 3 of `99999-01-01`, set to missing), 5 negative `years_experience` values (set to 0), and 3 Junior salaries between 66,797 and 76,507 (replaced with the median of the other Juniors, 14,191.5). The "status conflicts" category in the task was not investigated beyond checking that status contains only Active and Inactive.
- **1.2:** Surrogate keys on all dimensions, with source IDs kept as natural keys. `dim_employee` is SCD Type 2: 1,826 history rows covering 594 employees become versions using `LEAD()`, and the other 406 employees get one current row, giving 2,232 rows for 1,000 employees. The validation queries show no employee with two current rows and no overlapping periods. The 8 employees with corrupted hire dates get `valid_from = 2000-01-01`, because the column cannot be null, and the reason is recorded in `change_reason`. `bridge_employee_project` holds only manager links (500 rows), because the data has no team-member assignments.

### Pillar 2
- **2.1:** `dim_project` does not store budget or actual cost, so Q1 and Q2 read them from `projects_clean.csv`. Q3 returns zero rows, since the largest vendor share is 4.36%. Q4 uses the disputed-transaction fallback because events are not in the warehouse: 434 of 500 projects (86.8%) have at least one. Q5 measures the "past 12 months" back from the latest transaction in the data (4 August 2026), not from today.
- **2.2:** 740 missing amounts become 0.0 in `amount_aed`. `is_approved` is False for the 2,444 transactions with no approver.
- **2.3:** A CTE computes the average once, and explicit joins replace comma joins: 0.473s to 0.355s. A nested loop join remains for the `>` comparison, because inequality conditions cannot use a hash join. DuckDB has no B-tree indexes, so the production index advice is written for PostgreSQL.
- **2.4:** Built in Power BI Service (browser), because Power BI Desktop is Windows-only.

### Pillar 3
- **3.1:** The Spark session is pinned to UTC, so dates and hours do not depend on the machine's timezone. The instructions ask for 5 tables and the starter file lists 4, so the instructions were followed. `escalation_log` matches each raised escalation to the first resolution on the same project before that project's next raise, which avoids the duplicates of a plain join on `project_id`. 867 of 1,969 escalations match. 1,933 resolved events exist, so about 1,066 match no raise under this rule, and the data appears to have been generated with resolutions independent of raises. Total run time was 27.77s, of which about 6s is Spark start-up, giving about 3,600 events per second. Fixed overhead dominates at this data size, so the figure is not a scale benchmark. Per-table timings are taken at the write step, because Spark evaluates lazily.
- **3.2:** 8,333 events produced and 8,333 consumed. 14 critical escalations were forwarded, matching the count in the source file. The consumer read at about 23,300 messages per second because it was reading stored messages, not a live stream. The consumer was run twice: the first run lacked some summary fields, so the offsets and the escalations topic were reset, and `summary.json` comes from the second run.

### Pillar 4
- **4.1:** Multi-stage build on `python:3.11-slim`, with the folders set by `DATA_DIR` and `OUTPUT_DIR`. It installs from `requirements-etl.txt`, a trimmed file pinned to pandas 2.3.3 and numpy 2.0.2, instead of the full `requirements.txt`, which also pulls in Airflow and other tools the ETL does not import. The container produces the same cleaned CSVs as the local run. The run takes about 1.0s, and the image is 431 MB on disk (88.7 MB of content). The optional `docker-compose.override.yml` was not done.
- **4.2:** Source systems, update frequencies and owner roles are not in the data, so they are assumptions marked **[A]**. Retention periods follow published UAE guidance (Corporate Tax records 7 years, VAT 5 years, employee records at least 2 years after termination). Salary history is set at employment plus 7 years, based on the reasoning that pay records support tax returns. Legal should confirm this.
- **4.3:** Six configurable checks, with rules in `DQ_CONFIG`. On the cleaned data all 18 checks pass. On the raw employees file the framework fails on exactly the known problems (5 negative experience values, 8 invalid dates, 3 salary-by-level outliers). Project `start_date`, `end_date` and `duration_days` are required only where the status implies a date, because blanks follow the status: every blank start date is Not Started or On Hold, and no Completed project lacks an end date. Salary history has no entry in `DQ_CONFIG`.

## 4. Known gaps
- Task 3.3 (Airflow) is not complete.
- Bonus items not done: the three extra DQ checks (distribution, freshness, outlier) and the Docker Compose override.
- The pipeline's DQ checks run on cleaned data, so they act as a safety net for new data and do not re-detect problems already fixed.
- Sections 1, 3 and 5 of the governance document contain assumptions, and the retention periods need Legal's confirmation.

## 5. Environment and tools
- MacBook Pro (Apple M3 Pro) managed by IT, with no sudo access. Python 3.9 virtual environment, pandas 2.3.3, numpy 2.0.2, PySpark 3.5.0 on Java 17.0.12, DuckDB, kafka-python, Docker Desktop, Power BI Service.
- AI assistance: [Nikunj to complete, following the assessment's rules]
