-- =============================================================
-- StackUp Engineering Academy — Data Engineering Assessment
-- Starter File: data_model_starter.sql
-- Pillars: Foundations (Task 1.2) | SQL & Viz (Tasks 2.1, 2.3)
-- =============================================================
--
-- SCENARIO
-- --------
-- Presight runs a project management platform. You are designing
-- the data warehouse layer that will power analytics dashboards
-- for Finance, Operations, and Executive leadership.
--
-- The source data comes from three operational tables:
--   projects      → datasets/projects.csv
--   employees     → datasets/employees.csv
--   transactions  → datasets/transactions.json
--
-- HOW TO USE
-- ----------
-- This file is divided into four sections.
-- Work through each section in order.
-- Run against your local database (SQLite, PostgreSQL, or DuckDB all work).
-- =============================================================


-- ===========================================================================
-- SECTION 1 — TASK 1.2: Design the data model (Star Schema)
-- ===========================================================================
--
-- Design a star schema for the Presight project analytics warehouse.
--
-- REQUIREMENTS:
--   - One central fact table: fact_transactions
--   - At minimum four dimension tables:
--       dim_project, dim_employee, dim_vendor, dim_date
--   - fact_transactions must include foreign keys to all four dimensions
--   - dim_date must be a proper date dimension (not just a date column)
--     with columns for year, quarter, month, month_name, week, day, is_weekend
--   - Use surrogate keys (integer PKs) on all dimension tables
--   - Preserve the original source system IDs as natural keys
--   - Add a dim_employee_project bridge table to handle the many-to-many
--     relationship between employees and projects (one employee can manage
--     multiple projects; one project can have multiple team members)
--
-- BONUS:
--   - Add a slowly-changing dimension (SCD Type 2) design to dim_employee
--     to track salary changes over time
--
-- DOCUMENT YOUR DECISIONS:
--   Write a comment before each table explaining why you designed it that way.

-- TODO: Create dim_date
CREATE TABLE dim_date (
    date_key        INTEGER PRIMARY KEY,   -- surrogate key, format YYYYMMDD
    full_date       DATE NOT NULL,
    year            INTEGER NOT NULL,
    quarter         INTEGER NOT NULL,
    month           INTEGER NOT NULL,
    month_name      VARCHAR(20) NOT NULL,
    week            INTEGER NOT NULL,
    day             INTEGER NOT NULL,
    day_of_week     VARCHAR(10) NOT NULL,
    is_weekend      BOOLEAN NOT NULL
);


-- TODO: Create dim_project
CREATE TABLE dim_project (
    project_key         INTEGER PRIMARY KEY,
    project_id          VARCHAR(20) NOT NULL UNIQUE,  -- natural key from source system
    project_name        VARCHAR(200),
    department           VARCHAR(100),
    status               VARCHAR(50),
    status_category      VARCHAR(20),
    priority             VARCHAR(20),
    region                VARCHAR(50),
    risk_level            VARCHAR(20)
);


-- TODO: Create dim_employee
CREATE TABLE dim_employee (
    employee_key    INTEGER PRIMARY KEY,       -- surrogate key, unique per VERSION
    employee_id     VARCHAR(20) NOT NULL,      -- natural key, repeats across versions
    full_name       VARCHAR(200),
    email           VARCHAR(200),
    department      VARCHAR(100),
    role            VARCHAR(100),
    level           VARCHAR(20),
    salary          DECIMAL(12,2),
    region          VARCHAR(50),
    change_reason   VARCHAR(200),              -- why this version was created
    valid_from      DATE NOT NULL,
    valid_to        DATE NOT NULL,              -- sentinel 9999-12-31 for current row
    is_current      BOOLEAN NOT NULL
);


-- TODO: Create dim_vendor
CREATE TABLE dim_vendor (
    vendor_key      INTEGER PRIMARY KEY,
    vendor_id       VARCHAR(20) NOT NULL UNIQUE,   -- natural key from source
    vendor_name     VARCHAR(200)
);


-- TODO: Create bridge_employee_project (many-to-many)
CREATE TABLE bridge_employee_project (
    employee_key    INTEGER NOT NULL REFERENCES dim_employee(employee_key),
    project_key     INTEGER NOT NULL REFERENCES dim_project(project_key),
    role_on_project VARCHAR(100),               -- e.g. 'Manager', 'Team Member'
    PRIMARY KEY (employee_key, project_key)
);


