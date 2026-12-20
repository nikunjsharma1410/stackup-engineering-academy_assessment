# Employee cleaning summary

Rows processed: 1000

| Issue | Description | Rows affected | Fix applied |
|---|---|---|---|
| 1 | Missing email | 10 | Filled with unknown@presight.ai |
| 2 | Invalid hire_date placeholder (-999 / 99999-01-01) | 8 | Set to blank |
| 3 | Negative years_experience | 5 | Set to 0 |
| 4 | Junior salary outlier (above 20,000) | 3 | Replaced with Junior median salary |
| 5a | Active employee reporting to an Inactive manager | 0 | Reported only, none found |
| 5b | Employee managing themselves | 1 | manager_id set to blank |
| 5c | manager_id not found in employees | 5 | manager_id set to blank |
