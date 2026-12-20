# Data Quality Report: transactions

Run at 2026-12-20 17:14 UTC. Checks run: 6, passed: 6, failed: 0.

| Check | Status | Details |
|---|---|---|
| completeness | PASS | All columns meet their threshold (lowest: notes at 78.5%) |
| uniqueness | PASS | transaction_id: 50000 unique / 50000 total |
| validity_numeric | PASS | All values within range |
| validity_date | PASS | All dates valid and in range |
| consistency | PASS | All consistency rules satisfied |
| referential_integrity | PASS | All foreign keys found in their reference tables |

## Completeness by column

| Column | Non-null share |
|---|---|
| transaction_id | 100.0% |
| project_id | 100.0% |
| vendor_id | 100.0% |
| vendor_name | 100.0% |
| category | 100.0% |
| amount | 98.5% |
| currency | 100.0% |
| transaction_date | 100.0% |
| approved_by | 95.1% |
| payment_status | 100.0% |
| invoice_ref | 100.0% |
| notes | 78.5% |
| project_name | 100.0% |
| department | 100.0% |
| approver_name | 95.1% |
| is_approved | 100.0% |
| amount_aed | 100.0% |
| transaction_year_month | 100.0% |