-- TODO: Create fact_transactions
CREATE TABLE fact_transactions (
    transaction_key     INTEGER PRIMARY KEY,
    transaction_id       VARCHAR(20) NOT NULL UNIQUE,  -- natural key
    project_key           INTEGER REFERENCES dim_project(project_key),
    employee_key           INTEGER REFERENCES dim_employee(employee_key),  -- approver
    vendor_key              INTEGER REFERENCES dim_vendor(vendor_key),
    date_key                  INTEGER REFERENCES dim_date(date_key),
    amount                     DECIMAL(12,2),
    currency                    VARCHAR(10),
    category                     VARCHAR(100),
    payment_status                 VARCHAR(30),
    invoice_ref                      VARCHAR(50)
);


-- ===========================================================================
-- SECTION 2 — Load staging data
-- ===========================================================================
--
-- Before answering the business questions, load your cleaned data
-- (output of etl_starter.py) into the tables above.
--
-- If using SQLite: use .import or INSERT statements
-- If using DuckDB: use read_csv_auto() or read_json_auto()
-- If using PostgreSQL: use COPY or \copy

-- Example (DuckDB):
-- INSERT INTO dim_project SELECT * FROM read_csv_auto('outputs/projects_clean.csv');

-- TODO: Load your data here
-- Load dim_project
INSERT INTO dim_project
SELECT
    ROW_NUMBER() OVER () AS project_key,
    project_id,
    project_name,
    department,
    status,
    status_category,
    priority,
    region,
    risk_level
FROM read_csv_auto('outputs/projects_clean.csv');

-- Load dim_vendor (deduplicated from transactions)
INSERT INTO dim_vendor
SELECT
    ROW_NUMBER() OVER () AS vendor_key,
    vendor_id,
    vendor_name
FROM (
    SELECT DISTINCT vendor_id, vendor_name
    FROM read_json_auto('datasets/transactions.json')
);

-- Load dim_date (generated calendar range covering all data dates)
INSERT INTO dim_date
SELECT
    CAST(strftime(d, '%Y%m%d') AS INTEGER) AS date_key,
    d AS full_date,
    EXTRACT(YEAR FROM d) AS year,
    EXTRACT(QUARTER FROM d) AS quarter,
    EXTRACT(MONTH FROM d) AS month,
    strftime(d, '%B') AS month_name,
    EXTRACT(WEEK FROM d) AS week,
    EXTRACT(DAY FROM d) AS day,
    strftime(d, '%A') AS day_of_week,
    (EXTRACT(DOW FROM d) IN (0, 6)) AS is_weekend
FROM range(DATE '2013-01-01', DATE '2026-12-31', INTERVAL 1 DAY) AS t(d);

-- Load dim_employee — SCD Type 2
-- Part A: employees WITH history — each history row becomes one version
-- Part A: employees WITH history, one row per change record.
-- Same-day changes (e.g. EMP0084: a raise and a promotion on 2025-03-02):
-- only the LAST change of that day is kept. The earlier one was never in
-- force for a full day and would create an inverted validity period.
INSERT INTO dim_employee
WITH hist AS (
    SELECT *, ROW_NUMBER() OVER () AS file_order
    FROM read_csv_auto('datasets/employees_salary_history.csv')
),
dedup AS (
    SELECT * FROM hist
    QUALIFY ROW_NUMBER() OVER (PARTITION BY employee_id, effective_date ORDER BY file_order DESC) = 1
)
SELECT
    ROW_NUMBER() OVER (ORDER BY employee_id, effective_date) AS employee_key,
    employee_id,
    NULL AS full_name,
    NULL AS email,
    NULL AS department,
    new_role AS role,
    new_level AS level,
    new_salary AS salary,
    NULL AS region,
    change_reason,
    effective_date AS valid_from,
    COALESCE(
        LEAD(effective_date) OVER (PARTITION BY employee_id ORDER BY effective_date) - INTERVAL 1 DAY,
        DATE '9999-12-31'
    ) AS valid_to,
    LEAD(effective_date) OVER (PARTITION BY employee_id ORDER BY effective_date) IS NULL AS is_current
FROM dedup;

