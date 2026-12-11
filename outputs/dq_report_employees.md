# Data Quality Report: employees

Run at 2026-12-11 12:16 UTC. Checks run: 6, passed: 6, failed: 0.

| Check | Status | Details |
|---|---|---|
| completeness | PASS | All columns meet their threshold (lowest: hire_date at 99.2%) |
| uniqueness | PASS | employee_id: 1000 unique / 1000 total |
| validity_numeric | PASS | All values within range |
| validity_date | PASS | All dates valid and in range |
| consistency | PASS | All consistency rules satisfied |
| referential_integrity | PASS | No foreign keys configured |

## Completeness by column

| Column | Non-null share |
|---|---|
| employee_id | 100.0% |
| full_name | 100.0% |
| email | 100.0% |
| department | 100.0% |
| role | 100.0% |
| level | 100.0% |
| hire_date | 99.2% |
| salary | 100.0% |
| manager_id | 100.0% |
| region | 100.0% |
| status | 100.0% |
| years_experience | 100.0% |
