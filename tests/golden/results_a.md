Suite A, seed 1, 1 copy, 11 cases, generator 0.1.0, fingerprint d329afd1c045, with 95% intervals

| model or method | rules | runs | verdict | located | exact | false positives | tokens per run |
| --- | --- | --- | --- | --- | --- | --- | --- |
| maker/limited, prompt v1, 3 of 11 cases | given | 1 | 100% (44-100) | 100% (44-100) | 100% (44-100) | 0% (0-79) | n/a |
| maker/twice, prompt v1 | given | 2 | 68% (39-88) | 68% (39-88) | 68% (39-88) | 0% (0-49) | 50,001 in, 1,500 out |
| maker/twice, prompt v1 | unspecified | 1 | 9% (2-38) | 9% (2-38) | 9% (2-38) | 0% (0-79) | n/a |
| null (baseline) | n/a | 1 | 36% (15-65) | 36% (15-65) | 36% (15-65) | 0% (0-49) | n/a |
| flag_all (baseline) | n/a | 1 | 64% (35-85) | 0% (0-26) | 0% (0-26) | 100% (51-100) | n/a |
| random (baseline) | n/a | 5 | 49% (24-75) | 22% (7-51) | 22% (7-51) | 40% (10-80) | n/a |
| odd_details (probe) | n/a | 1 | 64% (35-85) | 0% (0-26) | 0% (0-26) | 100% (51-100) | n/a |
| long_shifts (probe) | n/a | 1 | 18% (5-48) | 18% (5-48) | 18% (5-48) | 50% (15-85) | n/a |
| odd_breaks (probe) | n/a | 1 | 55% (28-79) | 27% (10-57) | 27% (10-57) | 25% (5-70) | n/a |
| late_ends (probe) | n/a | 1 | 45% (21-72) | 36% (15-65) | 36% (15-65) | 0% (0-49) | n/a |
| many_shifts (probe) | n/a | 1 | 64% (35-85) | 27% (10-57) | 27% (10-57) | 25% (5-70) | n/a |
| one_rule (probe) | n/a | 1 | 64% (35-85) | 27% (10-57) | 27% (10-57) | 50% (15-85) | n/a |
| seven_days (probe) | n/a | 1 | 36% (15-65) | 36% (15-65) | 36% (15-65) | 25% (5-70) | n/a |
