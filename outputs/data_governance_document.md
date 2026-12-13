# Data Governance Document

**Organisation:** Presight, project management platform
**Author:** Nikunj Sharma
**Date:** 11 December 2026
**Scope:** projects, employees, transactions, employees_salary_history

## 1. Data inventory

Entries marked **[A]** are assumptions made for this assessment, because the exports do not state them. Row counts and growth figures are measured from the supplied files.

| Dataset | Source system | Format | Update frequency | Volume estimate | Daily growth |
|---|---|---|---|---|---|
| projects | Project management platform (operational database) [A] | CSV | Daily extract [A] | 500 rows, 11 columns | about 0.4 new projects a day (about 140 a year) |
| employees | HR information system (HRIS) [A] | CSV | Daily extract [A] | 1,000 rows, 12 columns | about 0.1 hires a day (about 40 a year) |
| transactions | Finance / ERP system [A] | JSON | Daily extract [A] | 50,000 rows, 12 columns | about 30 transactions a day (about 11,000 a year) |
| employees_salary_history | HRIS / payroll [A] | CSV | Monthly extract [A] | 1,826 rows, 10 columns, covering 594 employees | about 0.2 changes a day (about 70 a year) |

**How growth was estimated.** Each figure is the number of rows divided by the time span they cover. Transactions: 50,000 rows over 1,671 days (6 Jan 2022 to 4 Aug 2026). Projects: 435 projects with a start date over 1,151 days (4 Jan 2022 to 28 Feb 2025); 65 projects have not started and have no start date. Employees: 1,000 hires over about 24.6 years. Salary history: 1,826 changes over about 25.4 years. These are historical averages, not forecasts.

**Coverage note.** Salary history covers 594 of 1,000 employees (59%). Employees without a history row have only their current salary on record.

## 2. Data classification

**Classes used**

| Class | Meaning |
|---|---|
| Public | Non-sensitive, shareable externally |
| Internal | Internal use only, no regulatory requirement |
| Confidential | Sensitive business or HR data, restricted access |
| Personal (PII) | Identifies a person; regulatory requirements apply |

**Regulations referenced:** GDPR (Regulation (EU) 2016/679) and the UAE Personal Data Protection Law (PDPL, Federal Decree-Law No. 45 of 2021). Both are tagged wherever a column is personal data, because staff or data subjects may fall under either.

**Rule applied.** A column is tagged PII when it identifies a person or describes a person on its own (names, contact details, identifiers, employment dates and pay). Organisational attributes such as department, role and level are classed Internal. They only become personal data when joined to a named person, and the employees table is access-controlled as a whole. Employee IDs are tagged as indirect identifiers, because pseudonymised data is still personal data under GDPR.

### 2.1 projects

| Column | Classification | Regulation | Note |
|---|---|---|---|
| project_id | Internal | n/a | Business identifier |
| project_name | Internal | n/a | May reveal client work; raise to Confidential for named government clients |
| department | Internal | n/a | |
| status | Internal | n/a | |
| start_date | Internal | n/a | |
| end_date | Internal | n/a | |
| budget | Confidential | n/a | Commercial financial data |
| actual_cost | Confidential | n/a | Commercial financial data |
| project_manager_id | Personal (PII), indirect | GDPR, UAE PDPL | Links to a named employee |
| priority | Internal | n/a | |
| region | Internal | n/a | |

### 2.2 employees

| Column | Classification | Regulation | Note |
|---|---|---|---|
| employee_id | Personal (PII), indirect | GDPR, UAE PDPL | Identifier that resolves to a person |
| full_name | Personal (PII) | GDPR, UAE PDPL | Direct identifier |
| email | Personal (PII) | GDPR, UAE PDPL | Direct identifier, even when it is a work address |
| department | Internal | n/a | |
| role | Internal | n/a | |
| level | Internal | n/a | |
| hire_date | Personal (PII) | GDPR, UAE PDPL | Employment record |
| salary | Confidential (also personal data) | GDPR, UAE PDPL | Pay of an identifiable person |
| manager_id | Personal (PII), indirect | GDPR, UAE PDPL | Links to a named employee |
| region | Internal | n/a | Work location, not a home address |
| status | Internal | n/a | |
| years_experience | Internal | n/a | |

### 2.3 transactions

| Column | Classification | Regulation | Note |
|---|---|---|---|
| transaction_id | Internal | n/a | |
| project_id | Internal | n/a | |
| vendor_id | Internal | n/a | |
| vendor_name | Confidential | n/a | Commercial relationship. Personal data only if a vendor is a sole trader |
| category | Internal | n/a | |
| amount | Confidential | n/a | Financial data |
| currency | Internal | n/a | |
| transaction_date | Internal | n/a | |
| approved_by | Personal (PII), indirect | GDPR, UAE PDPL | Links to a named employee |
| payment_status | Internal | n/a | |
| invoice_ref | Confidential | n/a | Reference to a financial document |
| notes | Internal | n/a | Free text; may contain personal data and needs periodic review |