-- Part B: employees WITHOUT any history — single current-only row
-- Note: 8 employees had corrupted hire_date values (-999 / 99999-01-01),
-- identified and nulled during Task 1.3 cleaning. Since valid_from cannot
-- be null, we fall back to a clearly-flagged sentinel date (2000-01-01)
-- and document this in change_reason.
INSERT INTO dim_employee
SELECT
    (SELECT COALESCE(MAX(employee_key), 0) FROM dim_employee) + ROW_NUMBER() OVER (ORDER BY employee_id) AS employee_key,
    employee_id,
    full_name,
    email,
    department,
    role,
    level,
    salary,
    region,
    CASE WHEN hire_date IS NULL THEN 'No change history (hire_date unknown - source data quality issue)'
         ELSE 'No change history' END AS change_reason,
    COALESCE(hire_date, DATE '2000-01-01') AS valid_from,
    DATE '9999-12-31' AS valid_to,
    TRUE AS is_current
FROM read_csv_auto('outputs/employees_clean.csv')
WHERE employee_id NOT IN (SELECT DISTINCT employee_id FROM dim_employee);

-- Backfill full_name, email, department, region into dim_employee
-- These fields are stable per employee (don't change with salary/role history),
-- so we can safely copy them from employees_clean.csv into every version.
UPDATE dim_employee
SET full_name = ec.full_name,
    email = ec.email,
    department = ec.department,
    region = ec.region
FROM read_csv_auto('outputs/employees_clean.csv') ec
WHERE dim_employee.employee_id = ec.employee_id;

-- Reconcile the CURRENT salary with the cleaned employee data (DQ Issue 4).
-- Three Junior employees had data-entry salary outliers in the source, and the
-- history file inherited the same bad value in the latest version. The current
-- version takes the cleaned salary; earlier versions stay exactly as recorded.
UPDATE dim_employee
SET salary = ec.salary,
    change_reason = change_reason || ' | current salary reset to cleaned value (Junior outlier, DQ Issue 4)'
FROM read_csv_auto('outputs/employees_clean.csv') ec
WHERE dim_employee.employee_id = ec.employee_id
  AND dim_employee.is_current = TRUE
  AND dim_employee.salary <> ec.salary;

-- Load bridge_employee_project — link project managers to their projects
INSERT INTO bridge_employee_project
SELECT
    e.employee_key,
    dp.project_key,
    'Manager' AS role_on_project
FROM read_csv_auto('outputs/projects_clean.csv') p
JOIN dim_project dp ON dp.project_id = p.project_id
JOIN dim_employee e
  ON e.employee_id = p.project_manager_id
  AND e.is_current = TRUE;

-- Load fact_transactions — resolve all natural keys to surrogate keys
INSERT INTO fact_transactions
SELECT
    ROW_NUMBER() OVER () AS transaction_key,
    t.transaction_id,
    dp.project_key,
    de.employee_key,
    dv.vendor_key,
    CAST(strftime(t.transaction_date, '%Y%m%d') AS INTEGER) AS date_key,
    t.amount,
    t.currency,
    t.category,
    t.payment_status,
    t.invoice_ref
FROM read_json_auto('datasets/transactions.json') t
LEFT JOIN dim_project dp ON dp.project_id = t.project_id
LEFT JOIN dim_employee de ON de.employee_id = t.approved_by AND de.is_current = TRUE
LEFT JOIN dim_vendor dv ON dv.vendor_id = t.vendor_id;


-- ===========================================================================
-- SCD Type 2 Validation Queries (Task 1.2 requirement)
-- ===========================================================================

-- Q1: No employee has more than one current record
SELECT employee_id, COUNT(*) AS current_count
FROM dim_employee
WHERE is_current = TRUE
GROUP BY employee_id
HAVING COUNT(*) > 1;     -- Must return zero rows

-- Q2: Show employees with version history
SELECT employee_id, COUNT(*) AS version_count
FROM dim_employee
GROUP BY employee_id
ORDER BY version_count DESC
LIMIT 10;     -- Expect employees with 2-5 versions

-- Q3: Self-join to detect overlapping periods per employee
SELECT a.employee_id, a.valid_from, a.valid_to, b.valid_from, b.valid_to
FROM dim_employee a
JOIN dim_employee b
  ON a.employee_id = b.employee_id
  AND a.employee_key != b.employee_key
  AND a.valid_from < b.valid_to
  AND b.valid_from < a.valid_to;    -- Must return zero rows
-- ===========================================================================
-- SECTION 3 — TASK 2.1: Answer six business questions
-- ===========================================================================
-- Every query has an approach comment. They run against the warehouse built
-- by Section 2 plus the cleaned projects file.

-- ---------------------------------------------------------------------------
-- Q1. DEPARTMENT BUDGET PERFORMANCE
-- Departments that spent more than 90% of their total budget (this also
-- includes departments that are over budget).
-- ---------------------------------------------------------------------------
-- Approach: sum budget and actual cost per department from the cleaned
-- projects file, then filter with HAVING because the 90% test applies to the
-- aggregated totals, not to single rows. NULLIF avoids division by zero.
SELECT
    department,
    SUM(budget) AS total_budget,
    SUM(actual_cost) AS total_actual_cost,
    ROUND(SUM(actual_cost) / NULLIF(SUM(budget), 0) * 100, 2) AS spend_percentage,
    SUM(actual_cost) > SUM(budget) AS over_budget
FROM read_csv_auto('outputs/projects_clean.csv')
GROUP BY department
HAVING SUM(actual_cost) / NULLIF(SUM(budget), 0) * 100 > 90
ORDER BY spend_percentage DESC;


-- ---------------------------------------------------------------------------
-- Q2. PROJECT MANAGER WORKLOAD (current employee data)
-- Managers currently overseeing more than three active projects.
-- ---------------------------------------------------------------------------
-- Approach: active means status = 'In Progress'. Join each project to its
-- manager's CURRENT dim_employee row (is_current = TRUE), so a manager with
-- several historical versions is counted once. Group by employee_id, not by
-- name, so two people with the same name are never merged.
-- Verified: the busiest manager has 3 in-progress projects, so no manager exceeds
-- three and this query correctly returns zero rows on this dataset.
SELECT
    e.full_name,
    e.email,
    COUNT(*) AS active_project_count,
    SUM(p.budget) AS combined_budget_responsibility,
    SUM(p.actual_cost) AS combined_actual_spend
FROM read_csv_auto('outputs/projects_clean.csv') p
JOIN dim_employee e
    ON e.employee_id = p.project_manager_id
   AND e.is_current = TRUE
WHERE p.status = 'In Progress'
GROUP BY e.employee_id, e.full_name, e.email
HAVING COUNT(*) > 3
ORDER BY active_project_count DESC;


-- ---------------------------------------------------------------------------
-- Q3. VENDOR CONCENTRATION RISK
-- Each vendor's share of total transaction spend with a risk flag:
-- HIGH above 10%, MEDIUM from 5% to 10%, otherwise NORMAL.
-- ---------------------------------------------------------------------------
-- Approach: aggregate per vendor in a CTE, then divide by the grand total.
-- All vendors are listed with their flag (the NORMAL class only makes sense
-- if they are shown), and the same result feeds the dashboard donut chart.
-- In this data no vendor is above 5%, so every flag is NORMAL.
WITH vendor_totals AS (
    SELECT
        dv.vendor_name,
        SUM(ft.amount) AS total_spend,
        COUNT(*) AS transaction_count
    FROM fact_transactions ft
    JOIN dim_vendor dv
        ON dv.vendor_key = ft.vendor_key
    GROUP BY dv.vendor_name
)
SELECT
    vendor_name,
    total_spend,
    transaction_count,
    ROUND(total_spend / (SELECT SUM(total_spend) FROM vendor_totals) * 100, 2) AS percentage_of_total_spend,
    CASE
        WHEN total_spend / (SELECT SUM(total_spend) FROM vendor_totals) * 100 > 10 THEN 'HIGH'
        WHEN total_spend / (SELECT SUM(total_spend) FROM vendor_totals) * 100 >= 5 THEN 'MEDIUM'
        ELSE 'NORMAL'
    END AS risk_flag
FROM vendor_totals
ORDER BY percentage_of_total_spend DESC;


-- ---------------------------------------------------------------------------
-- Q4. PROJECTS WITH OPEN FINANCIAL ISSUES
-- Projects whose Pending or Disputed transactions total more than 50,000 AED.
-- ---------------------------------------------------------------------------
-- Approach: keep only open transactions (Pending or Disputed) before
-- grouping, so the count and the value describe open items only. HAVING
-- applies the 50,000 threshold to the per-project total. Amounts are in AED.
SELECT
    p.project_id,
    p.project_name,
    p.department,
    p.status AS project_status,
    COUNT(*) AS open_transaction_count,
    SUM(ft.amount) AS open_transaction_value
FROM fact_transactions ft
JOIN dim_project dp
    ON dp.project_key = ft.project_key
JOIN read_csv_auto('outputs/projects_clean.csv') p
    ON p.project_id = dp.project_id
WHERE ft.payment_status IN ('Pending', 'Disputed')
GROUP BY p.project_id, p.project_name, p.department, p.status
HAVING SUM(ft.amount) > 50000
ORDER BY open_transaction_value DESC;


-- ---------------------------------------------------------------------------
-- Q5. MONTHLY SPEND TREND WITH RUNNING TOTAL
-- Spend per month and category, a running total inside each category and
-- the month-over-month percentage change.
-- ---------------------------------------------------------------------------
-- Approach: build YYYY-MM from date_key (an integer such as 20240315), sum
-- per month and category in a CTE, then use window functions per category:
-- SUM() OVER for the running total and LAG() for the previous month.
WITH monthly AS (
    SELECT
        substr(CAST(date_key AS VARCHAR), 1, 4) || '-' || substr(CAST(date_key AS VARCHAR), 5, 2) AS year_month,
        category,
        SUM(amount) AS monthly_spend
    FROM fact_transactions
    GROUP BY 1, 2
)
SELECT
    year_month,
    category,
    monthly_spend,
    SUM(monthly_spend) OVER (PARTITION BY category ORDER BY year_month) AS running_total,
    ROUND((monthly_spend - LAG(monthly_spend) OVER (PARTITION BY category ORDER BY year_month))
          / NULLIF(LAG(monthly_spend) OVER (PARTITION BY category ORDER BY year_month), 0) * 100, 2) AS month_over_month_pct_change
FROM monthly
ORDER BY category, year_month;


-- ---------------------------------------------------------------------------
-- Q6. EMPLOYEE COMPENSATION HISTORY ANALYSIS
-- The 20 largest single salary increases, using the SCD2 history.
-- ---------------------------------------------------------------------------
-- Approach: self-join dim_employee. Version a is the previous version and
-- version b is the next one: b starts the day after a ends (valid_to is
-- inclusive in this table). Only real increases are kept, then the 20
-- largest in AED are returned.
SELECT
    a.employee_id,
    a.full_name,
    b.valid_from AS change_date,
    a.salary AS previous_salary,
    b.salary AS new_salary,
    b.salary - a.salary AS increase_amount,
    ROUND((b.salary - a.salary) / a.salary * 100, 2) AS increase_pct
FROM dim_employee a
JOIN dim_employee b
    ON b.employee_id = a.employee_id
   AND b.valid_from = a.valid_to + INTERVAL 1 DAY
WHERE b.salary > a.salary
ORDER BY increase_amount DESC
LIMIT 20;


-- ===========================================================================
-- SECTION 4 — TASK 2.3: Query optimisation
-- ===========================================================================
--
-- The following query runs slowly in production. It is used on the finance
-- dashboard and executes hundreds of times per day.
--
-- YOUR TASKS:
--   a) Run EXPLAIN or EXPLAIN ANALYZE on the query (depending on your DB)
--      and paste the output as a comment. Identify the bottleneck.
--
--   b) Rewrite the query to improve performance.
--      You may restructure it, add CTEs, change joins, etc.
--
--   c) Write a comment explaining:
--      - What was wrong with the original query
--      - What you changed and why
--      - What indexes (if any) you would add in production
--
-- NOTE: Load sufficient data to make the performance difference meaningful.
--       If running on a small dataset, describe what you would observe at scale.

