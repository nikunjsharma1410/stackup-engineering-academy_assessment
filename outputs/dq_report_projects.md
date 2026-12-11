# Data Quality Report: projects

Run at 2026-12-10 17:34 UTC. Checks run: 6, passed: 6, failed: 0.

| Check | Status | Details |
|---|---|---|
| completeness | PASS | All columns meet their threshold (lowest: project_id at 100.0%) |
| uniqueness | PASS | project_id: 500 unique / 500 total |
| validity_numeric | PASS | All values within range |
| validity_date | PASS | All dates valid and in range |
| consistency | PASS | All consistency rules satisfied |
| referential_integrity | PASS | All foreign keys found in their reference tables |

Columns measured only on rows where a value is expected (based on project status): start_date, end_date, duration_days.

## Completeness by column

| Column | Non-null share |
|---|---|
| project_id | 100.0% |
| project_name | 100.0% |
| department | 100.0% |
| status | 100.0% |
| start_date | 100.0% |
| end_date | 100.0% |
| budget | 100.0% |
| actual_cost | 100.0% |
| project_manager_id | 100.0% |
| priority | 100.0% |
| region | 100.0% |
| budget_variance | 100.0% |
| is_over_budget | 100.0% |
| duration_days | 100.0% |
| status_category | 100.0% |
| budget_utilisation_pct | 100.0% |
| risk_level | 100.0% |