### 2.4 employees_salary_history

| Column | Classification | Regulation | Note |
|---|---|---|---|
| employee_id | Personal (PII), indirect | GDPR, UAE PDPL | |
| previous_salary | Confidential (also personal data) | GDPR, UAE PDPL | |
| new_salary | Confidential (also personal data) | GDPR, UAE PDPL | |
| previous_role | Confidential | n/a | Career history |
| new_role | Confidential | n/a | Career history |
| previous_level | Confidential | n/a | Career history |
| new_level | Confidential | n/a | Career history |
| effective_date | Confidential | n/a | |
| change_type | Confidential | n/a | |
| change_reason | Confidential | n/a | Free text; may reveal performance or disciplinary context |

**Derived columns in the pipeline outputs.** `approver_name` (copied from `full_name`) is Personal (PII), GDPR and UAE PDPL. `budget_variance`, `budget_utilisation_pct`, `is_over_budget` and `amount_aed` inherit Confidential from the budget, cost and amount they come from. `risk_level`, `status_category`, `is_approved` and the other derived flags are Internal.

## 3. Data ownership

Roles are assumptions **[A]** for this assessment, because no organisation chart was provided.

| Dataset | Data Owner (role) | Data Steward (role) | Access approver |
|---|---|---|---|
| projects | Head of the Project Management Office (PMO) [A] | PMO Data Analyst / Project Controls Lead [A] | Data Owner; Finance reviews requests that include budget fields |
| employees | Head of Human Resources [A] | HR Information Systems (HRIS) Manager [A] | Data Owner, with Data Protection Officer sign-off for bulk exports |
| transactions | Finance Director [A] | Finance Operations Lead, Accounts Payable [A] | Data Owner |
| employees_salary_history | Head of Human Resources, through Compensation & Benefits [A] | Compensation & Benefits Analyst / Payroll Manager [A] | Data Owner and Data Protection Officer, per request and time-limited |

**Owner versus Steward.** The Data Owner is the senior business person accountable for a dataset. They decide what the data may be used for, who may see it and how long it is kept, and they answer for it if something goes wrong. They are not expected to work with the data day to day. The Data Steward looks after the data in practice: keeps definitions clear, watches quality, investigates problems and enforces the owner's rules. In short, the owner sets the rules and the steward makes sure they are followed. In this assessment's pipeline, the data quality reports from Task 4.3 go to the stewards, who investigate failures, while the owners decide whether a threshold in `DQ_CONFIG` should change.

## 4. Retention policy

**Basis for the periods.** Minimum periods come from UAE law. Where more than one rule applies to the same record, the longest is used. Personal data is also not kept longer than necessary (storage limitation under GDPR Article 5(1)(e) and the UAE PDPL), so every period below ends in a disposal action. The periods reflect published guidance as of December 2026 and should be confirmed by Legal before this document is treated as final **[A]**.

| Dataset | Retention period | Justification | Disposal method | Enforced by |
|---|---|---|---|---|
| transactions | 7 years after the end of the tax period the transaction belongs to | **Business:** reconcile project budgets, resolve payment disputes, support audits. **Regulatory:** Corporate Tax records must be kept 7 years after the tax period; VAT records 5 years. The longer period is applied. | Delete rows from the raw, clean and warehouse layers. Keep only aggregated figures that carry no approver identity | Finance Director (Owner), through the Finance Operations Lead (Steward) |
| projects | 7 years after the end of the financial year in which the project closed | **Business:** estimating and benchmarking future projects. **Regulatory:** project costs are linked to transactions that must be kept for 7 years, so the project record must not be removed first. | Delete the record, or anonymise it by removing `project_manager_id` and keep budget and cost totals for benchmarking | Head of PMO (Owner), through the PMO Data Analyst (Steward) |
| employees | Duration of employment plus 2 years after termination | **Business:** HR administration, references, handling claims. **Regulatory:** UAE labour rules set a minimum of 2 years after employment ends for employee records. After that there is no legal need, so storage limitation applies. | Delete or anonymise `full_name`, `email` and `manager_id`. Keep non-identifying attributes only if needed for statistics | Head of HR (Owner), through the HRIS Manager (Steward), with Data Protection Officer oversight |
| employees_salary_history | Duration of employment plus 7 years after termination | See the special consideration below | Secure deletion at the end of the period. If long-term pay statistics are needed, keep aggregates only, with no employee ID | Head of HR through Compensation & Benefits (Owner) and the Payroll Manager (Steward), with Data Protection Officer oversight |