-- ORIGINAL QUERY (do not modify this — rewrite it in section 4b below)
-- ---------------------------------------------------------------------------
SELECT
    e.full_name,
    e.department,
    e.role,
    p.project_name,
    p.status,
    p.budget,
    p.actual_cost,
    t.amount,
    t.category,
    t.payment_status,
    t.transaction_date
FROM employees e, projects p, transactions t
WHERE e.employee_id = p.project_manager_id
AND   p.project_id  = t.project_id
AND   p.status NOT IN ('Completed', 'On Hold')
AND   t.payment_status = 'Pending'
AND   t.amount > (
        SELECT AVG(amount)
        FROM transactions
        WHERE payment_status = 'Pending'
      )
ORDER BY e.department, t.amount DESC;

-- ---------------------------------------------------------------------------
-- 4a) EXPLAIN output and bottleneck analysis (paste as comment):
-- ---------------------------------------------------------------------------
-- EXPLAIN ANALYZE results (DuckDB, run against cleaned CSVs):
-- Total execution time: 0.473s
--
-- Bottleneck identified: the query plan shows a NESTED_LOOP_JOIN specifically
-- for the "amount > SUBQUERY" comparison. This is the slowest join type DuckDB
-- offers -- it cannot use a fast HASH_JOIN here because the comparison is against
-- a dynamically computed scalar (AVG(amount)), not a simple equality match.
-- By contrast, the employee/project/transaction joins (equality-based) all
-- correctly use HASH_JOIN, which is fast. The correlated subquery pattern
-- (SELECT AVG(amount) FROM transactions WHERE payment_status = 'Pending')
-- is the specific bottleneck -- it also has to be evaluated as a standalone
-- scan+aggregate before the nested loop can run at all.
--
-- At scale (millions of rows), a NESTED_LOOP_JOIN degrades quadratically,
-- making this pattern the biggest risk in production.