**Special consideration: salary history.** Salary history is kept longer than the employee master record, for three reasons:

1. **Tax.** Staff pay is a cost that tax returns rely on. Records supporting a return must be kept for 7 years after the tax period. An employee's last salary changes fall in their final years of service, so measuring 7 years from termination covers the whole history.
2. **End-of-service pay.** Gratuity depends on pay and length of service. The history is the evidence if a calculation is disputed later.
3. **The labour-law figure is a floor.** The 2-year minimum is the shortest period allowed, not a target.

The research behind this document did not identify a UAE rule that sets a longer period for salary history specifically. The 7-year period therefore rests on the tax reasoning above and should be confirmed by Legal **[A]**.

**How the two periods fit together.** After year 2, the employee's name and email are removed from the master record. The salary history then holds only `employee_id`, which is pseudonymised data. It is still personal data under GDPR and the UAE PDPL, and it is kept under a legal obligation. Access stays as restricted as in Section 5 for the whole period.

**Rules that apply to all four datasets**

- **Legal hold.** Deletion is suspended for any record involved in an audit, dispute or investigation until it is resolved.
- **Erasure requests.** GDPR and the UAE PDPL give people a right to ask for erasure, but that right does not override a legal duty to keep a record. The Data Owner and the Data Protection Officer decide each request and write down the reason.
- **Copies follow the original.** Backups, extracts, Parquet files, dashboards and data quality reports follow the same schedule. Data quality reports contain counts and percentages only, so they carry no personal data.
- **Evidence.** Every deletion run is logged (what, when, approved by), and the Data Owner reviews the log once a year.

**Legal basis and sources**

- UAE Corporate Tax Law, Federal Decree-Law No. 47 of 2022: 7 years after the tax period. Federal Tax Authority announcement of 27 August 2025: https://tax.gov.ae/en/media.centre/news/pr.28082025.aspx
- UAE VAT law, Federal Decree-Law No. 8 of 2017, and its Executive Regulation: 5 years (15 years for real estate records).
- UAE Labour Law, Federal Decree-Law No. 33 of 2021. MOHRE guidance for new employers (minimum 2 years after termination): https://mohre.gov.ae/assets/download/c2f061f5/awareness-package-for-new-employers-en.aspx
- UAE PDPL, Federal Decree-Law No. 45 of 2021 (storage limitation, erasure): https://uaelegislation.gov.ae/en/legislations/1972/download
- GDPR, Regulation (EU) 2016/679, Article 5(1)(e) (storage limitation) and Article 17 (erasure).

## 5. Access control

**Scope.** Access here means access to the governed copies of the data in the data platform (raw, clean and warehouse layers), not to the source systems. Corrections to the underlying records are made in the source systems and reach the platform through the pipeline. For that reason business personas get at most Read, and only the pipeline team can write.

| Persona | Projects | Employees | Transactions | Salary History |
|---|---|---|---|---|
| Data Engineer | Read + Write | Read + Write | Read + Write | None (pipeline service account only) |
| BI Analyst | Read | Read (name, email and salary masked) | Read | None |
| Finance Team | Read | None | Read | None |
| HR Team | None | Read | None | Read (named Compensation & Benefits staff, on approval) |
| Executive | Read (aggregated dashboards) | None | Read (aggregated dashboards) | None |

No persona has **Full (including delete)**. Deletion happens only through the retention process in Section 4. The pipeline team runs it after the Data Owner approves, and every deletion is logged.

**Reasoning**

- **Least privilege.** Each persona gets the minimum needed for its job. Where a role needs a summary and not individual records, it gets dashboards and not row-level access.
- **Data Engineer.** Needs to read and write to build and repair pipelines. For salary history, access sits with the pipeline's service account. Engineers develop against masked or synthetic data, and a person can request access only through the approval route.
- **BI Analyst.** Needs projects and transactions to build reports. Employee data is masked so that dashboards cannot reveal who earns what. No access to salary history.
- **Finance Team.** Needs transactions and project budgets. No HR data at all. This is separation of duties: people who approve payments should not also see or influence pay data.
- **HR Team.** Owns the employee data. Salary history is read-only and limited to named Compensation & Benefits staff.
- **Executive.** Needs the overall picture, not individual records, so access is through aggregated dashboards only.
- **Salary history is the most restricted dataset.** It is the complete pay and career history of identifiable people. If it leaked, the harm to those people would be direct. Both GDPR and the UAE PDPL require that personal data is used only for stated purposes and is limited to what is needed, so the default is no access. Exceptions are approved per request, time-limited, logged and reviewed every quarter.