-- ---------------------------------------------------------------------------
-- 4b) REWRITTEN QUERY
-- ---------------------------------------------------------------------------
-- Optimized version: calculate avg_pending_amount ONCE using a CTE,
-- then join against it as a single-row table instead of a per-row subquery.
-- Also switched from implicit comma-joins to explicit JOIN syntax for clarity
-- and to help the query planner choose HASH_JOIN wherever possible.

WITH avg_pending AS (
    SELECT AVG(amount) AS avg_amount
    FROM read_csv_auto('outputs/transactions_clean.csv')
    WHERE payment_status = 'Pending'
)

SELECT
    e.full_name,
    e.department,
    e.role,
    p.project_name,
    p.status,
    p.budget,
    p.actual_cost,
    t.amount,
    t.category,
    t.payment_status,
    t.transaction_date
FROM read_csv_auto('outputs/transactions_clean.csv') t
JOIN read_csv_auto('outputs/projects_clean.csv') p
    ON p.project_id = t.project_id
JOIN read_csv_auto('outputs/employees_clean.csv') e
    ON e.employee_id = p.project_manager_id
CROSS JOIN avg_pending
WHERE p.status NOT IN ('Completed', 'On Hold')
  AND t.payment_status = 'Pending'
  AND t.amount > avg_pending.avg_amount
ORDER BY e.department, t.amount DESC;


-- ---------------------------------------------------------------------------
-- 4c) Explanation of changes and indexing strategy
-- ---------------------------------------------------------------------------
-- CHANGES MADE:
-- 1. Replaced the correlated subquery (SELECT AVG(amount)...) with a CTE
--    (WITH avg_pending AS ...), ensuring the average is computed exactly
--    once rather than repeatedly.
-- 2. Switched from implicit comma-joins to explicit JOIN syntax for clarity
--    and to help the query planner.
--
-- RESULT: 0.473s -> 0.355s (~25% improvement).
--
-- HONEST LIMITATION: the query plan still shows a NESTED_LOOP_JOIN for the
-- final "amount > avg_amount" comparison, even after optimization. This is
-- because a NESTED_LOOP_JOIN is required whenever the join/filter condition
-- is an INEQUALITY (>), not an equality match -- DuckDB (and most query
-- engines) can only use fast HASH_JOINs for equality conditions. Our CTE
-- eliminated the redundant recomputation of the average, but could not
-- eliminate the nested loop itself, since that is a structural requirement
-- of inequality comparisons, not an inefficiency in the query's writing.
--
-- INDEXES I would add in a production database (PostgreSQL):
-- 1. CREATE INDEX idx_transactions_payment_status ON transactions(payment_status);
--    -- speeds up the WHERE payment_status = 'Pending' filter and the CTE's
--       filtered aggregate, both of which scan on this column.
-- 2. CREATE INDEX idx_transactions_project_id ON transactions(project_id);
--    -- speeds up the join between transactions and projects.
-- 3. CREATE INDEX idx_projects_manager_id ON projects(project_manager_id);
--    -- speeds up the join between projects and employees.
-- Note: DuckDB is a columnar, in-memory analytical engine and does not use
-- traditional B-tree indexes the way PostgreSQL does -- these index
-- recommendations apply specifically to a production RDBMS like PostgreSQL,
-- not to this DuckDB testing environment.