**Controls that support the matrix:** role-based access in the platform, column masking for personal fields, audit logs of who read what, and a quarterly review of who still needs access.

## 6. Data lineage

This section follows the four datasets from source to report. Entries marked **[A]** are assumptions (see Section 1).

```mermaid
flowchart LR
    subgraph SRC["Source systems (assumed)"]
        S1["Project management platform"]
        S2["HRIS"]
        S3["Finance / ERP"]
        S4["HRIS / payroll"]
    end
    subgraph RAW["Raw datasets: datasets/"]
        R1["projects.csv"]
        R2["employees.csv"]
        R3["transactions.json"]
        R4["employees_salary_history.csv"]
    end
    subgraph ETL["Python ETL: etl_starter.py"]
        T1["Transform projects<br/>dates, derived columns,<br/>status mapping, nulls to 0"]
        T2["Clean employees<br/>emails, bad dates,<br/>negative experience,<br/>salary outliers"]
        T3["Load and enrich transactions<br/>project and approver joins,<br/>approval flag, amount_aed"]
        DQ{{"DQ framework<br/>6 configurable checks"}}
    end
    subgraph CLN["Cleaned datasets: outputs/"]
        C1["projects_clean.csv"]
        C2["employees_clean.csv"]
        C3["transactions_clean.csv"]
        C4["DQ reports (markdown)"]
    end
    subgraph WH["Warehouse: DuckDB star schema, loaded with SQL"]
        W1["dim_project"]
        W2["dim_employee<br/>SCD Type 2"]
        W3["dim_vendor"]
        W4["bridge_employee_project"]
        W6["dim_date<br/>generated calendar"]
        W5["fact_transactions"]
        V{{"SCD2 validation queries<br/>and table constraints"}}
    end
    subgraph REP["Reporting"]
        P1["Power BI dashboard"]
        P2["SQL business questions<br/>and query tuning"]
    end

    S1 --> R1
    S2 --> R2
    S3 --> R3
    S4 --> R4
    R1 --> T1 --> C1
    R2 --> T2 --> C2
    R3 --> T3 --> C3
    C1 --> T3
    C2 --> T3
    C1 --> DQ
    C2 --> DQ
    C3 --> DQ
    DQ --> C4
    C1 --> W1
    C1 --> W4
    C2 --> W2
    R4 -->|"salary history versions"| W2
    R3 --> W3
    R3 --> W5
    W1 --> W5
    W2 --> W5
    W3 --> W5
    W6 --> W5
    W2 --> W4
    W2 --> V
    C1 --> P1
    C3 --> P1
    C1 --> P2
    W5 --> P2
```

**Where transformations happen**

| Step | What it does | Where |
|---|---|---|
| Clean projects | Parses dates; adds budget variance, over-budget flag, duration, utilisation and risk level; standardises status; replaces missing budget and cost with 0 | Python, `etl_starter.py` |
| Clean employees | Fixes missing emails, invalid hire dates, negative experience and implausible Junior salaries, logging the row count of each fix | Python, `etl_starter.py` |
| Load and enrich transactions | Parses dates; joins project name, department and approver name; adds approval flag and amount in AED | Python, `etl_starter.py` |
| Build the star schema | Creates the dimensions and the fact table, generates surrogate keys and resolves natural keys to them | SQL, `data_model_starter.sql` |
| Build employee history | Turns salary-history rows into non-overlapping versions with valid-from, valid-to and current flags (SCD Type 2) | SQL window functions |

**Where quality is checked**

1. **During cleaning.** Each fix in the employee cleaning step logs the number of rows it affected.
2. **After cleaning (Python).** The DQ framework runs six configurable checks (completeness, uniqueness, numeric validity, date validity, consistency, referential integrity) on projects, employees and transactions. It logs a warning for every failure and writes a report for each dataset.
3. **In the warehouse (SQL).** Primary-key, unique, not-null and foreign-key constraints reject bad rows on load. Three validation queries confirm that every employee has exactly one current version and no overlapping periods.

**Notes**

- `fact_transactions` and `dim_vendor` are loaded from the raw transactions file, not from `transactions_clean.csv`. Keys and amounts are the same on both paths. The difference is null handling, because the cleaned file replaces a missing amount with 0 in `amount_aed`. `transactions_clean.csv` feeds the dashboard and the query-tuning exercise.
- Salary history is loaded straight from the raw file into the employee dimension. It is not covered by the DQ framework configuration, so the SCD Type 2 validation queries are its quality checks.
- The dashboard is built from `projects_clean.csv` and `transactions_clean.csv` **[A]**.